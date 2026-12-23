"""Shared API view helpers for the response envelope."""

from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
from typing import Any

from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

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
from .mixins import APIResponseMixin


class BaseAPIView(APIResponseMixin, GenericAPIView):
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
        data: Any,
        message: str = "Request successful",
        meta: dict[str, Any] | None = None,
    ) -> Response:
        if isinstance(data, dict):
            raise TypeError(
                "list_response() received a dict — use success_response() for single resources."
            )

        return self.success_response(
            data=list(data) if data is not None else [],
            message=message,
            meta=meta,
        )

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

        rate_info = getattr(self.request, "_rate_limit_info", None)
        if rate_info:
            if payload.get("meta") is None:
                payload["meta"] = {}
            payload["meta"]["rateLimit"] = {
                "limit": rate_info["limit"],
                "remaining": rate_info["remaining"],
                "resetAt": datetime.fromtimestamp(
                    rate_info["reset_at"], tz=dt_timezone.utc
                ).isoformat(),
            }
        return payload
