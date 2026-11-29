"""Dual-mode application engine for Wellfound (In-App Apply + External Company Portal)."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from selenium.webdriver.common.by import By

from app.services.security.url_validator import URLClassification, URLSecurityValidator
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from modules.qna_engine import QnAEngine
from modules.tracker import ApplicationTracker
from platforms.wellfound.parser import WellfoundJobParser
from platforms.wellfound.selectors import (
    APPLY_BUTTON_SELECTORS,
    APPLY_MODAL_SELECTORS,
    JOB_DETAIL_SELECTORS,
    MODAL_CLOSE_SELECTORS,
)


class WellfoundApplier:
    """Executes Wellfound Easy Apply or captures External Company Portal URLs cleanly."""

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
    def _is_location_update_input(inp: Any) -> bool:
        """Detect Wellfound's 'Your primary location is too broad' autocomplete input inside the Apply modal."""
        try:
            ph = (inp.get_attribute("placeholder") or "").lower()
            nm = (inp.get_attribute("name") or "").lower()
            aria = (inp.get_attribute("aria-label") or "").lower()
            if any(k in (ph + " " + nm + " " + aria) for k in ("location", "city", "country")):
                return True
            box = inp.find_element(By.XPATH, "./ancestor::div[2]")
            box_txt = (box.text or "").lower()
            if "primary location is too broad" in box_txt or "specific location" in box_txt:
                return True
        except Exception:
            pass
        return False

    @staticmethod
    def _fill_location_autocomplete(driver: Any, inp: Any, preferred_location: str) -> None:
        """Type a specific city into Wellfound's location autocomplete and select the first dropdown option."""
        city = (preferred_location or "").strip()
        if not city or city.lower() in ("india", "remote", "anywhere", "worldwide"):
            try:
                from modules.config_loader import get_personal
                p_city = str(get_personal().get("current_city", "") or "").strip()
                if p_city and p_city.lower() != "india":
                    city = p_city
            except Exception:
                pass
        if not city or city.lower() in ("india", "remote", "anywhere", "worldwide"):
            city = "Bengaluru"

        try:
            from selenium.webdriver.common.keys import Keys

            inp.send_keys(Keys.CONTROL, "a")
            inp.send_keys(Keys.BACKSPACE)
            human_type(inp, city)
            human_delay(1.0, 1.5, action="type")
            opts = [
                o
                for o in driver.find_elements(By.CSS_SELECTOR, "[role='option'], [id*='option-'], ul li")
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
        """Extract the actual visible question/label text associated with a Wellfound textarea/input."""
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
                els = inp.find_elements(By.XPATH, xp)
                for el in els:
                    txt = (el.text or "").strip()
                    if txt and len(txt) > 3:
                        return txt
            except Exception:
                continue
        return (
            inp.get_attribute("placeholder")
            or inp.get_attribute("aria-label")
            or inp.get_attribute("name")
            or "What interests you about working for this company?"
        ).strip()

    def _answer_open_ended_question(
        self,
        question: str,
        title: str,
        company: str,
        location: str,
        job_description: str,
    ) -> str:
        """Resolve a real-time, company- and JD-specific answer via AI (never reusing stale company answers)."""
        q_low = question.lower()
        is_company_or_role_specific = any(
            k in q_low
            for k in (
                "interest",
                "this company",
                "this role",
                "why",
                "perfect for you",
                "work here",
                "join",
                "note",
                "cover letter",
            )
        )
        is_open_ended = is_company_or_role_specific or any(
            k in q_low
            for k in ("share", "describe", "tell us", "what makes", "project", "built", "experience")
        )

        # Always generate fresh in real time for company/role-specific questions (never reuse cached QnA bank)
        if is_company_or_role_specific:
            ai_ans = None
            if hasattr(self.qna_engine, "_query_ai"):
                try:
                    jd_snippet = (job_description or "")[:1800]
                    ai_ans = self.qna_engine._query_ai(
                        f"Write a concise, genuine 2-3 sentence first-person answer specifically for the '{title}' role at '{company}' "
                        f"referencing relevant details from the job description below. Do not mention any other company.\n"
                        f"Question: {question}",
                        job_description=jd_snippet,
                    )
                except Exception:
                    ai_ans = None
            if ai_ans and len(ai_ans.strip()) >= 20 and not ai_ans.strip().isdigit():
                return ai_ans.strip()
            return (
                f"I am excited about {company}'s {title} opportunity because my 2+ years of hands-on experience in "
                f"Python, AI automation, and production workflow engineering align directly with your team's goals. "
                f"I would love to bring reliable, scalable automation solutions to {company}."
            )

        ans = ""
        try:
            ans = (
                self.qna_engine.answer_text_question(
                    question,
                    job_description=job_description,
                    work_location=location,
                )
                or ""
            ).strip()
        except Exception:
            ans = ""

        # Never paste a bare number (e.g. "2") into a free-text/paragraph screening question
        if is_open_ended and (not ans or ans.isdigit() or len(ans) < 20):
            ai_ans = None
            if hasattr(self.qna_engine, "_query_ai"):
                try:
                    ai_ans = self.qna_engine._query_ai(
                        f"Answer concisely in 2-3 professional first-person sentences for the {title} role at {company}: {question}",
                        job_description=(job_description or "")[:1800],
                    )
                except Exception:
                    ai_ans = None
            if ai_ans and len(ai_ans.strip()) >= 20 and not ai_ans.strip().isdigit():
                ans = ai_ans.strip()
            else:
                ans = (
                    f"I have 2+ years of hands-on experience building Python, AI automation, and production RPA workflows, "
                    f"which aligns directly with {company}'s {title} role. I am excited to contribute reliable end-to-end automation "
                    f"and scalable engineering solutions to your team."
                )
        return ans

    @staticmethod
    def _handle_post_apply_popups(driver: Any) -> None:
        """Confirm/save post-apply prompts such as Wellfound's 'Share your Video intro' panel."""
        human_delay(1.0, 1.8, action="page_load")
        try:
            body_low = (driver.find_element(By.TAG_NAME, "body").text or "").lower()
            if "share your video intro" in body_low or "application scheduled" in body_low:
                for btn in driver.find_elements(By.CSS_SELECTOR, "button"):
                    if btn.is_displayed() and (btn.text or "").strip().lower() in ("save", "done", "close", "skip"):
                        human_click(driver, btn)
                        human_delay(0.5, 1.0, action="click")
                        return
        except Exception:
            pass

    @staticmethod
    def _find_apply_button(container: Any) -> Optional[Any]:
        for sel in APPLY_BUTTON_SELECTORS:
            try:
                for btn in container.find_elements(By.CSS_SELECTOR, sel):
                    if not btn.is_displayed():
                        continue
                    txt = (btn.text or "").strip().lower()
                    if txt in ("apply", "apply now", "send application") or "company site" in txt:
                        return btn
            except Exception:
                continue
        return None

    def apply(self, job_meta: Dict[str, Any]) -> Dict[str, Any]:
        """Open a Wellfound job in a new tab, answer any screening note/fields, and submit or record external URL."""
        driver = self.browser.driver
        job_id = job_meta["job_id"]
        title = job_meta["title"]
        company = job_meta["company"]
        location = job_meta.get("location", "Remote")
        source_url = job_meta.get("source_url", "")

        if not source_url or "/jobs/" not in source_url:
            return {"status": "SKIPPED", "reason": "Missing job detail URL"}

        search_handle = getattr(driver, "current_window_handle", None)
        before_job_handles = list(getattr(driver, "window_handles", []) or [])
        job_handle = None

        # Open job detail in a native WebDriver tab (never blocked by Chrome's popup blocker)
        try:
            driver.switch_to.new_window("tab")
            job_handle = getattr(driver, "current_window_handle", None)
            if job_handle == search_handle:
                cur = list(getattr(driver, "window_handles", []) or [])
                opened = [h for h in cur if h not in before_job_handles]
                job_handle = opened[-1] if opened else None
            driver.get(source_url)
        except Exception:
            driver.get(source_url)

        human_delay(2.0, 3.2, action="page_load")

        try:
            job_description = self._extract_job_description(driver)
            classification = WellfoundJobParser.classify_apply_mode(driver)
            mode = classification["mode"]

            if mode == "ALREADY_APPLIED":
                print_lg(f"[WellfoundApplier] Skipping '{title}' @ '{company}' ({job_id}): already applied.")
                return {"status": "SKIPPED", "reason": "Already applied on Wellfound"}

            from platforms.jd_matcher import evaluate_profile_jd_match

            is_match, match_reason = evaluate_profile_jd_match(
                title=title,
                description=job_description,
                user_id=self.user_id,
            )
            if not is_match:
                print_lg(f"[WellfoundApplier] Skipping '{title}' @ '{company}' ({job_id}): {match_reason}.")
                return {"status": "SKIPPED", "reason": match_reason}

            if mode == "EXTERNAL":
                ext_url = classification["external_url"] or source_url
                self.tracker.record_state(
                    {
                        "platform": "wellfound",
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
            before_handles = list(getattr(driver, "window_handles", []) or [])

            human_click(driver, apply_btn)
            human_delay(1.2, 2.0, action="click")

            # Check if clicking Apply immediately opened an external portal tab
            new_handles = [h for h in (getattr(driver, "window_handles", []) or []) if h not in before_handles]
            if new_handles or mode == "EXTERNAL_REDIRECT_BUTTON":
                return self._record_external_from_tabs(
                    driver, orig_handle, new_handles, job_id, title, company, location, source_url, job_description
                )

            # If an in-app application modal or inline form is visible, fill fields and submit
            modal = self._find_visible_modal(driver)
            target_container = modal or driver
            try:
                inputs = target_container.find_elements(
                    By.CSS_SELECTOR,
                    "textarea, input[type='text'], input[type='number']",
                )
                for inp in inputs:
                    if not inp.is_displayed():
                        continue
                    if (inp.get_attribute("value") or "").strip():
                        continue
                    if inp.tag_name.lower() == "input" and self._is_location_update_input(inp):
                        self._fill_location_autocomplete(driver, inp, location)
                        continue
                    prompt = self._extract_field_question(target_container, inp)
                    ans = self._answer_open_ended_question(prompt, title, company, location, job_description)
                    if ans:
                        human_type(inp, str(ans))

                if self.pause_before_submit:
                    print_lg(f"[WellfoundApplier] pause_before_submit active; skipping final submit for '{title}' @ '{company}'.")
                    return {"status": "MANUAL_REQUIRED", "reason": "pause_before_submit enabled"}

                submit_btn = self._find_apply_button(target_container)
                if submit_btn:
                    before_handles = list(getattr(driver, "window_handles", []) or [])
                    human_click(driver, submit_btn)
                    human_delay(1.5, 2.5, action="click")
                    new_handles = [h for h in (getattr(driver, "window_handles", []) or []) if h not in before_handles]
                    if new_handles:
                        return self._record_external_from_tabs(
                            driver, orig_handle, new_handles, job_id, title, company, location, source_url, job_description
                        )

                self._handle_post_apply_popups(driver)
                print_lg(f"[WellfoundApplier] SUBMITTED '{title}' @ '{company}' ({job_id}).")
                self.tracker.record_state(
                    {
                        "platform": "wellfound",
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
                                run_id="wellfound_run",
                                platform="wellfound",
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
        print_lg(f"[WellfoundApplier] EXTERNAL '{title}' @ '{company}' ({job_id}) -> {saved_url} (external tab closed).")
        self.tracker.record_state(
            {
                "platform": "wellfound",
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
