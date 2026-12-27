"""Comprehensive local integration, robustness, and edge-case test suite for DocuTrust Visual Forensics."""
from __future__ import annotations

import json
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

import numpy as np
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.adapters.model_adapters import SegmentationPredictor
from inference.checkpoint_loader import build_unet, load_trained_model
from inference.response_formatter import create_backend_response
from inference.runtime import select_device
from preprocessing.preprocessing import preprocess_document_image
from visual_forensics import analyze


def save_outputs(output_dir: Path, original_image: np.ndarray, result: dict, extra_meta: dict) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    Image.fromarray(original_image).save(output_dir / "original_document.png")
    Image.fromarray(result["outputs"]["heatmap"].astype(np.uint8)).save(output_dir / "probability_heatmap.png")
    Image.fromarray(result["outputs"]["binary_mask"].astype(np.uint8) * 255).save(output_dir / "binary_mask.png")
    Image.fromarray(result["outputs"]["overlay"].astype(np.uint8)).save(output_dir / "overlay.png")
    np.save(output_dir / "probability_map.npy", result["outputs"]["probability_map"].astype(np.float32))
    np.save(
        output_dir / "probability_map_512x512.npy",
        result["outputs"]["probability_map_model_size"].astype(np.float32),
    )

    metadata = {
        "status": result["status"],
        "assessment": result["assessment"],
        "model": result["model"],
        "model_version": result["model_version"],
        "model_is_real": result["model_is_real"],
        "device": result.get("device"),
        "threshold": result["threshold"],
        "document": result["document"],
        "localisation": result["localisation"],
        "limitations": result["limitations"],
        "warnings": result["warnings"],
        **extra_meta,
    }
    (output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2))


