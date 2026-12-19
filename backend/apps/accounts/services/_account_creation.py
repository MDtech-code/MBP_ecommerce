from __future__ import annotations

from typing import TYPE_CHECKING
from apps.accounts.selectors.user_selectors import create_user_profile
from apps.cart.selectors.cart import create_cart_for_user


if TYPE_CHECKING:
    from apps.accounts.models import User

def create_account_relations(user: User) -> None:
    create_user_profile(user)
    create_cart_for_user(user)
