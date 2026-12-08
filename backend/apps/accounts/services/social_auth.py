# apps/accounts/services/social_auth.py
from __future__ import annotations

import logging

from django.db import transaction
from urllib.parse import urlparse

import requests

from django.core.files.base import ContentFile

from apps.accounts.models import User

from apps.core.exceptions import DomainError
from apps.core.error_codes import ErrorCode

from apps.accounts.selectors.social_account_selectors import (
    create_social_account,
    get_social_account,
)
from apps.accounts.selectors.user_selectors import create_user_profile, get_user_by_email
from apps.cart.selectors.cart import create_cart_for_user

from apps.accounts.auth_strategies.base import SocialUserData
from apps.accounts.services.avatar_sync import sync_provider_avatar

logger = logging.getLogger(__name__)


def login_or_register_social_user(social_data: SocialUserData) -> User:
    print(social_data)
    """
    Core business logic for all social authentication flows.

    Decision tree:
    ─────────────────────────────────────────────────────────
    Case 1 — Returning social user:
        SocialAccount(provider, provider_id) exists
        → return linked User immediately
        (fastest path — no transaction needed)

    Case 2 — Existing email user links social:
        provider+provider_id not found
        BUT User.email matches social_data.email
        → create SocialAccount linked to existing User
        → user keeps their password login too
        (account merging)
        → avatar is NOT synced here — only on true new-account creation
          (Case 3), so a user who already has a profile (with or without
          their own uploaded avatar) is never touched.

    Case 3 — Brand new user:
        Neither SocialAccount nor email match found
        → create User + UserProfile + Cart + SocialAccount
        → atomically — all or nothing
        → AFTER the transaction commits, attempt to download and save
          the provider's avatar into UserProfile.avatar. This happens
          outside the atomic block deliberately: it's a network call
          (slow, can fail) and its failure must never roll back account
          creation — same reasoning as _dispatch_verification_email in
          the manual registration flow. A user ending up with no avatar
          is a fully valid, unremarkable state (same as manual signup);
          a failed HTTP request should never be why account creation
          fails.
    ─────────────────────────────────────────────────────────

    Social users:
        - password=None  (unusable password set by Django)
        - is_verified=True  (provider verified email)
        - No EmailVerificationToken created
        - No verification email sent

        Note:
        SocialAccount.access_token / refresh_token store the OAuth
        PROVIDER's tokens (for future provider-API calls on the user's
        behalf) — NOT this app's own JWT pair, which SocialAuthView
        issues separately via RefreshToken.for_user().

    Args:
        social_data: Normalized data from strategy layer.

    Returns:
        User instance — existing or newly created.

    Raises:
        DomainError: Account exists but blocked/inactive.
        Exception:   Unexpected DB error — logged and re-raised.
    """
    log_context = {
        "provider":    social_data.provider,
        "provider_id": social_data.provider_id,
        "email":       social_data.email,
    }

    # ── Case 1: Returning social user ─────────────────────────────────────────
    social_account = get_social_account(social_data.provider, social_data.provider_id)

    if social_account:
        user = social_account.user

        _assert_user_active(user)

        logger.info(
            "Social login — returning user",
            extra={**log_context, "user_id": user.id},
        )
        return user

    # ── Cases 2 & 3: Atomic find-or-create ───────────────────────────────────
    is_new_user = False

    try:
        with transaction.atomic():

            # Case 2: Email already in system (registered via email/password)
            user = get_user_by_email(social_data.email)

            if user:
                _assert_user_active(user)

                create_social_account(user, social_data)
                logger.info(
                    "Social login — linked to existing email account",
                    extra={**log_context, "user_id": user.id},
                )

            else:
                # Case 3: Net new user
                user = User.objects.create_user(
                    email      = social_data.email,
                    full_name  = social_data.full_name,
                    password   = None,
                    is_verified = social_data.is_verified,
                )
                create_user_profile(user)
                create_cart_for_user(user)
                create_social_account(user, social_data)
                is_new_user = True
                logger.info(
                    "Social login — new user created",
                    extra={**log_context, "user_id": user.id},
                )

    except DomainError:
        raise

    except Exception:
        logger.exception(
            "Unexpected error during social auth transaction",
            extra=log_context,
        )
        raise

    # ── Post-commit: avatar sync, new users only ────────────────────────────────
    # Deliberately outside the atomic block — a slow or failed network
    # call must never roll back a successfully created account. Only
    # runs for Case 3; Case 2 (linking to an existing account) never
    # touches an existing user's UserProfile.avatar.
    if is_new_user and social_data.avatar_url:
        # sync_provider_avatar(
        #     user_profile=user.profile,
        #     avatar_url=social_data.avatar_url,
        # )
        _sync_provider_avatar(
            user_profile=user.profile,
            avatar_url=social_data.avatar_url
        )

    return user


