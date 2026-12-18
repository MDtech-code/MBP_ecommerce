# apps/core/utils/timing_guard.py
import time
import functools


def normalize_response_time(start: float, min_seconds: float = 0.5) -> None:
    """
    Pad execution so it takes at least `min_seconds`, helping reduce
    timing-based user/resource enumeration signals.
    """
    elapsed = time.monotonic() - start
    remaining = min_seconds - elapsed
    if remaining > 0:
        time.sleep(remaining)





def enumeration_safe(min_seconds: float = 0.5):
    """
    Decorator for enumeration-safe endpoints. Pads the whole handler to at
    least `min_seconds`, on success and on error alike, so response time does
    not reveal whether an account exists.

    Usage:
        @enumeration_safe()
        def post(self, request): ...
    """
    def decorator(handler):
        @functools.wraps(handler)
        def wrapper(self, request, *args, **kwargs):
            start = time.monotonic()
            try:
                return handler(self, request, *args, **kwargs)
            finally:
                normalize_response_time(start, min_seconds)
        return wrapper
    return decorator