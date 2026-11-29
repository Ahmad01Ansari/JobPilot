"""Unit and contract tests for the Hirist platform integration."""

import unittest
from unittest.mock import MagicMock

from app.services.pilot.intent_router import IntentRouter
from app.services.pilot.pilot_models import PilotActionType
from app.services.security.url_validator import URLClassification, URLSecurityValidator
from platforms.base_platform import SUPPORTED_PLATFORMS
from platforms.hirist.applier import HiristApplier
from platforms.hirist.auth import HiristAuth
from platforms.hirist.parser import HiristJobParser
from platforms.hirist.rotator import HiristRotator


class TestHiristPlatform(unittest.TestCase):
    """Covers Hirist URL security, parser, auth, applier, multi-user matching, and Copilot routing."""

    def test_platform_registered_and_url_validated(self):
        self.assertIn("hirist", SUPPORTED_PLATFORMS)
        cls_res, _ = URLSecurityValidator.classify_url("https://www.hirist.tech/myprofile")
        self.assertEqual(cls_res, URLClassification.EXPECTED_PLATFORM)

    def test_parser_extracts_card_and_deterministic_id(self):
        link = MagicMock()
        link.get_attribute.return_value = "https://www.hirist.tech/j/accion-labs-python-automation-engineer-1684278?ref=sp_prm"
        link.text = "Accion Labs - Python Automation Engineer\n6 - 11 yrs\nBangalore/Mumbai/Pune"

        parsed = HiristJobParser.parse_link(link)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["job_id"], "hirist_1684278")
        self.assertEqual(parsed["company"], "Accion Labs")
        self.assertEqual(parsed["title"], "Python Automation Engineer")
        self.assertEqual(parsed["location"], "Bangalore/Mumbai/Pune")
        self.assertEqual(parsed["platform"], "hirist")

    def test_auth_detects_logged_in_and_challenge(self):
        driver = MagicMock()
        driver.title = "Just a moment..."
        self.assertTrue(HiristAuth.is_captcha_or_challenge(driver))

        driver.title = "Hirist My Profile"
        driver.current_url = "https://www.hirist.tech/myprofile"
        driver.get_cookies.return_value = [{"name": "access_token", "value": "tok_xyz"}]
        self.assertFalse(HiristAuth.is_captcha_or_challenge(driver))
        self.assertTrue(HiristAuth.is_logged_in(driver))

    def test_multi_user_relevance_and_jd_matching(self):
        self.assertTrue(HiristRotator._is_relevant_job("Python Automation Engineer", ["Python Automation"])[0])
        self.assertFalse(HiristRotator._is_relevant_job("Backend Developer", ["Python Automation"])[0])
        self.assertTrue(HiristRotator._is_relevant_job("Backend Developer", ["Backend Developer"])[0])

        applier = HiristApplier(browser=MagicMock(), tracker=MagicMock())
        applier._profile_cache = {"skills": ["Python", "Selenium", "SQL"]}
        self.assertEqual(applier.apply_to_job({"url": "file:///etc/passwd", "title": "Bad"}), "FAILED")

        ok_match, _ = applier.evaluate_job_match(
            {
                "title": "Python Automation Engineer",
                "skills": ["Python", "Selenium", "PyTest"],
                "description": "Develop Python and Selenium automation frameworks with SQL reporting.",
            },
            search_terms=["Python Automation"],
        )
        self.assertTrue(ok_match)

    def test_copilot_intent_router_supports_hirist(self):
        router = IntentRouter()
        act1, params1, _ = router.parse_intent("setup hirist profile")
        self.assertEqual(act1, PilotActionType.START_AUTOMATION)
        self.assertEqual(params1.get("platform"), "hirist")
        self.assertEqual(params1.get("hirist_mode"), "setup_profile")

        act2, params2, _ = router.parse_intent("run hirist")
        self.assertEqual(act2, PilotActionType.START_AUTOMATION)
        self.assertEqual(params2.get("platform"), "hirist")


if __name__ == "__main__":
    unittest.main()