def _assert_user_active(user: User) -> None:
    """
    Reject login for deactivated accounts.

    Raises:
        DomainError 400: Account is inactive.
    """
    if not user.is_active:
        raise DomainError(
            "This account has been deactivated. "
            "Please contact support.",
            code=ErrorCode.ACCOUNT_INACTIVE,
            status_code=400,
        )


# Guard against a provider URL redirecting somewhere unexpectedly large —
# no legitimate OAuth provider avatar should exceed this.
MAX_AVATAR_BYTES = 5 * 1024 * 1024  # 5MB

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}




def _sync_provider_avatar(*, user_profile, avatar_url: str) -> bool:
    """
    Download a social provider's avatar URL and save it into
    UserProfile.avatar (an ImageField — cannot be assigned a URL string
    directly, which is why this exists rather than a one-line assignment).

    Called ONLY on new-account creation (Case 3 in
    login_or_register_social_user) — never on returning-user or
    account-linking logins. A user's own uploaded avatar should never be
    silently overwritten by their Google/Facebook photo on a later login;
    if that behavior is ever wanted, it must be an explicit user action.

    Failure here is non-fatal by design, same philosophy as
    _dispatch_verification_email in the registration service — a failed
    avatar download must never block account creation.

    Args:
        user_profile: The UserProfile instance to update.
        avatar_url: URL from SocialUserData.avatar_url. May be empty
            string (provider gave none) — handled as a no-op.

    Returns:
        True if the avatar was successfully downloaded and saved,
        False otherwise (empty URL, download failure, invalid content
        type, oversized response).
    """
    if not avatar_url:
        return False

    try:
        response = requests.get(avatar_url, timeout=10, stream=True)
    except requests.RequestException:
        logger.warning(
            "Avatar sync — failed to fetch provider avatar",
            extra={"user_id": user_profile.user_id, "avatar_url": avatar_url},
        )
        return False

    if response.status_code != 200:
        logger.warning(
            "Avatar sync — provider avatar URL returned non-200",
            extra={
                "user_id": user_profile.user_id,
                "status_code": response.status_code,
            },
        )
        return False

    content_type = response.headers.get("Content-Type", "").split(";")[0].strip()
    extension = ALLOWED_CONTENT_TYPES.get(content_type)
    if not extension:
        logger.warning(
            "Avatar sync — unexpected content type, skipping",
            extra={"user_id": user_profile.user_id, "content_type": content_type},
        )
        return False

    content_length = response.headers.get("Content-Length")
    if content_length and int(content_length) > MAX_AVATAR_BYTES:
        logger.warning(
            "Avatar sync — provider avatar exceeds size limit, skipping",
            extra={"user_id": user_profile.user_id, "content_length": content_length},
        )
        return False

    # Content-Length header isn't always present/trustworthy — enforce
    # the real limit while actually reading the body, not just trusting
    # the header.
    content = response.raw.read(MAX_AVATAR_BYTES + 1, decode_content=True)
    if len(content) > MAX_AVATAR_BYTES:
        logger.warning(
            "Avatar sync — provider avatar body exceeded size limit, skipping",
            extra={"user_id": user_profile.user_id},
        )
        return False

    filename = f"{urlparse(avatar_url).netloc or 'social'}_avatar.{extension}"
    user_profile.avatar.save(filename, ContentFile(content), save=True)

    logger.info(
        "Avatar sync — provider avatar saved",
        extra={"user_id": user_profile.user_id},
    )
    return True
# # apps/accounts/services/social_auth.py
# from __future__ import annotations

# import logging

# from django.db import transaction
# from django.utils import timezone

# from apps.accounts.models import (
#     SocialAccount,
#     User,
# )

# from apps.core.exceptions import DomainError
# from apps.core.error_codes import ErrorCode
# from apps.accounts.auth_strategies.base import SocialUserData
# from apps.accounts.selectors.user_selectors import create_user_profile
# from apps.cart.selectors.cart import create_cart_for_user
# from apps.common.utils.email_utils import mask_email


# logger = logging.getLogger("apps.accounts")


# def login_or_register_social_user(social_data: SocialUserData) -> User:
#     """
#     Core business logic for all social authentication flows.

#     Decision tree:
#     ─────────────────────────────────────────────────────────
#     Case 1 — Returning social user:
#         SocialAccount(provider, provider_id) exists
#         → update last_login_at
#         → return linked User immediately
#         (fastest path — no transaction needed)

