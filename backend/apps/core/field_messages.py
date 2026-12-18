# apps/core/field_messages.py
"""
Centralized registry of field-level validation messages (serializer error_messages).

Rules:
    - Every field error message must come from here. No string literals in serializers.
    - Same wording means same constant. Reuse an existing one before adding a new one.
    - Names are SCREAMING_SNAKE_CASE. Group constants by domain with a comment block.
    - Change wording here only. Translation IDs follow the text.
    - Never delete a constant. Deprecate it with a comment instead.
"""

from django.utils.translation import gettext_lazy as _


class FieldMessage:

    # ── Shared: email ─────────────────────────────────────────────────────────
    REQUIRED_EMAIL              = _("Email address is required.")
    INVALID_EMAIL               = _("Enter a valid email address.")

    # ── Shared: name ──────────────────────────────────────────────────────────
    REQUIRED_FULL_NAME          = _("Full name is required.")

    # ── Shared: password ──────────────────────────────────────────────────────
    REQUIRED_PASSWORD           = _("Password is required.")
    REQUIRED_CONFIRM_PASSWORD   = _("Please confirm your password.")
    PASSWORD_MIN_LENGTH         = _("Password must be at least {min_length} characters.")

    # ── Auth: tokens ──────────────────────────────────────────────────────────
    REQUIRED_TOKEN              = _("Token is required.")
    REQUIRED_VERIFICATION_TOKEN = _("Verification token is required.")
    INVALID_VERIFICATION_TOKEN  = _("Invalid verification token.")
    INVALID_RESET_TOKEN         = _("Invalid reset token.")

    # ── Social auth ───────────────────────────────────────────────────────────
    REQUIRED_PROVIDER           = _("Provider is required.")