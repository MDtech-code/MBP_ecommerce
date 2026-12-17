# apps/accounts/selectors/user_selectors.py

from apps.accounts.validators import clean_email
from apps.accounts.models import User,UserProfile,EmailVerificationToken




def get_user_by_email(email: str) -> User | None:
    """Return User with this email or None. Used for existence checks."""
    return User.objects.filter(email=clean_email(email)).first()

def get_active_user_by_email(email:str)->User | None:
    """Return Active User with this email or None. Used for existence checks."""
    return  User.objects.get(email=email, is_active=True)




def get_user_by_id(user_id: int) -> "User | None":
    """Return the user with this primary key, or None if missing."""
    return User.objects.filter(id=user_id).first()

def email_exists(email: str, exclude_user_id: int | None = None) -> bool:
    """Return True if this email is already registered."""
    qs = User.objects.filter(email=clean_email(email))
    if exclude_user_id:
        qs = qs.exclude(id=exclude_user_id)
    return qs.exists()



def create_user_profile(user) -> "UserProfile":
    return UserProfile.objects.create(user=user)

