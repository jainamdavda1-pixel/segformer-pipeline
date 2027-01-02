# Backend Design (Planned – Not Yet Implemented)

Application Backend's FastAPI backend is **not yet implemented** in this repository (`backend/README.md` documents the prepared boundary).

## Planned Responsibilities
1. **API Routes (`backend/app/api/v1/`):** Upload, job status, verification results, report retrieval. Route handlers must delegate to `services/` and never run ML inference directly.
2. **Services (`backend/app/services/`):**
   - `document_service.py`: file validation, SHA-256 hashing, `storage/uploads/` persistence.
   - `orchestration_service.py`: invoke Visual Forensics (`analyze_pdf` / `analyze_for_evidence`), Textual Forensics (`text_forensics.analyze_document`), and Metadata Forensics; validate each via `shared.contracts.validator.validate_module_output()`; pass validated list to `report.analyse(document_id, module_outputs)`.
