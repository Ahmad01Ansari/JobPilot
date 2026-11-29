"""Mode 1: Automated Unstop profile & resume synchronization from JobPilot SSOT."""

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
from platforms.unstop.selectors import HOME_URL, RESUME_FILE_INPUT_SELECTORS


@dataclass
class ProfileSyncResult:
    """Structured outcome of an Unstop profile synchronization run."""

    success: bool
    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class UnstopProfileSync:
    """Syncs candidate profile, links, skills, and default resume PDF into Unstop."""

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

    def _navigate_to_profile_page(self, driver: Any) -> bool:
        """Open the logged-in user's Unstop /u/<handle> profile page via the avatar menu."""
        if "/u/" in (getattr(driver, "current_url", "") or ""):
            return True
        try:
            driver.get(HOME_URL)
            human_delay(2.2, 3.2, action="page_load")
            for sel in (".user-avatar-trigger", "img.avatar-img"):
                els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if els:
                    human_click(driver, els[0])
                    human_delay(0.8, 1.4, action="click")
                    break
            for btn in driver.find_elements(By.CSS_SELECTOR, "button, a"):
                if btn.is_displayed() and "view profile" in (btn.text or "").lower():
                    human_click(driver, btn)
                    human_delay(2.5, 4.0, action="page_load")
                    return "/u/" in (getattr(driver, "current_url", "") or "")
        except Exception:
            pass
        return "/u/" in (getattr(driver, "current_url", "") or "")

    @staticmethod
    def _open_edit_drawer(driver: Any, aria_label: str) -> bool:
        """Scroll to and click an Unstop section edit icon, waiting for drawer inputs to appear."""
        from selenium.webdriver.support.ui import WebDriverWait

        for sel in (f"un-icon[aria-label='{aria_label}']", f"[aria-label='{aria_label}']"):
            try:
                els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if els:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", els[0])
                    human_delay(0.3, 0.5, action="scroll")
                    try:
                        human_click(driver, els[0])
                    except Exception:
                        driver.execute_script("arguments[0].click();", els[0])
                    try:
                        WebDriverWait(driver, 5).until(
                            lambda d: any(
                                i.is_displayed()
                                for i in d.find_elements(By.CSS_SELECTOR, "input[name='first_name'], input[name='linkedinLink'], input[type='file'], nav input, nav textarea")
                            )
                        )
                    except Exception:
                        pass
                    human_delay(0.6, 1.0, action="click")
                    return True
            except Exception:
                continue
        return False

    @staticmethod
    def _save_and_close_drawer(driver: Any, profile_url: str) -> None:
        try:
            for btn in driver.find_elements(By.CSS_SELECTOR, "button[type='submit'], button"):
                if btn.is_displayed() and (btn.text or "").strip().lower() in ("save", "save changes", "update", "submit", "done"):
                    human_click(driver, btn)
                    human_delay(1.2, 1.8, action="click")
                    break
        except Exception:
            pass
        # Ensure drawer overlay is dismissed before the next section
        try:
            driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            human_delay(0.4, 0.7, action="click")
        except Exception:
            pass
        if profile_url and "/u/" in profile_url:
            try:
                if driver.find_elements(By.CSS_SELECTOR, "nav.custom-scrollbar, .mat-drawer-shown"):
                    driver.get(profile_url)
                    human_delay(2.0, 3.0, action="page_load")
            except Exception:
                pass

    @staticmethod
    def _click_drawer_tab(driver: Any, tab_name: str) -> bool:
        """Click a sidebar tab (e.g. 'About', 'Resume', 'Skills', 'Social Links') inside Unstop's unified Edit Profile drawer."""
        target = tab_name.strip().lower()
        for sel in ("span", "li", "a", "button", "[role='tab']"):
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if not el.is_displayed():
                        continue
                    lines = [ln.strip().lower() for ln in (el.text or "").splitlines() if ln.strip()]
                    if not lines or len(lines) > 3:
                        continue
                    if lines[0] == target:
                        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                        human_click(driver, el)
                        human_delay(1.0, 1.5, action="click")
                        return True
            except Exception:
                continue
        return False

    def sync_profile(self) -> ProfileSyncResult:
        """Synchronize and validate verified JobPilot profile data and default resume to Unstop."""
        result = ProfileSyncResult(success=False)

        if not self.auth.ensure_authenticated():
            result.errors.append("Authentication failed for Unstop profile sync.")
            return result

        driver = self.browser.driver
        if not self._navigate_to_profile_page(driver):
            result.errors.append("Could not open Unstop profile page (/u/<handle>).")
            return result

        profile_url = getattr(driver, "current_url", "") or ""
        user, profile, prof = self.profile_service.get_primary_user_profile()
        if not user or not profile:
            result.errors.append("Primary JobPilot user profile not found.")
            return result

        first_name = (getattr(profile, "first_name", "") or "").strip()
        last_name = (getattr(profile, "last_name", "") or "").strip()
        summary_text = (getattr(prof, "summary", "") or getattr(prof, "headline", "") or "").strip() if prof else ""
        linkedin_url = (getattr(prof, "linkedin_url", "") or "").strip() if prof else ""
        github_url = (getattr(prof, "github_url", "") or "").strip() if prof else ""
        portfolio_url = (getattr(prof, "portfolio_url", "") or "").strip() if prof else ""

        def _click_save() -> None:
            try:
                for btn in driver.find_elements(By.CSS_SELECTOR, "button[type='submit'], button"):
                    if btn.is_displayed() and (btn.text or "").strip().lower() in ("save", "save changes", "update"):
                        human_click(driver, btn)
                        human_delay(1.0, 1.6, action="click")
                        return
            except Exception:
                pass

        def _fill_first_visible(sels: List[str], value: str, label: str) -> None:
            if not value:
                result.skipped_fields.append(label)
                return
            for sel in sels:
                try:
                    for el in driver.find_elements(By.CSS_SELECTOR, sel):
                        if el.is_displayed():
                            if self._set_input_if_needed(el, value):
                                result.updated_fields.append(label)
                            else:
                                result.skipped_fields.append(f"{label}(already_synced)")
                            return
                except Exception:
                    continue
            result.skipped_fields.append(label)

        # Open Unstop's unified Edit Profile drawer once
        if not self._open_edit_drawer(driver, "Edit profile"):
            result.errors.append("Could not open Unstop Edit Profile drawer.")
            return result

        try:
            # 1. Basic Details (first_name, last_name)
            pre_cnt = len(result.updated_fields)
            _fill_first_visible(["input[name='first_name']", "input[name*='first']"], first_name, "first_name")
            _fill_first_visible(["input[name='last_name']", "input[name*='last']"], last_name, "last_name")
            if len(result.updated_fields) > pre_cnt:
                _click_save()

            # 2. About / Bio tab
            if self._click_drawer_tab(driver, "About"):
                pre_cnt = len(result.updated_fields)
                _fill_first_visible(["textarea", "input[name*='about']"], summary_text, "bio")
                if len(result.updated_fields) > pre_cnt:
                    _click_save()
            else:
                result.skipped_fields.append("bio")

            # 3. Skills tab
            skills: List[str] = []
            if prof and getattr(prof, "skills", None):
                skills = [str(s).strip() for s in prof.skills if str(s).strip()]
            if skills and self._click_drawer_tab(driver, "Skills"):
                sk_inp = None
                for sel in ("input[placeholder*='List your skills']", "input[placeholder*='skills']"):
                    els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                    if els:
                        sk_inp = els[0]
                        break
                if sk_inp:
                    existing_txt = (driver.find_element(By.TAG_NAME, "body").text or "").lower()
                    added_skills = []
                    for sk in skills[:10]:
                        if sk.lower() in existing_txt:
                            continue
                        try:
                            from selenium.webdriver.support.ui import WebDriverWait

                            sk_inp.send_keys(Keys.CONTROL, "a")
                            sk_inp.send_keys(Keys.BACKSPACE)
                            human_type(sk_inp, sk)
                            try:
                                WebDriverWait(driver, 5).until(
                                    lambda d: any(
                                        o.is_displayed() and sk.lower().split()[0] in (o.text or "").lower()
                                        for o in d.find_elements(By.CSS_SELECTOR, "li.ng-star-inserted, [role='option'], .ng-option")
                                    )
                                )
                            except Exception:
                                pass
                            human_delay(0.3, 0.5, action="type")
                            opts = [
                                o
                                for o in driver.find_elements(By.CSS_SELECTOR, "li.ng-star-inserted, [role='option'], .ng-option")
                                if o.is_displayed() and sk.lower().split()[0] in (o.text or "").lower()
                            ]
                            if opts:
                                human_click(driver, opts[0])
                            else:
                                sk_inp.send_keys(Keys.RETURN)
                            human_delay(0.4, 0.7, action="click")
                            added_skills.append(sk)
                        except Exception:
                            continue
                    if added_skills:
                        result.updated_fields.append("skills")
                        _click_save()
                    else:
                        result.skipped_fields.append("skills(already_synced)")
                else:
                    result.skipped_fields.append("skills")
            else:
                result.skipped_fields.append("skills")

            # 4. Social Links tab
            if self._click_drawer_tab(driver, "Social Links") or self._open_edit_drawer(driver, "Edit social links"):
                _fill_first_visible(["input[name='linkedinLink']", "input[name*='linkedin']"], linkedin_url, "linkedin_url")
                _fill_first_visible(["input[name='githubLink']", "input[name*='github']"], github_url, "github_url")
                _fill_first_visible(["input[name='customLink']", "input[name*='portfolio']", "input[name*='website']"], portfolio_url, "portfolio_url")
                _click_save()
            else:
                result.skipped_fields.extend(["linkedin_url", "github_url", "portfolio_url"])

            # 5. Resume tab
            active_uid = getattr(user, "id", None) or self.user_id
            default_resume = self.resume_service.get_default_resume(user_id=active_uid)
            if default_resume and getattr(default_resume, "file_path", None) and os.path.exists(default_resume.file_path):
                if self._click_drawer_tab(driver, "Resume"):
                    try:
                        file_inp = None
                        for sel in RESUME_FILE_INPUT_SELECTORS:
                            els = driver.find_elements(By.CSS_SELECTOR, sel)
                            if els:
                                file_inp = els[0]
                                break
                        if file_inp:
                            file_inp.send_keys(os.path.abspath(default_resume.file_path))
                            human_delay(2.0, 3.5, action="page_load")
                            result.updated_fields.append("resume")
                            _click_save()
                        else:
                            result.skipped_fields.append("resume")
                    except Exception as exc:
                        result.errors.append(f"resume: {exc}")
                else:
                    result.skipped_fields.append("resume")
            else:
                result.skipped_fields.append("resume")

            # 6. Work Experience & Projects validation against JobPilot profile
            curr_emp = (getattr(prof, "current_employer", "") or "").strip() if prof else ""
            if self._click_drawer_tab(driver, "Work Experience"):
                drw_txt = (driver.find_element(By.TAG_NAME, "body").text or "").lower()
                if curr_emp and curr_emp.lower() in drw_txt:
                    result.skipped_fields.append("experience(already_synced)")
                else:
                    result.skipped_fields.append("experience")
            else:
                result.skipped_fields.append("experience")

            if self._click_drawer_tab(driver, "Projects"):
                result.skipped_fields.append("projects(no_jobpilot_projects_table)")
            else:
                result.skipped_fields.append("projects")
        finally:
            self._save_and_close_drawer(driver, profile_url)

        result.success = len(result.errors) == 0
        print_lg(
            f"[UnstopProfileSync] Completed: updated={result.updated_fields}, "
            f"skipped={result.skipped_fields}, errors={result.errors}"
        )
        return result
