# apps/accounts/services/auth.py
from __future__ import annotations

import logging
from typing import Any


from django.contrib.auth import get_user_model

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from django.conf import settings

from apps.core.error_codes import ErrorCode
from apps.core.exceptions import DomainError



logger = logging.getLogger("apps.accounts")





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


def refresh_access_token(
    *,
    refresh_token: str | None,
) -> dict[str, Any]:
    """
    Validate refresh token and issue new access token.

    Handles optional token rotation if ROTATE_REFRESH_TOKENS is enabled.

    Args:
        refresh_token: Raw token string from cookie.

    Returns:
        dict with keys:
            access:           New access token string.
            new_refresh:      New RefreshToken instance if rotated, else None.
            rotation_enabled: bool — True if rotation happened.

    Raises:
        DomainError: No token provided (401).
        DomainError: Token invalid or expired (401).
        DomainError: User not found for token claim (401).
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
    except Exception:
        logger.exception("Unexpected error during token validation on refresh")
        raise DomainError(
            "An unexpected error occurred. Please try again later.",
            code=ErrorCode.SERVER_ERROR,
            status_code=400,
        )

    # ── Token rotation (optional) ──────────────────────────────────────────────
    rotation_enabled = settings.SIMPLE_JWT.get("ROTATE_REFRESH_TOKENS", False)
    new_refresh = None

    if rotation_enabled:
        try:
            user_id = token["user_id"]
            log_context["user_id"] = user_id

            UserModel = get_user_model()
            user = UserModel.objects.get(id=user_id)

            token.blacklist()
            new_refresh = RefreshToken.for_user(user)

            logger.info(
                "Refresh token rotated successfully",
                extra=log_context,
            )

        except UserModel.DoesNotExist:
            logger.error(
                "Token rotation failed — user not found for token claim",
                extra={"user_id": token.get("user_id")},
            )
            raise DomainError(
                "Session is no longer valid. Please log in again.",
                code=ErrorCode.TOKEN_INVALID,
                status_code=400,
            )

        except Exception:
            # Rotation failed but new access token was already generated.
            # Client can continue until next refresh cycle.
            # Log for investigation — do not fail the request.
            logger.exception(
                "Unexpected error during refresh token rotation",
                extra=log_context,
            )

    return {
        "access": new_access,
        "new_refresh": new_refresh,
        "rotation_enabled": rotation_enabled,
    }