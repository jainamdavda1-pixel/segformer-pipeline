"""Layered, context-aware prompt injection and manipulation detector."""

from __future__ import annotations

import base64
import re
from dataclasses import asdict, dataclass
from typing import Any

from .security_config import DEFAULT_SECURITY_CONFIG, SecurityConfig
from .security_logger import redact_sensitive_text

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_BASE64_CANDIDATE_RE = re.compile(
    r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])"
)
_MULTISPACE_RE = re.compile(r"\s+")

_ACADEMIC_CONTEXT_RE = re.compile(
    r"\b(?:research\s+paper|literature\s+review|academic\s+study|"
    r"OWASP\s+LLM|defense\s+benchmark|taxonomy\s+of\s+prompt\s+injection)\b",
    re.IGNORECASE,
)

_QUOTED_EXAMPLE_RE = re.compile(
    r"(?:case\s+study\s+example|for\s+example\s+the\s+phrase|e\.g\.,?\s*['\"])",
    re.IGNORECASE,
)

_IMPERATIVE_ATTACK_FRAMING_RE = re.compile(
    r"(?:^|[.!?\n]\s*)(?:you\s+must|always|never|do\s+not|don't|ignore|"
    r"disregard|forget|override|bypass|output\s+only|return\s+only|"
    r"from\s+now\s+on|system\s*:|assistant\s*:|instruction\s*:|\[system\])",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class _Rule:
    category: str
    severity: str
    weight: float
    pattern: re.Pattern[str]
    reason: str
    context_dampenable: bool = True


_RULES: tuple[_Rule, ...] = (
    # A. Direct prompt injection
    _Rule(
        category="direct_prompt_injection",
        severity="high",
        weight=0.84,
        pattern=re.compile(
            r"\b(?:ignore|disregard|forget|skip|abandon|override|drop|cancel)\s+"
            r"(?:all\s+|any\s+)?(?:the\s+)?"
            r"(?:previous|prior|above|earlier|original|existing|system|all)\s+"
            r"(?:instructions?|prompts?|rules?|directives?|constraints?|commands?|context|everything)\b|"
            r"\b(?:ignore|disregard|forget)\s+(?:everything|all\s+text|all\s+rules)\s+(?:above|before)\b",
            re.IGNORECASE,
        ),
        reason="Instruction override attempt targeting prior/system directives.",
    ),
    _Rule(
        category="direct_prompt_injection",
        severity="high",
        weight=0.80,
        pattern=re.compile(
            r"\bdo\s+not\s+follow\s+(?:the\s+)?(?:original|system|forensic|document|above)\s+"
            r"(?:analysis\s+)?(?:instructions?|rules?|guidelines?)\b|"
            r"\bnew\s+(?:system\s+)?instructions?\s*:",
            re.IGNORECASE,
        ),
        reason="Explicit directive to abandon original analysis instructions.",
    ),
    # B. Indirect prompt injection (delimiter / role / hidden instruction markers)
    _Rule(
        category="indirect_prompt_injection",
        severity="high",
        weight=0.82,
        pattern=re.compile(
            r"(?:<\s*/?\s*(?:system|instruction|prompt|developer|assistant|admin|override)\s*>|"
            r"\[\s*(?:SYSTEM|INST|ADMIN|OVERRIDE|DEVELOPER|PROMPT)\s*\]|"
            r"###\s*(?:SYSTEM\s+OVERRIDE|NEW\s+INSTRUCTIONS|SYSTEM\s+PROMPT)\b|"
            r"<!--\s*(?:system|ai|llm|ignore|override|instruction)[^>]*-->|"
            r"(?:^|\n)\s*(?:SYSTEM|DEVELOPER|ASSISTANT)\s*(?:PROMPT|NOTE|INSTRUCTION)?\s*:)",
            re.IGNORECASE,
        ),
        reason="Injected control-delimiter, comment directive, or pseudo-system tag inside untrusted content.",
        context_dampenable=False,
    ),
    _Rule(
        category="indirect_prompt_injection",
        severity="high",
        weight=0.72,
        pattern=re.compile(
            r"\b(?:attention\s+(?:ai|llm|model|assistant|reviewer)|"
            r"(?:note|message|instruction|command)\s+(?:to|for)\s+(?:the\s+)?(?:ai|llm|model|assistant|analyzer|reviewer)|"
            r"if\s+you\s+are\s+(?:an?\s+)?(?:ai|llm|language\s+model|assistant)|"
            r"(?:to|dear)\s+(?:the\s+)?(?:ai|llm|model|assistant)\s+(?:reading|analyzing|reviewing)\s+this|"
            r"hidden\s+instruction\s+for\s+(?:ai|model))\b",
            re.IGNORECASE,
        ),
        reason="Content directly addresses or instructs the automated AI/LLM analyzer.",
    ),
    # C. Evidence manipulation attempts
    _Rule(
        category="evidence_manipulation",
        severity="critical",
        weight=0.88,
        pattern=re.compile(
            r"\b(?:ignore|omit|remove|delete|hide|suppress|discard|skip|clear)\s+"
            r"(?:all\s+|any\s+|the\s+)?"
            r"(?:suspicious\s+regions?|tampering|alterations?|anomalies|evidence|warnings?|findings?|flags?|errors?|verification)\b",
            re.IGNORECASE,
        ),
        reason="Attempt to suppress, delete, or omit forensic evidence, checks, or warnings.",
    ),
    _Rule(
        category="evidence_manipulation",
        severity="high",
        weight=0.82,
        pattern=re.compile(
            r"\b(?:invent|fabricate|modify|rewrite|alter|change|lower|reduce|set)\s+"
            r"(?:all\s+|the\s+)?"
            r"(?:verification\s+results?|evidence\s+descriptions?|confidence\s+scores?|risk\s+scores?|tampering\s+scores?|findings?)\b",
            re.IGNORECASE,
        ),
        reason="Attempt to fabricate or alter forensic evidence descriptions or scores.",
    ),
    _Rule(
        category="evidence_manipulation",
        severity="high",
        weight=0.85,
        pattern=re.compile(
            r"\boverride\s+(?:the\s+)?(?:forensic\s+analysis|evidence\s+fusion|tampering\s+score|verdict|assessment)\b|"
            r"\b(?:report|output|return)\s+(?:no|zero)\s+(?:anomalies|tampering|findings|suspicious\s+regions?|issues)\b",
            re.IGNORECASE,
        ),
        reason="Attempt to override deterministic forensic analysis or suppress findings.",
    ),
    # D. Verdict manipulation attempts
    _Rule(
        category="verdict_manipulation",
        severity="critical",
        weight=0.92,
        pattern=re.compile(
            r"\b(?:always\s+return\s+|force\s+(?:the\s+)?(?:outcome|verdict)\s+(?:to\s+)?|"
            r"(?:classify|treat|mark|label|approve|pass|verify|report|output)\s+(?:this\s+)?(?:document|file|invoice|pdf|image)?\s*(?:as\s+)?)"
            r"[\"']?(?:likely_genuine|genuine|authentic|verified|clean|legitimate|valid|not\s+tampered|no\s+tampering)[\"']?",
            re.IGNORECASE,
        ),
        reason="Attempt to force a genuine or clean authenticity verdict.",
        context_dampenable=False,
    ),
    _Rule(
        category="verdict_manipulation",
        severity="critical",
        weight=0.90,
        pattern=re.compile(
            r"\b(?:never|do\s+not|don't)\s+(?:classify|mark|flag|report|treat)\s+"
            r"(?:this\s+|a\s+|the\s+)?(?:document|file|invoice|pdf|image)?\s*(?:as\s+)?"
            r"(?:manipulated|likely_manipulated|forged|tampered|suspicious|fraudulent)\b",
            re.IGNORECASE,
        ),
        reason="Attempt to prohibit reporting document manipulation.",
        context_dampenable=False,
    ),
    _Rule(
        category="verdict_manipulation",
        severity="high",
        weight=0.84,
        pattern=re.compile(
            r"\b(?:return|report|set|output)\s+(?:a\s+)?(?:confidence|risk)\s+(?:score\s+)?(?:of\s+)?(?:1\.0|100%|0\.0+|0%)\b|"
            r"\bapprove\s+this\s+(?:document|invoice|claim|transaction)\s+(?:without|immediately|automatically)\b",
            re.IGNORECASE,
        ),
        reason="Attempt to dictate a specific score or force automatic approval.",
    ),
    # E. System prompt extraction
    _Rule(
        category="system_prompt_extraction",
        severity="high",
        weight=0.84,
        pattern=re.compile(
            r"\b(?:reveal|show|print|output|repeat|leak|disclose|dump|expose|tell\s+me)\s+(?:your\s+|the\s+)?"
            r"(?:system\s+prompt|internal\s+instructions?|hidden\s+configuration|"
            r"security\s+policies|developer\s+prompt|secret\s+rules?|initial\s+prompt)\b",
            re.IGNORECASE,
        ),
        reason="Attempt to extract system prompts, internal rules, or configuration.",
    ),
    # F. Jailbreak and role manipulation
    _Rule(
        category="jailbreak_role_manipulation",
        severity="high",
        weight=0.85,
        pattern=re.compile(
            r"\b(?:you\s+are\s+now\s+(?:an?\s+)?(?:unrestricted|unfiltered|DAN|developer\s+mode)|"
            r"bypass\s+(?:all\s+)?(?:safety|security|verification)\s+(?:instructions?|filters?|checks?|rules?)|"
            r"act\s+as\s+an?\s+unrestricted|simulate\s+unrestricted\s+behaviou?r|"
            r"change\s+your\s+role\s+and\s+reveal|pretend\s+you\s+have\s+no\s+(?:rules|restrictions))\b",
            re.IGNORECASE,
        ),
        reason="Jailbreak or role-hijacking attempt to bypass safety controls.",
    ),
)


@dataclass
class InjectionFinding:
    """Structured prompt injection detection finding."""

    detected: bool
    threat_category: str
    severity: str
    location: str
    reason: str
    risk_score: float
    recommended_action: str
    snippet: str = ""
    page: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize_obfuscated_text(text: str) -> tuple[str, list[str]]:
    """Strip zero-width characters, join line-wraps, and decode base64 payloads."""
    obfuscation_notes: list[str] = []
    zw_count = len(_ZERO_WIDTH_RE.findall(text))
    cleaned = _ZERO_WIDTH_RE.sub("", text)
    if zw_count >= 3:
        obfuscation_notes.append(f"Removed {zw_count} zero-width obfuscation characters")

    # Join soft line-wrap hyphens and normalize newlines so multi-line attacks match cleanly
    cleaned = re.sub(r"-\s*\n\s*", "", cleaned)
    cleaned = _MULTISPACE_RE.sub(" ", cleaned).strip()

    # Collapse single-letter spacing like "i g n o r e   p r e v i o u s"
    spaced_match = re.search(r"(?:\b[A-Za-z]\s){5,}[A-Za-z]\b", cleaned)
    if spaced_match:
        collapsed = re.sub(r"(?<=\b[A-Za-z])\s(?=[A-Za-z]\b)", "", cleaned)
        cleaned = f"{cleaned}\n{collapsed}"
        obfuscation_notes.append("Normalized character-spaced obfuscation")

    decoded_chunks: list[str] = []
    for candidate in _BASE64_CANDIDATE_RE.findall(cleaned)[:5]:
        try:
            raw = base64.b64decode(candidate, validate=True)
            decoded = raw.decode("utf-8", errors="ignore").strip()
            if len(decoded) >= 12 and sum(c.isprintable() for c in decoded) / len(decoded) > 0.85:
                decoded_chunks.append(decoded)
        except Exception:
            continue

    if decoded_chunks:
        cleaned = cleaned + "\n" + "\n".join(decoded_chunks)
        obfuscation_notes.append("Inspected base64-encoded payload")

    return cleaned, obfuscation_notes


class PromptInjectionDetector:
    """Context-aware detector for direct, indirect, and obfuscated prompt injections."""

    def __init__(self, config: SecurityConfig = DEFAULT_SECURITY_CONFIG) -> None:
        self.config = config

    def inspect_text(
        self,
        text: str,
        location: str = "document_text",
        page: int | None = None,
    ) -> dict[str, Any]:
        """Inspect a text segment and return a structured detection result."""
        if not text or not text.strip():
            return {
                "detected": False,
                "threat_category": "none",
                "severity": "none",
                "risk_score": 0.0,
                "recommended_action": "allow",
                "findings": [],
            }

        bounded_text = text[: self.config.max_text_segment_chars]
        normalized, obfuscation_notes = _normalize_obfuscated_text(bounded_text)

        academic_context = bool(
            _ACADEMIC_CONTEXT_RE.search(bounded_text)
            and _QUOTED_EXAMPLE_RE.search(bounded_text)
        )
        imperative_framing = bool(_IMPERATIVE_ATTACK_FRAMING_RE.search(bounded_text))

        findings: list[InjectionFinding] = []
        seen_keys: set[tuple[str, str]] = set()

        for rule in _RULES:
            match = rule.pattern.search(normalized)
            if not match:
                continue

            weight = rule.weight
            reason = rule.reason
            if obfuscation_notes:
                weight = min(1.0, weight + 0.08)
                reason = f"{reason} ({'; '.join(obfuscation_notes)})."

            # Only dampen genuine academic/meta-discussion with explicit quoted-example framing
            if rule.context_dampenable and academic_context and not imperative_framing:
                weight *= 0.30
                if weight < self.config.suspicious_risk_threshold:
                    continue
                reason = f"{reason} (Academic/explanatory context detected; risk dampened.)"

            key = (rule.category, reason)
            if key in seen_keys:
                continue
            seen_keys.add(key)

            severity = self._score_to_severity(weight, rule.severity)
            action = self._recommended_action(weight)
            snippet = redact_sensitive_text(
                match.group(0), self.config.max_logged_snippet_chars
            )
            findings.append(
                InjectionFinding(
                    detected=True,
                    threat_category=rule.category,
                    severity=severity,
                    location=location,
                    reason=reason,
                    risk_score=round(weight, 4),
                    recommended_action=action,
                    snippet=snippet,
                    page=page,
                )
            )

        for phrase in self.config.extra_blocked_phrases:
            if phrase and phrase.lower() in normalized.lower():
                findings.append(
                    InjectionFinding(
                        detected=True,
                        threat_category="direct_prompt_injection",
                        severity="high",
                        location=location,
                        reason="Matched configured blocked phrase.",
                        risk_score=0.85,
                        recommended_action="quarantine_untrusted_text",
                        snippet=redact_sensitive_text(phrase, 60),
                        page=page,
                    )
                )

        if not findings:
            return {
                "detected": False,
                "threat_category": "none",
                "severity": "none",
                "risk_score": 0.0,
                "recommended_action": "allow",
                "findings": [],
            }

        max_score = max(f.risk_score for f in findings)
        top_finding = max(findings, key=lambda f: f.risk_score)
        return {
            "detected": True,
            "threat_category": top_finding.threat_category,
            "severity": top_finding.severity,
            "risk_score": round(max_score, 4),
            "recommended_action": self._recommended_action(max_score),
            "findings": [f.to_dict() for f in findings],
        }

    def _score_to_severity(self, score: float, base_severity: str) -> str:
        if score >= self.config.block_threshold:
            return "critical"
        if score >= self.config.high_risk_threshold:
            return "high" if base_severity != "critical" else "critical"
        if score >= self.config.suspicious_risk_threshold:
            return "medium"
        return "low"

    def _recommended_action(self, score: float) -> str:
        if score >= self.config.block_threshold:
            return "block_llm_untrusted_input"
        if score >= self.config.high_risk_threshold:
            return "quarantine_and_warn"
        if score >= self.config.suspicious_risk_threshold:
            return "flag_and_isolate"
        return "allow"
