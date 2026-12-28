"""Complete technical verification of the trained SegFormer-B0 pipeline."""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.checkpoint_loader import load_trained_model
from inference.response_formatter import create_backend_response
from inference.runtime import select_device
from localisation.localisation import localise_suspicious_regions
from preprocessing.preprocessing import IMAGENET_MEAN, IMAGENET_STD, IMAGE_SIZE, preprocess_document_image
from visual_forensics import analyze


def draw_suspicious_regions(original_rgb: np.ndarray, regions: list[dict]) -> np.ndarray:
    canvas = original_rgb.copy()
    for r in regions:
        b = r["bbox_original"]
        x1, y1 = int(b["x"]), int(b["y"])
        x2, y2 = x1 + int(b["width"]), y1 + int(b["height"])
        cv2.rectangle(canvas, (x1, y1), (x2, y2), (255, 0, 0), 3)
        conf = r.get("confidence", {})
        label = f"R{r['region_id']} p={conf.get('mean_probability', 0):.2f}"
        cv2.putText(canvas, label, (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
    return canvas


def verify_document(doc_path: Path, out_dir: Path, device: str | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(doc_path) as im:
        orig_rgb = np.array(im.convert("RGB"))

    t0 = time.perf_counter()
    res = analyze(str(doc_path), device=device)
    elapsed = time.perf_counter() - t0

    prob_512 = res["outputs"]["probability_map_model_size"]
    mask_512 = res["outputs"]["binary_mask_model_size"]
    prob_orig = res["outputs"]["probability_map"]
    mask_orig = res["outputs"]["binary_mask"]
    heatmap = res["outputs"]["heatmap"]
    overlay = res["outputs"]["overlay"]
    regions = res["localisation"]["regions"]

    w, h = res["document"]["width"], res["document"]["height"]
    bbox_valid = all(
        0 <= r["bbox_original"]["x"] <= w
        and 0 <= r["bbox_original"]["y"] <= h
        and r["bbox_original"]["x"] + r["bbox_original"]["width"] <= w + 1
        and r["bbox_original"]["y"] + r["bbox_original"]["height"] <= h + 1
        and 0 <= r["bbox_model"]["x"] <= 512
        and 0 <= r["bbox_model"]["y"] <= 512
        for r in regions
    )

    numerical_checks = {
        "prob_512_shape": list(prob_512.shape),
        "mask_512_shape": list(mask_512.shape),
        "prob_orig_shape": list(prob_orig.shape),
        "mask_orig_shape": list(mask_orig.shape),
        "prob_finite": bool(np.isfinite(prob_512).all() and np.isfinite(prob_orig).all()),
        "prob_range_valid": bool(0.0 <= prob_512.min() and prob_512.max() <= 1.0),
        "mask_binary_only": bool(set(np.unique(mask_512).tolist()).issubset({0, 1})),
        "bboxes_within_bounds": bbox_valid,
        "prob_min": round(float(prob_512.min()), 6),
        "prob_max": round(float(prob_512.max()), 6),
        "prob_mean": round(float(prob_512.mean()), 6),
    }

    assert prob_512.shape == (512, 512)
    assert mask_512.shape == (512, 512)
    assert numerical_checks["prob_finite"]
    assert numerical_checks["prob_range_valid"]
    assert numerical_checks["mask_binary_only"]
    assert numerical_checks["bboxes_within_bounds"]

    backend_resp = create_backend_response(res)
    assert backend_resp["status"] == "success"

    regions_vis = draw_suspicious_regions(orig_rgb, regions)

    Image.fromarray(orig_rgb).save(out_dir / "original_document.png")
    Image.fromarray(heatmap.astype(np.uint8)).save(out_dir / "probability_heatmap.png")
    Image.fromarray(mask_orig.astype(np.uint8) * 255).save(out_dir / "binary_mask.png")
    Image.fromarray(overlay.astype(np.uint8)).save(out_dir / "overlay.png")
    Image.fromarray(regions_vis.astype(np.uint8)).save(out_dir / "suspicious_regions.png")

    meta = {
        "document_path": str(doc_path.relative_to(ROOT)) if doc_path.is_relative_to(ROOT) else doc_path.name,
        "model": res["model"],
        "model_version": res["model_version"],
        "model_is_real": res["model_is_real"],
        "device": res["device"],
        "threshold": res["threshold"],
        "inference_seconds": round(elapsed, 4),
        "assessment": res["assessment"],
        "number_of_regions": res["localisation"]["number_of_regions"],
        "localisation": res["localisation"],
        "numerical_checks": numerical_checks,
        "warnings": res["warnings"],
        "limitations": res["limitations"],
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2))
    return meta


def main() -> None:
    report = {}

    # 1. Checkpoint verification
    ckpt_path = ROOT / "checkpoints" / "segformer_best.pth"
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    model, ckpt_meta = load_trained_model(ckpt_path, "segformer", "cpu")
    report["checkpoint"] = {
        "path": str(ckpt_path),
        "exists": ckpt_path.is_file(),
        "size_mb": round(ckpt_path.stat().st_size / (1024 * 1024), 2),
        "keys": list(ckpt.keys()),
        "model_state_dict_entries": len(ckpt["model_state_dict"]),
        "epoch": ckpt_meta["epoch"],
        "best_val_dice": ckpt_meta["best_val_dice"],
        "num_labels": model.config.num_labels,
        "id2label": model.config.id2label,
        "eval_mode": not model.training,
        "strict_load_passed": True,
    }

    # 2. Preprocessing & pipeline verification (uses CLI paths if supplied, else temporary synthetic images)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        if len(sys.argv) > 1:
            input_paths = [Path(p) for p in sys.argv[1:]]
        else:
            synth = tmp_path / "synthetic_doc.png"
            Image.fromarray(np.full((800, 600, 3), 240, dtype=np.uint8)).save(synth)
            input_paths = [synth]

        sample_doc = input_paths[0]
        prep = preprocess_document_image(str(sample_doc))
        report["preprocessing"] = {
            "image_size": IMAGE_SIZE,
            "mean": list(IMAGENET_MEAN),
            "std": list(IMAGENET_STD),
            "model_input_shape": list(prep["model_input"].shape),
            "model_input_dtype": str(prep["model_input"].dtype),
            "min_val": round(float(prep["model_input"].min()), 4),
            "max_val": round(float(prep["model_input"].max()), 4),
            "original_dimensions": [prep["original_width"], prep["original_height"]],
        }

        # 3. Device verification & document runs (outputs written to temporary dir unless specified)
        selected_device = str(select_device())
        report["selected_device"] = selected_device

        ver_root = tmp_path / "pipeline_verification"
        report["documents"] = []
        for idx, path in enumerate(input_paths):
            meta = verify_document(path, ver_root / f"doc_{idx}")
            report["documents"].append(meta)

        # 4. Empty mask / no-detection check (threshold=1.0 through public analyze)
        no_det = analyze(str(sample_doc), threshold=1.0)
        empty_loc = localise_suspicious_regions(np.zeros((512, 512), dtype=np.uint8), 1200, 1600)
        report["empty_mask_check"] = {
            "analyze_threshold_1_assessment": no_det["assessment"],
            "analyze_threshold_1_regions": no_det["localisation"]["number_of_regions"],
            "direct_empty_loc_regions": empty_loc["number_of_regions"],
            "not_labeled_genuine": no_det["assessment"] != "genuine",
        }

    # 5. Error handling & image format tests
    error_results = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for name, p, creator in [
            ("missing_file", tmp_path / "missing.png", None),
            ("invalid_empty_file", tmp_path / "empty.png", lambda f: f.write_bytes(b"")),
            ("corrupted_image", tmp_path / "corrupt.png", lambda f: f.write_bytes(b"corrupt_bytes")),
            ("unsupported_extension", tmp_path / "doc.txt", lambda f: f.write_text("hello")),
        ]:
            if creator:
                creator(p)
            try:
                analyze(str(p))
                error_results[name] = {"raised": False}
            except Exception as exc:
                error_results[name] = {"raised": True, "type": type(exc).__name__, "message": str(exc)}

        gray_p = tmp_path / "gray.png"
        Image.fromarray(np.full((400, 300), 180, dtype=np.uint8), mode="L").save(gray_p)
        gray_res = analyze(str(gray_p))
        error_results["grayscale_image"] = {
            "passed": True,
            "shape_512": list(gray_res["outputs"]["probability_map_model_size"].shape),
        }

        rgba_p = tmp_path / "rgba.png"
        Image.fromarray(np.full((400, 300, 4), 200, dtype=np.uint8), mode="RGBA").save(rgba_p)
        rgba_res = analyze(str(rgba_p))
        error_results["rgba_image"] = {
            "passed": True,
            "shape_512": list(rgba_res["outputs"]["probability_map_model_size"].shape),
        }

    report["error_handling"] = error_results
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
