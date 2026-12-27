# DocuTrust Visual Forensics

**Explainable and Evidence-Based Document Tampering Detection and Localisation System** (Research Prototype).

## Architecture & Pipeline

```text
Document input
  → Input validation & preprocessing (preprocessing/preprocessing.py: RGB, 512×512 bilinear, ImageNet mean/std)
  → Model inference (inference/checkpoint_loader.py + inference/adapters/model_adapters.py)
  → Probability map (512×512 model-size + original-resolution) & binary mask (threshold 0.5)
  → Suspicious-region localisation (localisation/localisation.py: connected components, bboxes, region confidence)
  → Visualisation (visualisation/visualisation.py: JET heatmap + alpha overlay)
  → Structured evidence response (inference/visual_forensics.py + inference/response_formatter.py)
```

### Models
- **Primary (`segformer`)**: SegFormer-B0 (`nvidia/mit-b0`), 2 classes (`non_tampered` index 0, `tampered` index 1), softmax over class dim, checkpoint `checkpoints/segformer_best.pth` (epoch 10, best validation Dice `0.366355`).
- **Comparison Baseline (`unet`)**: U-Net with ResNet34 encoder (`segmentation_models_pytorch`, `encoder_weights=None`, `in_channels=3`, `classes=1`, `activation=None`), sigmoid over logits, checkpoint `unet_final_snapshot.pth` (epoch 14, best validation Dice `0.341445`). U-Net is **not** used as an automatic fallback if SegFormer fails.

## Installation on Apple Silicon macOS

1. Create and activate a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. Install dependencies (standard macOS PyTorch wheels include Apple MPS support; do not install CUDA-specific packages):
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
   > **Note**: `nvidia/mit-b0` architecture configuration is fetched from Hugging Face on the first run and cached locally. Subsequent runs work offline via `local_files_only=True` fallback.

## Checkpoint Placement

- Place the trained SegFormer checkpoint at: `checkpoints/segformer_best.pth` (included).
- If using the U-Net baseline, place `unet_final_snapshot.pth` in `checkpoints/` and set `"checkpoint_path": "checkpoints/unet_final_snapshot.pth"` for `"unet"` in `model_registry/model_registry.json`.

## Usage

### Public Inference API (SegFormer-B0 default)
```python
from visual_forensics import analyze

result = analyze("sample_inputs/sample_document.png")
print(result["model"], result["model_version"], result["device"], result["assessment"])
print("Regions:", result["localisation"]["number_of_regions"])
```

### Running SegFormer or U-Net Explicitly
- **SegFormer-B0** (default):
  ```python
  result = analyze("sample_inputs/sample_document.png", model_name="segformer")
  ```
- **U-Net baseline** (requires `unet_final_snapshot.pth` configured in `model_registry/model_registry.json`):
  ```python
  result = analyze("sample_inputs/sample_document.png", model_name="unet")
  ```
- **Device override**: Device selection automatically prefers `cuda` → `mps` → `cpu`. Pass `device="mps"` or `device="cpu"` to `analyze(...)` to override.

### Running Verification & Local Tests
```bash
.venv/bin/python scripts/verify_trained_integration.py
.venv/bin/python scripts/run_local_tests.py
```

## Generated Output Locations

- `sample_outputs/segformer_local_test/`: SegFormer end-to-end test artifacts (`original_document.png`, `probability_heatmap.png`, `binary_mask.png`, `overlay.png`, `probability_map.npy`, `probability_map_512x512.npy`, `metadata.json`).
- `sample_outputs/unet_local_test/`: U-Net baseline test metadata (`metadata.json`).
- `sample_outputs/trained_segformer_smoke_test/`: Output from `scripts/verify_trained_integration.py`.

## Troubleshooting

- **`ModuleNotFoundError: No module named 'visual_forensics'`**: Run scripts from the project root directory (e.g., `.venv/bin/python scripts/run_local_tests.py`).
- **Offline / Hugging Face 403 or connection error**: Run once with internet access so `nvidia/mit-b0` `config.json` is cached in `~/.cache/huggingface`; `build_segformer` automatically falls back to `local_files_only=True`.
- **SegFormer `state_dict` key mismatch (`stages` vs `encoder`)**: `inference/checkpoint_loader.py` automatically maps `transformers >= 5` checkpoint keys (`segformer.stages.*`, `decode_head.linear_projections.*`) to `transformers 4.x` keys while preserving `strict=True` loading.
- **`RuntimeError: No checkpoint configured for model 'unet'`**: `unet_final_snapshot.pth` is not included in `checkpoints/`. Add the file and update `model_registry/model_registry.json` to run trained U-Net inference.

## Model Limitations & Held-Out Test Metrics

Held-out test evaluation on the combined test set:

| Metric | U-Net | SegFormer |
|---|---:|---:|
| Dice | 0.27097 | 0.31515 |
| IoU | 0.15672 | 0.18705 |
| Precision | 0.26978 | 0.37963 |
| Recall | 0.27217 | 0.26939 |

- Document-level evaluation showed SegFormer incorrectly flagged **1,153 of 1,993** genuine documents (`~57.85%` false-positive rate) in the second inference run.
- **Not production-ready**: Neither model is reliable enough for standalone authenticity verification.
- **Cautious interpretation**: Assessment labels are `suspicious_regions_detected` or `inconclusive` (never `genuine`). A model prediction is not proof of forgery, and no detected regions is not proof of authenticity.

## Known Issues

- `checkpoints/unet_final_snapshot.pth` is not bundled in this workspace; U-Net trained-weight inference requires supplying that checkpoint.
- `scikit-image` is not installed in the Python 3.15 `.venv` (no prebuilt wheel for Python 3.15; all current pipeline modules use OpenCV, Pillow, and NumPy instead).
