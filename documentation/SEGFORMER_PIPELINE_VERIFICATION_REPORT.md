# SegFormer-B0 Pipeline Verification Report

**Verdict:** **PASS**
- **Visualisation:** PASS
- **Localisation:** PASS
- **Public API (`visual_forensics.analyze`):** PASS

> [!IMPORTANT]
> **Execution vs. Model Accuracy:** A **PASS** verdict confirms that the actual trained `SegFormer-B0` checkpoint loads and executes end-to-end through the public pipeline, producing valid masks, probability maps, bounding boxes, and visualisations. It does **not** imply production-level forensic accuracy (see Section 10).

---

## 1. Project Structure Inspected

| Component | Path | Role |
|---|---|---|
| Trained SegFormer checkpoint | `checkpoints/segformer_best.pth` | Epoch 10 weights (`model_state_dict`, 208 tensors) |
| Model registry | `model_registry/model_registry.json`, `model_registry/model_registry.py` | Configures `segformer` (`active`, default) and `unet` (`comparison_only`) |
| Checkpoint loader | `inference/checkpoint_loader.py` | `build_segformer()`, `_remap_segformer_state_dict()`, `load_trained_model()` |
| Model adapter | `inference/adapters/model_adapters.py` | `SegmentationPredictor`, `predict_segformer_probability()` |
| Runtime & device selection | `inference/runtime.py` | `select_device()` (`cuda` → `mps` → `cpu`), `load_default_predictor()` |
| Preprocessing | `preprocessing/preprocessing.py` | `validate_document_image()`, `preprocess_document_image()` |
| Main public API | `visual_forensics.py`, `inference/visual_forensics.py` | `analyze()` → `analyze_document()` |
| Localisation | `localisation/localisation.py` | `localise_suspicious_regions()` (8-connected components + region confidence) |
| Visualisation | `visualisation/visualisation.py` | `generate_probability_heatmap()`, `generate_heatmap_overlay()` |
| Response & backend formatter | `inference/response_formatter.py` | `create_backend_response()` |
| Verification scripts | `scripts/verify_trained_integration.py`, `scripts/verify_segformer_pipeline.py` | End-to-end smoke & verification scripts |

---

## 2. Checkpoint Details & Loading Result

- **Path:** `checkpoints/segformer_best.pth` (42.77 MB, exists and readable)
- **Architecture:** `SegformerForSemanticSegmentation` (`nvidia/mit-b0`), `num_labels=2` (`0: non_tampered`, `1: tampered`)
- **Checkpoint keys:** `epoch`, `model_state_dict` (208 entries), `optimizer_state_dict`, `scaler_state_dict`, `best_val_dice`, `epochs_without_improvement`, `history`
- **Training metadata:** `epoch = 10`, `best_val_dice = 0.3663550664737962`
- **Loading mode:** `strict=True`, `weights_only=True`, `model.eval()` (`eval_mode: true`)
- **Result:** Loaded cleanly without missing or unexpected keys after `transformers >= 5` → `transformers 4.x` key remapping.

---

## 3. Device Used

- **Hardware:** Apple Silicon (`arm64`) macOS
- **Selected device:** `mps` (Metal Performance Shaders) via `select_device()`
- **CPU fallback:** Verified separately (`device="cpu"`), with `max_abs_diff_vs_cpu = 4e-06` on `(512, 512)` probability maps.

---

## 4. Preprocessing Verification

Verified in `preprocessing/preprocessing.py`:
- **Format & mode:** Converts input to `RGB` via `PIL.Image.convert("RGB")`.
- **Resize:** `512 × 512` using `cv2.INTER_LINEAR` (bilinear interpolation).
- **Normalisation:** `pixel / 255.0`, followed once by ImageNet mean `[0.485, 0.456, 0.406]` and std `[0.229, 0.224, 0.225]`.
- **Tensor shape:** Transposed to `(3, 512, 512)` `float32`, unsqueezed to `[1, 3, 512, 512]` in `_prepare_input()`.
- **Observed range on `sample_document.png`:** `[-1.587, 2.64]` (single normalisation confirmed).

---

## 5. Actual Test Documents Used

> [!NOTE]
> **Workspace sample inventory:** `sample_inputs/sample_document.png`, `robustness/original.png`, and `sample_outputs/original_document.png` are identical (`1200×1600` RGB, `sha256=06fe54584488`). No separate ground-truth-labeled genuine, tampered, or cross-category documents exist in the workspace; accordingly, no external or fabricated documents were invented. Verification was executed on 3 distinct available workspace documents:

1. `sample_inputs/sample_document.png` (`1200×1600` RGB PNG)
2. `robustness/sample_tests/blur_5.png` (`1200×1600` RGB PNG, Gaussian blur k=5)
3. `robustness/sample_tests/jpeg_40.png` (`1200×1600` RGB PNG, JPEG quality=40)

---

## 6. Results Generated for Each Document

