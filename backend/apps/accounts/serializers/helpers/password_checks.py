# apps/accounts/serializers/password_checks.py
from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from apps.accounts.validators import validate_passwords_match
from apps.core.error_codes import ErrorCode


def check_password_confirmation(attrs: dict) -> dict:
    """Map a password mismatch onto confirm_password. Pop it on success."""
    try:
        validate_passwords_match(attrs["password"], attrs["confirm_password"])
    except DjangoValidationError as exc:
        raise serializers.ValidationError(
            {
                "confirm_password": ErrorDetail(
                    exc.messages[0],
                    code=ErrorCode.PASSWORD_MISMATCH,
                )
            }
        )
    attrs.pop("confirm_password")
    return attrs