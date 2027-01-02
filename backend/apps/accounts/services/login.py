# apps/accounts/services/login.py

"""
Authenticate a user and issue an auth session.
Takes ip_address/user_agent as plain strings so the service stays
independent of the HTTP request.
"""
from __future__ import annotations

import logging
from typing import Any

from django.contrib.auth import authenticate

from apps.accounts.helpers import log_login_activity,assert_user_is_active

from apps.core.error_codes import ErrorCode
from apps.core.exceptions import DomainError, InternalServerError



from ._auth_session import issue_auth_session


logger = logging.getLogger(__name__)






def login_user(
    *,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str,
    remember_me: bool = False,
) -> dict[str, Any]:
   

    def _record_attempt(*, was_successful: bool, user=None, failure_reason: str = "") -> None:
        log_login_activity(
            email=email,
            was_successful=was_successful,
            ip_address=ip_address,
            user_agent=user_agent,
            user=user,
            failure_reason=failure_reason,
        )

    # ── Step 1: Authenticate credentials ───────────────────────────────────────
    user = authenticate(username=email, password=password)

    if user is None:
        _record_attempt(
            was_successful=False,
            failure_reason=ErrorCode.INVALID_CREDENTIALS,
        )
        logger.warning(
            "Login failed — invalid credentials",
            extra={"email": email, "ip_address": ip_address},
        )
        raise DomainError(
            "Invalid email or password.",
            code=ErrorCode.INVALID_CREDENTIALS,
            status_code=400,
        )

    # ── Step 2: Account active check ───────────────────────────────────────────
    try:
        assert_user_is_active(user)
    except DomainError:
        _record_attempt(
            was_successful=False,
            user=user,
            failure_reason=ErrorCode.ACCOUNT_INACTIVE,
        )
        logger.warning(
            "Login failed — account inactive",
            extra={"user_id": user.id, "email": email},
        )
        raise

    # ── Step 3: Email verified check ───────────────────────────────────────────
    if not user.is_verified:
        _record_attempt(
            was_successful=False,
            user=user,
            failure_reason=ErrorCode.EMAIL_NOT_VERIFIED,
        )
        logger.warning(
            "Login failed — email not verified",
            extra={"user_id": user.id, "email": email},
        )
        raise DomainError(
            "Please verify your email address before logging in.",
            code=ErrorCode.EMAIL_NOT_VERIFIED,
            status_code=400,
        )

    # ── Step 4: Log successful login ───────────────────────────────────────────
    _record_attempt(
        was_successful=True,
        user=user,
    )

    # ── Step 5: Generate JWT tokens ────────────────────────────────────────────
    try:
        session = issue_auth_session(user=user,remember_me=remember_me)
    except Exception as exc:
        raise InternalServerError(
            "An unexpected error occurred. Please try again later.",
            code=ErrorCode.SERVER_ERROR,
            internal={"operation": "issue_auth_session", "user_id": user.id},
        ) from exc

    logger.info(
        "User logged in successfully",
        extra={"user_id": user.id, "email": email},
    )

    return  session