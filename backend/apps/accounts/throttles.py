# apps/accounts/throttles.py
from collections.abc import Mapping
from hashlib import sha256

from rest_framework.throttling import SimpleRateThrottle

from apps.core.throttles import RateLimitInfoMixin
from apps.accounts.validators import clean_email


class EmailRateThrottleBase(RateLimitInfoMixin, SimpleRateThrottle):
    """
    Shared mechanism for per-email throttles on anonymous endpoints.

    Throttles one target email regardless of source IP — closes the gap
    IP throttling can't cover: attackers rotating IPs while hammering the
    same email address.

    DRY split: this base owns the KEY MECHANISM (email from the request
    body → cache key); each subclass owns only its POLICY (scope → rate
    in settings). Requests without a usable email return None here, so
    this throttle skips them — they stay covered by the view's
    CustomAnonRateThrottle (IP wall + meta.rateLimit).

    RateLimitInfoMixin is included so a 429 raised by these throttles
    carries its own meta.rateLimit.resetAt — the frontend resend
    countdown reads exactly that value.
    """

    scope: str  # policy contract: every subclass must declare its scope

    def get_cache_key(self, request, view):
        request_data = request.data
        if not isinstance(request_data, Mapping):
            return None

        raw_email = request_data.get("email")
        if not isinstance(raw_email, str):
            return None

        email = clean_email(raw_email)
        if not email:
            return None

        # Keep the canonical address out of cache keys while preserving a
        # stable per-email identifier for throttling.
        email_ident = sha256(email.encode("utf-8")).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": email_ident}


class RegisterEmailRateThrottle(EmailRateThrottleBase):
    """3 registrations per target email per day — registration spam wall."""

    scope = "register_email"


class ResendEmailRateThrottle(EmailRateThrottleBase):
    """3 resends per target email per hour — junk-mail / SMTP-cost wall."""

    scope = "resend_verification"


class LoginEmailRateThrottle(EmailRateThrottleBase):
    """5 login attempts per target email per hour — brute-force wall."""
    scope = "login_email"




class PasswordResetEmailRateThrottle(EmailRateThrottleBase):
    """3 password-reset requests per target email per hour — cost wall."""
    scope = "password_reset_email"