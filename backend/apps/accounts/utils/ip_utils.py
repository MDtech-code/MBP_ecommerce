# apps/accounts/utils/ip_utils.py
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def get_client_ip(request) -> str | None:
    """
    Extract real client IP from request.

    Checks X-Forwarded-For first — handles requests passing through
    Nginx reverse proxy or load balancer.
    Falls back to REMOTE_ADDR for direct connections.

    Args:
        request: Django/DRF request object.

    Returns:
        IP address string or None if not determinable.
    """
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        # X-Forwarded-For can be a comma-separated list.
        # First IP is always the original client.
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def get_user_agent(request) -> str:
    """
    Extract user agent string from request headers.

    Args:
        request: Django/DRF request object.

    Returns:
        User agent string or empty string if not present.
    """
    return request.META.get("HTTP_USER_AGENT", "")


