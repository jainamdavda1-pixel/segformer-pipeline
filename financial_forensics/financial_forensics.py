"""
DocuTrust Financial Forensics
Version 2.0.0

Explainable financial-document consistency analysis over OCR text segments.
This module detects internal numerical contradictions; it does not prove fraud.

Input segment contract:
    {"text": "...", "bbox": [x1, y1, x2, y2], "page": 1,
     "ocr_confidence": 0.98}

Bounding boxes use page-image pixel coordinates and are preserved in findings.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Iterable

MODULE_VERSION = "2.0.0"
CENT = Decimal("0.01")
DEFAULT_TOLERANCE = Decimal("0.02")

# Financial labels are deliberately explicit to reduce accidental matches.
LABELS: dict[str, tuple[str, ...]] = {
    "subtotal": (
        r"sub[\s-]?total", r"total\s+before\s+tax", r"taxable\s+value",
        r"net\s+amount\s+before\s+tax", r"amount\s+before\s+tax",
    ),
    "tax": (
        r"gst(?:\s*\(?\s*\d+(?:\.\d+)?\s*%?\s*\)?)?", r"cgst", r"sgst",
        r"igst", r"vat", r"sales\s+tax", r"tax", r"tax\s+amount", r"total\s+tax",
    ),
    "discount": (r"discount", r"less\s+discount", r"coupon\s+discount"),
    "shipping": (r"shipping", r"delivery\s+charge", r"freight", r"handling\s+charge", r"service\s+charge", r"convenience\s+fee"),
    "rounding": (r"round(?:ing)?\s*(?:off|adjustment)?", r"round\s+off"),
    "grand_total": (
        r"grand\s+total", r"invoice\s+total", r"total\s+amount",
        r"amount\s+due", r"balance\s+due", r"net\s+payable",
        r"amount\s+payable", r"total\s+payable", r"total\s+due", r"amount\s+paid", r"total\s+paid", r"paid",
        r"final\s+total", r"total",
    ),
}
LABEL_REGEX = {
    name: re.compile(r"(?<![a-z])(?:" + "|".join(parts) + r")(?![a-z])", re.I)
    for name, parts in LABELS.items()
}

CURRENCY_MARKERS = (
    ("INR", re.compile(r"(?:₹|\bINR\b|\bRs\.?\b)", re.I)),
    ("USD", re.compile(r"(?:\bUSD\b|US\$|\$)", re.I)),
    ("EUR", re.compile(r"(?:€|\bEUR\b)", re.I)),
    ("GBP", re.compile(r"(?:£|\bGBP\b)", re.I)),
    ("AED", re.compile(r"\bAED\b", re.I)),
)
# Indian grouping (1,23,456.78) and international grouping (123,456.78).
NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?P<sign>\(?\s*-?)"
    r"(?P<number>(?:\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)"
    r"\s*(?P<close>\)?)"
)
PERCENT_RE = re.compile(r"\s*%")
LIMITATIONS = (
    "Rule-based financial consistency evidence, not proof of tampering. "
    "OCR errors, omitted fields, rounding, inclusive taxes, mixed tax rates, "
    "credits, deposits, withholding and document-specific accounting rules can "
    "produce false positives or prevent a check."
)

def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)

def _parse_number(raw: str) -> Decimal | None:
    value = raw.strip().replace(",", "").replace(" ", "")
    negative = value.startswith("(") and value.endswith(")")
    value = value.strip("()")
    try:
        number = Decimal(value)
        if not number.is_finite():
            return None
        return _money(-number if negative else number)
    except (InvalidOperation, ValueError):
        return None

def _currency(text: str) -> str | None:
    found = [code for code, pattern in CURRENCY_MARKERS if pattern.search(text)]
    if len(found) == 1:
        return found[0]
    return "MIXED" if len(found) > 1 else None

def _valid_bbox(segment: dict[str, Any]) -> list[float] | None:
    box = segment.get("bbox")
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return None
    try:
        x1, y1, x2, y2 = map(float, box)
        if x2 < x1 or y2 < y1:
            return None
        return [x1, y1, x2, y2]
    except (TypeError, ValueError):
        return None

def _union_bbox(segments: Iterable[dict[str, Any]]) -> list[int] | None:
    boxes = [_valid_bbox(s) for s in segments]
    boxes = [b for b in boxes if b is not None]
    if not boxes:
        return None
    return [
        int(min(b[0] for b in boxes)), int(min(b[1] for b in boxes)),
        int(max(b[2] for b in boxes)), int(max(b[3] for b in boxes)),
    ]

def _group_rows(segments: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Cluster OCR boxes by vertical centre, then sort each row left-to-right."""
    valid = []
    for segment in segments:
        box = _valid_bbox(segment)
        if box is not None and str(segment.get("text", "")).strip():
            valid.append((segment, box))
    valid.sort(key=lambda pair: ((pair[1][1] + pair[1][3]) / 2, pair[1][0]))
    rows: list[list[tuple[dict[str, Any], list[float]]]] = []
    for segment, box in valid:
        cy = (box[1] + box[3]) / 2
        height = max(1.0, box[3] - box[1])
        best_index = None
        best_distance = None
        for idx in range(max(0, len(rows)-3), len(rows)):
            row = rows[idx]
            row_box = [
                min(item[1][0] for item in row), min(item[1][1] for item in row),
                max(item[1][2] for item in row), max(item[1][3] for item in row),
            ]
            row_cy = (row_box[1] + row_box[3]) / 2
            row_h = max(1.0, row_box[3] - row_box[1])
            distance = abs(cy - row_cy)
            if distance <= max(5.0, 0.55 * max(height, row_h)):
                if best_distance is None or distance < best_distance:
                    best_index, best_distance = idx, distance
        if best_index is None:
            rows.append([(segment, box)])
        else:
            rows[best_index].append((segment, box))
    output = []
    for row in rows:
        row.sort(key=lambda pair: pair[1][0])
        output.append([pair[0] for pair in row])
    return output

