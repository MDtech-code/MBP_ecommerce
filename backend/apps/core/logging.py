"""Logging helpers with defensive sensitive-data redaction."""
from __future__ import annotations

import logging
import re
from contextvars import ContextVar, Token
from numbers import Number
from typing import Any
from apps.common.utils.email_utils import mask_email

REDACTED = "[REDACTED]"
CARD_REDACTED = "[CARD REDACTED]"


_SENSITIVE_KEYS = frozenset({
    "password", "passwd", "pwd", "key", "token", "access_token",
    "accesstoken", "refresh_token", "refreshtoken", "id_token", "idtoken",
    "api_key", "apikey", "secret", "client_secret", "clientsecret",
    "authorization", "proxy_authorization", "proxyauthorization", "cookie",
    "cookies", "set_cookie", "setcookie", "session", "sessionid",
    "csrf_token", "csrftoken", "card_number", "cardnumber", "cvv", "cvc",
    "pan", "private_key", "privatekey", "hash_key", "salt",
})
_SENSITIVE_SUFFIXES = (
    "_password", "_passwd", "_pwd", "_key", "_token", "_secret",
    "_authorization", "_cookie", "_card_number", "_cvv", "_cvc", "_salt",
)

# Free-form text and structured values use the same key definitions.
_SENSITIVE_WORDS = tuple(sorted(
    _SENSITIVE_KEYS | {suffix[1:] for suffix in _SENSITIVE_SUFFIXES},
    key=len,
    reverse=True,
))

_STANDARD_ATTRS = frozenset({
    "name", "msg", "args", "levelname", "levelno", "pathname", "filename",
    "module", "exc_info", "exc_text", "stack_info", "lineno", "funcName",
    "created", "msecs", "relativeCreated", "thread", "threadName",
    "processName", "process", "message", "asctime", "taskName",
})

_AUTHORIZATION_RE = re.compile(
    r"(?i)(?P<prefix>\b(?:authorization|proxy-authorization)\s*[:=]\s*)"
    r"(?:(?:bearer|basic|token)\s+)?[^\s,;]+"
)
_BEARER_RE = re.compile(r"(?i)\bbearer\s+[a-z0-9._~+/-]+")

_SENSITIVE_KEY_SOURCE = (
    r"(?:[a-zA-Z0-9]+[-_.])*"
    r"(?:"
    + "|".join(re.escape(word) for word in _SENSITIVE_WORDS)
    + r")"
)

_KEY_VALUE_RE = re.compile(
    r"""
    (?P<prefix>
        (?<![a-zA-Z0-9_])
        (?P<quote>["']?)
        (?P<key>"""
    + _SENSITIVE_KEY_SOURCE
    + r""")
        (?P=quote)
        \s*(?:=|:)\s*
    )
    (?P<value>
        "(?:\\.|[^"\\])*"
        |'(?:\\.|[^'\\])*'
        |\[REDACTED(?::[^\]]+)?\]
        |[^\s,;&}\]]+
    )
    """,
    re.VERBOSE | re.IGNORECASE,
)

_CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]*?){12,18}\d(?!\d)")


_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)


def _normalize_key(key: Any) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(key))
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _is_sensitive_key(key: Any) -> bool:
    normalized = _normalize_key(key)
    final_component = normalized.rsplit("_", 1)[-1]
    return (
        normalized in _SENSITIVE_KEYS
        or final_component in _SENSITIVE_KEYS
        or normalized.endswith(_SENSITIVE_SUFFIXES)
    )


