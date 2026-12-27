"""Convenience public API for DocuTrust Visual Forensics."""
from inference.visual_forensics import analyze_document
from inference.response_formatter import create_backend_response
from inference.runtime import load_default_predictor


def analyze(document_path, **kwargs):
    return analyze_document(document_path, **kwargs)


__all__ = ["analyze", "analyze_document", "create_backend_response", "load_default_predictor"]
