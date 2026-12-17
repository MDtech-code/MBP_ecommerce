# apps/accounts/utils/session_constants.py
# Shared constants for the remember-me session policy.
# Imports nothing from this app, so both cookie_utils and session_policy can use it.
from __future__ import annotations

from datetime import timedelta

REMEMBER_ME_CLAIM = "remember_me"
REMEMBER_ME_LIFETIME = timedelta(days=7)