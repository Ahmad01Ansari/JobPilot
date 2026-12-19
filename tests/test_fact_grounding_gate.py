"""Unit tests for FactGroundingGate."""

import unittest

from app.services.ai.fact_grounding_gate import FactGroundingGate


class TestFactGroundingGate(unittest.TestCase):
    def setUp(self) -> None:
        self.gate = FactGroundingGate()

    def test_passes_when_claims_are_grounded(self) -> None:
        source = "Built Python automation saving 40% processing time over 3 years of experience."
        draft = "With 3 years of experience in Python, I cut processing time by 40%."
        report = self.gate.verify(draft, [source], candidate_years=3.0)
        self.assertTrue(report.passed)
        self.assertEqual(report.ungrounded_claims, [])
        self.assertEqual(report.placeholder_leaks, [])

    def test_flags_ungrounded_metrics_and_inflated_years(self) -> None:
        source = "Python developer with 3 years experience automating workflows."
        draft = "I bring 8 years of experience and boosted revenue by 250% using 5x pipelines."
        report = self.gate.verify(draft, [source], candidate_years=3.0)
        self.assertFalse(report.passed)
        self.assertIn("250%", report.ungrounded_claims)
        self.assertIn("5x", report.ungrounded_claims)
        self.assertTrue(any("8 years experience" in c for c in report.ungrounded_claims))

    def test_flags_unresolved_placeholders_and_forbidden_phrases(self) -> None:
        draft = "Dear [Recruiter Name], as an AI I am writing regarding {{role_title}} (TBD)."
        report = self.gate.verify(draft, [draft])
        self.assertFalse(report.passed)
        self.assertIn("[Recruiter Name]", report.placeholder_leaks)
        self.assertIn("{{role_title}}", report.placeholder_leaks)
        self.assertIn("TBD", report.placeholder_leaks)
        self.assertIn("as an ai", report.forbidden_phrases)


if __name__ == "__main__":
    unittest.main()