def _row_text(row: list[dict[str, Any]]) -> str:
    return " ".join(str(s.get("text", "")).strip() for s in row).strip()

def _numbers_with_context(text: str) -> list[dict[str, Any]]:
    values = []
    for match in NUMBER_RE.finditer(text):
        end = match.end()
        # Ignore percentages and date-like numeric tokens.
        tail = text[end:]
        if PERCENT_RE.match(tail):
            continue
        raw = match.group("number")
        value = _parse_number(raw)
        if value is None:
            continue
        # Exclude tokens that are part of a date (e.g. 14/12/2026).
        before = text[max(0, match.start()-1):match.start()]
        after = text[end:end+1]
        if before == "/" or after == "/":
            continue
        values.append({
            "value": value,
            "raw": match.group(0).strip(),
            "start": match.start(),
            "end": end,
        })
    return values

def _label_for_text(text: str) -> str | None:
    # Prioritise specific labels over generic "total".
    for name in ("subtotal", "discount", "shipping", "rounding", "tax", "grand_total"):
        if LABEL_REGEX[name].search(text):
            return name
    return None

def _field_from_row(row: list[dict[str, Any]], page: int) -> dict[str, Any] | None:
    text = _row_text(row)
    label = _label_for_text(text)
    if label is None:
        return None
    numbers = _numbers_with_context(text)
    if not numbers:
        return None
    # For a labelled financial row, the last numeric token is usually the
    # amount column. This avoids using GST rate (e.g. 18%) as the tax amount.
    amount = numbers[-1]
    confidence_values = [
        float(s["ocr_confidence"]) for s in row
        if isinstance(s.get("ocr_confidence"), (int, float))
        and 0 <= float(s["ocr_confidence"]) <= 1
    ]
    return {
        "field": label,
        "value": amount["value"],
        "page": page,
        "bbox": _union_bbox(row),
        "raw_text": text,
        "currency": _currency(text),
        "tax_rate": (
            Decimal(re.search(r"(\d+(?:\.\d+)?)\s*%", text).group(1))
            if label == "tax" and re.search(r"(\d+(?:\.\d+)?)\s*%", text)
            else None
        ),
        "ocr_confidence": min(confidence_values) if confidence_values else None,
    }