| Document | Device | Inference Time | Assessment | Regions | Suspicious Pixels (512×512) | Prob Range |
|---|---|---:|---|---|---:|---|
| `sample_inputs/sample_document.png` | `mps` | 1.4942 s | `suspicious_regions_detected` | 3 | 1,217 (0.4642%) | `[4.4e-05, 0.99018]` |
| `robustness/sample_tests/blur_5.png` | `mps` | 0.5322 s | `suspicious_regions_detected` | 5 | 666 (0.2541%) | `[5.8e-05, 0.970758]` |
| `robustness/sample_tests/jpeg_40.png` | `mps` | 0.5042 s | `suspicious_regions_detected` | 3 | 1,261 (0.4810%) | `[7.7e-05, 0.99093]` |

All 3 documents produced `(512, 512)` probability maps and `(512, 512)` binary masks (`{0, 1}` only), finite probabilities in `[0, 1]`, valid in-bounds bounding boxes, and per-region `confidence` (`mean_probability`, `max_probability`).

### Empty-Mask & Error-Handling Checks
- **Empty-mask check (`analyze(..., threshold=1.0)` & `localise_suspicious_regions(zeros)`):** `number_of_regions = 0`, `assessment = "inconclusive"` (never labeled `genuine`), warnings and limitations preserved.
- **Missing file / 0-byte empty file / corrupted bytes / `.txt` unsupported extension:** All failed gracefully with `ValueError` and descriptive error messages.
- **Grayscale (`L`, `300×400`) & RGBA (`300×400`):** Both converted to RGB and completed inference cleanly (`(512, 512)` output).

---

## 7. Pipeline Stage-by-Stage Pass/Fail Table

| Pipeline Stage | Expected Result | Status |
|---|---|---|
| Image loading | Original `1200×1600` RGB image loaded | **PASS** |
| Input validation | Valid documents accepted; invalid/corrupt rejected with `ValueError` | **PASS** |
| Preprocessing | Single ImageNet normalisation, `(3, 512, 512)` `float32` → `[1, 3, 512, 512]` | **PASS** |
| Model loading | `checkpoints/segformer_best.pth` loaded (`strict=True`, `eval()`) | **PASS** |
| Model inference | Two-class logits generated on `mps` (and `cpu`) | **PASS** |
| Probability conversion | Bilinear resize to `512×512`, `softmax(dim=1)[:, 1]` in `[0, 1]` | **PASS** |
| Thresholding | Binary mask (`{0, 1}`) at `threshold=0.5` | **PASS** |
| Localisation | Connected components, bounding boxes, areas, region confidence | **PASS** |
| Visualisation | JET heatmap, alpha overlay, and bounding-box region image generated | **PASS** |
| Response formatting | `analyze()` & `create_backend_response()` structured dicts returned | **PASS** |

---

## 8. Output File Locations

All verification artifacts are saved under `sample_outputs/pipeline_verification/`:
- `sample_outputs/pipeline_verification/verification_summary.json`
- `sample_outputs/pipeline_verification/sample_document/` (`original_document.png`, `probability_heatmap.png`, `binary_mask.png`, `overlay.png`, `suspicious_regions.png`, `metadata.json`)
- `sample_outputs/pipeline_verification/blur_5/` (same 6 files)
- `sample_outputs/pipeline_verification/jpeg_40/` (same 6 files)

---

## 9. Errors Encountered and Fixes Applied

1. **`transformers` key naming mismatch (`stages` vs `encoder`)**: `checkpoints/segformer_best.pth` used `transformers >= 5` key names while `transformers 4.57.6` expected `4.x` names. Fixed in `inference/checkpoint_loader.py` via `_remap_segformer_state_dict()`, preserving `strict=True`.
2. **Offline Hugging Face `config.json` lookup**: Added `local_files_only=True` fallback in `build_segformer()` after caching `nvidia/mit-b0`.
3. **Region-level confidence & 512×512 probability map exposure**: Added optional `probability_map` parameter to `localise_suspicious_regions()` for `mean_probability`/`max_probability` and exposed `probability_map_model_size` in `analyze_document()`.

---

## 10. Remaining Limitations

Reported held-out test evaluation metrics (unchanged):
- **Global Dice:** `0.31515`
- **Global IoU:** `0.18705`
- **Global Precision:** `0.37963`
- **Global Recall:** `0.26939`
- **Genuine-document FPR (original aggregate):** `58.71%` (`57.85%` in document-level rerun: `1,153 / 1,993` genuine documents flagged)

Additionally, the workspace does not contain separate ground-truth-labeled tampered, genuine, or cross-category test documents. SegFormer-B0 remains a research candidate and is **not** a reliable standalone authenticity verifier.

---

## 11. Overall Conclusion

**PASS.** The actual trained `SegFormer-B0` checkpoint (`checkpoints/segformer_best.pth`, epoch 10) is properly integrated with the DocuTrust Visual Forensics pipeline, executes on Apple Silicon MPS (and CPU) via `visual_forensics.analyze()`, and passes all preprocessing, numerical, localisation, visualisation, empty-mask, and error-handling checks.
