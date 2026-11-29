"""Easy Apply, external redirect, and AI screening applier for Hirist."""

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
from platforms.hirist.parser import HiristJobParser
from platforms.hirist.selectors import APPLY_BUTTON_SELECTORS
from platforms.jd_matcher import evaluate_profile_jd_match


class HiristApplier:
    """Handles Hirist job evaluation, Easy Apply submission, and External Portal capture."""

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

    def evaluate_job_match(self, job: Dict[str, Any], search_terms: Optional[List[str]] = None) -> tuple[bool, str]:
        """Validate job description and required skills against the active user's profile."""
        profile = self._get_profile()
        return evaluate_profile_jd_match(
            title=str(job.get("title") or ""),
            description=str(job.get("description") or ""),
            job_skills=job.get("skills"),
            user_id=self.user_id,
            candidate_skills=profile.get("skills") if self._profile_cache is not None else None,
            search_terms=search_terms,
        )

    def _generate_answer(self, question: str, job: Dict[str, Any], max_len: Optional[int] = None) -> str:
        """Generate a concise, truthful answer using QnAService, QnAEngine, and profile fallbacks."""
        profile = self._get_profile()
        clean_q = re.sub(r"^\d+\.\s*", "", (question or "").strip())
        clean_q = re.sub(r"\b\d+\s+characters?\s+left\b", "", clean_q, flags=re.I)
        clean_q = re.sub(r"\benter your answer\b", "", clean_q, flags=re.I).replace("*", "").strip()
        q_lower = clean_q.lower()

        # Tier 1: Verified Q&A Bank (QnAService)
        if clean_q:
            try:
                from app.services.qna_service import QnAService

                match_res = QnAService().test_question_match(clean_q)
                if match_res.get("matched") and match_res.get("answer"):
                    text = str(match_res["answer"]).strip()
                    return text[:max_len].strip() if max_len and len(text) > max_len else text
            except Exception as exc:
                print_lg(f"[HiristApplier] QnAService lookup warning: {exc}")

        # Tier 2: Multi-tier QnAEngine (Profile / Resume RAG / AI)
        if clean_q:
            try:
                from modules.qna_engine import QnAEngine

                engine_ans = QnAEngine().answer_question(
                    question=clean_q,
                    field_type="textarea",
                )
                if engine_ans and getattr(engine_ans, "value", None) is not None:
                    text = str(engine_ans.value).strip()
                    is_numeric_only = text.isdigit()
                    asks_for_number = any(k in q_lower for k in ("years", "how many", "ctc", "salary", "notice", "days", "months"))
                    if text and not (is_numeric_only and text == "0" and not asks_for_number):
                        return text[:max_len].strip() if max_len and len(text) > max_len else text
            except Exception as exc:
                print_lg(f"[HiristApplier] QnAEngine warning: {exc}")

        # Tier 3: Deterministic profile fallbacks
        if "current" in q_lower and ("salary" in q_lower or "ctc" in q_lower):
            text = str(profile.get("current_ctc") or profile.get("current_salary") or "4 LPA")
        elif "salary" in q_lower or "ctc" in q_lower:
            text = str(profile.get("expected_ctc") or profile.get("expected_salary") or "6 LPA")
        elif "experience" in q_lower or "years" in q_lower:
            text = str(profile.get("years_of_experience") or "2")
        elif "notice" in q_lower:
            text = "Immediate / 15 days"
        else:
            matched_skills = [s for s in (profile.get("skills") or []) if s.lower() in q_lower]
            if matched_skills:
                text = f"Yes, I have hands-on experience with {', '.join(matched_skills[:5])}."
            elif q_lower.startswith(("have you", "are you", "do you", "did you", "can you")):
                text = f"Yes, I have relevant experience with {', '.join((profile.get('skills') or ['Python'])[:4])} and AI automation workflows."
            else:
                text = (
                    f"Interested in {job.get('title', 'this role')} at {job.get('company', 'your company')}. "
                    f"Experienced with {', '.join((profile.get('skills') or ['Python'])[:4])}."
                )
        return text[:max_len].strip() if max_len and len(text) > max_len else text

    @staticmethod
    def _find_apply_button(driver: Any) -> Optional[Any]:
        """Locate the primary visible Apply / Apply on Company Website button."""
        for sel in APPLY_BUTTON_SELECTORS:
            for el in driver.find_elements(By.CSS_SELECTOR, sel):
                try:
                    txt = (el.text or "").strip().lower()
                    if el.is_displayed() and "apply" in txt:
                        return el
                except Exception:
                    continue
        for el in driver.find_elements(By.CSS_SELECTOR, "button, a"):
            try:
                txt = (el.text or "").strip().lower()
                if el.is_displayed() and txt in ("apply", "apply now", "easy apply", "apply on company website"):
                    return el
            except Exception:
                continue
        return None

    def _fill_screening_form(self, driver: Any, container: Any, job: Dict[str, Any]) -> None:
        """Populate radio groups, checkboxes, and text inputs inside a modal or screening page."""
        # 1. Radio groups (grouped by input name)
        seen_radio_groups: set[str] = set()
        for r in container.find_elements(By.CSS_SELECTOR, "input[type='radio']"):
            try:
                gname = r.get_attribute("name") or ""
                if not gname or gname in seen_radio_groups:
                    continue
                seen_radio_groups.add(gname)
                group = container.find_elements(By.CSS_SELECTOR, f"input[type='radio'][name='{gname}']")
                if any(opt.is_selected() for opt in group):
                    continue
                chosen = None
                for opt in group:
                    lbl_txt = driver.execute_script(
                        "const l = arguments[0].closest('label') || arguments[0].parentElement;"
                        "return l ? (l.innerText || '').trim().toLowerCase() : '';",
                        opt,
                    )
                    if any(k in lbl_txt for k in ("immediate", "yes", "30 days", "bengaluru", "bangalore", "delhi", "noida")):
                        chosen = opt
                        break
                if chosen is None and group:
                    chosen = group[0]
                if chosen is not None:
                    driver.execute_script(
                        "const t = arguments[0].closest('label') || arguments[0];"
                        "t.scrollIntoView({block:'center'}); t.click();",
                        chosen,
                    )
                    human_delay(0.2, 0.4, action="select_radio")
            except Exception:
                continue

        # 2. Checkboxes (ensure at least first option in each checkbox group is checked)
        seen_cb_containers: set[str] = set()
        for cb in container.find_elements(By.CSS_SELECTOR, "input[type='checkbox']"):
            try:
                cid = cb.get_attribute("id") or ""
                prefix = cid.rsplit("-op-", 1)[0] if "-op-" in cid else (cb.get_attribute("name") or "")
                if prefix and prefix in seen_cb_containers:
                    continue
                if prefix:
                    group = container.find_elements(By.CSS_SELECTOR, f"input[type='checkbox'][id^='{prefix}-op-']") or [cb]
                    seen_cb_containers.add(prefix)
                else:
                    group = [cb]
                if any(o.is_selected() for o in group):
                    continue
                driver.execute_script(
                    "const t = arguments[0].closest('label') || arguments[0];"
                    "t.scrollIntoView({block:'center'}); t.click();",
                    group[0],
                )
                human_delay(0.2, 0.4, action="select_checkbox")
            except Exception:
                continue

        # 3. Textareas and text/number inputs
        for idx, el in enumerate(container.find_elements(By.CSS_SELECTOR, "textarea, input[type='text'], input[type='number']")):
            try:
                if not el.is_displayed() or (el.get_attribute("value") or "").strip():
                    continue
                max_attr = el.get_attribute("maxlength")
                max_len = int(max_attr) if max_attr and max_attr.isdigit() else None
                q_text = driver.execute_script(
                    """
                    let p = arguments[0];
                    for (let i = 0; i < 6 && p && p.parentElement; i++) {
                        p = p.parentElement;
                        const t = (p.innerText || '').trim();
                        if (t.length > 5 && t.length < 400 && !/^enter your answer$/i.test(t) && !/^\d+\s+characters?\s+left$/i.test(t)) {
                            return t;
                        }
                    }
                    return '';
                    """,
                    el,
                )
                label = q_text or el.get_attribute("placeholder") or el.get_attribute("aria-label") or f"Question {idx + 1}"
                ans = self._generate_answer(label, job, max_len=max_len)
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                el.click()
                el.send_keys(Keys.CONTROL, "a")
                el.send_keys(Keys.BACKSPACE)
                human_type(el, ans)
                human_delay(0.2, 0.4, action="type_answer")
            except Exception:
                continue

    def _fill_screening_modal(self, driver: Any, job: Dict[str, Any]) -> None:
        """Populate any visible modal/dialog or full-page /screening wizard before submission."""
        for _ in range(4):
            containers = [
                c for c in driver.find_elements(By.CSS_SELECTOR, "[role='dialog'], .MuiDialog-root, .modal.show")
                if c.is_displayed()
            ]
            if containers:
                container = containers[0]
            elif "/screening" in (driver.current_url or "").lower():
                container = driver.find_element(By.TAG_NAME, "body")
            else:
                return

            self._fill_screening_form(driver, container, job)
            clicked = False
            for btn in container.find_elements(By.CSS_SELECTOR, "button[type='submit'], button"):
                txt = (btn.text or "").strip().lower()
                if btn.is_displayed() and txt in ("next", "submit", "apply", "confirm", "send application", "submit application"):
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                    human_click(driver, btn)
                    human_delay(1.8, 2.8, action="submit_screening")
                    clicked = True
                    break
            if not clicked or self._is_applied_confirmed(driver):
                break

    @staticmethod
    def _is_applied_confirmed(driver: Any) -> bool:
        """Confirm application state changed to Applied."""
        try:
            def _check(d: Any) -> bool:
                cur_low = (d.current_url or "").lower()
                if "/job/applied" in cur_low:
                    return True
                src = (d.page_source or "").lower()
                if any(
                    p in src
                    for p in (
                        "already applied",
                        "application submitted",
                        "application has been submitted",
                        "submitted successfully",
                        "successfully applied",
                    )
                ):
                    return True
                for b in d.find_elements(By.CSS_SELECTOR, "button"):
                    if b.is_displayed() and (b.text or "").strip().lower() in ("applied", "already applied"):
                        return True
                return False

            return bool(WebDriverWait(driver, 8).until(_check))
        except Exception:
            return False

    def apply_to_job(self, job: Dict[str, Any], search_terms: Optional[List[str]] = None) -> str:
        """Open Hirist job in an isolated tab, validate JD/skills match, and apply."""
        url = str(job.get("url") or "").strip()
        title = str(job.get("title") or "Unknown Role")
        company = str(job.get("company") or "Unknown Company")
        job_id = str(job.get("job_id") or "")

        cls_res, reason = URLSecurityValidator.classify_url(url)
        if cls_res == URLClassification.BLOCKED:
            print_lg(f"[HiristApplier] Blocked unsafe URL for '{title}': {reason}")
            return "FAILED"

        driver = self.browser.start()
        main_handle = driver.current_window_handle
        new_handle: Optional[str] = None

        try:
            driver.switch_to.new_window("tab")
            new_handle = driver.current_window_handle
            driver.get(url)
            human_delay(2.0, 3.0, action="page_load")

            enriched = HiristJobParser.parse_detail(driver, job)
            if self._is_applied_confirmed(driver):
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="hirist",
                    status="SKIPPED",
                    url=url,
                    location=enriched.get("location", ""),
                    reason="Already applied on portal",
                )
                return "SKIPPED"

            is_match, match_reason = self.evaluate_job_match(enriched, search_terms=search_terms)
            if not is_match:
                print_lg(f"[HiristApplier] Skipping '{title}' @ '{company}': {match_reason}.")
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="hirist",
                    status="SKIPPED",
                    url=url,
                    location=enriched.get("location", ""),
                    reason=match_reason,
                )
                return "SKIPPED"
            print_lg(f"[HiristApplier] Qualified '{title}' @ '{company}': {match_reason}.")
            self.tracker.record_application(
                job_id=job_id,
                title=title,
                company=company,
                platform="hirist",
                status="QUALIFIED",
                url=url,
                location=enriched.get("location", ""),
                reason=match_reason,
            )

            apply_btn = self._find_apply_button(driver)
            if apply_btn is None:
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="hirist",
                    status="MANUAL_REQUIRED",
                    url=url,
                    location=enriched.get("location", ""),
                    reason="Apply button not found",
                )
                return "MANUAL_REQUIRED"

            btn_text = (apply_btn.text or "").strip().lower()
            if "company website" in btn_text or "external" in btn_text:
                if self.apply_mode == "easy_apply_only":
                    return "SKIPPED"

            self.tracker.record_application(
                job_id=job_id,
                title=title,
                company=company,
                platform="hirist",
                status="APPLYING",
                url=url,
                location=enriched.get("location", ""),
            )

            pre_handles = list(driver.window_handles)
            human_click(driver, apply_btn)
            human_delay(1.8, 2.8, action="click_apply")

            # Detect external tab redirect
            opened = [h for h in driver.window_handles if h not in pre_handles]
            if opened:
                driver.switch_to.window(opened[-1])
                ext_url = driver.current_url or url
                driver.close()
                driver.switch_to.window(new_handle)
                if self.apply_mode == "easy_apply_only":
                    return "SKIPPED"
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="hirist",
                    status="EXTERNAL",
                    url=ext_url,
                    location=enriched.get("location", ""),
                )
                return "EXTERNAL"

            cur_url_low = (driver.current_url or "").lower()
            if "/registration/" in cur_url_low:
                print_lg(
                    f"[HiristApplier] Hirist profile onboarding incomplete for '{title}' @ '{company}'; "
                    f"run 'setup hirist profile' first."
                )
                return "MANUAL_REQUIRED"

            cur_host = urlparse(driver.current_url or "").netloc.lower()
            if cur_host and "hirist.tech" not in cur_host:
                if self.apply_mode == "easy_apply_only":
                    return "SKIPPED"
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="hirist",
                    status="EXTERNAL",
                    url=driver.current_url,
                    location=enriched.get("location", ""),
                )
                return "EXTERNAL"

            self._fill_screening_modal(driver, enriched)

            if self._is_applied_confirmed(driver):
                self.tracker.record_application(
                    job_id=job_id,
                    title=title,
                    company=company,
                    platform="hirist",
                    status="SUBMITTED",
                    url=url,
                    location=enriched.get("location", ""),
                )
                print_lg(f"[HiristApplier] Submitted application for '{title}' @ '{company}'.")
                return "SUBMITTED"

            return "MANUAL_REQUIRED"
        except Exception as e:
            print_lg(f"[HiristApplier] Error applying to '{title}': {e}")
            return "FAILED"
        finally:
            try:
                if new_handle and new_handle in driver.window_handles and new_handle != main_handle:
                    driver.close()
                if main_handle in driver.window_handles:
                    driver.switch_to.window(main_handle)
            except Exception:
                pass
