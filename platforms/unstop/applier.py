"""Dual-mode application engine for Unstop (In-App Apply + External Company Portal)."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from selenium.webdriver.common.by import By

from app.services.security.url_validator import URLClassification, URLSecurityValidator
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from modules.qna_engine import QnAEngine
from modules.tracker import ApplicationTracker
from platforms.unstop.parser import UnstopJobParser
from platforms.unstop.selectors import (
    APPLY_BUTTON_SELECTORS,
    APPLY_MODAL_SELECTORS,
    JOB_DETAIL_SELECTORS,
    MODAL_CLOSE_SELECTORS,
)


class UnstopApplier:
    """Executes Unstop Easy Apply or captures External Company Portal URLs cleanly in a new tab."""

    def __init__(
        self,
        browser: Any,
        tracker: Optional[ApplicationTracker] = None,
        qna_engine: Optional[QnAEngine] = None,
        automation_bridge: Optional[Any] = None,
        apply_mode: str = "easy_apply_only",
        pause_before_submit: bool = False,
        user_id: int = 1,
    ):
        self.browser = browser
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.qna_engine = qna_engine or QnAEngine()
        self.automation_bridge = automation_bridge
        self.apply_mode = (apply_mode or "easy_apply_only").strip().lower()
        self.pause_before_submit = bool(pause_before_submit)
        self.user_id = user_id

    def _find_visible_modal(self, driver: Any) -> Optional[Any]:
        for sel in APPLY_MODAL_SELECTORS:
            try:
                for m in driver.find_elements(By.CSS_SELECTOR, sel):
                    if m.is_displayed():
                        return m
            except Exception:
                continue
        return None

    def _close_modal(self, driver: Any) -> None:
        modal = self._find_visible_modal(driver)
        if not modal:
            return
        for sel in MODAL_CLOSE_SELECTORS:
            try:
                for btn in modal.find_elements(By.CSS_SELECTOR, sel):
                    if btn.is_displayed():
                        human_click(driver, btn)
                        human_delay(0.5, 0.9, action="click")
                        return
            except Exception:
                continue

    def _extract_job_description(self, driver: Any) -> str:
        for sel in JOB_DETAIL_SELECTORS:
            try:
                els = driver.find_elements(By.CSS_SELECTOR, sel)
                if els and (els[0].text or "").strip():
                    return els[0].text.strip()
            except Exception:
                continue
        return ""

    @staticmethod
    def _find_apply_button(container: Any) -> Optional[Any]:
        for sel in APPLY_BUTTON_SELECTORS:
            try:
                for btn in container.find_elements(By.CSS_SELECTOR, sel):
                    if not btn.is_displayed():
                        continue
                    txt = (btn.text or "").strip().lower()
                    if txt in ("apply", "apply now", "quick apply", "register", "submit application") or "company site" in txt:
                        return btn
            except Exception:
                continue
        return None

    @staticmethod
    def _is_location_input(inp: Any) -> bool:
        try:
            ph = (inp.get_attribute("placeholder") or "").lower()
            nm = (inp.get_attribute("name") or "").lower()
            aria = (inp.get_attribute("aria-label") or "").lower()
            return any(k in (ph + " " + nm + " " + aria) for k in ("location", "city", "select location"))
        except Exception:
            return False

    @staticmethod
    def _fill_location_autocomplete(driver: Any, inp: Any, preferred_location: str) -> None:
        from selenium.webdriver.common.keys import Keys

        city = (preferred_location or "").strip()
        if not city or city.lower() in ("india", "remote", "in office", "hybrid"):
            try:
                from modules.config_loader import get_personal
                p_city = str(get_personal().get("current_city", "") or "").strip()
                if p_city and p_city.lower() != "india":
                    city = p_city
            except Exception:
                pass
        if not city or city.lower() in ("india", "remote", "in office", "hybrid"):
            city = "New Delhi"

        try:
            inp.click()
            inp.send_keys(Keys.CONTROL, "a")
            inp.send_keys(Keys.BACKSPACE)
            human_type(inp, city)
            human_delay(1.2, 1.8, action="type")
            opts = [
                o
                for o in driver.find_elements(By.CSS_SELECTOR, "[role='option'], .location-item, ul li, .dropdown-item")
                if o.is_displayed() and city.lower().split(",")[0] in (o.text or "").lower()
            ]
            if opts:
                human_click(driver, opts[0])
                human_delay(0.4, 0.8, action="click")
            else:
                inp.send_keys(Keys.ARROW_DOWN)
                inp.send_keys(Keys.RETURN)
        except Exception:
            pass

    @staticmethod
    def _extract_field_question(container: Any, inp: Any) -> str:
        """Extract the real visible question/label for an Unstop form input."""
        try:
            inp_id = (inp.get_attribute("id") or "").strip()
            if inp_id:
                lbls = container.find_elements(By.CSS_SELECTOR, f"label[for='{inp_id}']")
                if lbls and (lbls[0].text or "").strip():
                    return lbls[0].text.strip()
        except Exception:
            pass
        for xp in (
            "./preceding-sibling::label[1]",
            "./parent::div/preceding-sibling::*[1]",
            "./ancestor::div[1]//label",
            "./ancestor::div[2]//label",
        ):
            try:
                for el in inp.find_elements(By.XPATH, xp):
                    txt = (el.text or "").strip()
                    if txt and len(txt) > 3:
                        return txt
            except Exception:
                continue
        return (
            inp.get_attribute("placeholder")
            or inp.get_attribute("aria-label")
            or inp.get_attribute("name")
            or "Cover Letter"
        ).strip()

    def _answer_question(
        self,
        question: str,
        title: str,
        company: str,
        location: str,
        job_description: str,
        max_len: Optional[int] = None,
        is_textarea: bool = False,
    ) -> str:
        """Generate real-time company-specific AI answers for cover letters/notes and concise answers for short fields."""
        q_low = question.lower()
        if "qualification" in q_low or "degree" in q_low or "education" in q_low:
            return "B.Tech in Information Technology"

        is_company_specific = is_textarea or any(
            k in q_low
            for k in ("cover letter", "interest", "this company", "this role", "why", "note", "about yourself")
        )
        if is_company_specific:
            if hasattr(self.qna_engine, "_query_ai"):
                try:
                    ai_ans = self.qna_engine._query_ai(
                        f"Write 2-3 concise first-person sentences specifically for the '{title}' role at '{company}': {question}",
                        job_description=(job_description or "")[:1800],
                    )
                    if ai_ans and len(ai_ans.strip()) >= 20 and not ai_ans.strip().isdigit():
                        res = ai_ans.strip()
                        return res[:max_len] if max_len and len(res) > max_len else res
                except Exception:
                    pass
            res = (
                f"I am excited about {company}'s {title} role because my 2+ years of hands-on experience in "
                f"Python, AI automation, and production RPA workflows align directly with your engineering requirements."
            )
            return res[:max_len] if max_len and len(res) > max_len else res

        try:
            ans = str(self.qna_engine.answer_text_question(question, job_description=job_description, work_location=location) or "")
            if max_len and len(ans) > max_len:
                return ans[:max_len]
            return ans
        except Exception:
            return ""

    @staticmethod
    def _find_form_submit_button(container: Any) -> Optional[Any]:
        """Find the actual final Submit / Next / Apply button inside Unstop's registration form."""
        for sel in ("button[type='submit']", "button.submit_btn", "button", "div[role='button']"):
            try:
                for btn in container.find_elements(By.CSS_SELECTOR, sel):
                    if not btn.is_displayed():
                        continue
                    txt = (btn.text or "").strip().lower()
                    if (
                        txt in ("submit", "submit application", "save & submit", "save & continue", "apply", "apply now", "send application", "confirm", "next", "register")
                        or "submit" in txt
                        or "save & continue" in txt
                    ):
                        return btn
            except Exception:
                continue
        return None

    def apply(self, job_meta: Dict[str, Any]) -> Dict[str, Any]:
        """Open Unstop job in a native new tab, handle Easy Apply or External Portal, and close tab."""
        driver = self.browser.driver
        job_id = job_meta["job_id"]
        title = job_meta["title"]
        company = job_meta["company"]
        location = job_meta.get("location", "India")
        source_url = job_meta.get("source_url", "")

        if not source_url or "/jobs/" not in source_url:
            return {"status": "SKIPPED", "reason": "Missing Unstop job detail URL"}

        search_handle = getattr(driver, "current_window_handle", None)
        before_handles = list(getattr(driver, "window_handles", []) or [])
        job_handle = None

        try:
            driver.switch_to.new_window("tab")
            job_handle = getattr(driver, "current_window_handle", None)
            if job_handle == search_handle:
                cur = list(getattr(driver, "window_handles", []) or [])
                opened = [h for h in cur if h not in before_handles]
                job_handle = opened[-1] if opened else None
            driver.get(source_url)
        except Exception:
            driver.get(source_url)

        human_delay(2.0, 3.2, action="page_load")

        try:
            job_description = self._extract_job_description(driver)
            classification = UnstopJobParser.classify_apply_mode(driver)
            mode = classification["mode"]

            if mode == "ALREADY_APPLIED":
                print_lg(f"[UnstopApplier] Skipping '{title}' @ '{company}' ({job_id}): already applied.")
                return {"status": "SKIPPED", "reason": "Already applied on Unstop"}

            from platforms.jd_matcher import evaluate_profile_jd_match

            is_match, match_reason = evaluate_profile_jd_match(
                title=title,
                description=job_description,
                user_id=self.user_id,
            )
            if not is_match:
                print_lg(f"[UnstopApplier] Skipping '{title}' @ '{company}' ({job_id}): {match_reason}.")
                return {"status": "SKIPPED", "reason": match_reason}

            if mode == "EXTERNAL":
                ext_url = classification["external_url"] or source_url
                self.tracker.record_state(
                    {
                        "platform": "unstop",
                        "job_id": job_id,
                        "title": title,
                        "company": company,
                        "location": location,
                        "source_url": ext_url,
                        "application_url": ext_url,
                        "description": job_description,
                        "apply_type": "EXTERNAL",
                    },
                    state="EXTERNAL",
                    application_type="EXTERNAL",
                    failure_reason="Company portal redirect",
                    user_id=self.user_id,
                )
                return {"status": "EXTERNAL", "external_url": ext_url}

            apply_btn = self._find_apply_button(driver)
            if not apply_btn:
                return {"status": "MANUAL_REQUIRED", "reason": "Apply button not found"}

            orig_handle = getattr(driver, "current_window_handle", None)
            pre_click_handles = list(getattr(driver, "window_handles", []) or [])
            human_click(driver, apply_btn)
            human_delay(1.2, 2.0, action="click")

            new_handles = [h for h in (getattr(driver, "window_handles", []) or []) if h not in pre_click_handles]
            if new_handles or mode == "EXTERNAL_REDIRECT_BUTTON":
                return self._record_external_from_tabs(
                    driver, orig_handle, new_handles, job_id, title, company, location, source_url, job_description
                )

            modal = self._find_visible_modal(driver)
            target_container = modal or driver
            try:
                # Re-query safely up to max 15 fields to tolerate Angular DOM re-renders
                for idx in range(len(target_container.find_elements(By.CSS_SELECTOR, "textarea, input[type='text'], input[type='number']"))):
                    try:
                        cur_inputs = target_container.find_elements(By.CSS_SELECTOR, "textarea, input[type='text'], input[type='number']")
                        if idx >= len(cur_inputs):
                            break
                        inp = cur_inputs[idx]
                        if not inp.is_displayed() or (inp.get_attribute("value") or "").strip():
                            continue
                        if inp.tag_name.lower() == "input" and self._is_location_input(inp):
                            self._fill_location_autocomplete(driver, inp, location)
                            continue
                        prompt = self._extract_field_question(target_container, inp)
                        max_len_raw = inp.get_attribute("maxlength")
                        max_len = int(max_len_raw) if max_len_raw and str(max_len_raw).isdigit() else (180 if inp.tag_name.lower() == "input" else None)
                        ans = self._answer_question(
                            prompt,
                            title,
                            company,
                            location,
                            job_description,
                            max_len=max_len,
                            is_textarea=(inp.tag_name.lower() == "textarea"),
                        )
                        if ans:
                            human_type(inp, ans)
                    except Exception:
                        continue

                # Handle dropdowns (e.g. Willingness to Relocate)
                for sel_el in target_container.find_elements(By.CSS_SELECTOR, "select, mat-select, [role='combobox']"):
                    if not sel_el.is_displayed():
                        continue
                    try:
                        if sel_el.tag_name.lower() == "select":
                            from selenium.webdriver.support.ui import Select
                            s_obj = Select(sel_el)
                            opts = [o.text.strip() for o in s_obj.options if o.text.strip()]
                            yes_opt = next((o for o in opts if o.lower() == "yes"), opts[1] if len(opts) > 1 else None)
                            if yes_opt:
                                s_obj.select_by_visible_text(yes_opt)
                        else:
                            human_click(driver, sel_el)
                            human_delay(0.5, 0.9, action="click")
                            dd_opts = [o for o in driver.find_elements(By.CSS_SELECTOR, "[role='option'], mat-option, .ng-option") if o.is_displayed()]
                            yes_el = next((o for o in dd_opts if (o.text or "").strip().lower() == "yes"), dd_opts[0] if dd_opts else None)
                            if yes_el:
                                human_click(driver, yes_el)
                                human_delay(0.3, 0.6, action="click")
                    except Exception:
                        continue

                if self.pause_before_submit:
                    return {"status": "MANUAL_REQUIRED", "reason": "pause_before_submit enabled"}

                # Check for validation errors before/after clicking actual Submit button (no false submits!)
                submit_btn = self._find_form_submit_button(target_container)
                if not submit_btn:
                    body_low = (driver.find_element(By.TAG_NAME, "body").text or "").lower()
                    if any(k in body_low for k in ("already applied", "registered", "application submitted")):
                        print_lg(f"[UnstopApplier] Already registered/submitted for '{title}' @ '{company}' ({job_id}).")
                    else:
                        print_lg(f"[UnstopApplier] Final submit button not found for '{title}' @ '{company}'; marking MANUAL_REQUIRED.")
                        return {"status": "MANUAL_REQUIRED", "reason": "Final submit button not found"}
                else:
                    pre_sub_handles = list(getattr(driver, "window_handles", []) or [])
                    human_click(driver, submit_btn)
                    human_delay(2.0, 3.2, action="page_load")
                    new_handles = [h for h in (getattr(driver, "window_handles", []) or []) if h not in pre_sub_handles]
                    if new_handles:
                        return self._record_external_from_tabs(
                            driver, orig_handle, new_handles, job_id, title, company, location, source_url, job_description
                        )
                    # Check if Unstop rejected submission with a validation error
                    err_els = [
                        e.text.strip()
                        for e in driver.find_elements(By.CSS_SELECTOR, ".error, .mat-error, [class*='error-msg']")
                        if e.is_displayed() and e.text.strip()
                    ]
                    if err_els:
                        print_lg(f"[UnstopApplier] Form validation error for '{title}' @ '{company}': {err_els[0]}")
                        return {"status": "MANUAL_REQUIRED", "reason": err_els[0]}

                print_lg(f"[UnstopApplier] SUBMITTED '{title}' @ '{company}' ({job_id}).")
                self.tracker.record_state(
                    {
                        "platform": "unstop",
                        "job_id": job_id,
                        "title": title,
                        "company": company,
                        "location": location,
                        "source_url": source_url,
                        "description": job_description,
                    },
                    state="SUBMITTED",
                    user_id=self.user_id,
                )
                if self.automation_bridge:
                    try:
                        from app.services.automation_events import ApplicationSubmittedEvent

                        self.automation_bridge.handle_application_submitted(
                            ApplicationSubmittedEvent(
                                run_id="unstop_run",
                                platform="unstop",
                                external_job_id=str(job_id),
                                title=title,
                                company=company,
                                source_url=source_url,
                            )
                        )
                    except Exception:
                        pass
                return {"status": "SUBMITTED"}
            finally:
                self._close_modal(driver)
        finally:
            if job_handle:
                try:
                    driver.switch_to.window(job_handle)
                    driver.close()
                except Exception:
                    pass
                if search_handle:
                    try:
                        driver.switch_to.window(search_handle)
                    except Exception:
                        pass

    def _record_external_from_tabs(
        self,
        driver: Any,
        orig_handle: Optional[str],
        new_handles: list[str],
        job_id: str,
        title: str,
        company: str,
        location: str,
        source_url: str,
        job_description: str,
    ) -> Dict[str, Any]:
        ext_url = ""
        if new_handles:
            try:
                driver.switch_to.window(new_handles[-1])
                human_delay(1.2, 2.0, action="page_load")
                candidate_url = (getattr(driver, "current_url", "") or "").strip()
                if candidate_url:
                    cls_res, _ = URLSecurityValidator.classify_url(candidate_url)
                    if cls_res != URLClassification.BLOCKED:
                        ext_url = candidate_url
            except Exception:
                pass
            finally:
                for h in new_handles:
                    try:
                        driver.switch_to.window(h)
                        driver.close()
                    except Exception:
                        pass
                if orig_handle:
                    try:
                        driver.switch_to.window(orig_handle)
                    except Exception:
                        pass

        saved_url = ext_url or source_url
        print_lg(f"[UnstopApplier] EXTERNAL '{title}' @ '{company}' ({job_id}) -> {saved_url} (external tab closed).")
        self.tracker.record_state(
            {
                "platform": "unstop",
                "job_id": job_id,
                "title": title,
                "company": company,
                "location": location,
                "source_url": saved_url,
                "application_url": saved_url,
                "description": job_description,
                "apply_type": "EXTERNAL",
            },
            state="EXTERNAL",
            application_type="EXTERNAL",
            failure_reason="External company portal (saved for Universal ATS)",
            user_id=self.user_id,
        )
        return {"status": "EXTERNAL", "external_url": saved_url}
