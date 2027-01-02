"""Unit, contract, and fusion integration tests for financial_forensics v2.0.0."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from financial_forensics import analyze_document, analyze_segments
from report import analyse as run_fusion
from shared.contracts.validator import validate_module_output


def _seg(text: str, y: int, x1: int = 20, x2: int = 300, page: int = 1) -> dict:
    return {"text": text, "bbox": [x1, y, x2, y + 20], "page": page}


class TestFinancialForensics(unittest.TestCase):
    def test_01_consistent_invoice_passes_contract(self) -> None:
        segs = [
            _seg("Item   Qty   Unit Price   Amount", 20),
            _seg("Widget A 2 100.00 200.00", 60),
            _seg("Subtotal: $200.00", 110),
            _seg("Tax (10%): $20.00", 140),
            _seg("Grand Total: $220.00", 170),
        ]
        out = analyze_segments(segs, document_id="fin_clean")
        self.assertEqual(out["module"], "financial_forensics")
        self.assertEqual(out["status"], "success")
        self.assertEqual(out["findings"], [])
        ok, errs = validate_module_output(out)
        self.assertTrue(ok, errs)

    def test_02_total_tax_subtotal_line_item_mismatch_and_fusion(self) -> None:
        segs = [
            _seg("Item   Qty   Unit Price   Amount", 20),
            _seg("Item X 3 50.00 999.00", 60),
            _seg("Subtotal: $150.00", 110),
            _seg("GST (10%): $50.00", 140),
            _seg("Grand Total: $500.00", 170),
        ]
        out = analyze_segments(segs, document_id="fin_bad")
        types = {f["type"] for f in out["findings"]}
        self.assertIn("financial_line_item_mismatch", types)
        self.assertIn("financial_tax_calculation_mismatch", types)
        self.assertIn("financial_total_mismatch", types)
        ok, errs = validate_module_output(out)
        self.assertTrue(ok, errs)

        fused = run_fusion("fin_bad", [out])
        self.assertEqual(fused["module_status"]["financial_forensics"], "success")
        self.assertGreater(fused["module_scores"]["financial_forensics"], 0.0)

    def test_03_repeated_value_and_currency_mismatch(self) -> None:
        segs = [
            _seg("Subtotal: $100.00", 100, page=1),
            _seg("Subtotal: $250.00", 100, page=2),
            _seg("Grand Total: INR 250.00", 150, page=2),
        ]
        out = analyze_segments(segs, document_id="fin_rep")
        types = {f["type"] for f in out["findings"]}
        self.assertIn("financial_repeated_value_mismatch", types)
        self.assertIn("financial_currency_mismatch", types)
        ok, errs = validate_module_output(out)
        self.assertTrue(ok, errs)

    def test_04_native_pdf_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "invoice.pdf"
            doc = fitz.open()
            page = doc.new_page(width=500, height=500)
            page.insert_text((50, 80), "Subtotal: $100.00", fontsize=12)
            page.insert_text((50, 110), "Tax (10%): $10.00", fontsize=12)
            page.insert_text((50, 140), "Grand Total: $999.00", fontsize=12)
            doc.save(str(pdf_path))
            doc.close()

            out = analyze_document(str(pdf_path), document_id="fin_pdf")
            self.assertEqual(out["status"], "success")
            self.assertEqual(out.get("extraction_method"), "native_pdf_text")
            self.assertTrue(any(f["type"] == "financial_total_mismatch" for f in out["findings"]))
            ok, errs = validate_module_output(out)
            self.assertTrue(ok, errs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
