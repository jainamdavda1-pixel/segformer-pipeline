"""Unit, contract, thread-safety, and fusion integration tests for docutrust_meta.py."""
from __future__ import annotations

import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from docutrust_meta import MODULE_NAME, analyse_document
from report import analyse as run_fusion
from shared.contracts.validator import validate_module_output


class TestMetadataForensics(unittest.TestCase):
    def test_01_pdf_metadata_structure_and_contract(self) -> None:
        sample_pdf = ROOT / "samples" / "clean_test.pdf"
        out = analyse_document(str(sample_pdf), "meta_pdf_001")
        self.assertEqual(out["module"], MODULE_NAME)
        self.assertIn(out["status"], ("success", "partial"))
        ok, errs = validate_module_output(out)
        self.assertTrue(ok, errs)

        fused = run_fusion("meta_pdf_001", [out])
        self.assertEqual(fused["module_status"]["metadata_forensics"], out["status"])

    def test_02_image_metadata_and_contract(self) -> None:
        sample_png = ROOT / "samples" / "clean.png"
        out = analyse_document(str(sample_png), "meta_img_001")
        self.assertEqual(out["module"], MODULE_NAME)
        self.assertEqual(out["status"], "success")
        ok, errs = validate_module_output(out)
        self.assertTrue(ok, errs)

    def test_03_worker_thread_compatibility_for_fastapi(self) -> None:
        sample_pdf = ROOT / "samples" / "clean_test.pdf"
        with ThreadPoolExecutor(max_workers=1) as pool:
            out = pool.submit(analyse_document, str(sample_pdf), "meta_thread_001").result()
        self.assertIn(out["status"], ("success", "partial"))
        ok, errs = validate_module_output(out)
        self.assertTrue(ok, errs)

    def test_04_cover_and_retype_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "covered.pdf"
            doc = fitz.open()
            page = doc.new_page(width=400, height=400)
            page.insert_text((50, 100), "Original Total: 100.00", fontsize=12)
            page.draw_rect(fitz.Rect(45, 85, 220, 110), color=None, fill=(1, 1, 1))
            page.insert_text((50, 100), "Edited Total: 900.00", fontsize=12)
            doc.save(str(pdf_path))
            doc.close()

            out = analyse_document(str(pdf_path), "meta_cov_001")
            types = {f["type"] for f in out["findings"]}
            self.assertIn("covered_text", types)
            ok, errs = validate_module_output(out)
            self.assertTrue(ok, errs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
