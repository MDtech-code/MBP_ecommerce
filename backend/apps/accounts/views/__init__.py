# apps/accounts/views/__init__.py
#
# ─────────────────────────────────────────────────────────────────────────────
# REVIEWED VIEWS PACKAGE  (plural = package of reviewed views)
#
# Convention for this app:
#   views/            → reviewed views, split by workflow (this package)
#   ../view.py        → unreviewed legacy views (singular = not yet reviewed)
#
# Every view class is re-exported here so callers never change:
#     from apps.accounts.views import LoginView      (works as before)
#
# When a workflow in ../view.py gets reviewed, move it into its own module
# here (e.g. views/security.py) and drop its import from ../view.py.
# When ../view.py is empty, delete it.
#
# WARNING: never create apps/accounts/views.py next to this package.
# A .py file and a package with the same name cannot coexist — the package
# silently wins and the .py file becomes unreachable.
# ─────────────────────────────────────────────────────────────────────────────
from __future__ import annotations

# ─── Reviewed views ───────────────────────────────────────────────────────────
from .auth import (
    RegisterView,
    LoginView,
    LogoutView,
    TokenRefreshView,
)
from .email_verification import (
    VerifyEmailView,
    ResendVerificationView,
)
from .password_reset import (
    PasswordResetRequestView,
    PasswordResetConfirmView,
)
from .social_auth import SocialAuthView

# ─── Unreviewed legacy views (from sibling ../view.py) ────────────────────────
from ..view import (
    ProfileView,
    AvatarUploadView,
    AddressListCreateView,
    AddressDetailView,
    AddressSetDefaultView,
    SendSecurityOTPView,
    VerifySecurityOTPView,
    ChangePasswordView,
    EmailChangeRequestView,
    EmailChangeConfirmView,
    DeleteAccountView,
    SendPhoneOTPView,
    VerifyPhoneOTPView,
)


__all__ = [
    # reviewed
    "RegisterView",
    "LoginView",
    "LogoutView",
    "TokenRefreshView",
    "VerifyEmailView",
    "ResendVerificationView",
    "PasswordResetRequestView",
    "PasswordResetConfirmView",
    "SocialAuthView",
    # legacy (../view.py)
    "ProfileView",
    "AvatarUploadView",
    "AddressListCreateView",
    "AddressDetailView",
    "AddressSetDefaultView",
    "SendSecurityOTPView",
    "VerifySecurityOTPView",
    "ChangePasswordView",
    "EmailChangeRequestView",
    "EmailChangeConfirmView",
    "DeleteAccountView",
    "SendPhoneOTPView",
    "VerifyPhoneOTPView",
]
