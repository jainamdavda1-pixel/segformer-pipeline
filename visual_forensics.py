"""Convenience public API for DocuTrust Visual Forensics."""
from inference.visual_forensics import analyze_document
from inference.response_formatter import create_backend_response
from inference.runtime import load_default_predictor
from integration.evidence_adapter import to_error_evidence_response, to_evidence_response
from pdf_processing.pdf_analyzer import analyze_pdf


def analyze(document_path, **kwargs):
    return analyze_document(document_path, **kwargs)


def analyze_for_evidence(document_path, document_id=None, page=1, output_dir=None,
                         generate_artifacts=True, session_id=None, **kwargs):
    """Run visual forensics and return the shared DocuTrust evidence JSON contract."""
    try:
        result = analyze_document(
            document_path,
            document_id=document_id,
            page=page,
            output_dir=output_dir,
            generate_artifacts=generate_artifacts,
            **kwargs,
        )
        return to_evidence_response(
            result,
            document_id=document_id,
            page=page,
            artifacts=result.get("artifacts"),
            session_id=session_id,
        )
    except Exception as exc:
        return to_error_evidence_response(exc, document_id=document_id, page=page)


__all__ = [
    "analyze",
    "analyze_document",
    "analyze_for_evidence",
    "analyze_pdf",
    "create_backend_response",
    "load_default_predictor",
]
