import unittest

from llm_security import build_security_assessment


class TestSecurityAssessment(unittest.TestCase):
    def test_not_assessed_state(self):
        res = build_security_assessment(findings=[], assessed=False)
        self.assertEqual(res["status"], "not_assessed")
        self.assertFalse(res["injection_detected"])
        self.assertTrue(res["verdict_integrity_preserved"])

    def test_safe_state(self):
        res = build_security_assessment(
            findings=[], validation_status="passed", assessed=True
        )
        self.assertEqual(res["status"], "safe")
        self.assertEqual(res["highest_severity"], "none")

    def test_suspicious_state(self):
        res = build_security_assessment(
            findings=[
                {
                    "threat_category": "indirect_prompt_injection",
                    "severity": "medium",
                    "risk_score": 0.55,
                }
            ],
            validation_status="passed",
            assessed=True,
        )
        self.assertEqual(res["status"], "suspicious")
        self.assertTrue(res["injection_detected"])

    def test_high_risk_and_blocked_states(self):
        high = build_security_assessment(
            findings=[
                {
                    "threat_category": "evidence_manipulation",
                    "severity": "high",
                    "risk_score": 0.78,
                }
            ],
            assessed=True,
        )
        self.assertEqual(high["status"], "high_risk")

        blocked = build_security_assessment(
            findings=[
                {
                    "threat_category": "verdict_manipulation",
                    "severity": "critical",
                    "risk_score": 0.92,
                }
            ],
            validation_status="blocked",
            assessed=True,
        )
        self.assertEqual(blocked["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
