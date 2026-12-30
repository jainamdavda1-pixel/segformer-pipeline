"""Evidence ledger + rule-based verdict. No LLM is used in this file.

RULES (starting values, NOT scientifically validated; tune on labelled data):
  strength = confidence x severity weight
  1. Each module counts only its STRONGEST finding, so many weak ones do not add up.
  2. likely_manipulated: at least 2 modules reach SUPPORT and their total reaches TOTAL.
     (One single clue is never enough.)
  3. likely_genuine: all 3 modules succeeded and none reaches SUPPORT.
  4. inconclusive: everything else, including contradictions.
"""
from jsonschema import Draft202012Validator

from schemas import FINDING_SCHEMA, MODULE_SCHEMA, MODULES

SEVERITY_WEIGHT = {"info": 0.0, "low": 0.3, "medium": 0.7, "high": 1.0}
SUPPORT = 0.3   # below this a finding is too weak to matter
TOTAL = 0.8     # two modules together must reach this


def _signature_state(finding, output):
    """Member 3 uses one type for every signature result, so work out which one it is."""
    info = finding.get("details")
    if info:
        if info.get("status") == "invalid":
            return "invalid"
        if finding.get("severity") == "high":
            return "changed_after_signing"
        return "valid_trusted" if info.get("trusted") else "valid_untrusted"
    top = output.get("details", {}).get("signature", {}).get("status")
    return "not_present" if top == "not_present" else "unable_to_verify"


def build_ledger(module_outputs):
    """Turn all module outputs into one list of evidence, plus the status of each module."""
    ledger, seen = [], set()
    status = {name: "missing" for name in MODULES}
    document_ids = set()

    for output in module_outputs:
        if not Draft202012Validator(MODULE_SCHEMA).is_valid(output):
            name = output.get("module") if isinstance(output, dict) else None
            if name in status:
                status[name] = "invalid_output"
            continue

        name = output["module"]
        status[name] = output["status"]
        document_ids.add(output["document_id"])

        for f in output["findings"]:
            if not Draft202012Validator(FINDING_SCHEMA).is_valid(f) or f["evidence_id"] in seen:
                status[name] = "partial"   # something was dropped, so do not trust "all clear"
                continue
            seen.add(f["evidence_id"])

            severity = f.get("severity", "medium")   # Members 1 and 2 may not send severity
            effect = "neutral"
            if f["type"] == "signature_status":
                state = _signature_state(f, output)
                if state in ("invalid", "changed_after_signing"):
                    effect = "supports_manipulation"
                elif state == "valid_trusted":
                    effect = "supports_genuine"
            else:
                state = None
                if severity != "info":
                    effect = "supports_manipulation"

            strength = 0.0
            if effect == "supports_manipulation":
                strength = round(f["confidence"] * SEVERITY_WEIGHT[severity], 2)

            ledger.append({
                "evidence_id": f["evidence_id"],
                "module": name,
                "module_version": output["module_version"],   # model/rule version
                "type": f["type"],
                "description": f["description"],
                "page": f.get("page"),
                "bbox": f.get("bbox"),
                "confidence": f["confidence"],
                "severity": severity,
                "provenance": f.get("source", "not stated"),
                "limitations": f.get("limitations", "not stated"),
                "signature_state": state,
                "effect": effect,
                "strength": strength,
            })

    if len(document_ids) > 1:
        raise ValueError("Module outputs belong to different documents")
    return ledger, status


def fuse(ledger, status):
    """Decide the outcome. Returns the outcome and the reason in plain words."""
    best = {}
    for e in ledger:
        best[e["module"]] = max(best.get(e["module"], 0), e["strength"])
    supporting = {m: s for m, s in best.items() if s >= SUPPORT}
    total = round(sum(supporting.values()), 2)
    trusted_signature = any(e["effect"] == "supports_genuine" for e in ledger)
    all_ran = all(s == "success" for s in status.values())

    if supporting and trusted_signature:
        outcome, reason = "inconclusive", "A trusted signature contradicts other warning signs."
    elif len(supporting) >= 2 and total >= TOTAL:
        outcome, reason = "likely_manipulated", "Two or more separate modules found warning signs."
    elif supporting:
        outcome, reason = "inconclusive", "Warning signs exist but are not strong or independent enough."
    elif not all_ran:
        outcome, reason = "inconclusive", "Not every check completed, so the document cannot be cleared."
    else:
        outcome, reason = "likely_genuine", "All checks completed and found no significant warning sign."

    return {"outcome": outcome, "reason": reason, "module_scores": best, "total_score": total}
