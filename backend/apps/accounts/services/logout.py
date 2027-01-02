# apps/accounts/services/logout.py
from __future__ import annotations

import logging


from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import InternalServerError




logger = logging.getLogger(__name__)





def logout_user(*, refresh_token: str | None, user) -> None:
    """
    Blacklist refresh token on logout.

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
        logger.warning(
            "Logout called with already-invalid refresh token — "
            "cookie will still be cleared",
            extra=log_context,
        )
    except Exception as exc:
        raise InternalServerError.from_exception(exc,internal={"operation":"logout_user",**log_context})
       
        


