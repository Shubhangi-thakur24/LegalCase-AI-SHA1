"""Central logging configuration with credential and bearer-token redaction."""

import logging
import re

_REDACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE), r"\1[REDACTED]"),
    (
        re.compile(
            r"((?:api[_-]?key|token|secret|password|authorization)\s*[=:]\s*)([^\s,;'\"]+)",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
    (re.compile(r"(://[^:\s/@]+:)([^@\s/]+)(@)"), r"\1[REDACTED]\3"),
)


def redact_sensitive_text(text: str) -> str:
    """Mask bearer tokens, inline credentials, and URL passwords."""
    masked = text
    for pattern, replacement in _REDACTION_PATTERNS:
        masked = pattern.sub(replacement, masked)
    return masked


class SecretRedactingFilter(logging.Filter):
    """Logging filter that scrubs credentials from rendered log records and attaches request ID."""

    def filter(self, record: logging.LogRecord) -> bool:
        from backend.core.middleware import get_request_id
        if not hasattr(record, "request_id"):
            record.request_id = get_request_id() or "-"
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        redacted = redact_sensitive_text(rendered)
        if redacted != rendered:
            record.msg = redacted
            record.args = ()
        return True


def configure_logging(level: str = "INFO") -> None:
    """Configure root application logging once and attach secret-redaction and request-id filters."""
    numeric_level = getattr(logging, str(level or "INFO").strip().upper(), logging.INFO)
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=numeric_level,
            format="%(asctime)s %(levelname)s [%(name)s] [%(request_id)s] %(message)s",
        )
    else:
        root_logger.setLevel(numeric_level)

    redactor = SecretRedactingFilter()
    for handler in root_logger.handlers:
        if not any(isinstance(f, SecretRedactingFilter) for f in handler.filters):
            handler.addFilter(redactor)

