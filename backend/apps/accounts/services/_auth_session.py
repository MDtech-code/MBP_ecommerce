from __future__ import annotations

from typing import Any,TYPE_CHECKING

from rest_framework_simplejwt.tokens import RefreshToken


from apps.accounts.utils import apply_session_class

if TYPE_CHECKING:
    from apps.accounts.models import User



def issue_auth_session(
    *,
    user: User,
    remember_me: bool = False,
) -> dict[str, Any]:
    refresh = RefreshToken.for_user(user)
    apply_session_class(refresh, remember_me=remember_me)

    return {
        "user": user,
        "access": str(refresh.access_token),
        "refresh": refresh,
        "remember_me": remember_me,
    }