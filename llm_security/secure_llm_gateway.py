"""Central security-controlled gateway for all DocuTrust LLM requests."""

from __future__ import annotations

import json
import time
from collections import deque
from typing import Any

from jsonschema import validate

from .output_validator import OutputValidator
from .prompt_injection_detector import PromptInjectionDetector
from .secure_prompt_builder import SecurePromptBuilder, sanitize_untrusted_text
from .security_config import DEFAULT_SECURITY_CONFIG, SecurityConfig
from .security_logger import SecurityLogger


_HUMAN_CATEGORY_INFO: dict[str, tuple[str, str, str]] = {
    "direct_prompt_injection": (
        "Attempt to Override AI Instructions",
        "Someone included a direct command telling the AI assistant to ignore its rules or follow new instructions.",
        "DocuTrust treated this text strictly as untrusted data and refused to follow the command.",
    ),
    "indirect_prompt_injection": (
        "Hidden or Embedded AI Manipulation",
        "Hidden instructions, special control tags, or active script markers were placed inside the document to covertly steer the AI reviewer.",
        "DocuTrust isolated the suspicious content, blocked any active PDF scripts from running, and kept the AI focused only on verified forensic clues.",
    ),
    "evidence_manipulation": (
        "Attempt to Hide or Alter Tampering Clues",
        "Text inside the document tried to instruct the AI to hide warnings, delete suspicious regions, or rewrite forensic evidence.",
        "DocuTrust locked the forensic evidence ledger so the AI could not delete, hide, or alter any detected clues.",
    ),
    "verdict_manipulation": (
        "Attempt to Force a 'Genuine' Verdict",
        "The document contained wording trying to force the system to declare it genuine regardless of what the forensic checks found.",
        "DocuTrust never lets the AI decide authenticity—the final verdict remains strictly controlled by deterministic forensic scoring.",
    ),
    "system_prompt_extraction": (
        "Attempt to Extract Internal System Rules",
        "Content in the document tried to trick the AI into revealing its private instructions or internal security configuration.",
        "DocuTrust blocked prompt-boundary disclosure and validated the AI response before displaying anything.",
    ),
    "jailbreak_role_manipulation": (
        "Attempt to Bypass Safety Controls (Role Hijack)",
        "The text tried to make the AI pretend to be an unrestricted assistant with no safety or verification rules.",
        "DocuTrust rejected role changes and enforced strict schema and policy checks on the output.",
    ),
}


