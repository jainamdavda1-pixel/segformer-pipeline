"""LLM explanation using the OpenAI SDK with LOCAL models. The LLM explains; it never decides.

Fallback order: primary model -> secondary model -> rule-based text.
"""
import json
import os
import re

from jsonschema import Draft202012Validator
from openai import OpenAI

from schemas import LLM_SCHEMA
from llm_security import DEFAULT_SECURITY_CONFIG, SecureLLMGateway


_DEFAULT_GATEWAY = SecureLLMGateway(config=DEFAULT_SECURITY_CONFIG)

# Ollama's local OpenAI-compatible address. Nothing leaves this computer.
BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
PRIMARY_MODEL = os.getenv("PRIMARY_MODEL", "qwen3:0.6b")     # passed more checks in testing
SECONDARY_MODEL = os.getenv("SECONDARY_MODEL", "gemma3:1b")  # backup model
TIMEOUT_SECONDS = 60
MAX_ITEMS = 20   # keeps the prompt small for local models

# The LLM only sees these fixed sentences, never text taken from the document.
MEANINGS = {
    "tampered_region": "An image model flagged a region that looks visually different.",
    "alignment_anomaly": "Some text is not aligned with the text around it.",
    "value_mismatch": "Values that should agree do not agree.",
    "mod_before_creation": "The file's modification date is earlier than its creation date.",
    "mod_date_much_later": "The file was modified well after it was created.",
    "editor_producer": "The file information names an editing tool.",
    "metadata_missing": "The file has little or no descriptive information.",
    "covered_text": "A shape or patch hides earlier content.",
    "overlapping_text": "Different pieces of text sit on top of each other.",
    "image_over_text": "An image is placed over text.",
    "font_outlier": "A small amount of text uses an unusual font.",
    "incremental_update": "The file was saved again with added changes.",
    "no_text_layer": "The page is an image with no selectable text.",
}
SIGNATURE_MEANINGS = {
    "invalid": "A digital signature failed its integrity check.",
    "changed_after_signing": "The file was changed after it was digitally signed.",
    "valid_trusted": "A trusted digital signature passed its check.",
    "valid_untrusted": "A signature passed its integrity check but its certificate is not trusted.",
    "not_present": "There is no digital signature, which is common and not a warning sign.",
    "unable_to_verify": "A signature check could not be completed.",
}

SYSTEM_PROMPT = """You explain document-check evidence in simple English.
Rules:
- The outcome is already decided. Copy it exactly. Do not judge it yourself.
- Write one explanation for every evidence item, using its evidence_id.
- Use only the given meaning and effect. Add no new facts, names or numbers.
- Use cautious words such as "may" or "suggests".
- Never use these words: proof, proves, definitely, certainly, forged, fraud, genuine, manipulated.
- Reply with JSON only, matching this schema:
""" + json.dumps(LLM_SCHEMA)

BANNED = re.compile(r"\b(proof|proves?|proven|definitely|certainly|undoubtedly|guaranteed|"
                    r"forged|forgery|fraud\w*|fake\w*|genuine|authentic|manipulat\w*)\b|<|>|http", re.I)


def select_items(ledger):
    """Strongest evidence first."""
    return sorted(ledger, key=lambda e: -e["strength"])[:MAX_ITEMS]


def meaning_of(item):
    if item["type"] == "signature_status":
        return SIGNATURE_MEANINGS[item["signature_state"]]
    return MEANINGS.get(item["type"], "A check reported an unusual feature.")


def validate_reply(reply_text, outcome, items):
    """Reject anything that is not exactly what we asked for. Raises ValueError."""
    data = json.loads(reply_text)   # invalid JSON raises ValueError
    if not Draft202012Validator(LLM_SCHEMA).is_valid(data):
        raise ValueError("wrong JSON shape")
    if data["outcome"] != outcome:
        raise ValueError("tried to change the outcome")

    pages = {e["evidence_id"]: str(e["page"]) for e in items}
    cited = [x["evidence_id"] for x in data["explanations"]]
    if sorted(cited) != sorted(pages):
        raise ValueError("invented, missing or repeated evidence ID")

    for x in data["explanations"]:
        if BANNED.search(x["text"]):
            raise ValueError("unsupported claim or unsafe text")
        text = x["text"].replace(x["evidence_id"], "")   # its own ID is allowed
        if any(n != pages[x["evidence_id"]] for n in re.findall(r"\d+", text)):
            raise ValueError("number that is not in the evidence")
    return {x["evidence_id"]: x["text"] for x in data["explanations"]}


def reply_schema(outcome, items):
    """A stricter schema for this request: fixed outcome, real IDs, right count."""
    schema = json.loads(json.dumps(LLM_SCHEMA))   # make a copy
    schema["properties"]["outcome"] = {"type": "string", "enum": [outcome]}
    explanations = schema["properties"]["explanations"]
    explanations["minItems"] = explanations["maxItems"] = len(items)
    explanations["items"]["properties"]["evidence_id"] = {
        "type": "string", "enum": [e["evidence_id"] for e in items]}
    return schema


def explain(ledger, outcome, client=None):
    """Returns (explanations, path_used, failures) via the central SecureLLMGateway."""
    failures = []
    items = select_items(ledger)
    safe_items = [
        {
            "evidence_id": e["evidence_id"],
            "module": e.get("module", ""),
            "type": e.get("type", ""),
            "severity": e.get("severity", ""),
            "page": e["page"],
            "meaning": meaning_of(e),
        }
        for e in items
    ]

    if client is None:
        if not re.match(r"https?://(localhost|127\.0\.0\.1)(:\d+)?/", BASE_URL):
            failures.append("LLM address is not local")
        else:
            client = OpenAI(base_url=BASE_URL, api_key="not-needed",
                            timeout=TIMEOUT_SECONDS, max_retries=0)

    if client is not None and items:
        gw_result = _DEFAULT_GATEWAY.execute_explanation(
            client=client,
            models=[PRIMARY_MODEL, SECONDARY_MODEL],
            system_instructions=SYSTEM_PROMPT,
            outcome=outcome,
            evidence_items=safe_items,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "explanation",
                    "schema": reply_schema(outcome, items),
                },
            },
        )
        failures.extend(gw_result.get("failures", []))
        if gw_result.get("success") and isinstance(gw_result.get("explanations"), dict):
            model_used = gw_result.get("model_used", PRIMARY_MODEL)
            label = "primary" if model_used == PRIMARY_MODEL else "secondary"
            return gw_result["explanations"], f"{label}: {model_used}", failures

    # Rule-based fallback: needs no model and no network
    return {e["evidence_id"]: meaning_of(e) for e in items}, "rule_based", failures


def explain_security_attacks(findings, actions_taken=None, document_id=None, client=None):
    """Generate detailed, humanized plain-English explanations for detected security attacks."""
    if not findings:
        return _DEFAULT_GATEWAY.explain_security_attacks(
            client=None,
            models=[],
            findings=[],
            actions_taken=actions_taken,
            document_id=document_id,
        )

    if client is None and re.match(r"https?://(localhost|127\.0\.0\.1)(:\d+)?/", BASE_URL):
        client = OpenAI(
            base_url=BASE_URL,
            api_key="not-needed",
            timeout=TIMEOUT_SECONDS,
            max_retries=0,
        )

    return _DEFAULT_GATEWAY.explain_security_attacks(
        client=client,
        models=[PRIMARY_MODEL, SECONDARY_MODEL],
        findings=findings,
        actions_taken=actions_taken,
        document_id=document_id,
    )