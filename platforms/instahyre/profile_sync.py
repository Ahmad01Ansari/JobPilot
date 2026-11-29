"""Mode 1: Automated InstaHyre Profile Setup & Sync from JobPilot candidate profile."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from app.services.profile_service import ProfileService
from app.services.resume_service import ResumeService
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.instahyre.selectors import (
    PROFILE_RESUME_INPUT,
    PROFILE_SALARY_INPUT,
    PROFILE_SAVE_BUTTONS,
    PROFILE_SKILLS_INPUT,
    PROFILE_SOCIAL_SELECTORS,
    PROFILE_URL,
)


@dataclass
class ProfileSyncResult:
    """Summary of fields updated during InstaHyre profile setup."""

    success: bool
    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class InstahyreProfileSync:
    """Syncs verified JobPilot profile, links, salary, and resume onto InstaHyre."""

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

    def sync_profile(self) -> ProfileSyncResult:
        """Navigate to /candidate/profile/ and populate candidate fields idempotently."""
        result = ProfileSyncResult(success=False)
        if not self.auth.ensure_authenticated():
            result.errors.append("Authentication failed for InstaHyre profile setup.")
            return result

        driver = self.browser.driver
        driver.get(PROFILE_URL)
        human_delay(2.5, 4.0, action="page_load")

        user, profile, pro = self.profile_service.get_primary_user_profile()
        target_uid = user.id if user else self.user_id

        # Gather fallback fields from config/profile.json & parsed resume metadata
        cfg_prof: dict[str, Any] = {}
        try:
            from modules.config_loader import get_professional
            cfg_prof = get_professional() or {}
        except Exception:
            pass

        default_resume = self.resume_service.get_default_resume(target_uid)
        resume_skills: List[str] = []
        if default_resume and getattr(default_resume, "parsed_metadata", None):
            for sk in (default_resume.parsed_metadata or {}).get("detected_skills", []):
                if isinstance(sk, dict) and sk.get("canonical"):
                    resume_skills.append(str(sk["canonical"]))

        # 1. Sequentially open & save collapsed Edit sections (salary, skills, company, etc.)
        self._sync_collapsed_editors(driver, pro, cfg_prof, resume_skills, result)

        # 2. Social & Portfolio Links
        for attr, selectors in PROFILE_SOCIAL_SELECTORS.items():
            val = ((getattr(pro, attr, None) if pro else None) or cfg_prof.get(attr) or "").strip()
            if not val:
                result.skipped_fields.append(attr)
                continue
            el = self._find_first(driver, selectors)
            if el:
                try:
                    el.clear()
                    human_type(el, val)
                    result.updated_fields.append(attr)
                except Exception as exc:
                    result.errors.append(f"{attr}: {exc}")
            else:
                result.skipped_fields.append(attr)

        # 3. Default Resume Upload
        if default_resume and default_resume.file_path:
            res_path = Path(default_resume.file_path).resolve()
            if res_path.is_file():
                file_el = self._find_first(driver, PROFILE_RESUME_INPUT, visible_only=False)
                if file_el:
                    try:
                        file_el.send_keys(str(res_path))
                        human_delay(1.5, 2.5, action="upload")
                        result.updated_fields.append("resume")
                    except Exception as exc:
                        result.errors.append(f"resume: {exc}")
        else:
            result.skipped_fields.append("resume")

        # 4. Save any visible profile section changes
        save_btn = self._find_first(driver, PROFILE_SAVE_BUTTONS, visible_only=True)
        if save_btn:
            try:
                driver.execute_script("arguments[0].click();", save_btn)
                human_delay(1.5, 2.5, action="click")
            except Exception as exc:
                result.errors.append(f"save_button: {exc}")

        result.success = len(result.errors) == 0
        print_lg(
            f"[InstahyreProfileSync] Completed: updated={result.updated_fields}, "
            f"skipped={result.skipped_fields}, errors={result.errors}"
        )
        return result

    def _sync_collapsed_editors(
        self,
        driver: Any,
        pro: Any,
        cfg_prof: dict[str, Any],
        resume_skills: List[str],
        result: ProfileSyncResult,
    ) -> None:
        """Open each AngularJS Edit section one at a time, populate fields, and save."""
        cur_ctc = (getattr(pro, "current_ctc", None) if pro else None) or cfg_prof.get("current_ctc")
        lpa_val = f"{round(float(cur_ctc) / 100000, 2):g}" if cur_ctc and float(cur_ctc) > 0 else ""

        # Open & save primary preferences editor (salary)
        try:
            edit_links = [
                el for el in driver.find_elements(By.CSS_SELECTOR, "a.edit-link")
                if el.is_displayed()
            ]
            if edit_links and lpa_val:
                driver.execute_script("arguments[0].click();", edit_links[0])
                human_delay(0.8, 1.4, action="click")
                sal_el = self._find_first(driver, PROFILE_SALARY_INPUT)
                if sal_el:
                    sal_el.clear()
                    human_type(sal_el, lpa_val)
                    result.updated_fields.append("current_salary")
                save_btn = self._find_first(driver, PROFILE_SAVE_BUTTONS, visible_only=True)
                if save_btn:
                    driver.execute_script("arguments[0].click();", save_btn)
                    human_delay(1.2, 2.0, action="click")
        except Exception as exc:
            result.errors.append(f"current_salary: {exc}")

        # Open skills editor if skills are available from DB or parsed resume
        skills_list = resume_skills[:]
        if not skills_list and pro and getattr(pro, "skills", None):
            skills_list = [s.strip() for s in str(pro.skills).split(",") if s.strip()]
        if skills_list:
            try:
                skill_edits = driver.find_elements(By.CSS_SELECTOR, "a[ng-click*='skills_editor']")
                if skill_edits and skill_edits[0].is_displayed():
                    driver.execute_script("arguments[0].click();", skill_edits[0])
                    human_delay(0.8, 1.4, action="click")
                    skill_inp = self._find_first(driver, PROFILE_SKILLS_INPUT, visible_only=True)
                    added_count = 0
                    if skill_inp:
                        for sk in skills_list[:15]:
                            try:
                                human_type(skill_inp, sk)
                                human_delay(0.4, 0.8, action="typing")
                                skill_inp.send_keys(Keys.RETURN)
                                human_delay(0.3, 0.6, action="click")
                                added_count += 1
                            except Exception:
                                continue
                    save_btn = self._find_first(driver, PROFILE_SAVE_BUTTONS, visible_only=True)
                    if save_btn:
                        driver.execute_script("arguments[0].click();", save_btn)
                        human_delay(1.2, 2.0, action="click")
                    if added_count > 0:
                        result.updated_fields.append(f"skills({added_count})")
            except Exception as exc:
                result.errors.append(f"skills: {exc}")

    @staticmethod
    def _find_first(
        driver: Any,
        selectors: tuple[str, ...],
        visible_only: bool = True,
    ) -> Optional[Any]:
        for sel in selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if not visible_only or el.is_displayed():
                        return el
            except Exception:
                continue
        return None
