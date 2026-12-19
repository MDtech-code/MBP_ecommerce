from apps.accounts.models import User
from apps.accounts.selectors.user_selectors import create_user_profile
from apps.cart.selectors.cart import create_cart_for_user


def create_account_relations(user: User) -> None:
    create_user_profile(user)
    create_cart_for_user(user)
