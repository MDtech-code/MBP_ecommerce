"""Shared response-metadata builders."""

from datetime import datetime, timezone
from typing import Any


def build_rate_limit_meta(request: Any) -> dict[str, Any] | None:
    """Build public rate-limit metadata from the current request."""
    rate_info = getattr(request, "_rate_limit_info", None)
    if not rate_info:
        return None

    return {
        "limit": rate_info["limit"],
        "remaining": rate_info["remaining"],
        "resetAt": datetime.fromtimestamp(
            rate_info["reset_at"],
            tz=timezone.utc,
        ).isoformat(),
    }