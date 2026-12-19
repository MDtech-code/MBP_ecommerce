# apps/accounts/selectors/token_selectors.py
from apps.accounts.models import EmailVerificationToken
from apps.accounts.models import PasswordResetToken


def rotate_unused_tokens(model, user) -> int:
    """Token rotation: mark all unused tokens of this user as used. Returns count."""
    return model.objects.filter(user=user, is_used=False).update(is_used=True)


def _create_token(model, user, *, rotate_existing: bool):
    if rotate_existing:
        rotate_unused_tokens(model, user)

    return model.objects.create(user=user)

def get_verification_token_with_user(token_value: str) -> "EmailVerificationToken | None":
    """
    Return this token row with its user preloaded, or None if not found.
    Locks the token row and its user row, so is_verified is fresh after waiting
    for a concurrent request. Must be called inside transaction.atomic().
    """
    return (
        EmailVerificationToken.objects
        .select_related("user")
        .select_for_update(of=("self", "user"))
        .filter(token=token_value)
        .first()
    )


def create_verification_token(user,*,rotate_existing: bool = False) -> "EmailVerificationToken":
    return _create_token(
        EmailVerificationToken,
        user,
        rotate_existing=rotate_existing,
    )








def create_password_reset_token(user) -> "PasswordResetToken":
    return _create_token(
        PasswordResetToken,
        user,
        rotate_existing=True,
    )


def get_password_reset_token_with_user(token_value: str) -> "PasswordResetToken | None":
    """
    Return this reset token row with its user preloaded, or None if not found.
    Locks the token row (not the user row). Must be called inside transaction.atomic().
    """
    return (
        PasswordResetToken.objects
        .select_related("user")
        .select_for_update(of=("self",))
        .filter(token=token_value)
        .first()
    )