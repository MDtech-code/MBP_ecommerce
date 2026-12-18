# apps/accounts/serializers/password_reset.py
#
# Reviewed password-reset serializers: Password Reset Request · Password Reset Confirm.
# Moved verbatim from the old apps/accounts/serializers.py — dead code,
# comments and formatting are intentionally left untouched.
from __future__ import annotations

import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ErrorDetail
from rest_framework import serializers
from apps.accounts.validators import clean_email
from django.conf import settings
from apps.core.error_codes import ErrorCode
from .password_checks import check_password_confirmation
from apps.core.field_messages import FieldMessage

from apps.accounts.validators import (
    validate_passwords_match,
    validate_strong_password,
)


logger = logging.getLogger(__name__)


# ─── Password Reset Request ────────────────────────────────────────────────────

class PasswordResetRequestSerializer(serializers.Serializer):
    """
    Validate email address for password reset request.

    Responsibility:
        Normalize and validate email format only.
        User existence check happens in service layer — never here —
        to prevent serializer-level email enumeration.
    """

    email = serializers.EmailField(
        error_messages={"blank": FieldMessage.REQUIRED_EMAIL}
    )

    def validate_email(self, value: str) -> str:
        return clean_email(value)



# ─── Password Reset Confirm ────────────────────────────────────────────────────

class PasswordResetConfirmSerializer(serializers.Serializer):
    """
    Validate token and new password for password reset confirmation.

    Responsibility:
        Validate UUID format, password strength, and password match.
        Token existence and state checks happen in service layer.
    """

    token = serializers.UUIDField(
        error_messages={"invalid": FieldMessage.INVALID_RESET_TOKEN}
    )
    password = serializers.CharField(
    write_only=True,
    min_length=settings.PASSWORD_MIN_LENGTH,
    error_messages={
        "blank": FieldMessage.REQUIRED_PASSWORD,
        "min_length": FieldMessage.PASSWORD_MIN_LENGTH,
    },
)
    confirm_password = serializers.CharField(
        write_only=True,
        error_messages={"blank": FieldMessage.REQUIRED_CONFIRM_PASSWORD},
    )

    def validate_password(self, value: str) -> str:
        return validate_strong_password(value)

    def validate(self, attrs: dict) -> dict:
        return check_password_confirmation(attrs)

