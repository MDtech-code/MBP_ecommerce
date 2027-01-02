"""Shared API view helpers for the response envelope."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from .response_metadata import build_rate_limit_meta
from apps.core.exceptions import (
    AuthenticationRequiredError,
    BaseAppError,
    NotFoundError,
    PermissionDeniedError,
)
from .error_formatters import (
    format_app_error_problem,
    format_general_problem,
    format_validation_problem,
)


class APIResponseMixin:
    

    MESSAGE_KEY: str = "message"
    ERRORS_KEY: str = "errors"
    DATA_KEY: str = "data"
    SUCCESS_KEY: str = "success"
    META_KEY: str = "meta"

    def build_response(
        self,
        *,
        data: Any = None,
        message: str | None = None,
        errors: Any = None,
        status_code: int = status.HTTP_200_OK,
        meta: dict[str, Any] | None = None,
        included: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Response:
        
        payload: dict[str, Any] = {
            self.SUCCESS_KEY: 200 <= status_code < 300,
            self.MESSAGE_KEY: message,
            self.DATA_KEY: data,
            self.ERRORS_KEY: errors,
            self.META_KEY: meta,
        }

        if included is not None:
            payload["included"] = included

        payload = self.transform_payload(payload)
        response = Response(payload, status=status_code)

        

        if headers:
            for key, value in headers.items():
                response[key] = value

        return response

    def transform_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        
        return payload




class BaseAPIView(APIResponseMixin,GenericAPIView):
    """Base DRF view with the project's shared success/error response helpers."""

    permission_classes = [AllowAny]

   

    # ── Success helpers ───────────────────────────────────────────────────────

    def success_response(
        self,
        *,
        data: Any = None,
        message: str = "Request successful",
        status_code: int = status.HTTP_200_OK,
        meta: dict[str, Any] | None = None,
    ) -> Response:
        return self.build_response(
            data=data,
            message=message,
            status_code=status_code,
            meta=meta,
        )

    def list_response(
        self,
        *,
        data: Iterable[Any] | None,
        message: str = "Request successful",
        meta: dict[str, Any] | None = None,
    ) -> Response:
        if data is None:
            items: list[Any] = []
        elif isinstance(data, Mapping):
            raise TypeError(
                "list_response() received a mapping; use success_response() for single resources."
            )
        elif isinstance(data, (str, bytes, bytearray)):
            raise TypeError(
                "list_response() received a string; pass a list of items instead."
            )
        elif isinstance(data, Iterable):
            items = list(data)
        else:
            raise TypeError(
                f"list_response() expects an iterable, got {type(data).__name__}."
            )

        return self.success_response(data=items, message=message, meta=meta)

    def created_response(
        self,
        *,
        data: Any = None,
        message: str = "Resource created successfully",
        meta: dict[str, Any] | None = None,
    ) -> Response:
        return self.build_response(
            data=data,
            message=message,
            status_code=status.HTTP_201_CREATED,
            meta=meta,
        )

    # ── Error helpers ─────────────────────────────────────────────────────────

    def error_response(
        self,
        *,
        message: str = "Request failed",
        errors: Any = None,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> Response:
        """Return validation violations, or one general violation if none supplied."""
        request_id = getattr(self.request, "id", None)
        if errors is None:
            problem = format_general_problem(
                status_code=status_code,
                detail=message,
                request_id=request_id,
            )
        else:
            problem = format_validation_problem(
                errors,
                status_code=status_code,
                detail=message,
                request_id=request_id,
            )

        return self.build_response(
            message=message,
            errors=problem,
            status_code=status_code,
        )

    def validate_request_or_400(
        self,
        serializer: Any,
        *,
        request: Request,
        logger: Any,
        log_message: str,
        message: str,
    ) -> Response | None:
        """Return None for valid input; otherwise log and return normalized 400."""
        if serializer.is_valid():
            return None

        logger.warning(
            log_message,
            extra={"request_id": getattr(request, "id", None), "errors": serializer.errors},
        )
        return self.error_response(
            message=message,
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def app_error_response(self, *, exc: BaseAppError) -> Response:
        """Return a normalized application error for intentional local catches."""
        request_id = getattr(self.request, "id", None)
        return self.build_response(
            message=exc.message,
            errors=format_app_error_problem(exc, request_id=request_id),
            status_code=exc.status_code,
        )

    def not_found_response(
        self,
        *,
        message: str = "The requested resource was not found.",
    ) -> Response:
        return self.app_error_response(exc=NotFoundError(message))

    def unauthorized_response(
        self,
        *,
        message: str = "Authentication required.",
    ) -> Response:
        return self.app_error_response(exc=AuthenticationRequiredError(message))

    def forbidden_response(
        self,
        *,
        message: str = "You do not have permission to perform this action.",
    ) -> Response:
        return self.app_error_response(exc=PermissionDeniedError(message))

    # ── Payload hook ──────────────────────────────────────────────────────────

    def transform_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Add request correlation and available rate-limit metadata."""
        request_id = getattr(self.request, "id", None)
        if request_id:
            if payload.get("meta") is None:
                payload["meta"] = {}
            payload["meta"]["request_id"] = request_id

        rate_limit = build_rate_limit_meta(self.request)
        if rate_limit is not None:
            if payload.get("meta") is None:
                payload["meta"] = {}
            payload["meta"]["rateLimit"] = rate_limit
        return payload
