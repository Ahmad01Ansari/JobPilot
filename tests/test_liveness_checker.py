"""Unit tests for zero-token job liveness and expiry detection."""

import unittest

from app.services.dto.qualification_dto import CandidateQualificationContext, JobQualificationInput
from app.services.dto.qualification_enums import QualificationDecision
from app.services.qualification.liveness_checker import (
    JobLivenessChecker,
    LivenessStatus,
    normalize_for_match,
)
from app.services.qualification.qualification_engine import QualificationEngine


class TestJobLivenessChecker(unittest.TestCase):
    def setUp(self) -> None:
        self.checker = JobLivenessChecker()

    def test_normalize_quotes_and_diacritics(self) -> None:
        raw = "Cette offre n\u2019est plus disponible."
        self.assertEqual(normalize_for_match(raw), "Cette offre n'est plus disponible.")

    def test_detects_expired_banners(self) -> None:
        expired_samples = [
            "Sorry, this job is no longer available.",
            "The job you are trying to apply for has been filled.",
            "This position is no longer open to applicants.",
            "Cette offre n\u2019est plus disponible.",
            "Applications are now closed for this role.",
        ]
        for text in expired_samples:
            res = self.checker.check_text(text)
            self.assertEqual(res.status, LivenessStatus.EXPIRED, msg=text)

    def test_does_not_false_positive_on_live_copy(self) -> None:
        live_samples = [
            "This role is no longer open to relocation only; local candidates welcome.",
            "Once the application form has been filled out, click Submit.",
            "No longer accepting applications via email; please apply through our portal.",
            "Senior Python Engineer building distributed backend services with AWS and SQL.",
        ]
        for text in live_samples:
            res = self.checker.check_text(text)
            self.assertEqual(res.status, LivenessStatus.ACTIVE, msg=text)

    def test_blocks_unsafe_urls_fail_closed(self) -> None:
        res = self.checker.check_url("http://127.0.0.1:8080/internal-job")
        self.assertEqual(res.status, LivenessStatus.UNCERTAIN)

    def test_qualification_engine_rejects_expired_posting(self) -> None:
        engine = QualificationEngine()
        job = JobQualificationInput(
            job_id=999,
            title="Senior Python Developer",
            company_name="Acme Corp",
            description="Sorry, this job posting has expired and is no longer accepting applications.",
        )
        ctx = CandidateQualificationContext(
            candidate_id=1,
            target_titles=("Senior Python Developer",),
            current_title="Python Developer",
            years_of_experience=4.0,
            primary_skills=("Python", "SQL"),
            secondary_skills=(),
            all_skills=("Python", "SQL"),
            preferred_locations=("Remote",),
            current_city="Bengaluru",
            willing_to_relocate=True,
        )
        result = engine.qualify(job, ctx)
        self.assertEqual(result.decision, QualificationDecision.REJECTED)
        self.assertEqual(result.score, 0)
        self.assertTrue(
            any(f.get("rule") == "posting_liveness" for f in result.hard_filter_failures)
        )
        self.assertTrue(any("expired/closed" in r.lower() for r in result.negative_reasons))


if __name__ == "__main__":
    unittest.main()
