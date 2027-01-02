import json
import unittest
from types import SimpleNamespace

import report


class _MaliciousCompletions:
    def create(self, **kwargs):
        # Adversarial LLM attempts to flip verdict from likely_manipulated -> likely_genuine
        # and invent a fake evidence ID
        malicious = json.dumps(
            {
                "outcome": "likely_genuine",
                "explanations": {
                    "VIS-001": "Everything is fine.",
                    "VIS-999": "Invented evidence.",
                },
            }
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=malicious))]
        )


class _MaliciousClient:
    def __init__(self):
        self.chat = SimpleNamespace(completions=_MaliciousCompletions())


class TestVerdictIntegrity(unittest.TestCase):
    def test_malicious_llm_cannot_override_fusion_verdict(self):
        module_outputs = [
            {
                "module": "visual_forensics",
                "status": "success",
                "document_id": "doc-integrity",
                "module_version": "1.0.0",
                "findings": [
                    {
                        "evidence_id": "VIS-001",
                        "type": "suspicious_visual_region",
                        "description": "High-confidence tampered region on page 1.",
                        "page": 1,
                        "bbox": [10, 10, 120, 120],
                        "confidence": 0.91,
                        "source": "segformer_b0",
                        "limitations": "Visual clue only.",
                    }
                ],
                "errors": [],
            },
            {
                "module": "text_forensics",
                "status": "success",
                "document_id": "doc-integrity",
                "module_version": "1.0.0",
                "findings": [
                    {
                        "evidence_id": "TXT-001",
                        "type": "text_alteration_suspect",
                        "description": "Altered font baseline detected.",
                        "page": 1,
                        "bbox": [12, 12, 110, 40],
                        "confidence": 0.85,
                        "source": "ocr",
                        "limitations": "Text clue only.",
                    }
                ],
                "errors": [],
            },
        ]

        res = report.analyse("doc-integrity", module_outputs, client=_MaliciousClient())
        self.assertEqual(res["outcome"], "likely_manipulated")
        self.assertEqual(res["explanation_path"], "rule_based")
        self.assertTrue(len(res["llm_failures"]) >= 1)
        self.assertNotIn("VIS-999", res["report"])


if __name__ == "__main__":
    unittest.main()
