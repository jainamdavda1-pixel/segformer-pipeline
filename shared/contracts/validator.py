"""Automated contract validation against Evidence Fusion's canonical schemas.py."""
from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator

from schemas import FINDING_SCHEMA, MODULE_SCHEMA

_MODULE_VALIDATOR = Draft202012Validator(MODULE_SCHEMA)
_FINDING_VALIDATOR = Draft202012Validator(FINDING_SCHEMA)


class ContractValidationError(ValueError):
    """Raised when a module response violates the shared DocuTrust contract."""


def validate_finding(finding: Any) -> list[str]:
    """Validate a single evidence finding against Evidence Fusion's FINDING_SCHEMA."""
    if not isinstance(finding, dict):
        return ["Finding must be a dict."]
    return [err.message for err in _FINDING_VALIDATOR.iter_errors(finding)]


def validate_module_output(output: Any, strict_findings: bool = True) -> tuple[bool, list[str]]:
    """Validate a module response against MODULE_SCHEMA and FINDING_SCHEMA."""
    errors: list[str] = []
    if not isinstance(output, dict):
        return False, ["Module output must be a dict."]

    for err in _MODULE_VALIDATOR.iter_errors(output):
        errors.append(f"module: {err.message}")

    seen_ids: set[str] = set()
    findings = output.get("findings")
    if strict_findings and isinstance(findings, list):
        for idx, finding in enumerate(findings):
            for msg in validate_finding(finding):
                errors.append(f"findings[{idx}]: {msg}")
            if isinstance(finding, dict):
                eid = finding.get("evidence_id")
                if isinstance(eid, str):
                    if eid in seen_ids:
                        errors.append(f"findings[{idx}]: duplicate evidence_id '{eid}'")
                    seen_ids.add(eid)

    return len(errors) == 0, errors


def assert_valid_module_output(output: Any, strict_findings: bool = True) -> dict[str, Any]:
    """Validate output and raise ContractValidationError on any violation."""
    ok, errors = validate_module_output(output, strict_findings=strict_findings)
    if not ok:
        raise ContractValidationError("; ".join(errors))
    return output