def _luhn_valid(digits: str) -> bool:
    total = 0
    parity = len(digits) % 2
    for index, char in enumerate(digits):
        digit = int(char)
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def _redact_card(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    if 13 <= len(digits) <= 19 and _luhn_valid(digits):
        return CARD_REDACTED
    return match.group(0)


def _redact_authorization(match: re.Match[str]) -> str:
    return f"{match.group('prefix')}{REDACTED}"


def _redact_key_value(match: re.Match[str]) -> str:
    if not _is_sensitive_key(match.group("key")):
        return match.group(0)

    value = match.group("value")
    quote = value[0] if value[:1] in {'"', "'"} else ""
    if value.strip("\"'") == REDACTED:
        return match.group(0)

    return f"{match.group('prefix')}{quote}{REDACTED}{quote}"


def _redact_bearer(match: re.Match[str]) -> str:
    scheme = match.group(0).split()[0]
    return f"{scheme} {REDACTED}"


def redact_text(value: Any) -> str:
    """Redact common secret formats without matching words such as token_expired."""
    text = str(value)
    text = _AUTHORIZATION_RE.sub(_redact_authorization, text)
    text = _KEY_VALUE_RE.sub(_redact_key_value, text)
    text = _BEARER_RE.sub(_redact_bearer, text)
    text = _EMAIL_RE.sub(lambda m: mask_email(m.group(0)), text)
    return _CARD_RE.sub(_redact_card, text)


def redact_value(
    value: Any,
    *,
    key: Any = None,
    _seen: set[int] | None = None,
) -> Any:
    """Recursively redact structured values while preserving safe metadata."""
    if str(key).lower() == "email" and isinstance(value, str):
        return mask_email(value)
    if key is not None and _is_sensitive_key(key):
        return REDACTED

    if value is None or isinstance(value, Number):
        return value
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, bytes):
        return redact_text(value.decode("utf-8", errors="replace"))

    if _seen is None:
        _seen = set()

    if isinstance(value, (dict, list, tuple)):
        identity = id(value)
        if identity in _seen:
            return "<recursive>"

        _seen.add(identity)
        try:
            if isinstance(value, dict):
                return {
                    item_key: redact_value(
                        item_value,
                        key=item_key,
                        _seen=_seen,
                    )
                    for item_key, item_value in value.items()
                }
            if isinstance(value, list):
                return [
                    redact_value(item, _seen=_seen)
                    for item in value
                ]
            return tuple(
                redact_value(item, _seen=_seen)
                for item in value
            )
        finally:
            _seen.remove(identity)

    if isinstance(value, (set, frozenset)):
        items = [redact_value(item, _seen=_seen) for item in value]
        try:
            return type(value)(items)
        except TypeError:
            return items

    return redact_text(str(value))


def _scrub_record(record: logging.LogRecord) -> None:
    """Scrub a record in place; fail closed rather than leaking on errors."""
    try:
        try:
            if record.args is not None:
                # Scrub structured arguments before % interpolation.Trying to
                # recover a nested secret after rendering is unreliable.
                record.args = redact_value(record.args)

            message = record.getMessage()
        except Exception:
            message = f"{record.msg} {record.args!r}"

        record.msg = redact_text(message)
        record.args = None

        for key, value in list(record.__dict__.items()):
            if key not in _STANDARD_ATTRS:
                setattr(record, key, redact_value(value, key=key))

        if record.exc_info and not record.exc_text:
            # Populate the cache before any handler formatter runs. Standard
            # formatters reuse exc_text instead of rendering exc_info again.
            record.exc_text = logging.Formatter().formatException(
                record.exc_info
            )

        if record.exc_text:
            record.exc_text = redact_text(record.exc_text)
        if record.stack_info:
            record.stack_info = redact_text(record.stack_info)

    except Exception:
        record.msg = "[REDACTED: redaction failed]"
        record.message = record.msg
        record.args = None
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None

        for key in list(record.__dict__):
            if key not in _STANDARD_ATTRS:
                setattr(record, key, REDACTED)


_request_id: ContextVar[str | None] = ContextVar(
    "log_request_id",
    default=None,
)


def set_request_id(value: str) -> Token:
    return _request_id.set(value)


def reset_request_id(token: Token) -> None:
    _request_id.reset(token)


def get_request_id() -> str | None:
    return _request_id.get()


class RequestContextFilter(logging.Filter):
    """Add the active request ID without overwriting an explicit value."""

    def filter(self, record: logging.LogRecord) -> bool:
        if getattr(record, "request_id", None) is None:
            request_id = get_request_id()
            if request_id is not None:
                record.request_id = request_id
        return True


class SensitiveDataFilter(logging.Filter):
    """Handler filter that scrubs arguments and custom extra fields."""

    def filter(self, record: logging.LogRecord) -> bool:
        _scrub_record(record)
        return True


class ExtraFieldsFormatter(logging.Formatter):
    """Append custom extras and redact the final rendered output."""

    def format(self, record: logging.LogRecord) -> str:
        try:
            _scrub_record(record)
            base = super().format(record)

            extras = {
                key: value
                for key, value in record.__dict__.items()
                if key not in _STANDARD_ATTRS
            }

            if extras:
                extras_str = " ".join(
                    f"{key}={value!r}"
                    for key, value in extras.items()
                )
                base = f"{base} | {extras_str}"

            return redact_text(base)

        except Exception:
            # Do not emit the original record through logging's stderr error
            # path, and scrub extras before any subsequent handler sees it.
            record.msg = "[REDACTED: formatting failed]"
            record.message = record.msg
            record.args = None
            record.exc_info = None
            record.exc_text = None
            record.stack_info = None

            for key in list(record.__dict__):
                if key not in _STANDARD_ATTRS:
                    setattr(record, key, REDACTED)

            return record.msg


def scrub_sentry_payload(payload: Any, hint: Any = None) -> Any | None:
    """Scrub a Sentry event/breadcrumb/log; drop it if scrubbing fails."""
    del hint  # The hint is not part of the returned payload.
    try:
        return redact_value(payload)
    except Exception:
        return None