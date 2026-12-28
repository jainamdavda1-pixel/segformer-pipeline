# DocuTrust Visual Forensics (Member 1)

**Explainable and Evidence-Based Document Tampering Detection and Localisation System** — Visual Forensics module (`segformer-pipeline`).

This module provides pixel-level tampering probability maps, binary localisation masks, `[x1, y1, x2, y2]` bounding boxes in original document coordinates, visualisations, and a standardised DocuTrust evidence JSON response for **Member 4 (Evidence Fusion & Local LLM Explanation)** and **Member 5 (Application Backend)**.

---

## Repository Structure

```text
DocuTrust_Visual_Forensics/
├── checkpoints/                 # Trained SegFormer-B0 checkpoint (segformer_best.pth)
├── preprocessing/               # Image validation, PDF rejection, RGB 512x512 ImageNet normalisation
├── inference/                   # Checkpoint loader, model adapters, runtime device selection, pipeline
├── localisation/                # 8-connected components, [x1, y1, x2, y2] bbox mapping, region confidence
├── visualisation/               # Probability heatmap and original-image overlay generation
├── integration/
│   ├── evidence_adapter.py      # Shared DocuTrust evidence JSON contract adapter
│   └── artifact_manager.py      # Collision-safe artifact storage & portable references
├── model_registry/              # Model metadata, SHA-256 checksum, preprocessing config
├── evaluation/                  # Evaluation metrics and experiment configuration
├── robustness/                  # Synthetic degradation helpers (blur, JPEG, resize, noise)
├── documentation/               # Integration contract, model card, evaluation report, handover
├── tests/                       # Unit & integration test suite
├── scripts/                     # Verification and local test runners
├── visual_forensics.py          # Public entry points: analyze(), analyze_for_evidence()
└── requirements.txt             # Pinned tested runtime dependencies
```

---

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

- **Device selection:** Automatically selects `cuda` → `mps` (Apple Silicon) → `cpu`.
- **Hugging Face config:** First run fetches `nvidia/mit-b0` `config.json` and caches it locally; subsequent runs work offline via `local_files_only=True` fallback.

---

## Quick Usage

### 1. Standardised Evidence Contract (Recommended for Member 4 & Member 5)

```python
from visual_forensics import analyze_for_evidence

evidence = analyze_for_evidence(
    "path/to/document.png",
    document_id="doc_001",
    page=1,
    output_dir="outputs/doc_001",
)
```

### 2. Full Visual Forensics Output (Preserves Original API)

```python
from visual_forensics import analyze

result = analyze("path/to/document.png")
print(result["assessment"], result["localisation"]["number_of_regions"])
```

### 3. Multi-Page PDF Analysis (`analyze_pdf`)

Multi-page PDFs are supported via `pdf_processing/` (using PyMuPDF `pymupdf==1.28.2`) as a sequential rendering and orchestration layer around the unchanged `512 × 512` SegFormer-B0 pipeline:

```python
from visual_forensics import analyze_pdf

result = analyze_pdf(
    pdf_path="document.pdf",
    document_id="doc_001",
    dpi=200,
    output_dir="outputs/doc_001",
)
```

- **Sequential rendering & security limits (`PDFRenderConfig`):** Default `200` DPI (max `600`), max file size `50.0` MB, max `50` pages, max page dimensions `8000 × 8000` px, max total pixels `120,000,000`, and `60.0s` timeout. Rejects encrypted, empty, or corrupted PDFs safely (validates `%PDF-` magic header, not extension alone).
- **Partial failure handling:** If an individual page fails to render or infer, remaining pages continue processing and the response returns `status: "partial_success"` with per-page `errors[]` (failed pages are never treated as genuine).
- **Coordinates & artifacts:** `bbox` is `[x1, y1, x2, y2]` in original rendered page pixels (`bbox_pdf_points` is also provided at `72 / dpi` scale). Artifacts use page-aware names such as `doc_001_page_001_overlay.png`.
- Note: Passing a `.pdf` directly to `analyze()` still raises `ValueError` explicitly; use `analyze_pdf()` for PDFs.

---

## Tested Environment & Dependencies

- **Python:** `3.15.3` (Apple Silicon `arm64`, macOS)
- **Pinned runtime dependencies (`requirements.txt`):** `torch==2.16.0`, `torchvision==0.29.2`, `transformers==4.57.6`, `segmentation-models-pytorch==0.6.0`, `numpy==2.5.5`, `Pillow==13.0.0`, `opencv-python-headless==5.1.0.95`, `pymupdf==1.28.2`

---

## Running Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

---

## Important Limitations

- **Research prototype only:** SegFormer-B0 achieved global test Dice `0.31515` and falsely flagged `57.85%` (`1,153 / 1,993`) of genuine documents in document-level evaluation (`58.71%` in original aggregate).
- **Not proof of forgery or authenticity:** `confidence` values are uncalibrated region-level predicted probabilities. No detected regions (`findings: []`, `assessment: "inconclusive"`) does **not** prove a document is genuine.
- See [`documentation/model_card.md`](documentation/model_card.md), [`documentation/evaluation_report.md`](documentation/evaluation_report.md), and [`documentation/MEMBER_1_HANDOVER.md`](documentation/MEMBER_1_HANDOVER.md) for full integration details.
