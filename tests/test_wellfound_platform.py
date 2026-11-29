"""Unit and contract tests for the Wellfound platform integration."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services.pilot.intent_router import IntentRouter
from app.services.pilot.pilot_models import PilotActionType
from app.services.security.url_validator import URLClassification, URLSecurityValidator
from platforms.wellfound.applier import WellfoundApplier
from platforms.wellfound.auth import WellfoundAuth
from platforms.wellfound.parser import WellfoundJobParser
from platforms.wellfound.profile_sync import WellfoundProfileSync
from platforms.wellfound.rotator import WellfoundRotator


class TestWellfoundPlatform(unittest.TestCase):
    """Covers Wellfound URL security, parser, auth, profile sync, applier, rotator, and Copilot routing."""

    def test_url_validator_recognizes_wellfound(self):
        cls_res, _ = URLSecurityValidator.classify_url("https://wellfound.com/jobs")
        self.assertEqual(cls_res, URLClassification.EXPECTED_PLATFORM)
        cls_angel, _ = URLSecurityValidator.classify_url("https://angel.co/jobs")
        self.assertEqual(cls_angel, URLClassification.EXPECTED_PLATFORM)

    def test_parser_extracts_card_and_classifies_modes(self):
        card = MagicMock()
        card.text = "Acme AI\nRemote\nSenior Automation Engineer"
        link = MagicMock()
        link.get_attribute.return_value = "https://wellfound.com/jobs/5094966-ai-creative-engineer"
        link.text = "AI Creative Engineer"
        card.find_elements.return_value = [link]

        meta = WellfoundJobParser.parse_card(card)
        self.assertEqual(meta["job_id"], "5094966")
        self.assertEqual(meta["company"], "Acme AI")
        self.assertEqual(meta["title"], "AI Creative Engineer")

        container_applied = MagicMock()
        applied_btn = MagicMock()
        applied_btn.is_displayed.return_value = True
        applied_btn.text = "Applied"
        container_applied.find_elements.return_value = [applied_btn]
        self.assertEqual(WellfoundJobParser.classify_apply_mode(container_applied)["mode"], "ALREADY_APPLIED")

        container_ext = MagicMock()
        ext_link = MagicMock()
        ext_link.get_attribute.return_value = "https://boards.greenhouse.io/acme/jobs/123"
        ext_link.text = "Apply on Company Site"
        container_ext.find_elements.side_effect = [[], [ext_link]]
        res_ext = WellfoundJobParser.classify_apply_mode(container_ext)
        self.assertEqual(res_ext["mode"], "EXTERNAL")
        self.assertEqual(res_ext["external_url"], "https://boards.greenhouse.io/acme/jobs/123")

    def test_auth_detects_challenges_and_logged_in(self):
        driver = MagicMock()
        driver.title = "Just a moment..."
        driver.current_url = "https://wellfound.com/jobs"
        driver.page_source = "Performing security verification"
        self.assertTrue(WellfoundAuth.is_cloudflare_or_captcha(driver))

        driver.title = "Startup Jobs | Wellfound"
        driver.current_url = "https://wellfound.com/jobs"
        driver.page_source = "<div>Jobs</div>"
        driver.find_elements.return_value = [MagicMock()]
        self.assertFalse(WellfoundAuth.is_cloudflare_or_captcha(driver))
        self.assertTrue(WellfoundAuth.is_logged_in(driver))

    def test_profile_sync_updates_fields_and_resume(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp_pdf:
            browser = SimpleNamespace(driver=MagicMock())
            auth = MagicMock()
            auth.ensure_authenticated.return_value = True

            profile_svc = MagicMock()
            profile_svc.get_primary_user_profile.return_value = (
                SimpleNamespace(id=1),
                SimpleNamespace(first_name="Ahmad", last_name="Raza"),
                SimpleNamespace(
                    headline="AI Automation Engineer",
                    summary="Built RPA pipelines",
                    linkedin_url="https://linkedin.com/in/ahmad",
                    github_url="https://github.com/ahmad",
                    portfolio_url="https://ahmad.dev",
                    skills=["Python", "RPA"],
                ),
            )
            resume_svc = MagicMock()
            resume_svc.get_default_resume.return_value = SimpleNamespace(file_path=tmp_pdf.name)

            field_el = MagicMock()
            field_el.is_displayed.return_value = True
            field_el.get_attribute.return_value = ""
            browser.driver.find_elements.return_value = [field_el]

            syncer = WellfoundProfileSync(
                browser=browser,
                auth=auth,
                profile_service=profile_svc,
                resume_service=resume_svc,
                user_id=1,
            )
            res = syncer.sync_profile()
            self.assertTrue(res.success)
            self.assertIn("name", res.updated_fields)
            self.assertIn("resume", res.updated_fields)
            self.assertEqual(
                WellfoundProfileSync.map_wellfound_roles("RPA Developer | AI Automation Engineer")[0],
                "Software Engineer",
            )

    def test_applier_captures_external_tab_closes_it_and_persists_contract(self):
        driver = MagicMock()
        driver.current_window_handle = "search_tab"
        driver.current_url = "https://jobs.lever.co/acme/123"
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
        detail_el.text = "Wellfound JD: Build Python automation."
        apply_btn = MagicMock()
        apply_btn.is_displayed.return_value = True
        apply_btn.text = "Apply"

        def _find_elements(_by, sel):
            if sel == "[data-test='JobDetail']":
                return [detail_el]
            if "button" in sel:
                return [apply_btn]
            return []

        driver.find_elements.side_effect = _find_elements

        browser = SimpleNamespace(driver=driver)
        tracker = MagicMock()
        applier = WellfoundApplier(browser=browser, tracker=tracker, qna_engine=MagicMock())
        res = applier.apply(
            {
                "job_id": "5094966",
                "title": "Automation Engineer",
                "company": "Acme",
                "source_url": "https://wellfound.com/jobs/5094966-automation",
            }
        )
        self.assertEqual(res["status"], "EXTERNAL")
        self.assertEqual(res["external_url"], "https://jobs.lever.co/acme/123")
        self.assertEqual(driver.close.call_count, 2)
        driver.switch_to.window.assert_any_call("search_tab")
        args, kwargs = tracker.record_state.call_args
        self.assertEqual(kwargs["state"], "EXTERNAL")
        self.assertEqual(kwargs["application_type"], "EXTERNAL")
        self.assertEqual(args[0]["application_url"], "https://jobs.lever.co/acme/123")
        self.assertIn("Wellfound JD", args[0]["description"])

    def test_applier_detects_location_update_input(self):
        inp = MagicMock()
        inp.get_attribute.return_value = ""
        box = MagicMock()
        box.text = "Your primary location is too broad. Update to a more specific location."
        inp.find_element.return_value = box
        self.assertTrue(WellfoundApplier._is_location_update_input(inp))

    def test_applier_does_not_paste_numeric_fallback_into_open_ended_question(self):
        qna = MagicMock()
        qna.answer_text_question.return_value = "2"
        qna._query_ai.return_value = (
            "I have 2 years of Python and AI automation experience building production pipelines, "
            "which aligns well with Acme's Automation Engineer role."
        )
        applier = WellfoundApplier(browser=SimpleNamespace(driver=MagicMock()), tracker=MagicMock(), qna_engine=qna)
        ans = applier._answer_open_ended_question(
            "Why is this role perfect for you?*",
            "Automation Engineer",
            "Acme",
            "Remote",
            "Build Python automation.",
        )
        self.assertFalse(ans.isdigit())
        self.assertGreater(len(ans), 30)

    def test_applier_never_reuses_stale_company_answer_for_interest_question(self):
        qna = MagicMock()
        qna.answer_text_question.return_value = "I'm drawn to Emplay's innovative approach..."
        qna._query_ai.return_value = "Plus Programs' focus on B2B AI automation aligns with my Python and RPA experience."
        applier = WellfoundApplier(browser=SimpleNamespace(driver=MagicMock()), tracker=MagicMock(), qna_engine=qna)
        ans = applier._answer_open_ended_question(
            "What interests you about working for this company?",
            "AI Automation Partner",
            "Plus Programs",
            "Remote",
            "B2B AI automation and web solutions.",
        )
        self.assertIn("Plus Programs", ans)
        self.assertNotIn("Emplay", ans)
        qna.answer_text_question.assert_not_called()
        qna.save_learned_answer.assert_not_called()

    def test_rotator_setup_profile_and_copilot_intent(self):
        rotator = WellfoundRotator(browser=MagicMock(), tracker=MagicMock())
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
        act, params, _ = router.parse_intent("setup wellfound profile")
        self.assertEqual(act, PilotActionType.START_AUTOMATION)
        self.assertEqual(params["platform"], "wellfound")
        self.assertEqual(params["wellfound_mode"], "setup_profile")


if __name__ == "__main__":
    unittest.main()
