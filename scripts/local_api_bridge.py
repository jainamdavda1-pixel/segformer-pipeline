"""Lightweight local HTTP API bridge connecting the React frontend to the DocuTrust Python codebase."""
from __future__ import annotations

import base64
import hashlib
import json
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.runtime import select_device
from report import analyse as run_fusion
from shared.contracts.validator import validate_module_output
from text_forensics import analyze_document as run_textual
from visual_forensics import analyze, analyze_for_evidence, analyze_pdf


def _file_to_data_url(path: str | Path | None) -> str | None:
    if not path:
        return None
    p = Path(path)
    if not p.is_file():
        return None
    ext = p.suffix.lower().lstrip(".") or "png"
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], tuple[str, bytes] | None]:
    raw = b"Content-Type: " + content_type.encode("utf-8") + b"\r\nMIME-Version: 1.0\r\n\r\n" + body
    msg = BytesParser(policy=default).parsebytes(raw)
    fields: dict[str, str] = {}
    file_part: tuple[str, bytes] | None = None
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename and name == "file":
            file_part = (Path(filename).name, payload)
        elif name:
            fields[name] = payload.decode("utf-8", errors="replace")
    return fields, file_part


def _risk_from_outcome(outcome: str, total_score: float, module_scores: dict[str, float]) -> tuple[int, str]:
    best = max(module_scores.values(), default=0.0)
    raw_score = int(round(min(100.0, max(total_score * 55.0, best * 95.0))))
    if outcome == "likely_manipulated":
        level = "critical" if total_score >= 1.2 else "high"
        return max(65, raw_score), level
    if outcome == "inconclusive":
        level = "medium" if best >= 0.3 else "info"
        return max(15, min(64, raw_score)), level
    return min(25, raw_score), "low"


def _run_pipeline(filename: str, file_bytes: bytes, dpi: int, threshold: float, device: str | None) -> dict[str, Any]:
    doc_id = f"doc_{uuid.uuid4().hex[:8]}"
    is_pdf = filename.lower().endswith(".pdf")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        in_path = tmp_dir / filename
        in_path.write_bytes(file_bytes)
        art_dir = tmp_dir / "artifacts"

        dev = None if (not device or device == "auto") else device
        if is_pdf:
            visual_out = analyze_pdf(
                in_path,
                document_id=doc_id,
                dpi=dpi,
                output_dir=art_dir,
                threshold=threshold,
                device=dev,
            )
            page_artifacts = []
            for p in visual_out.get("pages", []):
                files = p.get("artifacts", {}).get("files", {})
                page_artifacts.append(
                    {
                        "page": p["page"],
                        "width_px": p.get("rendered_width_px", 1200),
                        "height_px": p.get("rendered_height_px", 1600),
                        "original_url": _file_to_data_url(files.get("original_document", {}).get("path")),
                        "heatmap_url": _file_to_data_url(files.get("heatmap", {}).get("path")),
                        "overlay_url": _file_to_data_url(files.get("overlay", {}).get("path")),
                        "binary_mask_url": _file_to_data_url(files.get("binary_mask", {}).get("path")),
                    }
                )
        else:
            full_res = analyze(
                str(in_path),
                document_id=doc_id,
                page=1,
                output_dir=art_dir,
                threshold=threshold,
                device=dev,
                include_evidence=True,
            )
            visual_out = full_res["evidence"]
            files = full_res.get("artifacts", {}).get("files", {})
            doc_meta = full_res.get("document", {})
            page_artifacts = [
                {
                    "page": 1,
                    "width_px": doc_meta.get("width", 1200),
                    "height_px": doc_meta.get("height", 1600),
                    "original_url": _file_to_data_url(files.get("original_document", {}).get("path")),
                    "heatmap_url": _file_to_data_url(files.get("heatmap", {}).get("path")),
                    "overlay_url": _file_to_data_url(files.get("overlay", {}).get("path")),
                    "binary_mask_url": _file_to_data_url(files.get("binary_mask", {}).get("path")),
                }
            ]

        module_outputs = []
        if validate_module_output(visual_out)[0]:
            module_outputs.append(visual_out)

        textual_out = run_textual(str(in_path), document_id=doc_id, pdf_dpi=dpi)
        if validate_module_output(textual_out)[0]:
            module_outputs.append(textual_out)

        fused = run_fusion(doc_id, module_outputs)
        risk_score, risk_level = _risk_from_outcome(
            fused["outcome"], fused["total_score"], fused["module_scores"]
        )

        return {
            "document_id": doc_id,
            "filename": filename,
            "file_type": "pdf" if is_pdf else "image",
            "analyzed_at": datetime.now(timezone.utc).isoformat(),
            "is_demo": False,
            "outcome": fused["outcome"],
            "reason": fused["reason"],
            "risk_score": risk_score,
            "risk_level": risk_level,
            "total_score": fused["total_score"],
            "module_scores": fused["module_scores"],
            "module_status": fused["module_status"],
            "explanation_path": fused["explanation_path"],
            "explanations": {
                e["evidence_id"]: e.get("description", "") for e in fused["evidence"]
            },
            "llm_failures": fused["llm_failures"],
            "report_markdown": fused["report"],
            "findings": fused["evidence"],
            "visual_module": visual_out,
            "textual_module": textual_out,
            "page_artifacts": page_artifacts,
        }


class BridgeHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self._send_json(200, {"ok": True})

    def do_GET(self) -> None:
        if self.path == "/api/health":
            ckpt = ROOT / "checkpoints" / "segformer_best.pth"
            sha = hashlib.sha256(ckpt.read_bytes()).hexdigest() if ckpt.is_file() else ""
            try:
                import paddleocr  # noqa: F401
                ocr_ok = True
            except ImportError:
                ocr_ok = False
            self._send_json(
                200,
                {
                    "status": "ok",
                    "model": "SegFormer-B0",
                    "model_version": "segformer_b0_epoch10",
                    "device": str(select_device()),
                    "checkpoint_sha256": sha,
                    "ocr_available": ocr_ok,
                    "metadata_available": False,
                },
            )
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if self.path != "/api/analyze":
            self._send_json(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            ctype = self.headers.get("Content-Type", "")
            fields, file_part = _parse_multipart(ctype, body)
            if not file_part:
                self._send_json(400, {"error": "Missing 'file' upload."})
                return
            filename, file_bytes = file_part
            dpi = int(fields.get("dpi", "200"))
            threshold = float(fields.get("threshold", "0.5"))
            device = fields.get("device", "auto")
            result = _run_pipeline(filename, file_bytes, dpi=dpi, threshold=threshold, device=device)
            self._send_json(200, result)
        except Exception as exc:
            self._send_json(500, {"error": f"{type(exc).__name__}: {exc}"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), BridgeHandler)
    print("DocuTrust Local API Bridge listening on http://127.0.0.1:8000")
    server.serve_forever()
