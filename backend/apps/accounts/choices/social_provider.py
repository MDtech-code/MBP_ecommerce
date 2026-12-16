# apps/accounts/choices/social_provider.py
# Moved verbatim from the old apps/accounts/models.py (SocialProvider).
from django.db import models
from django.utils.translation import gettext_lazy as _


# ─────────────────────────────────────────────────────────────────────────────
# SOCIAL ACCOUNT
# ─────────────────────────────────────────────────────────────────────────────


class SocialProvider(models.TextChoices):
    GOOGLE   = "google",   _("Google")
    FACEBOOK = "facebook", _("Facebook")
    APPLE    = "apple",    _("Apple")

