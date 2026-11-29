"""Unit and contract tests for the Internshala platform integration."""

import unittest
from unittest.mock import MagicMock

from app.services.pilot.intent_router import IntentRouter
from app.services.pilot.pilot_models import PilotActionType
from app.services.security.url_validator import URLClassification, URLSecurityValidator
from platforms.base_platform import SUPPORTED_PLATFORMS
from platforms.internshala.applier import InternshalaApplier
from platforms.internshala.auth import InternshalaAuth
from platforms.internshala.parser import InternshalaJobParser
from platforms.internshala.profile_sync import InternshalaProfileSync
from platforms.internshala.rotator import InternshalaRotator


class TestInternshalaPlatform(unittest.TestCase):
    """Covers Internshala URL security, parser, auth, applier, rotator, and Copilot routing."""

    def test_platform_registered_and_url_validated(self):
        self.assertIn("internshala", SUPPORTED_PLATFORMS)
        cls_res, _ = URLSecurityValidator.classify_url("https://internshala.com/jobs/")
        self.assertEqual(cls_res, URLClassification.EXPECTED_PLATFORM)

    def test_parser_extracts_card_and_deterministic_id(self):
        link = MagicMock()
        link.get_attribute.return_value = "https://internshala.com/job/detail/python-automation-engineer-job-in-noida1795420519"
        link.text = "Python Automation Engineer"

        company = MagicMock()
        company.text = "Acme Robotics"

        loc = MagicMock()
        loc.text = "Noida"

        sal = MagicMock()
        sal.text = "6,00,000 /year"

        card = MagicMock()
        card.find_elements.side_effect = [
            [link],      # JOB_TITLE_LINK_SELECTORS[0]
            [company],   # .company-name
            [loc],       # .locations span a
            [sal],       # .stipend
        ]

        parsed = InternshalaJobParser.parse_card(card)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["job_id"], "internshala_1795420519")
        self.assertEqual(parsed["title"], "Python Automation Engineer")
        self.assertEqual(parsed["company"], "Acme Robotics")
        self.assertEqual(parsed["platform"], "internshala")

    def test_auth_detects_logged_in_and_challenge(self):
        driver = MagicMock()
        driver.title = "Just a moment..."
        driver.current_url = "https://internshala.com/student/dashboard"
        self.assertTrue(InternshalaAuth.is_captcha_or_challenge(driver))

        driver.title = "Internshala Student Dashboard"
        driver.current_url = "https://internshala.com/student/dashboard"
        driver.get_cookies.return_value = [
            {"name": "is_logged_in", "value": "1"},
            {"name": "sessionToken", "value": "tok123"},
        ]
        self.assertFalse(InternshalaAuth.is_captcha_or_challenge(driver))
        self.assertTrue(InternshalaAuth.is_logged_in(driver))

        driver.current_url = "https://internshala.com/login/student"
        self.assertFalse(InternshalaAuth.is_logged_in(driver))

    def test_rotator_relevance_filter_and_search_url(self):
        terms = ["RPA Developer", "Python Automation"]
        ok, _ = InternshalaRotator._is_relevant_job("RPA Developer", terms)
        self.assertTrue(ok)
        ok_py, _ = InternshalaRotator._is_relevant_job("Python Automation Engineer", terms)
        self.assertTrue(ok_py)

        bad_sales, _ = InternshalaRotator._is_relevant_job("Sales Executive", terms)
        self.assertFalse(bad_sales)
        bad_shopify, _ = InternshalaRotator._is_relevant_job("Shopify Developer", terms)
        self.assertFalse(bad_shopify)
        bad_retail, _ = InternshalaRotator._is_relevant_job("Retail Merchandiser", terms)
        self.assertFalse(bad_retail)
        bad_training, _ = InternshalaRotator._is_relevant_job("Training Specialist I", terms)
        self.assertFalse(bad_training)
        bad_backend, _ = InternshalaRotator._is_relevant_job("Backend Developer", terms)
        self.assertFalse(bad_backend)

        # If a user's configured search_terms explicitly targets Backend Developer, it must pass
        ok_backend_user, _ = InternshalaRotator._is_relevant_job("Backend Developer", ["Backend Developer"])
        self.assertTrue(ok_backend_user)

        # Multi-user support: Frontend / Full Stack users must never be blocked by RPA-centric defaults
        ok_frontend_user, _ = InternshalaRotator._is_relevant_job("Frontend Developer (React)", ["Frontend Developer"])
        self.assertTrue(ok_frontend_user)
        ok_fullstack_user, _ = InternshalaRotator._is_relevant_job("Full Stack Developer", ["Full Stack Developer"])
        self.assertTrue(ok_fullstack_user)

    def test_applier_blocks_unsafe_url_and_respects_max_len(self):
        browser = MagicMock()
        tracker = MagicMock()
        applier = InternshalaApplier(browser=browser, tracker=tracker)
        self.assertEqual(applier.apply_to_job({"url": "file:///etc/passwd", "title": "Bad"}), "FAILED")

        applier._profile_cache = {"skills": ["Python", "RPA"]}
        ans = applier._generate_answer(
            "Why should you be hired?",
            {"title": "Python Automation Engineer", "company": "Acme"},
            max_len=120,
        )
        self.assertTrue(len(ans) <= 120)
        self.assertTrue(len(ans) > 0)

    def test_copilot_intent_router_supports_internshala(self):
        router = IntentRouter()
        act1, params1, _ = router.parse_intent("setup internshala profile")
        self.assertEqual(act1, PilotActionType.START_AUTOMATION)
        self.assertEqual(params1.get("platform"), "internshala")
        self.assertEqual(params1.get("internshala_mode"), "setup_profile")

        act2, params2, _ = router.parse_intent("run internshala")
        self.assertEqual(act2, PilotActionType.START_AUTOMATION)
        self.assertEqual(params2.get("platform"), "internshala")

    def test_profile_sync_enforces_300_char_bio_limit(self):
        long_bio = (
            "Experienced RPA Developer and Python Automation Engineer with strong expertise in "
            "Automation Anywhere, Selenium, API integrations, SQLite, PySide6 desktop applications, "
            "and end-to-end enterprise workflow orchestration. " * 4
        )
        truncated = InternshalaProfileSync._truncate_cleanly(long_bio, 300)
        self.assertLessEqual(len(truncated), 300)
        self.assertTrue(len(truncated) > 150)

    def test_profile_sync_extracts_projects_and_achievements(self):
        sample_desc = (
            "Key Technical Projects:\n"
            "• Car Fleet Management Automation (2026): Automation Anywhere, Gemini AI: Built fleet automation.\n"
            "• Order Entry Classifier & Automation (2025 - Present): Python, ViT, FastAPI: Automated order routing.\n"
        )
        projects = InternshalaProfileSync._parse_projects_from_text(sample_desc)
        self.assertEqual(len(projects), 2)
        self.assertEqual(projects[0]["title"], "Car Fleet Management Automation")
        self.assertFalse(projects[0]["is_ongoing"])
        self.assertEqual(projects[1]["title"], "Order Entry Classifier & Automation")
        self.assertTrue(projects[1]["is_ongoing"])

        ach_text = (
            "Achievements\n"
            "• Automated SAP financial reporting saving 70+ operational hours monthly.\n"
            "Education\n"
            "• B.Tech Computer Science\n"
        )
        achs = InternshalaProfileSync._parse_achievements_from_text(ach_text)
        self.assertEqual(len(achs), 1)
        self.assertEqual(InternshalaProfileSync._normalize_month_year("2025"), "Jan 2025")
        self.assertEqual(InternshalaProfileSync._normalize_month_year("Oct 2024"), "Oct 2024")

    def test_applier_jd_and_skills_matching_gate(self):
        applier = InternshalaApplier(browser=MagicMock(), tracker=MagicMock())
        applier._profile_cache = {"skills": ["Python", "SQL", "Automation Anywhere", "Docker"]}

        bad_job = {
            "title": "QA-Competent Assessor",
            "skills": ["Quality Control", "Manufacturing", "Inspection"],
            "description": "Conduct assembly line visual inspection and automotive quality audits.",
        }
        ok_bad, reason_bad = applier.evaluate_job_match(bad_job)
        self.assertFalse(ok_bad, msg=reason_bad)

        good_job = {
            "title": "Python Automation Engineer",
            "skills": ["Python", "SQL", "REST API"],
            "description": "Build Python automation workflows, SQL pipelines, and API integrations.",
        }
        ok_good, reason_good = applier.evaluate_job_match(good_job)
        self.assertTrue(ok_good, msg=reason_good)

        weak_backend = {
            "title": "Backend Developer",
            "skills": ["Node.js", "MongoDB", "Express", "React", "Python"],
            "description": "Build Node.js microservices and MongoDB APIs.",
        }
        ok_weak, reason_weak = applier.evaluate_job_match(weak_backend)
        self.assertFalse(ok_weak, msg=reason_weak)

        # Multi-user JD check: Frontend user with React/TS/CSS skills qualifies for React Frontend JD
        from platforms.jd_matcher import evaluate_profile_jd_match

        ok_fe, reason_fe = evaluate_profile_jd_match(
            title="Frontend Developer",
            description="Build modern web UIs using React, TypeScript, and Tailwind CSS.",
            job_skills=["React", "TypeScript", "CSS"],
            candidate_skills=["React", "TypeScript", "CSS", "HTML"],
            search_terms=["Frontend Developer"],
        )
        self.assertTrue(ok_fe, msg=reason_fe)


if __name__ == "__main__":
    unittest.main()
