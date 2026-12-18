# apps/accounts/utils/cookie_utils.py
from __future__ import annotations
from urllib.parse import quote 
from .session_constants import REMEMBER_ME_LIFETIME
from apps.core.utils.csrf_cookie import clear_csrf_cookie


# ── Cookie configuration ───────────────────────────────────────────────────────


REFRESH_COOKIE_NAME = "refresh_token"

COOKIE_SETTINGS = {
    "httponly": True,
    "secure":True,
    "samesite": "Lax",
    "max_age": REMEMBER_ME_LIFETIME,  
    "path": "/api/accounts/",
}


def set_refresh_cookie(response, refresh_token: str) -> None:
    
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        str(refresh_token),
        **COOKIE_SETTINGS,
    )


def clear_refresh_cookie(response) -> None:
    
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path=COOKIE_SETTINGS["path"],
    )








EMAIL_COOKIE_NAME = "pending_verification_email"

EMAIL_COOKIE_SETTINGS = {
    "httponly": False,   
    "secure": True,      
    "samesite": "Lax",   
    "max_age": 24 * 60 * 60, 
    "path": "/",
}

def set_email_cookie(response, email: str) -> None:
    """Attach the pending-verification email cookie — the frontend reads it on /verify-email."""
    
    response.set_cookie(
        EMAIL_COOKIE_NAME,
        quote(email,safe=""),
        **EMAIL_COOKIE_SETTINGS,
    )

def clear_email_cookie(response) -> None:
    
    response.delete_cookie(
        EMAIL_COOKIE_NAME,
        path=EMAIL_COOKIE_SETTINGS["path"],
    )





# Session variant: no Max-Age → browser deletes it when the tab closes.
# "Remember me" unchecked means exactly this — session-lifetime login.
SESSION_REFRESH_COOKIE_SETTINGS = {
    "httponly": True,
    "secure": True,
    "samesite": "Lax",
    "path": "/api/accounts/",
}


def set_session_refresh_cookie(response, refresh_token: str) -> None:
    """Attach a session-lifetime refresh cookie (Remember me unchecked)."""
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        str(refresh_token),
        **SESSION_REFRESH_COOKIE_SETTINGS,
    )





def clear_auth_cookies(response) -> None:
    """Clear the refresh-token cookie and the CSRF cookie (logout, failed rotation)."""
    clear_refresh_cookie(response)
    clear_csrf_cookie(response)


def clear_email_verification_cookies(response) -> None:
    """Clear the pending-verification email cookie and the CSRF cookie."""
    clear_email_cookie(response)
    clear_csrf_cookie(response)