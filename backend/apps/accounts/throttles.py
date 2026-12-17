# apps/accounts/throttles.py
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
        email = clean_email(request.data.get("email") or "")
        if not email:
            return None
        return self.cache_format % {"scope": self.scope, "ident": email}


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