def run_tests() -> dict:
    results = []
    sample_doc = ROOT / "sample_inputs" / "sample_document.png"
    auto_device = select_device()

    # 1. SegFormer end-to-end test on auto-selected device
    tracemalloc.start()
    t0 = time.perf_counter()
    seg_res = analyze(str(sample_doc))
    seg_elapsed = time.perf_counter() - t0
    _, seg_peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    prob_512 = seg_res["outputs"]["probability_map_model_size"]
    mask_512 = seg_res["outputs"]["binary_mask_model_size"]
    assert prob_512.shape == (512, 512), f"Expected (512, 512), got {prob_512.shape}"
    assert mask_512.shape == (512, 512), f"Expected (512, 512), got {mask_512.shape}"
    assert np.isfinite(prob_512).all() and 0.0 <= prob_512.min() and prob_512.max() <= 1.0
    assert seg_res["model_is_real"] is True
    assert seg_res["assessment"] in ("suspicious_regions_detected", "inconclusive")

    backend_resp = create_backend_response(seg_res)
    assert backend_resp["status"] == "success"
    assert backend_resp["model"]["is_trained_model"] is True

    with Image.open(sample_doc) as img:
        orig_rgb = np.array(img.convert("RGB"))

    seg_out_dir = ROOT / "sample_outputs" / "segformer_local_test"
    save_outputs(
        seg_out_dir,
        orig_rgb,
        seg_res,
        {
            "inference_seconds": round(seg_elapsed, 4),
            "peak_python_memory_mb": round(seg_peak_mem / (1024 * 1024), 2),
            "prob_min": round(float(prob_512.min()), 6),
            "prob_max": round(float(prob_512.max()), 6),
            "prob_mean": round(float(prob_512.mean()), 6),
        },
    )
    results.append(
        {
            "test": "segformer_end_to_end",
            "passed": True,
            "device": seg_res["device"],
            "elapsed_s": round(seg_elapsed, 4),
            "peak_mem_mb": round(seg_peak_mem / (1024 * 1024), 2),
            "regions": seg_res["localisation"]["number_of_regions"],
            "assessment": seg_res["assessment"],
        }
    )

    # 2. SegFormer checkpoint metadata verification
    _, ckpt_meta = load_trained_model(ROOT / "checkpoints" / "segformer_best.pth", "segformer", "cpu")
    assert ckpt_meta["epoch"] == 10
    assert abs(ckpt_meta["best_val_dice"] - 0.3663550664737962) < 1e-6
    results.append({"test": "segformer_checkpoint_metadata", "passed": True, **ckpt_meta})

    # 3. CPU explicit test
    t0 = time.perf_counter()
    cpu_res = analyze(str(sample_doc), device="cpu")
    cpu_elapsed = time.perf_counter() - t0
    assert cpu_res["device"] == "cpu"
    assert cpu_res["outputs"]["probability_map_model_size"].shape == (512, 512)
    results.append({"test": "segformer_cpu_inference", "passed": True, "elapsed_s": round(cpu_elapsed, 4)})

    # 4. MPS explicit test (if available)
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        t0 = time.perf_counter()
        mps_res = analyze(str(sample_doc), device="mps")
        mps_elapsed = time.perf_counter() - t0
        assert mps_res["device"] == "mps"
        assert mps_res["outputs"]["probability_map_model_size"].shape == (512, 512)
        max_diff = float(
            np.max(np.abs(cpu_res["outputs"]["probability_map_model_size"] - mps_res["outputs"]["probability_map_model_size"]))
        )
        results.append(
            {
                "test": "segformer_mps_inference",
                "passed": True,
                "elapsed_s": round(mps_elapsed, 4),
                "max_abs_diff_vs_cpu": round(max_diff, 6),
            }
        )
    else:
        results.append({"test": "segformer_mps_inference", "passed": False, "skipped_reason": "MPS not available in current environment"})

    # 5. U-Net missing checkpoint behavior (must fail loudly, never fall back to SegFormer)
    unet_failed_loudly = False
    try:
        analyze(str(sample_doc), model_name="unet")
    except RuntimeError as exc:
        unet_failed_loudly = "No checkpoint configured for model 'unet'" in str(exc)
    assert unet_failed_loudly, "U-Net should raise RuntimeError when checkpoint is missing"
    results.append({"test": "unet_missing_checkpoint_no_fallback", "passed": True})

    # 6. U-Net architecture & adapter smoke test (untrained weights; checkpoint file absent)
    unet_model = build_unet()
    unet_predictor = SegmentationPredictor(
        model=unet_model,
        architecture="unet",
        device=auto_device,
        model_version="unet_resnet34_arch_smoke_test",
        model_name="U-Net-ResNet34",
        is_trained_model=False,
    )
    processed = preprocess_document_image(str(sample_doc))
    unet_prob = unet_predictor(processed["model_input"])
    assert unet_prob.shape == (512, 512)
    assert np.isfinite(unet_prob).all() and 0.0 <= unet_prob.min() and unet_prob.max() <= 1.0
    unet_out_dir = ROOT / "sample_outputs" / "unet_local_test"
    unet_out_dir.mkdir(parents=True, exist_ok=True)
    (unet_out_dir / "metadata.json").write_text(
        json.dumps(
            {
                "status": "architecture_smoke_test_only",
                "reason": "Trained checkpoint checkpoints/unet_final_snapshot.pth is not present in this workspace.",
                "architecture": "smp.Unet(encoder_name='resnet34', encoder_weights=None, in_channels=3, classes=1, activation=None)",
                "device": str(auto_device),
                "output_shape": list(unet_prob.shape),
                "prob_min": round(float(unet_prob.min()), 6),
                "prob_max": round(float(unet_prob.max()), 6),
                "model_is_real": False,
            },
            indent=2,
        )
    )
    results.append({"test": "unet_adapter_architecture_smoke", "passed": True, "device": str(auto_device)})

    # 7. Edge cases: grayscale, RGBA, non-square dimensions, robustness samples, invalid files
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # Grayscale
        gray_path = tmp_path / "gray.png"
        Image.fromarray(np.full((600, 400), 180, dtype=np.uint8), mode="L").save(gray_path)
        gray_res = analyze(str(gray_path), device="cpu")
        assert gray_res["document"]["width"] == 400 and gray_res["document"]["height"] == 600
        assert gray_res["outputs"]["probability_map_model_size"].shape == (512, 512)

        # RGBA
        rgba_path = tmp_path / "rgba.png"
        Image.fromarray(np.full((300, 900, 4), 200, dtype=np.uint8), mode="RGBA").save(rgba_path)
        rgba_res = analyze(str(rgba_path), device="cpu")
        assert rgba_res["document"]["width"] == 900 and rgba_res["document"]["height"] == 300
        assert rgba_res["outputs"]["probability_map_model_size"].shape == (512, 512)

        # Missing file
        for name, bad_path, creator in [
            ("missing_file", tmp_path / "does_not_exist.png", None),
            ("empty_file", tmp_path / "empty.png", lambda p: p.write_bytes(b"")),
            ("corrupted_file", tmp_path / "corrupt.png", lambda p: p.write_bytes(b"not_an_image_12345")),
            ("unsupported_format", tmp_path / "notes.txt", lambda p: p.write_text("hello")),
            (
                "too_small_image",
                tmp_path / "tiny.png",
                lambda p: Image.fromarray(np.zeros((50, 50, 3), dtype=np.uint8)).save(p),
            ),
        ]:
            if creator is not None:
                creator(bad_path)
            raised = False
            try:
                analyze(str(bad_path), device="cpu")
            except ValueError:
                raised = True
            assert raised, f"Expected ValueError for {name}"
            results.append({"test": f"invalid_input_{name}", "passed": True})

        results.append({"test": "grayscale_and_rgba_inputs", "passed": True})
        results.append({"test": "unexpected_nonsquare_dimensions", "passed": True})

    # 8. Robustness sample smoke tests
    for rob_name in ["blur_5.png", "jpeg_40.png"]:
        rob_path = ROOT / "robustness" / "sample_tests" / rob_name
        rob_res = analyze(str(rob_path), device="cpu")
        assert rob_res["outputs"]["probability_map_model_size"].shape == (512, 512)
        results.append({"test": f"robustness_{rob_name}", "passed": True, "assessment": rob_res["assessment"]})

    return {"device_auto": str(auto_device), "results": results}


if __name__ == "__main__":
    summary = run_tests()
    print(json.dumps(summary, indent=2))
