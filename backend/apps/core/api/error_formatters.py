"""Pure formatters for the public API error contract.

The response envelope lives in the API response builders. This module only
translates application/DRF error information into the object stored at
``envelope.errors``. It performs no logging, monitoring, or HTTP response work.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions as drf_exceptions
from rest_framework.exceptions import ErrorDetail, ValidationError
from rest_framework.settings import api_settings

from apps.core.error_codes import ErrorCode
from apps.core.exceptions import BaseAppError


# The domain is already used by the project for its public support address.
# These are stable identifiers; the corresponding human-readable documentation
# should be published at this path when API documentation is exposed publicly.
_PROBLEM_TYPE_BASE = "https://bikexpress.com/problems"
_INVALID_VIOLATION_CODE = "invalid"

# Broad public problem family -> (type slug, short title). Business-specific
# reason codes belong on individual violations, not in this mapping.
_PROBLEM_TYPES: dict[str, tuple[str, str]] = {
    ErrorCode.VALIDATION_ERROR: ("validation-error", "Validation failed"),
    ErrorCode.BAD_REQUEST: ("bad-request", "Bad request"),
    ErrorCode.AUTHENTICATION_ERROR: ("authentication-error", "Authentication failed"),
    ErrorCode.PERMISSION_ERROR: ("permission-error", "Permission denied"),
    ErrorCode.NOT_FOUND: ("not-found", "Resource not found"),
    ErrorCode.METHOD_NOT_ALLOWED: ("method-not-allowed", "Method not allowed"),
    ErrorCode.NOT_ACCEPTABLE: ("not-acceptable", "Response not acceptable"),
    ErrorCode.UNSUPPORTED_MEDIA_TYPE: ("unsupported-media-type", "Unsupported media type"),
    ErrorCode.RATE_LIMIT_EXCEEDED: ("rate-limit-exceeded", "Too many requests"),
    ErrorCode.CONFLICT_ERROR: ("conflict", "Request conflicts with current state"),
    ErrorCode.DOMAIN_ERROR: ("domain-error", "Request could not be processed"),
    ErrorCode.UNPROCESSABLE_ENTITY_ERROR: (
        "unprocessable-entity",
        "Request cannot be processed",
    ),
    ErrorCode.PARSE_ERROR: ("parse-error", "Request could not be parsed"),
    ErrorCode.SERVER_ERROR: ("server-error", "Internal server error"),
    "infrastructure_error": ("infrastructure-error", "Service unavailable"),
    "internal_server_error": ("server-error", "Internal server error"),
    "bad_gateway_error": ("upstream-error", "Upstream service error"),
    "gateway_timeout_error": ("upstream-timeout", "Upstream service timed out"),
}

_DRF_ERROR_FAMILIES: dict[type[Exception], str] = {
    drf_exceptions.ValidationError: ErrorCode.VALIDATION_ERROR,
    drf_exceptions.ParseError: ErrorCode.PARSE_ERROR,
    drf_exceptions.NotAuthenticated: ErrorCode.AUTHENTICATION_ERROR,
    drf_exceptions.AuthenticationFailed: ErrorCode.AUTHENTICATION_ERROR,
    drf_exceptions.PermissionDenied: ErrorCode.PERMISSION_ERROR,
    drf_exceptions.NotFound: ErrorCode.NOT_FOUND,
    drf_exceptions.MethodNotAllowed: ErrorCode.METHOD_NOT_ALLOWED,
    drf_exceptions.NotAcceptable: ErrorCode.NOT_ACCEPTABLE,
    drf_exceptions.UnsupportedMediaType: ErrorCode.UNSUPPORTED_MEDIA_TYPE,
    drf_exceptions.Throttled: ErrorCode.RATE_LIMIT_EXCEEDED,
}

_DJANGO_ERROR_FAMILIES: dict[type[Exception], str] = {
    Http404: ErrorCode.NOT_FOUND,
    DjangoPermissionDenied: ErrorCode.PERMISSION_ERROR,
}

_ERROR_FAMILY_BY_CLASS: dict[type[Exception], str] = {
    **_DRF_ERROR_FAMILIES,
    **_DJANGO_ERROR_FAMILIES,
}

_STATUS_ERROR_CODES: dict[int, str] = {
    400: ErrorCode.BAD_REQUEST,
    401: ErrorCode.AUTHENTICATION_ERROR,
    403: ErrorCode.PERMISSION_ERROR,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
    406: ErrorCode.NOT_ACCEPTABLE,
    409: ErrorCode.CONFLICT_ERROR,
    415: ErrorCode.UNSUPPORTED_MEDIA_TYPE,
    422: ErrorCode.UNPROCESSABLE_ENTITY_ERROR,
    429: ErrorCode.RATE_LIMIT_EXCEEDED,
    500: ErrorCode.SERVER_ERROR,
    502: ErrorCode.SERVER_ERROR,
    503: ErrorCode.SERVER_ERROR,
    504: ErrorCode.SERVER_ERROR,
}

_STATUS_MESSAGES: dict[int, str] = {
    400: "Invalid request data.",
    401: "Authentication required.",
    403: "You do not have permission to perform this action.",
    404: "The requested resource was not found.",
    405: "Method not allowed.",
    406: "The requested response format is not acceptable.",
    409: "This action conflicts with the current state of the resource.",
    415: "Unsupported media type.",
    422: "Invalid request data.",
    429: "Too many requests. Please slow down.",
    500: "An unexpected error occurred. Please try again later.",
    502: "The upstream service returned an invalid response.",
    503: "The service is temporarily unavailable. Please try again shortly.",
    504: "The upstream service timed out. Please try again shortly.",
}


def status_to_error_code(status_code: int) -> str:
    """Return the public family code used when exception identity is unknown."""
    return _STATUS_ERROR_CODES.get(status_code, ErrorCode.SERVER_ERROR)


def status_to_message(status_code: int) -> str:
    """Return a safe, stable summary for an HTTP status."""
    return _STATUS_MESSAGES.get(status_code, "Request failed.")


def resolve_error_family(exc: Exception, status_code: int) -> str:
    """Resolve a DRF/Django exception family by class, then by HTTP status."""
    for cls in type(exc).__mro__:
        family = _ERROR_FAMILY_BY_CLASS.get(cls)
        if family is not None:
            return family
    return status_to_error_code(status_code)


def app_error_family(exc: BaseAppError) -> str:
    """Resolve a BaseAppError's broad family, separate from its reason code."""
    declared = getattr(type(exc), "default_code", None)
    if declared and declared != ErrorCode.DOMAIN_ERROR:
        return str(declared)

    mapped = status_to_error_code(exc.status_code)
    return ErrorCode.DOMAIN_ERROR if mapped == ErrorCode.BAD_REQUEST else mapped


