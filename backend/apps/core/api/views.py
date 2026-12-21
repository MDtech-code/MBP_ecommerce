"""
apps/core/api/views.py
─────────────────────────
"""

from __future__ import annotations

from typing import Any,TYPE_CHECKING

from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from collections.abc import Iterable, Mapping


from apps.core.exceptions import (  
    AuthenticationRequiredError,
    BaseAppError,
    NotFoundError,
    PermissionDeniedError,
)
from .exceptions import build_envelope_from_exception, _format_drf_errors
from .mixins import APIResponseMixin
from datetime import datetime, timezone as dt_timezone

if TYPE_CHECKING:
    from apps.core.exceptions import (BaseAppError)


class BaseAPIView(APIResponseMixin, GenericAPIView):
    

    permission_classes = [AllowAny]

    #! ── Success helpers ───────────────────────────────────────────────────────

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
       
        return self.build_response(
            message=message,
            errors=_format_drf_errors(errors, status_code) if errors is not None else None,
            status_code=status_code,
        )


    def validate_request_or_400(self,serializer,*,request,logger,log_message: str,message) -> Response | None:
        """
        Return None when the serializer is valid. Otherwise log a warning
        (request id and errors) and return the standard 400 response.
        """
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
        
        return self.build_response(
            message=exc.message,
            errors=build_envelope_from_exception(exc),
            status_code=exc.status_code,
        )

    def not_found_response(
        self, *, message: str = "The requested resource was not found."
    ) -> Response:
        return self.app_error_response(exc=NotFoundError(message))

    def unauthorized_response(
        self, *, message: str = "Authentication required."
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
        """
        Inject request_id into every response's meta .       
        """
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
                "resetAt": datetime.fromtimestamp(rate_info["reset_at"], tz=dt_timezone.utc).isoformat(),
            }
        return payload