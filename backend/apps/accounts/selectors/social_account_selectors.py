# apps/accounts/selectors/social_account_selectors.py
from __future__ import annotations

from apps.accounts.auth_strategies.base import SocialUserData
from apps.accounts.models import SocialAccount


def get_social_account(provider: str, provider_id: str) -> "SocialAccount | None":
    """Return the social account for this provider identity, user preloaded, or None."""
    return (
        SocialAccount.objects
        .select_related("user")
        .filter(provider=provider, provider_id=provider_id)
        .first()
    )


def create_social_account(user, social_data: "SocialUserData") -> "SocialAccount":
    """Create the provider↔user link row from normalized strategy data."""
    return SocialAccount.objects.create(
        user=user,
        provider=social_data.provider,
        provider_id=social_data.provider_id,
        provider_email=social_data.email,
        is_provider_email_verified=social_data.is_provider_email_verified,
        avatar_url=social_data.avatar_url,
        access_token=social_data.access_token,
        refresh_token=social_data.refresh_token,
        token_expires_at=social_data.token_expires_at,
        extra_data=social_data.extra_data,
    )