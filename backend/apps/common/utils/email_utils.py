def mask_email(email: str) -> str:
    """Mask valid addresses; return ``[REDACTED]`` for malformed input.

    Example: ``user@example.com`` → ``u***@example.com``.
    """
    if not isinstance(email, str):
        return "[REDACTED]"

    local, separator, domain = email.partition("@")
    if not separator or not local or not domain:
        return "[REDACTED]"
    return f"{local[0]}***@{domain}"
