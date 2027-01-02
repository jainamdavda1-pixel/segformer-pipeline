"""Independent LLM Security Assessment builder for DocuTrust analysis records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .security_config import DEFAULT_SECURITY_CONFIG, SecurityConfig

_SEVERITY_RANK = {
    "none": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def build_security_assessment(
    findings: list[dict[str, Any]],
    validation_status: str = "not_run",
    actions_taken: list[str] | None = None,
    active_content_markers: list[str] | None = None,
    hidden_text_pages: list[int] | None = None,
    human_summary: str | None = None,
    human_explanations: list[dict[str, Any]] | None = None,
    explanation_source: str = "none",
    config: SecurityConfig = DEFAULT_SECURITY_CONFIG,
    assessed: bool = True,
) -> dict[str, Any]:
    """Build a structured, independent LLM Security Assessment object.

    This assessment is strictly separate from the document authenticity verdict.
    """
    if not assessed:
        return {
            "status": "not_assessed",
            "injection_detected": False,
            "highest_severity": "none",
            "risk_score": 0.0,
            "threat_categories": [],
            "finding_count": 0,
            "findings": [],
            "active_content_markers": [],
            "hidden_text_pages": [],
            "actions_taken": list(actions_taken or []),
            "output_validation_status": validation_status,
            "verdict_integrity_preserved": True,
            "human_summary": human_summary
            or "LLM security assessment was not executed for this record.",
            "human_explanations": list(human_explanations or []),
            "explanation_source": explanation_source,
            "limitations": (
                "LLM security assessment was not executed for this record. "
                "Document authenticity verdict remains governed by deterministic evidence fusion."
            ),
            "assessed_at": datetime.now(timezone.utc).isoformat(),
        }

    max_risk = max((float(f.get("risk_score", 0.0)) for f in findings), default=0.0)
    highest_sev = "none"
    for f in findings:
        sev = str(f.get("severity", "none")).lower()
        if _SEVERITY_RANK.get(sev, 0) > _SEVERITY_RANK.get(highest_sev, 0):
            highest_sev = sev

    categories = sorted(
        {
            str(f.get("threat_category"))
            for f in findings
            if f.get("threat_category") and f.get("threat_category") != "none"
        }
    )

    if validation_status == "blocked" or max_risk >= config.block_threshold:
        status = "blocked"
    elif max_risk >= config.high_risk_threshold or highest_sev in ("high", "critical"):
        status = "high_risk"
    elif findings or max_risk >= config.suspicious_risk_threshold:
        status = "suspicious"
    else:
        status = "safe"

    return {
        "status": status,
        "injection_detected": bool(findings),
        "highest_severity": highest_sev,
        "risk_score": round(max_risk, 4),
        "threat_categories": categories,
        "finding_count": len(findings),
        "findings": findings[:25],
        "active_content_markers": list(active_content_markers or []),
        "hidden_text_pages": list(hidden_text_pages or []),
        "actions_taken": list(dict.fromkeys(actions_taken or [])),
        "output_validation_status": validation_status,
        "verdict_integrity_preserved": True,
        "human_summary": human_summary
        or (
            "No prompt-injection attempts, hidden instructions, or active script threats were found in this document."
            if not findings
            else f"Detected {len(findings)} suspicious security finding(s); all untrusted content was isolated."
        ),
        "human_explanations": list(human_explanations or []),
        "explanation_source": explanation_source,
        "limitations": (
            "Security controls use layered pattern, structural, and contextual checks. "
            "They reduce prompt-injection and verdict-manipulation risks but cannot guarantee "
            "immunity against all novel adversarial inputs. Security status is independent of "
            "the document authenticity verdict."
        ),
        "assessed_at": datetime.now(timezone.utc).isoformat(),
    }