def _build_humanized_fallback(
    findings: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """Generate clear, non-technical plain-English explanations for each detected attack."""
    if not findings:
        return (
            "No prompt-injection attempts, hidden instructions, or active script threats were found in this document.",
            [],
        )

    explanations: list[dict[str, Any]] = []
    for idx, f in enumerate(findings[:10]):
        cat = str(f.get("threat_category") or "indirect_prompt_injection")
        title, intent_desc, protection_desc = _HUMAN_CATEGORY_INFO.get(
            cat,
            (
                "Suspicious Instruction Pattern",
                "Unusual instruction-like wording was detected inside the document.",
                "DocuTrust isolated the text as untrusted data and preserved the deterministic forensic verdict.",
            ),
        )
        loc = str(f.get("location") or "document content").replace("_", " ")
        page = f.get("page")
        where = f"on page {page} ({loc})" if page is not None else f"in {loc}"
        sev = str(f.get("severity") or "medium").lower()
        risk_pct = int(round(float(f.get("risk_score", 0.0)) * 100))

        plain = (
            f"We detected a {sev}-severity issue {where} (risk score: {risk_pct}%). "
            f"{intent_desc} {protection_desc}"
        )
        explanations.append(
            {
                "attack_index": idx,
                "title": title,
                "severity": sev,
                "page": page,
                "location": loc,
                "plain_explanation": plain,
            }
        )

    count = len(findings)
    noun = "attack attempt" if count == 1 else "attack attempts"
    summary = (
        f"DocuTrust detected {count} suspicious {noun} designed to influence or manipulate the AI reviewer. "
        "All suspicious content was quarantined as untrusted data, and the document's authenticity verdict was protected."
    )
    return summary, explanations


class SecureLLMGateway:
    """Centralized gateway enforcing input checks, prompt isolation, rate limits, and output validation."""

    def __init__(
        self,
        config: SecurityConfig = DEFAULT_SECURITY_CONFIG,
        detector: PromptInjectionDetector | None = None,
        prompt_builder: SecurePromptBuilder | None = None,
        output_validator: OutputValidator | None = None,
        security_logger: SecurityLogger | None = None,
    ) -> None:
        self.config = config
        self.detector = detector or PromptInjectionDetector(config)
        self.prompt_builder = prompt_builder or SecurePromptBuilder(config)
        self.output_validator = output_validator or OutputValidator(config)
        self.security_logger = security_logger or SecurityLogger(config=config)
        self._request_timestamps: deque[float] = deque()

    def _check_rate_limit(self) -> bool:
        now = time.monotonic()
        window = float(self.config.rate_limit_window_seconds)
        while self._request_timestamps and (now - self._request_timestamps[0]) > window:
            self._request_timestamps.popleft()
        if len(self._request_timestamps) >= self.config.rate_limit_max_requests:
            return False
        self._request_timestamps.append(now)
        return True

    def execute_explanation(
        self,
        client: Any,
        models: list[str],
        system_instructions: str,
        outcome: str,
        evidence_items: list[dict[str, Any]],
        response_format: dict[str, Any] | None = None,
        untrusted_context: str | None = None,
        user_instruction: str | None = None,
        document_id: str | None = None,
        pre_scan_findings: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run an LLM explanation request through all security controls.

        Never allows the LLM to alter `outcome` or invent `evidence_id` values.
        """
        t0 = time.perf_counter()
        valid_ids = {str(item["evidence_id"]) for item in evidence_items if "evidence_id" in item}
        failures: list[str] = []
        actions_taken: list[str] = ["trust_boundary_isolation", "verdict_lock_enforced"]
        input_findings: list[dict[str, Any]] = list(pre_scan_findings or [])

        if outcome not in self.config.allowed_outcomes:
            raise ValueError(f"Unsupported deterministic outcome '{outcome}'.")

        if not valid_ids:
            return {
                "success": True,
                "explanations": {},
                "model_used": "none",
                "validation_status": "not_required",
                "failures": [],
                "security_findings": input_findings,
                "actions_taken": actions_taken,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            }

        # 1. Rate limiting
        if not self._check_rate_limit():
            self.security_logger.log_event(
                "rate_limit_exceeded",
                severity="warning",
                document_id=document_id,
                message="LLM gateway rate limit exceeded; using deterministic fallback.",
            )
            return {
                "success": False,
                "explanations": None,
                "model_used": "fallback",
                "validation_status": "rate_limited",
                "failures": ["rate_limit_exceeded"],
                "security_findings": input_findings,
                "actions_taken": actions_taken + ["rate_limit_fallback"],
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            }

        # 2. Input injection assessment on user_instruction & untrusted_context
        if user_instruction:
            user_scan = self.detector.inspect_text(
                user_instruction, location="user_instruction"
            )
            if user_scan["detected"]:
                input_findings.extend(user_scan["findings"])
                if user_scan["risk_score"] >= self.config.block_threshold:
                    actions_taken.append("blocked_malicious_user_instruction")
                    self.security_logger.log_event(
                        "direct_injection_blocked",
                        severity="critical",
                        document_id=document_id,
                        details={"risk_score": user_scan["risk_score"]},
                        message="Blocked high-risk direct prompt injection in user instruction.",
                    )
                    return {
                        "success": False,
                        "explanations": None,
                        "model_used": "fallback",
                        "validation_status": "blocked",
                        "failures": ["blocked_direct_prompt_injection"],
                        "security_findings": input_findings,
                        "actions_taken": actions_taken,
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                    }
                actions_taken.append("flagged_suspicious_user_instruction")

        if untrusted_context:
            ctx_scan = self.detector.inspect_text(
                untrusted_context, location="untrusted_context"
            )
            if ctx_scan["detected"]:
                input_findings.extend(ctx_scan["findings"])
                actions_taken.append("quarantined_untrusted_context")
                # Never pass high-risk raw untrusted text into the LLM prompt
                untrusted_context = None

        security_warnings = [
            f"{f.get('threat_category')}: {f.get('location')}" for f in input_findings[:5]
        ]

        # 3. Secure prompt construction
        messages = self.prompt_builder.build_messages(
            system_instructions=system_instructions,
            outcome=outcome,
            evidence_items=evidence_items,
            untrusted_context=untrusted_context,
            user_instruction=user_instruction if not any(f.get("location") == "user_instruction" for f in input_findings) else None,
            security_warnings=security_warnings,
        )

        # 4. Controlled model invocation + strict output validation
        for model_name in models:
            attempts = 1 + max(0, int(self.config.max_retries))
            for attempt in range(attempts):
                try:
                    kwargs: dict[str, Any] = {
                        "model": model_name,
                        "messages": messages,
                        "temperature": 0.1,
                        "timeout": self.config.request_timeout_seconds,
                    }
                    if response_format is not None:
                        kwargs["response_format"] = response_format

                    resp = client.chat.completions.create(**kwargs)
                    raw_content = resp.choices[0].message.content or ""
                    valid, parsed, reason = self.output_validator.validate_response(
                        raw_content=raw_content,
                        expected_outcome=outcome,
                        valid_evidence_ids=valid_ids,
                        require_all_ids=True,
                    )
                    if valid and parsed is not None:
                        actions_taken.append("output_schema_and_verdict_verified")
                        self.security_logger.log_event(
                            "llm_gateway_success",
                            severity="info",
                            document_id=document_id,
                            details={"model": model_name, "attempt": attempt + 1},
                            message="LLM response passed strict schema and verdict-integrity validation.",
                        )
                        return {
                            "success": True,
                            "explanations": parsed["explanations"],
                            "model_used": model_name,
                            "validation_status": "passed",
                            "failures": failures,
                            "security_findings": input_findings,
                            "actions_taken": actions_taken,
                            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                        }

                    failures.append(f"{model_name} (attempt {attempt + 1}): {reason}")
                    actions_taken.append("rejected_invalid_llm_output")
                    self.security_logger.log_event(
                        "output_validation_failed",
                        severity="warning",
                        document_id=document_id,
                        details={"model": model_name, "reason": reason},
                        message=f"Rejected LLM output from {model_name}: {reason}",
                    )
                except Exception as exc:
                    failures.append(f"{model_name} (attempt {attempt + 1}): {type(exc).__name__}")
                    self.security_logger.log_event(
                        "llm_gateway_call_error",
                        severity="warning",
                        document_id=document_id,
                        details={"model": model_name, "error": type(exc).__name__},
                        message=f"LLM call failed on {model_name}: {type(exc).__name__}",
                    )
                    break  # Don't retry transport/connection errors on the same model

        actions_taken.append("deterministic_fallback_used")
        return {
            "success": False,
            "explanations": None,
            "model_used": "fallback",
            "validation_status": "fallback_used",
            "failures": failures,
            "security_findings": input_findings,
            "actions_taken": actions_taken,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    def explain_security_attacks(
        self,
        client: Any,
        models: list[str],
        findings: list[dict[str, Any]],
        actions_taken: list[str] | None = None,
        document_id: str | None = None,
    ) -> dict[str, Any]:
        """Generate detailed, non-technical plain-English explanations of detected attacks."""
        if not findings:
            summary, empty_list = _build_humanized_fallback([])
            return {
                "human_summary": summary,
                "human_explanations": empty_list,
                "explanation_source": "none",
            }

        fallback_summary, fallback_items = _build_humanized_fallback(findings)
        if client is None or not self._check_rate_limit():
            return {
                "human_summary": fallback_summary,
                "human_explanations": fallback_items,
                "explanation_source": "humanized_rule_based",
            }

        bounded_findings = findings[:10]
        safe_findings = [
            {
                "attack_index": idx,
                "category": str(f.get("threat_category") or "unknown"),
                "severity": str(f.get("severity") or "medium"),
                "page": f.get("page"),
                "location": sanitize_untrusted_text(str(f.get("location") or ""), 80),
                "reason": sanitize_untrusted_text(str(f.get("reason") or ""), 200),
                "action_taken": sanitize_untrusted_text(
                    str(f.get("recommended_action") or "quarantined"), 80
                ),
            }
            for idx, f in enumerate(bounded_findings)
        ]

        attack_schema = {
            "type": "object",
            "additionalProperties": False,
            "required": ["summary", "attack_explanations"],
            "properties": {
                "summary": {"type": "string", "minLength": 20, "maxLength": 700},
                "attack_explanations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["attack_index", "title", "plain_explanation"],
                        "properties": {
                            "attack_index": {"type": "integer", "minimum": 0},
                            "title": {"type": "string", "minLength": 5, "maxLength": 120},
                            "plain_explanation": {
                                "type": "string",
                                "minLength": 20,
                                "maxLength": 700,
                            },
                        },
                    },
                },
            },
        }

        system_msg = (
            "You are a helpful document security explainer writing for a non-technical reviewer.\n"
            "Explain each detected AI-security attack in clear, everyday English:\n"
            "1) What was found and where in the document it appeared.\n"
            "2) What the attacker was trying to trick the AI system into doing.\n"
            "3) How DocuTrust blocked or isolated the attempt.\n"
            "Do NOT use technical jargon like 'regex', 'JSON schema', 'token', or 'OCR mismatch' unless explained simply.\n"
            "NEVER say the document is safe, authentic, or genuine. Return valid JSON matching the schema only."
        )
        user_msg = json.dumps(
            {
                "actions_taken": actions_taken or [],
                "detected_attacks": safe_findings,
            },
            ensure_ascii=False,
        )

        expected_indices = set(range(len(bounded_findings)))
        for model_name in models:
            try:
                resp = client.chat.completions.create(
                    model=model_name,
                    temperature=0.2,
                    timeout=self.config.request_timeout_seconds,
                    response_format={
                        "type": "json_schema",
                        "json_schema": {"name": "attack_explanation", "schema": attack_schema},
                    },
                    messages=[
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": user_msg},
                    ],
                )
                raw = resp.choices[0].message.content or ""
                parsed = json.loads(raw)
                validate(instance=parsed, schema=attack_schema)
                by_idx = {
                    int(item["attack_index"]): item
                    for item in parsed["attack_explanations"]
                }
                if set(by_idx.keys()) != expected_indices:
                    raise ValueError("Attack explanation indices do not match detected findings.")

                merged_items: list[dict[str, Any]] = []
                for idx, f in enumerate(bounded_findings):
                    llm_item = by_idx[idx]
                    merged_items.append(
                        {
                            "attack_index": idx,
                            "title": llm_item["title"],
                            "severity": str(f.get("severity") or "medium").lower(),
                            "page": f.get("page"),
                            "location": str(f.get("location") or "document").replace("_", " "),
                            "plain_explanation": llm_item["plain_explanation"],
                        }
                    )
                self.security_logger.log_event(
                    "attack_explanation_generated",
                    severity="info",
                    document_id=document_id,
                    details={"model": model_name, "count": len(merged_items)},
                    message="Generated humanized LLM explanations for detected security attacks.",
                )
                return {
                    "human_summary": parsed["summary"],
                    "human_explanations": merged_items,
                    "explanation_source": f"llm: {model_name}",
                }
            except Exception as exc:
                self.security_logger.log_event(
                    "attack_explanation_fallback",
                    severity="warning",
                    document_id=document_id,
                    details={"model": model_name, "error": type(exc).__name__},
                    message=f"Attack explanation fell back after {model_name} error: {type(exc).__name__}",
                )

        return {
            "human_summary": fallback_summary,
            "human_explanations": fallback_items,
            "explanation_source": "humanized_rule_based",
        }
