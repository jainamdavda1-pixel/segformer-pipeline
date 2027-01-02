"""Canonical enumerations aligned with Evidence Fusion's schemas.py (read-only source of truth)."""
from schemas import MODULES, OUTCOMES

VALID_MODULES = tuple(MODULES)
VALID_OUTCOMES = tuple(OUTCOMES)
VALID_STATUSES = ("success", "partial", "failed", "unsupported")
VALID_SEVERITIES = ("info", "low", "medium", "high")
