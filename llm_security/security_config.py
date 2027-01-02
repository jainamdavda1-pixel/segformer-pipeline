"""Security configuration, limits, and redaction policies for DocuTrust LLM Security."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SecurityConfig:
    """Centralized configuration for LLM security controls and resource caps."""

    # Input / output size limits
    max_document_scan_chars: int = 250_000
    max_text_segment_chars: int = 32_000
    max_untrusted_context_chars: int = 12_000
    max_prompt_chars: int = 24_000
    max_output_chars: int = 12_000
    max_explanation_chars: int = 400
    max_evidence_items: int = 20

    # Gateway execution controls
    request_timeout_seconds: int = 60
    max_retries: int = 1
    rate_limit_max_requests: int = 60
    rate_limit_window_seconds: int = 60

    # Detection thresholds
    suspicious_risk_threshold: float = 0.35
    high_risk_threshold: float = 0.70
    block_threshold: float = 0.90

    # PDF structural & visual text anomaly thresholds
    min_visible_font_size_pt: float = 4.5
    white_color_channel_threshold: float = 0.85
    ocr_mismatch_min_chars: int = 30

    # Allowed outcomes (strictly controlled by deterministic fusion.py)
    allowed_outcomes: tuple[str, ...] = (
        "likely_genuine",
        "likely_manipulated",
        "inconclusive",
    )

    # Allowed security assessment statuses
    allowed_security_statuses: tuple[str, ...] = (
        "safe",
        "suspicious",
        "high_risk",
        "blocked",
        "not_assessed",
    )

    # Dangerous PDF / active content markers
    dangerous_pdf_markers: tuple[str, ...] = (
        "/JavaScript",
        "/JS",
        "/Launch",
        "/OpenAction",
        "/AA",
        "/EmbeddedFile",
        "/RichMedia",
        "/SubmitForm",
    )

    # Session isolation defaults
    redact_pii_in_logs: bool = True
    max_logged_snippet_chars: int = 120
    extra_blocked_phrases: tuple[str, ...] = field(default_factory=tuple)


DEFAULT_SECURITY_CONFIG = SecurityConfig()
