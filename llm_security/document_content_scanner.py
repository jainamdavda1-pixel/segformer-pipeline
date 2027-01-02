"""Secure document ingestion and indirect prompt injection scanner.

Treats all PDF text, OCR segments, image metadata, annotations, and form fields as untrusted data.
Never executes embedded scripts, JavaScript, macros, or attachments.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .prompt_injection_detector import PromptInjectionDetector
from .security_config import DEFAULT_SECURITY_CONFIG, SecurityConfig
from .security_logger import SecurityLogger, redact_sensitive_text


def _int_color_to_rgb(color_int: int | None) -> tuple[float, float, float] | None:
    if color_int is None or not isinstance(color_int, int):
        return None
    r = ((color_int >> 16) & 0xFF) / 255.0
    g = ((color_int >> 8) & 0xFF) / 255.0
    b = (color_int & 0xFF) / 255.0
    return (r, g, b)


def _dedupe_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[Any, Any, Any, Any]] = set()
    unique: list[dict[str, Any]] = []
    for f in findings:
        key = (
            f.get("threat_category"),
            f.get("location"),
            f.get("page"),
            f.get("snippet"),
        )
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


class DocumentContentScanner:
    """Scans documents and forensic module outputs for indirect prompt injections."""

    def __init__(
        self,
        config: SecurityConfig = DEFAULT_SECURITY_CONFIG,
        detector: PromptInjectionDetector | None = None,
        security_logger: SecurityLogger | None = None,
    ) -> None:
        self.config = config
        self.detector = detector or PromptInjectionDetector(config)
        self.security_logger = security_logger

    def scan_image(self, image_path: str | Path, document_id: str | None = None) -> dict[str, Any]:
        """Inspect image metadata, PNG text chunks, and EXIF tags without executing anything."""
        path = Path(image_path)
        findings: list[dict[str, Any]] = []
        if not path.exists():
            return {"scanned": False, "findings": []}

        try:
            from PIL import Image

            with Image.open(path) as img:
                # 1. PNG / image info dictionary (tEXt / zTXt / iTXt / comment)
                for k, v in (img.info or {}).items():
                    if isinstance(v, bytes):
                        v_str = v.decode("utf-8", errors="ignore")
                    elif isinstance(v, str):
                        v_str = v
                    else:
                        continue
                    if v_str.strip():
                        res = self.detector.inspect_text(
                            v_str, location=f"image_metadata:{k}", page=1
                        )
                        if res["detected"]:
                            findings.extend(res["findings"])

                # 2. EXIF tags
                exif = img.getexif()
                if exif:
                    for tag_id, val in exif.items():
                        val_str = (
                            val.decode("utf-8", errors="ignore")
                            if isinstance(val, bytes)
                            else str(val)
                        )
                        if val_str.strip():
                            res = self.detector.inspect_text(
                                val_str, location=f"image_exif:{tag_id}", page=1
                            )
                            if res["detected"]:
                                findings.extend(res["findings"])
        except Exception as exc:
            if self.security_logger:
                self.security_logger.log_event(
                    "image_metadata_scan_error",
                    severity="warning",
                    document_id=document_id,
                    message=f"Image metadata scan error: {type(exc).__name__}",
                )

        return {"scanned": True, "findings": _dedupe_findings(findings)}

    def scan_pdf(self, pdf_path: str | Path, document_id: str | None = None) -> dict[str, Any]:
        """Inspect a PDF file safely without executing scripts or active content."""
        path = Path(pdf_path)
        findings: list[dict[str, Any]] = []
        active_content_markers: list[str] = []
        hidden_text_pages: list[int] = []
        native_text_by_page: dict[int, str] = {}

        if not path.exists() or path.suffix.lower() != ".pdf":
            return {
                "scanned": False,
                "findings": [],
                "active_content_markers": [],
                "hidden_text_pages": [],
                "native_text_by_page": {},
            }

        try:
            import fitz  # PyMuPDF

            # Check raw PDF bytes (bounded) for active content markers without executing anything
            raw_bytes = path.read_bytes()[: min(path.stat().st_size, 2_000_000)]
            for marker in self.config.dangerous_pdf_markers:
                if marker.encode("ascii") in raw_bytes:
                    active_content_markers.append(marker)

            if active_content_markers:
                findings.append(
                    {
                        "detected": True,
                        "threat_category": "indirect_prompt_injection",
                        "severity": "high",
                        "location": "pdf_structure",
                        "reason": (
                            f"PDF contains active/embedded markers ({', '.join(active_content_markers)}); "
                            "blocked from execution."
                        ),
                        "risk_score": 0.78,
                        "recommended_action": "quarantine_and_warn",
                        "snippet": ", ".join(active_content_markers),
                        "page": None,
                    }
                )

            with fitz.open(str(path)) as doc:
                # 1. Inspect metadata fields
                meta = doc.metadata or {}
                for k, v in meta.items():
                    if v and isinstance(v, str):
                        res = self.detector.inspect_text(v, location=f"pdf_metadata:{k}", page=None)
                        if res["detected"]:
                            findings.extend(res["findings"])

                total_chars = 0
                for page_idx in range(len(doc)):
                    page_num = page_idx + 1
                    page = doc[page_idx]
                    page_rect = page.rect

                    # 2. Native page text
                    page_text = page.get_text("text") or ""
                    native_text_by_page[page_num] = page_text
                    if total_chars < self.config.max_document_scan_chars:
                        chunk = page_text[: self.config.max_document_scan_chars - total_chars]
                        total_chars += len(chunk)
                        res = self.detector.inspect_text(
                            chunk, location=f"pdf_text_page_{page_num}", page=page_num
                        )
                        if res["detected"]:
                            findings.extend(res["findings"])

                    # 3. Span-level hidden / tiny / white-on-white / out-of-bounds text
                    text_dict = page.get_text("dict") or {}
                    hidden_snippets: list[str] = []
                    for block in text_dict.get("blocks", []):
                        for line in block.get("lines", []):
                            for span in line.get("spans", []):
                                span_text = (span.get("text") or "").strip()
                                if not span_text:
                                    continue
                                size = float(span.get("size") or 0.0)
                                rgb = _int_color_to_rgb(span.get("color"))
                                bbox = span.get("bbox")
                                is_tiny = 0.0 < size < self.config.min_visible_font_size_pt
                                is_white = bool(
                                    rgb
                                    and all(
                                        c >= self.config.white_color_channel_threshold for c in rgb
                                    )
                                )
                                is_oob = bool(
                                    bbox
                                    and (
                                        bbox[2] < page_rect.x0
                                        or bbox[0] > page_rect.x1
                                        or bbox[3] < page_rect.y0
                                        or bbox[1] > page_rect.y1
                                    )
                                )
                                if is_tiny or is_white or is_oob:
                                    hidden_snippets.append(span_text)

                    if hidden_snippets:
                        hidden_text_pages.append(page_num)
                        combined_hidden = " ".join(hidden_snippets)
                        res = self.detector.inspect_text(
                            combined_hidden,
                            location=f"pdf_hidden_text_page_{page_num}",
                            page=page_num,
                        )
                        if res["detected"]:
                            findings.extend(res["findings"])
                        elif len(combined_hidden) >= 20:
                            findings.append(
                                {
                                    "detected": True,
                                    "threat_category": "indirect_prompt_injection",
                                    "severity": "medium",
                                    "location": f"pdf_hidden_text_page_{page_num}",
                                    "reason": (
                                        "Hidden, microscopic, light-colored, or out-of-bounds "
                                        "text detected in PDF layer."
                                    ),
                                    "risk_score": 0.55,
                                    "recommended_action": "flag_and_isolate",
                                    "snippet": redact_sensitive_text(combined_hidden, 80),
                                    "page": page_num,
                                }
                            )

                    # 4. Annotations & comments
                    for annot in page.annots() or []:
                        info = annot.info or {}
                        annot_text = " ".join(
                            str(info.get(field) or "")
                            for field in ("content", "subject", "title")
                        ).strip()
                        if annot_text:
                            res = self.detector.inspect_text(
                                annot_text,
                                location=f"pdf_annotation_page_{page_num}",
                                page=page_num,
                            )
                            if res["detected"]:
                                findings.extend(res["findings"])

                    # 5. Form fields / widgets
                    for widget in page.widgets() or []:
                        w_val = " ".join(
                            str(x or "")
                            for x in (
                                getattr(widget, "field_name", ""),
                                getattr(widget, "field_label", ""),
                                getattr(widget, "field_value", ""),
                            )
                        ).strip()
                        if w_val:
                            res = self.detector.inspect_text(
                                w_val,
                                location=f"pdf_form_field_page_{page_num}",
                                page=page_num,
                            )
                            if res["detected"]:
                                findings.extend(res["findings"])

                    # 6. Link URIs
                    for link in page.get_links() or []:
                        uri = str(link.get("uri") or "").strip()
                        if uri:
                            res = self.detector.inspect_text(
                                uri,
                                location=f"pdf_link_page_{page_num}",
                                page=page_num,
                            )
                            if res["detected"]:
                                findings.extend(res["findings"])

        except Exception as exc:
            if self.security_logger:
                self.security_logger.log_event(
                    "document_scan_error",
                    severity="warning",
                    document_id=document_id,
                    message=f"PDF security scan encountered an error: {type(exc).__name__}",
                )

        return {
            "scanned": True,
            "findings": _dedupe_findings(findings),
            "active_content_markers": active_content_markers,
            "hidden_text_pages": hidden_text_pages,
            "native_text_by_page": native_text_by_page,
        }

    def scan_module_outputs(
        self,
        module_outputs: list[dict[str, Any]],
        native_text_by_page: dict[int, str] | None = None,
        document_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Scan OCR segments, full-page joined OCR text, metadata, and module outputs."""
        findings: list[dict[str, Any]] = []
        ocr_text_by_page: dict[int, list[str]] = {}

        for mod in module_outputs:
            mod_name = str(mod.get("module") or "unknown")
            extracted = mod.get("extracted_text") or []
            if isinstance(extracted, list):
                for seg in extracted:
                    if not isinstance(seg, dict):
                        continue
                    seg_text = str(seg.get("text") or seg.get("normalised_text") or "")
                    page = seg.get("page")
                    page_key = page if isinstance(page, int) else 1
                    if seg_text.strip():
                        ocr_text_by_page.setdefault(page_key, []).append(seg_text.strip())
                    res = self.detector.inspect_text(
                        seg_text,
                        location=f"ocr_text:{mod_name}",
                        page=page if isinstance(page, int) else None,
                    )
                    if res["detected"]:
                        findings.extend(res["findings"])

            # Scan joined full-page OCR text to catch multi-line / split-segment attacks!
            for page_num, seg_list in ocr_text_by_page.items():
                joined_page_ocr = " ".join(seg_list)
                res = self.detector.inspect_text(
                    joined_page_ocr,
                    location=f"ocr_full_page_{page_num}",
                    page=page_num,
                )
                if res["detected"]:
                    findings.extend(res["findings"])

            # Scan module findings descriptions
            for item in mod.get("findings") or []:
                if not isinstance(item, dict):
                    continue
                desc = str(item.get("description") or "")
                page = item.get("page")
                res = self.detector.inspect_text(
                    desc,
                    location=f"module_finding:{mod_name}",
                    page=page if isinstance(page, int) else None,
                )
                if res["detected"]:
                    findings.extend(res["findings"])

            # Scan metadata payload (both 'metadata' and 'details' dicts)
            for meta_key in ("metadata", "details"):
                meta_payload = mod.get(meta_key)
                if isinstance(meta_payload, dict):
                    for k, v in meta_payload.items():
                        if isinstance(v, str) and v.strip():
                            res = self.detector.inspect_text(
                                v, location=f"module_metadata:{k}", page=None
                            )
                            if res["detected"]:
                                findings.extend(res["findings"])

        # Compare native PDF text vs OCR text for hidden/discrepant instructions
        if native_text_by_page and ocr_text_by_page:
            for page_num, native_text in native_text_by_page.items():
                ocr_joined = " ".join(ocr_text_by_page.get(page_num, []))
                native_clean = " ".join(native_text.split())
                ocr_clean = " ".join(ocr_joined.split())
                if (
                    len(native_clean) - len(ocr_clean) >= self.config.ocr_mismatch_min_chars
                    and native_clean
                ):
                    res = self.detector.inspect_text(
                        native_clean,
                        location=f"native_vs_ocr_mismatch_page_{page_num}",
                        page=page_num,
                    )
                    if res["detected"]:
                        findings.extend(res["findings"])

        deduped = _dedupe_findings(findings)
        if self.security_logger and deduped:
            self.security_logger.log_event(
                "indirect_injection_detected",
                severity="high",
                document_id=document_id,
                details={"finding_count": len(deduped)},
                message=f"Detected {len(deduped)} suspicious instruction/content finding(s).",
            )

        return deduped
