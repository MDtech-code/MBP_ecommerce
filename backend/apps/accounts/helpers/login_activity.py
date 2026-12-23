# apps/accounts/helpers/login_activity.py
from __future__ import annotations

import logging

from apps.common.utils.email_utils import mask_email

logger = logging.getLogger(__name__)


def log_login_activity(
    *,
    email: str,
    was_successful: bool,
    ip_address: str | None,
    user_agent: str,
    user=None,
    failure_reason: str = "",
) -> None:
    """
    Create a UserLoginActivity record for every login attempt.

    Helper-layer member: touches a model (not a pure util) but makes no
    business decisions (not a service). Receives ip_address and user_agent
    as plain strings so the service keeps zero dependency on request.

    Never raises — login flow must never break due to audit log failure.

    Args:
        email:          Email submitted in the login form.
        was_successful: True if login succeeded.
        ip_address:     Client IP extracted from request before service call.
        user_agent:     User agent string extracted from request.
        user:           The account the attempt belongs to, when the password
                        was correct (successful login or blocked by an account
                        check). None for wrong-password attempts.
        failure_reason: Short failure code if login failed.
    """
    from apps.accounts.models import UserLoginActivity

    try:
        UserLoginActivity.objects.create(
            user=user,
            email_attempted=email,
            ip_address=ip_address,
            user_agent=user_agent,
            was_successful=was_successful,
            failure_reason=failure_reason,
        )
    except Exception:
        # Never let activity logging break the login flow.
        logger.exception(
            "Failed to write login activity log",
            extra={
                "email": mask_email(email),
                "was_successful": was_successful,
            },
        )
