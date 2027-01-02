# DocuTrust Visual Forensics — Evaluation Report

## Dataset & Partitioning
- **Combined Datasets:** `AIForge_v2` + `RTM`
- **Partitions:** Training `7,017` | Validation `1,239` | Official Held-Out Test `3,809`
- **Input Resolution:** `512 × 512` RGB | **Evaluation Threshold:** `0.5` (frozen prior to test evaluation)

## Held-Out Test Results

### Global Pixel-Level Metrics

| Metric | U-Net-ResNet34 (Baseline) | SegFormer-B0 (Selected) |
|---|---:|---:|
| Dice | 0.27097 | 0.31515 |
| IoU | 0.15672 | 0.18705 |
| Precision | 0.26978 | 0.37963 |
| Recall | 0.27217 | 0.26939 |

### Document-Level False-Positive Analysis & Metric Provenance
- **Original aggregate genuine-document FPR (`58.71%` / `0.587055`):** Measured in the initial aggregate evaluation across the combined `AIForge_v2 + RTM` held-out test set (`3,809` samples) at threshold `0.5`. (U-Net baseline in the same evaluation: `90.37%` / `0.903663`.)
- **Second document-level rerun FPR (`57.85%` / `0.578525`):** Measured in the dedicated second document-level inference rerun recorded in `documentation/experiment_reproducibility_record.json`, where SegFormer-B0 falsely flagged **`1,153` of `1,993`** genuine documents at threshold `0.5`.

## Interpretation & Limitations
- SegFormer-B0 outperforms U-Net on combined test Dice, IoU, precision, and genuine-document FPR, so it is retained as the primary integration candidate.
- Neither model is reliable enough for standalone document authenticity verification.
- Visual predictions must be fused with complementary forensic signals (Evidence Fusion) and treated as advisory triage evidence only.
