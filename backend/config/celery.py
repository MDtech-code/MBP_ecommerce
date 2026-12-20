import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('config')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()



from celery.signals import after_setup_logger, after_setup_task_logger


def _protect_celery_logging(**kwargs) -> None:
    # Force settings/.env loading before config.logging reads its environment.
    from django.conf import settings

    _ = settings.LOGGING_CONFIG

    # Local import avoids evaluating logging settings during config package
    # initialization, before Django has read .env.
    from .logging import protect_existing_handlers

    protect_existing_handlers()


after_setup_logger.connect(
    _protect_celery_logging,
    dispatch_uid="mbp-protect-celery-logging",
)
after_setup_task_logger.connect(
    _protect_celery_logging,
    dispatch_uid="mbp-protect-celery-task-logging",
)