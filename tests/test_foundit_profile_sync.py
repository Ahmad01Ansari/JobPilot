"""Unit tests for FounditProfileSync idempotent diffing and setup_profile dispatch."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

from platforms.foundit.profile_sync import FounditProfileSync
from platforms.router import PlatformRouter


class TestFounditProfileSync(unittest.TestCase):
    """Validates non-duplicate diffing and router dispatch for Foundit setup_profile."""

    def test_is_present_in_section(self) -> None:
        txt = "Key Skills\nPython\nSQL\nAutomation Anywhere"
        self.assertTrue(FounditProfileSync.is_present_in_section("Python", txt))
        self.assertTrue(FounditProfileSync.is_present_in_section("Automation Anywhere", txt))
        self.assertFalse(FounditProfileSync.is_present_in_section("Terraform", txt))

    def test_router_dispatches_foundit_setup_profile(self) -> None:
        router = PlatformRouter.__new__(PlatformRouter)
        mock_plat = MagicMock()
        mock_plat.login.return_value = True
        mock_plat.sync_profile.return_value = {
            "platform": "foundit",
            "mode": "setup_profile",
            "status": "completed",
            "updated_fields": ["resume"],
            "skipped_fields": ["skills_existing (5)"],
            "errors": [],
            "verified": True,
        }
        router.foundit_platform = mock_plat

        res = router.run_foundit(mode="setup_profile")
        mock_plat.sync_profile.assert_called_once()
        mock_plat.search_and_apply.assert_not_called()
        self.assertEqual(res["mode"], "setup_profile")
        self.assertTrue(res["verified"])


if __name__ == "__main__":
    unittest.main()
