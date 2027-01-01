# apps/accounts/models/auth/user.py

from __future__ import annotations

import logging
from typing import Any

from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.contrib.auth.base_user import BaseUserManager

from django.core.exceptions import ValidationError


from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.validators import clean_email,clean_full_name
from apps.common.choices.role import Role
from apps.core.field_messages import FieldMessage




logger = logging.getLogger(__name__)




class UserManager(BaseUserManager):
    """Custom manager for User using email as the login identifier."""

    def get_by_natural_key(self, email):
        return self.get(email=clean_email(email))

    def _create_user(self, email, full_name, password, **extra_fields):

        normalized_email = clean_email(self.normalize_email(email))
        if not normalized_email:
            raise ValueError(FieldMessage.REQUIRED_EMAIL)

        normalized_full_name = clean_full_name(full_name)
        if not normalized_full_name:
            raise ValueError(FieldMessage.REQUIRED_FULL_NAME)

        user = self.model(
            email=normalized_email,
            full_name=normalized_full_name,
            **extra_fields,
        )
        user.set_password(password)
        user.full_clean(exclude=["password"])
        user.save(using=self._db)
        return user
    
    def create_user(
        self,
        email: str,
        full_name: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":

        if (
            extra_fields.get("is_staff")
            or extra_fields.get("is_superuser")
            or extra_fields.get("role") == Role.ADMIN
        ):
            raise ValueError("create_user() cannot create staff or admin users.")
        return self._create_user(email, full_name, password, **extra_fields)

    def create_superuser(
        self,
        email: str,
        full_name: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        """Create and persist a superuser, failing closed on conflicting flags."""

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_verified", True)
        extra_fields.setdefault("is_active", True)

        

        if not extra_fields.get("is_staff"):
            raise ValueError(_("Superuser must have is_staff=True."))
        if not extra_fields.get("is_superuser"):
            raise ValueError(_("Superuser must have is_superuser=True."))
        if extra_fields.get("is_active") is not True:
            raise ValueError(_("Superuser must have is_active=True."))


        requested_role = extra_fields.get("role")
        if requested_role not in (Role.ADMIN, None):
            raise ValueError(
                _("Superuser cannot be created with role '%(role)s'.")
                % {"role": requested_role}
            )
        extra_fields["role"] = Role.ADMIN


        

        return self._create_user(email, full_name, password, **extra_fields)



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
        constraints = [
            models.CheckConstraint(
                condition=Q(is_superuser=False) | Q(role=Role.ADMIN),
                name="user_superuser_is_admin",
            ),
            models.CheckConstraint(
                condition=Q(role__in=Role.values),
                name="user_role_valid",
            ),
            models.CheckConstraint(
                condition=Q(email=Lower("email")),
                name="user_email_lowercase",
            ),
            models.CheckConstraint(
                condition=~Q(email="") & ~Q(full_name=""),
                name="user_required_not_empty",
            ),
        ]

    def __str__(self) -> str:
        return self.email


    def clean(self) -> None:
        super().clean()
        if self.email:
            self.email = clean_email(self.email)
        if self.full_name:
            self.full_name =clean_full_name(self.full_name or "")
        if self.is_superuser and self.role != Role.ADMIN:
            raise ValidationError(
                {"role": _("Superusers must have the ADMIN role.")}
            )


    

    @property
    def is_customer(self) -> bool:
        return self.role == Role.CUSTOMER

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def short_name(self) -> str:
        """Return first word of full name, fall back to email."""
        parts = self.full_name.split() if self.full_name else []
        return parts[0] if parts else self.email

