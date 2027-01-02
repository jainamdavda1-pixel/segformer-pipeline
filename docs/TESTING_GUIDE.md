# Testing Guide

## Run All Verified Suites
```bash
# Unit, PDF, contract, and Visual + Textual Forensics -> Evidence Fusion integration tests (20 tests)
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v

# Textual Forensics OCR heuristics & FakeOCR pipeline tests (10 tests)
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest test_helpers -v
```

## Notes
- **Real SegFormer-B0 inference** is tested on CPU and Apple Silicon MPS (`scripts/run_local_tests.py`).
- **Textual Forensics PaddleOCR** real-engine execution requires Python 3.10/3.11 with `paddleocr==3.2.0` and `paddlepaddle==3.2.0`; in Python 3.15, `test_helpers.py` and `test_contracts_and_fusion_integration.py` test Textual Forensics using `FakeOCR`.
- **CUDA GPU** is not available on this Apple Silicon Mac and was skipped.
