# apps/accounts/serializers/email_verification.py
#
# Reviewed email-verification serializers: Email Verification · Resend Verification.
# Moved verbatim from the old apps/accounts/serializers.py — dead code,
# comments and formatting are intentionally left untouched.
from __future__ import annotations

import logging

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from apps.accounts.validators import clean_email

logger = logging.getLogger(__name__)


#! ─── Email Verification ────────────────────────────────────────────────────────

class EmailVerificationSerializer(serializers.Serializer):
    """
    Validate an email verification token.

    Responsibility:
        Validate UUID format only.
        Token existence and state checks happen in the service layer.
    """

    token = serializers.UUIDField(
        error_messages={
            "invalid": _("Invalid verification token."),
            "blank": _("Verification token is required."),
        }
    )



#! ─── Resend Verification ───────────────────────────────────────────────────────

class ResendVerificationSerializer(serializers.Serializer):
    """
    Validate an email address for verification resend requests.

    Responsibility:
        Normalize and validate email format only.
        User existence and verification state checks happen
        in the service layer — never here — to prevent
        serializer-level email enumeration.
    """

    email = serializers.EmailField(
        error_messages={"blank": _("Email address is required.")}
    )

    def validate_email(self, value: str) -> str:
        return clean_email(value)

