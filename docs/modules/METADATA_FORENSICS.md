# Metadata and Structural Forensics Module

- **Current Status:** **Missing from repository** (`main.py` references `from member3 import analyse_document`, which is not present).
- **Expected Contract (`schemas.py`):** Must return `module: "metadata_forensics"`, `status` in `{"success", "partial", "failed", "unsupported"}`, `findings[]` with `META-001`..`META-999` IDs, `type` in `{"signature_status", "mod_before_creation", "mod_date_much_later", "editor_producer", "metadata_missing", "incremental_update", ...}`, `confidence` in `[0, 1]`, and `errors[]`.
- **Integration Note:** Until Metadata Forensics is added, Evidence Fusion (`fusion.py`) records `metadata_forensics: "missing"` and conservatively prevents a `likely_genuine` outcome.
