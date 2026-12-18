# apps/accounts/views/email_verification.py
#
# Reviewed email-verification views: Verify Email · Resend Verification.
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
from apps.core.utils.csrf_cookie import clear_csrf_cookie

from apps.accounts.throttles import ResendEmailRateThrottle
from apps.accounts.utils.cookie_utils import clear_email_cookie
from apps.accounts.serializers import (
    EmailVerificationSerializer,
    ResendVerificationSerializer,
)
from apps.accounts.services import verify_email, resend_verification


logger = logging.getLogger(__name__)


#! ─── Verify Email ──────────────────────────────────────────────────────────────

class VerifyEmailView(BaseAPIView):
    """
    POST /api/accounts/verify-email/

    Permissions:
        AllowAny — token itself is the authentication mechanism.

    Success (200):
        Email verified — "Email verified successfully. You can now log in."
        Already verified — "Email already verified. You can log in."

    Errors:
        400 — Invalid format, token not found, expired, already used.
    """

    permission_classes = [AllowAny]
    serializer_class = EmailVerificationSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}

        serializer = self.serializer_class(data=request.data)


        invalid = self.validate_request_or_400(
            serializer,
            request=request,
            logger=logger,
            log_message="Email verification failed — invalid token format",
            message=_("Invalid token."),
        )
        if invalid is not None:
            return invalid

        if not serializer.is_valid():
            logger.warning(
                "Email verification failed — invalid token format",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Invalid token."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        token_value = serializer.validated_data["token"]

        # Service raises DomainError for all invalid token states.
        # Global exception handler converts it to the correct response.
        # Returns True (verified now) or False (already verified).
        just_verified = verify_email(token_value=token_value)

        if just_verified:
            return self.success_response(
                message=_("Email verified successfully. You can now log in."),
            )

        response=self.success_response(
            message=_("Email already verified. You can log in."),
        )
        clear_email_cookie(response)
        clear_csrf_cookie(response)
        return response


#! ─── Resend Verification ───────────────────────────────────────────────────────

class ResendVerificationView(BaseAPIView):
    """
    POST /api/accounts/resend-verification/

    Security:
        Always returns the same 200 response regardless of whether
        the email exists or is already verified.
        Prevents email enumeration attacks.

    Permissions:
        AllowAny — unauthenticated users need this to recover
        from lost or expired verification emails.

    Success (200):
        Always returned. See security note above.

    Errors:
        400 — Invalid email format only.
    """

    permission_classes = [AllowAny]
    # throttle_classes = [CustomAnonRateThrottle, ResendEmailRateThrottle]
    serializer_class = ResendVerificationSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}
        print(request.data)
        serializer = self.serializer_class(data=request.data)

        invalid = self.validate_request_or_400(
            serializer,
            request=request,
            logger=logger,
            log_message="Resend verification failed — invalid request data",
            message=_("Invalid request."),
        )
        if invalid is not None:
            return invalid

        

        resend_verification(email=serializer.validated_data["email"])

        return self.success_response(
            message=_(
                "If this email is registered and unverified, "
                "a new verification link has been sent."
            ),
        )
