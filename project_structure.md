# DocuTrust – Project Structure & Migration Report

**Task:** Reorganise DocuTrust repository toward a modular monorepo structure **without modifying any source code, configuration, imports, or ML artefacts**.

---

## 1. Original Repository Structure (Summary)
- **Root Python modules:** `visual_forensics.py`, `text_forensics.py`, `docutrust_meta.py`, `schemas.py`, `fusion.py`, `llm.py`, `report.py`, `main.py`, `make_pdfs.py`, `run_samples.py`, `test_helpers.py`
- **Root directories:** `checkpoints/`, `preprocessing/`, `inference/`, `localisation/`, `visualisation/`, `integration/`, `pdf_processing/`, `model_registry/`, `evaluation/`, `robustness/`, `financial_forensics/`, `modules/`, `shared/`, `backend/` (`app/`, `tests/`), `frontend/` (`src/`, `public/`), `storage/` (`uploads/`, `artifacts/`, `reports/`), `samples/`, `scripts/`, `tests/`, `docs/`, `documentation/`
- **Config & manifests:** `.gitignore`, `.env.example`, `pyproject.toml`, `requirements.txt`, `README.md`, `README_INTEGRATION.md`

---

## 2. New Repository Structure

```text
DocuTrust_Visual_Forensics/
├── frontend/                  # Existing React + Vite + TS app (untouched) + public/, src/hooks/, src/assets/
├── backend/
│   ├── app/                   # Existing FastAPI backend (untouched)
│   ├── tests/                 # Existing FastAPI tests (untouched)
│   └── src/docutrust/         # Target monorepo backend skeleton (api, core, orchestration, modules/*, database, storage, shared)
├── ml/                        # Target ML skeleton (training, evaluation, inference, preprocessing, datasets, experiments)
├── artifacts/                 # Target artefacts skeleton (checkpoints, predictions, visualisations, evaluation_results)
├── docs/
│   ├── architecture/          # System & backend/DB design docs
│   ├── research/              # Evaluation protocol, report, reproducibility record, verification report
│   ├── api/                   # Module contracts & backend integration contract JSON
│   ├── modules/               # Per-module docs, model card, handover
│   └── setup/                 # Deployment, integration, testing & setup guides
├── scripts/                   # Verification & local bridge scripts
├── sample_documents/          # Target sample skeleton (genuine/, tampered/)
├── tests/                     # Existing unit/integration tests + unit/, integration/, fixtures/
├── checkpoints/, preprocessing/, inference/, localisation/, visualisation/,
│   integration/, pdf_processing/, model_registry/, evaluation/, robustness/,
│   financial_forensics/, modules/, shared/, samples/, storage/  # Preserved in place for import compatibility
├── .gitignore
├── README.md
└── project_structure.md
```

---

## 3. Files Moved (19 Documentation Files — Byte-for-Byte Identical)

| Original Path | New Path |
|---|---|
| `docs/CODEBASE_AUDIT.md` | `docs/architecture/CODEBASE_AUDIT.md` |
| `docs/ARCHITECTURE.md` | `docs/architecture/ARCHITECTURE.md` |
| `docs/BACKEND_DESIGN.md` | `docs/architecture/BACKEND_DESIGN.md` |
| `docs/DATABASE_DESIGN.md` | `docs/architecture/DATABASE_DESIGN.md` |
| `docs/MODULE_CONTRACTS.md` | `docs/api/MODULE_CONTRACTS.md` |
| `documentation/backend_integration_contract.json` | `docs/api/backend_integration_contract.json` |
| `docs/VISUAL_FORENSICS.md` | `docs/modules/VISUAL_FORENSICS.md` |
| `docs/TEXTUAL_FORENSICS.md` | `docs/modules/TEXTUAL_FORENSICS.md` |
| `docs/METADATA_FORENSICS.md` | `docs/modules/METADATA_FORENSICS.md` |
| `documentation/VISUAL_FORENSICS_HANDOVER.md` | `docs/modules/VISUAL_FORENSICS_HANDOVER.md` |
| `documentation/model_card.md` | `docs/modules/model_card.md` |
| `docs/DEPLOYMENT_GUIDE.md` | `docs/setup/DEPLOYMENT_GUIDE.md` |
| `docs/INTEGRATION_GUIDE.md` | `docs/setup/INTEGRATION_GUIDE.md` |
| `docs/TESTING_GUIDE.md` | `docs/setup/TESTING_GUIDE.md` |
| `README_INTEGRATION.md` | `docs/setup/README_INTEGRATION.md` |
| `documentation/evaluation_protocol.md` | `docs/research/evaluation_protocol.md` |
| `documentation/evaluation_report.md` | `docs/research/evaluation_report.md` |
| `documentation/experiment_reproducibility_record.json` | `docs/research/experiment_reproducibility_record.json` |
| `documentation/SEGFORMER_PIPELINE_VERIFICATION_REPORT.md` | `docs/research/SEGFORMER_PIPELINE_VERIFICATION_REPORT.md` |

