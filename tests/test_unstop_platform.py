"""Unit and contract tests for the Unstop platform integration."""

import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services.pilot.intent_router import IntentRouter
from app.services.pilot.pilot_models import PilotActionType
from app.services.security.url_validator import URLClassification, URLSecurityValidator
from platforms.unstop.applier import UnstopApplier
from platforms.unstop.auth import UnstopAuth
from platforms.unstop.parser import UnstopJobParser
from platforms.unstop.profile_sync import UnstopProfileSync
from platforms.unstop.rotator import UnstopRotator


class TestUnstopPlatform(unittest.TestCase):
    """Covers Unstop URL security, parser, auth, profile sync, applier, rotator, and Copilot routing."""

    def test_url_validator_recognizes_unstop(self):
        cls_res, _ = URLSecurityValidator.classify_url("https://unstop.com/job?oppstatus=open")
        self.assertEqual(cls_res, URLClassification.EXPECTED_PLATFORM)

    def test_parser_extracts_card_and_classifies_modes(self):
        card = MagicMock()
        card.text = "Software Test Automation Engineer\nCisco\n2 - 4 years\nFull Time\nBengaluru"
        card.get_attribute.return_value = "https://unstop.com/jobs/software-test-automation-engineer-cisco-1829960"

        meta = UnstopJobParser.parse_card(card)
        self.assertEqual(meta["job_id"], "1829960")
        self.assertEqual(meta["title"], "Software Test Automation Engineer")
        self.assertEqual(meta["company"], "Cisco")

        applied_container = MagicMock()
        applied_btn = MagicMock()
        applied_btn.is_displayed.return_value = True
        applied_btn.text = "Already Applied"
        applied_container.find_elements.return_value = [applied_btn]
        self.assertEqual(UnstopJobParser.classify_apply_mode(applied_container)["mode"], "ALREADY_APPLIED")

        ext_container = MagicMock()
        ext_link = MagicMock()
        ext_link.get_attribute.return_value = "https://jobs.cisco.com/apply/1829960"
        ext_link.text = "Apply on Company Portal"
        ext_container.find_elements.side_effect = [[], [ext_link]]
        res_ext = UnstopJobParser.classify_apply_mode(ext_container)
        self.assertEqual(res_ext["mode"], "EXTERNAL")
        self.assertEqual(res_ext["external_url"], "https://jobs.cisco.com/apply/1829960")

    def test_auth_detects_logged_in_and_challenge(self):
        driver = MagicMock()
        driver.title = "Just a moment..."
        driver.current_url = "https://unstop.com/job"
        self.assertTrue(UnstopAuth.is_cloudflare_or_captcha(driver))

        driver.title = "Unstop Jobs"
        driver.current_url = "https://unstop.com/job?oppstatus=open"
        driver.find_elements.return_value = []
        driver.get_cookies.return_value = [{"name": "auth_token", "value": "abc"}]
        self.assertFalse(UnstopAuth.is_cloudflare_or_captcha(driver))
        self.assertTrue(UnstopAuth.is_logged_in(driver))

    def test_profile_sync_updates_fields_and_resume(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp_pdf:
            driver = MagicMock()
            driver.current_url = "https://unstop.com/u/Ahmad10Raza"
            browser = SimpleNamespace(driver=driver)
            auth = MagicMock()
            auth.ensure_authenticated.return_value = True

            profile_svc = MagicMock()
            profile_svc.get_primary_user_profile.return_value = (
                SimpleNamespace(id=2),
                SimpleNamespace(first_name="Ahmad", last_name="Raza"),
                SimpleNamespace(
                    headline="RPA Developer",
                    summary="Built Python automation pipelines",
                    linkedin_url="https://linkedin.com/in/ahmad",
                    github_url="https://github.com/ahmad",
                    portfolio_url="https://ahmad.dev",
                ),
            )
            resume_svc = MagicMock()
            resume_svc.get_default_resume.return_value = SimpleNamespace(file_path=tmp_pdf.name)

            field_el = MagicMock()
            field_el.is_displayed.return_value = True
            field_el.get_attribute.return_value = ""
            body_el = MagicMock()
            body_el.text = "AventIQ AI RPA Developer"
            driver.find_element.return_value = body_el
            driver.find_elements.return_value = [field_el]

            syncer = UnstopProfileSync(
                browser=browser,
                auth=auth,
                profile_service=profile_svc,
                resume_service=resume_svc,
                user_id=1,
            )
            syncer._click_drawer_tab = lambda _d, _t: True
            res = syncer.sync_profile()
            self.assertTrue(res.success)
            resume_svc.get_default_resume.assert_called_once_with(user_id=2)
            self.assertIn("first_name", res.updated_fields)
            self.assertIn("resume", res.updated_fields)

    def test_applier_captures_external_tab_closes_it_and_persists_contract(self):
        driver = MagicMock()
        driver.current_window_handle = "search_tab"
        driver.current_url = "https://jobs.cisco.com/apply/1829960"
        handles_seq = [
            ["search_tab"],
            ["search_tab", "job_tab"],
            ["search_tab", "job_tab"],
            ["search_tab", "job_tab", "ext_tab"],
        ]

        def _get_handles():
            return handles_seq.pop(0) if handles_seq else ["search_tab", "job_tab"]

        type(driver).window_handles = property(lambda self: _get_handles())

        detail_el = MagicMock()
        detail_el.text = "Unstop JD: Software Test Automation Engineer."
        apply_btn = MagicMock()
        apply_btn.is_displayed.return_value = True
        apply_btn.text = "Apply"

        def _find_elements(_by, sel):
            if sel == "main":
                return [detail_el]
            if "button" in sel or "apply" in sel or "register" in sel:
                return [apply_btn]
            return []

        driver.find_elements.side_effect = _find_elements

        browser = SimpleNamespace(driver=driver)
        tracker = MagicMock()
        applier = UnstopApplier(browser=browser, tracker=tracker, qna_engine=MagicMock())
        res = applier.apply(
            {
                "job_id": "1829960",
                "title": "Software Test Automation Engineer",
                "company": "Cisco",
                "source_url": "https://unstop.com/jobs/software-test-automation-engineer-cisco-1829960",
            }
        )
        self.assertEqual(res["status"], "EXTERNAL")
        self.assertEqual(res["external_url"], "https://jobs.cisco.com/apply/1829960")
        self.assertEqual(driver.close.call_count, 2)
        args, kwargs = tracker.record_state.call_args
        self.assertEqual(kwargs["state"], "EXTERNAL")
        self.assertEqual(kwargs["application_type"], "EXTERNAL")
        self.assertEqual(args[0]["application_url"], "https://jobs.cisco.com/apply/1829960")
        self.assertIn("Unstop JD", args[0]["description"])

    def test_rotator_setup_profile_and_copilot_intent(self):
        rotator = UnstopRotator(browser=MagicMock(), tracker=MagicMock())
        rotator.profile_sync = MagicMock()
        rotator.profile_sync.sync_profile.return_value = SimpleNamespace(
            success=True,
            updated_fields=["resume"],
            skipped_fields=[],
            errors=[],
        )
        res = rotator.run(mode="setup_profile")
        self.assertEqual(res["mode"], "setup_profile")
        self.assertTrue(res["success"])

        router = IntentRouter()
        act, params, _ = router.parse_intent("setup unstop profile")
        self.assertEqual(act, PilotActionType.START_AUTOMATION)
        self.assertEqual(params["platform"], "unstop")
        self.assertEqual(params["unstop_mode"], "setup_profile")

    def test_rotator_relevance_filter_and_applier_qualification_cap(self):
        self.assertFalse(
            UnstopRotator._is_relevant_job(
                {"title": "Design Engineer", "raw_text": "CAD mechanical design"},
                ["RPA Developer"],
                [],
            )[0]
        )
        self.assertTrue(
            UnstopRotator._is_relevant_job(
                {"title": "Software Test Automation Engineer", "raw_text": "Python automation"},
                ["RPA Developer", "Automation Engineer"],
                [],
            )[0]
        )
        applier = UnstopApplier(browser=SimpleNamespace(driver=MagicMock()), tracker=MagicMock(), qna_engine=MagicMock())
        qual = applier._answer_question(
            "Highest Qualification*",
            "Automation Engineer",
            "Acme",
            "Remote",
            "Python automation",
            max_len=200,
        )
        self.assertLessEqual(len(qual), 200)
        self.assertIn("B.Tech", qual)


if __name__ == "__main__":
    unittest.main()
