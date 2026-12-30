"""Builds the final report (Markdown) and runs the whole Member 4 pipeline."""
import html

from fusion import build_ledger, fuse
from llm import explain


def safe(value):
    """Make module text harmless before showing it: one line, no HTML, no links."""
    text = " ".join(str(value).split())
    for ch in "[]`*|#":
        text = text.replace(ch, " ")
    return html.escape(text)


def _evidence_lines(items, explanations):
    if not items:
        return ["- None found by the checks that ran."]
    lines = []
    for e in items:
        place = f"page {e['page']}" if e["page"] else "whole file"
        lines.append(f"- [{e['evidence_id']}] {safe(e['description'])} ({place}, "
                     f"confidence {e['confidence']}, {e['module']} {safe(e['module_version'])})")
        if e["evidence_id"] in explanations:
            lines.append(f"  - Explanation: {safe(explanations[e['evidence_id']])}")
        lines.append(f"  - Limitation: {safe(e['limitations'])}")
    return lines


def make_report(document_id, ledger, status, verdict, explanations, path):
    def group(effect):
        return _evidence_lines([e for e in ledger if e["effect"] == effect], explanations)

    lines = [f"# DocuTrust report: {safe(document_id)}", "",
             "## Summary",
             f"{len(ledger)} evidence item(s) were reviewed.", "",
             "## Assessment",
             f"**{verdict['outcome']}**: {verdict['reason']}", "",
             "## Evidence supporting manipulation", *group("supports_manipulation"), "",
             "## Evidence against manipulation", *group("supports_genuine"), "",
             "## Other observations", *group("neutral"), "",
             "## Module status", *[f"- {m}: {s}" for m, s in status.items()], "",
             "## Limitations",
             "- This is an automated assessment, not proof. Finding nothing does not prove a document is real.",
             "- Scoring rules are starting values and have not been calibrated.", "",
             "## Recommended human review",
             "A person should check the original source before acting on this report."
             if verdict["outcome"] == "likely_genuine" else
             "Required: verify this document with its issuer before relying on it.", "",
             f"Explanation source: {path}"]
    return "\n".join(lines)


def analyse(document_id, module_outputs, client=None):
    """The one function Member 5 calls."""
    # ignore outputs that belong to another document
    outputs = [o for o in module_outputs if o.get("document_id") == document_id]
    ledger, status = build_ledger(outputs)
    verdict = fuse(ledger, status)                      # 1. rules decide
    explanations, path, failures = explain(ledger, verdict["outcome"], client)  # 2. LLM explains
    return {
        "document_id": document_id,
        **verdict,
        "module_status": status,
        "evidence": ledger,
        "explanation_path": path,
        "llm_failures": failures,
        "report": make_report(document_id, ledger, status, verdict, explanations, path),
    }
