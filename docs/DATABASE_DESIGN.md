# Database Design (Planned – PostgreSQL + SQLAlchemy + Alembic)

PostgreSQL persistence is **planned and not yet implemented**. Forensic modules (`modules/*`) remain completely decoupled from database dependencies.

## Planned Tables
- `documents`: `id`, `document_id`, `filename`, `sha256`, `mime_type`, `storage_path`, `created_at`
- `processing_jobs`: `id`, `document_id`, `status`, `started_at`, `finished_at`
- `module_findings`: `id`, `job_id`, `module`, `status`, `module_version`, `raw_json`
- `evidence_records`: `id`, `job_id`, `evidence_id`, `module`, `type`, `page`, `bbox`, `confidence`, `severity`
- `verification_results`: `id`, `job_id`, `outcome`, `reason`, `total_score`, `explanation_path`
- `report_metadata`: `id`, `job_id`, `storage_path`, `sha256`, `created_at`
- `audit_records` & `model_versions`: model/dataset provenance and request audit trail

Large binary artifacts (heatmaps, overlays, `.npy` probability maps) are stored in `storage/artifacts/`, with only paths and SHA-256 checksums recorded in PostgreSQL.
