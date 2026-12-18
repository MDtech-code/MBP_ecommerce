# apps/accounts/views/social_auth.py
#
# Reviewed social-auth view: SocialAuthView (Google / Facebook via registry).
# Moved verbatim from the old apps/accounts/views.py — dead code, comments
# and print statements are intentionally left untouched.
from __future__ import annotations

import logging

from django.utils.translation import gettext_lazy as _

from rest_framework import status
from rest_framework.request import Request
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.api.views import BaseAPIView
from apps.core.permissions import IsNotAuthenticated

from apps.accounts.auth_strategies.registry import auth_strategy_registry
from apps.accounts.services.social_auth import login_or_register_social_user
from apps.accounts.utils.cookie_utils import set_refresh_cookie
from apps.accounts.utils import apply_session_class,attach_refresh_cookie
from apps.accounts.helpers import log_login_activity
from apps.accounts.utils.ip_utils import get_client_ip, get_user_agent
from apps.accounts.serializers import (
    SocialAuthSerializer,
    UserSerializer,
)


logger = logging.getLogger(__name__)


#! ─── Social login ─────────────────────────────────────────────────────

class SocialAuthView(BaseAPIView):
    """
    POST /api/accounts/auth/social/

    Universal social authentication endpoint.
    One URL handles all providers — provider determined by request body.

    Request:
        {
            "provider": "google" | "facebook",
            "token":    "<token_from_frontend>"
        }

    Success 200:
        {
            "access":  "<jwt_access_token>",
        }
        The refresh token is set in an HttpOnly cookie, never in the body.

    Errors:
        400 — Missing fields, invalid token, unsupported provider,
              email not provided by Facebook, account inactive.
    """

    permission_classes = [IsNotAuthenticated]
    throttle_classes   = [AnonRateThrottle]
    serializer_class   = SocialAuthSerializer

    def post(self, request: Request):
        log_context = {"request_id": getattr(request, "id", None)}

        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            logger.warning(
                "Social auth failed — invalid request data",
                extra={**log_context, "errors": serializer.errors},
            )
            return self.error_response(
                message=_("Invalid request."),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        provider    = serializer.validated_data["provider"]
        token       = serializer.validated_data["token"]
        strategy    = auth_strategy_registry.get(provider)
        social_data = strategy.authenticate(token)
        ip_address  = get_client_ip(request)
        user_agent  = get_user_agent(request)
        user        = login_or_register_social_user(social_data,ip_address=ip_address,user_agent=user_agent)
        remember_me = serializer.validated_data.get("remember_me", False)
        refresh = RefreshToken.for_user(user)
        apply_session_class(refresh, remember_me=remember_me)

        # Success audit: same record the email login writes.
        log_login_activity(
            email=user.email,
            was_successful=True,
            ip_address=ip_address,
            user_agent=user_agent,
            user=user,
            failure_reason="",
        )

        logger.info(
            "Social auth success",
            extra={
                **log_context,
                "provider": provider,
                "user_id":  user.id,
            },
        )

        # ── Build response — mirrors email/password login exactly ──────────────
        response = self.success_response(
            data={"access": str(refresh.access_token),"user": UserSerializer(user).data,},
            
            message=_("Authentication successful."),
        )

        # Refresh token in HttpOnly cookie — never in response body
        attach_refresh_cookie(response, refresh, remember_me=remember_me)

        return response
