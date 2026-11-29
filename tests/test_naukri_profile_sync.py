"""Unit tests for NaukriProfileSync idempotent diffing and setup_profile dispatch."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

from platforms.naukri.profile_sync import NaukriProfileSync
from platforms.router import PlatformRouter


class TestNaukriProfileSync(unittest.TestCase):
    """Validates non-duplicate diffing and router dispatch for Naukri setup_profile."""

    def test_is_present_in_section(self) -> None:
        sec = "Key skills\nPython | SQL | Docker | Amazon Web Services"
        self.assertTrue(NaukriProfileSync.is_present_in_section("Python", sec))
        self.assertTrue(NaukriProfileSync.is_present_in_section("Docker", sec))
        self.assertFalse(NaukriProfileSync.is_present_in_section("Kubernetes", sec))

    def test_router_dispatches_naukri_setup_profile(self) -> None:
        router = PlatformRouter.__new__(PlatformRouter)
        mock_plat = MagicMock()
        mock_plat.login.return_value = True
        mock_plat.sync_profile.return_value = {
            "platform": "naukri",
            "mode": "setup_profile",
            "status": "completed",
            "updated_fields": ["skills (+2)"],
            "skipped_fields": ["resume(already_uploaded)"],
            "errors": [],
            "verified": True,
        }
        router.naukri_platform = mock_plat

        res = router.run_naukri(mode="setup_profile")
        mock_plat.sync_profile.assert_called_once()
        mock_plat.search_and_apply.assert_not_called()
        self.assertEqual(res["mode"], "setup_profile")
        self.assertTrue(res["verified"])


if __name__ == "__main__":
    unittest.main()
