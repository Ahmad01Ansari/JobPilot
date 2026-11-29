"""Idempotent Glassdoor profile audit and synchronization."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

from selenium.webdriver.common.by import By

from modules.helpers import print_lg
from modules.human_behavior import human_delay


@dataclass
class ProfileSyncResult:
    """Structured result for Glassdoor profile sync and validation."""

    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    resume_uploaded: bool = False
    verified: bool = False


class GlassdoorProfileSync:
    """Audits and idempotently syncs JobPilot profile & resume onto Glassdoor."""

    PROFILE_URL = "https://www.glassdoor.co.in/member/profile/index.htm"

    def __init__(self, browser: Any, user_id: int = 1):
        self.browser = browser
        self.user_id = int(user_id or 1)

    @staticmethod
    def _norm(text: Any) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s+#.]", " ", str(text or "").lower())).strip()

    @classmethod
    def is_present_in_section(cls, candidate: str, section_text: str) -> bool:
        """Return True if candidate already appears in the rendered Glassdoor profile text."""
        cand = cls._norm(candidate)
        sec = cls._norm(section_text)
        if not cand:
            return True
        return cand in sec

    def _load_jobpilot_profile(self) -> Dict[str, Any]:
        """Load active user's headline, skills, experience, education, and resume."""
        headline = ""
        skills: List[str] = []
        work_experiences: List[Dict[str, Any]] = []
        education_history: List[Dict[str, Any]] = []
        resume_path = ""

        try:
            from app.services.profile_service import ProfileService
            from app.services.resume_service import ResumeService

            user, _, prof = ProfileService().get_primary_user_profile()
            uid = int(getattr(user, "id", None) or self.user_id)
            if prof:
                headline = str(getattr(prof, "headline", "") or getattr(prof, "current_title", "") or "").strip()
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

            res = ResumeService().get_default_resume(user_id=uid)
            if res and getattr(res, "file_path", None) and os.path.isfile(res.file_path):
                resume_path = res.file_path
        except Exception as exc:
            print_lg(f"[GlassdoorProfileSync] Profile load warning: {exc}")

        return {
            "headline": headline,
            "skills": skills,
            "work_experiences": work_experiences,
            "education_history": education_history,
            "resume_path": resume_path,
        }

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
            human_delay(3.0, 4.0, action="glassdoor_resume_upload")
            result.resume_uploaded = True
            result.updated_fields.append("resume")

    def _audit_sections(self, profile: Dict[str, Any], body_text: str, result: ProfileSyncResult) -> None:
        if profile.get("headline") and self.is_present_in_section(profile["headline"][:25], body_text):
            result.skipped_fields.append("headline(already_present)")
        skills = profile.get("skills") or []
        skills_existing = sum(1 for s in skills[:15] if self.is_present_in_section(s, body_text))
        if skills_existing:
            result.skipped_fields.append(f"skills_existing ({skills_existing})")
        exps = profile.get("work_experiences") or []
        emp_existing = sum(1 for e in exps if self.is_present_in_section(str(e.get("title") or ""), body_text))
        if emp_existing:
            result.skipped_fields.append(f"experience_existing ({emp_existing})")
        edus = profile.get("education_history") or []
        edu_existing = sum(1 for e in edus if self.is_present_in_section(str(e.get("institution") or e.get("school") or ""), body_text))
        if edu_existing:
            result.skipped_fields.append(f"education_existing ({edu_existing})")

    def sync_profile(self) -> ProfileSyncResult:
        """Execute idempotent Glassdoor profile audit and synchronization."""
        result = ProfileSyncResult()
        if not self.browser or not getattr(self.browser, "driver", None):
            self.browser.start()
        driver = self.browser.driver
        profile = self._load_jobpilot_profile()

        try:
            driver.get(self.PROFILE_URL)
            human_delay(2.5, 3.5, action="glassdoor_profile_load")
            title = (getattr(driver, "title", "") or "").lower()
            cur = (driver.current_url or "").lower()
            if "just a moment" in title or "security" in title:
                result.errors.append("cloudflare_challenge")
                return result
            if "login" in cur or "signin" in cur:
                result.errors.append("authentication_failed")
                return result

            body_text = driver.execute_script("return document.body ? document.body.innerText : '';") or ""
            self._sync_resume(driver, profile, body_text, result)
            self._audit_sections(profile, body_text, result)

            result.verified = "glassdoor" in (driver.current_url or "").lower()
            print_lg(f"[GlassdoorProfileSync] Completed: updated={result.updated_fields}, skipped={result.skipped_fields}")
        except Exception as exc:
            result.errors.append(f"profile_sync_exception: {exc}")
            print_lg(f"[GlassdoorProfileSync] Error: {exc}")
        return result
