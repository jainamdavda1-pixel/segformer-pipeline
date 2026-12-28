"""Integration adapters for DocuTrust backend (Member 5) and evidence fusion (Member 4)."""
from .artifact_manager import ArtifactManager
from .evidence_adapter import (
    MODULE_NAME,
    MODULE_VERSION,
    to_error_evidence_response,
    to_evidence_response,
)

__all__ = [
    "ArtifactManager",
    "MODULE_NAME",
    "MODULE_VERSION",
    "to_error_evidence_response",
    "to_evidence_response",
]
