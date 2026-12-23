# apps/accounts/serializers/social_auth.py
#
# Reviewed social-auth serializer: SocialAuthSerializer (provider list comes
# from the auth strategy registry).
# Moved verbatim from the old apps/accounts/serializers.py — dead code,
# comments and formatting are intentionally left untouched.
from __future__ import annotations

import logging

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from apps.core.error_codes import ErrorCode
from apps.core.field_messages import FieldMessage
from apps.accounts.auth_strategies.registry import auth_strategy_registry
from apps.accounts.choices.social_provider import SocialProvider

logger = logging.getLogger(__name__)


#! ─── Social Auth ───────────────────────────────────────────────────────────────

SUPPORTED_SOCIAL_PROVIDERS = tuple(SocialProvider.values)


class SocialAuthSerializer(serializers.Serializer):
    """
    Validate a social authentication request.

    Responsibility:
        Field presence, provider slug, token format only.
        Token verification happens in the strategy layer; user
        resolution in the service layer.
    """

    provider = serializers.CharField(
        error_messages={"blank": FieldMessage.REQUIRED_PROVIDER}
    )
    token = serializers.CharField(
        error_messages={"blank": FieldMessage.REQUIRED_TOKEN}
    )
    remember_me = serializers.BooleanField(required=False, default=False)

    def validate_provider(self, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_SOCIAL_PROVIDERS:
            raise serializers.ValidationError(
                _("'%(value)s' is not a supported authentication provider.") % {"value": value},
                code=ErrorCode.UNSUPPORTED_AUTH_PROVIDER,
            )
        return normalized

    def validate_token(self, value: str) -> str:
        return value.strip()
