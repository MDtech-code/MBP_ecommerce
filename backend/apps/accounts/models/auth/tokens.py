# apps/accounts/models/auth/tokens.py
#
# Reviewed models: BaseVerificationToken (abstract), EmailVerificationToken,
# PasswordResetToken.
# Moved verbatim from the old apps/accounts/models.py.
from __future__ import annotations

import enum
import logging
import uuid

from datetime import timedelta

from django.db import models

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .user import User


logger = logging.getLogger(__name__)


class TokenProblem(enum.Enum):
    """Why a verification token can no longer be used. None means usable."""

    EXPIRED = "expired"
    USED = "used"


# ─────────────────────────────────────────────────────────────────────────────
# TOKEN BASE + CONCRETE TOKEN MODELS
# ─────────────────────────────────────────────────────────────────────────────

class BaseVerificationToken(models.Model):
    """
    Abstract base for all single-use expiring tokens.

    Provides:
        - token     : UUID, unique, indexed
        - created_at: auto-set on creation
        - expires_at: auto-set from expiry_hours in save()
        - is_used   : flipped by mark_used()
        - is_expired: property
        - problem   : property, TokenProblem.EXPIRED / TokenProblem.USED / None
        - is_valid  : property (problem is None)
        - mark_used(): saves is_used=True atomically

    Concrete subclasses must define:
        - user          : ForeignKey or OneToOneField to User
        - expiry_hours  : int class attribute (default: 24)
        - Meta.verbose_name etc.
    """

    # Override in subclasses. Plain class attribute — NOT a DB field.
    expiry_hours = 24

    token = models.UUIDField(
        _("token"),
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    expires_at = models.DateTimeField(_("expires at"), null=True, blank=True)
    is_used    = models.BooleanField(_("is used"), default=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs) -> None:
        print(f'jani ya {self.expires_at} ha ')
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(hours=self.expiry_hours)
        super().save(*args, **kwargs)

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    @property
    def problem(self) -> "TokenProblem | None":
        """
        The reason this token cannot be used, or None if it is usable.
        Expiry is checked first, so an expired and used token reports EXPIRED.
        """
        if self.is_expired:
            return TokenProblem.EXPIRED
        if self.is_used:
            return TokenProblem.USED
        return None

    @property
    def is_valid(self) -> bool:
        """True only if token has not been used and has not expired."""
        return self.problem is None

    def mark_used(self) -> None:
        """
        Marks token as consumed. Call inside transaction.atomic()
        alongside the action the token authorizes (e.g. setting
        user.is_verified=True) to prevent replay attacks.
        """
        self.is_used = True
        self.save(update_fields=["is_used"])



class EmailVerificationToken(BaseVerificationToken):
    """
    One-time token for email address verification.
    Expires after 24 hours.
    """

    expiry_hours = 24

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="email_verification_tokens",
        verbose_name=_("user"),
    )

    class Meta:
        verbose_name        = _("email verification token")
        verbose_name_plural = _("email verification tokens")
        ordering            = ["-created_at"]

    def __str__(self) -> str:
        return f"Email verification for {self.user.email}"



class PasswordResetToken(BaseVerificationToken):
    """
    Single-use token for password reset.
    Expires after 1 hour — shorter window for security.
    """

    expiry_hours = 1

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_reset_tokens",
        verbose_name=_("user"),
    )

    class Meta:
        verbose_name        = _("password reset token")
        verbose_name_plural = _("password reset tokens")
        ordering            = ["-created_at"]

    def __str__(self) -> str:
        return f"Password reset for {self.user.email}"

