"""Idempotent Naukri profile audit and synchronization (/mnjuser/profile)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Set

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type


@dataclass
class ProfileSyncResult:
    """Structured result for Naukri profile sync and validation."""

    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    resume_uploaded: bool = False
    verified: bool = False


class NaukriProfileSync:
    """Audits and idempotently syncs JobPilot profile & resume onto Naukri."""

    PROFILE_URL = "https://www.naukri.com/mnjuser/profile"

    def __init__(self, browser: Any, user_id: int = 1):
        self.browser = browser
        self.user_id = int(user_id or 1)

    @staticmethod
    def _norm(text: Any) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s+#.]", " ", str(text or "").lower())).strip()

    @classmethod
    def is_present_in_section(cls, candidate: str, section_text: str) -> bool:
        """Return True if candidate already appears in the rendered Naukri section text."""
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
            print_lg(f"[NaukriProfileSync] Profile load warning: {exc}")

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
    def _scroll_section(driver: Any, section_id: str) -> str:
        """Scroll a lazy* Naukri section into view to trigger lazy-loading and return its text."""
        els = driver.find_elements(By.ID, section_id)
        if not els:
            return ""
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", els[0])
        human_delay(0.8, 1.2, action=f"load_{section_id}")
        return (els[0].text or "").strip()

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
                if btn.is_displayed() and (btn.text or "").strip().lower() == "save":
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                    human_click(driver, btn)
                    human_delay(1.8, 2.5, action="naukri_save")
                    return True
            except Exception:
                continue
        return False

    def _sync_resume(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        resume_path = profile.get("resume_path", "")
        if not resume_path or not os.path.isfile(resume_path):
            result.skipped_fields.append("resume(no_local_file)")
            return
        sec_text = self._scroll_section(driver, "lazyAttachCV")
        fname = os.path.basename(resume_path)
        if fname.lower() in sec_text.lower():
            result.skipped_fields.append("resume(already_uploaded)")
            return
        file_inps = driver.find_elements(By.CSS_SELECTOR, "input#attachCV, input[type='file']")
        if file_inps:
            file_inps[0].send_keys(resume_path)
            human_delay(3.0, 4.0, action="naukri_resume_upload")
            result.resume_uploaded = True
            result.updated_fields.append("resume")

    def _sync_headline(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        headline = profile.get("headline", "")
        if not headline:
            result.skipped_fields.append("headline(empty_local)")
            return
        sec_text = self._scroll_section(driver, "lazyResumeHead")
        cleaned = sec_text.replace("Resume headline", "").replace("editOneTheme", "").strip()
        if cleaned and len(cleaned) >= 15:
            result.skipped_fields.append("headline(already_present)")
            return
        edits = driver.find_elements(By.CSS_SELECTOR, "#lazyResumeHead span.edit, #lazyResumeHead .edit.icon")
        if edits and edits[0].is_displayed():
            human_click(driver, edits[0])
            human_delay(1.0, 1.5, action="open_headline_modal")
            tas = [t for t in driver.find_elements(By.CSS_SELECTOR, "textarea#resumeHeadlineTxt, .lightbox textarea, textarea") if t.is_displayed()]
            if tas:
                self._clear_and_type(driver, tas[0], headline[:250])
                if self._click_save(driver):
                    result.updated_fields.append("headline")

    def _sync_key_skills(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        skills = profile.get("skills") or []
        if not skills:
            result.skipped_fields.append("skills(empty_local)")
            return
        sec_text = self._scroll_section(driver, "lazyKeySkills")
        missing = [s for s in skills[:15] if not self.is_present_in_section(s, sec_text)]
        if not missing:
            result.skipped_fields.append(f"skills_existing ({len(skills[:15])})")
            return
        edits = driver.find_elements(By.CSS_SELECTOR, "#lazyKeySkills span.edit, #lazyKeySkills .edit.icon")
        if not edits or not edits[0].is_displayed():
            result.skipped_fields.append("skills(edit_trigger_not_found)")
            return
        human_click(driver, edits[0])
        human_delay(1.2, 1.8, action="open_skills_modal")
        s_inps = [i for i in driver.find_elements(By.CSS_SELECTOR, "input#keySkillSugg, .lightbox input[type='text']") if i.is_displayed()]
        added = 0
        if s_inps:
            for sk in missing[:10]:
                try:
                    self._clear_and_type(driver, s_inps[0], sk)
                    human_delay(0.8, 1.2, action="naukri_skill_sugg")
                    opts = [o for o in driver.find_elements(By.CSS_SELECTOR, ".Sbtn, ul.Sdrop li, [id*='sug'] li") if o.is_displayed()]
                    if opts:
                        human_click(driver, opts[0])
                        added += 1
                    else:
                        s_inps[0].send_keys(Keys.ENTER)
                        added += 1
                except Exception:
                    continue
            self._click_save(driver)
        if added:
            result.updated_fields.append(f"skills (+{added})")
        if len(skills[:15]) - len(missing) > 0:
            result.skipped_fields.append(f"skills_existing ({len(skills[:15]) - len(missing)})")

    def _sync_summary(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        bio = profile.get("bio", "")
        if not bio:
            result.skipped_fields.append("profile_summary(empty_local)")
            return
        sec_text = self._scroll_section(driver, "lazyProfileSummary")
        cleaned = sec_text.replace("Profile summary", "").replace("editOneTheme", "").strip()
        if cleaned and len(cleaned) >= 20 and "add profile summary" not in cleaned.lower():
            result.skipped_fields.append("profile_summary(already_present)")
            return
        triggers = [
            e for e in driver.find_elements(By.CSS_SELECTOR, "#lazyProfileSummary span.edit, #lazyProfileSummary .edit.icon, #lazyProfileSummary span.add")
            if e.is_displayed()
        ]
        if triggers:
            human_click(driver, triggers[0])
            human_delay(1.0, 1.5, action="open_summary_modal")
            tas = [t for t in driver.find_elements(By.CSS_SELECTOR, "textarea#profileSummaryTxt, .lightbox textarea, textarea") if t.is_displayed()]
            if tas:
                self._clear_and_type(driver, tas[0], bio[:1000])
                if self._click_save(driver):
                    result.updated_fields.append("profile_summary")

    def _audit_lazy_sections(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        """Audit Employment, Education, and Projects sections so existing entries are recorded."""
        emp_text = self._scroll_section(driver, "lazyEmployment")
        exps = profile.get("work_experiences") or []
        emp_existing = sum(1 for e in exps if self.is_present_in_section(str(e.get("title") or ""), emp_text))
        if emp_existing:
            result.skipped_fields.append(f"employment_existing ({emp_existing})")

        edu_text = self._scroll_section(driver, "lazyEducation")
        edus = profile.get("education_history") or []
        edu_existing = sum(1 for e in edus if self.is_present_in_section(str(e.get("institution") or e.get("school") or ""), edu_text))
        if edu_existing:
            result.skipped_fields.append(f"education_existing ({edu_existing})")

        proj_text = self._scroll_section(driver, "lazyProject")
        projs = profile.get("projects") or []
        proj_existing = sum(1 for p in projs if self.is_present_in_section(str(p.get("name") or p.get("title") or ""), proj_text))
        if proj_existing:
            result.skipped_fields.append(f"projects_existing ({proj_existing})")

    def sync_profile(self) -> ProfileSyncResult:
        """Execute full idempotent Naukri profile audit and synchronization."""
        result = ProfileSyncResult()
        if not self.browser or not getattr(self.browser, "driver", None):
            self.browser.start()
        driver = self.browser.driver
        profile = self._load_jobpilot_profile()

        try:
            driver.get(self.PROFILE_URL)
            human_delay(2.5, 3.5, action="naukri_profile_load")
            if "naukri.com/mnjuser/profile" not in (driver.current_url or "").lower():
                result.errors.append("authentication_failed")
                return result

            self._sync_resume(driver, profile, result)
            self._sync_headline(driver, profile, result)
            self._sync_key_skills(driver, profile, result)
            self._sync_summary(driver, profile, result)
            self._audit_lazy_sections(driver, profile, result)

            result.verified = "naukri.com/mnjuser/profile" in (driver.current_url or "").lower()
            print_lg(f"[NaukriProfileSync] Completed: updated={result.updated_fields}, skipped={result.skipped_fields}")
        except Exception as exc:
            result.errors.append(f"profile_sync_exception: {exc}")
            print_lg(f"[NaukriProfileSync] Error: {exc}")
        return result
