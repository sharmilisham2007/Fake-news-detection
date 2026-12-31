"""Structured JSON logging with automatic redaction of sensitive keys (SEC-11)."""

import json
import logging
import re
import sys
from datetime import datetime, timezone

_REDACT_PATTERNS = re.compile(
    r"(password|token|authorization|secret|api_key|cookie)",
    re.IGNORECASE,
)


class SafeJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        msg = record.getMessage()
        if _REDACT_PATTERNS.search(msg):
            # Redact key=value or "key": "value" patterns
            msg = re.sub(
                r'((?:password|token|authorization|secret|api_key|cookie)["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+',
                r"\1[REDACTED]",
                msg,
                flags=re.IGNORECASE,
            )
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": msg,
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(SafeJsonFormatter())
    root.handlers.clear()
    root.addHandler(handler)
