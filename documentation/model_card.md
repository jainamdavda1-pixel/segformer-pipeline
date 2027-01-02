# Model Card — DocuTrust Visual Forensics (SegFormer-B0)

## Model Details
- **Module:** `visual_forensics` (`v1.0.0`)
- **Primary Model:** `SegFormer-B0` (`segformer_b0_epoch10`)
- **Architecture:** `SegformerForSemanticSegmentation` with `nvidia/mit-b0` encoder, 2 output classes (`0: non_tampered`, `1: tampered`)
- **Checkpoint:** `checkpoints/segformer_best.pth` (Epoch 10, Best Validation Dice `0.366355`)
- **Checkpoint SHA-256:** `6b826ed48a75e89638c1fa982a8f7d58861dbbd1f0a3db0c445df30aa18a06db`
- **Comparison Baseline:** `U-Net-ResNet34` (`segmentation_models_pytorch`, `resnet34` encoder, 1 output channel, sigmoid) — comparison only, never used as an automatic fallback.

## Input & Preprocessing
- **Input:** Rendered document image (`PNG`, `JPEG`, `TIFF`, `BMP`), max 20 MB, max 40M pixels, min dimension 100 px.
- **Preprocessing:** Converted to `RGB`, resized to `512 × 512` (bilinear interpolation), scaled to `[0, 1]`, normalised once with ImageNet mean `[0.485, 0.456, 0.406]` and std `[0.229, 0.224, 0.225]`.

## Outputs & Coordinate Convention
- **Probability map:** Softmax class-1 (`tampered`) probability resized bilinearly to original resolution (plus `512 × 512` model-size map).
- **Binary mask:** Thresholded at `0.5`.
- **Bounding boxes:** `[x1, y1, x2, y2]` in original document pixel coordinates (`0 <= x1 <= x2 <= width`, `0 <= y1 <= y2 <= height`).
- **Confidence:** Uncalibrated region-level mean predicted probability (`[0, 1]`).

## Intended Use & Limitations
- **Intended use:** Research-prototype triage signal for DocuTrust Evidence Fusion Evidence Fusion.
- **Out-of-scope use:** Standalone automated fraud or authenticity decisions.
- **Known limitations:** High genuine-document false-positive rate (`57.85%` in document-level rerun; `58.71%` in original aggregate) and low pixel-level Dice (`0.31515`). An empty finding (`inconclusive`) is not proof of authenticity.
