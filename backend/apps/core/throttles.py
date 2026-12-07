# apps/core/throttles.py
import time
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

class RateLimitInfoMixin:
    """
    Throttles + rate-limit metadata.

    RateLimitInfoMixin wraps any cache-based throttle so the response builder
    can attach meta.rateLimit (limit/remaining/resetAt) — the frontend
    rate-limit countdown reads it. When several throttles run on one view,
    the strictest (lowest remaining) info wins on the request.
    """
  

    def allow_request(self, request, view)->bool:
        allowed = super().allow_request(request, view)


        if not hasattr(self, "history"):
            return allowed
        
        # Several throttles may run on one view: keep the strictest
        # remaining count so meta.rateLimit reflects the binding limit.
        num_requests, duration = self.parse_rate(self.rate)
        remaining = max(num_requests - len(self.history), 0)
        reset_at = self.history[-1] + duration if self.history else self.timer() + duration

        info = {
            "limit": num_requests,
            "remaining": remaining,
            "reset_at": reset_at,
            "scope": self.scope,
        }

        existing = getattr(request, "_rate_limit_info", None)
        if existing is None or remaining < existing["remaining"]:
            request._rate_limit_info = info

        return allowed


class CustomAnonRateThrottle(RateLimitInfoMixin, AnonRateThrottle):
    scope = "anon"


class CustomUserRateThrottle(RateLimitInfoMixin, UserRateThrottle):
    scope = "user"
