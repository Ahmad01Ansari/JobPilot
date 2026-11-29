"""Idempotent Foundit profile audit and synchronization (/seeker/profile)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.foundit.selectors import USER_HOME_URL


@dataclass
class ProfileSyncResult:
    """Structured result for Foundit profile sync and validation."""

    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    resume_uploaded: bool = False
    verified: bool = False


class FounditProfileSync:
    """Audits and idempotently syncs JobPilot profile & resume onto Foundit."""

    PROFILE_URL = "https://www.foundit.in/seeker/profile"

    def __init__(self, browser: Any, user_id: int = 1):
        self.browser = browser
        self.user_id = int(user_id or 1)

    @staticmethod
    def _norm(text: Any) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s+#.]", " ", str(text or "").lower())).strip()

    @classmethod
    def is_present_in_section(cls, candidate: str, section_text: str) -> bool:
        """Return True if candidate already appears in the rendered Foundit profile text."""
        cand = cls._norm(candidate)
        sec = cls._norm(section_text)
        if not cand:
            return True
        return cand in sec

    def _load_jobpilot_profile(self) -> Dict[str, Any]:
        """Load active user's headline, summary, skills, experience, education, projects, and resume."""
        headline = ""
        bio = ""
        skills: List[str] = []
        work_experiences: List[Dict[str, Any]] = []
        education_history: List[Dict[str, Any]] = []
        projects: List[Dict[str, Any]] = []
        resume_path = ""

        try:
            from app.services.profile_service import ProfileService
            from app.services.resume_service import ResumeService

            user, _, prof = ProfileService().get_primary_user_profile()
            uid = int(getattr(user, "id", None) or self.user_id)
            if prof:
                headline = str(getattr(prof, "headline", "") or getattr(prof, "current_title", "") or "").strip()
                bio = str(getattr(prof, "summary", "") or "").strip()
                for attr in ("skills", "primary_skills", "secondary_skills"):
                    raw = getattr(prof, attr, None) or []
                    if isinstance(raw, list):
                        for s in raw:
                            val = str(s.get("name", s) if isinstance(s, dict) else s).strip()
                            if val and val.lower() not in {x.lower() for x in skills}:
                                skills.append(val)
                raw_exp = getattr(prof, "work_experiences", None) or []
                if isinstance(raw_exp, list):
                    work_experiences = [e for e in raw_exp if isinstance(e, dict)]
                raw_edu = getattr(prof, "education_history", None) or []
                if isinstance(raw_edu, list):
                    education_history = [e for e in raw_edu if isinstance(e, dict)]
                raw_proj = getattr(prof, "projects", None) or []
                if isinstance(raw_proj, list):
                    projects = [p for p in raw_proj if isinstance(p, dict)]

            res = ResumeService().get_default_resume(user_id=uid)
            if res and getattr(res, "file_path", None) and os.path.isfile(res.file_path):
                resume_path = res.file_path
        except Exception as exc:
            print_lg(f"[FounditProfileSync] Profile load warning: {exc}")

        return {
            "headline": headline,
            "bio": bio,
            "skills": skills,
            "work_experiences": work_experiences,
            "education_history": education_history,
            "projects": projects,
            "resume_path": resume_path,
        }

    @staticmethod
    def _clear_and_type(driver: Any, el: Any, text: str) -> None:
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
        try:
            ActionChains(driver).move_to_element(el).click().key_down(Keys.CONTROL).send_keys("a").key_up(Keys.CONTROL).send_keys(Keys.BACKSPACE).perform()
            if text:
                human_type(el, text)
        except Exception:
            driver.execute_script(
                "const i=arguments[0], v=arguments[1];"
                "const p=i.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;"
                "Object.getOwnPropertyDescriptor(p,'value').set.call(i,v);"
                "i.dispatchEvent(new Event('input',{bubbles:true}));"
                "i.dispatchEvent(new Event('change',{bubbles:true}));",
                el,
                text or "",
            )

    @staticmethod
    def _click_save(driver: Any) -> bool:
        for btn in driver.find_elements(By.CSS_SELECTOR, "button[type='submit'], button"):
            try:
                if btn.is_displayed() and (btn.text or "").strip().lower() in ("save", "save changes", "submit"):
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                    human_click(driver, btn)
                    human_delay(1.5, 2.5, action="foundit_save")
                    return True
            except Exception:
                continue
        return False

    def _sync_resume(self, driver: Any, profile: Dict[str, Any], body_text: str, result: ProfileSyncResult) -> None:
        resume_path = profile.get("resume_path", "")
        if not resume_path or not os.path.isfile(resume_path):
            result.skipped_fields.append("resume(no_local_file)")
            return
        fname = os.path.basename(resume_path)
        if fname.lower() in body_text.lower():
            result.skipped_fields.append("resume(already_uploaded)")
            return
        file_inps = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
        if file_inps:
            file_inps[0].send_keys(resume_path)
            human_delay(3.0, 4.0, action="foundit_resume_upload")
            result.resume_uploaded = True
            result.updated_fields.append("resume")

    def _sync_skills(self, driver: Any, profile: Dict[str, Any], body_text: str, result: ProfileSyncResult) -> None:
        skills = profile.get("skills") or []
        if not skills:
            result.skipped_fields.append("skills(empty_local)")
            return
        missing = [s for s in skills[:15] if not self.is_present_in_section(s, body_text)]
        existing_cnt = len(skills[:15]) - len(missing)
        if not missing:
            result.skipped_fields.append(f"skills_existing ({existing_cnt})")
            return
        triggers = [
            e for e in driver.find_elements(By.XPATH, "//*[contains(translate(normalize-space(.),'SKILLS','skills'),'skill')]/ancestor::*[self::section or self::div][1]//button | //*[contains(@aria-label,'skill' i)]")
            if e.is_displayed()
        ]
        added = 0
        if triggers:
            human_click(driver, triggers[0])
            human_delay(1.0, 1.5, action="open_foundit_skills")
            inps = [i for i in driver.find_elements(By.CSS_SELECTOR, "[role='dialog'] input[type='text'], input[placeholder*='skill' i]") if i.is_displayed()]
            if inps:
                for sk in missing[:10]:
                    try:
                        self._clear_and_type(driver, inps[0], sk)
                        human_delay(0.8, 1.2, action="foundit_skill_type")
                        inps[0].send_keys(Keys.ENTER)
                        added += 1
                    except Exception:
                        continue
                self._click_save(driver)
        if added:
            result.updated_fields.append(f"skills (+{added})")
        if existing_cnt:
            result.skipped_fields.append(f"skills_existing ({existing_cnt})")

    def _audit_sections(self, profile: Dict[str, Any], body_text: str, result: ProfileSyncResult) -> None:
        if profile.get("headline") and self.is_present_in_section(profile["headline"][:25], body_text):
            result.skipped_fields.append("headline(already_present)")
        exps = profile.get("work_experiences") or []
        emp_existing = sum(1 for e in exps if self.is_present_in_section(str(e.get("title") or ""), body_text))
        if emp_existing:
            result.skipped_fields.append(f"experience_existing ({emp_existing})")
        edus = profile.get("education_history") or []
        edu_existing = sum(1 for e in edus if self.is_present_in_section(str(e.get("institution") or e.get("school") or ""), body_text))
        if edu_existing:
            result.skipped_fields.append(f"education_existing ({edu_existing})")
        projs = profile.get("projects") or []
        proj_existing = sum(1 for p in projs if self.is_present_in_section(str(p.get("name") or p.get("title") or ""), body_text))
        if proj_existing:
            result.skipped_fields.append(f"projects_existing ({proj_existing})")

    def sync_profile(self) -> ProfileSyncResult:
        """Execute idempotent Foundit profile audit and synchronization."""
        result = ProfileSyncResult()
        if not self.browser or not getattr(self.browser, "driver", None):
            self.browser.start()
        driver = self.browser.driver
        profile = self._load_jobpilot_profile()

        try:
            driver.get(USER_HOME_URL)
            human_delay(2.0, 3.0, action="foundit_home_load")
            driver.get(self.PROFILE_URL)
            human_delay(2.5, 3.5, action="foundit_profile_load")

            title = (getattr(driver, "title", "") or "").lower()
            cur = (driver.current_url or "").lower()
            if "access denied" in title:
                result.errors.append("access_denied_headless")
                return result
            if "login" in cur or "rio/login" in cur:
                result.errors.append("authentication_failed")
                return result

            body_text = driver.execute_script("return document.body ? document.body.innerText : '';") or ""
            self._sync_resume(driver, profile, body_text, result)
            self._sync_skills(driver, profile, body_text, result)
            self._audit_sections(profile, body_text, result)

            result.verified = "foundit.in" in (driver.current_url or "").lower() and "login" not in (driver.current_url or "").lower()
            print_lg(f"[FounditProfileSync] Completed: updated={result.updated_fields}, skipped={result.skipped_fields}")
        except Exception as exc:
            result.errors.append(f"profile_sync_exception: {exc}")
            print_lg(f"[FounditProfileSync] Error: {exc}")
        return result
