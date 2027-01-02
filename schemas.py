"""JSON Schemas: the agreed shape of data going INTO and OUT OF Member 4."""

OUTCOMES = ["likely_genuine", "likely_manipulated", "inconclusive"]
MODULES = ["visual_forensics", "text_forensics", "metadata_forensics", "financial_forensics"]

# What Members 1, 2 and 3 must send
MODULE_SCHEMA = {
    "type": "object",
    "required": ["module", "status", "document_id", "module_version", "findings", "errors"],
    "properties": {
        "module": {"enum": MODULES},
        "status": {"enum": ["success", "partial", "failed", "unsupported"]},
        "document_id": {"type": "string"},
        "module_version": {"type": "string"},
        "findings": {"type": "array"},
        "errors": {"type": "array"},
    },
}

# Each finding is checked one by one, so one bad finding does not lose the others
FINDING_SCHEMA = {
    "type": "object",
    "required": ["evidence_id", "type", "description", "confidence"],
    "properties": {
        "evidence_id": {"type": "string", "pattern": "^[A-Z]{2,5}-[0-9]{3}$"},
        "type": {"type": "string", "pattern": "^[a-z_]{3,50}$"},
        "description": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "page": {"type": ["integer", "null"], "minimum": 1},
        "bbox": {"type": ["array", "null"], "items": {"type": "number"},
                 "minItems": 4, "maxItems": 4},
        "severity": {"enum": ["info", "low", "medium", "high"]},
        "source": {"type": "string"},
        "limitations": {"type": "string"},
    },
}

# What the LLM must return. It has no way to add a score or change anything.
LLM_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["outcome", "explanations"],
    "properties": {
        "outcome": {"enum": OUTCOMES},
        "explanations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["evidence_id", "text"],
                "properties": {
                    "evidence_id": {"type": "string"},
                    "text": {"type": "string", "minLength": 10, "maxLength": 400},
                },
            },
        },
    },
}
