# apps/accounts/services/social_auth.py
from __future__ import annotations

from typing import Any
import logging

from django.db import transaction
from urllib.parse import urlparse

import requests

from django.core.files.base import ContentFile

from apps.accounts.models import User
from apps.common.utils.email_utils import mask_email

from apps.core.exceptions import DomainError
from apps.core.error_codes import ErrorCode

from apps.accounts.selectors.social_account_selectors import (
    create_social_account,
    get_social_account,
)
from apps.accounts.selectors.user_selectors import get_user_by_email
from ._auth_session import issue_auth_session
from apps.accounts.auth_strategies.base import SocialUserData
from apps.accounts.services._account_creation import create_account_relations
from apps.accounts.helpers import log_login_activity,assert_user_is_active
logger = logging.getLogger(__name__)




def _record_inactive_attempt(user, social_data, ip_address, user_agent) -> None:
    log_login_activity(
        email=social_data.email,
        was_successful=False,
        ip_address=ip_address,
        user_agent=user_agent,
        user=user,
        failure_reason=ErrorCode.ACCOUNT_INACTIVE,
    )


def login_or_register_social_user(social_data: SocialUserData ,*,
    ip_address: str | None = None,
    user_agent: str = "",) -> User:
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
        "provider": social_data.provider,
        "email": mask_email(social_data.email),
        "ip_address": ip_address,
        "user_agent": user_agent,
    }


    

    # ── Case 1: Returning social user ─────────────────────────────────────────
    social_account = get_social_account(social_data.provider, social_data.provider_id)

    if social_account:
        user = social_account.user

        try:
            assert_user_is_active(user)
        except DomainError:
            _record_inactive_attempt(user, social_data, ip_address, user_agent)
            raise

        logger.info(
            "Social login — returning user",
            extra={**log_context, "user_id": user.id},
        )
        return user

    # ── Cases 2 & 3: Atomic find-or-create ───────────────────────────────────
    is_new_user = False
    user = None

    try:
        with transaction.atomic():

            # Case 2: Email already in system (registered via email/password)
            user = get_user_by_email(social_data.email)

            if user:
                assert_user_is_active(user)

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
                create_account_relations(user)
                create_social_account(user, social_data)
                is_new_user = True
                logger.info(
                    "Social login — new user created",
                    extra={**log_context, "user_id": user.id},
                )

    except DomainError as exc:
        # The transaction has rolled back by now, so this audit row persists.
        if exc.code == ErrorCode.ACCOUNT_INACTIVE and user is not None:
            _record_inactive_attempt(user, social_data, ip_address, user_agent)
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
        _sync_provider_avatar(
            user_profile=user.profile,
            avatar_url=social_data.avatar_url
        )

    return user


def create_social_auth_session(social_data: SocialUserData,*,ip_address: str | None = None,user_agent: str = "",remember_me: bool = False) -> dict[str, Any]:
        user = login_or_register_social_user(
            social_data,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return issue_auth_session(
            user=user,
            remember_me=remember_me,
        )




# Cap avatar downloads; legitimate provider profile photos are much smaller.
MAX_AVATAR_BYTES = 5 * 1024 * 1024  # 5MB

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}

_ALLOWED_AVATAR_HOSTS = frozenset({
    "graph.facebook.com",
    "platform-lookaside.fbsbx.com",
})
_ALLOWED_AVATAR_HOST_SUFFIXES = (
    ".googleusercontent.com",
    ".fbcdn.net",
)


def _is_trusted_avatar_url(avatar_url: str) -> bool:
    """Accept HTTPS image URLs only from the supported providers' CDNs."""
    try:
        parsed = urlparse(avatar_url)
        port = parsed.port
    except (TypeError, ValueError):
        return False

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if (
        parsed.scheme.lower() != "https"
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
    ):
        return False

    return (
        hostname in _ALLOWED_AVATAR_HOSTS
        or any(hostname.endswith(suffix) for suffix in _ALLOWED_AVATAR_HOST_SUFFIXES)
    )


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
        False otherwise (empty or untrusted URL, download/processing failure,
        invalid content type, oversized response, or storage failure).
    """
    if not avatar_url:
        return False

    user_id = user_profile.user_id
    if not _is_trusted_avatar_url(avatar_url):
        logger.warning(
            "Avatar sync — rejected untrusted provider avatar URL",
            extra={"user_id": user_id},
        )
        return False

    try:
        # Do not follow redirects: an allowed CDN must not be able to redirect
        # this server-side fetch to an arbitrary host or private network address.
        with requests.get(
            avatar_url,
            timeout=10,
            stream=True,
            allow_redirects=False,
        ) as response:
            if response.status_code != 200:
                logger.warning(
                    "Avatar sync — provider avatar URL returned non-200",
                    extra={"user_id": user_id, "status_code": response.status_code},
                )
                return False

            content_type = response.headers.get("Content-Type", "").split(";")[0].strip()
            extension = ALLOWED_CONTENT_TYPES.get(content_type)
            if not extension:
                logger.warning(
                    "Avatar sync — unexpected content type, skipping",
                    extra={"user_id": user_id, "content_type": content_type},
                )
                return False

            content_length = response.headers.get("Content-Length")
            if content_length:
                try:
                    content_length_value = int(content_length)
                except (TypeError, ValueError):
                    logger.warning(
                        "Avatar sync — invalid content length, skipping",
                        extra={"user_id": user_id},
                    )
                    return False
                if content_length_value < 0 or content_length_value > MAX_AVATAR_BYTES:
                    logger.warning(
                        "Avatar sync — provider avatar exceeds size limit, skipping",
                        extra={"user_id": user_id},
                    )
                    return False

            # Content-Length is not always present or trustworthy. Enforce the
            # limit on the decoded body as well, and close the response on every
            # success and early-return path via the context manager.
            content = response.raw.read(MAX_AVATAR_BYTES + 1, decode_content=True)
            if len(content) > MAX_AVATAR_BYTES:
                logger.warning(
                    "Avatar sync — provider avatar body exceeded size limit, skipping",
                    extra={"user_id": user_id},
                )
                return False

        user_profile.avatar.save(
            f"user_{user_id}_social_avatar.{extension}",
            ContentFile(content),
            save=True,
        )
    except requests.RequestException as exc:
        logger.warning(
            "Avatar sync — failed to fetch provider avatar",
            extra={"user_id": user_id, "failure": type(exc).__name__},
        )
        return False
    except Exception as exc:
        # Avatar sync is best-effort; malformed provider metadata, read errors,
        # or storage failures must not turn an otherwise valid login into 500.
        logger.warning(
            "Avatar sync — non-fatal avatar processing failure",
            extra={"user_id": user_id, "failure": type(exc).__name__},
        )
        return False

    logger.info(
        "Avatar sync — provider avatar saved",
        extra={"user_id": user_id},
    )
    return True
