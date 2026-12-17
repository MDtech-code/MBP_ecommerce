# apps/accounts/serializers/auth.py
#
# Reviewed auth serializers: Register · Login.
# Moved verbatim from the old apps/accounts/serializers.py — dead code,
# comments and formatting are intentionally left untouched.
from __future__ import annotations

import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ErrorDetail
from rest_framework import serializers
from apps.accounts.validators import clean_email
from apps.core.error_codes import ErrorCode
from django.conf import settings
from apps.accounts.models import User

from apps.accounts.validators import (
    validate_email_format,
    validate_full_name,
    validate_passwords_match,
    validate_strong_password,
)


logger = logging.getLogger(__name__)


#! ─── Registration Serializer ──────────────────────────────────────────────────

class RegisterSerializer(serializers.Serializer):
    """
    Registration payload contract.

    Field validation delegates to apps.accounts.validators (registry codes).
    Cross-field: passwords must match — emits a confirm_password field error
    with code PASSWORD_MISMATCH. On success confirm_password is popped
    before the service call (it is never persisted).
    """
    
    full_name = serializers.CharField(
        max_length=255,
        error_messages={"blank": _("Full name is required.")},
    )
    email = serializers.EmailField(
        error_messages={
            "blank": _("Email address is required."),
            "invalid": _("Enter a valid email address."),
        }
    )
    password = serializers.CharField(
    write_only=True,
    min_length=settings.PASSWORD_MIN_LENGTH,
    error_messages={
        "blank": _("Password is required."),
        "min_length": _("Password must be at least {min_length} characters."),
    },
    )
    confirm_password = serializers.CharField(
        write_only=True,
        error_messages={"blank": _("Please confirm your password.")},
    )

    def validate_email(self, value: str) -> str:
        return validate_email_format(value)

    def validate_full_name(self, value: str) -> str:
        return validate_full_name(value)

    def validate_password(self, value: str) -> str:
        return validate_strong_password(value)

    def validate(self, attrs: dict) -> dict:
                # Similarity check needs the email, which is only available here.
        try:
            validate_strong_password(
                attrs["password"],
                user=User(email=attrs["email"]),
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        try:
            validate_passwords_match(attrs["password"], attrs["confirm_password"])
        except DjangoValidationError:
            raise serializers.ValidationError(
                {
                    "confirm_password": ErrorDetail(
                        _("Passwords do not match."),
                        code=ErrorCode.PASSWORD_MISMATCH,
                    )
                }
            )
        attrs.pop("confirm_password")
        return attrs



# ─── Login Serializer ─────────────────────────────────────────────────────────
# apps/accounts/serializers.py  (Login section — add after RegisterSerializer)
# ─── Login ─────────────────────────────────────────────────────────────────────

class LoginSerializer(serializers.Serializer):
    """
    Validate login input format only.

    Responsibility:
        Data Translation and Format Compliance ONLY.
        Normalizes email, ensures fields are present and non-blank.

        Credential checking (authenticate, is_active, is_verified)
        is business logic — it belongs in the service layer.
        Serializer has no knowledge of authentication outcome.

    Fields:
        email:    Normalized to lowercase + stripped.
        password: Write-only, required.
    """

    email = serializers.EmailField(
        error_messages={
            "blank": _("Email address is required."),
            "invalid": _("Enter a valid email address."),
        }
    )
    password = serializers.CharField(
        write_only=True,
        error_messages={"blank": _("Password is required.")},
    )
    remember_me = serializers.BooleanField(
        required=False,
        default=False,
    )

    def validate_email(self, value: str) -> str:
        return clean_email(value)

