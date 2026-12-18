# apps/accounts/selectors/token_selectors.py
from apps.accounts.models import EmailVerificationToken
from apps.accounts.models import PasswordResetToken


def rotate_unused_tokens(model, user) -> int:
    """Token rotation: mark all unused tokens of this user as used. Returns count."""
    return model.objects.filter(user=user, is_used=False).update(is_used=True)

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


def create_verification_token(user) -> "EmailVerificationToken":
    """Create a fresh EmailVerificationToken for this user (expiry auto-set in save())."""
    return EmailVerificationToken.objects.create(user=user)


def expire_unused_tokens(user) -> int:
    """Token rotation: mark all unused tokens of this user as used. Returns count."""
    return rotate_unused_tokens(EmailVerificationToken, user)





def create_password_reset_token(user) -> "PasswordResetToken":
    """Token rotation: expire this user's unused reset tokens, then create a fresh one."""
    rotate_unused_tokens(PasswordResetToken, user)
    return PasswordResetToken.objects.create(user=user)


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