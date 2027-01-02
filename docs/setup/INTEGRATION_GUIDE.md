# Integration Guide

1. **Run Visual Forensics:**
   - Image: `visual_forensics.analyze_for_evidence(path, document_id="doc_001", output_dir="storage/artifacts")`
   - Multi-page PDF: `visual_forensics.analyze_pdf(pdf_path, document_id="doc_001", dpi=200, output_dir="storage/artifacts")`
2. **Run Textual Forensics (Textual Forensics):**
   - `text_forensics.analyze_document(path, document_id="doc_001")`
3. **Validate Before Fusion:**
   - Call `shared.contracts.validator.validate_module_output(output)` on each module response.
4. **Fuse & Explain (Evidence Fusion – Read-Only):**
   - Call `report.analyse(document_id, [m1_output, m2_output, m3_output])`.
