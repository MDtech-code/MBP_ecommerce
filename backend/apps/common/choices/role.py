from django.db import models
from django.utils.translation import gettext_lazy as _

class Role(models.TextChoices):
    """System-wide user roles controlling access permissions"""

    CUSTOMER = 'CU', _('Customer')
    ADMIN = 'AD', _('Admin')