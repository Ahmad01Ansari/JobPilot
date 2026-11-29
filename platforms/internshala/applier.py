"""Easy Apply, external redirect, and AI screening applier for Internshala."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

from app.services.security.url_validator import URLClassification, URLSecurityValidator
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from modules.tracker import ApplicationTracker
from platforms.internshala.parser import InternshalaJobParser
from platforms.jd_matcher import evaluate_profile_jd_match
from platforms.internshala.selectors import (
    APPLY_BUTTON_SELECTORS,
    EXTERNAL_APPLY_BUTTON_SELECTORS,
    MODAL_CLOSE_SELECTORS,
    PROCEED_TO_APPLICATION_SELECTORS,
    SUBMIT_BUTTON_SELECTORS,
)


class InternshalaApplier:
    """Handles Internshala job detail evaluation, Easy Apply submission, and external capture."""

    def __init__(
        self,
        browser: Any,
        tracker: Optional[ApplicationTracker] = None,
        automation_bridge: Optional[Any] = None,
        apply_mode: str = "easy_apply_only",
        pause_before_submit: bool = False,
        user_id: int = 1,
    ):
        self.browser = browser
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.automation_bridge = automation_bridge
        self.apply_mode = (apply_mode or "easy_apply_only").strip().lower()
        self.pause_before_submit = bool(pause_before_submit)
        self.user_id = int(user_id or 1)
        self._profile_cache: Optional[Dict[str, Any]] = None

    def _get_profile(self) -> Dict[str, Any]:
        """Load candidate profile once per applier session."""
        if self._profile_cache is not None:
            return self._profile_cache
        profile: Dict[str, Any] = {}
        try:
            from app.services.profile_service import ProfileService
            from modules.config_loader import get_personal, get_skills

            user, personal, prof = ProfileService().get_primary_user_profile()
            uid = int(user.id) if user and getattr(user, "id", None) else self.user_id
            personal_cfg = get_personal(user_id=uid) or {}
            skills: List[str] = []
            if prof:
                for attr in ("skills", "primary_skills", "secondary_skills"):
                    raw = getattr(prof, attr, None) or []
                    if isinstance(raw, list):
                        for s in raw:
                            val = str(s.get("name", s) if isinstance(s, dict) else s).strip()
                            if val and val.lower() not in {x.lower() for x in skills}:
                                skills.append(val)
            if not skills:
                skills = get_skills(user_id=uid) or []
            profile = {
                "skills": skills,
                "city": getattr(personal, "current_city", "") or personal_cfg.get("current_city", ""),
                "years_of_experience": getattr(prof, "years_of_experience", "") or personal_cfg.get("years_of_experience", ""),
                "expected_salary": getattr(prof, "desired_salary", "") or "",
            }
        except Exception:
            pass
        self._profile_cache = profile
        return profile

    def _generate_answer(self, question: str, job: Dict[str, Any], max_len: Optional[int] = None) -> str:
        """Generate a concise, truthful answer for an Internshala screening or cover-letter prompt."""
        profile = self._get_profile()
        q_lower = (question or "").lower()
        title = job.get("title", "this role")
        company = job.get("company", "your company")

        # Real-time AI generation for open-ended questions (never reuse stale cached company answers)
        try:
            from modules.ai.universal_qna_service import UniversalQnAService

            qna = UniversalQnAService(user_id=self.user_id)
            ans = qna.answer_question(
                question=question,
                job_context={
                    "title": title,
                    "company": company,
                    "description": job.get("description", ""),
                    "platform": "internshala",
                },
                max_length=max_len or 1500,
            )
            if ans and str(ans).strip():
                text = str(ans).strip()
                return text[:max_len].strip() if max_len and len(text) > max_len else text
        except Exception:
            pass

        if "relocate" in q_lower or "available" in q_lower or "immediate" in q_lower:
            text = "Yes, I am available immediately and open to the role requirements."
        elif "salary" in q_lower or "ctc" in q_lower or "stipend" in q_lower:
            text = str(profile.get("expected_salary") or "As per company standards")
        elif "experience" in q_lower or "years" in q_lower:
            text = str(profile.get("years_of_experience") or "2 years of hands-on automation and Python development experience.")
        elif "location" in q_lower or "city" in q_lower:
            text = str(profile.get("city") or profile.get("location") or "Ghaziabad, Uttar Pradesh")
        else:
            skills_list = [
                str(s.get("name", s) if isinstance(s, dict) else s)
                for s in (profile.get("skills") or [])[:5]
            ]
            skills_str = ", ".join(skills_list) if skills_list else "Python, RPA, Automation Anywhere, and API integration"
            text = (
                f"I am excited to apply for the {title} position at {company}. "
                f"With hands-on experience in {skills_str}, I can build reliable workflows and contribute immediately."
            )

        if max_len and len(text) > max_len:
            text = text[:max_len].rsplit(" ", 1)[0].strip() or text[:max_len]
        return text

    def evaluate_job_match(self, job: Dict[str, Any]) -> tuple[bool, str]:
        """Validate job description and required skills against the candidate's profile."""
        profile = self._get_profile()
        return evaluate_profile_jd_match(
            title=str(job.get("title") or ""),
            description=str(job.get("description") or ""),
            job_skills=job.get("skills"),
            user_id=self.user_id,
            candidate_skills=profile.get("skills") if self._profile_cache is not None else None,
        )

    @staticmethod
    def _is_already_applied(driver: Any) -> bool:
        """Return True if the job detail page shows an already-applied indicator."""
        try:
            for el in driver.find_elements(By.CSS_SELECTOR, "button.applied, .already_applied, .applied_btn, button[disabled]"):
                txt = (el.text or "").strip().lower()
                if "applied" in txt:
                    return True
        except Exception:
            pass
        return False

    @staticmethod
    def _find_visible(driver: Any, selectors: List[str]) -> Optional[Any]:
        """Return the first visible element matching any CSS selector."""
        for sel in selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None

    def _fill_application_modal(self, driver: Any, job: Dict[str, Any]) -> bool:
        """Fill availability, radio questions, and text prompts inside Internshala's apply modal."""
        # 1. Availability radio (#radio1 = Yes, available immediately)
        try:
            avail_radios = [
                r for r in driver.find_elements(By.CSS_SELECTOR, "input[name='confirm_availability']")
                if r.is_displayed() or r.get_attribute("id") == "radio1"
            ]
            if avail_radios:
                target = next((r for r in avail_radios if r.get_attribute("id") == "radio1"), avail_radios[0])
                if not target.is_selected():
                    human_click(driver, target)
                    human_delay(0.3, 0.6, action="radio_select")
        except Exception:
            pass

        # 2. Custom Yes/No radio groups
        try:
            seen_groups: set[str] = set()
            for r in driver.find_elements(By.CSS_SELECTOR, "input[type='radio'][name^='custom_question_radio_']"):
                name = r.get_attribute("name") or ""
                if not name or name in seen_groups:
                    continue
                seen_groups.add(name)
                group = driver.find_elements(By.CSS_SELECTOR, f"input[type='radio'][name='{name}']")
                if any(g.is_selected() for g in group):
                    continue
                yes_opt = next((g for g in group if "yes" in (g.get_attribute("id") or "").lower()), group[0])
                human_click(driver, yes_opt)
                human_delay(0.25, 0.5, action="radio_select")
        except Exception:
            pass

        # 3. Textareas and text inputs (cover letter / custom assessment questions)
        try:
            fields = driver.find_elements(
                By.CSS_SELECTOR,
                ".modal.show textarea, .modal.show input[type='text'], #application_form textarea, #apply_form textarea, .ql-editor",
            )
            for idx, field_el in enumerate(fields):
                if not field_el.is_displayed():
                    continue
                is_editor = "ql-editor" in (field_el.get_attribute("class") or "")
                existing = (field_el.text if is_editor else (field_el.get_attribute("value") or "")).strip()
                if existing:
                    continue

                max_attr = field_el.get_attribute("maxlength")
                max_len = int(max_attr) if max_attr and max_attr.isdigit() else None
                fid = field_el.get_attribute("id") or ""
                label = driver.execute_script(
                    """
                    const el = arguments[0];
                    const lbl = el.id ? document.querySelector('label[for="' + el.id + '"]') : null;
                    if (lbl && lbl.innerText) return lbl.innerText.trim();
                    const grp = el.closest('.form-group, .assessment_question, .question_container, .cover_letter_container');
                    return grp ? grp.innerText.trim() : '';
                    """,
                    field_el,
                ) or f"Question {idx + 1}"

                answer = self._generate_answer(label, job, max_len=max_len)
                field_el.click()
                if is_editor:
                    human_type(field_el, answer)
                else:
                    field_el.send_keys(Keys.CONTROL, "a")
                    field_el.send_keys(Keys.BACKSPACE)
                    human_type(field_el, answer)
                human_delay(0.3, 0.6, action="type_answer")
        except Exception as e:
            print_lg(f"[InternshalaApplier] Error filling modal inputs: {e}")
            return False

        # 4. Check for unfilled required fields
        try:
            empty_required = driver.execute_script(
                """
                const reqs = [...document.querySelectorAll('.modal.show [required], #application_form [required]')];
                return reqs.filter(e => e.offsetParent !== null && !String(e.value || '').trim()).length;
                """
            )
            if empty_required:
                print_lg(f"[InternshalaApplier] {empty_required} required field(s) remain empty.")
                return False
        except Exception:
            pass

        return True

    def _confirm_submission(self, driver: Any) -> bool:
        """Verify green submission toast or modal closure and dismiss 'Recommended jobs' popup."""
        confirmed = False
        try:
            def _is_confirmed(d: Any) -> bool:
                src = (d.page_source or "").lower()
                if any(
                    phrase in src
                    for phrase in (
                        "application submitted successfully",
                        "your application has been submitted",
                        "application submitted",
                        "successfully applied",
                        "already applied",
                    )
                ):
                    return True
                submits = [s for s in d.find_elements(By.CSS_SELECTOR, "input#submit, button#submit") if s.is_displayed()]
                modals = [m for m in d.find_elements(By.CSS_SELECTOR, ".modal.show") if m.is_displayed()]
                return not submits and not modals

            confirmed = bool(WebDriverWait(driver, 10).until(_is_confirmed))
        except Exception:
            confirmed = False

        if confirmed:
            self._dismiss_recommended_jobs_popup(driver)
        return confirmed

    @staticmethod
    def _dismiss_recommended_jobs_popup(driver: Any) -> None:
        """Skip or close Internshala's post-submit 'Recommended jobs for you' modal."""
        try:
            human_delay(0.8, 1.4, action="recommended_popup_check")
            if "recommended jobs for you" not in (driver.page_source or "").lower():
                return
            for el in driver.find_elements(By.CSS_SELECTOR, "button, a"):
                txt = (el.text or "").strip().lower()
                if el.is_displayed() and txt in ("skip", "close"):
                    human_click(driver, el)
                    human_delay(0.5, 0.9, action="skip_recommended")
                    return
            for close_btn in driver.find_elements(By.CSS_SELECTOR, ".modal.show button.close, .modal.show [aria-label='Close']"):
                if close_btn.is_displayed():
                    human_click(driver, close_btn)
                    return
        except Exception:
            pass

    @staticmethod
    def _find_button_by_text(driver: Any, target_text: str) -> Optional[Any]:
        """Return first visible button or link matching exact/substring text."""
        t_low = target_text.strip().lower()
        for el in driver.find_elements(By.CSS_SELECTOR, "button, a.btn, a"):
            try:
                if el.is_displayed() and t_low in (el.text or "").strip().lower():
                    return el
            except Exception:
                continue
        return None

    def _handle_resume_intermediate(
        self,
        driver: Any,
        url: str,
        job_id: str,
        title: str,
        company: str,
        enriched: Dict[str, Any],
        new_handle: Optional[str],
    ) -> Optional[str]:
        """Handle `/student/resume?detail_source=resume_intermediate` after clicking Apply now."""
        if "detail_source=resume_intermediate" not in (driver.current_url or "").lower():
            return None

        proceed_inter = self._find_button_by_text(driver, "Proceed to application")
        if not proceed_inter:
            return None

        pre_handles = list(driver.window_handles)
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", proceed_inter)
        human_click(driver, proceed_inter)
        human_delay(1.5, 2.5, action="resume_intermediate_proceed")

        if "redirected to another website" in (driver.page_source or "").lower():
            if self.apply_mode == "easy_apply_only":
                back_btn = self._find_button_by_text(driver, "Back to search")
                if back_btn:
                    human_click(driver, back_btn)
                return "SKIPPED"
            ext_proceed = self._find_button_by_text(driver, "Proceed to application")
            ext_url = ""
            if ext_proceed:
                human_click(driver, ext_proceed)
                human_delay(1.8, 2.8, action="external_redirect_open")
                opened = [h for h in driver.window_handles if h not in pre_handles]
                if opened:
                    driver.switch_to.window(opened[-1])
                    ext_url = driver.current_url or ""
                    driver.close()
                    if new_handle and new_handle in driver.window_handles:
                        driver.switch_to.window(new_handle)
            ext_url = ext_url or url
            self.tracker.record_application(
                job_id=job_id,
                title=title,
                company=company,
                platform="internshala",
                status="EXTERNAL",
                url=ext_url,
                location=enriched.get("location", ""),
            )
            return "EXTERNAL"

        return None

    def apply_to_job(self, job: Dict[str, Any]) -> str:
        """Apply to a single Internshala job in an isolated tab and record status."""
        url = str(job.get("url") or "").strip()
        title = str(job.get("title") or "Unknown Role")
        company = str(job.get("company") or "Unknown Company")
        job_id = str(job.get("job_id") or "")

        cls_res, reason = URLSecurityValidator.classify_url(url)
        if cls_res == URLClassification.BLOCKED:
            print_lg(f"[InternshalaApplier] Blocked unsafe URL for '{title}': {reason}")
            return "FAILED"

        driver = self.browser.start()
        main_handle = driver.current_window_handle
        new_handle: Optional[str] = None

        try:
            driver.switch_to.new_window("tab")
            new_handle = driver.current_window_handle
            driver.get(url)
            human_delay(2.0, 3.0, action="page_load")

            enriched = InternshalaJobParser.parse_detail(driver, job)

            if self._is_already_applied(driver):
                print_lg(f"[InternshalaApplier] Already applied to '{title}' @ '{company}'.")
                return "SKIPPED"

            is_match, match_reason = self.evaluate_job_match(enriched)
            if not is_match:
                print_lg(f"[InternshalaApplier] Skipping '{title}' @ '{company}': {match_reason}.")
                return "SKIPPED"
            print_lg(f"[InternshalaApplier] Qualified '{title}' @ '{company}': {match_reason}.")

            # Check external apply link first
            ext_btn = self._find_visible(driver, EXTERNAL_APPLY_BUTTON_SELECTORS)
            if ext_btn is not None:
                ext_href = (ext_btn.get_attribute("href") or "").strip()
                if ext_href and "internshala.com" not in urlparse(ext_href).netloc.lower():
                    if self.apply_mode == "easy_apply_only":
                        return "SKIPPED"
                    self.tracker.record_application(
                        job_id=job_id,
                        title=title,
                        company=company,
                        platform="internshala",
                        status="EXTERNAL",
                        url=ext_href,
                        location=enriched.get("location", ""),
                    )
                    return "EXTERNAL"

            apply_btn = self._find_visible(driver, APPLY_BUTTON_SELECTORS)
            if apply_btn is None:
                print_lg(f"[InternshalaApplier] Apply button not found for '{title}' @ '{company}'.")
                return "MANUAL_REQUIRED"

            human_click(driver, apply_btn)
            human_delay(1.5, 2.5, action="open_apply_modal")

            # Clicking Apply now may route via /student/resume?detail_source=resume_intermediate
            inter_status = self._handle_resume_intermediate(
                driver, url, job_id, title, company, enriched, new_handle
            )
            if inter_status is not None:
                return inter_status

            # Check if clicking Apply redirected externally
            cur_host = urlparse(driver.current_url or "").netloc.lower()
            if cur_host and "internshala.com" not in cur_host:
                if self.apply_mode == "easy_apply_only":
                    return "SKIPPED"
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="internshala",
                    status="EXTERNAL",
                    url=driver.current_url,
                    location=enriched.get("location", ""),
                )
                return "EXTERNAL"

            # Optional intermediate "Proceed to application" button
            proceed_btn = self._find_visible(driver, PROCEED_TO_APPLICATION_SELECTORS)
            if proceed_btn is not None:
                human_click(driver, proceed_btn)
                human_delay(1.2, 2.0, action="proceed_to_application")

            if not self._fill_application_modal(driver, enriched):
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="internshala",
                    status="MANUAL_REQUIRED",
                    url=url,
                    location=enriched.get("location", ""),
                )
                return "MANUAL_REQUIRED"

            submit_btn = self._find_visible(driver, SUBMIT_BUTTON_SELECTORS)
            if submit_btn is None:
                print_lg(f"[InternshalaApplier] Final submit button not found for '{title}' @ '{company}'; marking MANUAL_REQUIRED.")
                return "MANUAL_REQUIRED"

            if self.pause_before_submit and self.automation_bridge is not None:
                try:
                    self.automation_bridge.request_intervention(
                        title="Confirm Internshala Application",
                        message=f"Review and confirm submission for {title} at {company}.",
                        platform="internshala",
                    )
                except Exception:
                    pass

            human_click(driver, submit_btn)
            human_delay(1.5, 2.5, action="submit_application")

            if self._confirm_submission(driver):
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="internshala",
                    status="SUBMITTED",
                    url=url,
                    location=enriched.get("location", ""),
                )
                print_lg(f"[InternshalaApplier] Submitted application for '{title}' @ '{company}'.")
                return "SUBMITTED"

            print_lg(f"[InternshalaApplier] Submission confirmation not observed for '{title}' @ '{company}'.")
            return "MANUAL_REQUIRED"
        except Exception as e:
            print_lg(f"[InternshalaApplier] Error applying to '{title}': {e}")
            return "FAILED"
        finally:
            try:
                close_btn = self._find_visible(driver, MODAL_CLOSE_SELECTORS)
                if close_btn is not None:
                    close_btn.click()
            except Exception:
                pass
            try:
                if new_handle and new_handle in driver.window_handles and new_handle != main_handle:
                    driver.close()
                if main_handle in driver.window_handles:
                    driver.switch_to.window(main_handle)
            except Exception:
                pass
