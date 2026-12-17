# apps/accounts/models/__init__.py
#
# ─────────────────────────────────────────────────────────────────────────────
# MODELS PACKAGE
#
# Convention for this app:
#   models/<topic>.py        → reviewed models, split by workflow
#   models/auth/             → reviewed auth models (user, tokens, login activity)
#   models/legacy.py         → unreviewed models (verbatim from old models.py)
#   choices/social_provider.py → SocialProvider TextChoices (choices-only, used in accounts)
#
# Every model is re-exported here so callers never change:
#     from apps.accounts.models import User          (works as before)
#     from .models import UserProfile, PendingEmailChange, ...
#
# Django still discovers every model because each module lives under the
# apps.accounts app (app_label is derived from the module path).
#
# When a model in legacy.py gets reviewed, move it into its own module here
# (e.g. models/address.py) and drop it from legacy.py.
# When legacy.py is empty, delete it.
#
# WARNING: never create apps/accounts/models.py next to this package.
# A .py file and a package with the same name cannot coexist — the package
# silently wins and the .py file becomes unreachable.
# ─────────────────────────────────────────────────────────────────────────────
from __future__ import annotations

# ─── Reviewed models: auth ────────────────────────────────────────────────────
from .auth.user import User
from .auth.tokens import (
    BaseVerificationToken,
    EmailVerificationToken,
    PasswordResetToken,
    TokenProblem,
)
from .auth.login_activity import UserLoginActivity

# ─── Reviewed models: social ──────────────────────────────────────────────────
from .social import SocialAccount, SocialProvider

# ─── Unreviewed legacy models ─────────────────────────────────────────────────
from .legacy import (
    UserAddressQuerySet,
    UserAddressManager,
    UserAddress,
    UserProfile,
    PendingEmailChange,
    SecurityPurpose,
    SecurityVerificationOTP,
    SecurityVerifiedSession,
)


__all__ = [
    # reviewed — auth
    "User",
    "BaseVerificationToken",
    "EmailVerificationToken",
    "PasswordResetToken",
    "TokenProblem",
    "UserLoginActivity",
    # reviewed — social
    "SocialAccount",
    "SocialProvider",
    # legacy (legacy.py)
    "UserAddressQuerySet",
    "UserAddressManager",
    "UserAddress",
    "UserProfile",
    "PendingEmailChange",
    "SecurityPurpose",
    "SecurityVerificationOTP",
    "SecurityVerifiedSession",
]
