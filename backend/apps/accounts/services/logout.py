# apps/accounts/services/logout.py
from __future__ import annotations

import logging


from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken




logger = logging.getLogger(__name__)





def logout_user(*, refresh_token: str | None, user) -> None:
    """
    Blacklist refresh token on logout.

    Non-fatal by design:
        Missing, expired, or already-invalid tokens are not errors.
        Cookie is always cleared by the view regardless of outcome here.

    Args:
        refresh_token: Raw token string from cookie. None if cookie missing.
        user:          Authenticated User instance from request.
    """
    log_context = {"user_id": user.id}

    if not refresh_token:
        logger.warning(
            "Logout called with no refresh token cookie",
            extra=log_context,
        )
        return

    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
        logger.info(
            "Refresh token blacklisted on logout",
            extra=log_context,
        )
    except TokenError:
        # Already expired or invalid — not an error condition.
        # Cookie will still be cleared by view.
        logger.warning(
            "Logout called with already-invalid refresh token — "
            "cookie will still be cleared",
            extra=log_context,
        )
    except Exception:
        # Unexpected failure — log but do not raise.
        # Partial logout is better than broken auth state.
        logger.exception(
            "Unexpected error during token blacklist on logout",
            extra=log_context,
        )


