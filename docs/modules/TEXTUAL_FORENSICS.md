# OCR and Textual Forensics Module

- **Public Entry Points:** `text_forensics.analyze_document(file_path, document_id, language, pdf_dpi, ocr)` (also re-exported under `modules.textual_forensics`).
- **Engine:** PaddleOCR (`PaddleOCR 3.2.0` / `PaddlePaddle 3.2.0` on Python 3.10/3.11) + layout/value-mismatch heuristics.
- **Contract Alignment:** Updated status mapping to canonical `success | partial | failed | unsupported`; emits `TXT-001`..`TXT-999` IDs and `[x_min, y_min, x_max, y_max]` page-pixel boxes.
- **Limitations:** Low OCR confidence is not proof of tampering; `paddleocr`/`paddlepaddle` are not installed in the Python 3.15 `.venv` (unit-tested with `FakeOCR`).
