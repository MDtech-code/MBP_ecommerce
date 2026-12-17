# apps/accounts/utils/session_policy.py
from __future__ import annotations

from datetime import timedelta

from apps.accounts.utils.cookie_utils import set_refresh_cookie, set_session_refresh_cookie

REMEMBER_ME_CLAIM = "remember_me"
REMEMBER_ME_LIFETIME = timedelta(days=7)


def apply_session_class(refresh, *, remember_me: bool):
    print("someone using me ")
    """remember_me=True → claim + 7-day lifetime. False → settings default (1 day)."""
    if remember_me:
        refresh[REMEMBER_ME_CLAIM] = True
        refresh.set_exp(lifetime=REMEMBER_ME_LIFETIME)
    return refresh


def is_remember_me(refresh) -> bool:
    return bool(refresh.get(REMEMBER_ME_CLAIM))


def attach_refresh_cookie(response, refresh, *, remember_me: bool) -> None:
    """Persistent cookie for remember-me, session cookie otherwise."""
    if remember_me:
        set_refresh_cookie(response, str(refresh))
    else:
        set_session_refresh_cookie(response, str(refresh))