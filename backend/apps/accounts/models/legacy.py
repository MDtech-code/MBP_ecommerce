# apps/accounts/models/legacy.py
#
# ─────────────────────────────────────────────────────────────────────────────
# UNREVIEWED LEGACY MODELS
#
# The reviewed models live in this package:
#   auth/user.py           User
#   auth/tokens.py         BaseVerificationToken, EmailVerificationToken, PasswordResetToken
#   auth/login_activity.py UserLoginActivity
#   social.py              SocialAccount (+ SocialProvider re-export)
#   ../choices/social_provider.py  SocialProvider choices
#
# Moving a model from here -> models/<name>.py is how it gets "reviewed".
# When this file is empty, delete it.
#
# Bodies below are verbatim from the old models.py (dead code, comments and
# formatting intentionally left untouched).
# ─────────────────────────────────────────────────────────────────────────────
from __future__ import annotations

import logging
import uuid

from datetime import timedelta

from django.db import models, transaction

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedModel

from apps.common.validators import phone_validator

from apps.common.choices.city import City
from apps.common.choices.city_postal_map import CITY_POSTAL_MAP, CITY_PROVINCE_MAP

from ..choices.gender import Gender
from ..choices.province import Province
from ..choices.address_label import AddressLabel

from .auth.user import User
from .auth.tokens import BaseVerificationToken


logger = logging.getLogger("apps.accounts.models")



# ─────────────────────────────────────────────────────────────────────────────
# ADDRESS QUERYSET + MANAGER
# Defined before UserProfile so UserProfile.default_address can reference
# UserAddress.objects.default_for_user() without a forward-reference error.
# ─────────────────────────────────────────────────────────────────────────────

class UserAddressQuerySet(models.QuerySet):

    def default_for_user(self, user_id: int) -> "UserAddress | None":
        """
        Returns the default address for a user in a single optimized query.
        Preferred over profile.default_address in list view or serializer contexts.
        """
        return self.filter(user_id=user_id, is_default=True).first()



class UserAddressManager(models.Manager):

    def get_queryset(self) -> UserAddressQuerySet:
        return UserAddressQuerySet(self.model, using=self._db)

    def default_for_user(self, user_id: int) -> "UserAddress | None":
        return self.get_queryset().default_for_user(user_id)



# ─────────────────────────────────────────────────────────────────────────────
# USER ADDRESS
# ─────────────────────────────────────────────────────────────────────────────

