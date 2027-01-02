"""Privacy-preserving structured security event logger with PII redaction."""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from .security_config import DEFAULT_SECURITY_CONFIG, SecurityConfig

logger = logging.getLogger("docutrust.llm_security")

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\d)")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
_API_KEY_RE = re.compile(
    r"(?:sk-[A-Za-z0-9]{16,}|Bearer\s+[A-Za-z0-9._-]{12,}|(?:api[_-]?key|token|secret)\s*[:=]\s*\S+)",
    re.IGNORECASE,
)
_PATH_RE = re.compile(r"/(?:Users|home|var|etc|tmp)/[^\s\"']+")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def redact_sensitive_text(text: str, max_len: int = 120) -> str:
    """Redact PII, secrets, and local filesystem paths before logging."""
    if not text:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub(" ", str(text))
    cleaned = _API_KEY_RE.sub("[REDACTED_SECRET]", cleaned)
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _SSN_RE.sub("[REDACTED_SSN]", cleaned)
    cleaned = _CARD_RE.sub("[REDACTED_CARD]", cleaned)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    cleaned = _PATH_RE.sub("[REDACTED_PATH]", cleaned)
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


def contains_pii(text: str) -> bool:
    """Return True if common PII or secret patterns appear in text."""
    if not text:
        return False
    return bool(
        _EMAIL_RE.search(text)
        or _SSN_RE.search(text)
        or _CARD_RE.search(text)
        or _API_KEY_RE.search(text)
    )


class SecurityLogger:
    """Session-isolated structured security event recorder."""

    def __init__(
        self,
        session_id: str | None = None,
        config: SecurityConfig = DEFAULT_SECURITY_CONFIG,
    ) -> None:
        self.session_id = session_id or f"sec-{uuid.uuid4().hex[:12]}"
        self.config = config
        self._events: list[dict[str, Any]] = []

    def log_event(
        self,
        event_type: str,
        severity: str = "info",
        document_id: str | None = None,
        details: dict[str, Any] | None = None,
        message: str = "",
    ) -> dict[str, Any]:
        """Record a sanitized security event without raw prompts or unredacted PII."""
        safe_details: dict[str, Any] = {}
        for key, value in (details or {}).items():
            lowered = key.lower()
            if any(
                blocked in lowered
                for blocked in ("raw_prompt", "full_prompt", "raw_document", "password", "secret", "token")
            ):
                safe_details[key] = "[OMITTED_FOR_SECURITY]"
            elif isinstance(value, str):
                safe_details[key] = (
                    redact_sensitive_text(value, self.config.max_logged_snippet_chars)
                    if self.config.redact_pii_in_logs
                    else value[: self.config.max_logged_snippet_chars]
                )
            elif isinstance(value, (int, float, bool)) or value is None:
                safe_details[key] = value
            elif isinstance(value, list):
                safe_details[key] = [
                    redact_sensitive_text(str(item), self.config.max_logged_snippet_chars)
                    if isinstance(item, str) and self.config.redact_pii_in_logs
                    else item
                    for item in value[:10]
                ]
            else:
                safe_details[key] = redact_sensitive_text(
                    str(value), self.config.max_logged_snippet_chars
                )

        record = {
            "event_id": f"EVT-{uuid.uuid4().hex[:8].upper()}",
            "session_id": self.session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "severity": severity,
            "document_id": document_id,
            "message": redact_sensitive_text(message, 200) if self.config.redact_pii_in_logs else message[:200],
            "details": safe_details,
        }
        self._events.append(record)
        logger.info(
            "[%s] %s (%s) doc=%s: %s",
            self.session_id,
            event_type,
            severity,
            document_id or "-",
            record["message"],
        )
        return record

    def get_events(self) -> list[dict[str, Any]]:
        """Return a shallow copy of recorded events for this session."""
        return list(self._events)

    def clear(self) -> None:
        """Clear session events."""
        self._events.clear()
