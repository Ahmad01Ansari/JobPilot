"""Idempotent LinkedIn profile audit and synchronization."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select, WebDriverWait

from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type


@dataclass
class ProfileSyncResult:
    """Structured result for LinkedIn profile sync and validation."""

    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    verified: bool = False


class LinkedInProfileSync:
    """Audits and idempotently syncs JobPilot profile data onto LinkedIn."""

    ME_URL = "https://www.linkedin.com/in/me/"

    def __init__(self, browser: Any, user_id: int = 1):
        self.browser = browser
        self.user_id = int(user_id or 1)

    @staticmethod
    def _norm(text: Any) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s+#.]", " ", str(text or "").lower())).strip()

    @classmethod
    def extract_existing_labels(cls, labels: List[str], prefix: str, suffix: str = "") -> Set[str]:
        """Extract normalized item names from LinkedIn Edit button aria-labels."""
        found: Set[str] = set()
        p_low = prefix.lower()
        s_low = suffix.lower()
        for raw in labels:
            txt = (raw or "").strip()
            low = txt.lower()
            if p_low and not low.startswith(p_low):
                continue
            inner = txt[len(prefix):].strip()
            if s_low and inner.lower().endswith(s_low):
                inner = inner[: -len(suffix)].strip()
            normed = cls._norm(inner)
            if normed:
                found.add(normed)
        return found

    @classmethod
    def is_existing_item(cls, candidate: str, existing_set: Set[str]) -> bool:
        """Return True if candidate matches or overlaps an existing normalized LinkedIn item."""
        cand = cls._norm(candidate)
        if not cand:
            return True
        if cand in existing_set:
            return True
        for ex in existing_set:
            if cand in ex or ex in cand:
                return True
        return False

    @classmethod
    def is_existing_experience(cls, title: str, company: str, existing_entries: Set[str]) -> bool:
        """Check if a role+company pair already exists in LinkedIn experience Edit labels."""
        t_norm = cls._norm(title)
        c_norm = cls._norm(company)
        if not t_norm and not c_norm:
            return True
        combined = cls._norm(f"{title} at {company}")
        if combined in existing_entries:
            return True
        for ex in existing_entries:
            if t_norm and c_norm and t_norm in ex and c_norm in ex:
                return True
            if " at " in ex and t_norm and c_norm:
                ex_title, ex_comp = ex.split(" at ", 1)
                if (t_norm in ex_title or ex_title in t_norm) and (c_norm in ex_comp or ex_comp in c_norm):
                    return True
            if t_norm and ex == t_norm:
                return True
        return False

    def _load_jobpilot_profile(self) -> Dict[str, Any]:
        """Load active user's profile, skills, work experiences, education, and projects."""
        headline = ""
        bio = ""
        current_city = ""
        skills: List[str] = []
        work_experiences: List[Dict[str, Any]] = []
        education_history: List[Dict[str, Any]] = []
        projects: List[Dict[str, Any]] = []

        try:
            from app.services.profile_service import ProfileService
            from modules.config_loader import get_personal

            user, personal, prof = ProfileService().get_primary_user_profile()
            uid = int(getattr(user, "id", None) or self.user_id)
            p_cfg = get_personal(user_id=uid) or {}
            current_city = str(getattr(personal, "current_city", "") or p_cfg.get("current_city", "") or "").strip()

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
        except Exception as exc:
            print_lg(f"[LinkedInProfileSync] Profile load warning: {exc}")

        return {
            "headline": headline,
            "bio": bio,
            "current_city": current_city,
            "skills": skills,
            "work_experiences": work_experiences,
            "education_history": education_history,
            "projects": projects,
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
                if btn.is_displayed() and (btn.text or "").strip().lower() == "save":
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                    human_click(driver, btn)
                    human_delay(1.8, 2.5, action="linkedin_save")
                    return True
            except Exception:
                continue
        return False

    def _resolve_profile_base_url(self, driver: Any) -> str:
        driver.get(self.ME_URL)
        human_delay(2.5, 3.5, action="resolve_profile")
        cur = (driver.current_url or "").split("?")[0].rstrip("/")
        if "/in/" in cur:
            parts = cur.split("/in/", 1)
            slug = parts[1].split("/", 1)[0]
            return f"https://www.linkedin.com/in/{slug}"
        return ""

    def _collect_aria_labels(self, driver: Any) -> List[str]:
        return driver.execute_script(
            "return Array.from(document.querySelectorAll('a[aria-label], button[aria-label]'))"
            ".map(e => e.getAttribute('aria-label') || '').filter(Boolean);"
        ) or []

    def _sync_intro_headline(self, driver: Any, base_url: str, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        headline = profile.get("headline", "")
        if not headline:
            result.skipped_fields.append("headline(empty_local)")
            return
        driver.get(f"{base_url}/edit/intro")
        human_delay(2.0, 3.0, action="load_intro")
        try:
            hl_inp = None
            for inp in driver.find_elements(By.CSS_SELECTOR, "[role='dialog'] input[type='text'], input[type='text']"):
                if not inp.is_displayed():
                    continue
                val = (inp.get_attribute("value") or "").strip()
                lbl = driver.execute_script(
                    "const id=arguments[0].id; const l=id?document.querySelector(`label[for='${id}']`):null;"
                    "return l?(l.innerText||'').toLowerCase():'';",
                    inp,
                )
                if "headline" in lbl:
                    hl_inp = inp
                    break
            if hl_inp is not None:
                cur_val = (hl_inp.get_attribute("value") or "").strip()
                if cur_val and len(cur_val) >= 10:
                    result.skipped_fields.append("headline(already_present)")
                else:
                    self._clear_and_type(driver, hl_inp, headline[:220])
                    if self._click_save(driver):
                        result.updated_fields.append("headline")
            else:
                result.skipped_fields.append("headline(input_not_found)")
        except Exception as exc:
            result.errors.append(f"intro_sync: {exc}")

    def _sync_about(self, driver: Any, base_url: str, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        bio = profile.get("bio", "")
        if not bio:
            result.skipped_fields.append("about(empty_local)")
            return
        driver.get(f"{base_url}/")
        human_delay(2.0, 3.0, action="load_profile_about")
        try:
            about_triggers = [
                el for el in driver.find_elements(By.CSS_SELECTOR, "a[href*='edit/forms/summary'], button[aria-label*='Edit about' i]")
                if el.is_displayed()
            ]
            if not about_triggers:
                result.skipped_fields.append("about(trigger_not_found)")
                return
            human_click(driver, about_triggers[0])
            human_delay(1.5, 2.2, action="open_about_modal")
            tas = [t for t in driver.find_elements(By.CSS_SELECTOR, "[role='dialog'] textarea, textarea") if t.is_displayed()]
            if tas:
                cur_val = (tas[0].get_attribute("value") or "").strip()
                if cur_val and len(cur_val) >= 20:
                    result.skipped_fields.append("about(already_present)")
                else:
                    self._clear_and_type(driver, tas[0], bio[:2600])
                    if self._click_save(driver):
                        result.updated_fields.append("about")
        except Exception as exc:
            result.errors.append(f"about_sync: {exc}")

    def _sync_experience(self, driver: Any, base_url: str, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        exps = profile.get("work_experiences") or []
        if not exps:
            result.skipped_fields.append("experience(empty_local)")
            return
        driver.get(f"{base_url}/details/experience/")
        human_delay(2.0, 3.0, action="load_experience")
        existing = self.extract_existing_labels(self._collect_aria_labels(driver), prefix="Edit ")
        added = 0
        skipped = 0
        for exp in exps:
            title = str(exp.get("title") or "").strip()
            company = str(exp.get("company") or "").strip()
            if not title or not company:
                continue
            if self.is_existing_experience(title, company, existing):
                skipped += 1
                continue
            try:
                add_btns = [b for b in driver.find_elements(By.CSS_SELECTOR, "button[aria-label*='Add a position' i], a[href*='position/new']") if b.is_displayed()]
                if not add_btns:
                    break
                human_click(driver, add_btns[0])
                human_delay(1.2, 2.0, action="open_add_position")
                # Click "Add position" menu item if dropdown appeared
                for item in driver.find_elements(By.CSS_SELECTOR, "[role='menuitem'], .artdeco-dropdown__item"):
                    if item.is_displayed() and "add position" in (item.text or "").lower():
                        human_click(driver, item)
                        human_delay(1.5, 2.2, action="open_position_modal")
                        break
                dialog_inps = [i for i in driver.find_elements(By.CSS_SELECTOR, "[role='dialog'] input[type='text']") if i.is_displayed()]
                if len(dialog_inps) >= 2:
                    self._clear_and_type(driver, dialog_inps[0], title)
                    human_delay(0.5, 0.8, action="title_type")
                    self._clear_and_type(driver, dialog_inps[1], company)
                    human_delay(0.8, 1.2, action="company_type")
                    if self._click_save(driver):
                        added += 1
                        existing.add(self._norm(f"{title} at {company}"))
            except Exception as exc:
                result.errors.append(f"experience_add({title}): {exc}")
        if added:
            result.updated_fields.append(f"experience (+{added})")
        if skipped:
            result.skipped_fields.append(f"experience_existing ({skipped})")

    def _sync_education(self, driver: Any, base_url: str, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        edus = profile.get("education_history") or []
        if not edus:
            result.skipped_fields.append("education(empty_local)")
            return
        driver.get(f"{base_url}/details/education/")
        human_delay(2.0, 3.0, action="load_education")
        existing = self.extract_existing_labels(self._collect_aria_labels(driver), prefix="Edit education ")
        added = 0
        skipped = 0
        for edu in edus:
            school = str(edu.get("institution") or edu.get("school") or "").strip()
            if not school:
                continue
            if self.is_existing_item(school, existing):
                skipped += 1
                continue
            try:
                add_btns = [a for a in driver.find_elements(By.CSS_SELECTOR, "a[aria-label='Add education'], a[href*='education/new']") if a.is_displayed()]
                if not add_btns:
                    break
                human_click(driver, add_btns[0])
                human_delay(1.8, 2.5, action="open_education_modal")
                inps = [i for i in driver.find_elements(By.CSS_SELECTOR, "[role='dialog'] input[type='text']") if i.is_displayed()]
                if inps:
                    self._clear_and_type(driver, inps[0], school)
                    human_delay(0.8, 1.2, action="school_type")
                    if len(inps) > 1 and edu.get("degree"):
                        self._clear_and_type(driver, inps[1], str(edu["degree"]))
                    if self._click_save(driver):
                        added += 1
                        existing.add(self._norm(school))
            except Exception as exc:
                result.errors.append(f"education_add({school}): {exc}")
        if added:
            result.updated_fields.append(f"education (+{added})")
        if skipped:
            result.skipped_fields.append(f"education_existing ({skipped})")

    def _sync_skills(self, driver: Any, base_url: str, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        skills = profile.get("skills") or []
        if not skills:
            result.skipped_fields.append("skills(empty_local)")
            return
        driver.get(f"{base_url}/details/skills/")
        human_delay(2.0, 3.0, action="load_skills")
        existing = self.extract_existing_labels(self._collect_aria_labels(driver), prefix="Edit ", suffix=" skill")
        added = 0
        skipped = 0
        for skill in skills[:15]:
            if self.is_existing_item(skill, existing):
                skipped += 1
                continue
            try:
                driver.get(f"{base_url}/skills/edit/forms/new/")
                human_delay(1.8, 2.5, action="open_add_skill")
                s_inps = [
                    i for i in driver.find_elements(By.CSS_SELECTOR, "input[aria-label='Skill*'], input[placeholder*='Project Management' i]")
                    if i.is_displayed()
                ]
                if not s_inps:
                    break
                self._clear_and_type(driver, s_inps[0], skill)
                human_delay(1.0, 1.5, action="skill_typeahead")
                opts = [
                    o for o in driver.find_elements(By.CSS_SELECTOR, "[role='listbox'] [role='option'], .basic-typeahead__selectable")
                    if o.is_displayed()
                ]
                if opts:
                    human_click(driver, opts[0])
                    human_delay(0.3, 0.5, action="pick_skill_opt")
                if self._click_save(driver):
                    added += 1
                    existing.add(self._norm(skill))
            except Exception as exc:
                result.errors.append(f"skill_add({skill}): {exc}")
        if added:
            result.updated_fields.append(f"skills (+{added})")
        if skipped:
            result.skipped_fields.append(f"skills_existing ({skipped})")

    def _sync_projects(self, driver: Any, base_url: str, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        projects = profile.get("projects") or []
        if not projects:
            result.skipped_fields.append("projects(empty_local)")
            return
        driver.get(f"{base_url}/details/projects/")
        human_delay(2.0, 3.0, action="load_projects")
        existing = self.extract_existing_labels(self._collect_aria_labels(driver), prefix="Edit project ")
        added = 0
        skipped = 0
        for proj in projects[:5]:
            name = str(proj.get("name") or proj.get("title") or "").strip()
            if not name:
                continue
            if self.is_existing_item(name, existing):
                skipped += 1
                continue
            try:
                driver.get(f"{base_url}/edit/forms/project/new/")
                human_delay(1.8, 2.5, action="open_add_project")
                name_inps = [i for i in driver.find_elements(By.CSS_SELECTOR, "[role='dialog'] input[type='text'], main input[type='text']") if i.is_displayed()]
                desc_tas = [t for t in driver.find_elements(By.CSS_SELECTOR, "textarea[aria-label*='Description' i], textarea") if t.is_displayed()]
                if not name_inps:
                    break
                self._clear_and_type(driver, name_inps[0], name)
                desc = str(proj.get("description") or "").strip()
                if desc and desc_tas:
                    self._clear_and_type(driver, desc_tas[0], desc[:2000])
                if self._click_save(driver):
                    added += 1
                    existing.add(self._norm(name))
            except Exception as exc:
                result.errors.append(f"project_add({name}): {exc}")
        if added:
            result.updated_fields.append(f"projects (+{added})")
        if skipped:
            result.skipped_fields.append(f"projects_existing ({skipped})")

    def sync_profile(self) -> ProfileSyncResult:
        """Execute full idempotent LinkedIn profile audit and synchronization."""
        result = ProfileSyncResult()
        if not self.browser or not getattr(self.browser, "driver", None):
            self.browser.start()
        driver = self.browser.driver
        if "linkedin.com" not in (driver.current_url or "").lower():
            driver.get("https://www.linkedin.com/feed/")
            human_delay(2.0, 3.0, action="linkedin_feed_check")
        if not self.browser.is_logged_in() and not self.browser.ensure_authenticated():
            result.errors.append("authentication_failed")
            return result

        profile = self._load_jobpilot_profile()
        try:
            base_url = self._resolve_profile_base_url(driver)
            if not base_url:
                result.errors.append("profile_url_resolution_failed")
                return result

            self._sync_intro_headline(driver, base_url, profile, result)
            self._sync_about(driver, base_url, profile, result)
            self._sync_experience(driver, base_url, profile, result)
            self._sync_education(driver, base_url, profile, result)
            self._sync_skills(driver, base_url, profile, result)
            self._sync_projects(driver, base_url, profile, result)

            driver.get(f"{base_url}/")
            human_delay(1.8, 2.5, action="verify_profile")
            result.verified = "/in/" in (driver.current_url or "").lower()
            print_lg(f"[LinkedInProfileSync] Completed: updated={result.updated_fields}, skipped={result.skipped_fields}")
        except Exception as exc:
            result.errors.append(f"profile_sync_exception: {exc}")
            print_lg(f"[LinkedInProfileSync] Error: {exc}")
        return result
