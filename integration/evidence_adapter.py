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


def _format_evidence_id(page: int, idx: int, session_id: str | None = None) -> str:
    if session_id:
        clean_session = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(session_id).strip())
        return f"VIS-{clean_session}-P{int(page):02d}-{idx:03d}"
    return f"VIS-P{int(page):02d}-{idx:03d}"


def to_evidence_response(
    result: dict[str, Any],
    document_id: str | None = None,
    page: int = 1,
    module_version: str = MODULE_VERSION,
    artifacts: dict[str, Any] | None = None,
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
    for idx, region in enumerate(regions, start=1):
        conf_info = region.get("confidence", {})
        mean_prob = conf_info.get("mean_probability")
        finding: dict[str, Any] = {
            "evidence_id": _format_evidence_id(page, idx, session_id=session_id),
            "type": "suspicious_visual_region",
            "description": (
                "A suspicious visual region was detected by pixel-level tampering segmentation."
            ),
            "page": int(page),
            "bbox": _clamp_bbox_xyxy(region, width, height),
            "confidence": round(float(mean_prob), 4) if mean_prob is not None else None,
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
) -> dict[str, Any]:
    """Format a failure into the shared DocuTrust evidence contract without fabricating findings."""
    code = error_code or (type(error).__name__ if isinstance(error, Exception) else "VisualForensicsError")
    return {
        "module": MODULE_NAME,
        "status": "error",
        "document_id": str(document_id or "doc_unknown"),
        "module_version": str(module_version),
        "assessment": "inconclusive",
        "findings": [],
        "errors": [
            {
                "code": code,
                "message": str(error),
                "page": int(page),
            }
        ],
        "warnings": ["Visual forensics module failed; no visual evidence was produced."],
    }
