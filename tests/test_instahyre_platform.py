"""Batched unit and mocked-driver tests for the InstaHyre platform integration."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services.security.url_validator import URLClassification, URLSecurityValidator
from platforms.instahyre.applier import InstahyreApplier
from platforms.instahyre.auth import InstahyreAuth
from platforms.instahyre.parser import InstahyreJobParser
from platforms.instahyre.profile_sync import InstahyreProfileSync
from platforms.instahyre.rotator import InstahyreRotator


class TestInstahyrePlatform(unittest.TestCase):
    """Covers InstaHyre URL security, parser, auth, profile sync, and dual-mode applier."""

    def test_url_validator_recognizes_instahyre(self):
        cls_res, _ = URLSecurityValidator.classify_url("https://www.instahyre.com/candidate/profile/")
        self.assertEqual(cls_res, URLClassification.EXPECTED_PLATFORM)

    def test_parser_extracts_card_and_classifies_modes(self):
        card = MagicMock()
        card.text = "Acme Tech - Senior Python Engineer\nBengaluru\n2 - 5 years\nPython, FastAPI"
        link = MagicMock()
        link.get_attribute.return_value = "https://www.instahyre.com/job-123456-senior-python/"
        card.find_elements.return_value = [link]

        meta = InstahyreJobParser.parse_card(card)
        self.assertEqual(meta["job_id"], "123456")
        self.assertEqual(meta["company"], "Acme Tech")
        self.assertEqual(meta["title"], "Senior Python Engineer")

        modal_ext = MagicMock()
        ext_link = MagicMock()
        ext_link.get_attribute.return_value = "https://boards.greenhouse.io/acme/jobs/999"
        ext_link.text = "Apply on Company Portal"
        modal_ext.find_elements.side_effect = [[], [ext_link]]
        res_ext = InstahyreJobParser.classify_modal_apply_mode(modal_ext)
        self.assertEqual(res_ext["mode"], "EXTERNAL")
        self.assertEqual(res_ext["external_url"], "https://boards.greenhouse.io/acme/jobs/999")

        modal_easy = MagicMock()
        modal_easy.find_elements.side_effect = [[], []]
        res_easy = InstahyreJobParser.classify_modal_apply_mode(modal_easy)
        self.assertEqual(res_easy["mode"], "EASY_APPLY")

        modal_sourced = MagicMock()
        sourced_btn = MagicMock()
        sourced_btn.is_displayed.return_value = True
        sourced_btn.text = "Apply"
        sourced_btn.get_attribute.side_effect = lambda attr: (
            "btn btn-lg btn-primary new-btn sourced-careers-apply"
            if attr == "class"
            else '<img class="external-link-icon" src="external-link.svg">'
        )
        modal_sourced.find_elements.return_value = [sourced_btn]
        res_sourced = InstahyreJobParser.classify_modal_apply_mode(modal_sourced)
        self.assertEqual(res_sourced["mode"], "EXTERNAL_REDIRECT_BUTTON")

        modal_applied = MagicMock()
        applied_btn = MagicMock()
        applied_btn.is_displayed.return_value = True
        applied_btn.text = "Applied via company site on November 28, 2026"
        applied_btn.get_attribute.return_value = "btn btn-primary"
        modal_applied.find_elements.return_value = [applied_btn]
        res_applied = InstahyreJobParser.classify_modal_apply_mode(modal_applied)
        self.assertEqual(res_applied["mode"], "ALREADY_APPLIED")

    def test_auth_detects_cloudflare_and_logged_in(self):
        driver = MagicMock()
        driver.title = "Just a moment..."
        driver.page_source = "Performing security verification"
        self.assertTrue(InstahyreAuth.is_cloudflare_or_captcha(driver))

        driver.title = "Opportunities - Instahyre"
        driver.page_source = "<div>Opportunities</div>"
        driver.current_url = "https://www.instahyre.com/candidate/opportunities/?matching=true"
        driver.find_elements.return_value = []
        self.assertFalse(InstahyreAuth.is_cloudflare_or_captcha(driver))
        self.assertTrue(InstahyreAuth.is_logged_in(driver))

    def test_profile_sync_updates_links_salary_and_resume(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp_pdf:
            browser = SimpleNamespace(driver=MagicMock())
            auth = MagicMock()
            auth.ensure_authenticated.return_value = True

            profile_svc = MagicMock()
            profile_svc.get_primary_user_profile.return_value = (
                SimpleNamespace(id=2),
                SimpleNamespace(first_name="Ahmad"),
                SimpleNamespace(
                    linkedin_url="https://linkedin.com/in/ahmad",
                    github_url="https://github.com/ahmad",
                    portfolio_url="",
                    current_ctc=600000,
                ),
            )
            resume_svc = MagicMock()
            resume_svc.get_default_resume.return_value = SimpleNamespace(file_path=tmp_pdf.name)

            field_el = MagicMock()
            field_el.is_displayed.return_value = True
            browser.driver.find_elements.return_value = [field_el]

            syncer = InstahyreProfileSync(
                browser=browser,
                auth=auth,
                profile_service=profile_svc,
                resume_service=resume_svc,
                user_id=2,
            )
            with patch("modules.config_loader.get_professional", return_value={}):
                res = syncer.sync_profile()
            self.assertTrue(res.success)
            self.assertIn("linkedin_url", res.updated_fields)
            self.assertIn("github_url", res.updated_fields)
            self.assertIn("current_salary", res.updated_fields)
            self.assertIn("resume", res.updated_fields)
            self.assertIn("portfolio_url", res.skipped_fields)

    def test_applier_submits_easy_apply_and_records_external(self):
        browser = SimpleNamespace(driver=MagicMock())
        browser.driver.current_window_handle = "main"
        browser.driver.window_handles = ["main"]
        tracker = MagicMock()
        qna = MagicMock()
        qna.answer_text_question.return_value = "2"

        card = MagicMock()
        view_btn = MagicMock()
        view_btn.is_displayed.return_value = True
        card.find_elements.return_value = [view_btn]

        modal = MagicMock()
        modal.is_displayed.return_value = True
        modal.text = "Apply for role"
        apply_btn = MagicMock()
        apply_btn.is_displayed.return_value = True
        apply_btn.text = "Apply"
        modal.find_elements.side_effect = [
            [],            # easy apply button check in classify_modal_apply_mode
            [],            # external links check in classify_modal_apply_mode
            [],            # text inputs
            [apply_btn],   # submit button
            [],            # close modal
        ]
        browser.driver.find_elements.return_value = [modal]

        applier = InstahyreApplier(browser=browser, tracker=tracker, qna_engine=qna)
        res = applier.apply(card, {"job_id": "123", "title": "Python Dev", "company": "Acme"})
        self.assertEqual(res["status"], "SUBMITTED")
        tracker.record_state.assert_called_once()

    def test_applier_captures_external_tab_and_closes_it(self):
        driver = MagicMock()
        driver.current_window_handle = "main"
        driver.current_url = "https://pwc.wd3.myworkdayjobs.com/job/123"
        handles_seq = [["main"], ["main", "ext_tab"], ["main", "ext_tab"]]

        def _get_handles():
            return handles_seq.pop(0) if handles_seq else ["main"]

        type(driver).window_handles = property(lambda self: _get_handles())

        browser = SimpleNamespace(driver=driver)
        tracker = MagicMock()
        card = MagicMock()
        view_btn = MagicMock()
        view_btn.is_displayed.return_value = True
        card.find_elements.return_value = [view_btn]

        modal = MagicMock()
        modal.is_displayed.return_value = True
        modal.text = "RPA Developer - Automation Anywhere\nFull job description here."
        ext_btn = MagicMock()
        ext_btn.is_displayed.return_value = True
        ext_btn.text = "Apply"
        ext_btn.get_attribute.side_effect = lambda attr: (
            "btn btn-lg btn-primary new-btn sourced-careers-apply"
            if attr == "class"
            else '<img class="external-link-icon">'
        )
        modal.find_elements.side_effect = [
            [ext_btn],  # classify_modal_apply_mode
            [ext_btn],  # APPLY_SUBMIT_SELECTORS
            [],         # _handle_post_apply_popups
            [],         # _close_modal
        ]
        driver.find_elements.return_value = [modal]

        applier = InstahyreApplier(browser=browser, tracker=tracker, qna_engine=MagicMock())
        res = applier.apply(card, {"job_id": "ih_ext1", "title": "RPA Dev", "company": "PwC"})
        self.assertEqual(res["status"], "EXTERNAL")
        self.assertEqual(res["external_url"], "https://pwc.wd3.myworkdayjobs.com/job/123")
        driver.close.assert_called_once()
        driver.switch_to.window.assert_any_call("ext_tab")
        driver.switch_to.window.assert_any_call("main")
        args, kwargs = tracker.record_state.call_args
        job_payload = args[0]
        self.assertEqual(kwargs["state"], "EXTERNAL")
        self.assertEqual(kwargs["application_type"], "EXTERNAL")
        self.assertNotIn("application_url", kwargs)
        self.assertNotIn("description", kwargs)
        self.assertEqual(job_payload["application_url"], "https://pwc.wd3.myworkdayjobs.com/job/123")
        self.assertIn("Full job description here.", job_payload["description"])

    def test_rotator_supports_setup_profile_mode(self):
        rotator = InstahyreRotator(browser=MagicMock(), tracker=MagicMock())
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


if __name__ == "__main__":
    unittest.main()
