"""Unit tests for LinkedInProfileSync idempotent diffing and setup_profile dispatch."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

from platforms.linkedin.profile_sync import LinkedInProfileSync
from platforms.router import PlatformRouter


class TestLinkedInProfileSync(unittest.TestCase):
    """Validates non-duplicate diffing and router dispatch for LinkedIn setup_profile."""

    def test_extract_existing_skills_and_skip_duplicates(self) -> None:
        labels = [
            "Edit Python skill",
            "Edit Amazon Web Services (AWS) skill",
            "Edit Agentic Automation skill",
        ]
        existing = LinkedInProfileSync.extract_existing_labels(labels, prefix="Edit ", suffix=" skill")
        self.assertTrue(LinkedInProfileSync.is_existing_item("Python", existing))
        self.assertTrue(LinkedInProfileSync.is_existing_item("AWS", existing))
        self.assertFalse(LinkedInProfileSync.is_existing_item("Docker", existing))

    def test_extract_existing_experience_and_skip_duplicates(self) -> None:
        labels = [
            "Edit RPA Developer at AventIQ",
            "Edit Software Engineer Intern at AventIQ",
        ]
        existing = LinkedInProfileSync.extract_existing_labels(labels, prefix="Edit ")
        self.assertTrue(LinkedInProfileSync.is_existing_experience("RPA Developer", "AventIQ", existing))
        self.assertTrue(LinkedInProfileSync.is_existing_experience("RPA Developer", "AventIQ AI", existing))
        self.assertFalse(LinkedInProfileSync.is_existing_experience("Backend Engineer", "Acme Corp", existing))

    def test_extract_existing_education_and_projects(self) -> None:
        edu_labels = ["Edit education Dr. A.P.J. Abdul Kalam Technical University"]
        edu_existing = LinkedInProfileSync.extract_existing_labels(edu_labels, prefix="Edit education ")
        self.assertTrue(LinkedInProfileSync.is_existing_item("Dr. A.P.J. Abdul Kalam Technical University", edu_existing))
        self.assertFalse(LinkedInProfileSync.is_existing_item("IIT Delhi", edu_existing))

        proj_labels = ["Edit project Car Fleet Management Automation"]
        proj_existing = LinkedInProfileSync.extract_existing_labels(proj_labels, prefix="Edit project ")
        self.assertTrue(LinkedInProfileSync.is_existing_item("Car Fleet Management Automation", proj_existing))
        self.assertFalse(LinkedInProfileSync.is_existing_item("JobPilot AI", proj_existing))

    def test_router_dispatches_setup_profile(self) -> None:
        router = PlatformRouter.__new__(PlatformRouter)
        mock_plat = MagicMock()
        mock_plat.login.return_value = True
        mock_plat.sync_profile.return_value = {
            "platform": "linkedin",
            "mode": "setup_profile",
            "status": "completed",
            "updated_fields": ["skills (+1)"],
            "skipped_fields": ["experience_existing (2)"],
            "errors": [],
            "verified": True,
        }
        router.linkedin_platform = mock_plat

        res = router.run_linkedin(mode="setup_profile")
        mock_plat.sync_profile.assert_called_once()
        mock_plat.search_and_apply.assert_not_called()
        self.assertEqual(res["mode"], "setup_profile")
        self.assertTrue(res["verified"])


if __name__ == "__main__":
    unittest.main()
