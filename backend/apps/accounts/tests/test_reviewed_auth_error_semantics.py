"""Unit checks for reviewed auth workflows' error semantics."""

from __future__ import annotations

from contextlib import nullcontext
from hashlib import sha256
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
import requests
from django.db import IntegrityError
from rest_framework.test import APIRequestFactory

from apps.common.utils.email_utils import mask_email
from apps.accounts.auth_strategies.base import BaseAuthStrategy
from apps.accounts.serializers.social_auth import SocialAuthSerializer
from apps.accounts.throttles import RegisterEmailRateThrottle
from apps.core.error_codes import ErrorCode
from apps.core.exceptions import (
    BadGatewayError,
    ConflictError,
    DomainError,
    GatewayTimeoutError,
    InfrastructureError,
    InternalServerError,
)


login_service = import_module("apps.accounts.services.login")
registration_service = import_module("apps.accounts.services.registration")
token_refresh_service = import_module("apps.accounts.services.token_refresh")
auth_views = import_module("apps.accounts.views.auth")
social_base = import_module("apps.accounts.auth_strategies.base")
social_service = import_module("apps.accounts.services.social_auth")


class _StubAuthStrategy(BaseAuthStrategy):
    def authenticate(self, token: str):  # pragma: no cover - not used by these tests
        raise NotImplementedError


def _call_provider(strategy: BaseAuthStrategy):
    return strategy._get(
        "https://provider.invalid/userinfo",
        provider="google",
        unreachable_message="Google authentication timed out. Please try again.",
        invalid_status_message="Invalid or expired Google token.",
    )


@pytest.mark.unit
def test_login_token_issuance_failure_is_an_internal_server_error(monkeypatch):
    user = SimpleNamespace(id=42, is_verified=True)
    monkeypatch.setattr(login_service, "authenticate", lambda **kwargs: user)
    monkeypatch.setattr(login_service, "assert_user_is_active", lambda _user: None)
    monkeypatch.setattr(login_service, "log_login_activity", lambda **kwargs: None)

    def fail_session_creation(**kwargs):
        raise RuntimeError("private signing detail")

    monkeypatch.setattr(login_service, "issue_auth_session", fail_session_creation)

    with pytest.raises(InternalServerError) as caught:
        login_service.login_user(
            email="person@example.com",
            password="not-used-by-the-test",
            ip_address="203.0.113.10",
            user_agent="unit-test",
        )

    assert caught.value.status_code == 500
    assert caught.value.code == ErrorCode.SERVER_ERROR
    assert caught.value.internal == {
        "operation": "issue_auth_session",
        "user_id": 42,
    }
    assert isinstance(caught.value.__cause__, RuntimeError)


@pytest.mark.unit
def test_email_masking_fails_closed_for_malformed_addresses():
    assert mask_email("person@example.com") == "p***@example.com"
    assert mask_email("not-an-email") == "[REDACTED]"
    assert mask_email("@example.com") == "[REDACTED]"


@pytest.mark.unit
def test_account_email_throttle_normalizes_email_for_cache_key():
    throttle = RegisterEmailRateThrottle()
    normalized_email = "person@example.com"
    expected = throttle.cache_format % {
        "scope": "register_email",
        "ident": sha256(normalized_email.encode("utf-8")).hexdigest(),
    }

    cache_key = throttle.get_cache_key(
        SimpleNamespace(data={"email": " PERSON@Example.com "}),
        None,
    )
    assert cache_key == expected
    assert normalized_email not in cache_key


@pytest.mark.unit
def test_account_email_throttle_skips_unusable_request_data():
    throttle = RegisterEmailRateThrottle()

    assert throttle.get_cache_key(SimpleNamespace(data=["not", "a", "mapping"]), None) is None
    assert throttle.get_cache_key(SimpleNamespace(data={"email": ["unexpected"]}), None) is None


