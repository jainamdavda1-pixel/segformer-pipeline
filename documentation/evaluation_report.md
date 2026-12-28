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

### Document-Level False-Positive Analysis
- **Original aggregate genuine-document FPR:** SegFormer `58.71%` (`0.587055`) vs. U-Net `90.37%` (`0.903663`).
- **Second document-level inference rerun (SegFormer):** `1,153` of `1,993` genuine documents falsely flagged (`57.85%`).

## Interpretation & Limitations
- SegFormer-B0 outperforms U-Net on combined test Dice, IoU, precision, and genuine-document FPR, so it is retained as the primary integration candidate.
- Neither model is reliable enough for standalone document authenticity verification.
- Visual predictions must be fused with complementary forensic signals (Member 4) and treated as advisory triage evidence only.