def exception_summary(exc: Exception, response_data: Any, status_code: int) -> str:
    """Choose a safe outer summary for a DRF-recognized exception.

    Validation errors are summarized rather than stringifying their field map.
    Server-error details are never returned to clients.
    """
    if isinstance(exc, ValidationError) or status_code >= 500:
        return status_to_message(status_code)

    detail = getattr(exc, "detail", None)
    if isinstance(detail, str) and detail:
        return str(detail)

    if isinstance(response_data, Mapping):
        fallback = response_data.get("detail")
        if isinstance(fallback, str) and fallback:
            return str(fallback)

    return status_to_message(status_code)


def _escape_pointer_token(token: str) -> str:
    """Escape one JSON Pointer token (RFC 6901)."""
    return token.replace("~", "~0").replace("/", "~1")


def _pointer_for_path(path: tuple[str, ...]) -> str | None:
    if not path:
        return None
    return "/" + "/".join(_escape_pointer_token(part) for part in path)


def _request_instance(request_id: str | None) -> str | None:
    """Represent UUID request IDs as standard UUID URNs; omit invalid/missing IDs."""
    if not request_id:
        return None
    try:
        request_uuid = UUID(str(request_id))
    except (ValueError, TypeError, AttributeError):
        return None
    return f"urn:uuid:{request_uuid}"