@pytest.mark.unit
@pytest.mark.parametrize("email_exists,create_user_fails", [(True, False), (False, True)])
def test_registration_duplicate_email_uses_specific_error_code(
    monkeypatch, email_exists, create_user_fails
):
    monkeypatch.setattr(registration_service.transaction, "atomic", lambda: nullcontext())
    monkeypatch.setattr(
        registration_service,
        "email_exists",
        lambda _email: email_exists,
    )
    if create_user_fails:
        monkeypatch.setattr(
            registration_service.User.objects,
            "create_user",
            Mock(side_effect=IntegrityError("unique constraint")),
        )

    with pytest.raises(ConflictError) as caught:
        registration_service.register_user(
            email="person@example.com",
            full_name="Test Person",
            password="not-used-by-the-test",
        )

    assert caught.value.status_code == 409
    assert caught.value.code == ErrorCode.EMAIL_ALREADY_EXISTS


@pytest.mark.unit
def test_refresh_token_unexpected_validation_failure_is_internal_server_error(monkeypatch):
    class BrokenRefreshToken:
        def __init__(self, _raw_token):
            raise RuntimeError("private token parser detail")

    monkeypatch.setattr(token_refresh_service, "RefreshToken", BrokenRefreshToken)

    with pytest.raises(InternalServerError) as caught:
        token_refresh_service.refresh_access_token(refresh_token="opaque-token")

    assert caught.value.status_code == 500
    assert caught.value.code == ErrorCode.SERVER_ERROR
    assert caught.value.internal == {"operation": "refresh_token_validation"}
    assert isinstance(caught.value.__cause__, RuntimeError)


@pytest.mark.unit
def test_refresh_rotation_failure_is_not_returned_as_success(monkeypatch):
    class FakeRefreshToken:
        blacklist_calls = 0

        def __init__(self, _raw_token):
            self.access_token = "new-access-token"
            self._claims = {"user_id": 7}

        def __getitem__(self, key):
            return self._claims[key]

        def get(self, key, default=None):
            return self._claims.get(key, default)

        def blacklist(self):
            type(self).blacklist_calls += 1

        @classmethod
        def for_user(cls, _user):
            raise RuntimeError("private rotation detail")

    monkeypatch.setattr(token_refresh_service, "RefreshToken", FakeRefreshToken)
    monkeypatch.setattr(token_refresh_service.transaction, "atomic", lambda: nullcontext())
    monkeypatch.setattr(
        token_refresh_service.settings,
        "SIMPLE_JWT",
        {"ROTATE_REFRESH_TOKENS": True},
    )
    monkeypatch.setattr(
        token_refresh_service,
        "get_user_by_id",
        lambda _user_id: SimpleNamespace(id=7),
    )

    with pytest.raises(InternalServerError) as caught:
        token_refresh_service.refresh_access_token(refresh_token="valid-token")

    assert caught.value.status_code == 500
    assert caught.value.code == ErrorCode.SERVER_ERROR
    assert caught.value.internal == {
        "operation": "refresh_token_rotation",
        "user_id": 7,
    }
    assert FakeRefreshToken.blacklist_calls == 0
    assert isinstance(caught.value.__cause__, RuntimeError)


@pytest.mark.unit
def test_refresh_view_does_not_return_success_without_rotated_cookie(monkeypatch):
    monkeypatch.setattr(
        auth_views,
        "refresh_access_token",
        lambda **kwargs: {
            "access": "new-access-token",
            "new_refresh": None,
            "rotation_enabled": True,
            "remember_me": False,
        },
    )

    request = APIRequestFactory().post(
        "/api/accounts/token/refresh/",
        {},
        format="json",
    )
    request.id = "test-refresh-request"
    response = auth_views.TokenRefreshView.as_view()(request)

    assert response.status_code == 500
    assert response.data["errors"]["status"] == 500
    assert response.data["errors"]["violations"][0]["code"] == ErrorCode.SERVER_ERROR


@pytest.mark.unit
def test_social_avatar_rejects_untrusted_url_before_fetch(monkeypatch):
    fetch = Mock()
    monkeypatch.setattr(social_service.requests, "get", fetch)
    user_profile = SimpleNamespace(user_id=7, avatar=Mock())

    assert not social_service._sync_provider_avatar(
        user_profile=user_profile,
        avatar_url="http://127.0.0.1/latest/meta-data/",
    )

    fetch.assert_not_called()
    user_profile.avatar.save.assert_not_called()


