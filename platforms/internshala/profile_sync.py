"""Profile synchronization and validation for Internshala (/student/resume)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.internshala.selectors import (
    ADDITIONAL_ADD_TRIGGER_SELECTORS,
    CAREER_OBJECTIVE_EDIT_SELECTORS,
    JOB_ADD_TRIGGER_SELECTORS,
    MODAL_SAVE_SELECTORS,
    PROJECT_ADD_TRIGGER_SELECTORS,
    RESUME_URL,
    SKILL_ADD_TRIGGER_SELECTORS,
    SKILL_AUTOCOMPLETE_OPTION_SELECTORS,
    SKILL_INPUT_SELECTORS,
    SKILL_ITEM_SELECTORS,
    SKILL_MODAL_CLOSE_SELECTORS,
)


@dataclass
class ProfileSyncResult:
    """Structured result for Internshala profile sync and validation."""

    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    resume_uploaded: bool = False
    verified: bool = False


class InternshalaProfileSync:
    """Validates and updates Internshala student resume against active JobPilot profile and resume."""

    def __init__(self, browser: Any, auth: Any, user_id: int = 1):
        self.browser = browser
        self.auth = auth
        self.user_id = int(user_id or 1)

    @staticmethod
    def _extract_pdf_text(file_path: str) -> str:
        """Extract plain text from a PDF resume when available."""
        if not file_path or not os.path.isfile(file_path):
            return ""
        try:
            from pypdf import PdfReader

            reader = PdfReader(file_path)
            return "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception:
            return ""

    @staticmethod
    def _parse_projects_from_text(text: str) -> List[Dict[str, Any]]:
        """Extract structured project entries from experience descriptions or resume text."""
        projects: List[Dict[str, Any]] = []
        seen_titles: set[str] = set()
        if not text:
            return projects

        for raw_line in text.splitlines():
            line = raw_line.strip().lstrip("•-*").strip()
            if not line or len(line) < 12:
                continue
            # Pattern: "Project Name (2025 - 2026): Tech Stack: Description" or "Project Name (Apr 2026): ..."
            m = re.match(
                r"^([A-Za-z0-9 &/+._-]{4,75}?)\s*\(([^)]{3,30})\)\s*:\s*(.+)$",
                line,
            )
            if not m:
                continue
            title = m.group(1).strip()
            date_span = m.group(2).strip()
            desc = m.group(3).strip()
            t_key = title.lower()
            if t_key in seen_titles:
                continue
            seen_titles.add(t_key)

            parts = [p.strip() for p in re.split(r"\s*[-–]\s*", date_span, maxsplit=1)]
            start_date = parts[0] if parts else ""
            end_date = parts[1] if len(parts) > 1 else ""
            is_ongoing = "present" in end_date.lower() or "ongoing" in end_date.lower()
            projects.append(
                {
                    "title": title,
                    "start_date": start_date,
                    "end_date": "" if is_ongoing else end_date,
                    "is_ongoing": is_ongoing,
                    "description": desc[:950],
                    "link": "",
                }
            )
        return projects

    @staticmethod
    def _parse_achievements_from_text(text: str) -> List[str]:
        """Extract achievement/certification bullets from resume PDF text."""
        if not text:
            return []
        lines = [ln.strip() for ln in text.splitlines()]
        in_section = False
        items: List[str] = []
        for ln in lines:
            low = ln.lower()
            if re.match(r"^(achievements?|accomplishments?|certifications?|awards?)\b", low):
                in_section = True
                continue
            if in_section and re.match(r"^(education|skills|experience|projects|work experience|summary)\b", low):
                break
            if in_section and ln:
                clean = ln.lstrip("•-*").strip()
                if len(clean) >= 12 and clean not in items:
                    items.append(clean[:300])
        return items[:5]

    def _load_jobpilot_profile(self) -> Dict[str, Any]:
        """Load active user's profile, skills, work experiences, projects, education, and resume."""
        bio = ""
        active_uid = self.user_id
        skills: List[str] = []
        work_experiences: List[Dict[str, Any]] = []
        education_history: List[Dict[str, Any]] = []
        projects: List[Dict[str, Any]] = []
        achievements: List[str] = []

        try:
            from app.services.profile_service import ProfileService

            svc = ProfileService()
            user, personal, prof = svc.get_primary_user_profile()
            if user and getattr(user, "id", None):
                active_uid = int(user.id)
            if prof:
                bio = str(getattr(prof, "summary", "") or getattr(prof, "headline", "") or "").strip()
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
            if not bio and personal:
                bio = str(getattr(personal, "headline", "") or "").strip()
        except Exception as e:
            print_lg(f"[InternshalaProfileSync] ProfileService fallback: {e}")

        if not skills:
            try:
                from modules.config_loader import get_skills

                for s in get_skills(user_id=active_uid) or []:
                    val = str(s).strip()
                    if val and val.lower() not in {x.lower() for x in skills}:
                        skills.append(val)
            except Exception:
                pass

        if not bio:
            try:
                from modules.config_loader import get_personal

                personal_cfg = get_personal(user_id=active_uid) or {}
                bio = str(personal_cfg.get("summary") or personal_cfg.get("headline") or "").strip()
            except Exception:
                pass

        resume_path = ""
        pdf_text = ""
        try:
            from app.services.resume_service import ResumeService

            res = ResumeService().get_default_resume(user_id=active_uid)
            if res and getattr(res, "file_path", None) and os.path.isfile(res.file_path):
                resume_path = res.file_path
                pdf_text = self._extract_pdf_text(resume_path)
        except Exception:
            pass

        seen_proj: set[str] = set()
        for exp in work_experiences:
            for p in self._parse_projects_from_text(str(exp.get("description") or "")):
                if p["title"].lower() not in seen_proj:
                    seen_proj.add(p["title"].lower())
                    projects.append(p)
        for p in self._parse_projects_from_text(pdf_text):
            if p["title"].lower() not in seen_proj:
                seen_proj.add(p["title"].lower())
                projects.append(p)

        achievements = self._parse_achievements_from_text(pdf_text)

        return {
            "skills": skills,
            "bio": bio,
            "resume_path": resume_path,
            "work_experiences": work_experiences,
            "education_history": education_history,
            "projects": projects,
            "achievements": achievements,
        }

    @staticmethod
    def _find_visible(driver: Any, selectors: List[str]) -> Optional[Any]:
        """Return first displayed element matching any selector."""
        for sel in selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None

    @staticmethod
    def _read_existing_skills(driver: Any) -> List[str]:
        """Read currently listed skills on `/student/resume`."""
        existing: List[str] = []
        for sel in SKILL_ITEM_SELECTORS:
            for el in driver.find_elements(By.CSS_SELECTOR, sel):
                txt = (el.text or "").strip()
                if txt and txt.lower() not in {x.lower() for x in existing}:
                    existing.append(txt)
        return existing

    @staticmethod
    def _normalize_month_year(raw_date: str, default_month: str = "Jan") -> str:
        """Normalize date strings (e.g. '2026', 'Apr 2026', 'Oct 2024') to 'Mon YYYY'."""
        now = datetime.now()
        months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        txt = (raw_date or "").strip()
        m_full = re.search(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{4})\b", txt, re.I)
        if m_full:
            mon = m_full.group(1).capitalize()[:3]
            yr = min(int(m_full.group(2)), now.year)
            if yr == now.year and months.index(mon) + 1 > now.month:
                mon = months[now.month - 1]
            return f"{mon} {yr}"
        m_yr = re.search(r"\b(20\d{2}|19\d{2})\b", txt)
        if m_yr:
            yr = min(int(m_yr.group(1)), now.year)
            mon = default_month
            if yr == now.year and months.index(mon) + 1 > now.month:
                mon = months[now.month - 1]
            return f"{mon} {yr}"
        return f"{default_month} {now.year}"

    @classmethod
    def _set_datepicker_date(cls, driver: Any, modal: Any, field_id: str, raw_date: str, default_month: str = "Jan") -> bool:
        """Set a jQuery UI datepicker input inside an Internshala modal cleanly."""
        formatted = cls._normalize_month_year(raw_date, default_month=default_month)
        try:
            els = [e for e in modal.find_elements(By.ID, field_id) if e.is_displayed()]
            if not els:
                return False
            el = els[0]
            el.click()
            el.send_keys(Keys.CONTROL, "a")
            el.send_keys(Keys.BACKSPACE)
            human_type(el, formatted)
            driver.execute_script(
                """
                const el = arguments[0], val = arguments[1];
                el.value = val;
                if (window.jQuery && window.jQuery(el).datepicker) {
                    try { window.jQuery(el).datepicker('setDate', val); } catch (e) {}
                }
                el.dispatchEvent(new Event('input', {bubbles: true}));
                el.dispatchEvent(new Event('change', {bubbles: true}));
                el.dispatchEvent(new Event('blur', {bubbles: true}));
                """,
                el,
                formatted,
            )
            el.send_keys(Keys.ESCAPE)
            return True
        except Exception:
            return False

    @staticmethod
    def _wait_modal_closed(driver: Any, modal_id: str, timeout_s: float = 5.0) -> bool:
        """Verify modal actually closed after clicking Save (no silent validation failure)."""
        try:
            return bool(
                WebDriverWait(driver, timeout_s).until(
                    lambda d: not any(
                        m.is_displayed() for m in d.find_elements(By.ID, modal_id)
                    )
                )
            )
        except Exception:
            return False

    @staticmethod
    def _set_rich_or_textarea(driver: Any, modal: Any, textarea_id: str, text: str) -> None:
        """Populate either a visible rich-text editor inside modal or the backing textarea."""
        try:
            editors = [
                e for e in modal.find_elements(By.CSS_SELECTOR, "[contenteditable='true'], .ql-editor, .note-editable")
                if e.is_displayed()
            ]
            if editors:
                editors[0].click()
                editors[0].send_keys(Keys.CONTROL, "a")
                editors[0].send_keys(Keys.BACKSPACE)
                human_type(editors[0], text)
                return
        except Exception:
            pass
        driver.execute_script(
            """
            const el = document.getElementById(arguments[0]);
            if (el) {
                el.value = arguments[1];
                el.dispatchEvent(new Event('input', {bubbles: true}));
                el.dispatchEvent(new Event('change', {bubbles: true}));
            }
            """,
            textarea_id,
            text,
        )

    def _sync_missing_skills(self, driver: Any, target_skills: List[str], result: ProfileSyncResult) -> None:
        """Add missing JobPilot skills via Internshala's `#skill-form-modal` with explicit WebDriverWait."""
        if not target_skills:
            result.skipped_fields.append("skills (empty in JobPilot profile)")
            return

        existing_lower = {s.lower() for s in self._read_existing_skills(driver)}
        missing = [s for s in target_skills if s.lower() not in existing_lower][:10]
        if not missing:
            result.skipped_fields.append("skills (already synced)")
            return

        trigger = self._find_visible(driver, SKILL_ADD_TRIGGER_SELECTORS)
        if not trigger:
            result.skipped_fields.append("skills (add trigger not visible)")
            return

        added: List[str] = []
        try:
            for skill in missing:
                inp = self._find_visible(driver, SKILL_INPUT_SELECTORS)
                if not inp:
                    human_click(driver, trigger)
                    human_delay(0.8, 1.4, action="modal_open")
                    inp = self._find_visible(driver, SKILL_INPUT_SELECTORS)
                if not inp:
                    result.errors.append("skills_input_not_found")
                    break

                inp.click()
                inp.send_keys(Keys.CONTROL, "a")
                inp.send_keys(Keys.BACKSPACE)
                human_type(inp, skill)

                option_clicked = False
                try:
                    def _find_opt(d: Any) -> Optional[Any]:
                        for opt_sel in SKILL_AUTOCOMPLETE_OPTION_SELECTORS:
                            opts = [o for o in d.find_elements(By.CSS_SELECTOR, opt_sel) if o.is_displayed()]
                            if opts:
                                return opts[0]
                        return None

                    opt = WebDriverWait(driver, 4.5).until(_find_opt)
                    human_click(driver, opt)
                    option_clicked = True
                except Exception:
                    inp.send_keys(Keys.ENTER)

                human_delay(0.5, 0.9, action="skill_select")
                if option_clicked:
                    added.append(skill)

            if added:
                result.updated_fields.append(f"skills (+{len(added)}: {', '.join(added[:5])})")
            else:
                result.skipped_fields.append("skills (no new suggestions matched)")
        except Exception as e:
            result.errors.append(f"skills_sync_error: {e}")
        finally:
            close_btn = self._find_visible(driver, SKILL_MODAL_CLOSE_SELECTORS)
            if close_btn:
                try:
                    human_click(driver, close_btn)
                except Exception:
                    pass
            else:
                try:
                    driver.execute_script("if (window.jQuery) { window.jQuery('#skill-modal').modal('hide'); }")
                except Exception:
                    pass
            self._wait_modal_closed(driver, "skill-modal", timeout_s=3.0)

    @staticmethod
    def _truncate_cleanly(text: str, limit: int) -> str:
        """Truncate text to at most `limit` characters on a sentence or word boundary."""
        clean = " ".join((text or "").split()).strip()
        if limit <= 0 or len(clean) <= limit:
            return clean
        clipped = clean[:limit]
        last_period = clipped.rfind(".")
        if last_period >= int(limit * 0.6):
            return clipped[: last_period + 1].strip()
        last_space = clipped.rfind(" ")
        if last_space > 0:
            return clipped[:last_space].strip()
        return clipped.strip()

    @staticmethod
    def _detect_modal_char_limit(driver: Any, textarea: Any, default_limit: int = 300) -> int:
        """Detect character limit from textarea maxlength or modal counter (e.g. '221/300')."""
        try:
            max_attr = textarea.get_attribute("maxlength")
            if max_attr and str(max_attr).isdigit() and int(max_attr) > 0:
                return int(max_attr)
        except Exception:
            pass
        try:
            modal_els = [m for m in driver.find_elements(By.CSS_SELECTOR, ".modal.show") if m.is_displayed()]
            if modal_els:
                m = re.search(r"\b\d+\s*/\s*(\d+)\b", modal_els[0].text or "")
                if m and int(m.group(1)) > 0:
                    return int(m.group(1))
        except Exception:
            pass
        return default_limit

    def _sync_career_objective(self, driver: Any, bio: str, result: ProfileSyncResult) -> None:
        """Update Internshala career objective / summary if missing or outdated."""
        if not bio:
            result.skipped_fields.append("career_objective (empty in JobPilot profile)")
            return

        edit_btn = self._find_visible(driver, CAREER_OBJECTIVE_EDIT_SELECTORS)
        if not edit_btn:
            result.skipped_fields.append("career_objective (edit button not found)")
            return

        try:
            human_click(driver, edit_btn)
            human_delay(1.0, 1.8, action="modal_open")
            textareas = [
                t for t in driver.find_elements(By.CSS_SELECTOR, ".modal.show textarea, textarea#career_objective, textarea#experience_description")
                if t.is_displayed()
            ]
            if not textareas:
                result.skipped_fields.append("career_objective (textarea not visible)")
                return

            ta = textareas[0]
            current = (ta.get_attribute("value") or ta.text or "").strip()
            char_limit = min(300, self._detect_modal_char_limit(driver, ta, default_limit=300))
            target_text = self._truncate_cleanly(bio, char_limit)
            if current and current.lower() == target_text.lower():
                result.skipped_fields.append("career_objective (already matches)")
                close_btns = [c for c in driver.find_elements(By.CSS_SELECTOR, ".modal.show button.close") if c.is_displayed()]
                if close_btns:
                    human_click(driver, close_btns[0])
                return

            ta.click()
            ta.send_keys(Keys.CONTROL, "a")
            ta.send_keys(Keys.BACKSPACE)
            human_type(ta, target_text)
            for save_sel in MODAL_SAVE_SELECTORS:
                btns = [b for b in driver.find_elements(By.CSS_SELECTOR, save_sel) if b.is_displayed()]
                if btns:
                    human_click(driver, btns[0])
                    human_delay(1.2, 2.0, action="save_bio")
                    result.updated_fields.append("career_objective")
                    return
        except Exception as e:
            result.errors.append(f"career_objective_error: {e}")

    def _sync_work_experiences(self, driver: Any, experiences: List[Dict[str, Any]], result: ProfileSyncResult) -> None:
        """Add missing work experiences from JobPilot profile onto Internshala."""
        if not experiences:
            result.skipped_fields.append("experiences (none in JobPilot profile)")
            return

        existing_text = " ".join(
            (el.text or "").lower()
            for el in driver.find_elements(By.CSS_SELECTOR, ".experiences_details_row, .prefilled-experiences-details-row, [id*='experience']")
        )
        added: List[str] = []

        for exp in experiences[:3]:
            title = str(exp.get("title") or "").strip()
            company = str(exp.get("company") or "").strip()
            if not title or not company:
                continue
            if title.lower() in existing_text and company.lower() in existing_text:
                continue

            trigger = self._find_visible(driver, JOB_ADD_TRIGGER_SELECTORS)
            if not trigger:
                break
            try:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", trigger)
                human_click(driver, trigger)
                human_delay(1.0, 1.6, action="modal_open")
                modal = self._find_visible(driver, ["#internship-job-modal", ".modal.show"])
                if not modal:
                    continue

                for fid, val in (
                    ("experience_designation", title),
                    ("experience_profile", title),
                    ("experience_organization", company),
                    ("experience_location", str(exp.get("location") or "India").strip()),
                ):
                    els = [e for e in modal.find_elements(By.ID, fid) if e.is_displayed()]
                    if els and val:
                        els[0].clear()
                        human_type(els[0], val)

                if exp.get("is_current"):
                    cb = [e for e in modal.find_elements(By.ID, "experience_on_going") if e.is_displayed()]
                    if cb and not cb[0].is_selected():
                        human_click(driver, cb[0])

                start_raw = str(exp.get("start_date") or f"{exp.get('start_month', '')} {exp.get('start_year', '')}").strip()
                self._set_datepicker_date(driver, modal, "experience_start_date", start_raw, default_month="Jan")
                if not exp.get("is_current"):
                    end_raw = str(exp.get("end_date") or f"{exp.get('end_month', '')} {exp.get('end_year', '')}").strip()
                    self._set_datepicker_date(driver, modal, "experience_end_date", end_raw or start_raw, default_month="Dec")

                desc = self._truncate_cleanly(str(exp.get("description") or ""), 950)
                if desc:
                    self._set_rich_or_textarea(driver, modal, "experience_description", desc)

                sub = [e for e in modal.find_elements(By.ID, "internship-job-submit") if e.is_displayed()]
                if sub:
                    human_click(driver, sub[0])
                    if self._wait_modal_closed(driver, "internship-job-modal"):
                        added.append(f"{title} @ {company}")
                    else:
                        result.errors.append(f"experience_validation_failed ({title})")
            except Exception as e:
                result.errors.append(f"experience_sync_error ({title}): {e}")

        if added:
            result.updated_fields.append(f"experiences (+{len(added)}: {', '.join(added)})")
        else:
            result.skipped_fields.append("experiences (already synced)")

    def _sync_projects(self, driver: Any, projects: List[Dict[str, Any]], result: ProfileSyncResult) -> None:
        """Add missing technical/academic projects extracted from profile & resume onto Internshala."""
        if not projects:
            result.skipped_fields.append("projects (none extracted)")
            return

        existing_text = " ".join(
            (el.text or "").lower()
            for el in driver.find_elements(By.CSS_SELECTOR, ".other_experiences_details_row, .prefilled-other-experiences-details-row")
        )
        added: List[str] = []

        for proj in projects[:4]:
            title = str(proj.get("title") or "").strip()
            if not title or title.lower() in existing_text:
                continue

            trigger = self._find_visible(driver, PROJECT_ADD_TRIGGER_SELECTORS)
            if not trigger:
                break
            try:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", trigger)
                human_click(driver, trigger)
                human_delay(1.0, 1.6, action="modal_open")
                modal = self._find_visible(driver, ["#project-modal", ".modal.show"])
                if not modal:
                    continue

                title_els = [e for e in modal.find_elements(By.ID, "other_experiences_title") if e.is_displayed()]
                if not title_els:
                    continue
                title_els[0].clear()
                human_type(title_els[0], title)

                if proj.get("is_ongoing"):
                    cb = [e for e in modal.find_elements(By.ID, "other_experiences_project_is_on_going") if e.is_displayed()]
                    if cb and not cb[0].is_selected():
                        human_click(driver, cb[0])

                start_raw = str(proj.get("start_date") or "").strip()
                self._set_datepicker_date(driver, modal, "other_experiences_project_start_date", start_raw, default_month="Jan")
                if not proj.get("is_ongoing"):
                    end_raw = str(proj.get("end_date") or start_raw).strip()
                    self._set_datepicker_date(driver, modal, "other_experiences_project_end_date", end_raw, default_month="Jun")

                desc = self._truncate_cleanly(str(proj.get("description") or title), 950)
                self._set_rich_or_textarea(driver, modal, "other_experiences_project_description", desc)

                if proj.get("link"):
                    lnk = [e for e in modal.find_elements(By.ID, "other_experiences_project_link") if e.is_displayed()]
                    if lnk:
                        lnk[0].clear()
                        human_type(lnk[0], str(proj["link"]))

                sub = [e for e in modal.find_elements(By.ID, "project-submit") if e.is_displayed()]
                if sub:
                    human_click(driver, sub[0])
                    if self._wait_modal_closed(driver, "project-modal"):
                        added.append(title)
                    else:
                        result.errors.append(f"project_validation_failed ({title})")
            except Exception as e:
                result.errors.append(f"project_sync_error ({title}): {e}")
            finally:
                close_btn = self._find_visible(driver, ["#projects-close"])
                if close_btn:
                    try:
                        close_btn.click()
                    except Exception:
                        pass

        if added:
            result.updated_fields.append(f"projects (+{len(added)}: {', '.join(added[:3])})")
        else:
            result.skipped_fields.append("projects (already synced)")

    def _sync_accomplishments(self, driver: Any, achievements: List[str], result: ProfileSyncResult) -> None:
        """Add missing achievements/accomplishments from resume PDF via `#additional-form-modal`."""
        if not achievements:
            return

        existing_text = " ".join(
            (el.text or "").lower()
            for el in driver.find_elements(By.CSS_SELECTOR, "#prefilled-additional-details-details-table")
        )
        added = 0
        for item in achievements[:3]:
            if item[:40].lower() in existing_text:
                continue
            trigger = self._find_visible(driver, ADDITIONAL_ADD_TRIGGER_SELECTORS)
            if not trigger:
                break
            try:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", trigger)
                human_click(driver, trigger)
                human_delay(0.9, 1.4, action="modal_open")
                ta = self._find_visible(driver, ["#additional_detail_description"])
                if not ta:
                    break
                ta.clear()
                human_type(ta, self._truncate_cleanly(item, 300))
                sub = self._find_visible(driver, ["#additional-detail-submit"])
                if sub:
                    human_click(driver, sub[0])
                    human_delay(1.2, 1.8, action="save_accomplishment")
                    added += 1
            except Exception:
                break

        if added:
            result.updated_fields.append(f"accomplishments (+{added})")

    def sync_profile(self) -> ProfileSyncResult:
        """Execute full Internshala profile audit and synchronization."""
        result = ProfileSyncResult()
        if not self.auth.ensure_logged_in():
            result.errors.append("authentication_failed")
            return result

        driver = self.browser.start()
        profile = self._load_jobpilot_profile()

        try:
            driver.get(RESUME_URL)
            human_delay(2.0, 3.0, action="page_load")

            existing_skills = self._read_existing_skills(driver)
            print_lg(
                f"[InternshalaProfileSync] Loaded /student/resume "
                f"(skills={len(existing_skills)}, extracted_projects={len(profile.get('projects', []))})."
            )

            self._sync_missing_skills(driver, profile.get("skills", []), result)
            self._sync_career_objective(driver, profile.get("bio", ""), result)
            self._sync_work_experiences(driver, profile.get("work_experiences", []), result)
            self._sync_projects(driver, profile.get("projects", []), result)
            self._sync_accomplishments(driver, profile.get("achievements", []), result)

            exp_count = len(driver.find_elements(By.CSS_SELECTOR, "#edit-experience, .experiences_edit"))
            proj_count = len(driver.find_elements(By.CSS_SELECTOR, "#edit-project, .other_experiences_edit"))
            edu_count = len(driver.find_elements(By.CSS_SELECTOR, "#edit-education"))
            print_lg(
                f"[InternshalaProfileSync] Resume sections verified: skills={len(existing_skills)}, "
                f"experiences={exp_count}, projects={proj_count}, educations={edu_count}"
            )
            result.verified = True
        except Exception as e:
            result.errors.append(f"profile_sync_exception: {e}")
            print_lg(f"[InternshalaProfileSync] Error: {e}")

        return result
