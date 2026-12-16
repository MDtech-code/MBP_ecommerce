# apps/accounts/models/social.py
#
# Reviewed models: SocialAccount (plus the SocialProvider choices re-exported
# from choices/social_provider.py — the single import site is unchanged).
# Moved verbatim from the old apps/accounts/models.py.
from __future__ import annotations

import logging

from django.db import models

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedModel

from ..choices.social_provider import SocialProvider
from .auth.user import User


logger = logging.getLogger("apps.accounts.models")



# ─────────────────────────────────────────────────────────────────────────────
# SOCIAL ACCOUNT
# ─────────────────────────────────────────────────────────────────────────────

# SocialProvider (TextChoices) now lives in apps/accounts/choices/social_provider.py
# and is imported above. Re-exported here so `from ...models.social import SocialProvider`
# keeps working.


class SocialAccount(TimeStampedModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="social_accounts",
        verbose_name=_("user"),
    )
    provider = models.CharField(
        _("provider"),
        max_length=20,
        choices=SocialProvider.choices,
    )
    provider_id = models.CharField(
        _("provider user ID"),
        max_length=255,
    )
    provider_email = models.EmailField(
        _("provider email"),
    )
    is_provider_email_verified = models.BooleanField(
        _("provider email verified"),
        default=False,
        help_text=_("True if the OAuth provider confirmed ownership of the email at login."),
    )
    avatar_url = models.URLField(
        _("avatar URL"),
        max_length=2048,
        blank=True,
        default="",
    )
    access_token = models.TextField(
        _("access token"),
        blank=True,
        default="",
    )
    refresh_token = models.TextField(
        _("refresh token"),
        blank=True,
        default="",
    )
    token_expires_at = models.DateTimeField(
        _("token expires at"),
        null=True,
        blank=True,
    )
    extra_data = models.JSONField(
        _("extra data"),
        default=dict,
        blank=True,
        help_text=_("Raw OAuth profile payload returned by the provider for auditing and debugging."),
    )
    last_login_at = models.DateTimeField(
        _("last login at"),
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name        = _("social account")
        verbose_name_plural = _("social accounts")
        ordering            = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "provider_id"],
                name="unique_provider_identity",
            ),
            models.UniqueConstraint(
                fields=["user", "provider"],
                name="unique_provider_per_user",
            ),
        ]
        indexes = [
            # Removed redundant composite indexes (already covered by UniqueConstraint)
            models.Index(
                fields=["provider"],
                name="accounts_social_provider_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} via {self.get_provider_display()}"

    def update_login_timestamp(self) -> None:
        self.last_login_at = timezone.now()
        self.save(update_fields=["last_login_at"])

    def update_tokens(
        self,
        *,
        access_token: str,
        refresh_token: str = "",
        token_expires_at=None,
        extra_data: dict | None = None,
    ) -> None:
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.token_expires_at = token_expires_at
        
        fields_to_update = ["access_token", "refresh_token", "token_expires_at"]
        if extra_data is not None:
            self.extra_data = extra_data
            fields_to_update.append("extra_data")
            
        self.save(update_fields=fields_to_update)

    @property
    def is_token_expired(self) -> bool:
        if not self.token_expires_at:
            return False
        return timezone.now() > self.token_expires_at

