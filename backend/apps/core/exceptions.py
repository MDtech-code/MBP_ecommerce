"""
apps/core/exceptions.py
────────────────────────
"""

from __future__ import annotations

from typing import Any


class BaseAppError(Exception):

    status_code: int = 500
    category: str = "unexpected"
    default_code: str = "app_error"
    default_notify: bool = False

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        client_extra: dict[str, Any] | None = None,
        internal: dict[str, Any] | None = None,
        notify: bool | None = None,
    ) -> None:
        
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.client_extra = client_extra
        self.internal = internal
        self.notify = self.default_notify if notify is None else notify

    def to_envelope(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "message": self.message,
            "code": self.code,
            "extra": self.client_extra,
        }


class DomainError(BaseAppError):
    
    category = "domain"
    default_code = "domain_error"
    default_notify = False
    status_code= 400

    ALLOWED_STATUS_CODES = {400, 401, 403, 404, 409, 422}

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int| None = None,
        client_extra: dict[str, Any] | None = None,
        internal: dict[str, Any] | None = None,
        notify: bool | None = None,
    ) -> None:
        status = self.status_code if status_code is None else status_code
        if status not in self.ALLOWED_STATUS_CODES:
            raise ValueError(
                f"DomainError status_code must be one of "
                f"{sorted(self.ALLOWED_STATUS_CODES)}, got {status}."
            )
        super().__init__(message, code=code, client_extra=client_extra, internal=internal,notify=notify)
        self.status_code = status


class AuthenticationRequiredError(DomainError):
    default_code = "authentication_error"
    status_code = 401

    def __init__(self, message="Authentication required.", *, code=None,
                 client_extra=None, internal=None, notify=None):
        super().__init__(message, code=code, client_extra=client_extra,
                         internal=internal, notify=notify)


class PermissionDeniedError(DomainError):

    """ Raised when the user is authenticated but lacks permission """

    default_code = "permission_error"
    

    def __init__(self,message: str = "You do not have permission to perform this action.",**kwargs,) -> None:
        super().__init__(message,code=self.default_code,status_code=403,**kwargs,)


class NotFoundError(DomainError):

    """ Raised when a resource doesn’t exist """

    default_code = "not_found"

    def __init__(self,message: str = "The requested resource was not found.",**kwargs) -> None:
        super().__init__(message,code=self.default_code,status_code=404,**kwargs)


class ConflictError(DomainError):

    """ Raised when there’s a state mismatch """

    default_code="conflict_error"
  
    def __init__(self,message:str="The request had a conflict",**kwargs) -> None:
       super().__init__(message,code=self.default_code,status_code=409,**kwargs)



class UnprocessableEntityError(DomainError):

    """ Raised when the request is syntactically valid but semantically wrong. """

    default_code="unprocessable_entity_error"

    def __init__(self,message:str="The request is unprocessable",**kwargs) -> None:
        super().__init__(message,code=self.default_code,status_code=422,**kwargs)





class InfrastructureError(BaseAppError):
    
    status_code = 503
    category = "system"
    default_code = "infrastructure_error"
    default_notify = True

    def __init__(
        self,
        message: str,
        *,
        code: str = "infrastructure_error",
        notify: bool = True,
        client_extra: dict[str, Any] | None = None,
        internal: dict[str, Any] | None = None,
    ) -> None:
       
        super().__init__(
            message,
            code=code,
            client_extra=client_extra,
            internal=internal,
            notify=notify,
        )



class InternalServerError(InfrastructureError):

    default_code = "internal_server_error"

    def __init__(self, message: str = "Unexpected server error.", **kwargs) -> None:
        super().__init__(message, code=self.default_code, **kwargs)
        self.status_code = 500


class BadGatewayError(InfrastructureError):

    default_code = "bad_gateway_error"

    def __init__(self, message: str = "Upstream service returned invalid response.", **kwargs) -> None:
        super().__init__(message, code=self.default_code, **kwargs)
        self.status_code = 502


class GatewayTimeoutError(InfrastructureError):

    default_code = "gateway_timeout_error"

    def __init__(self, message: str = "Upstream service timed out.", **kwargs) -> None:
        super().__init__(message, code=self.default_code, **kwargs)
        self.status_code = 504




