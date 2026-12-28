# Member 1 Handover — Visual Forensics & Tampering Localisation

## 1. What Was Already Implemented
- Trained `SegFormer-B0` (`nvidia/mit-b0`, 2 classes, epoch 10, `best_val_dice = 0.366355`) at `checkpoints/segformer_best.pth`.
- Core modules: `preprocessing/preprocessing.py`, `inference/checkpoint_loader.py`, `inference/adapters/model_adapters.py`, `inference/runtime.py`, `inference/visual_forensics.py`, `localisation/localisation.py`, `visualisation/visualisation.py`, `model_registry/model_registry.py`.
- Public `visual_forensics.analyze()` entry point and `create_backend_response()`.

## 2. What Was Modified
- **`inference/checkpoint_loader.py`**: Added `_remap_segformer_state_dict()` to map `transformers >= 5` checkpoint keys (`segformer.stages.*`, `decode_head.linear_projections.*`) to `transformers 4.x` keys while preserving `strict=True`, plus `local_files_only=True` offline config fallback.
- **`localisation/localisation.py`**: Added `[x1, y1, x2, y2]` (`bbox_xyxy`) clamped to original document dimensions and per-region `confidence` (`mean_probability`, `max_probability`) from `probability_map`.
- **`preprocessing/preprocessing.py`**: Added explicit rejection of `.pdf` files with instructions to render pages to images first.
- **`inference/visual_forensics.py` & `visual_forensics.py`**: Added `document_id`, `page`, `output_dir`, `generate_artifacts`, `artifact_format`, `include_evidence`, model-specific limitations, and `analyze_for_evidence()`.
- **`model_registry/model_registry.json` & `requirements.txt`**: Added checkpoint SHA-256 (`6b826ed48a75e89638c1fa982a8f7d58861dbbd1f0a3db0c445df30aa18a06db`), encoder/preprocessing metadata, and pinned tested package versions.

## 3. New Files Added
- `integration/__init__.py`
- `integration/evidence_adapter.py`
- `integration/artifact_manager.py`
- `tests/__init__.py` and `tests/test_visual_forensics_integration.py`
- `README.md`, `documentation/model_card.md`, `documentation/evaluation_report.md`, `documentation/MEMBER_1_HANDOVER.md`

## 4. How Member 4 (Evidence Fusion) Should Consume the Output
Call `analyze_for_evidence(...)` or `integration.evidence_adapter.to_evidence_response(...)`. Consume `findings[]`:
- Each finding has `evidence_id` (`VIS-P01-001`, `VIS-P01-002`, `VIS-P02-001`, or `VIS-<session_id>-P01-001` when `session_id` is passed), `type` (`suspicious_visual_region`), `page`, `bbox` (`[x1, y1, x2, y2]` in original image pixels), `confidence` (uncalibrated region-level mean probability), `source` (`segformer_b0`), and `limitations`.
- When `findings` is `[]` and `assessment` is `"inconclusive"`, do **not** treat it as proof of authenticity.
- When `status` is `"error"`, inspect `errors[]` and treat visual evidence as unavailable.

## 5. How Member 5 (Backend / FastAPI) Should Invoke the Module
For single images or multi-page PDFs (rendered per page by the backend before calling `visual_forensics`):
```python
from fastapi import FastAPI, UploadFile
from pathlib import Path
import tempfile
from visual_forensics import analyze_for_evidence

app = FastAPI()

@app.post("/analyze/visual")
async def analyze_visual(files: list[UploadFile], document_id: str = "doc_001", session_id: str | None = None):
    # Render PDFs to PNG/JPEG per page before calling visual_forensics
    all_findings, all_errors, page_artifacts = [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        for page_num, file in enumerate(files, start=1):
            img_path = Path(tmp) / f"page_{page_num}_{file.filename}"
            img_path.write_bytes(await file.read())
            res = analyze_for_evidence(
                str(img_path),
                document_id=document_id,
                page=page_num,
                session_id=session_id,
                output_dir=f"artifacts/{document_id}",
            )
            all_findings.extend(res["findings"])
            all_errors.extend(res["errors"])
            if "artifacts" in res:
                page_artifacts.append({"page": page_num, **res["artifacts"]})
    return {
        "module": "visual_forensics",
        "status": "error" if (all_errors and not all_findings) else "success",
        "document_id": document_id,
        "findings": all_findings,
        "errors": all_errors,
        "artifacts": page_artifacts,
    }
```

## 6. Example Evidence JSON Response
```json
{
  "module": "visual_forensics",
  "status": "success",
  "document_id": "doc_001",
  "module_version": "1.0.0",
  "model": {
    "name": "SegFormer-B0",
    "version": "segformer_b0_epoch10",
    "is_trained_model": true,
    "threshold": 0.5,
    "device": "mps"
  },
  "assessment": "suspicious_regions_detected",
  "findings": [
    {
      "evidence_id": "VIS-P01-001",
      "type": "suspicious_visual_region",
      "description": "A suspicious visual region was detected by pixel-level tampering segmentation.",
      "page": 1,
      "bbox": [128, 512, 384, 1024],
      "confidence": 0.85,
      "source": "segformer_b0",
      "limitations": "Visual prediction alone does not establish forgery; confidence reflects uncalibrated region-level model probability.",
      "max_probability": 0.85,
      "area_percentage": 6.25
    }
  ],
  "errors": []
}
```

## 7. Test Results
- `compileall` syntax check: **Passed**.
- `unittest` (`tests/test_visual_forensics_integration.py`, 10 tests): **10/10 Passed** on CPU (including real `SegFormer-B0` inference, checkpoint SHA-256 verification, preprocessing, `[x1, y1, x2, y2]` bbox conversion, mock multi-finding & empty-finding evidence JSON, error handling, PDF rejection, and artifact saving).
- `scripts/run_local_tests.py`: **15/15 Passed** on Apple Silicon `mps` and `cpu`.
- CUDA GPU: Not tested on this Apple Silicon MacBook (MPS and CPU tested).

## 8. Remaining Limitations & Pending Integration Items
- Held-out test Dice is `0.31515` and genuine-document FPR is `57.85%` (`1,153/1,993`), so outputs are advisory triage signals only.
- `unet_final_snapshot.pth` is not bundled in `checkpoints/`; U-Net remains a comparison baseline only.
- Member 5 must render multi-page PDFs into per-page images before calling `analyze_for_evidence()`.
