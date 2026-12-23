"""DRF exception dispatch and HTTP response construction.

Error-shape normalization lives in ``error_formatters.py``. This module owns
transport concerns only: choosing the exception path, logging/monitoring once,
preserving DRF headers, and building the shared outer response envelope.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone as dt_timezone
from typing import Any, Callable

from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.core.exceptions import BaseAppError
from .error_formatters import (
    exception_summary,
    format_app_error_problem,
    format_drf_problem,
    format_unhandled_problem,
    format_validation_problem,
    resolve_error_family,
    status_to_message,
)

logger = logging.getLogger(__name__)


# ─── Monitoring registry ──────────────────────────────────────────────────────

_monitors: list[Callable[[Exception], None]] = []


def register_monitor(fn: Callable[[Exception], None]) -> None:
    """Register an exception monitor (for example, Sentry)."""
    if fn not in _monitors:
        _monitors.append(fn)


def _notify_monitors(exc: Exception) -> None:
    for monitor in _monitors:
        try:
            monitor(exc)
        except Exception as monitor_exc:
            logger.error("Monitor failed: %s", monitor_exc, exc_info=True)


def _log_app_error(exc: BaseAppError, request_id: str | None) -> None:
    if exc.internal:
        logger.debug(
            "%s internal context [%s]: %s",
            type(exc).__name__,
            exc.code,
            exc.internal,
            extra={"request_id": request_id},
        )

    if exc.notify:
        _notify_monitors(exc)
        logger.error(
            "%s: %s [code=%s, status=%s]",
            type(exc).__name__,
            exc.message,
            exc.code,
            exc.status_code,
            exc_info=True,
            extra={"request_id": request_id},
        )
    else:
        logger.warning(
            "%s: %s [code=%s, status=%s]",
            type(exc).__name__,
            exc.message,
            exc.code,
            exc.status_code,
            extra={"request_id": request_id},
        )


def _log_drf_error(exc: Exception, status_code: int, request_id: str | None) -> None:
    if status_code >= 500:
        _notify_monitors(exc)
        logger.error(
            "Server error via DRF handler [%s] %s",
            status_code,
            type(exc).__name__,
            exc_info=True,
            extra={"request_id": request_id},
        )
    else:
        logger.warning(
            "Client error handled [%s] %s",
            status_code,
            type(exc).__name__,
            extra={"request_id": request_id},
        )


def _build_response(
    *,
    status_code: int,
    errors: dict[str, Any],
    request_id: str | None,
    request: Request | None = None,
    headers: dict[str, str] | None = None,
    message: str | None = None,
) -> Response:
    """Build the unchanged outer envelope around the normalized problem."""
    meta: dict[str, Any] = {"request_id": request_id}

    # Pass the request for every exception path so metadata does not depend on
    # whether the raised exception was application-defined or DRF-native.
    rate_info = getattr(request, "_rate_limit_info", None) if request else None
    if rate_info:
        meta["rateLimit"] = {
            "limit": rate_info["limit"],
            "remaining": rate_info["remaining"],
            "resetAt": datetime.fromtimestamp(
                rate_info["reset_at"], tz=dt_timezone.utc
            ).isoformat(),
        }

    response = Response(
        {
            "success": False,
            "message": message or status_to_message(status_code),
            "data": None,
            "errors": errors,
            "meta": meta,
        },
        status=status_code,
    )
    if headers:
        for key, value in headers.items():
            response[key] = value
    return response


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """Normalize DRF exceptions and unexpected failures into the API envelope."""
    request: Request | None = context.get("request")
    request_id: str | None = getattr(request, "id", None)

    # 1. Application exceptions have their own public status/message/code and
    # are formatted before DRF's handler is consulted.
    if isinstance(exc, BaseAppError):
        _log_app_error(exc, request_id)
        return _build_response(
            status_code=exc.status_code,
            errors=format_app_error_problem(exc, request_id=request_id),
            request_id=request_id,
            request=request,
            message=exc.message,
        )

    # 2. Let DRF handle its recognized APIException and Django exception types.
    drf_response = exception_handler(exc, context)
    if drf_response is not None:
        status_code = drf_response.status_code
        family_code = resolve_error_family(exc, status_code)
        outer_message = exception_summary(exc, drf_response.data, status_code)

        if isinstance(exc, ValidationError):
            problem = format_validation_problem(
                drf_response.data,
                status_code=status_code,
                detail=outer_message,
                error_code=family_code,
                request_id=request_id,
            )
        else:
            problem = format_drf_problem(
                drf_response.data,
                status_code=status_code,
                error_code=family_code,
                detail=outer_message,
                request_id=request_id,
            )

        _log_drf_error(exc, status_code, request_id)
        return _build_response(
            status_code=status_code,
            errors=problem,
            request_id=request_id,
            request=request,
            headers=dict(drf_response.items()),
            message=outer_message,
        )

    # 3. Anything DRF does not recognize is a generic 500. Exception text and
    # traceback remain in server-side logs/monitoring only, never in the body.
    _notify_monitors(exc)
    logger.error(
        "Unhandled exception [%s]",
        type(exc).__name__,
        exc_info=True,
        extra={"request_id": request_id},
    )
    return _build_response(
        status_code=500,
        errors=format_unhandled_problem(status_code=500, request_id=request_id),
        request_id=request_id,
        request=request,
    )
