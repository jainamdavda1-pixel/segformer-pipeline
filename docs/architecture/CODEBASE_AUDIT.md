# DocuTrust Codebase Audit

## 1. Current Repository Structure & Member Contributions

| Member | Present in Repo? | Files / Directories | Role |
|---|---|---|---|
| **Visual Forensics** | **Yes** | `checkpoints/segformer_best.pth`, `preprocessing/`, `inference/`, `localisation/`, `visualisation/`, `integration/`, `pdf_processing/`, `evaluation/`, `robustness/`, `model_registry/`, `visual_forensics.py`, `documentation/`, `scripts/`, `tests/` | SegFormer-B0 (`nvidia/mit-b0`) tampering segmentation, localisation, PDF rendering, evidence adapter |
| **OCR & Textual Forensics** | **Yes** | `text_forensics.py`, `test_helpers.py`, `run_samples.py`, `make_pdfs.py`, `samples/` | PaddleOCR text extraction & layout/value-mismatch heuristics |
| **Metadata & Structural Forensics** | **No (Missing)** | Referenced in `main.py` (`from member3 import analyse_document`), not present in repo | Metadata, PDF structure, signature checks |
| **Evidence Fusion & Local LLM Explanation** | **Yes (Read-Only Reference)** | `schemas.py`, `fusion.py`, `llm.py`, `report.py`, `main.py` | Rule-based evidence ledger, verdict fusion, local Ollama LLM explanation, Markdown report |
| **Application Backend, Frontend & PostgreSQL** | **No (Missing)** | No `backend/`, `frontend/`, or SQLAlchemy/Alembic code present | FastAPI backend, React frontend, PostgreSQL persistence |

## 2. Duplicate, Obsolete & Generated Files Identified
- `README 2.md`, `requirements 2.txt` (Textual Forensics merged duplicates)
- `README_INTEGRATION.md` (superseded by `README.md` + `docs/`)
- `text_forensics_backup.py`, `run_tesseract.py` (obsolete/backup Textual Forensics scripts)
- `.DS_Store`, `inference/.DS_Store`, `__pycache__/`

## 3. Existing Integration Contracts & Schema Mismatches
Canonical reference: `schemas.py` (`MODULE_SCHEMA`, `FINDING_SCHEMA`, `LLM_SCHEMA`) and `fusion.py`.

| Module | Issue Found | Canonical Requirement (`schemas.py`) | Planned Fix |
|---|---|---|---|
| **Visual Forensics (`visual_forensics`)** | Returns `status: "error"` and `"partial_success"` | `status` enum: `["success", "partial", "failed", "unsupported"]` | Map failure → `"failed"`, partial → `"partial"`, unsupported format/PDF-in-image-API → `"unsupported"` |
| **Visual Forensics (`visual_forensics`)** | `evidence_id` uses `VIS-P01-001` | `evidence_id` regex: `^[A-Z]{2,5}-[0-9]{3}$` | Use `VIS-001`, `VIS-002`, ... sequentially across all pages of a document (page is carried in `page: int`) |
| **Visual Forensics (`visual_forensics`)** | `confidence` can be `None` if missing | `confidence` required `number` in `[0, 1]` | Always emit float in `[0.0, 1.0]` |
| **Textual Forensics (`text_forensics`)** | Returns `status: "error"` and `"partial_success"` | `status` enum: `["success", "partial", "failed", "unsupported"]` | Map `FILE_NOT_FOUND` / `LIMIT_EXCEEDED` / init/doc failure → `"failed"`, `UNSUPPORTED_FILE` → `"unsupported"`, partial → `"partial"` |
| **Evidence Fusion (`main.py`)** | Imports `dummy_data.py` & `member3.py` (both missing) | Reference only (do not modify Evidence Fusion) | Document missing external files; keep Evidence Fusion untouched |

## 4. Baseline Test Results (Before Refactoring)
- **Visual Forensics (`tests/test_visual_forensics_integration.py` + `tests/test_pdf_processing.py`)**: **16/16 Passed** (`unittest`).
- **Textual Forensics (`test_helpers.py`)**: **10/10 Passed** (`unittest` with `FakeOCR`; `paddleocr`/`paddlepaddle` not installed on Python 3.15).
- **Evidence Fusion (`fusion.py`, `llm.py`)**: `jsonschema` and `openai` missing from `.venv` at audit time (installed during setup for contract & fusion verification).

## 5. Proposed Changes
1. **Do NOT modify Evidence Fusion** (`schemas.py`, `fusion.py`, `llm.py`, `report.py`, `main.py`).
2. Add `shared/contracts/validator.py` (and `shared/` enums/schemas) to validate Visual and Textual Forensics outputs against `schemas.MODULE_SCHEMA` and `schemas.FINDING_SCHEMA` before passing to Evidence Fusion.
3. Update Visual Forensics (`integration/evidence_adapter.py`, `pdf_processing/pdf_analyzer.py`) to emit `status` in `{"success", "partial", "failed", "unsupported"}` and `evidence_id` matching `^[A-Z]{2,5}-[0-9]{3}$`.
4. Update Textual Forensics (`text_forensics.py` + modular package `modules/textual_forensics/` with backward-compatible `text_forensics.py` wrapper) to emit `status` in `{"success", "partial", "failed", "unsupported"}`.
5. Organise target monorepo structure (`shared/`, `modules/`, `backend/`, `frontend/`, `storage/`, `tests/`, `docs/`, `deployment/`, `pyproject.toml`, `.env.example`, `.gitignore`) while preserving all existing imports and checkpoints.
6. Remove confirmed duplicates/backups (`README 2.md`, `requirements 2.txt`, `text_forensics_backup.py`, `run_tesseract.py`, `.DS_Store`, `__pycache__`).
