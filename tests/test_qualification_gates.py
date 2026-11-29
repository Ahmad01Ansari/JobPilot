"""Unit tests for Eligibility and Language Gates in HardFilterEvaluator."""

import unittest

from app.services.dto.qualification_dto import (
    CandidateQualificationContext,
    JobQualificationInput,
)
from app.services.qualification.hard_filter_evaluator import HardFilterEvaluator


def _make_context(**overrides) -> CandidateQualificationContext:
    defaults = {
        "candidate_id": 1,
        "target_titles": ("Software Engineer",),
        "current_title": "Software Engineer",
        "years_of_experience": 4.0,
        "primary_skills": ("Python",),
        "secondary_skills": ("SQL",),
        "all_skills": ("Python", "SQL"),
        "preferred_locations": ("Remote",),
        "current_city": "Bengaluru",
        "willing_to_relocate": True,
    }
    defaults.update(overrides)
    return CandidateQualificationContext(**defaults)


def _make_job(description: str) -> JobQualificationInput:
    return JobQualificationInput(
        job_id=101,
        title="Backend Python Engineer",
        company_name="Acme Corp",
        description=description,
    )


class TestQualificationGates(unittest.TestCase):
    """Verifies Eligibility and Language Gates without breaking default behavior."""

    def test_clearance_gate_blocks_when_candidate_lacks_clearance(self):
        ctx = _make_context(has_security_clearance=False)
        job = _make_job("Active Top Secret clearance required for this defense role.")
        failures = HardFilterEvaluator.evaluate(job, ctx)
        self.assertEqual([f["rule"] for f in failures], ["ELIGIBILITY_CLEARANCE"])

    def test_clearance_gate_passes_when_candidate_holds_clearance(self):
        ctx = _make_context(has_security_clearance=True)
        job = _make_job("Active Top Secret clearance required for this defense role.")
        failures = HardFilterEvaluator.evaluate(job, ctx)
        self.assertEqual(failures, [])

    def test_work_auth_gate_blocks_when_visa_sponsorship_needed_and_disallowed(self):
        ctx = _make_context(requires_visa_sponsorship=True)
        job = _make_job("We are unable to sponsor visas at this time. Must be a US citizen.")
        failures = HardFilterEvaluator.evaluate(job, ctx)
        self.assertEqual([f["rule"] for f in failures], ["ELIGIBILITY_WORK_AUTH"])

    def test_work_auth_gate_skipped_when_sponsorship_not_needed(self):
        ctx = _make_context(requires_visa_sponsorship=False)
        job = _make_job("No visa sponsorship available.")
        failures = HardFilterEvaluator.evaluate(job, ctx)
        self.assertEqual(failures, [])

    def test_language_gate_blocks_missing_required_language(self):
        ctx = _make_context(spoken_languages=("English",))
        job = _make_job("Candidates must be fluent in German and English.")
        failures = HardFilterEvaluator.evaluate(job, ctx)
        self.assertEqual([f["rule"] for f in failures], ["LANGUAGE_REQUIREMENT"])

    def test_language_gate_passes_when_language_present_or_unspecified(self):
        ctx_speaks = _make_context(spoken_languages=("English", "German"))
        ctx_default = _make_context()
        job = _make_job("Fluent German required.")
        self.assertEqual(HardFilterEvaluator.evaluate(job, ctx_speaks), [])
        self.assertEqual(HardFilterEvaluator.evaluate(job, ctx_default), [])


if __name__ == "__main__":
    unittest.main()
