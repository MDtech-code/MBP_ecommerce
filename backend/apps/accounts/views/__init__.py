# apps/accounts/views/__init__.py
#
# ─────────────────────────────────────────────────────────────────────────────
# VIEWS PACKAGE
#
# Convention for this app:
#   views/<topic>.py   → reviewed views, split by workflow
#   views/legacy.py    → unreviewed views (moved here verbatim from old views.py)
#
# Every view class is re-exported here so callers never change:
#     from apps.accounts.views import LoginView      (works as before)
#
# When a workflow in legacy.py gets reviewed, move it into its own module
# here (e.g. views/security.py) and drop it from legacy.py.
# When legacy.py is empty, delete it.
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

# ─── Unreviewed legacy views ──────────────────────────────────────────────────
from .legacy import (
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
    # legacy (legacy.py)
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
