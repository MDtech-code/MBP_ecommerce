# apps/accounts/serializers/__init__.py
#
# ─────────────────────────────────────────────────────────────────────────────
# SERIALIZERS PACKAGE
#
# Convention for this app:
#   serializers/<topic>.py   → reviewed serializers, split by workflow
#   serializers/legacy.py    → unreviewed serializers (verbatim from old serializers.py)
#
# Every serializer is re-exported here so callers never change:
#     from apps.accounts.serializers import LoginSerializer     (works as before)
#
# When a serializer in legacy.py gets reviewed, move it into its own module
# here (e.g. serializers/security.py) and drop it from legacy.py.
# When legacy.py is empty, delete it.
#
# WARNING: never create apps/accounts/serializers.py next to this package.
# A .py file and a package with the same name cannot coexist — the package
# silently wins and the .py file becomes unreachable.
# ─────────────────────────────────────────────────────────────────────────────
from __future__ import annotations

# ─── Reviewed serializers ─────────────────────────────────────────────────────
from .auth import (
    RegisterSerializer,
    LoginSerializer,
)
from .email_verification import (
    EmailVerificationSerializer,
    ResendVerificationSerializer,
)
from .password_reset import (
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
)
from .social_auth import (
    SocialAuthSerializer,
    SUPPORTED_SOCIAL_PROVIDERS,
)

# ─── Unreviewed legacy serializers ────────────────────────────────────────────
from .legacy import (
    UserProfileSerializer,
    ProfileUpdateSerializer,
    UserAddressSerializer,
    UserSerializer,
    AvatarUploadSerializer,
    SendSecurityOTPSerializer,
    VerifySecurityOTPSerializer,
    ChangePasswordSerializer,
    EmailChangeRequestSerializer,
    EmailChangeConfirmSerializer,
    DeleteAccountSerializer,
    SendPhoneOTPSerializer,
    VerifyPhoneOTPSerializer,
)


__all__ = [
    # reviewed
    "RegisterSerializer",
    "LoginSerializer",
    "EmailVerificationSerializer",
    "ResendVerificationSerializer",
    "PasswordResetRequestSerializer",
    "PasswordResetConfirmSerializer",
    "SocialAuthSerializer",
    "SUPPORTED_SOCIAL_PROVIDERS",
    # legacy (legacy.py)
    "UserProfileSerializer",
    "ProfileUpdateSerializer",
    "UserAddressSerializer",
    "UserSerializer",
    "AvatarUploadSerializer",
    "SendSecurityOTPSerializer",
    "VerifySecurityOTPSerializer",
    "ChangePasswordSerializer",
    "EmailChangeRequestSerializer",
    "EmailChangeConfirmSerializer",
    "DeleteAccountSerializer",
    "SendPhoneOTPSerializer",
    "VerifyPhoneOTPSerializer",
]
