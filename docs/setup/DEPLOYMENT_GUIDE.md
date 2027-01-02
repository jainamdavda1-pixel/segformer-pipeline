# Deployment Guide

## Environment Setup
1. Create virtual environment and install pinned core dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and configure `DOCUTRUST_DEVICE` (`auto`, `mps`, `cpu`, or `cuda`), `DOCUTRUST_OUTPUT_DIR`, and `LLM_BASE_URL` (local Ollama `http://localhost:11434/v1`).
3. **Offline Inference:** `SegFormer-B0` falls back to `local_files_only=True` when `nvidia/mit-b0` `config.json` is cached in `~/.cache/huggingface`.
4. **Textual Forensics PaddleOCR:** Deploy Textual Forensics in a Python 3.10/3.11 environment if running real `PaddleOCR 3.2.0` alongside PyTorch, or isolate via service/worker boundary.
