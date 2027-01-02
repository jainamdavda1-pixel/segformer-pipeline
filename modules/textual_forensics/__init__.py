"""DocuTrust OCR and Textual Forensics."""
from text_forensics import (
    MODULE_VERSION,
    analyze_document,
    detect_anomalies,
    detect_value_mismatches,
    normalise_text,
)

__all__ = [
    "MODULE_VERSION",
    "analyze_document",
    "detect_anomalies",
    "detect_value_mismatches",
    "normalise_text",
]
