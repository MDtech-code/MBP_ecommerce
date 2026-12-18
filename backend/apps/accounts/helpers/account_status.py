# apps/accounts/helpers/account_status.py
# The one place that defines the inactive-account rule and its message.
from __future__ import annotations

from apps.core.error_codes import ErrorCode
from apps.core.exceptions import DomainError

INACTIVE_ACCOUNT_MESSAGE = "Your account has been deactivated. Please contact support."


def assert_user_is_active(user) -> None:
    """Raise the canonical inactive-account error. Every login path calls this."""
    if not user.is_active:
        raise DomainError(
            INACTIVE_ACCOUNT_MESSAGE,
            code=ErrorCode.ACCOUNT_INACTIVE,
            status_code=400,
        )