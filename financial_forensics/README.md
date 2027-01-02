# DocuTrust Financial Forensics v2

## Purpose
Financial Forensics checks internal numerical consistency in invoices, receipts
and other financial documents. It is evidence-producing analysis, not proof of fraud.

## Usage

```python
from financial_forensics import analyze_document

result = analyze_document(
    "path/to/invoice.pdf",
    document_id="invoice-001",
)
```

For already-extracted OCR segments:

```python
from financial_forensics import analyze_segments

result = analyze_segments(ocr_segments, document_id="invoice-001")
```

Each segment should contain:
- `text`: recognised text
- `bbox`: `[x1, y1, x2, y2]` in page-image pixels
- `page`: 1-based page number
- optional `ocr_confidence`

## Extraction strategy

1. For digitally-generated PDFs, extract selectable text directly with PyMuPDF.
   This avoids OCR digit substitutions and provides page coordinates scaled to
   the configured PDF render DPI.
2. For scanned PDFs and image documents, reuse `text_forensics.analyze_document`
   and its PaddleOCR output.
3. The module does not initialise a second OCR engine.

## Checks implemented

- Subtotal + tax components + shipping/service charges + rounding - discounts
  against the declared grand total.
- Tax amount against an explicitly stated percentage and subtotal.
- Quantity × unit price against line-item amount, but only below a recognised
  quantity/unit-price/amount table header.
- Sum of recognised line items against declared subtotal.
- Conflicting repeated subtotal or grand-total values.
- Explicit currency-marker disagreement between subtotal and grand total.
- Indian and international comma grouping, decimal amounts and common currencies.

## Evidence output

Findings use the existing DocuTrust evidence fields:
`evidence_id`, `type`, `description`, `confidence`, `severity`, `source`,
`limitations`, and optional `page`/`bbox`. IDs use `FIN-###`.

`confidence` is a rule-strength indicator, not a calibrated probability of fraud.
Bounding boxes use the same page-image coordinate convention as Textual Forensics.

## Limitations

- Financial labels are currently English-centric.
- Complex multi-rate taxes, inclusive taxes, deposits, withholding, credits,
  split payments and multi-currency conversions need document-specific rules.
- Scanned documents still depend on OCR quality.
- A mismatch can be caused by an OCR error, missing field or accounting convention.
  It should be reviewed alongside visual/textual/metadata evidence.
- A document with no recognisable financial fields returns `partial`, never a
  clean result.

## Tests

Run:

```bash
python -m unittest discover -s tests -p "test_financial_forensics.py" -v
```
