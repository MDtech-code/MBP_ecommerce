"""Transport-independent application exceptions.

These exceptions carry domain status, public messages/codes, optional safe
client extras, and internal diagnostic context. API wire serialization belongs
to ``apps.core.api.error_formatters`` rather than to the exception classes.
"""

from __future__ import annotations

from typing import Any


class BaseAppError(Exception):
    status_code: int = 500
    category: str = "unexpected"
    default_code: str = "app_error"
    default_message: str = "An unexpected error occurred."
    default_notify: bool = False

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        client_extra: dict[str, Any] | None = None,
        internal: dict[str, Any] | None = None,
        notify: bool | None = None,
    ) -> None:
        resolved_message = self.default_message if message is None else message

        super().__init__(resolved_message)
        self.message = resolved_message
        self.code = code or self.default_code
        self.client_extra = client_extra
        self.internal = internal
        self.notify = self.default_notify if notify is None else notify

    @classmethod
    def from_exception(
        cls,
        exc: Exception | None = None ,
        *,
        internal: dict[str, Any] | None = None,
    ) -> "BaseAppError":
        """Wrap an unexpected exception as this app error, preserving the cause."""
        wrapped = cls(internal=internal)
        if exc is not None:
            wrapped.__cause__ = exc
            wrapped.__suppress_context__ = True
        return wrapped


class DomainError(BaseAppError):
    category = "domain"
    default_code = "domain_error"
    default_message = "A domain error occurred."
    default_notify = False
    status_code = 400

    ALLOWED_STATUS_CODES = {400, 401, 403, 404, 409, 422}

    def __init__(
        self,
        message: str | None = None,
        *,
        status_code: int | None = None,
        **kwargs: Any,
    ) -> None:
        status = self.status_code if status_code is None else status_code

        if status not in self.ALLOWED_STATUS_CODES:
            raise ValueError(
                f"DomainError status_code must be one of "
                f"{sorted(self.ALLOWED_STATUS_CODES)}, got {status}."
            )

        
        super().__init__(message, **kwargs)
        self.status_code = status


class AuthenticationRequiredError(DomainError):
    """ Raised when a user tries to perform an action without being logged in """
    default_code = "authentication_error"
    default_message = "Authentication required."
    status_code = 401


class PermissionDeniedError(DomainError):
    """Raised when the user is authenticated but lacks permission."""

    default_code = "permission_error"
    default_message = "You do not have permission to perform this action."
    status_code = 403


class NotFoundError(DomainError):
    """Raised when a resource doesn’t exist."""

    default_code = "not_found"
    default_message = "The requested resource was not found."
    status_code = 404


class ConflictError(DomainError):
    """Raised when a state mismatch."""

    default_code = "conflict_error"
    
    default_message = "The request had a conflict"
    status_code = 409


class UnprocessableEntityError(DomainError):
    """Raised when the request is syntactically valid but semantically wrong."""

    default_code = "unprocessable_entity_error"
   
    default_message = "The request is unprocessable"
    status_code = 422


class InfrastructureError(BaseAppError):
    status_code = 503
    category = "system"
    default_code = "infrastructure_error"
    default_message = "An infrastructure error occurred."
    default_notify = True

    def __init__(
        self,
        message: str | None = None,
        *,
        status_code: int | None = None,
        **kwargs: Any,
    ) -> None:
        status = self.status_code if status_code is None else status_code

        
        super().__init__(message, **kwargs)
        self.status_code = status


class InternalServerError(InfrastructureError):
    default_code = "internal_server_error"
    default_message = "Unexpected server error."
    status_code = 500


class BadGatewayError(InfrastructureError):
    default_code = "bad_gateway_error"
    default_message = "Upstream service returned invalid response."
    status_code = 502


class GatewayTimeoutError(InfrastructureError):
    default_code = "gateway_timeout_error"
    default_message = "Upstream service timed out."
    status_code = 504