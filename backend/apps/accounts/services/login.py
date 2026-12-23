# apps/accounts/services/login.py
from __future__ import annotations

import logging
from typing import Any

from django.contrib.auth import authenticate


from ._auth_session import issue_auth_session
from apps.core.error_codes import ErrorCode
from apps.core.exceptions import DomainError, InternalServerError
from apps.common.utils.email_utils import mask_email

from apps.accounts.helpers import log_login_activity,assert_user_is_active

logger = logging.getLogger(__name__)






def login_user(
    *,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str,
    remember_me: bool = False,
) -> dict[str, Any]:
    """
    Authenticate user and generate JWT tokens.

    Responsibility:
        - Authenticate credentials
        - Check account is active
        - Check email is verified
        - Log login activity (success and failure)
        - Generate and return access + refresh tokens

    Why ip_address and user_agent as arguments?
        Service layer has zero dependency on request object.
        View extracts these before calling service and passes
        as plain strings — keeps service transport-agnostic
        and independently testable without HTTP context.
        
    Session classes:
        remember_me=False → refresh lives the settings default (1 day).
        remember_me=True  → refresh lives 7 days and carries the
        remember_me claim; token rotation preserves the class.

    Flow:
        1. Authenticate credentials via Django authenticate()
        2. Check is_active
        3. Check is_verified
        4. Log activity
        5. Generate JWT tokens

    Args:
        email:      Normalized email from serializer.
        password:   Plain-text password from serializer.
        ip_address: Client IP extracted from request by view.
        user_agent: User agent string extracted from request by view.

    Returns:
        dict with keys:
            user:    Authenticated User instance.
            access:  Access token string.
            refresh: RefreshToken instance (for cookie).

    Raises:
        DomainError: Invalid credentials (400).
        DomainError: Account inactive (400).
        DomainError: Email not verified (400).
        InternalServerError: Unexpected failure while issuing the token session (500).
    """
    masked_email = mask_email(email)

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
            extra={"email": masked_email, "ip_address": ip_address},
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
            extra={"user_id": user.id, "email": masked_email},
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
            extra={"user_id": user.id, "email": masked_email},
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
        # Token issuance is an infrastructure failure, not a client/domain error.
        # Let the global handler log, monitor, and format this as an HTTP 500.
        raise InternalServerError(
            "An unexpected error occurred. Please try again later.",
            code=ErrorCode.SERVER_ERROR,
            internal={"operation": "issue_auth_session", "user_id": user.id},
        ) from exc

    logger.info(
        "User logged in successfully",
        extra={"user_id": user.id, "email": masked_email},
    )

    return  session