"""Structured logging with automatic secret & presigned-URL redaction."""

import json
import logging
import re
from typing import Any

_REDACT_PATTERNS = [
    (re.compile(r"postgresql(?:\+\w+)?://[^\s\"']+"), "postgresql://***REDACTED***"),
    (re.compile(r"(X-Amz-Signature=)[^&\s\"']+"), r"\1***REDACTED***"),
    (re.compile(r"(X-Amz-Credential=)[^&\s\"']+"), r"\1***REDACTED***"),
    (re.compile(r"(AQ\.[A-Za-z0-9_-]{10,})"), "***REDACTED_GEMINI_KEY***"),
    (re.compile(r"(sb_secret_[A-Za-z0-9_-]+)"), "***REDACTED_SUPABASE_KEY***"),
    (re.compile(r"(K00[A-Za-z0-9/+=]{10,})"), "***REDACTED_B2_KEY***"),
]


def sanitize_text(value: str) -> str:
    out = value
    for pat, repl in _REDACT_PATTERNS:
        out = pat.sub(repl, out)
    return out


class StructuredLogger:
    def __init__(self, name: str = "aidjstudio"):
        self._logger = logging.getLogger(name)
        if not self._logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._logger.addHandler(handler)
        self._logger.setLevel(logging.INFO)

    def log(self, level: str, event: str, **fields: Any) -> None:
        safe_fields = {
            k: sanitize_text(str(v)) if isinstance(v, str) else v
            for k, v in fields.items()
            if k not in {"password", "secret", "api_key", "token"}
        }
        payload = {"level": level.upper(), "event": event, **safe_fields}
        msg = json.dumps(payload, ensure_ascii=False, default=str)
        getattr(self._logger, level.lower(), self._logger.info)(msg)


logger = StructuredLogger()