def _problem_type_and_title(error_code: str, status_code: int) -> tuple[str, str]:
    type_info = _PROBLEM_TYPES.get(error_code)
    if type_info is None:
        # Unknown application-specific family codes do not manufacture a new
        # type URI; use the status family while preserving errors.code as-is.
        type_info = _PROBLEM_TYPES.get(
            status_to_error_code(status_code),
            ("server-error", "Internal server error"),
        )
    slug, title = type_info
    return f"{_PROBLEM_TYPE_BASE}/{slug}", title


def _build_problem(
    *,
    status_code: int,
    error_code: str,
    detail: str,
    violations: list[dict[str, Any]],
    request_id: str | None,
    extra: Any = None,
) -> dict[str, Any]:
    problem_type, title = _problem_type_and_title(error_code, status_code)
    problem: dict[str, Any] = {
        "type": problem_type,
        "title": title,
        "status": status_code,
        "detail": detail,
        "code": error_code,
        "violations": violations,
        "extra": extra if extra else None,
    }
    instance = _request_instance(request_id)
    if instance is not None:
        problem["instance"] = instance
    return problem


def _make_violation(
    *,
    path: tuple[str, ...],
    message: Any,
    code: Any = _INVALID_VIOLATION_CODE,
) -> dict[str, Any]:
    pointer = _pointer_for_path(path)
    return {
        "source": {"pointer": pointer} if pointer is not None else None,
        "code": str(code) if code else _INVALID_VIOLATION_CODE,
        "message": str(message),
    }


def _detail_message_and_code(value: Any) -> tuple[str, str]:
    if isinstance(value, ErrorDetail):
        detail_code = getattr(value, "code", None)
        return str(value), str(detail_code) if detail_code else _INVALID_VIOLATION_CODE
    return str(value), _INVALID_VIOLATION_CODE


def _collect_general_violations(value: Any, violations: list[dict[str, Any]]) -> None:
    """Collect a serializer-level error tree as general (source-null) issues."""
    if value is None:
        return
    if isinstance(value, Mapping):
        for child in value.values():
            _collect_general_violations(child, violations)
        return
    if isinstance(value, (list, tuple)):
        for child in value:
            _collect_general_violations(child, violations)
        return

    message, code = _detail_message_and_code(value)
    violations.append(_make_violation(path=(), message=message, code=code))


def _collect_validation_violations(
    value: Any,
    path: tuple[str, ...],
    violations: list[dict[str, Any]],
) -> None:
    """Recursively turn DRF serializer errors into individual violations."""
    if value is None:
        return

    if isinstance(value, Mapping):
        non_field_key = api_settings.NON_FIELD_ERRORS_KEY
        for key, child in value.items():
            if str(key) == non_field_key:
                _collect_general_violations(child, violations)
            else:
                _collect_validation_violations(child, (*path, str(key)), violations)
        return

    if isinstance(value, (list, tuple)):
        if not value:
            return

        # DRF represents the messages for one scalar field as a list of
        # ErrorDetail/string values. Keep every message at that same pointer.
        if all(isinstance(item, (str, ErrorDetail)) for item in value):
            for item in value:
                message, code = _detail_message_and_code(item)
                violations.append(_make_violation(path=path, message=message, code=code))
            return

        # Nested ListSerializer/ListField errors retain their item indices.
        for index, child in enumerate(value):
            _collect_validation_violations(child, (*path, str(index)), violations)
        return

    message, code = _detail_message_and_code(value)
    violations.append(_make_violation(path=path, message=message, code=code))


