"""
apps/core/api/error_maps.py
───────────────────────────
Lookup tables and pure lookup functions that translate exceptions and HTTP
status codes into ErrorCode families and human-readable messages.


RESPONSIBILITY
──────────────
Data and pure lookups only. No logging, no Response objects, no side effects.
Adding a new DRF or Django exception, or a new status code, changes only this file.


DEPENDENCY DIRECTION
────────────────────
    apps.core.error_codes         (vocabulary: which codes exist)
         ↑
    apps.core.api.error_maps      (this file: which code each exception/status gets)
         ↑
    apps.core.api.exceptions      (handler: flow, logging, response building)
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions as drf_exceptions

from apps.core.error_codes import ErrorCode


# ─── HTTP status → family (fallback) ──────────────────────────────────────────
# Used only for exceptions that declare no family of their own.
# 400 is bad_request, not validation_error: validation is detected from the
# exception class, not from the number.

STATUS_TO_ERROR_CODE: Mapping[int, str] = MappingProxyType({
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
    503: ErrorCode.SERVER_ERROR,
})

STATUS_TO_MESSAGE: Mapping[int, str] = MappingProxyType({
    400: "Invalid request data.",
    401: "Authentication required.",
    403: "You do not have permission to perform this action.",
    404: "The requested resource was not found.",
    405: "Method not allowed.",
    406: "The requested response format is not supported.",
    409: "This action conflicts with the current state of the resource.",
    415: "The request content type is not supported.",
    422: "Invalid request data.",
    429: "Too many requests. Please slow down.",
    500: "An unexpected error occurred. Please try again later.",
    503: "The service is temporarily unavailable. Please try again shortly.",
})

DEFAULT_STATUS_MESSAGE = "Request failed."


# ─── DRF exception class → family ─────────────────────────────────────────────
# DRF classes whose own default_code is not part of the public vocabulary,
# mapped onto the family each one represents.

DRF_ERROR_FAMILIES: Mapping[type[Exception], str] = MappingProxyType({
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
})


# ─── Django exception class → family ──────────────────────────────────────────
# Django's Http404 and PermissionDenied keep their identity here. DRF rebuilds
# them inside exception_handler(), but the original class reaches the handler
# and carries no default_code. 5xx intentionally resolve to server_error:
# detail is not published above a server error.

DJANGO_ERROR_FAMILIES: Mapping[type[Exception], str] = MappingProxyType({
    Http404: ErrorCode.NOT_FOUND,
    DjangoPermissionDenied: ErrorCode.PERMISSION_ERROR,
})


# Combined lookup. Built once at import time.
ERROR_FAMILY_BY_CLASS: Mapping[type[Exception], str] = MappingProxyType({
    **DRF_ERROR_FAMILIES,
    **DJANGO_ERROR_FAMILIES,
})


# ─── Lookup functions ─────────────────────────────────────────────────────────

def status_to_error_code(status_code: int) -> str:
    return STATUS_TO_ERROR_CODE.get(status_code, ErrorCode.SERVER_ERROR)


def status_to_message(status_code: int) -> str:
    return STATUS_TO_MESSAGE.get(status_code, DEFAULT_STATUS_MESSAGE)


def resolve_error_family(exc: Exception, status_code: int) -> str:
    """Name the family from the exception's class identity.

    Walks the MRO so subclasses inherit their family. For example, SimpleJWT's
    InvalidToken, a subclass of DRF's AuthenticationFailed, resolves without
    being listed here. Status is only a fallback for exceptions that declare
    nothing at all.
    """
    for cls in type(exc).__mro__:
        family = ERROR_FAMILY_BY_CLASS.get(cls)
        if family is not None:
            return family
    return status_to_error_code(status_code)