# Visual Forensics Module

- **Public Entry Points:** `visual_forensics.analyze()`, `visual_forensics.analyze_for_evidence()`, `visual_forensics.analyze_pdf()` (also re-exported under `modules.visual_forensics`).
- **Models:** `SegFormer-B0` (`nvidia/mit-b0`, `checkpoints/segformer_best.pth`, Epoch 10, SHA-256 `6b826ed48a75e89638c1fa982a8f7d58861dbbd1f0a3db0c445df30aa18a06db`) and `U-Net-ResNet34` baseline (comparison only; checkpoint not bundled).
- **Preprocessing:** RGB `512 × 512` bilinear resize, ImageNet mean/std normalisation.
- **Outputs:** `[x1, y1, x2, y2]` original-pixel bounding boxes, `VIS-001`..`VIS-999` evidence IDs, `tampered_region` findings, `ArtifactManager` file references.
- **Limitations:** Global test Dice `0.31515`; genuine-document FPR `57.85%` (`1,153 / 1,993` in document-level rerun) / `58.71%` (original aggregate). Advisory triage signal only.
