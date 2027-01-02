# DocuTrust System Architecture

## Overview
DocuTrust combines three independent forensic signal modules with a rule-based Evidence Fusion & Local LLM Explanation layer (Evidence Fusion, read-only reference) and a planned FastAPI + React + PostgreSQL application layer (Application Backend).

```text
Document (Image / Multi-page PDF)
  ├── Visual Forensics: Visual Forensics (modules/visual_forensics) ──────┐
  ├── Textual Forensics: Textual Forensics (modules/textual_forensics) ────┼──► shared/contracts/validator.py
  └── Metadata Forensics: Metadata Forensics (Missing from repo) ───────────┘              │
                                                                                 ▼
                                                     Evidence Fusion: Evidence Fusion & LLM (fusion.py, llm.py, report.py)
                                                                                 │
                                                                                 ▼
                                                     Application Backend: FastAPI + PostgreSQL + React (Planned)
```

## Module Boundaries
- **Completed & Tested:** Visual Forensics (`visual_forensics`), Textual Forensics (`text_forensics` with `FakeOCR` + layout rules), `shared/contracts/validator.py`, Evidence Fusion (`schemas.py`, `fusion.py`, `llm.py`, `report.py` — untouched).
- **Missing / Planned:** Metadata Forensics (`metadata_forensics` — `member3.py` absent), Application Backend (`backend/`, `frontend/`, PostgreSQL/Alembic).