def format_validation_problem(
    data: Any,
    *,
    status_code: int = 400,
    detail: str | None = None,
    error_code: str = ErrorCode.VALIDATION_ERROR,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Format serializer/DRF validation data as a problem with violations."""
    problem_detail = detail or status_to_message(status_code)
    violations: list[dict[str, Any]] = []
    _collect_validation_violations(data, (), violations)

    if not violations:
        violations.append(
            _make_violation(
                path=(),
                message=problem_detail,
                code=_INVALID_VIOLATION_CODE,
            )
        )

    return _build_problem(
        status_code=status_code,
        error_code=error_code,
        detail=problem_detail,
        violations=violations,
        request_id=request_id,
    )


def format_general_problem(
    *,
    status_code: int,
    detail: str | None,
    request_id: str | None = None,
    error_code: str | None = None,
    violation_code: str | None = None,
    extra: Any = None,
) -> dict[str, Any]:
    """Format one general error when there is no field-error structure."""
    family_code = error_code or status_to_error_code(status_code)
    safe_detail = detail or status_to_message(status_code)
    specific_code = violation_code or (
        family_code if status_code >= 500 else _INVALID_VIOLATION_CODE
    )
    violation = _make_violation(path=(), message=safe_detail, code=specific_code)
    return _build_problem(
        status_code=status_code,
        error_code=family_code,
        detail=safe_detail,
        violations=[violation],
        request_id=request_id,
        extra=extra,
    )


def format_app_error_problem(
    exc: BaseAppError,
    *,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Format a BaseAppError without exposing its internal diagnostic context."""
    family_code = app_error_family(exc)
    violation = _make_violation(path=(), message=exc.message, code=exc.code)
    return _build_problem(
        status_code=exc.status_code,
        error_code=family_code,
        detail=exc.message,
        violations=[violation],
        request_id=request_id,
        extra=exc.client_extra,
    )


def format_drf_problem(
    data: Any,
    *,
    status_code: int,
    error_code: str,
    detail: str,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Format a non-validation DRF response without treating keys as fields."""
    response_detail: Any = data
    explicit_code: Any = None
    extra: dict[str, Any] = {}

    if isinstance(data, Mapping):
        response_detail = data.get("detail")
        explicit_code = data.get("code")
        extra = {
            str(key): value
            for key, value in data.items()
            if key not in ("detail", "code")
        }

    # Never publish DRF-provided detail or extras for server errors. The
    # exception itself remains available to logs/monitoring, not to clients.
    if status_code >= 500:
        safe_detail = status_to_message(status_code)
        violation_code = error_code
        safe_extra = None
    elif isinstance(response_detail, str) and response_detail:
        safe_detail = str(response_detail)
        if isinstance(explicit_code, str) and explicit_code:
            violation_code = explicit_code
        elif isinstance(response_detail, ErrorDetail) and getattr(response_detail, "code", None):
            violation_code = str(response_detail.code)
        else:
            violation_code = _INVALID_VIOLATION_CODE
        safe_extra = extra or None
    else:
        safe_detail = detail or status_to_message(status_code)
        if isinstance(explicit_code, str) and explicit_code:
            violation_code = explicit_code
        else:
            violation_code = error_code
        if response_detail is not None:
            extra["detail"] = response_detail
        if isinstance(data, Mapping) and "code" in data and not isinstance(explicit_code, str):
            extra["code"] = explicit_code
        safe_extra = extra or None

    violation = _make_violation(path=(), message=safe_detail, code=violation_code)
    return _build_problem(
        status_code=status_code,
        error_code=error_code,
        detail=safe_detail,
        violations=[violation],
        request_id=request_id,
        extra=safe_extra,
    )


def format_unhandled_problem(
    *,
    status_code: int = 500,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Build a generic server problem that never exposes exception text."""
    detail = status_to_message(status_code)
    return format_general_problem(
        status_code=status_code,
        detail=detail,
        request_id=request_id,
        error_code=ErrorCode.SERVER_ERROR,
        violation_code=ErrorCode.SERVER_ERROR,
    )
