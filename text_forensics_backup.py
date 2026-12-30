"""
DocuTrust - Member 2: OCR and Textual Forensics
Standalone starter module. Designed for integration by the DocuTrust team.

Bounding-box convention: [x_min, y_min, x_max, y_max] in pixels
relative to the rendered page image. Page numbering starts at 1.

This module produces supporting evidence only. It does not determine
whether a document is genuine or forged.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import tempfile
import time
from pathlib import Path
from typing import Any

MODULE_VERSION = "0.2.0"
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PAGES = 10
MAX_PIXELS = 25_000_000
MAX_SECONDS = 120  # soft limit, checked between pages
AMOUNT_RE = re.compile(
    r"^(grand total|total amount|total|amount due|net amount|balance due)\s*[:\-]?\s*"
    r"(?:rs\.?|inr|\u20b9|\$)?\s*(\d[\d,]*(?:\.\d+)?)$")
SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
SUPPORTED_SUFFIXES = SUPPORTED_IMAGE_SUFFIXES | {".pdf"}


def normalise_text(value: str) -> str:
    """Create a comparison string without modifying the original OCR text."""
    value = re.sub(r"\s+", " ", value).strip()
    return value.casefold()


def _polygon_to_bbox(points: Any) -> list[int] | None:
    """Convert a polygon or rectangle to [xmin, ymin, xmax, ymax]."""
    try:
        # PaddleOCR v2 commonly returns [[x,y], [x,y], ...].
        # PaddleOCR v3 may expose the same polygon through dt_polys.
        if hasattr(points, "tolist"):
            points = points.tolist()
        if not isinstance(points, (list, tuple)) or not points:
            return None

        # Already an [xmin, ymin, xmax, ymax] rectangle.
        if len(points) == 4 and all(isinstance(v, (int, float)) for v in points):
            x1, y1, x2, y2 = points
            return [int(min(x1, x2)), int(min(y1, y2)),
                    int(max(x1, x2)), int(max(y1, y2))]

        xs, ys = [], []
        for point in points:
            if hasattr(point, "tolist"):
                point = point.tolist()
            if isinstance(point, (list, tuple)) and len(point) >= 2:
                xs.append(float(point[0]))
                ys.append(float(point[1]))
        if not xs or not ys:
            return None
        return [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))]
    except (TypeError, ValueError, IndexError):
        return None


def _append_detection(output: list, box: Any, text: Any, score: Any) -> None:
    bbox = _polygon_to_bbox(box)
    if bbox is None or text is None:
        return
    try:
        confidence = float(score)
    except (TypeError, ValueError):
        confidence = None
    output.append({
        "text": str(text),
        "bbox": bbox,
        "ocr_confidence": confidence
    })


def _parse_paddle_result(result: Any) -> list[dict]:
    """Handle common PaddleOCR 2.x and 3.x result shapes."""
    detections: list[dict] = []

    if hasattr(result, "json"):
        result = result.json
    if callable(result):
        result = result()

    if isinstance(result, str):
        try:
            result = json.loads(result)
        except json.JSONDecodeError:
            return detections

    if isinstance(result, dict):
        # PaddleOCR 3.x may wrap the useful arrays in a "res" object.
        inner = result.get("res", result)
        if isinstance(inner, dict):
            boxes = inner.get("rec_polys")
            if boxes is None:
                boxes = inner.get("boxes")
            texts = inner.get("rec_texts")
            if texts is None:
                texts = inner.get("texts")
            scores = inner.get("rec_scores")
            if scores is None:
                scores = inner.get("scores")
            if boxes is not None and texts is not None:
                for i, text in enumerate(texts):
                    box = boxes[i] if i < len(boxes) else None
                    score = scores[i] if scores is not None and i < len(scores) else None
                    _append_detection(detections, box, text, score)
                return detections

    # PaddleOCR 2.x: [ [box, (text, score)], ... ]
    # Some versions wrap the page result in an extra list.
    if isinstance(result, (list, tuple)):
        if result and isinstance(result[0], (list, tuple)) and len(result[0]) == 2:
            first = result[0]
            if isinstance(first[1], (list, tuple)) and len(first[1]) >= 2:
                for item in result:
                    try:
                        _append_detection(detections, item[0], item[1][0], item[1][1])
                    except (IndexError, TypeError):
                        continue
                return detections

        for item in result:
            detections.extend(_parse_paddle_result(item))

    return detections


def _create_ocr(language: str) -> Any:
    """PaddleOCR 3.x. Page warping is disabled so boxes match the input image."""
    from paddleocr import PaddleOCR
    return PaddleOCR(lang=language, use_doc_orientation_classify=False,
                     use_doc_unwarping=False, use_textline_orientation=False)


def _run_ocr(ocr: Any, image_path: str) -> list[dict]:
    parsed: list[dict] = []
    for item in ocr.predict(image_path):
        parsed.extend(_parse_paddle_result(item))
    return parsed


class LimitError(ValueError):
    pass


def _check_pixels(width: float, height: float) -> None:
    if width * height > MAX_PIXELS:
        raise LimitError("Page or image dimensions exceed the limit.")


def _load_pages(path: Path, dpi: int, folder: str):
    """Yield (page_number, image_path) after enforcing page and size limits."""
    if path.suffix.lower() != ".pdf":
        from PIL import Image
        with Image.open(path) as image:
            _check_pixels(*image.size)
            if getattr(image, "n_frames", 1) > 1:
                raise LimitError("Multi-frame images are not supported.")
        yield 1, str(path)
        return
    import fitz  # PyMuPDF
    with fitz.open(path, filetype="pdf") as document:
        if document.needs_pass:
            raise LimitError("Password-protected PDFs are not supported.")
        if document.page_count > MAX_PAGES:
            raise LimitError("PDF exceeds the page limit.")
        for index, page in enumerate(document):
            _check_pixels(page.rect.width * dpi / 72, page.rect.height * dpi / 72)
            target = str(Path(folder) / f"page_{index + 1}.png")
            page.get_pixmap(dpi=dpi, alpha=False).save(target)
            yield index + 1, target


def _intersection_over_smaller(a: list[int], b: list[int]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    iw = max(0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0, min(ay2, by2) - max(ay1, by1))
    intersection = iw * ih
    area_a = max(1, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1, (bx2 - bx1) * (by2 - by1))
    return intersection / min(area_a, area_b)


def _make_finding(kind: str, description: str, page: int, bbox: list[int],
                  confidence: float, limitation: str, evidence_number: int) -> dict:
    return {
        "evidence_id": f"TXT-{evidence_number:03d}",
        "type": kind,
        "description": description,
        "page": page,
        "bbox": bbox,
        # Heuristic rule score, not a calibrated probability of forgery.
        "confidence": round(max(0.0, min(1.0, confidence)), 2),
        "source": "paddleocr_and_layout_rules",
        "limitations": limitation
    }


def _union(segments: list[dict]) -> list[int]:
    boxes = [s["bbox"] for s in segments]
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def _group_rows(segments: list[dict]) -> list[list[dict]]:
    """Group boxes whose vertical centres are close into one visual row."""
    rows: list[list[dict]] = []
    for seg in sorted(segments, key=lambda s: (s["bbox"][1] + s["bbox"][3]) / 2):
        centre = (seg["bbox"][1] + seg["bbox"][3]) / 2
        if rows:
            last = rows[-1][0]["bbox"]
            if abs(centre - (last[1] + last[3]) / 2) <= 0.5 * max(1, last[3] - last[1]):
                rows[-1].append(seg)
                continue
        rows.append([seg])
    return [sorted(row, key=lambda s: s["bbox"][0]) for row in rows]


def detect_value_mismatches(segments: list[dict], start: int = 1) -> list[dict]:
    """Flag the same total-type label carrying different amounts, across all pages."""
    seen: dict[str, float] = {}
    findings: list[dict] = []
    for page in sorted({s.get("page", 1) for s in segments}):
        for row in _group_rows([s for s in segments if s.get("page", 1) == page]):
            match = AMOUNT_RE.match(normalise_text(" ".join(s["text"] for s in row)))
            if not match:
                continue
            label, value = match.group(1), float(match.group(2).replace(",", ""))
            if label in seen and abs(seen[label] - value) > 0.005:
                findings.append(_make_finding(
                    "inconsistent_repeated_value",
                    f"The field '{label}' appears with different amounts.",
                    page, _union(row), 0.75,
                    "OCR digit errors, page subtotals or multiple invoices can cause this.",
                    start + len(findings)))
            seen.setdefault(label, value)
    return findings


def detect_anomalies(page_segments: list[dict], page_number: int,
                     start_evidence_number: int = 1) -> list[dict]:
    """Run initial explainable heuristics on OCR segments from one page."""
    findings = []
    segments = sorted(page_segments, key=lambda s: (s["bbox"][1], s["bbox"][0]))
    evidence_number = start_evidence_number

    # Overlapping text boxes
    for i, current in enumerate(segments):
        for other in segments[i + 1:]:
            overlap = _intersection_over_smaller(current["bbox"], other["bbox"])
            if overlap >= 0.35:
                x1 = min(current["bbox"][0], other["bbox"][0])
                y1 = min(current["bbox"][1], other["bbox"][1])
                x2 = max(current["bbox"][2], other["bbox"][2])
                y2 = max(current["bbox"][3], other["bbox"][3])
                findings.append(_make_finding(
                    "text_box_overlap",
                    "Two OCR text regions overlap substantially.",
                    page_number, [x1, y1, x2, y2], min(0.95, 0.60 + overlap * 0.35),
                    "Overlapping detections can result from OCR segmentation errors or tightly spaced text.",
                    evidence_number
                ))
                evidence_number += 1

    # Repeated text: only flag later occurrences; headers/footers may be legitimate.
    seen = {}
    for segment in segments:
        key = normalise_text(segment["text"])
        if len(key) >= 5:
            if key in seen:
                findings.append(_make_finding(
                    "duplicated_text",
                    "The same text appears more than once on this page.",
                    page_number, segment["bbox"], 0.55,
                    "Repeated headers, footers, labels and legitimate repeated values can trigger this rule.",
                    evidence_number
                ))
                evidence_number += 1
            else:
                seen[key] = segment["bbox"]

    # Unusual vertical gaps between visual rows. Each gap stays with its box.
    rows = _group_rows(segments)
    gaps = []
    for upper, lower in zip(rows, rows[1:]):
        gap = _union(lower)[1] - _union(upper)[3]
        if gap >= 0:
            gaps.append((gap, lower))
    if len(gaps) >= 4:
        median_gap = statistics.median(g for g, _ in gaps)
        for gap, row in gaps:
            if gap > max(median_gap * 2.8, median_gap + 35):
                findings.append(_make_finding(
                    "unusual_spacing",
                    "A larger-than-usual vertical gap appears above this row.",
                    page_number, _union(row), 0.55,
                    "Paragraph breaks and tables naturally create large gaps.",
                    evidence_number))
                evidence_number += 1

    # Left edge slightly off a margin shared by at least three rows.
    lefts = [row[0]["bbox"][0] for row in rows]
    for row in rows:
        x = row[0]["bbox"][0]
        height = max(1, row[0]["bbox"][3] - row[0]["bbox"][1])
        near = [v for v in lefts if abs(v - x) <= height]
        if len(near) >= 4:
            margin = statistics.median(near)
            if abs(x - margin) > max(6, 0.3 * height):
                findings.append(_make_finding(
                    "alignment_anomaly",
                    "Row is slightly offset from the margin used by nearby rows.",
                    page_number, _union(row), 0.50,
                    "Indentation, skewed scans and centred text can trigger this.",
                    evidence_number))
                evidence_number += 1

    # Baseline: a box sitting higher or lower than others in the same row.
    for row in rows:
        if len(row) < 3:
            continue
        baseline = statistics.median(s["bbox"][3] for s in row)
        for seg in row:
            height = max(1, seg["bbox"][3] - seg["bbox"][1])
            if abs(seg["bbox"][3] - baseline) > max(4, 0.25 * height):
                findings.append(_make_finding(
                    "baseline_inconsistency",
                    "Text baseline differs from others in the same row.",
                    page_number, seg["bbox"], 0.55,
                    "Descenders, mixed fonts, skew and OCR box noise can trigger this.",
                    evidence_number))
                evidence_number += 1

    # Approximate text-region height deviations.
    heights = [max(1, s["bbox"][3] - s["bbox"][1]) for s in segments]
    if len(heights) >= 5:
        median_height = statistics.median(heights)
        for segment, height in zip(segments, heights):
            if height > median_height * 1.8 or height < median_height * 0.5:
                findings.append(_make_finding(
                    "text_region_size_inconsistency",
                    "A text-region height differs substantially from the page's median detected text-region height.",
                    page_number, segment["bbox"], 0.50,
                    "Bounding-box height is only an approximation and is affected by font, resolution, rotation and OCR detection.",
                    evidence_number
                ))
                evidence_number += 1

    return findings


def analyze_document(file_path: str, document_id: str = "doc_001",
                    language: str = "en", pdf_dpi: int = 180, ocr: Any = None) -> dict:
    """
    Analyse a PDF or image and return the DocuTrust text_forensics result.

    Requires PaddleOCR and PaddlePaddle to be installed in the environment.
    """
    path = Path(file_path)
    result = {
        "module": "text_forensics",
        "status": "success",
        "document_id": document_id,
        "module_version": MODULE_VERSION,
        "extracted_text": [],
        "findings": [],
        "errors": []
    }

    if not path.exists() or not path.is_file():
        result["status"] = "error"
        result["errors"].append({"code": "FILE_NOT_FOUND", "message": "Input file does not exist."})
        return result
    if path.suffix.lower() not in SUPPORTED_SUFFIXES:
        result["status"] = "error"
        result["errors"].append({"code": "UNSUPPORTED_FILE", "message": "Only PDF and supported image files are accepted."})
        return result

    def fail(code: str, message: str) -> dict:
        result["status"] = "error"
        result["errors"].append({"code": code, "message": message})
        return result

    if path.stat().st_size > MAX_FILE_BYTES:
        return fail("LIMIT_EXCEEDED", "File exceeds the size limit.")
    if ocr is None:
        try:
            ocr = _create_ocr(language)
        except Exception as exc:
            return fail("OCR_INITIALISATION_FAILED", type(exc).__name__)

    started = time.monotonic()
    try:
        with tempfile.TemporaryDirectory() as folder:
            for page_number, image_path in _load_pages(path, pdf_dpi, folder):
                if time.monotonic() - started > MAX_SECONDS:
                    raise LimitError("Processing time limit reached.")
                try:
                    segments = _run_ocr(ocr, image_path)
                    for segment in segments:
                        segment["page"] = page_number
                        segment["normalised_text"] = normalise_text(segment["text"])
                        segment["language"] = language
                    result["extracted_text"].extend(segments)
                    result["findings"].extend(detect_anomalies(
                        segments, page_number, len(result["findings"]) + 1))
                except Exception as exc:
                    result["errors"].append({"code": "PAGE_OCR_FAILED", "page": page_number,
                                             "message": type(exc).__name__})
        result["findings"].extend(detect_value_mismatches(
            result["extracted_text"], len(result["findings"]) + 1))
    except LimitError as exc:
        result["errors"].append({"code": "LIMIT_EXCEEDED", "message": str(exc)})
    except Exception as exc:
        result["errors"].append({"code": "DOCUMENT_PROCESSING_FAILED",
                                 "message": type(exc).__name__})

    if result["errors"]:
        result["status"] = "partial_success" if result["extracted_text"] else "error"
    return result


def main():
    parser = argparse.ArgumentParser(description="DocuTrust Member 2 OCR and textual forensics")
    parser.add_argument("file", help="Path to a PDF or image")
    parser.add_argument("--document-id", default="doc_001")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--output", default="text_forensics_output.json")
    args = parser.parse_args()

    output = analyze_document(args.file, document_id=args.document_id, language=args.lang)
    Path(args.output).write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Analysis status: {output['status']}")
    print(f"Extracted segments: {len(output['extracted_text'])}")
    print(f"Findings: {len(output['findings'])}")
    print(f"Saved: {args.output}")


if __name__ == "__main__":
    main()
