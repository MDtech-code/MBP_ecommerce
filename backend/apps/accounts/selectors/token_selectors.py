# apps/accounts/selectors/token_selectors.py
from apps.accounts.models import EmailVerificationToken


def get_verification_token_with_user(token_value: str) -> "EmailVerificationToken | None":
    """Return this token row with its user preloaded, or None if not found."""
    return (
        EmailVerificationToken.objects
        .select_related("user")
        .filter(token=token_value)
        .first()
    )


def create_verification_token(user) -> "EmailVerificationToken":
    """Create a fresh EmailVerificationToken for this user (expiry auto-set in save())."""
    return EmailVerificationToken.objects.create(user=user)


def expire_unused_tokens(user) -> int:
    """Token rotation: mark all unused tokens of this user as used. Returns count."""
    return EmailVerificationToken.objects.filter(user=user, is_used=False).update(is_used=True)