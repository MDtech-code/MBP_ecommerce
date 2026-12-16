# apps/accounts/models/auth/user.py
#
# Reviewed model: User (custom auth user, email as USERNAME_FIELD).
# Moved verbatim from the old apps/accounts/models.py.
from __future__ import annotations

import logging

from django.db import models

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.common.choices.role import Role

from ...managers import UserManager


logger = logging.getLogger("apps.accounts.models")



# ─────────────────────────────────────────────────────────────────────────────
#! USER (AUTH CORE)
# ─────────────────────────────────────────────────────────────────────────────

class User(AbstractBaseUser, PermissionsMixin):
    """
    Auth user: email is the login identifier (USERNAME_FIELD).
    Personal data lives in UserProfile, addresses in UserAddress.
    Created only via register_user() (services) or create_superuser().
    is_verified gates login until email verification completes.
    """
    
    email = models.EmailField(
        _("email address"),
        unique=True,
        
    )
    full_name = models.CharField(
        _("full name"),
        max_length=255,
    )
    role = models.CharField(
        _("role"),
        max_length=2,
        choices=Role.choices,
        default=Role.CUSTOMER,
    )
    is_active = models.BooleanField(
        _("active"),
        default=True,
        help_text=_(
            "Designates whether this user should be treated as active. "
            "Unselect this instead of deleting accounts."
        ),
    )
    is_staff = models.BooleanField(
        _("staff status"),
        default=False,
        help_text=_("Designates whether the user can log into the admin site."),
    )
    is_verified = models.BooleanField(
        _("email verified"),
        default=False,
        help_text=_("Designates whether the user has verified their email address."),
    )
    date_joined = models.DateTimeField(
        _("date joined"),
        default=timezone.now,
    )
    updated_at = models.DateTimeField(
        _("last updated"),
        auto_now=True,
        help_text=_("Automatically updated whenever the user record is saved."),
    )

    USERNAME_FIELD  = "email"
    REQUIRED_FIELDS = ["full_name"]

    objects = UserManager()

    class Meta:
        verbose_name        = _("user")
        verbose_name_plural = _("users")
        ordering            = ["-date_joined"]
        indexes = [
            models.Index(fields=["role"],       name="accounts_user_role_idx"),
            models.Index(fields=["last_login"], name="accounts_user_last_login_idx"),
        ]

    def __str__(self) -> str:
        return self.email

    @property
    def is_customer(self) -> bool:
        return self.role == Role.CUSTOMER

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def short_name(self) -> str:
        """Return first word of full name, fall back to email."""
        return self.full_name.split()[0] if self.full_name else self.email

