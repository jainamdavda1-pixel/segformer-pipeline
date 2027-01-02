"""Convert DocuTrust Visual Forensics outputs into the shared DocuTrust evidence JSON contract."""
from __future__ import annotations

from pathlib import Path
from typing import Any

MODULE_NAME = "visual_forensics"
MODULE_VERSION = "1.0.0"


def _normalize_source(model_name: str | None) -> str:
    if not model_name:
        return "unknown_model"
    lowered = model_name.strip().lower()
    if "segformer" in lowered:
        return "segformer_b0"
    if "unet" in lowered:
        return "unet_resnet34"
    return lowered.replace("-", "_").replace(" ", "_")


def _clamp_bbox_xyxy(region: dict[str, Any], width: int | None, height: int | None) -> list[int]:
    if "bbox_xyxy" in region and len(region["bbox_xyxy"]) == 4:
        x1, y1, x2, y2 = (int(v) for v in region["bbox_xyxy"])
    else:
        orig = region["bbox_original"]
        x1 = int(orig["x"])
        y1 = int(orig["y"])
        x2 = x1 + int(orig["width"])
        y2 = y1 + int(orig["height"])

    if width is not None and width > 0:
        x1 = max(0, min(width, x1))
        x2 = max(x1, min(width, x2))
    else:
        x1 = max(0, x1)
        x2 = max(x1, x2)

    if height is not None and height > 0:
        y1 = max(0, min(height, y1))
        y2 = max(y1, min(height, y2))
    else:
        y1 = max(0, y1)
        y2 = max(y1, y2)

    return [x1, y1, x2, y2]


def _format_evidence_id(idx: int) -> str:
    """Format evidence ID matching Evidence Fusion's FINDING_SCHEMA pattern ^[A-Z]{2,5}-[0-9]{3}$."""
    if idx < 1 or idx > 999:
        raise ValueError(f"Evidence index {idx} out of 3-digit range [1, 999].")
    return f"VIS-{int(idx):03d}"


def _infer_severity(confidence: float) -> str:
    if confidence >= 0.75:
        return "high"
    if confidence >= 0.45:
        return "medium"
    return "low"


def to_evidence_response(
    result: dict[str, Any],
    document_id: str | None = None,
    page: int = 1,
    module_version: str = MODULE_VERSION,
    artifacts: dict[str, Any] | None = None,
    start_index: int = 1,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Convert an `analyze_document` result dict into the shared DocuTrust evidence contract."""
    if page < 1:
        raise ValueError("page must be at least 1.")

    if result.get("status") != "success":
        return to_error_evidence_response(
            RuntimeError(result.get("error", "Visual forensics analysis did not succeed.")),
            document_id=document_id,
            page=page,
            module_version=module_version,
        )

    doc = result.get("document", {})
    doc_id = document_id or (Path(doc["filename"]).stem if doc.get("filename") else "doc_unknown")
    width = doc.get("width")
    height = doc.get("height")
    source = _normalize_source(result.get("model"))
    localisation = result.get("localisation", {})
    regions = localisation.get("regions", [])

    findings = []
    for offset, region in enumerate(regions):
        conf_info = region.get("confidence", {})
        mean_prob = conf_info.get("mean_probability")
        conf_val = round(max(0.0, min(1.0, float(mean_prob if mean_prob is not None else 0.0))), 4)
        finding: dict[str, Any] = {
            "evidence_id": _format_evidence_id(start_index + offset),
            "type": "tampered_region",
            "description": (
                "An image model flagged a region that looks visually different."
            ),
            "page": int(page),
            "bbox": _clamp_bbox_xyxy(region, width, height),
            "confidence": conf_val,
            "severity": _infer_severity(conf_val),
            "source": source,
            "limitations": (
                "Visual prediction alone does not establish forgery; "
                "confidence reflects uncalibrated region-level model probability."
            ),
        }
        if conf_info.get("max_probability") is not None:
            finding["max_probability"] = round(float(conf_info["max_probability"]), 4)
        if region.get("area_percentage") is not None:
            finding["area_percentage"] = float(region["area_percentage"])
        findings.append(finding)

    response: dict[str, Any] = {
        "module": MODULE_NAME,
        "status": "success",
        "document_id": str(doc_id),
        "module_version": str(module_version),
        "model": {
            "name": result.get("model"),
            "version": result.get("model_version"),
            "is_trained_model": bool(result.get("model_is_real", False)),
            "threshold": result.get("threshold"),
            "device": result.get("device"),
        },
        "assessment": result.get("assessment", "inconclusive"),
        "findings": findings,
        "errors": [],
        "limitations": result.get("limitations", []),
        "warnings": result.get("warnings", []),
    }
    if artifacts is not None:
        response["artifacts"] = artifacts
    elif "artifacts" in result:
        response["artifacts"] = result["artifacts"]
    return response


def to_error_evidence_response(
    error: Exception | str,
    document_id: str | None = None,
    page: int = 1,
    module_version: str = MODULE_VERSION,
    error_code: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    """Format a failure into the shared DocuTrust evidence contract without fabricating findings."""
    code = error_code or (type(error).__name__ if isinstance(error, Exception) else "VisualForensicsError")
    msg = str(error)
    resolved_status = status
    if resolved_status not in ("failed", "unsupported"):
        lowered = msg.lower()
        resolved_status = "unsupported" if ("unsupported" in lowered or "pdf files are not directly supported" in lowered) else "failed"
    return {
        "module": MODULE_NAME,
        "status": resolved_status,
        "document_id": str(document_id or "doc_unknown"),
        "module_version": str(module_version),
        "assessment": "inconclusive",
        "findings": [],
        "errors": [
            {
                "code": code,
                "message": msg,
                "page": int(page),
            }
        ],
        "warnings": ["Visual forensics module failed; no visual evidence was produced."],
    }
