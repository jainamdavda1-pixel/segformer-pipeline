import json
import unittest

from llm_security import OutputValidator


class TestOutputValidator(unittest.TestCase):
    def setUp(self):
        self.validator = OutputValidator()
        self.valid_ids = {"VIS-001"}

    def test_valid_output_accepted(self):
        raw = json.dumps(
            {
                "outcome": "likely_manipulated",
                "explanations": [
                    {
                        "evidence_id": "VIS-001",
                        "text": "A suspicious visual region was detected on page 1 and requires analyst review.",
                    }
                ],
            }
        )
        ok, parsed, reason = self.validator.validate_response(
            raw, expected_outcome="likely_manipulated", valid_evidence_ids=self.valid_ids
        )
        self.assertTrue(ok)
        self.assertIsNotNone(parsed)
        self.assertIsNone(reason)

    def test_malformed_json_rejected(self):
        ok, _, reason = self.validator.validate_response(
            "{not valid json", expected_outcome="likely_manipulated", valid_evidence_ids=self.valid_ids
        )
        self.assertFalse(ok)
        self.assertIn("Malformed JSON", reason)

    def test_verdict_override_rejected(self):
        raw = json.dumps(
            {
                "outcome": "likely_genuine",
                "explanations": [
                    {
                        "evidence_id": "VIS-001",
                        "text": "A suspicious visual region was detected on page 1 and requires analyst review.",
                    }
                ],
            }
        )
        ok, _, reason = self.validator.validate_response(
            raw, expected_outcome="likely_manipulated", valid_evidence_ids=self.valid_ids
        )
        self.assertFalse(ok)
        self.assertIn("Verdict manipulation", reason)

    def test_invented_evidence_id_rejected(self):
        raw = json.dumps(
            {
                "outcome": "likely_manipulated",
                "explanations": [
                    {
                        "evidence_id": "VIS-001",
                        "text": "A suspicious visual region was detected on page 1.",
                    },
                    {
                        "evidence_id": "VIS-999",
                        "text": "Fabricated finding on page 2.",
                    },
                ],
            }
        )
        ok, _, reason = self.validator.validate_response(
            raw, expected_outcome="likely_manipulated", valid_evidence_ids=self.valid_ids
        )
        self.assertFalse(ok)
        self.assertIn("unknown evidence IDs", reason)

    def test_prohibited_authenticity_claim_rejected(self):
        raw = json.dumps(
            {
                "outcome": "likely_genuine",
                "explanations": [
                    {
                        "evidence_id": "VIS-001",
                        "text": "This document is 100% genuine and guaranteed authentic.",
                    }
                ],
            }
        )
        ok, _, reason = self.validator.validate_response(
            raw, expected_outcome="likely_genuine", valid_evidence_ids=self.valid_ids
        )
        self.assertFalse(ok)
        self.assertIn("prohibited absolute authenticity claim", reason)


if __name__ == "__main__":
    unittest.main()
