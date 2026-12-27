
# DocuTrust Visual Forensics Evaluation Protocol

## 1. Objective

Compare U-Net with ResNet34 encoder and SegFormer-B0
for pixel-level document tampering detection and localisation.

## 2. Dataset

Combined datasets:
- AIForge v2
- RTM

Use the previously audited and corrected dataset manifests.

## 3. Dataset partitions

- Training: 7,017 samples
- Validation: 1,239 samples
- Official test: 3,809 samples

The official test partition must remain untouched until
final evaluation.

## 4. Model comparison

Both models must use:
- Same training and validation partitions.
- Same image resolution: 512 x 512.
- Same binary tampering interpretation.
- Same held-out test samples.
- Same evaluation threshold for the primary comparison.

## 5. Metrics

Pixel-level:
- Dice
- Intersection over Union
- Precision
- Recall
- F1
- Pixel false-positive rate

Document-level:
- Genuine document false-positive rate.

Report both aggregate and dataset-specific results.

## 6. Threshold selection

The primary threshold is initially 0.5.

Any threshold optimisation must use validation data only.
The selected threshold must be frozen before final test evaluation.

## 7. Robustness experiments

Evaluate the original images and controlled degraded versions:

- Gaussian blur.
- JPEG compression.
- Resolution reduction.
- Gaussian noise.

For each degradation:
- Keep the corresponding ground-truth mask unchanged
  spatially when the transformation does not change geometry.
- Preserve the same test sample identities.
- Apply the same degradation settings to both models.
- Compare metrics against original-image performance.

These tests assess image-quality sensitivity, not all possible
real-world document attacks.

## 8. Result reporting

Report:
- Aggregate metrics.
- AIForge-specific metrics.
- RTM-specific metrics.
- Genuine-document false-positive rate.
- Per-category performance where category labels are valid.
- Robustness degradation.
- Representative correct predictions.
- False positives and missed tampered regions.

## 9. Research limitations

- Dataset annotation quality may affect measured performance.
- Dataset source distributions may differ.
- Pixel-level metrics do not establish document authenticity.
- Synthetic image degradation does not represent every real-world
  capture condition.
- Results must not be generalised beyond the tested datasets
  without additional validation.
