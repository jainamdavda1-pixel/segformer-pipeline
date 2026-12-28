"""Unit and integration tests for DocuTrust Visual Forensics (Member 1)."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.checkpoint_loader import load_trained_model
from integration.artifact_manager import ArtifactManager
from integration.evidence_adapter import (
    MODULE_NAME,
    MODULE_VERSION,
    to_error_evidence_response,
    to_evidence_response,
)
from localisation.localisation import localise_suspicious_regions
from preprocessing.preprocessing import IMAGENET_MEAN, IMAGENET_STD, IMAGE_SIZE, preprocess_document_image
from visual_forensics import analyze, analyze_for_evidence


class _MockPredictor:
    """Realistic mock predictor returning controlled 512x512 probability maps."""

    def __init__(self, prob_map: np.ndarray, model_name="SegFormer-B0", architecture="segformer"):
        self._prob_map = prob_map.astype(np.float32)
        self.model_name = model_name
        self.architecture = architecture
        self.model_version = "mock_v1"
        self.is_trained_model = False
        self.device = "cpu"
        self.threshold = 0.5

    def __call__(self, model_input: np.ndarray) -> np.ndarray:
        assert model_input.shape == (3, 512, 512)
        return self._prob_map


class _FailingPredictor:
    model_name = "SegFormer-B0"
    architecture = "segformer"
    model_version = "failing_v1"
    is_trained_model = False
    device = "cpu"
    threshold = 0.5

    def __call__(self, model_input: np.ndarray) -> np.ndarray:
        raise RuntimeError("Simulated model inference failure")


class TestDocuTrustVisualForensics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ckpt_path = ROOT / "checkpoints" / "segformer_best.pth"
        cls.registry = json.loads((ROOT / "model_registry" / "model_registry.json").read_text())

    def _make_image(self, tmp: Path, name: str = "doc.png", size=(800, 1200), mode="RGB") -> Path:
        path = tmp / name
        w, h = size
        if mode == "L":
            arr = np.full((h, w), 220, dtype=np.uint8)
        elif mode == "RGBA":
            arr = np.full((h, w, 4), 220, dtype=np.uint8)
        else:
            arr = np.full((h, w, 3), 220, dtype=np.uint8)
        Image.fromarray(arr, mode=mode).save(path)
        return path

    def test_01_checkpoint_loading_and_checksum(self) -> None:
        self.assertTrue(self.ckpt_path.is_file())
        actual_sha = hashlib.sha256(self.ckpt_path.read_bytes()).hexdigest()
        expected_sha = self.registry["models"]["segformer"]["checkpoint_sha256"]
        self.assertEqual(actual_sha, expected_sha)

        model, meta = load_trained_model(self.ckpt_path, "segformer", device="cpu")
        self.assertFalse(model.training)
        self.assertEqual(meta["epoch"], 10)
        self.assertAlmostEqual(meta["best_val_dice"], 0.3663550664737962, places=6)

    def test_02_missing_checkpoint(self) -> None:
        with self.assertRaises(FileNotFoundError):
            load_trained_model(ROOT / "checkpoints" / "does_not_exist.pth", "segformer", device="cpu")

    def test_03_rgb_preprocessing_and_512_compatibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ("RGB", "L", "RGBA"):
                img_path = self._make_image(Path(tmp), f"{mode}.png", size=(640, 480), mode=mode)
                prep = preprocess_document_image(str(img_path))
                self.assertEqual(prep["model_input"].shape, (3, IMAGE_SIZE, IMAGE_SIZE))
                self.assertEqual(prep["model_input"].dtype, np.float32)
                self.assertEqual(prep["original_width"], 640)
                self.assertEqual(prep["original_height"], 480)
                expected_c0 = (220.0 / 255.0 - IMAGENET_MEAN[0]) / IMAGENET_STD[0]
                self.assertAlmostEqual(float(prep["model_input"][0, 0, 0]), expected_c0, places=4)

    def test_04_invalid_image_unsupported_and_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with self.assertRaises(ValueError):
                preprocess_document_image(str(tmp_path / "missing.png"))

            corrupt = tmp_path / "corrupt.png"
            corrupt.write_bytes(b"not_an_image")
            with self.assertRaises(ValueError):
                preprocess_document_image(str(corrupt))

            txt = tmp_path / "notes.txt"
            txt.write_text("hello")
            with self.assertRaises(ValueError):
                preprocess_document_image(str(txt))

            pdf = tmp_path / "sample.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            with self.assertRaises(ValueError) as ctx:
                preprocess_document_image(str(pdf))
            self.assertIn("PDF", str(ctx.exception))

    def test_05_bbox_conversion_and_coordinate_consistency(self) -> None:
        mask = np.zeros((512, 512), dtype=np.uint8)
        prob = np.zeros((512, 512), dtype=np.float32)
        mask[128:256, 64:192] = 1
        prob[128:256, 64:192] = 0.85

        loc = localise_suspicious_regions(mask, original_width=1024, original_height=2048, probability_map=prob)
        self.assertEqual(loc["number_of_regions"], 1)
        reg = loc["regions"][0]
        self.assertEqual(reg["bbox_xyxy"], [128, 512, 384, 1024])
        self.assertAlmostEqual(reg["confidence"]["mean_probability"], 0.85, places=4)

    def test_06_mock_multiple_findings_and_evidence_adapter(self) -> None:
        prob = np.full((512, 512), 0.05, dtype=np.float32)
        prob[50:100, 50:120] = 0.82
        prob[300:360, 200:280] = 0.91

        with tempfile.TemporaryDirectory() as tmp:
            img_path = self._make_image(Path(tmp), size=(1024, 1024))
            res = analyze(
                str(img_path),
                predictor=_MockPredictor(prob),
                document_id="doc_001",
                page=2,
                output_dir=Path(tmp) / "out",
                generate_artifacts=True,
                include_evidence=True,
            )
            self.assertEqual(res["outputs"]["probability_map_model_size"].shape, (512, 512))
            self.assertEqual(res["outputs"]["binary_mask_model_size"].shape, (512, 512))
            self.assertEqual(res["localisation"]["number_of_regions"], 2)

            ev = res["evidence"]
            self.assertEqual(ev["module"], MODULE_NAME)
            self.assertEqual(ev["status"], "success")
            self.assertEqual(ev["document_id"], "doc_001")
            self.assertEqual(ev["module_version"], MODULE_VERSION)
            self.assertEqual(len(ev["findings"]), 2)
            self.assertEqual([f["evidence_id"] for f in ev["findings"]], ["VIS-P02-001", "VIS-P02-002"])
            self.assertEqual(ev["findings"][0]["page"], 2)
            self.assertEqual(ev["findings"][0]["source"], "segformer_b0")
            self.assertEqual(len(ev["findings"][0]["bbox"]), 4)
            self.assertEqual(ev["errors"], [])

            # Session-scoped IDs and multi-page uniqueness
            ev_p1 = to_evidence_response(res, document_id="doc_001", page=1, session_id="s42")
            self.assertEqual([f["evidence_id"] for f in ev_p1["findings"]], ["VIS-s42-P01-001", "VIS-s42-P01-002"])

            # Artifact saving check
            files = res["artifacts"]["files"]
            for key in ("original_document", "probability_map", "binary_mask", "heatmap", "overlay"):
                self.assertIn(key, files)
                self.assertTrue(Path(files[key]["path"]).is_file())

    def test_07_empty_findings_and_no_artifact_mode(self) -> None:
        prob = np.full((512, 512), 0.1, dtype=np.float32)
        with tempfile.TemporaryDirectory() as tmp:
            img_path = self._make_image(Path(tmp))
            res = analyze(
                str(img_path),
                predictor=_MockPredictor(prob),
                generate_artifacts=False,
            )
            self.assertEqual(res["assessment"], "inconclusive")
            self.assertIsNone(res["outputs"]["heatmap"])
            self.assertIsNone(res["outputs"]["overlay"])
            ev = to_evidence_response(res, document_id="doc_empty")
            self.assertEqual(ev["findings"], [])
            self.assertEqual(ev["status"], "success")

    def test_08_model_inference_failure_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            img_path = self._make_image(Path(tmp))
            ev = analyze_for_evidence(
                str(img_path),
                document_id="doc_fail",
                page=1,
                predictor=_FailingPredictor(),
            )
            self.assertEqual(ev["status"], "error")
            self.assertEqual(ev["findings"], [])
            self.assertEqual(len(ev["errors"]), 1)
            self.assertIn("Simulated model inference failure", ev["errors"][0]["message"])

            err_ev = to_error_evidence_response(RuntimeError("boom"), document_id="doc_err")
            self.assertEqual(err_ev["status"], "error")
            self.assertEqual(err_ev["errors"][0]["code"], "RuntimeError")

    def test_09_artifact_manager_unique_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = ArtifactManager(Path(tmp) / "nested" / "artifacts", image_format="JPEG")
            outputs = {
                "probability_map": np.zeros((100, 100), dtype=np.float32),
                "binary_mask": np.zeros((100, 100), dtype=np.uint8),
                "heatmap": np.zeros((100, 100, 3), dtype=np.uint8),
                "overlay": np.zeros((100, 100, 3), dtype=np.uint8),
            }
            r1 = mgr.save_artifacts(outputs, document_id="doc/1", page=1)
            r2 = mgr.save_artifacts(outputs, document_id="doc/1", page=1)
            self.assertNotEqual(r1["files"]["heatmap"]["filename"], r2["files"]["heatmap"]["filename"])
            self.assertEqual(r1["files"]["heatmap"]["format"], "JPEG")

    def test_10_cpu_real_segformer_inference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            img_path = self._make_image(Path(tmp), size=(600, 800))
            ev = analyze_for_evidence(
                str(img_path),
                document_id="doc_cpu_real",
                page=1,
                output_dir=Path(tmp) / "artifacts",
                device="cpu",
            )
            self.assertEqual(ev["status"], "success")
            self.assertEqual(ev["model"]["device"], "cpu")
            self.assertEqual(ev["model"]["version"], "segformer_b0_epoch10")
            self.assertTrue(ev["model"]["is_trained_model"])
            self.assertEqual(ev["errors"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
