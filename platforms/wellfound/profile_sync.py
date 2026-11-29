"""Mode 1: Automated Wellfound profile & resume synchronization from JobPilot SSOT."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, List, Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from app.services.profile_service import ProfileService
from app.services.resume_service import ResumeService
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.wellfound.selectors import (
    PROFILE_BIO_SELECTORS,
    PROFILE_EDIT_URL,
    PROFILE_GITHUB_SELECTORS,
    PROFILE_LINKEDIN_SELECTORS,
    PROFILE_NAME_SELECTORS,
    PROFILE_OPEN_ROLES_INPUT,
    PROFILE_PRIMARY_ROLE_INPUT,
    PROFILE_RESUME_URL,
    PROFILE_SAVE_SELECTORS,
    PROFILE_SKILLS_INPUT_SELECTORS,
    PROFILE_WEBSITE_SELECTORS,
    PROFILE_WHAT_BUILT_SELECTORS,
    RESUME_FILE_INPUT_SELECTORS,
)


@dataclass
class ProfileSyncResult:
    """Structured outcome of a Wellfound profile synchronization run."""

    success: bool
    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class WellfoundProfileSync:
    """Syncs candidate profile, links, skills, and default resume PDF into Wellfound."""

    def __init__(
        self,
        browser: Any,
        auth: Any,
        profile_service: Optional[ProfileService] = None,
        resume_service: Optional[ResumeService] = None,
        user_id: int = 1,
    ):
        self.browser = browser
        self.auth = auth
        self.profile_service = profile_service or ProfileService()
        self.resume_service = resume_service or ResumeService()
        self.user_id = user_id

    @staticmethod
    def _find_visible(driver: Any, selectors: List[str]) -> Optional[Any]:
        for sel in selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None

    @staticmethod
    def _set_input_if_needed(el: Any, value: str) -> bool:
        val = (value or "").strip()
        if not val or el is None:
            return False
        existing = (el.get_attribute("value") or "").strip()
        if existing == val:
            return False
        try:
            el.clear()
        except Exception:
            el.send_keys(Keys.CONTROL, "a")
            el.send_keys(Keys.BACKSPACE)
        human_type(el, val)
        return True

    @staticmethod
    def map_wellfound_roles(title_text: str) -> tuple[str, List[str]]:
        """Map JobPilot titles (e.g. RPA Developer, AI Automation Engineer) to Wellfound's fixed role taxonomy."""
        low = (title_text or "").lower()
        if any(k in low for k in ("machine learning", "ml engineer", "data scientist")):
            return "Machine Learning Engineer", ["Machine Learning Engineer", "Software Engineer", "Backend Engineer"]
        if any(k in low for k in ("rpa", "automation", "ai ", "python", "backend")):
            return "Software Engineer", ["Software Engineer", "Backend Engineer", "Machine Learning Engineer"]
        if "full-stack" in low or "full stack" in low:
            return "Full-Stack Engineer", ["Full-Stack Engineer", "Software Engineer", "Backend Engineer"]
        if "frontend" in low:
            return "Frontend Engineer", ["Frontend Engineer", "Full-Stack Engineer"]
        if "qa" in low or "test" in low:
            return "QA Engineer", ["QA Engineer", "Software Engineer"]
        return "Software Engineer", ["Software Engineer", "Backend Engineer"]

    @staticmethod
    def _sync_primary_role(driver: Any, target_role: str) -> bool:
        """Select target_role in Wellfound's React-Select primaryRole dropdown if different."""
        try:
            inp = driver.find_element(By.CSS_SELECTOR, PROFILE_PRIMARY_ROLE_INPUT)
            container = inp.find_element(By.XPATH, "./ancestor::div[3]")
            if target_role.lower() in (container.text or "").lower():
                return False
            inp.send_keys(Keys.ARROW_DOWN)
            human_delay(0.7, 1.1, action="click")
            opts = driver.find_elements(By.CSS_SELECTOR, "[id^='react-select-form-input--primaryRole-option-']")
            for opt in opts:
                if opt.is_displayed() and (opt.text or "").strip().lower() == target_role.lower():
                    human_click(driver, opt)
                    human_delay(0.5, 0.9, action="click")
                    return True
            inp.send_keys(Keys.ESCAPE)
        except Exception:
            pass
        return False

    @staticmethod
    def _sync_open_roles(driver: Any, target_roles: List[str]) -> bool:
        """Ensure target_roles are selected in Wellfound's 'Open to the following roles' multi-select."""
        added = False
        try:
            inp = driver.find_element(By.CSS_SELECTOR, PROFILE_OPEN_ROLES_INPUT)
            container = inp.find_element(By.XPATH, "./ancestor::div[4]")
            existing_txt = (container.text or "").lower()
            for role in target_roles:
                if role.lower() in existing_txt:
                    continue
                inp.send_keys(Keys.ARROW_DOWN)
                human_delay(0.6, 1.0, action="click")
                opts = driver.find_elements(By.CSS_SELECTOR, "[id^='react-select-form-input--roleIds-option-']")
                for opt in opts:
                    if opt.is_displayed() and (opt.text or "").strip().lower() == role.lower():
                        human_click(driver, opt)
                        human_delay(0.4, 0.8, action="click")
                        added = True
                        break
        except Exception:
            pass
        return added

    def _sync_skills(self, driver: Any, skills: List[str]) -> tuple[bool, List[str]]:
        """Add missing skills via Downshift autocomplete: skip existing chips, pick dropdown match or 'New <skill>'."""
        skill_inp = self._find_visible(driver, PROFILE_SKILLS_INPUT_SELECTORS)
        if not skill_inp:
            return False, []

        existing_tokens: set[str] = set()
        try:
            sec = skill_inp.find_element(By.XPATH, "./ancestor::div[4]")
            for ln in (sec.text or "").splitlines():
                tok = ln.strip().lower()
                if tok and len(tok) < 50:
                    existing_tokens.add(tok)
        except Exception:
            pass

        added_skills: List[str] = []
        for skill in skills[:10]:
            s_clean = skill.strip()
            if not s_clean or s_clean.lower() in existing_tokens:
                continue
            try:
                skill_inp.send_keys(Keys.CONTROL, "a")
                skill_inp.send_keys(Keys.BACKSPACE)
                human_type(skill_inp, s_clean)
                human_delay(0.9, 1.4, action="type")

                opts = [
                    o
                    for o in driver.find_elements(
                        By.CSS_SELECTOR,
                        "[id^='downshift-'][id*='-item-'], [role='option']",
                    )
                    if o.is_displayed()
                ]
                chosen = None
                new_opt = None
                for o in opts:
                    first_line = ((o.text or "").splitlines()[0] if o.text else "").strip().lower()
                    if first_line.startswith("new "):
                        if new_opt is None:
                            new_opt = o
                    elif first_line == s_clean.lower() or s_clean.lower() in first_line:
                        chosen = o
                        break

                target_opt = chosen or new_opt
                if target_opt is not None:
                    human_click(driver, target_opt)
                    human_delay(0.4, 0.8, action="click")
                    existing_tokens.add(s_clean.lower())
                    added_skills.append(s_clean)
                else:
                    skill_inp.send_keys(Keys.ESCAPE)
            except Exception:
                continue
        return len(added_skills) > 0, added_skills

    def _click_save_if_present(self, driver: Any) -> None:
        for sel in PROFILE_SAVE_SELECTORS:
            try:
                for btn in driver.find_elements(By.CSS_SELECTOR, sel):
                    if not btn.is_displayed():
                        continue
                    txt = (btn.text or "").strip().lower()
                    if btn.get_attribute("type") == "submit" or any(k in txt for k in ("save", "update")):
                        human_click(driver, btn)
                        human_delay(1.2, 2.0, action="click")
                        return
            except Exception:
                continue

    def sync_profile(self) -> ProfileSyncResult:
        """Synchronize verified JobPilot profile data and default resume to Wellfound."""
        result = ProfileSyncResult(success=False)

        if not self.auth.ensure_authenticated():
            result.errors.append("Authentication failed for Wellfound profile sync.")
            return result

        driver = self.browser.driver
        driver.get(PROFILE_EDIT_URL)
        human_delay(2.5, 4.0, action="page_load")

        user, profile, prof = self.profile_service.get_primary_user_profile()
        if not user or not profile:
            result.errors.append("Primary JobPilot user profile not found.")
            return result

        full_name = " ".join(
            p for p in [getattr(profile, "first_name", ""), getattr(profile, "last_name", "")] if p
        ).strip()
        linkedin_url = (getattr(prof, "linkedin_url", "") or "").strip() if prof else ""
        github_url = (getattr(prof, "github_url", "") or "").strip() if prof else ""
        portfolio_url = (getattr(prof, "portfolio_url", "") or "").strip() if prof else ""
        headline = (getattr(prof, "headline", "") or "").strip() if prof else ""
        summary_text = (getattr(prof, "summary", "") or "").strip() if prof else ""
        bio_val = headline or summary_text

        field_specs = [
            ("name", PROFILE_NAME_SELECTORS, full_name),
            ("bio", PROFILE_BIO_SELECTORS, bio_val),
            ("what_ive_built", PROFILE_WHAT_BUILT_SELECTORS, summary_text),
            ("portfolio_url", PROFILE_WEBSITE_SELECTORS, portfolio_url),
            ("linkedin_url", PROFILE_LINKEDIN_SELECTORS, linkedin_url),
            ("github_url", PROFILE_GITHUB_SELECTORS, github_url),
        ]

        for label, selectors, value in field_specs:
            if not value:
                result.skipped_fields.append(label)
                continue
            el = self._find_visible(driver, selectors)
            if not el:
                result.skipped_fields.append(label)
                continue
            try:
                if self._set_input_if_needed(el, value):
                    result.updated_fields.append(label)
                else:
                    result.skipped_fields.append(label)
            except Exception as exc:
                result.errors.append(f"{label}: {exc}")

        # Primary Role & Open Roles mapping from candidate title/headline
        role_source = " ".join(
            p for p in [getattr(prof, "current_title", "") if prof else "", headline] if p
        )
        primary_role, open_roles = self.map_wellfound_roles(role_source)
        if self._sync_primary_role(driver, primary_role):
            result.updated_fields.append("primary_role")
        if self._sync_open_roles(driver, open_roles):
            result.updated_fields.append("open_roles")

        # Skills autocomplete (check existing chips first, then dropdown match or 'New <skill>')
        skills: List[str] = []
        if prof and getattr(prof, "skills", None):
            skills = [str(s).strip() for s in prof.skills if str(s).strip()]
        if skills:
            added_ok, added_list = self._sync_skills(driver, skills)
            if added_ok:
                result.updated_fields.append("skills")
            else:
                result.skipped_fields.append("skills")

        self._click_save_if_present(driver)

        # Resume / CV upload on dedicated tab
        active_uid = getattr(user, "id", None) or self.user_id
        default_resume = self.resume_service.get_default_resume(user_id=active_uid)
        if default_resume and getattr(default_resume, "file_path", None) and os.path.exists(default_resume.file_path):
            try:
                driver.get(PROFILE_RESUME_URL)
                human_delay(2.0, 3.2, action="page_load")
                file_inp = None
                for sel in RESUME_FILE_INPUT_SELECTORS:
                    els = driver.find_elements(By.CSS_SELECTOR, sel)
                    if els:
                        file_inp = els[0]
                        break
                if file_inp:
                    file_inp.send_keys(os.path.abspath(default_resume.file_path))
                    human_delay(2.5, 4.0, action="page_load")
                    result.updated_fields.append("resume")
                else:
                    result.skipped_fields.append("resume")
            except Exception as exc:
                result.errors.append(f"resume: {exc}")
        else:
            result.skipped_fields.append("resume")

        result.success = len(result.errors) == 0
        print_lg(
            f"[WellfoundProfileSync] Completed: updated={result.updated_fields}, "
            f"skipped={result.skipped_fields}, errors={result.errors}"
        )
        return result
