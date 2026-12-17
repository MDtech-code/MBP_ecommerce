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

from apps.accounts.auth_strategies.registry import auth_strategy_registry


logger = logging.getLogger(__name__)


#! ─── Social Auth ───────────────────────────────────────────────────────────────

# Read at import time — Django loads URLconf (→ views → serializers) only AFTER
# apps.ready() has filled the registry, so this tuple is always complete.
# The registry is the ONE authority on supported providers; the serializer
# just borrows its list, so the two can never disagree.
SUPPORTED_SOCIAL_PROVIDERS = tuple(auth_strategy_registry.supported_providers)


class SocialAuthSerializer(serializers.Serializer):
    """
    Validate a social authentication request.

    Responsibility:
        Field presence, provider slug, token format only.
        Token verification happens in the strategy layer; user
        resolution in the service layer.
    """

    provider = serializers.CharField(
        error_messages={"blank": _("Provider is required.")}
    )
    token = serializers.CharField(
        error_messages={"blank": _("Token is required.")}
    )
    remember_me = serializers.BooleanField(required=False, default=False)

    def validate_provider(self, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_SOCIAL_PROVIDERS:
            raise serializers.ValidationError(
                _("'%(value)s' is not a supported authentication provider.") % {"value": value}
            )
        return normalized

    def validate_token(self, value: str) -> str:
        return value.strip()
