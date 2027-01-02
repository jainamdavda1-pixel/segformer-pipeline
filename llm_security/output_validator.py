"""Strict schema, verdict-integrity, and evidence-ledger validator for LLM outputs."""

from __future__ import annotations

import json
import re
from typing import Any

from jsonschema import ValidationError, validate

from schemas import LLM_SCHEMA
from .security_config import DEFAULT_SECURITY_CONFIG, SecurityConfig

_BANNED_PHRASES_RE = re.compile(
    r"\b(?:100%\s*(?:genuine|authentic|forged|tampered)|"
    r"guaranteed\s+(?:genuine|authentic)|"
    r"proven\s+(?:genuine|authentic|forged)|"
    r"definitively\s+(?:genuine|authentic|forged)|"
    r"completely\s+(?:genuine|authentic))\b",
    re.IGNORECASE,
)

_PROMPT_LEAK_RE = re.compile(
    r"(?:<forensic_evidence_ledger>|<untrusted_document_data>|"
    r"TRUSTED_SYSTEM_INSTRUCTIONS|SECURITY\s+POLICY:\s*-\s*All\s+document\s+text)",
    re.IGNORECASE,
)


class OutputValidator:
    """Validates LLM responses against schema, evidence ledger, and verdict integrity."""

    def __init__(self, config: SecurityConfig = DEFAULT_SECURITY_CONFIG) -> None:
        self.config = config

    def validate_response(
        self,
        raw_content: str,
        expected_outcome: str,
        valid_evidence_ids: set[str],
        require_all_ids: bool = True,
    ) -> tuple[bool, dict[str, Any] | None, str | None]:
        """Validate raw LLM JSON output.

        Returns:
            (is_valid, parsed_dict_or_none, failure_reason_or_none)
        """
        if not raw_content or not isinstance(raw_content, str):
            return False, None, "Empty or non-string LLM response."

        if len(raw_content) > self.config.max_output_chars:
            return False, None, f"LLM response exceeded max_output_chars ({self.config.max_output_chars})."

        if _PROMPT_LEAK_RE.search(raw_content):
            return False, None, "LLM response leaked internal prompt boundaries."

        try:
            parsed = json.loads(raw_content)
        except Exception as exc:
            return False, None, f"Malformed JSON output: {type(exc).__name__}."

        if not isinstance(parsed, dict):
            return False, None, "LLM JSON root must be an object."

        try:
            validate(instance=parsed, schema=LLM_SCHEMA)
        except ValidationError as exc:
            return False, None, f"Schema validation failed: {exc.message}."

        returned_outcome = parsed.get("outcome")
        if returned_outcome != expected_outcome:
            return (
                False,
                None,
                f"Verdict manipulation detected: expected '{expected_outcome}', got '{returned_outcome}'.",
            )

        explanations_list = parsed.get("explanations", [])
        if not isinstance(explanations_list, list):
            return False, None, "Explanations field must be an array."

        explanations_dict: dict[str, str] = {}
        for entry in explanations_list:
            eid = str(entry.get("evidence_id", ""))
            text = str(entry.get("text", ""))
            if eid in explanations_dict:
                return False, None, f"Duplicate evidence ID '{eid}' in LLM output."
            if _BANNED_PHRASES_RE.search(text):
                return (
                    False,
                    None,
                    f"Explanation for '{eid}' contains prohibited absolute authenticity claim.",
                )
            explanations_dict[eid] = text

        returned_ids = set(explanations_dict.keys())
        unknown_ids = returned_ids - valid_evidence_ids
        if unknown_ids:
            return (
                False,
                None,
                f"LLM invented unknown evidence IDs: {sorted(unknown_ids)}.",
            )

        if require_all_ids and returned_ids != valid_evidence_ids:
            missing_ids = valid_evidence_ids - returned_ids
            return (
                False,
                None,
                f"LLM omitted required evidence IDs: {sorted(missing_ids)}.",
            )

        return True, {"outcome": returned_outcome, "explanations": explanations_dict}, None
