# apps/accounts/views/password_reset.py
#
# Reviewed password-reset views: Password Reset Request · Password Reset Confirm.
# Moved verbatim from the old apps/accounts/views.py — dead code, comments
# and print statements are intentionally left untouched.
from __future__ import annotations

import logging

from django.utils.translation import gettext_lazy as _

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api.views import BaseAPIView
from apps.core.throttles import CustomAnonRateThrottle

from apps.accounts.throttles import PasswordResetEmailRateThrottle
from apps.accounts.serializers import (
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
)
from apps.accounts.services import request_password_reset, confirm_password_reset


# Same logger name as the old apps/accounts/views.py so log records keep
# their existing "name" field after the split.
logger = logging.getLogger("apps.accounts.views")


# ─── Password Reset Request ────────────────────────────────────────────────────

class PasswordResetRequestView(BaseAPIView):
    """
    POST /api/accounts/password-reset/

    Permissions:
        AllowAny — unauthenticated users need this to recover access.

    Security:
        Always returns same 200 response regardless of email existence.
        Prevents email enumeration attacks.

    Success (200):
        Always returned.
    """

    permission_classes = [AllowAny]
    throttle_classes   = [CustomAnonRateThrottle, PasswordResetEmailRateThrottle]
    serializer_class = PasswordResetRequestSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Password reset request failed — invalid data",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Invalid request."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        request_password_reset(email=serializer.validated_data["email"])

        return self.success_response(
            message=_(
                "If this email is registered, "
                "a password reset link has been sent."
            ),
        )


# ─── Password Reset Confirm ────────────────────────────────────────────────────

class PasswordResetConfirmView(BaseAPIView):
    """
    POST /api/accounts/password-reset/confirm/

    Permissions:
        AllowAny — token itself is the authentication mechanism.

    Success (200):
        Password reset. All existing sessions invalidated.

    Errors:
        400 — Invalid token, expired, already used.
    """

    permission_classes = [AllowAny]
    throttle_classes   = [CustomAnonRateThrottle]
    serializer_class = PasswordResetConfirmSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Password reset confirm failed — validation error",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Password reset failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Service raises DomainError for all invalid token states.
        # Global exception handler converts it to correct response.
        confirm_password_reset(
            token_value=serializer.validated_data["token"],
            new_password=serializer.validated_data["password"],
        )

        return self.success_response(
            message=_("Password reset successfully. Please log in again."),
        )