class UserAddress(TimeStampedModel):
    """
    Stores multiple shipping addresses per user.

    City selection drives province and postal code automatically.
    Province and postal code are never entered manually by the user.
    Country is always Pakistan — single market platform.
    One address per user can be marked as default, enforced at
    both DB level (UniqueConstraint) and application level
    (_set_as_sole_default with select_for_update).
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="addresses",
        verbose_name=_("user"),
    )
    label = models.CharField(
        _("address label"),
        max_length=10,
        choices=AddressLabel.choices,
        default=AddressLabel.HOME,
    )
    address_line1 = models.CharField(
        _("address line 1"),
        max_length=255,
        help_text=_("Street address, house number, building name."),
    )
    address_line2 = models.CharField(
        _("address line 2"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("Apartment, floor, area, landmark. Optional."),
    )
    city = models.CharField(
        _("city"),
        max_length=50,
        choices=City.choices,
        help_text=_("Select your city from the list."),
    )
    province = models.CharField(
        _("province"),
        max_length=2,
        choices=Province.choices,
        editable=False,
        help_text=_("Auto-derived from selected city."),
    )
    postal_code = models.CharField(
        _("postal code"),
        max_length=10,
        editable=False,
        help_text=_("Auto-derived from selected city."),
    )
    country = models.CharField(
        _("country"),
        max_length=100,
        default="Pakistan",
        editable=False,
    )
    phone = models.CharField(
        _("contact phone for this address"),
        max_length=15,
        blank=True,
        default="",
        validators=[phone_validator],
        help_text=_(
            "Phone number for delivery at this address. "
            "Leave blank to use profile phone number."
        ),
    )
    is_default = models.BooleanField(
        _("is default"),
        default=False,
        help_text=_("Only one address per user can be default."),
    )

    objects = UserAddressManager()

    class Meta:
        verbose_name        = _("user address")
        verbose_name_plural = _("user addresses")
        ordering            = ["-is_default", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_default=True),
                name="unique_default_address_per_user",
            )
        ]
        indexes = [
            models.Index(fields=["user", "is_default"]),
            models.Index(fields=["user", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_label_display()} — {self.address_line1}, {self.city}"

    # ─── Save Pipeline ────────────────────────────────────────────────

    def save(self, *args, **kwargs) -> None:
        """
        1. Auto-derives province and postal_code from city (data invariant).
        2. If is_default=True, routes to _set_as_sole_default() which
           acquires SELECT FOR UPDATE locks before clearing other defaults.
        3. *args/**kwargs are forwarded on both paths so update_fields,
           force_insert, force_update all work correctly.
        """
        if self.city:
            self.province    = CITY_PROVINCE_MAP.get(self.city, self.province)
            self.postal_code = CITY_POSTAL_MAP.get(self.city, self.postal_code)

        if self.is_default:
            self._set_as_sole_default(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

    def _set_as_sole_default(self, *args, **kwargs) -> None:
        """
        Atomically ensures only this address is marked default.

        Why list() is required:
            Django QuerySets are lazy. select_for_update().filter(...)
            builds a query object but does NOT hit the database until
            the QuerySet is consumed. list() forces immediate evaluation,
            executing SELECT ... FOR UPDATE and holding row locks
            for the duration of this transaction.atomic() block.

        Concurrency guarantee:
            Any concurrent request attempting to set a default address
            for the same user_id will block at the SELECT FOR UPDATE
            until this transaction commits — eliminating the TOCTOU
            race condition.
        """
        with transaction.atomic():
            # ✅ list() consumes QuerySet → SELECT FOR UPDATE fires immediately
            list(
                UserAddress.objects.select_for_update().filter(
                    user_id=self.user_id
                )
            )

            # Safe to modify — exclusive row locks are held on all rows above
            UserAddress.objects.filter(
                user_id=self.user_id,
                is_default=True,
            ).exclude(pk=self.pk).update(is_default=False)

            # ✅ *args/**kwargs forwarded — update_fields etc. work correctly
            super().save(*args, **kwargs)

            logger.debug(
                "UserAddress default set atomically: user=%s address=%s city=%s",
                self.user_id,
                self.pk,
                self.city,
            )

    def set_as_default(self) -> None:
        """
        Public API for changing the default address.
        Preferred over setting is_default=True directly.
        Do NOT call from within a transaction that already holds
        conflicting UserAddress row locks — will deadlock.
        """
        self.is_default = True
        self.save()

    # ─── Properties ───────────────────────────────────────────────────

    @property
    def full_address(self) -> str:
        parts = filter(None, [
            self.address_line1,
            self.address_line2,
            self.city,
            self.get_province_display(),
            self.postal_code,
            self.country,
        ])
        return ", ".join(parts)

    @property
    def contact_phone(self) -> str:
        """
        Returns address-specific phone if set,
        otherwise falls back to user profile phone.
        Used at checkout to populate OrderShippingAddress.phone.

        ⚠️  Requires select_related('user__profile') on the calling
        queryset to avoid N+1 queries in list contexts.
        """
        return self.phone or (self.user.profile.phone or "")



# ─────────────────────────────────────────────────────────────────────────────
# USER PROFILE
# Defined after UserAddress so default_address property can reference
# UserAddress.objects without a forward-reference NameError.
# ─────────────────────────────────────────────────────────────────────────────

class UserProfile(TimeStampedModel):
    """
    Extended personal information for a user.
    Separated from User to keep auth concerns clean.
    Created automatically via signal when User is created.
    Address data lives in UserAddress.
    This model holds personal identity only.
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name=_("user"),
    )
    phone = models.CharField(
        _("phone number"),
        max_length=15,
        validators=[phone_validator],
        null=True,
        blank=True,
        default=None,
        unique=True,
        db_index=True,
        help_text=_(
            "Pakistani phone number. "
            "Format: +923001234567 or 03001234567. "
            "Must be unique across all accounts."
        ),
    )
    date_of_birth = models.DateField(
        _("date of birth"),
        null=True,
        blank=True,
    )
    gender = models.CharField(
        _("gender"),
        max_length=1,
        choices=Gender.choices,
        blank=True,
        default="",
    )
    avatar = models.ImageField(
        _("avatar"),
        upload_to="avatars/%Y/%m/",
        null=True,
        blank=True,
    )
    is_phone_verified = models.BooleanField(
        _("phone verified"),
        default=False,
        help_text=_(
            "True after customer confirms phone via WhatsApp COD verification. "
            "Verified customers skip re-verification on subsequent COD orders."
        ),
    )
    phone_verified_at = models.DateTimeField(
        _("phone verified at"),
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name        = _("user profile")
        verbose_name_plural = _("user profiles")

    def save(self, *args, **kwargs) -> None:
        super().save(*args, **kwargs)
        logger.debug("UserProfile saved: user=%s", self.user_id)

    def __str__(self) -> str:
        return f"{self.user.email} — profile"

    @property
    def default_address(self) -> UserAddress | None:
        """
        Returns the default shipping address or None.

        ⚠️  Fires a DB query on every access.
        In list views or serializers, use the Prefetch pattern instead:
            User.objects.prefetch_related(
                Prefetch(
                    'addresses',
                    queryset=UserAddress.objects.filter(is_default=True),
                    to_attr='prefetched_default_address'
                )
            )
        """
        return UserAddress.objects.default_for_user(self.user_id)



class PendingEmailChange(BaseVerificationToken):
    """
    Tracks unconfirmed email change requests.

    User.email is NOT changed until new email is verified.
    Old email remains active during the 24-hour verification window.
    Old email receives a security notification when change is requested.
    OneToOne on user — only one pending change per user at a time.

    Inherits from BaseVerificationToken:
        token, created_at, expires_at, is_used,
        is_expired, is_valid, mark_used(), save()
    """

    # expiry_hours = 24
    REQUEST_EXPIRY_HOURS = 24

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="pending_email_change",
        verbose_name=_("user"),
    )
    new_email = models.EmailField(
        _("new email address"),
        help_text=_("Email address waiting to be verified."),
    )
    expires_at = models.DateTimeField(
        _(" expires at"),
        help_text=_("Overall request window. 24 hours from creation."),
    )
    

    

    class Meta:
        verbose_name        = _("pending email change")
        verbose_name_plural = _("pending email changes")

    def save(self, *args, **kwargs) -> None:
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(
                hours=self.REQUEST_EXPIRY_HOURS
            )
        super().save(*args, **kwargs)
        logger.debug(
            "PendingEmailChange saved: user=%s new_email=%s",
            self.user_id,
            self.new_email,
        )

    @property
    def is_expired(self) -> bool:
        """Overall 24-hour request window expired."""
        return timezone.now() > self.expires_at

    def __str__(self) -> str:
        return f"Email change: {self.user.email} → {self.new_email}"



# ─────────────────────────────────────────────────────────────────────────────
# OTP SECURITY
# ─────────────────────────────────────────────────────────────────────────────


class SecurityPurpose(models.TextChoices):
    CHANGE_EMAIL    = "change_email",    _("Change Email")
    CHANGE_PASSWORD = "change_password", _("Change Password")
    DELETE_ACCOUNT  = "delete_account",  _("Delete Account")
    VERIFY_NEW_EMAIL = "verify_new_email", _("Verify New Email") 



class SecurityVerificationOTP(models.Model):
    expiry_minutes = 10
    max_attempts   = 5

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="security_otps",
        verbose_name=_("user"),
    )
    purpose = models.CharField(
        _("purpose"),
        max_length=20,
        choices=SecurityPurpose.choices,
    )
    otp_hash = models.CharField(
        _("OTP hash"),
        max_length=128,
    )
    attempts = models.PositiveSmallIntegerField(
        _("attempts"),
        default=0,
    )
    is_used = models.BooleanField(
        _("is used"),
        default=False,
    )
    metadata = models.JSONField(
        _("metadata"),
        default=dict,
        blank=True,
        help_text=_("Contextual data like {'new_email': 'foo@bar.com'} bound to this OTP."),
    )
    expires_at = models.DateTimeField(
        _("expires at"),
    )
    created_at = models.DateTimeField(
        _("created at"),
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        verbose_name        = _("security verification OTP")
        verbose_name_plural = _("security verification OTPs")
        ordering            = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "purpose"],
                condition=models.Q(is_used=False),
                name="unique_active_otp_per_user_purpose",
            )
        ]
        indexes = [
            models.Index(
                fields=["user", "purpose", "is_used"],
                name="accounts_otp_lookup_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"OTP for {self.user.email} — {self.get_purpose_display()}"

    def save(self, *args, **kwargs) -> None:
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(minutes=self.expiry_minutes)
        super().save(*args, **kwargs)

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    @property
    def is_attempts_exceeded(self) -> bool:
        return self.attempts >= self.max_attempts

    @property
    def is_valid(self) -> bool:
        return (
            not self.is_used
            and not self.is_expired
            and not self.is_attempts_exceeded
        )

    def increment_attempts(self) -> None:
        """Increment failed attempt counter atomically."""
        self.attempts = models.F("attempts") + 1
        self.save(update_fields=["attempts"])
        self.refresh_from_db(fields=["attempts"])

    def mark_used(self) -> None:
        self.is_used = True
        self.save(update_fields=["is_used"])



class SecurityVerifiedSession(models.Model):
    expiry_minutes = 15

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="security_verified_sessions",
        verbose_name=_("user"),
    )
    purpose = models.CharField(
        _("purpose"),
        max_length=20,
        choices=SecurityPurpose.choices,
    )
    token = models.UUIDField(
        _("token"),
        default=uuid.uuid4,
        unique=True,  # Automatically creates unique B-tree index
        editable=False,
    )
    is_used = models.BooleanField(
        _("is used"),
        default=False,
    )
    metadata = models.JSONField(
        _("metadata"),
        default=dict,
        blank=True,
        help_text=_("Carried over from SecurityVerificationOTP metadata."),
    )
    expires_at = models.DateTimeField(
        _("expires at"),
    )
    created_at = models.DateTimeField(
        _("created at"),
        auto_now_add=True,
    )

    class Meta:
        verbose_name        = _("security verified session")
        verbose_name_plural = _("security verified sessions")
        ordering            = ["-created_at"]

    def __str__(self) -> str:
        return f"VerifiedSession for {self.user.email} — {self.get_purpose_display()}"

    def save(self, *args, **kwargs) -> None:
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(minutes=self.expiry_minutes)
        super().save(*args, **kwargs)

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    @property
    def is_valid(self) -> bool:
        return not self.is_used and not self.is_expired

    def mark_used(self) -> None:
        self.is_used = True
        self.save(update_fields=["is_used"])
