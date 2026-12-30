import os, tempfile, unittest
from PIL import Image
import text_forensics as tf


def seg(text, x=0, y=0, w=80, h=20):
    return {"text": text, "bbox": [x, y, x + w, y + h]}


def kinds(segments):
    return [f["type"] for f in tf.detect_anomalies(segments, 1)]


class FakeOCR:
    def predict(self, path):
        return [{"res": {"rec_texts": ["Total: 500"], "rec_scores": [0.9],
                         "rec_polys": [[[0, 0], [80, 0], [80, 20], [0, 20]]]}}]


class Tests(unittest.TestCase):
    def test_normalise(self):
        self.assertEqual(tf.normalise_text("  Hello   WORLD "), "hello world")

    def test_overlap(self):
        self.assertIn("text_box_overlap", kinds([seg("Invoice", 10, 10), seg("Number", 40, 12)]))

    def test_spacing_flags_correct_row(self):
        data = [seg("aaa"), seg("bbb", 200)] + [seg(f"r{y}", 0, y) for y in (30, 60, 90, 300, 330)]
        hits = [f for f in tf.detect_anomalies(data, 1) if f["type"] == "unusual_spacing"]
        self.assertEqual([f["bbox"][1] for f in hits], [300])

    def test_alignment(self):
        data = [seg(f"row{i}", 12 if i == 2 else 0, i * 30) for i in range(5)]
        self.assertIn("alignment_anomaly", kinds(data))

    def test_baseline(self):
        data = [seg("one", 0, 0), seg("two", 100, 0), seg("six", 200, 7)]
        self.assertIn("baseline_inconsistency", kinds(data))

    def test_clean_rows(self):
        self.assertEqual(kinds([seg(f"row number {i}", 0, i * 30) for i in range(6)]), [])

    def test_value_mismatch(self):
        data = [seg("Total: 5,000.00"), seg("Total: 9000.00", 0, 200)]
        self.assertEqual(len(tf.detect_value_mismatches(data)), 1)

    def test_split_label_and_subtotal(self):
        data = [seg("Total"), seg("500", 200), seg("Subtotal: 400", 0, 50), seg("Total: 500.00", 0, 100)]
        self.assertEqual(tf.detect_value_mismatches(data), [])

    def _run(self, size):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png")
            Image.new("RGB", size, "white").save(p)
            return tf.analyze_document(p, ocr=FakeOCR())

    def test_pipeline_with_fake_ocr(self):
        out = self._run((100, 100))
        self.assertEqual((out["status"], len(out["extracted_text"])), ("success", 1))

    def test_dimension_limit(self):
        self.assertEqual(self._run((6000, 5000))["errors"][0]["code"], "LIMIT_EXCEEDED")


if __name__ == "__main__":
    unittest.main()
