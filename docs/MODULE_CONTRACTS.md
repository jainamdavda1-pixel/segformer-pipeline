# Module Contracts (Canonical Reference: `schemas.py`)

All forensic modules (`visual_forensics`, `text_forensics`, `metadata_forensics`) must conform to `MODULE_SCHEMA` and `FINDING_SCHEMA` in `schemas.py` and pass `shared.contracts.validator.validate_module_output()`.

## Accepted Enumerations
- `module`: `"visual_forensics" | "text_forensics" | "metadata_forensics"`
- `status`: `"success" | "partial" | "failed" | "unsupported"`
- `evidence_id`: `^[A-Z]{2,5}-[0-9]{3}$` (e.g., `VIS-001`, `TXT-001`, `META-001`), unique per document across all pages.
- `type`: `^[a-z_]{3,50}$` (e.g., `tampered_region`, `inconsistent_repeated_value`, `alignment_anomaly`).
- `confidence`: `number` in `[0.0, 1.0]`.
- `severity`: `"info" | "low" | "medium" | "high"`.
- `page`: `integer >= 1` (or `null` for whole-file metadata).
- `bbox`: `[x1, y1, x2, y2]` in original/rendered page pixels (or `null`).

## Example Valid Module Response
```json
{
  "module": "visual_forensics",
  "status": "success",
  "document_id": "doc_001",
  "module_version": "1.0.0",
  "findings": [
    {
      "evidence_id": "VIS-001",
      "type": "tampered_region",
      "description": "An image model flagged a region that looks visually different.",
      "page": 1,
      "bbox": [128, 512, 384, 1024],
      "confidence": 0.85,
      "severity": "high",
      "source": "segformer_b0",
      "limitations": "Visual prediction alone does not establish forgery; confidence reflects uncalibrated region-level model probability."
    }
  ],
  "errors": []
}
```
