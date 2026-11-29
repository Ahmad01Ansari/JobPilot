"""Unit tests for GlassdoorProfileSync idempotent diffing and setup_profile dispatch."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

from platforms.glassdoor.profile_sync import GlassdoorProfileSync
from platforms.router import PlatformRouter


class TestGlassdoorProfileSync(unittest.TestCase):
    """Validates non-duplicate diffing and router dispatch for Glassdoor setup_profile."""

    def test_is_present_in_section(self) -> None:
        txt = "Skills\nPython\nSQL\nDocker"
        self.assertTrue(GlassdoorProfileSync.is_present_in_section("Python", txt))
        self.assertFalse(GlassdoorProfileSync.is_present_in_section("Kubernetes", txt))

    def test_router_dispatches_glassdoor_setup_profile(self) -> None:
        router = PlatformRouter.__new__(PlatformRouter)
        mock_plat = MagicMock()
        mock_plat.login.return_value = True
        mock_plat.sync_profile.return_value = {
            "platform": "glassdoor",
            "mode": "setup_profile",
            "status": "completed",
            "updated_fields": ["resume"],
            "skipped_fields": ["skills_existing (3)"],
            "errors": [],
            "verified": True,
        }
        router.glassdoor_platform = mock_plat

        res = router.run_glassdoor(mode="setup_profile")
        mock_plat.sync_profile.assert_called_once()
        mock_plat.search_and_apply.assert_not_called()
        self.assertEqual(res["mode"], "setup_profile")
        self.assertTrue(res["verified"])


if __name__ == "__main__":
    unittest.main()