---

## 4. Files Intentionally Left in Original Locations
All source code, tests, checkpoints, configuration files, and sample fixtures were left in place because moving them without updating import statements or relative paths would break runtime execution:
- `frontend/src/**`, `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/index.html`
- `backend/app/**`, `backend/tests/**`, `backend/requirements.txt`, `backend/README.md`
- Root Python modules (`visual_forensics.py`, `text_forensics.py`, `docutrust_meta.py`, `schemas.py`, `fusion.py`, `llm.py`, `report.py`, `main.py`, `make_pdfs.py`, `run_samples.py`, `test_helpers.py`)
- ML & forensic packages (`checkpoints/`, `preprocessing/`, `inference/`, `localisation/`, `visualisation/`, `integration/`, `pdf_processing/`, `model_registry/`, `evaluation/`, `robustness/`, `financial_forensics/`, `shared/`, `modules/`)
- `scripts/`, `tests/*.py`, `samples/`, `storage/`
- `.gitignore`, `.env.example`, `pyproject.toml`, `requirements.txt`, `README.md`

---

## 5. Files That Could Not Safely Be Moved (`requires_future_code_migration`)
The following directories/files require coordinated Python `import` / `sys.path` / config path updates in a separate future migration task before they can be relocated into `backend/src/docutrust/`, `ml/`, `artifacts/`, `sample_documents/`, and `tests/{unit,integration,fixtures}/`:
- `visual_forensics.py`, `preprocessing/`, `inference/`, `localisation/`, `visualisation/`, `integration/`, `pdf_processing/`, `model_registry/` → target `backend/src/docutrust/modules/visual_forensics/` & `ml/` (referenced by `visual_forensics`, `inference.runtime`, `model_registry/model_registry.json`)
- `text_forensics.py`, `financial_forensics/`, `docutrust_meta.py` → target `backend/src/docutrust/modules/{textual,financial,metadata}_forensics/`
- `schemas.py`, `fusion.py`, `llm.py`, `report.py`, `main.py` → target `backend/src/docutrust/modules/{evidence_fusion,llm_explanation,reporting}/` & `shared/`
- `backend/app/**` → target `backend/src/docutrust/` (currently imported as `backend.app.*`)
- `checkpoints/segformer_best.pth` → target `artifacts/checkpoints/` (referenced by `model_registry/model_registry.json` and `backend/app/core/config.py`)
- `evaluation/`, `robustness/` → target `ml/evaluation/`, `ml/experiments/`
- `samples/` → target `sample_documents/` (referenced by `backend/tests/test_backend_api.py` and `tests/test_metadata_forensics.py`)
- `tests/*.py`, `test_helpers.py`, `backend/tests/*.py` → target `tests/{unit,integration}/` and `backend/tests/`

---

## 6. Existing Duplicate or Ambiguous Files
- `financial_forensics/README.md` (module-level README retained inside `financial_forensics/`)
- `backend/README.md` (backend-specific README retained inside `backend/`)
- `modules/*/__init__.py` (re-export shims at `modules/` alongside root modules)
- `model_registry/model_registry.json` line 40 references `documentation/experiment_reproducibility_record.json` in a provenance string (left unmodified per no-code/config-edit rule).

---

## 7. Files Requiring Import-Path Updates in a Future Task
- `backend/app/**/*.py` (`from backend.app...`, `from visual_forensics...`, `from text_forensics...`, `from docutrust_meta...`, `from financial_forensics...`, `from report...`, `from shared...`)
- `inference/runtime.py`, `model_registry/model_registry.json` (`checkpoints/segformer_best.pth`)
- `fusion.py`, `llm.py`, `report.py`, `shared/enums/contracts.py`, `shared/contracts/validator.py` (`from schemas import ...`)
- `tests/*.py`, `backend/tests/*.py`, `scripts/*.py`

---

## 8. Content Preservation Verification
- **Original file count (before):** `617` files
- **New file count (after, including `project_structure.md`):** `618` files (`617` original files + `1` new `project_structure.md`)
- **Deleted files:** `0`
- **Modified source/config/checkpoint files:** `0`
- **SHA-256 verification:** All `19` relocated files and all `598` unmoved files matched their pre-relocation SHA-256 hashes 100%.