def _finding(index: int, kind: str, description: str, field: str,
             page: int | None, bbox: list[int] | None, confidence: float,
             severity: str, details: dict[str, Any]) -> dict[str, Any]:
    finding: dict[str, Any] = {
        "evidence_id": f"FIN-{index:03d}",
        "type": kind,
        "description": description,
        "confidence": round(max(0.0, min(1.0, confidence)), 2),
        "severity": severity,
        "source": "financial_consistency_rules_v2",
        "limitations": LIMITATIONS,
        "details": {"field": field, **details},
    }
    if page is not None:
        finding["page"] = int(page)
    if bbox is not None:
        finding["bbox"] = bbox
    return finding

def _field_list(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    serialisable = []
    for item in rows:
        serialisable.append({
            key: (str(value) if isinstance(value, Decimal) else value)
            for key, value in item.items()
        })
    return serialisable

def _select_primary(fields: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    candidates = [f for f in fields if f["field"] == name]
    return candidates[-1] if candidates else None

def _add_anomaly(findings: list[dict[str, Any]], kind: str, description: str,
                 field: str, source: dict[str, Any] | None, confidence: float,
                 severity: str, details: dict[str, Any]) -> None:
    idx = len(findings) + 1
    findings.append(_finding(
        idx, kind, description, field,
        source.get("page") if source else None,
        source.get("bbox") if source else None,
        confidence, severity, details,
    ))

def analyze_segments(
    segments: list[dict[str, Any]],
    document_id: str = "doc_001",
    tolerance: Decimal | str = DEFAULT_TOLERANCE,
) -> dict[str, Any]:
    """Analyse OCR segments for financial arithmetic and cross-field anomalies."""
    if not isinstance(segments, list):
        raise TypeError("segments must be a list")
    tol = Decimal(str(tolerance))
    if tol < 0:
        raise ValueError("tolerance cannot be negative")

    fields: list[dict[str, Any]] = []
    page_numbers = sorted({
        int(s.get("page", 1)) for s in segments
        if isinstance(s, dict) and str(s.get("page", 1)).isdigit()
    })
    for page in page_numbers:
        page_segments = [
            s for s in segments
            if isinstance(s, dict) and int(s.get("page", 1)) == page
        ]
        for row in _group_rows(page_segments):
            item = _field_from_row(row, page)
            if item:
                fields.append(item)

    findings: list[dict[str, Any]] = []
    by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for field in fields:
        by_name[field["field"]].append(field)

    # Check for contradictory currency markers within the same extracted field.
    for item in fields:
        if item["currency"] == "MIXED":
            _add_anomaly(findings, "mixed_currency_marker",
                "More than one currency marker appears in the same financial field.",
                item["field"], item, 0.75, "medium",
                {"raw_text": item["raw_text"]})

    # Detect contradictory repeated totals/subtotals, but don't flag exact repeats.
    for name in ("grand_total", "subtotal"):
        values = by_name.get(name, [])
        if len(values) > 1:
            baseline = values[0]
            for current in values[1:]:
                if abs(current["value"] - baseline["value"]) > tol:
                    _add_anomaly(findings, "financial_repeated_value_mismatch",
                        f"The {name.replace('_', ' ')} appears with conflicting values.",
                        name, current, 0.82, "medium",
                        {"first_value": str(baseline["value"]),
                         "conflicting_value": str(current["value"]),
                         "first_page": baseline["page"],
                         "conflicting_page": current["page"]})

    subtotal = _select_primary(fields, "subtotal")
    tax_fields = by_name.get("tax", [])
    tax_total = _money(sum((item["value"] for item in tax_fields), Decimal("0.00")))
    tax = tax_fields[-1] if tax_fields else None
    discount = _select_primary(fields, "discount")
    shipping = _select_primary(fields, "shipping")
    rounding = _select_primary(fields, "rounding")
    total = _select_primary(fields, "grand_total")

    # Detect line-item arithmetic only below a recognisable table header.
    # This avoids treating dates, invoice IDs and tax percentages as quantity × price.
    line_items = []
    for page in page_numbers:
        page_segments = [s for s in segments if isinstance(s, dict) and int(s.get("page", 1)) == page]
        page_rows = _group_rows(page_segments)
        header_bottom = None
        for row in page_rows:
            row_text = _row_text(row).casefold()
            has_quantity = bool(re.search(r"\b(qty|quantity)\b", row_text))
            has_price = bool(re.search(r"\b(unit\s*price|price)\b", row_text))
            has_amount = bool(re.search(r"\b(amount|line\s*total)\b", row_text))
            if has_quantity and has_price and has_amount:
                box = _union_bbox(row)
                if box:
                    header_bottom = box[3]
                    break
        if header_bottom is None:
            continue
        for row in page_rows:
            box = _union_bbox(row)
            if box is None or box[1] <= header_bottom:
                continue
            text = _row_text(row)
            if _label_for_text(text):
                continue
            nums = _numbers_with_context(text)
            if len(nums) < 3:
                continue
            qty, unit, amount = nums[-3]["value"], nums[-2]["value"], nums[-1]["value"]
            if qty <= 0 or qty > Decimal("100000") or qty != qty.to_integral_value() or unit < 0:
                continue
            expected_amount = _money(qty * unit)
            if abs(expected_amount - amount) <= tol:
                line_items.append({
                    "page": page, "bbox": box,
                    "quantity": qty, "unit_price": unit, "amount": amount,
                    "raw_text": text,
                })
            else:
                _add_anomaly(findings, "financial_line_item_mismatch",
                    f"Line-item amount {amount} does not equal quantity {qty} × unit price {unit} ({expected_amount}).",
                    "line_item_amount", {"page": page, "bbox": box},
                    0.88, "high",
                    {"quantity": str(qty), "unit_price": str(unit),
                     "declared_amount": str(amount),
                     "expected_amount": str(expected_amount),
                     "raw_text": text})

    inferred_subtotal = None
    if subtotal is None and line_items:
        inferred_subtotal = _money(sum((item["amount"] for item in line_items), Decimal("0.00")))

    base = subtotal["value"] if subtotal else inferred_subtotal
    expected_total = None
    if base is not None and (tax or discount or shipping or rounding):
        expected_total = base
        if tax_fields:
            expected_total += tax_total
        if shipping:
            expected_total += shipping["value"]
        if discount:
            expected_total -= discount["value"]
        if rounding:
            expected_total += rounding["value"]
        expected_total = _money(expected_total)

    # If the document has a subtotal and line items, reconcile them.
    if subtotal and line_items:
        item_sum = _money(sum((item["amount"] for item in line_items), Decimal("0.00")))
        if abs(item_sum - subtotal["value"]) > tol:
            _add_anomaly(findings, "financial_subtotal_mismatch",
                f"Line items sum to {item_sum}, but the declared subtotal is {subtotal['value']}.",
                "subtotal", subtotal, 0.92, "high",
                {"line_item_sum": str(item_sum),
                 "declared_subtotal": str(subtotal["value"]),
                 "difference": str(_money(subtotal["value"] - item_sum))})

    # Validate an explicitly stated tax percentage against its extracted tax amount.
    # For split CGST/SGST rows, each component rate is checked independently.
    if subtotal:
        for tax_item in tax_fields:
            rate = tax_item.get("tax_rate")
            if rate is None:
                continue
            expected_tax = _money(subtotal["value"] * rate / Decimal("100"))
            if abs(tax_item["value"] - expected_tax) > tol:
                _add_anomaly(findings, "financial_tax_calculation_mismatch",
                    f"Tax amount {tax_item['value']} does not match the stated rate {rate}% on subtotal {subtotal['value']} (expected {expected_tax}).",
                    "tax", tax_item, 0.93, "high",
                    {"subtotal": str(subtotal["value"]), "tax_rate_percent": str(rate),
                     "declared_tax": str(tax_item["value"]),
                     "expected_tax": str(expected_tax),
                     "difference": str(_money(tax_item["value"] - expected_tax))})

    # Detect currency disagreements where both fields expose explicit markers.
    if subtotal and total and subtotal.get("currency") and total.get("currency"):
        if subtotal["currency"] != total["currency"]:
            _add_anomaly(findings, "financial_currency_mismatch",
                "Subtotal and grand total use different explicit currency markers.",
                "currency", total, 0.90, "high",
                {"subtotal_currency": subtotal["currency"],
                 "grand_total_currency": total["currency"]})

    if total and expected_total is not None:
        difference = _money(total["value"] - expected_total)
        if abs(difference) > tol:
            _add_anomaly(findings, "financial_total_mismatch",
                f"Declared total {total['value']} does not match calculated total {expected_total}; difference is {difference}.",
                "grand_total", total, 0.97, "high",
                {"declared_total": str(total["value"]),
                 "expected_total": str(expected_total),
                 "difference": str(difference),
                 "currency": total.get("currency") or (subtotal or {}).get("currency"),
                 "calculation": {
                     "base": str(base),
                     "tax": str(tax_total),
                     "shipping": str(shipping["value"]) if shipping else "0.00",
                     "discount": str(discount["value"]) if discount else "0.00",
                     "rounding": str(rounding["value"]) if rounding else "0.00",
                 }})

    # Detect an amount-in-words conflict if OCR extracts a "amount in words" line
    # with a numeric amount embedded elsewhere; this is conservative and only
    # reports when both numeric candidates are present and differ.
    for page in page_numbers:
        page_segments = [s for s in segments if isinstance(s, dict) and int(s.get("page", 1)) == page]
        for row in _group_rows(page_segments):
            text = _row_text(row)
            if re.search(r"\b(amount|total)\s+in\s+words\b", text, re.I):
                nums = _numbers_with_context(text)
                if len(nums) >= 2 and abs(nums[-1]["value"] - nums[-2]["value"]) > tol:
                    _add_anomaly(findings, "amount_in_words_numeric_conflict",
                        "The amount-in-words line contains conflicting numeric amounts.",
                        "amount_in_words", {"page": page, "bbox": _union_bbox(row)},
                        0.75, "medium",
                        {"numeric_values": [str(n["value"]) for n in nums]})

    # Attach module-level status and a transparent summary.
    return {
        "module": "financial_forensics",
        "status": "success" if fields or line_items else "partial",
        "document_id": str(document_id),
        "module_version": MODULE_VERSION,
        "extracted_financial_fields": _field_list(fields),
        "line_items": [{
            **{k: str(v) if isinstance(v, Decimal) else v for k, v in item.items()}
        } for item in line_items],
        "findings": findings,
        "errors": [] if fields or line_items else [{
            "code": "NO_FINANCIAL_FIELDS_FOUND",
            "message": "No recognisable financial fields or line items were extracted from the OCR segments."
        }],
        "limitations": [LIMITATIONS],
        "summary": {
            "fields_detected": len(fields),
            "line_items_detected": len(line_items),
            "anomalies_detected": len(findings),
            "calculated_total": str(expected_total) if expected_total is not None else None,
            "declared_total": str(total["value"]) if total else None,
            "tax_total": str(tax_total),
            "subtotal_source": "extracted_field" if subtotal else ("inferred_line_items" if inferred_subtotal is not None else None),
        },
    }

def _native_pdf_segments(file_path: str, pdf_dpi: int = 180) -> list[dict[str, Any]]:
    """
    Extract selectable text directly from PDF text objects before invoking OCR.
    Coordinates are scaled to the same rendered-page pixel coordinate system
    used by Textual Forensics (PDF points × dpi / 72).
    """
    try:
        import fitz
    except ImportError:
        return []
    scale = float(pdf_dpi) / 72.0
    segments: list[dict[str, Any]] = []
    try:
        with fitz.open(file_path) as document:
            for page_index, page in enumerate(document):
                words = page.get_text("words", sort=True)
                grouped: dict[tuple[int, int], list[tuple]] = defaultdict(list)
                for word in words:
                    if len(word) >= 8:
                        x0, y0, x1, y1, text, block_no, line_no, word_no = word[:8]
                    else:
                        continue
                    grouped[(int(block_no), int(line_no))].append(
                        (float(x0), float(y0), float(x1), float(y1), str(text), int(word_no))
                    )
                for line_words in grouped.values():
                    line_words.sort(key=lambda item: item[5])
                    text = " ".join(item[4] for item in line_words).strip()
                    if not text:
                        continue
                    bbox = [
                        int(min(item[0] for item in line_words) * scale),
                        int(min(item[1] for item in line_words) * scale),
                        int(max(item[2] for item in line_words) * scale),
                        int(max(item[3] for item in line_words) * scale),
                    ]
                    segments.append({
                        "text": text,
                        "bbox": bbox,
                        "page": page_index + 1,
                        "ocr_confidence": 1.0,
                        "extraction_source": "native_pdf_text",
                    })
    except Exception:
        return []
    return segments

def analyze_document(
    file_path: str,
    document_id: str = "doc_001",
    language: str = "en",
    pdf_dpi: int = 180,
    ocr: Any = None,
) -> dict[str, Any]:
    """
    Analyse a PDF or image. For digitally-generated PDFs, prefer native text
    extraction (more reliable than OCR for digits); fall back to the existing
    Textual Forensics OCR pipeline for scanned PDFs and images.
    """
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return {
            "module": "financial_forensics", "status": "failed",
            "document_id": str(document_id), "module_version": MODULE_VERSION,
            "findings": [],
            "errors": [{"code": "FILE_NOT_FOUND", "message": "Input document does not exist."}],
            "limitations": [LIMITATIONS],
        }

    # Native PDF text is the preferred source for selectable digital documents.
    # If it contains financial labels, use it directly; this avoids losing digits
    # through OCR and keeps coordinates aligned with the rendered page.
    if path.suffix.lower() == ".pdf":
        native_segments = _native_pdf_segments(str(path), pdf_dpi=pdf_dpi)
        native_text = " ".join(str(s.get("text", "")) for s in native_segments)
        has_financial_labels = any(pattern.search(native_text) for pattern in LABEL_REGEX.values())
        if native_segments and has_financial_labels:
            result = analyze_segments(native_segments, document_id=document_id)
            result["extraction_method"] = "native_pdf_text"
            result["ocr_module_version"] = None
            return result

    # Scanned PDFs and image files require OCR. Reuse Textual Forensics rather
    # than creating a second OCR instance or maintaining a duplicate OCR stack.
    try:
        from text_forensics import analyze_document as run_text_forensics
        text_result = run_text_forensics(
            str(path), document_id=document_id, language=language,
            pdf_dpi=pdf_dpi, ocr=ocr,
        )
    except Exception as exc:
        return {
            "module": "financial_forensics", "status": "failed",
            "document_id": str(document_id), "module_version": MODULE_VERSION,
            "findings": [],
            "errors": [{"code": "OCR_PIPELINE_ERROR", "message": type(exc).__name__}],
            "limitations": [
                "Native PDF text did not provide usable financial fields, and OCR could not be run.",
                LIMITATIONS,
            ],
        }
    if text_result.get("status") not in {"success", "partial"}:
        return {
            "module": "financial_forensics",
            "status": text_result.get("status", "failed"),
            "document_id": str(document_id), "module_version": MODULE_VERSION,
            "findings": [], "errors": text_result.get("errors", []),
            "limitations": ["Financial analysis could not run because OCR extraction failed.", LIMITATIONS],
        }
    output = analyze_segments(text_result.get("extracted_text", []), document_id=document_id)
    output["extraction_method"] = "paddleocr"
    if text_result.get("status") == "partial":
        output["status"] = "partial"
        output["errors"].extend(text_result.get("errors", []))
    output["ocr_module_version"] = text_result.get("module_version")
    return output

def main() -> None:
    parser = argparse.ArgumentParser(description="DocuTrust Financial Forensics")
    parser.add_argument("file", help="PDF or supported image path")
    parser.add_argument("--document-id", default="doc_001")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--output", default="financial_forensics_output.json")
    args = parser.parse_args()
    result = analyze_document(args.file, args.document_id, args.lang)
    Path(args.output).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Status: {result['status']}; findings: {len(result.get('findings', []))}; saved: {args.output}")

if __name__ == "__main__":
    main()
