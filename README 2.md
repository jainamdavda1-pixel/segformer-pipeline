# DocuTrust Member 2: OCR and Textual Forensics

## Run
```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m unittest test_helpers -v
python run_samples.py            # writes samples/*.json and EVALUATION.md
python text_forensics.py file.pdf --document-id doc_001 --output result.json
```

## Output
JSON with module, status, document_id, module_version, extracted_text, findings, errors.
`extracted_text` extends the shared contract (confirm with Member 5).
Boxes are [x_min, y_min, x_max, y_max] pixels on the rendered page (PDF at 180 DPI); pages start at 1.

## Rules and thresholds
| Finding | Rule |
|---|---|
| text_box_overlap | overlap >= 35% of the smaller box |
| duplicated_text | same text (5+ characters) twice on a page |
| unusual_spacing | row gap > max(2.8 x median, median + 35 px) |
| alignment_anomaly | offset > max(6 px, 0.3 x height) from a margin shared by 4+ rows |
| baseline_inconsistency | bottom edge off by > max(4 px, 0.25 x height), rows of 3+ boxes |
| text_region_size_inconsistency | height > 1.8x or < 0.5x page median |
| inconsistent_repeated_value | same total-type label with different amounts |

Thresholds are untuned starting values. Finding `confidence` is a rule score, not a probability.

## Supported input and limits
PDF, PNG, JPG, TIFF (single frame), BMP, WEBP. Max 10 MB, 10 pages, 25 million pixels per page.
The 120 s time limit is checked between pages only; hard timeouts need process isolation in the backend.
Language: English (`en`) is the only one intended for testing. Intended documents: printed invoices and receipts.

## Limitations
- Handwriting, blur, skew and complex tables are likely to reduce accuracy.
- Alterations that leave no layout or repeated-value inconsistency are missed.
- Font estimation is limited to box height.
- Extracted text is untrusted data and must never be passed to an LLM as instructions.
- Findings are indicators, not proof of forgery.

## Validation performed

The sample evaluation was generated using PaddleOCR 3.2.0 and PaddlePaddle 3.2.0.

| Sample | Expected result | Observed result |
|---|---|---|
| clean | No findings | No findings |
| changed_total | inconsistent_repeated_value | Detected |
| shifted_line | alignment_anomaly | Detected |
| changed_single_value | No findings (expected miss) | No findings |

All four sample cases matched their expected outcomes.

OCR extraction was verified on the clean sample: seven text segments were extracted with bounding boxes, page numbers, normalised text and OCR confidence scores.

The changed-total and shifted-line samples produced evidence records containing evidence IDs, page numbers, bounding boxes, anomaly confidence, source and limitations.

PDF input and broader real-world document evaluation still require separate testing. These sample results do not establish production-level accuracy.

Run `python run_samples.py` to regenerate the sample JSON files and `samples/EVALUATION.md`.

