"""Multi-page PDF tampering analysis orchestrator using the existing SegFormer pipeline."""
from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Any

from PIL import Image

from inference.runtime import load_default_predictor
from inference.visual_forensics import analyze_document
from integration.artifact_manager import ArtifactManager
from integration.evidence_adapter import MODULE_NAME, MODULE_VERSION, to_evidence_response
from pdf_processing.pdf_renderer import (
    PDFRenderConfig,
    fitz,
    render_pdf_page,
    validate_pdf,
)


def _pixels_to_pdf_points(bbox_px: list[int], dpi: int) -> list[float]:
    scale = 72.0 / float(dpi)
    return [round(float(coord) * scale, 2) for coord in bbox_px]


def analyze_pdf(
    pdf_path: str | Path,
    document_id: str | None = None,
    dpi: int = 200,
    output_dir: str | Path | None = None,
    generate_artifacts: bool = True,
    artifact_format: str = "PNG",
    predictor: Any = None,
    threshold: float | None = None,
    min_region_area: int = 10,
    model_name: str | None = None,
    device: str | None = None,
    session_id: str | None = None,
    render_config: PDFRenderConfig | None = None,
) -> dict[str, Any]:
    """Render a PDF page-by-page, run visual forensics on each page, and aggregate evidence."""
    path = Path(pdf_path)
    doc_id = document_id or (path.stem or "doc_unknown")

    try:
        cfg = render_config or PDFRenderConfig(dpi=dpi)
        if render_config is not None and dpi != render_config.dpi:
            cfg = PDFRenderConfig(
                dpi=dpi,
                max_dpi=render_config.max_dpi,
                max_file_size_mb=render_config.max_file_size_mb,
                max_pages=render_config.max_pages,
                max_page_width_px=render_config.max_page_width_px,
                max_page_height_px=render_config.max_page_height_px,
                max_total_pixels=render_config.max_total_pixels,
                timeout_seconds=render_config.timeout_seconds,
            )
        pdf_info = validate_pdf(path, cfg)
    except Exception as exc:
        return {
            "module": MODULE_NAME,
            "status": "failed",
            "document_id": str(doc_id),
            "module_version": MODULE_VERSION,
            "input_type": "pdf",
            "dpi": int(dpi),
            "page_count": 0,
            "pages_processed": 0,
            "pages_failed": 0,
            "assessment": "inconclusive",
            "pages": [],
            "findings": [],
            "errors": [{"code": type(exc).__name__, "message": str(exc), "page": None}],
            "warnings": ["PDF validation failed; no visual evidence was produced."],
            "limitations": [],
        }

    try:
        if predictor is None:
            predictor = load_default_predictor(model_name=model_name, device=device)
    except Exception as exc:
        return {
            "module": MODULE_NAME,
            "status": "failed",
            "document_id": str(doc_id),
            "module_version": MODULE_VERSION,
            "input_type": "pdf",
            "dpi": int(cfg.dpi),
            "page_count": pdf_info["page_count"],
            "pages_processed": 0,
            "pages_failed": pdf_info["page_count"],
            "assessment": "inconclusive",
            "pages": [],
            "findings": [],
            "errors": [{"code": type(exc).__name__, "message": str(exc), "page": None}],
            "warnings": ["Model loading failed; no visual evidence was produced."],
            "limitations": [],
        }

    artifact_mgr = (
        ArtifactManager(output_dir=output_dir, image_format=artifact_format)
        if (output_dir is not None and generate_artifacts)
        else None
    )

    page_count = pdf_info["page_count"]
    pages_summary: list[dict[str, Any]] = []
    all_findings: list[dict[str, Any]] = []
    all_errors: list[dict[str, Any]] = []
    limitations: list[str] = []
    warnings: list[str] = []
    model_meta: dict[str, Any] = {
        "name": getattr(predictor, "model_name", "custom_predictor"),
        "version": getattr(predictor, "model_version", "unversioned"),
        "is_trained_model": bool(getattr(predictor, "is_trained_model", False)),
        "threshold": float(threshold if threshold is not None else getattr(predictor, "threshold", 0.5)),
        "device": str(getattr(predictor, "device", "unknown")),
    }

    start_time = time.monotonic()
    cumulative_pixels = 0
    pages_processed = 0
    pages_failed = 0

    doc = fitz.open(pdf_info["path"], filetype="pdf")
    try:
        for page_idx in range(page_count):
            page_num = page_idx + 1
            if cfg.timeout_seconds is not None and (time.monotonic() - start_time) > cfg.timeout_seconds:
                timeout_msg = f"PDF processing exceeded timeout of {cfg.timeout_seconds}s at page {page_num}."
                pages_failed += 1
                err_entry = {"code": "TimeoutError", "message": timeout_msg, "page": page_num}
                all_errors.append(err_entry)
                pages_summary.append({"page": page_num, "status": "error", "error": err_entry})
                continue

            try:
                rendered = render_pdf_page(doc, page_idx, cfg, cumulative_pixels=cumulative_pixels)
                cumulative_pixels += rendered.width_px * rendered.height_px

                with tempfile.TemporaryDirectory() as tmp_dir:
                    page_img_path = Path(tmp_dir) / f"{doc_id}_page_{page_num:03d}.png"
                    Image.fromarray(rendered.image).save(page_img_path, format="PNG")

                    page_res = analyze_document(
                        str(page_img_path),
                        predictor=predictor,
                        threshold=threshold,
                        min_region_area=min_region_area,
                        document_id=doc_id,
                        page=page_num,
                        output_dir=None,
                        generate_artifacts=generate_artifacts,
                        artifact_format=artifact_format,
                        include_evidence=False,
                    )

                page_artifacts = None
                if artifact_mgr is not None:
                    page_artifacts = artifact_mgr.save_artifacts(
                        outputs=page_res["outputs"],
                        document_id=doc_id,
                        page=page_num,
                        original_image=rendered.image,
                        unique_suffix=False,
                    )

                page_evidence = to_evidence_response(
                    page_res,
                    document_id=doc_id,
                    page=page_num,
                    artifacts=page_artifacts,
                    start_index=len(all_findings) + 1,
                    session_id=session_id,
                )

                for finding in page_evidence["findings"]:
                    finding["bbox_pdf_points"] = _pixels_to_pdf_points(finding["bbox"], cfg.dpi)
                    all_findings.append(finding)

                if not limitations:
                    limitations = list(page_res.get("limitations", []))
                if not warnings:
                    warnings = list(page_res.get("warnings", []))

                pages_processed += 1
                page_entry: dict[str, Any] = {
                    "page": page_num,
                    "status": "success",
                    "assessment": page_res["assessment"],
                    "rendered_width_px": rendered.width_px,
                    "rendered_height_px": rendered.height_px,
                    "pdf_width_pt": round(rendered.pdf_width_pt, 2),
                    "pdf_height_pt": round(rendered.pdf_height_pt, 2),
                    "finding_count": len(page_evidence["findings"]),
                }
                if page_artifacts is not None:
                    page_entry["artifacts"] = page_artifacts
                pages_summary.append(page_entry)

                # Free per-page arrays promptly
                del rendered
                del page_res

            except Exception as exc:
                pages_failed += 1
                err_entry = {"code": type(exc).__name__, "message": str(exc), "page": page_num}
                all_errors.append(err_entry)
                pages_summary.append({"page": page_num, "status": "error", "error": err_entry})
    finally:
        doc.close()

    if pages_processed == 0:
        overall_status = "failed"
    elif pages_failed > 0:
        overall_status = "partial"
    else:
        overall_status = "success"

    assessment = "suspicious_regions_detected" if all_findings else "inconclusive"
    if pages_failed > 0 and "Some PDF pages failed to render or process; failed pages are not treated as genuine." not in warnings:
        warnings.append("Some PDF pages failed to render or process; failed pages are not treated as genuine.")

    return {
        "module": MODULE_NAME,
        "status": overall_status,
        "document_id": str(doc_id),
        "module_version": MODULE_VERSION,
        "input_type": "pdf",
        "dpi": int(cfg.dpi),
        "page_count": page_count,
        "pages_processed": pages_processed,
        "pages_failed": pages_failed,
        "model": model_meta,
        "assessment": assessment,
        "pages": pages_summary,
        "findings": all_findings,
        "errors": all_errors,
        "limitations": limitations,
        "warnings": warnings,
    }
