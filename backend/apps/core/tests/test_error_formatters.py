"""Contract tests for the normalized API error object."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.test import override_settings
from rest_framework.exceptions import (
    ErrorDetail,
    PermissionDenied,
    Throttled,
    ValidationError,
)

from apps.core.api import exceptions as api_exceptions
from apps.core.api.error_formatters import (
    format_app_error_problem,
    format_drf_problem,
    format_general_problem,
    format_unhandled_problem,
    format_validation_problem,
)
from apps.core.api.error_maps import resolve_error_family
from apps.core.api.exceptions import custom_exception_handler
from apps.core.api.views import BaseAPIView
from apps.core.error_codes import ErrorCode
from apps.core.exceptions import ConflictError, DomainError, InternalServerError


pytestmark = pytest.mark.unit


def test_validation_error_maps_field_to_pointer_and_keeps_family_code():
    request_id = str(uuid4())
    problem = format_validation_problem(
        {"email": [ErrorDetail("Enter a valid email address.", code="invalid")]},
        detail="Registration failed.",
        request_id=request_id,
    )

    assert problem["type"] == "https://bikexpress.com/problems/validation-error"
    assert problem["title"] == "Validation failed"
    assert problem["code"] == ErrorCode.VALIDATION_ERROR
    assert problem["status"] == 400
    assert problem["instance"] == f"urn:uuid:{request_id}"
    assert problem["violations"] == [
        {
            "source": {"pointer": "/email"},
            "code": "invalid",
            "message": "Enter a valid email address.",
        }
    ]


def test_multiple_errors_for_one_field_remain_separate_violations():
    problem = format_validation_problem(
        {
            "password": [
                ErrorDetail("Too short.", code="min_length"),
                ErrorDetail("Too common.", code="password_too_weak"),
            ]
        },
        detail="Password validation failed.",
    )

    assert [item["source"] for item in problem["violations"]] == [
        {"pointer": "/password"},
        {"pointer": "/password"},
    ]
    assert [item["code"] for item in problem["violations"]] == [
        "min_length",
        "password_too_weak",
    ]


def test_nested_list_errors_use_indices_and_escape_json_pointer_tokens():
    problem = format_validation_problem(
        {
            "items": [
                {
                    "part/name~code": [
                        ErrorDetail("Invalid value.", code="invalid")
                    ]
                }
            ]
        },
        detail="Some items are invalid.",
    )

    assert problem["violations"][0]["source"] == {
        "pointer": "/items/0/part~1name~0code"
    }


def test_non_field_error_has_null_source_and_can_coexist_with_field_error():
    problem = format_validation_problem(
        {
            "email": [ErrorDetail("Invalid email.", code="invalid")],
            "non_field_errors": [
                ErrorDetail("The account could not be created.", code="conflict")
            ],
        },
        detail="Registration failed.",
    )

    assert len(problem["violations"]) == 2
    assert problem["violations"][0]["source"] == {"pointer": "/email"}
    assert problem["violations"][1] == {
        "source": None,
        "code": "conflict",
        "message": "The account could not be created.",
    }


def test_configured_non_field_key_and_top_level_error_are_general_violations():
    error = ErrorDetail("The request could not be processed.", code="conflict")
    with override_settings(REST_FRAMEWORK={"NON_FIELD_ERRORS_KEY": "request_errors"}):
        problem = format_validation_problem(
            {"request_errors": [error]},
            detail="Request failed.",
        )

    assert problem["violations"] == [
        {
            "source": None,
            "code": "conflict",
            "message": "The request could not be processed.",
        }
    ]

    top_level = format_validation_problem([error], detail="Request failed.")
    assert top_level["violations"][0]["source"] is None
    assert top_level["violations"][0]["message"] == str(error)


def test_application_error_keeps_family_and_specific_code_without_internal_data():
    exc = DomainError(
        "An account with this email already exists.",
        status_code=409,
        code="email_already_exists",
        client_extra={"can_retry": False},
        internal={"database": "private diagnostic"},
    )
    problem = format_app_error_problem(exc)

    assert problem["code"] == ErrorCode.CONFLICT_ERROR
    assert problem["status"] == 409
    assert problem["violations"] == [
        {
            "source": None,
            "code": "email_already_exists",
            "message": "An account with this email already exists.",
        }
    ]
    assert problem["extra"] == {"can_retry": False}
    assert "internal" not in problem
    assert "private diagnostic" not in repr(problem)


def test_drf_server_error_does_not_publish_exception_detail_or_extras():
    problem = format_drf_problem(
        {
            "detail": ErrorDetail("Database password=secret", code="server_error"),
            "debug_trace": "private stack details",
        },
        status_code=500,
        error_code=ErrorCode.SERVER_ERROR,
        detail="Generic server summary.",
    )

    assert problem["detail"] == "An unexpected error occurred. Please try again later."
    assert problem["violations"][0]["message"] == problem["detail"]
    assert problem["extra"] is None
    assert "secret" not in repr(problem)
    assert "private stack details" not in repr(problem)


def test_general_error_without_serializer_data_still_has_a_violation():
    problem = format_general_problem(
        status_code=400,
        detail="Invalid pagination parameters.",
    )

    assert problem["code"] == ErrorCode.BAD_REQUEST
    assert "instance" not in problem
    assert problem["violations"] == [
        {
            "source": None,
            "code": "invalid",
            "message": "Invalid pagination parameters.",
        }
    ]


def test_unhandled_error_is_a_safe_server_problem():
    problem = format_unhandled_problem()

    assert problem["code"] == ErrorCode.SERVER_ERROR
    assert problem["status"] == 500
    assert problem["violations"] == [
        {
            "source": None,
            "code": ErrorCode.SERVER_ERROR,
            "message": "An unexpected error occurred. Please try again later.",
        }
    ]


def test_drf_family_mapping_uses_exception_class_before_status():
    from rest_framework.exceptions import AuthenticationFailed

    assert resolve_error_family(AuthenticationFailed("Bad token."), 401) == (
        ErrorCode.AUTHENTICATION_ERROR
    )
    # A generic 400 is not automatically classified as serializer validation.
    assert resolve_error_family(Exception("Bad request."), 400) == ErrorCode.BAD_REQUEST


def test_direct_and_global_application_error_paths_share_problem_shape_and_meta():
    request_id = str(uuid4())
    request = SimpleNamespace(
        id=request_id,
        _rate_limit_info={
            "limit": 10,
            "remaining": 4,
            "reset_at": 1_800_000_000,
        },
    )
    exc = ConflictError(
        "An account with this email already exists.",
        code="email_already_exists",
    )

    view = BaseAPIView()
    view.request = request
    direct_response = view.app_error_response(exc=exc)
    handled_response = custom_exception_handler(exc, {"request": request})

    assert direct_response.status_code == handled_response.status_code == 409
    assert set(direct_response.data) == {
        "success",
        "message",
        "data",
        "errors",
        "meta",
    }
    assert direct_response.data["success"] is False
    assert direct_response.data["data"] is handled_response.data["data"] is None
    assert direct_response.data["errors"] == handled_response.data["errors"]
    assert direct_response.data["errors"]["status"] == 409
    assert direct_response.data["errors"]["instance"] == f"urn:uuid:{request_id}"
    assert direct_response.data["errors"]["violations"][0]["source"] is None
    assert direct_response.data["meta"]["request_id"] == request_id
    assert handled_response.data["meta"]["request_id"] == request_id
    assert "rateLimit" in direct_response.data["meta"]
    assert "rateLimit" in handled_response.data["meta"]


def test_direct_serializer_errors_and_raised_drf_validation_share_schema():
    request = SimpleNamespace(id=str(uuid4()))
    data = {"email": [ErrorDetail("Enter a valid email address.", code="invalid")]}

    view = BaseAPIView()
    view.request = request
    direct_response = view.error_response(
        message="Registration failed.",
        errors=data,
        status_code=400,
    )
    raised_response = custom_exception_handler(
        ValidationError(data),
        {"request": request},
    )

    for response in (direct_response, raised_response):
        problem = response.data["errors"]
        assert response.status_code == 400
        assert problem["code"] == ErrorCode.VALIDATION_ERROR
        assert problem["violations"][0]["source"] == {"pointer": "/email"}
        assert problem["violations"][0]["message"] == "Enter a valid email address."


def test_direct_error_without_serializer_data_still_has_general_violation():
    view = BaseAPIView()
    view.request = SimpleNamespace(id=str(uuid4()))
    response = view.error_response(
        message="Invalid pagination parameters.",
        status_code=400,
    )

    assert response.data["errors"]["code"] == ErrorCode.BAD_REQUEST
    assert response.data["errors"]["violations"][0]["source"] is None
    assert response.data["errors"]["violations"][0]["message"] == (
        "Invalid pagination parameters."
    )


def test_raised_drf_permission_error_is_general_and_keeps_http_status():
    request = SimpleNamespace(id=str(uuid4()))
    response = custom_exception_handler(
        PermissionDenied("You do not have permission to perform this action."),
        {"request": request},
    )

    assert response.status_code == 403
    assert response.data["errors"]["code"] == ErrorCode.PERMISSION_ERROR
    assert response.data["errors"]["violations"][0]["source"] is None


def test_throttle_exception_preserves_retry_header_and_rate_limit_meta():
    request = SimpleNamespace(
        id=str(uuid4()),
        _rate_limit_info={"limit": 10, "remaining": 0, "reset_at": 1_800_000_000},
    )
    response = custom_exception_handler(
        Throttled(wait=30),
        {"request": request},
    )

    assert response.status_code == 429
    assert response["Retry-After"] == "30"
    assert response.data["errors"]["status"] == response.status_code
    assert response.data["errors"]["code"] == ErrorCode.RATE_LIMIT_EXCEEDED
    assert response.data["meta"]["rateLimit"]["remaining"] == 0


def test_application_error_handler_notifies_registered_monitor_once(monkeypatch):
    observed = []
    monkeypatch.setattr(api_exceptions, "_monitors", [observed.append])
    exc = InternalServerError(
        "The service is temporarily unavailable.",
        internal={"credential": "server-only"},
    )

    response = custom_exception_handler(
        exc,
        {"request": SimpleNamespace(id=str(uuid4()))},
    )

    assert observed == [exc]
    assert response.status_code == 500
    assert "server-only" not in repr(response.data)
    assert response.data["errors"]["status"] == response.status_code


def test_unhandled_exception_text_is_not_exposed_by_global_handler():
    secret_detail = "database password=not-for-the-client"
    response = custom_exception_handler(
        RuntimeError(secret_detail),
        {"request": SimpleNamespace(id=str(uuid4()))},
    )

    assert response.status_code == 500
    assert response.data["message"] == (
        "An unexpected error occurred. Please try again later."
    )
    assert secret_detail not in repr(response.data)
    assert response.data["errors"]["violations"][0]["source"] is None


def test_drf_server_exception_detail_is_not_exposed_by_global_handler():
    from rest_framework.exceptions import APIException

    class FailedDependency(APIException):
        status_code = 502
        default_detail = "upstream secret=not-for-the-client"
        default_code = "bad_gateway_error"

    response = custom_exception_handler(
        FailedDependency(),
        {"request": SimpleNamespace(id=str(uuid4()))},
    )

    assert response.status_code == 502
    assert "not-for-the-client" not in repr(response.data)
    assert response.data["errors"]["violations"][0]["message"] == (
        "The upstream service returned an invalid response."
    )
