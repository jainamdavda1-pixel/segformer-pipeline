"""Contract validation and Visual + Textual Forensics -> Evidence Fusion integration tests."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from report import analyse as run_evidence_fusion
from shared.contracts.validator import ContractValidationError, assert_valid_module_output, validate_module_output
from text_forensics import analyze_document as run_textual_ocr
from visual_forensics import analyze_for_evidence, analyze_pdf


class _FakeOCR:
    def predict(self, path):
        return [
            {
                "res": {
                    "rec_texts": ["Total: 500", "Total: 900"],
                    "rec_scores": [0.95, 0.92],
                    "rec_polys": [
                        [[10, 10], [110, 10], [110, 30], [10, 30]],
                        [[10, 100], [110, 100], [110, 120], [10, 120]],
                    ],
                }
            }
        ]


class _MockVisualPredictor:
    model_name = "SegFormer-B0"
    architecture = "segformer"
    model_version = "segformer_b0_epoch10"
    is_trained_model = True
    device = "cpu"
    threshold = 0.5

    def __call__(self, model_input: np.ndarray) -> np.ndarray:
        prob = np.full((512, 512), 0.05, dtype=np.float32)
        prob[50:120, 50:140] = 0.88
        return prob


class TestContractsAndFusionIntegration(unittest.TestCase):
    def test_01_valid_visual_and_textual_pass_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "doc.png"
            Image.new("RGB", (600, 800), "white").save(img_path)

            m1 = analyze_for_evidence(str(img_path), document_id="doc_int_001", page=1, predictor=_MockVisualPredictor())
            m2 = run_textual_ocr(str(img_path), document_id="doc_int_001", ocr=_FakeOCR())

            ok1, err1 = validate_module_output(m1)
            ok2, err2 = validate_module_output(m2)
            self.assertTrue(ok1, f"Visual Forensics contract errors: {err1}")
            self.assertTrue(ok2, f"Textual Forensics contract errors: {err2}")

            # Pass directly into Evidence Fusion's untouched report.analyse()
            fused = run_evidence_fusion("doc_int_001", [m1, m2])
            self.assertEqual(fused["document_id"], "doc_int_001")
            self.assertEqual(fused["module_status"]["visual_forensics"], "success")
            self.assertEqual(fused["module_status"]["text_forensics"], "success")
            self.assertEqual(fused["module_status"]["metadata_forensics"], "missing")
            self.assertIn(fused["outcome"], ("likely_manipulated", "inconclusive", "likely_genuine"))
            self.assertEqual(fused["explanation_path"], "rule_based")

    def test_02_contract_rejects_invalid_ids_confidence_status_and_types(self) -> None:
        bad_id = {
            "module": "visual_forensics",
            "status": "success",
            "document_id": "d1",
            "module_version": "1.0.0",
            "findings": [{"evidence_id": "VIS-P01-001", "type": "tampered_region", "description": "x", "confidence": 0.8}],
            "errors": [],
        }
        ok, _ = validate_module_output(bad_id)
        self.assertFalse(ok)

        bad_conf = {
            "module": "visual_forensics",
            "status": "success",
            "document_id": "d1",
            "module_version": "1.0.0",
            "findings": [{"evidence_id": "VIS-001", "type": "tampered_region", "description": "x", "confidence": 1.5}],
            "errors": [],
        }
        with self.assertRaises(ContractValidationError):
            assert_valid_module_output(bad_conf)

        bad_status = {
            "module": "text_forensics",
            "status": "partial_success",
            "document_id": "d1",
            "module_version": "0.2.0",
            "findings": [],
            "errors": [],
        }
        ok_st, _ = validate_module_output(bad_status)
        self.assertFalse(ok_st)

    def test_03_textual_failure_and_unsupported_statuses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_ext = Path(tmp) / "notes.txt"
            bad_ext.write_text("hello")
            m2_unsup = run_textual_ocr(str(bad_ext), document_id="d_unsup", ocr=_FakeOCR())
            self.assertEqual(m2_unsup["status"], "unsupported")
            self.assertTrue(validate_module_output(m2_unsup)[0])

            m2_miss = run_textual_ocr(str(Path(tmp) / "missing.png"), document_id="d_miss", ocr=_FakeOCR())
            self.assertEqual(m2_miss["status"], "failed")
            self.assertTrue(validate_module_output(m2_miss)[0])

    def test_04_visual_pdf_unsupported_and_multipage_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_p = Path(tmp) / "test.pdf"
            pdf_p.write_bytes(b"%PDF-1.4\n")
            m1_unsup = analyze_for_evidence(str(pdf_p), document_id="d_pdf")
            self.assertEqual(m1_unsup["status"], "unsupported")
            self.assertTrue(validate_module_output(m1_unsup)[0])

        import pymupdf as fitz
        with tempfile.TemporaryDirectory() as tmp:
            real_pdf = Path(tmp) / "two_pages.pdf"
            doc = fitz.open()
            for i in range(2):
                doc.new_page(width=400, height=400).insert_text((50, 50), f"Page {i + 1}")
            doc.save(str(real_pdf))
            doc.close()

            res = analyze_pdf(real_pdf, document_id="d_multi", dpi=100, generate_artifacts=False, predictor=_MockVisualPredictor())
            self.assertEqual(res["status"], "success")
            ok, errs = validate_module_output(res)
            self.assertTrue(ok, f"Multi-page PDF contract errors: {errs}")
            self.assertEqual([f["evidence_id"] for f in res["findings"]], ["VIS-001", "VIS-002"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
