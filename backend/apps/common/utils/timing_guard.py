# apps/core/utils/timing_guard.py
import time


def normalize_response_time(start: float, min_seconds: float = 0.5) -> None:
    """
    Pad execution so it takes at least `min_seconds`, helping reduce
    timing-based user/resource enumeration signals.
    """
    elapsed = time.monotonic() - start
    remaining = min_seconds - elapsed
    if remaining > 0:
        time.sleep(remaining)