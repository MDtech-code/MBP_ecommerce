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
from apps.core.throttles import CustomAnonRateThrottle


from apps.core.api.views import BaseAPIView
from apps.core.permissions import IsNotAuthenticated

from apps.accounts.auth_strategies.registry import auth_strategy_registry
from apps.accounts.services.social_auth import create_social_auth_session
from apps.accounts.utils.cookie_utils import set_refresh_cookie
from apps.accounts.utils import attach_refresh_cookie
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
        502/503/504 — Authentication provider failure or timeout.
    """

    permission_classes = [IsNotAuthenticated]
    throttle_classes   = [CustomAnonRateThrottle]
    serializer_class   = SocialAuthSerializer

    def post(self, request: Request):
        log_context = {"request_id": getattr(request, "id", None)}

        serializer = self.serializer_class(data=request.data)



        invalid = self.validate_request_or_400(
            serializer,
            request=request,
            logger=logger,
            log_message="Social auth failed — invalid request data",
            message=_("Invalid request."),
        )
        if invalid is not None:
            return invalid

        

        provider    = serializer.validated_data["provider"]
        token       = serializer.validated_data["token"]
        strategy    = auth_strategy_registry.get(provider)
        social_data = strategy.authenticate(token)
        ip_address  = get_client_ip(request)
        user_agent  = get_user_agent(request)
        remember_me = serializer.validated_data.get("remember_me", False)
        session = create_social_auth_session(social_data,ip_address=ip_address,user_agent=user_agent,remember_me=remember_me)
        
        user = session["user"]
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
            data={"access": session["access"],"user": UserSerializer(user).data,},
            
            message=_("Authentication successful."),
        )

        # Refresh token in HttpOnly cookie — never in response body
        attach_refresh_cookie(response, session['refresh'], remember_me=remember_me)

        return response
