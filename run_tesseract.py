"""Fallback sample run using Tesseract instead of PaddleOCR."""
import pytesseract, runpy
import text_forensics as tf


class TesseractOCR:
    def predict(self, path):
        d = pytesseract.image_to_data(path, config="--psm 6", output_type=pytesseract.Output.DICT)
        lines = {}
        for i, word in enumerate(d["text"]):
            if word.strip():
                key = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
                lines.setdefault(key, []).append(i)
        texts, scores, polys = [], [], []
        for ids in lines.values():
            x1 = min(d["left"][i] for i in ids)
            y1 = min(d["top"][i] for i in ids)
            x2 = max(d["left"][i] + d["width"][i] for i in ids)
            y2 = max(d["top"][i] + d["height"][i] for i in ids)
            texts.append(" ".join(d["text"][i] for i in ids))
            scores.append(sum(float(d["conf"][i]) for i in ids) / len(ids) / 100)
            polys.append([[x1, y1], [x2, y1], [x2, y2], [x1, y2]])
        return [{"res": {"rec_texts": texts, "rec_scores": scores, "rec_polys": polys}}]


tf._create_ocr = lambda language: TesseractOCR()
runpy.run_path("run_samples.py", run_name="__main__")
p = tf.Path("samples/EVALUATION.md")
p.write_text("OCR engine used for this run: Tesseract (not PaddleOCR).\n\n" + p.read_text())
