"""Django logging configuration.

Console logging is always enabled. File logging is opt-in through LOG_TO_FILE
and is intended only for a single-process local development run. Standard
library rotation is not safe for multiple processes sharing the same files;
use console collection or a multi-process-safe handler in web/Celery deployments.
"""
from __future__ import annotations

import logging
import logging.config
import os
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = BASE_DIR / "logs"

APPS = [
    "accounts", "analytics", "cart", "common", "contact", "core",
    "coupons", "logistics", "notifications", "orders", "payments",
    "products", "recomendations", "returns", "reviews", "tax", "wishlist",
]

LOG_TO_FILE = os.getenv("LOG_TO_FILE", "").strip().lower() in {
    "1", "true", "yes", "on",
}
ROTATE_MAX_BYTES = int(
    os.getenv("LOG_ROTATE_MAX_BYTES", str(5 * 1024 * 1024))
)
ROTATE_BACKUP_COUNT = int(os.getenv("LOG_ROTATE_BACKUPS", "3"))

if ROTATE_MAX_BYTES <= 0:
    raise ValueError("LOG_ROTATE_MAX_BYTES must be greater than zero")
if ROTATE_BACKUP_COUNT < 0:
    raise ValueError("LOG_ROTATE_BACKUPS cannot be negative")
if LOG_TO_FILE:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

FILTERS = {
    "request_context": {
        "()": "apps.core.logging.RequestContextFilter",
    },
    "sensitive_data": {
        "()": "apps.core.logging.SensitiveDataFilter",
    },
}
HANDLER_FILTERS = ["request_context", "sensitive_data"]

FORMATTERS = {
    "verbose": {
        "()": "apps.core.logging.ExtraFieldsFormatter",
        "format": "[{asctime}] {levelname} {name} {message}",
        "style": "{",
        "datefmt": "%Y-%m-%d %H:%M:%S",
    },
}


def _handler(
    class_path: str,
    level: str,
    **options: Any,
) -> dict[str, Any]:
    """Build every configured handler with the same protection."""
    return {
        "class": class_path,
        "level": level,
        "formatter": "verbose",
        "filters": list(HANDLER_FILTERS),
        **options,
    }


def _rotating_file(filename: str, level: str) -> dict[str, Any]:
    return _handler(
        "logging.handlers.RotatingFileHandler",
        level,
        filename=str(LOGS_DIR / filename),
        maxBytes=ROTATE_MAX_BYTES,
        backupCount=ROTATE_BACKUP_COUNT,
        encoding="utf-8",
        delay=True,
    )


HANDLERS: dict[str, dict[str, Any]] = {
    "console": _handler(
        "logging.StreamHandler",
        "DEBUG",
        stream="ext://sys.stderr",
    ),
}

if LOG_TO_FILE:
    HANDLERS["file"] = _rotating_file("django.log", "DEBUG")
    for app in APPS:
        HANDLERS[f"{app}_file"] = _rotating_file(
            f"{app}.log",
            "INFO",
        )


def _handler_names(app: str | None = None) -> list[str]:
    names = ["console"]
    if LOG_TO_FILE:
        names.append(f"{app}_file" if app is not None else "file")
    return names


LOGGERS = {
    f"apps.{app}": {
        "handlers": _handler_names(app),
        "level": "DEBUG",
        "propagate": False,
    }
    for app in APPS
}

LOGGERS.update({
    "celery": {
        "handlers": _handler_names(),
        "level": "INFO",
        "propagate": False,
    },
    "django": {
        "handlers": _handler_names(),
        "level": "INFO",
        "propagate": False,
    },
    "django.server": {
        "handlers": _handler_names(),
        "level": "INFO",
        "propagate": False,
    },
})

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": FILTERS,
    "formatters": FORMATTERS,
    "handlers": HANDLERS,
    "loggers": LOGGERS,
    "root": {
        "handlers": _handler_names(),
        "level": "WARNING",
    },
}


def _active_handlers() -> Iterator[logging.Handler]:
    """Yield each handler attached to root or a named logger once."""
    seen: set[int] = set()
    loggers = [logging.root]
    loggers.extend(
        logger
        for logger in list(logging.root.manager.loggerDict.values())
        if isinstance(logger, logging.Logger)
    )

    for logger in loggers:
        for handler in logger.handlers:
            if id(handler) not in seen:
                seen.add(id(handler))
                yield handler


def protect_handler(handler: logging.Handler) -> None:
    """Attach context then redaction, without duplicating either filter."""
    from apps.core.logging import RequestContextFilter, SensitiveDataFilter

    for existing in list(handler.filters):
        if isinstance(
            existing,
            (RequestContextFilter, SensitiveDataFilter),
        ):
            handler.removeFilter(existing)

    handler.addFilter(RequestContextFilter())
    handler.addFilter(SensitiveDataFilter())


def protect_existing_handlers() -> None:
    """Cover Django/Celery/third-party handlers present at setup time."""
    for handler in _active_handlers():
        protect_handler(handler)


def configure_logging(config: dict[str, Any]) -> None:
    """Django LOGGING_CONFIG callable, including handlers installed first."""
    logging.config.dictConfig(config)
    protect_existing_handlers()


LOGGING_CONFIG = "config.logging.configure_logging"