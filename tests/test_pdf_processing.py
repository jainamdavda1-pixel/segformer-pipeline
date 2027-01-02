"""Unit and integration tests for multi-page PDF support in DocuTrust Visual Forensics."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pdf_processing.pdf_renderer import PDFRenderConfig, iter_rendered_pages, validate_pdf
from visual_forensics import analyze_pdf


class _PageAwareMockPredictor:
    """Mock predictor returning empty map on page 1 and 2 suspicious regions on page 2."""

    model_name = "SegFormer-B0"
    architecture = "segformer"
    model_version = "mock_pdf_v1"
    is_trained_model = False
    device = "cpu"
    threshold = 0.5

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, model_input: np.ndarray) -> np.ndarray:
        assert model_input.shape == (3, 512, 512)
        self.calls += 1
        prob = np.full((512, 512), 0.05, dtype=np.float32)
        if self.calls == 1:
            # 1 region on page 1
            prob[64:128, 64:128] = 0.85
        elif self.calls == 2:
            # 2 regions on page 2
            prob[32:96, 32:96] = 0.80
            prob[256:320, 256:320] = 0.90
        return prob


class _EmptyMockPredictor:
    model_name = "SegFormer-B0"
    architecture = "segformer"
    model_version = "mock_empty_v1"
    is_trained_model = False
    device = "cpu"
    threshold = 0.5

    def __call__(self, model_input: np.ndarray) -> np.ndarray:
        return np.full((512, 512), 0.05, dtype=np.float32)


def _create_synthetic_pdf(
    path: Path,
    num_pages: int = 1,
    width_pt: float = 612.0,
    height_pt: float = 792.0,
    encrypt_password: str | None = None,
) -> Path:
    doc = fitz.open()
    for i in range(num_pages):
        page = doc.new_page(width=width_pt, height=height_pt)
        page.insert_text((72, 72), f"DocuTrust Synthetic Page {i + 1}", fontsize=18)
    if encrypt_password:
        doc.save(
            str(path),
            encryption=fitz.PDF_ENCRYPT_AES_256,
            owner_pw=encrypt_password,
            user_pw=encrypt_password,
        )
    else:
        doc.save(str(path))
    doc.close()
    return path


class TestPDFProcessing(unittest.TestCase):
    def test_01_single_page_pdf_and_rgb_dimensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _create_synthetic_pdf(Path(tmp) / "single.pdf", num_pages=1, width_pt=360, height_pt=720)
            pages = list(iter_rendered_pages(pdf_path, PDFRenderConfig(dpi=144)))
            self.assertEqual(len(pages), 1)
            p = pages[0]
            self.assertEqual(p.page_number, 1)
            self.assertEqual(p.image.ndim, 3)
            self.assertEqual(p.image.shape[2], 3)
            self.assertEqual((p.width_px, p.height_px), (720, 1440))
            self.assertAlmostEqual(p.pdf_width_pt, 360.0)
            self.assertAlmostEqual(p.pdf_height_pt, 720.0)

    def test_02_multipage_pdf_ids_coords_and_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf_path = _create_synthetic_pdf(tmp_path / "multi.pdf", num_pages=2, width_pt=360, height_pt=360)
            out_dir = tmp_path / "artifacts"

            res = analyze_pdf(
                pdf_path,
                document_id="doc_001",
                dpi=144,  # 360 pt * 144 / 72 = 720x720 px
                output_dir=out_dir,
                predictor=_PageAwareMockPredictor(),
            )
            self.assertEqual(res["status"], "success")
            self.assertEqual(res["page_count"], 2)
            self.assertEqual(res["pages_processed"], 2)
            self.assertEqual(res["pages_failed"], 0)
            self.assertEqual(res["assessment"], "suspicious_regions_detected")

            # Evidence IDs globally unique across pages and matching ^[A-Z]{2,5}-[0-9]{3}$
            ids = [f["evidence_id"] for f in res["findings"]]
            self.assertEqual(ids, ["VIS-001", "VIS-002", "VIS-003"])
            self.assertEqual([f["page"] for f in res["findings"]], [1, 2, 2])

            # Coordinate mapping: [64, 64, 128, 128] in 512x512 -> [90, 90, 180, 180] in 720x720 px
            # and [45.0, 45.0, 90.0, 90.0] in 360x360 PDF points
            self.assertEqual(res["findings"][0]["bbox"], [90, 90, 180, 180])
            self.assertEqual(res["findings"][0]["bbox_pdf_points"], [45.0, 45.0, 90.0, 90.0])

            # Page-aware artifact filenames
            self.assertTrue((out_dir / "doc_001_page_001_overlay.png").is_file())
            self.assertTrue((out_dir / "doc_001_page_002_overlay.png").is_file())
            self.assertTrue((out_dir / "doc_001_page_001_probability_map.npy").is_file())

    def test_03_empty_findings_across_pages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _create_synthetic_pdf(Path(tmp) / "empty_findings.pdf", num_pages=2)
            res = analyze_pdf(
                pdf_path,
                document_id="doc_clean",
                dpi=100,
                generate_artifacts=False,
                predictor=_EmptyMockPredictor(),
            )
            self.assertEqual(res["status"], "success")
            self.assertEqual(res["assessment"], "inconclusive")
            self.assertEqual(res["findings"], [])
            self.assertEqual(res["errors"], [])

    def test_04_missing_corrupted_encrypted_and_limits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # Missing PDF
            missing_res = analyze_pdf(tmp_path / "missing.pdf", document_id="doc_missing")
            self.assertEqual(missing_res["status"], "failed")
            self.assertEqual(missing_res["findings"], [])

            # Corrupted PDF
            corrupt_path = tmp_path / "corrupt.pdf"
            corrupt_path.write_bytes(b"%PDF-1.4\ncorrupted_binary_garbage")
            corrupt_res = analyze_pdf(corrupt_path, document_id="doc_corrupt")
            self.assertEqual(corrupt_res["status"], "failed")

            # Encrypted PDF
            enc_path = _create_synthetic_pdf(tmp_path / "enc.pdf", num_pages=1, encrypt_password="secret")
            with self.assertRaises(ValueError) as ctx:
                validate_pdf(enc_path)
            self.assertIn("Encrypted", str(ctx.exception))

            # Page-count limit
            three_page = _create_synthetic_pdf(tmp_path / "three.pdf", num_pages=3)
            with self.assertRaises(ValueError) as ctx_pages:
                validate_pdf(three_page, PDFRenderConfig(max_pages=2))
            self.assertIn("page count", str(ctx_pages.exception))

            # File-size limit
            with self.assertRaises(ValueError) as ctx_size:
                validate_pdf(three_page, PDFRenderConfig(max_file_size_mb=0.0001))
            self.assertIn("size", str(ctx_size.exception))

    def test_05_partial_failure_on_individual_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _create_synthetic_pdf(Path(tmp) / "partial.pdf", num_pages=2)
            from pdf_processing import pdf_analyzer

            orig_render = pdf_analyzer.render_pdf_page

            def flaky_render(doc, page_index, cfg, cumulative_pixels=0):
                if page_index == 1:
                    raise RuntimeError("Simulated page 2 render failure")
                return orig_render(doc, page_index, cfg, cumulative_pixels=cumulative_pixels)

            with patch("pdf_processing.pdf_analyzer.render_pdf_page", side_effect=flaky_render):
                res = analyze_pdf(
                    pdf_path,
                    document_id="doc_partial",
                    dpi=100,
                    generate_artifacts=False,
                    predictor=_PageAwareMockPredictor(),
                )

            self.assertEqual(res["status"], "partial")
            self.assertEqual(res["pages_processed"], 1)
            self.assertEqual(res["pages_failed"], 1)
            self.assertEqual(len(res["findings"]), 1)
            self.assertEqual(res["findings"][0]["evidence_id"], "VIS-001")
            self.assertEqual(len(res["errors"]), 1)
            self.assertEqual(res["errors"][0]["page"], 2)

    def test_06_real_segformer_inference_on_multipage_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf_path = _create_synthetic_pdf(tmp_path / "real_test.pdf", num_pages=2)
            out_dir = tmp_path / "real_out"
            res = analyze_pdf(
                pdf_path,
                document_id="doc_real_pdf",
                dpi=150,
                output_dir=out_dir,
                device="cpu",
            )
            self.assertEqual(res["status"], "success")
            self.assertEqual(res["pages_processed"], 2)
            self.assertEqual(res["model"]["version"], "segformer_b0_epoch10")
            self.assertTrue(res["model"]["is_trained_model"])
            self.assertTrue((out_dir / "doc_real_pdf_page_001_overlay.png").is_file())
            self.assertTrue((out_dir / "doc_real_pdf_page_002_overlay.png").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