#     Case 2 — Existing email user links social:
#         provider+provider_id not found
#         BUT User.email matches social_data.email
#         → create SocialAccount linked to existing User
#         → user keeps their password login too
#         (account merging)

#     Case 3 — Brand new user:
#         Neither SocialAccount nor email match found
#         → create User + UserProfile + Cart + SocialAccount
#         → atomically — all or nothing
#     ─────────────────────────────────────────────────────────

#     Social users:
#         - password=None  (unusable password set by Django)
#         - is_verified=True  (provider verified email)
#         - No EmailVerificationToken created
#         - No verification email sent

#     Args:
#         social_data: Normalized data from strategy layer.

#     Returns:
#         User instance — existing or newly created.

#     Raises:
#         DomainError: Account exists but blocked/inactive.
#         Exception:   Unexpected DB error — logged and re-raised.
#     """
#     log_context = {
#         "provider":    social_data.provider,
#         "provider_id": social_data.provider_id,
#         "email":       social_data.email,
#     }

#     # ── Case 1: Returning social user ─────────────────────────────────────────
#     social_account = (
#         SocialAccount.objects
#         .filter(
#             provider=social_data.provider,
#             provider_id=social_data.provider_id,
#         )
#         .select_related("user")
#         .first()
#     )

#     if social_account:
#         user = social_account.user

#         _assert_user_active(user)

#         # Stamp last login — targeted update, no full save
#         social_account.last_login_at = timezone.now()
#         social_account.save(update_fields=["last_login_at"])

#         logger.info(
#             "Social login — returning user",
#             extra={**log_context, "user_id": user.id},
#         )
#         return user

#     # ── Cases 2 & 3: Atomic find-or-create ───────────────────────────────────
#     try:
#         with transaction.atomic():

#             # Case 2: Email already in system (registered via email/password)
#             user = User.objects.filter(email=social_data.email).first()

#             if user:
#                 _assert_user_active(user)

#                 SocialAccount.objects.create(
#                     user         = user,
#                     provider     = social_data.provider,
#                     provider_id  = social_data.provider_id,
#                     provider_email = social_data.email,
#                     is_provider_email_verified = social_data.is_provider_email_verified,
#                     avatar_url   = social_data.avatar_url,
#                     access_token = social_data.access_token,
#                     refresh_token = social_data.refresh_token,
#                     token_expires_at = social_data.token_expires_at,
#                     extra_data                = social_data.extra_data, 
#                     last_login_at = timezone.now(),
#                 )
#                 logger.info(
#                     "Social login — linked to existing email account",
#                     extra={**log_context, "user_id": user.id},
#                 )

#             else:
#                 # Case 3: Net new user
#                 user = User.objects.create_user(
#                     email      = social_data.email,
#                     full_name  = social_data.full_name,
#                     password   = None,
#                     is_verified = social_data.is_verified,
#                 )

                
#                 create_user_profile(user)
#                 logger.info(
#                  "UserProfile created for new user",
#                  extra={"user_id": user.id, "email": mask_email(user.email)},
#                 )
            
#                 create_cart_for_user(user)
#                 logger.info(
#                     "Cart created",
#                     extra={**log_context, "user_id": user.id},
#                 )
#                 SocialAccount.objects.create(
#                     user           = user,
#                     provider       = social_data.provider,
#                     provider_id    = social_data.provider_id,
#                     provider_email = social_data.email,
#                     is_provider_email_verified = social_data.is_provider_email_verified,
#                     avatar_url     = social_data.avatar_url,
#                     access_token   = social_data.access_token,
#                     refresh_token  = social_data.refresh_token,
#                     token_expires_at = social_data.token_expires_at,
#                     extra_data       = social_data.extra_data,
#                     last_login_at  = timezone.now(),
#                 )
#                 logger.info(
#                     "Social login — new user created",
#                     extra={**log_context, "user_id": user.id},
#                 )

#     except DomainError:
#         raise

#     except Exception:
#         logger.exception(
#             "Unexpected error during social auth transaction",
#             extra=log_context,
#         )
#         raise

#     return user


# def _assert_user_active(user: User) -> None:
#     """
#     Reject login for deactivated accounts.

#     Raises:
#         DomainError 400: Account is inactive.
#     """
#     if not user.is_active:
#         raise DomainError(
#             "This account has been deactivated. "
#             "Please contact support.",
#             code=ErrorCode.ACCOUNT_INACTIVE,
#             status_code=400,
#         )