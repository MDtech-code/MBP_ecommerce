# apps/accounts/views/auth.py
#
# Reviewed auth views: Register · Login · Logout · Token Refresh.
# Moved verbatim from the old apps/accounts/views.py — dead code, comments
# and print statements are intentionally left untouched.
from __future__ import annotations

import logging
import time

from django.utils.translation import gettext_lazy as _
from django.contrib.auth.signals import user_logged_in, user_logged_out

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api.views import BaseAPIView
from apps.core.exceptions import DomainError
from apps.core.permissions import IsNotAuthenticated
from apps.core.timing import normalize_response_time
from apps.core.throttles import CustomAnonRateThrottle
from apps.common.utils.email_utils import mask_email
from apps.core.utils.csrf_cookie import clear_csrf_cookie

from apps.accounts.throttles import RegisterEmailRateThrottle
from apps.accounts.utils.cookie_utils import (
    REFRESH_COOKIE_NAME,
    set_refresh_cookie,
    clear_refresh_cookie,
    set_email_cookie,
    set_session_refresh_cookie,
)
from apps.accounts.utils.ip_utils import get_client_ip, get_user_agent
from apps.accounts.serializers import (
    RegisterSerializer,
    LoginSerializer,
    UserSerializer,
)
from apps.accounts.services import (
    register_user,
    login_user,
    logout_user,
    refresh_access_token,
)


# Same logger name as the old apps/accounts/views.py so log records keep
# their existing "name" field after the split.
logger = logging.getLogger("apps.accounts.views")


#! ─── Register ──────────────────────────────────────────────────────────────────

class RegisterView(BaseAPIView):


    permission_classes = [IsNotAuthenticated]
    throttle_classes = [CustomAnonRateThrottle,RegisterEmailRateThrottle]
    serializer_class = RegisterSerializer

    def post(self, request: Request) -> Response:

        log_context = {"request_id": request.id}
        start=time.monotonic()
        print(request.data,type(request.data))
        serializer = self.get_serializer(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Registration validation failed",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Registration failed."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = register_user(**serializer.validated_data)
        except DomainError as exc:
            normalize_response_time(start)
            return self.app_error_response(exc=exc)

        logger.info(
            "New user registered successfully",
            extra={**log_context, "user_id": user.id, "email": mask_email(user.email)},
        )

        response= self.created_response(
            message=_(
                "Account created successfully. "
                "Please check your email to verify your account."
            ),
        )
        set_email_cookie(response,user.email)
        return response


#! ─── Login ─────────────────────────────────────────────────────────────────────

class LoginView(BaseAPIView):
    """
    POST /api/accounts/login/

    Authenticate user and issue JWT tokens.

    Token delivery:
        Access token:  returned in response body (short-lived).
        Refresh token: set in HttpOnly Secure SameSite=Lax cookie
                       scoped to /api/accounts/token/refresh/
                       — never accessible to JavaScript.

    Permissions:
        IsNotAuthenticated — already-authenticated users are blocked.

    Success (200):
        Returns access token + serialized user data.

    Errors:
        400 — Invalid credentials, inactive account, unverified email.
        403 — Already authenticated.
    """

    permission_classes = [IsNotAuthenticated]
    #throttle_classes   = [CustomAnonRateThrottle, LoginEmailRateThrottle]
    serializer_class = LoginSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Login validation failed",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Invalid email or password."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Extract IP and user agent here — view owns request object.
        # Passed as plain strings to service — service stays transport-agnostic.
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)

        # Service raises DomainError for all failure conditions.
        # Global exception handler converts to correct response.
        result = login_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            ip_address=ip_address,
            user_agent=user_agent,
            remember_me=serializer.validated_data.get("remember_me", False),
        )

        user = result["user"]

        
        user_logged_in.send(
            sender=user.__class__,
            request=request,
            user=user,
        )

        logger.info(
            "User logged in successfully",
            extra={**log_context, "user_id": user.id},
        )

        response = self.success_response(
            data={
                "access": result["access"],
                "user": UserSerializer(user).data,
            },
            message=_("Login successful."),
        )

        if result["remember_me"]:
            set_refresh_cookie(response, result["refresh"])          # 7 days
        else:
            set_session_refresh_cookie(response, result["refresh"])  # tab close
        return response


#! ─── Logout ────────────────────────────────────────────────────────────────────

class LogoutView(BaseAPIView):
    """
    POST /api/accounts/logout/

    Blacklist the refresh token and clear the HttpOnly cookie.

    Idempotent — always returns 200 regardless of cookie state.

    Permissions:
        IsAuthenticated — must be logged in to log out.

    Success (200):
        Cookie cleared, token blacklisted if present and valid.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)

        # Service handles all token blacklist logic — never raises.
        logout_user(
            refresh_token=refresh_token,
            user=request.user,
        )

        # Django auth signal — HTTP context signal, belongs in view.
        user_logged_out.send(
            sender=request.user.__class__,
            request=request,
            user=request.user,
        )

        logger.info(
            "User logged out successfully",
            extra=log_context,
        )

        response = self.success_response(
            message=_("Logged out successfully."),
        )
        clear_refresh_cookie(response)
        clear_csrf_cookie(response)
        return response


#! ─── Token Refresh ─────────────────────────────────────────────────────────────
class TokenRefreshView(BaseAPIView):
    """
    POST /api/accounts/token/refresh/

    Issue a new access token using the refresh token from the HttpOnly cookie.

    Rotation behaviour (controlled by SIMPLE_JWT.ROTATE_REFRESH_TOKENS):
        Enabled:  old token blacklisted, new one set in cookie.
        Disabled: same token remains valid until natural expiry.

    Permissions:
        AllowAny — auth state determined by cookie itself.

    Success (200):
        Returns new access token in response body.

    Errors:
        400 — No cookie, token invalid, token expired, user deleted.
        429 — Per-IP rate limit (meta.rateLimit carries resetAt).
    """

    permission_classes = [AllowAny]
    throttle_classes   = [CustomAnonRateThrottle]

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}

        refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)

        # Service raises DomainError for all invalid states.
        # Global exception handler converts to correct response.
        result = refresh_access_token(refresh_token=refresh_token)

        response = self.success_response(
            data={"access": result["access"]},
            message=_("Token refreshed successfully."),
        )

        # If rotation happened — set new refresh cookie.
        # If rotation disabled — cookie unchanged.
        if result["rotation_enabled"] and result["new_refresh"]:
            set_refresh_cookie(response, result["new_refresh"])
        elif result["rotation_enabled"] and not result["new_refresh"]:
            # Rotation was attempted but failed (user deleted etc.)
            # Cookie already cleared by service raising DomainError.
            # This branch is unreachable in normal flow but guards
            # against future logic changes.
            clear_refresh_cookie(response)
            clear_csrf_cookie(response)

        logger.info(
            "Token refreshed successfully",
            extra=log_context,
        )

        return response