@pytest.mark.unit
def test_social_avatar_malformed_content_length_is_nonfatal(monkeypatch):
    response = MagicMock()
    response.__enter__.return_value = response
    response.status_code = 200
    response.headers = {
        "Content-Type": "image/jpeg",
        "Content-Length": "not-a-number",
    }
    fetch = Mock(return_value=response)
    monkeypatch.setattr(social_service.requests, "get", fetch)
    user_profile = SimpleNamespace(user_id=7, avatar=Mock())

    assert not social_service._sync_provider_avatar(
        user_profile=user_profile,
        avatar_url="https://lh3.googleusercontent.com/avatar.jpg",
    )

    fetch.assert_called_once_with(
        "https://lh3.googleusercontent.com/avatar.jpg",
        timeout=10,
        stream=True,
        allow_redirects=False,
    )
    response.__exit__.assert_called_once()
    user_profile.avatar.save.assert_not_called()


@pytest.mark.unit
def test_social_provider_timeout_uses_gateway_timeout_error(monkeypatch):
    monkeypatch.setattr(
        social_base.requests,
        "get",
        Mock(side_effect=requests.Timeout("timeout")),
    )

    with pytest.raises(GatewayTimeoutError) as caught:
        _call_provider(_StubAuthStrategy())

    assert caught.value.status_code == 504
    assert caught.value.code == ErrorCode.AUTH_PROVIDER_UNREACHABLE


@pytest.mark.unit
def test_social_provider_connection_failure_uses_infrastructure_error(monkeypatch):
    monkeypatch.setattr(
        social_base.requests,
        "get",
        Mock(side_effect=requests.ConnectionError("connection failed")),
    )

    with pytest.raises(InfrastructureError) as caught:
        _call_provider(_StubAuthStrategy())

    assert caught.value.status_code == 503
    assert caught.value.code == ErrorCode.AUTH_PROVIDER_UNREACHABLE


@pytest.mark.unit
@pytest.mark.parametrize("upstream_status", [429, 503])
def test_social_provider_upstream_errors_use_bad_gateway_error(
    monkeypatch, upstream_status
):
    monkeypatch.setattr(
        social_base.requests,
        "get",
        Mock(
            return_value=SimpleNamespace(
                status_code=upstream_status,
                text="private upstream body",
            )
        ),
    )

    with pytest.raises(BadGatewayError) as caught:
        _call_provider(_StubAuthStrategy())

    assert caught.value.status_code == 502
    assert caught.value.code == ErrorCode.AUTH_PROVIDER_UNREACHABLE
    assert caught.value.internal["upstream_status"] == upstream_status


@pytest.mark.unit
def test_social_provider_invalid_json_uses_bad_gateway_error(monkeypatch):
    response = SimpleNamespace(status_code=200)
    response.json = Mock(side_effect=ValueError("private malformed payload"))
    monkeypatch.setattr(social_base.requests, "get", Mock(return_value=response))

    with pytest.raises(BadGatewayError) as caught:
        _call_provider(_StubAuthStrategy())

    assert caught.value.status_code == 502
    assert caught.value.code == ErrorCode.AUTH_PROVIDER_UNREACHABLE


@pytest.mark.unit
def test_invalid_social_token_remains_a_client_domain_error(monkeypatch):
    monkeypatch.setattr(
        social_base.requests,
        "get",
        Mock(return_value=SimpleNamespace(status_code=401, text="invalid")),
    )

    with pytest.raises(DomainError) as caught:
        _call_provider(_StubAuthStrategy())

    assert caught.value.status_code == 400
    assert caught.value.code == ErrorCode.INVALID_SOCIAL_TOKEN


@pytest.mark.unit
def test_unsupported_social_provider_keeps_specific_violation_code():
    serializer = SocialAuthSerializer(
        data={"provider": "unsupported", "token": "sample-token"}
    )

    assert not serializer.is_valid()
    assert serializer.errors["provider"][0].code == ErrorCode.UNSUPPORTED_AUTH_PROVIDER
