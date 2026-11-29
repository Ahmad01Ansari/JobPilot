"""Unit tests for IndeedProfileSync idempotent diffing and setup_profile dispatch."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

from platforms.indeed.profile_sync import IndeedProfileSync
from platforms.router import PlatformRouter


class TestIndeedProfileSync(unittest.TestCase):
    """Validates non-duplicate diffing and router dispatch for Indeed setup_profile."""

    def test_is_present_in_section(self) -> None:
        txt = "Skills\nPython\nAWS\nDocker"
        self.assertTrue(IndeedProfileSync.is_present_in_section("Python", txt))
        self.assertTrue(IndeedProfileSync.is_present_in_section("AWS", txt))
        self.assertFalse(IndeedProfileSync.is_present_in_section("Rust", txt))

    def test_router_dispatches_indeed_setup_profile(self) -> None:
        router = PlatformRouter.__new__(PlatformRouter)
        mock_plat = MagicMock()
        mock_plat.login.return_value = True
        mock_plat.sync_profile.return_value = {
            "platform": "indeed",
            "mode": "setup_profile",
            "status": "completed",
            "updated_fields": ["resume"],
            "skipped_fields": ["skills_existing (4)"],
            "errors": [],
            "verified": True,
        }
        router.indeed_platform = mock_plat

        res = router.run_indeed(mode="setup_profile")
        mock_plat.sync_profile.assert_called_once()
        mock_plat.search_and_apply.assert_not_called()
        self.assertEqual(res["mode"], "setup_profile")
        self.assertTrue(res["verified"])


if __name__ == "__main__":
    unittest.main()
