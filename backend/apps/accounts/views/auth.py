# apps/accounts/views/auth.py
from __future__ import annotations

import logging


from django.utils.translation import gettext_lazy as _
from django.contrib.auth.signals import user_logged_in, user_logged_out


from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api.views import BaseAPIView
from apps.core.error_codes import ErrorCode
from apps.core.exceptions import InternalServerError
from apps.core.permissions import IsNotAuthenticated
from apps.core.throttles import CustomAnonRateThrottle

from apps.common.utils import enumeration_safe

from apps.accounts.utils import attach_refresh_cookie
from apps.accounts.throttles import RegisterEmailRateThrottle, LoginEmailRateThrottle
from apps.accounts.utils import (
    REFRESH_COOKIE_NAME,
    set_email_cookie,
    clear_auth_cookies,
    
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


logger = logging.getLogger(__name__)


# ─── Register ──────────────────────────────────────────────────────────────────

class RegisterView(BaseAPIView):

    permission_classes = [IsNotAuthenticated]
    throttle_classes = [CustomAnonRateThrottle, RegisterEmailRateThrottle]
    serializer_class = RegisterSerializer
    @enumeration_safe()
    def post(self, request: Request) -> Response:

        log_context = {"request_id": request.id}
        serializer = self.get_serializer(data=request.data)

        invalid = self.validate_request_or_400(
            serializer,
            request=request,
            logger=logger,
            log_message="Registration validation failed",
            message=_("Registration failed."),
        )
        if invalid is not None:
            return invalid


        
        user = register_user(**serializer.validated_data)

        logger.info(
            "New user registered successfully",
            extra={**log_context, "user_id": user.id, "email": user.email},
        )

        response= self.created_response(
            message=_(
                "Account created successfully. "
                "Please check your email to verify your account."
            ),
        )
        set_email_cookie(response,user.email)
        return response


# ─── Login ─────────────────────────────────────────────────────────────────────

class LoginView(BaseAPIView):
 
    permission_classes = [IsNotAuthenticated]
    throttle_classes = [CustomAnonRateThrottle, LoginEmailRateThrottle]
    serializer_class = LoginSerializer

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}

        serializer = self.serializer_class(data=request.data)


        invalid = self.validate_request_or_400(
            serializer,
            request=request,
            logger=logger,
            log_message="Login validation failed",
            message=_("Invalid email or password."),
        )
        if invalid is not None:
            return invalid
        
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)
        result = login_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            ip_address=ip_address,
            user_agent=user_agent,
            remember_me=serializer.validated_data.get("remember_me", False)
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

        attach_refresh_cookie(response, result["refresh"], remember_me=result["remember_me"])   
        return response


# ─── Logout ────────────────────────────────────────────────────────────────────

class LogoutView(BaseAPIView):
   
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id, "user_id": request.user.id}

        refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)

       
        logout_user(
            refresh_token=refresh_token,
            user=request.user,
        )

        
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
        clear_auth_cookies(response)
        return response


#! ─── Token Refresh ─────────────────────────────────────────────────────────────
class TokenRefreshView(BaseAPIView):
    
    permission_classes = [AllowAny]
    throttle_classes   = [CustomAnonRateThrottle]

    def post(self, request: Request) -> Response:
        log_context = {"request_id": request.id}

        refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)

        
        result = refresh_access_token(refresh_token=refresh_token)

        response = self.success_response(
            data={"access": result["access"]},
            message=_("Token refreshed successfully."),
        )

        # Rotation is an all-or-error service operation: never report success
        # or clear the cookie if the service did not produce the replacement.
        if result["rotation_enabled"]:
            new_refresh = result["new_refresh"]
            if new_refresh is None:
                raise InternalServerError(
                    "An unexpected error occurred. Please try again later.",
                    code=ErrorCode.SERVER_ERROR,
                    internal={"operation": "refresh_token_response"},
                )
            attach_refresh_cookie(response, new_refresh, remember_me=result["remember_me"])

        logger.info(
            "Token refreshed successfully",
            extra=log_context,
        )

        return response
