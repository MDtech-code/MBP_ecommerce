# apps/accounts/services/token_refresh.py
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from django.conf import settings
from django.db import transaction

from apps.core.error_codes import ErrorCode
from apps.core.exceptions import DomainError, InternalServerError
from apps.accounts.utils import is_remember_me,apply_session_class
from apps.accounts.selectors.user_selectors import get_user_by_id

logger = logging.getLogger(__name__)


def refresh_access_token(*, refresh_token: str | None) -> dict[str, Any]:
    """
    Validate refresh token and issue new access token.

    Handles optional token rotation if ROTATE_REFRESH_TOKENS is enabled.

    Session classes:
        The remember_me claim rides in the token. A remember-me login
        rotates into another 7-day token (claim + lifetime re-applied);
        a normal login stays at the settings default (1 day).

    Args:
        refresh_token: Raw token string from cookie.

    Returns:
        dict with keys:
            access:           New access token string.
            new_refresh:      New RefreshToken instance if rotated, else None.
            rotation_enabled: bool — True if rotation happened.

    Raises:
        DomainError: No token provided (400).
        DomainError: Token invalid or expired (400).
        DomainError: User not found for token claim (400).
        InternalServerError: Unexpected token validation or rotation failure (500).
    """
    log_context = {}

    # ── No cookie present ──────────────────────────────────────────────────────
    if not refresh_token:
        logger.warning("Token refresh attempted with no refresh cookie")
        raise DomainError(
            "Refresh token not found.",
            code=ErrorCode.TOKEN_INVALID,
            status_code=400,
        )

    # ── Validate token ─────────────────────────────────────────────────────────
    try:
        token = RefreshToken(refresh_token)
        new_access = str(token.access_token)
    except TokenError as exc:
        logger.warning(
            "Token refresh failed — invalid or expired token",
            extra={"reason": str(exc)},
        )
        raise DomainError(
            "Session expired. Please log in again.",
            code=ErrorCode.TOKEN_EXPIRED,
            status_code=400,
        )
    except Exception as exc:
        raise InternalServerError(
            "An unexpected error occurred. Please try again later.",
            code=ErrorCode.SERVER_ERROR,
            internal={"operation": "refresh_token_validation"},
        ) from exc

    # ── Token rotation (optional) ──────────────────────────────────────────────
    rotation_enabled = settings.SIMPLE_JWT.get("ROTATE_REFRESH_TOKENS", False)
    new_refresh = None

    if rotation_enabled:
        try:
            user_id = token["user_id"]
            log_context["user_id"] = user_id

            # Selector owns the query — None = user gone (deleted account).
            user = get_user_by_id(user_id)

            if user is None:
                logger.error(
                    "Token rotation failed — user not found for token claim",
                    extra={"user_id": token.get("user_id")},
                )
                raise DomainError(
                    "Session is no longer valid. Please log in again.",
                    code=ErrorCode.TOKEN_INVALID,
                    status_code=400,
                )

            # Create/persist the replacement before consuming the old token,
            # in one transaction. A failed rotation must leave the old token
            # usable rather than strand the client without either token.
            with transaction.atomic():
                new_refresh = RefreshToken.for_user(user)

                # Preserve the session class: a remember-me login rotates into
                # another 7-day token (claim re-applied); a normal login stays
                # at the settings default (1 day).
                apply_session_class(new_refresh, remember_me=is_remember_me(token))
                token.blacklist()

            logger.info(
                "Refresh token rotated successfully",
                extra=log_context,
            )

        except DomainError:
            raise

        except Exception as exc:
            # A successful access-token calculation is not enough to report
            # rotation success: the refresh-cookie contract must remain atomic
            # from the client's perspective.
            raise InternalServerError(
                "An unexpected error occurred. Please try again later.",
                code=ErrorCode.SERVER_ERROR,
                internal={
                    "operation": "refresh_token_rotation",
                    **log_context,
                },
            ) from exc

    return {
        "access": new_access,
        "new_refresh": new_refresh,
        "rotation_enabled": rotation_enabled,
        "remember_me": is_remember_me(token),
    }