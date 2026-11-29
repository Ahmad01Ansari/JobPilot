"""Dual-mode application engine for InstaHyre (Easy Apply + Company Portal)."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from selenium.webdriver.common.by import By

from app.services.security.url_validator import URLClassification, URLSecurityValidator
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from modules.qna_engine import QnAEngine
from modules.tracker import ApplicationTracker
from platforms.instahyre.parser import InstahyreJobParser
from platforms.instahyre.selectors import (
    APPLY_MODAL_SELECTORS,
    APPLY_SUBMIT_SELECTORS,
    MODAL_CLOSE_SELECTORS,
    OPP_VIEW_LINK_SELECTORS,
)


class InstahyreApplier:
    """Executes Easy Apply or External Company Portal handling for InstaHyre opportunities."""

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
                        human_delay(0.5, 1.0, action="click")
                        return
            except Exception:
                continue

    def _handle_post_apply_popups(self, driver: Any) -> None:
        """Dismiss or confirm post-Apply WhatsApp/phone/confirmation popups so next job runs cleanly."""
        human_delay(1.2, 2.0, action="page_load")
        modal = self._find_visible_modal(driver)
        if not modal:
            return
        try:
            modal_text = (modal.text or "").lower()
            # Fill phone number if a post-apply alert/WhatsApp modal requests it
            phone_inputs = modal.find_elements(By.CSS_SELECTOR, "input[type='tel'], input[name*='phone'], input[name*='mobile']")
            for inp in phone_inputs:
                if inp.is_displayed() and not (inp.get_attribute("value") or "").strip():
                    try:
                        from modules.config_loader import get_personal
                        phone_val = str(get_personal().get("phone", "")).strip()
                        if phone_val:
                            human_type(inp, phone_val)
                    except Exception:
                        pass

            # Click dismiss/skip/done/confirm buttons on WhatsApp/alert/success modals
            for btn in modal.find_elements(By.CSS_SELECTOR, "button, a.btn"):
                if not btn.is_displayed():
                    continue
                btxt = (btn.text or "").strip().lower()
                if any(k in btxt for k in ("skip", "no thanks", "not now", "later", "done", "ok", "close", "got it")):
                    human_click(driver, btn)
                    human_delay(0.8, 1.4, action="click")
                    return
            if "whatsapp" in modal_text or "alert" in modal_text or "applied" in modal_text:
                self._close_modal(driver)
        except Exception:
            self._close_modal(driver)

    def apply(self, card: Any, job_meta: Dict[str, Any]) -> Dict[str, Any]:
        """Open opportunity modal, answer any fields, and submit or record external URL."""
        driver = self.browser.driver
        job_id = job_meta["job_id"]
        title = job_meta["title"]
        company = job_meta["company"]
        location = job_meta.get("location", "India")
        source_url = job_meta.get("source_url", "")

        view_btn = None
        for sel in OPP_VIEW_LINK_SELECTORS:
            try:
                elems = card.find_elements(By.CSS_SELECTOR, sel)
                if elems and elems[0].is_displayed():
                    view_btn = elems[0]
                    break
            except Exception:
                continue

        if not view_btn:
            return {"status": "SKIPPED", "reason": "View job button not found"}

        human_click(driver, view_btn)
        human_delay(1.8, 3.0, action="page_load")

        modal = self._find_visible_modal(driver)
        if not modal:
            print_lg(f"[InstahyreApplier] Opportunity modal did not open for '{title}' @ '{company}'.")
            return {"status": "FAILED", "reason": "Opportunity modal did not open"}

        try:
            job_description = (modal.text or "").strip()
            classification = InstahyreJobParser.classify_modal_apply_mode(modal)
            mode = classification["mode"]

            if mode == "ALREADY_APPLIED":
                print_lg(f"[InstahyreApplier] Skipping '{title}' @ '{company}' ({job_id}): already applied.")
                return {"status": "SKIPPED", "reason": "Already applied on InstaHyre"}

            if mode == "EXTERNAL":
                ext_url = classification["external_url"]
                self.tracker.record_state(
                    {
                        "platform": "instahyre",
                        "job_id": job_id,
                        "title": title,
                        "company": company,
                        "location": location,
                        "source_url": ext_url or source_url,
                        "application_url": ext_url or source_url,
                        "description": job_description,
                        "apply_type": "EXTERNAL",
                    },
                    state="EXTERNAL",
                    application_type="EXTERNAL",
                    failure_reason="Company portal redirect",
                    user_id=self.user_id,
                )
                return {"status": "EXTERNAL", "external_url": ext_url}

            # Fill any visible screening text/textarea inputs inside the Easy Apply modal
            if mode == "EASY_APPLY":
                inputs = modal.find_elements(
                    By.CSS_SELECTOR,
                    "input[type='text'], input[type='number'], textarea",
                )
                for inp in inputs:
                    if not inp.is_displayed():
                        continue
                    if (inp.get_attribute("value") or "").strip():
                        continue
                    prompt = (inp.get_attribute("placeholder") or inp.get_attribute("name") or "Screening question").strip()
                    ans = self.qna_engine.answer_text_question(prompt, job_description=job_description, work_location=location)
                    if ans:
                        human_type(inp, str(ans))

            if self.pause_before_submit and mode == "EASY_APPLY":
                print_lg(f"[InstahyreApplier] pause_before_submit active; skipping final click for '{title}' @ '{company}'.")
                return {"status": "MANUAL_REQUIRED", "reason": "pause_before_submit enabled"}

            submit_btn = None
            for sel in APPLY_SUBMIT_SELECTORS:
                for b in modal.find_elements(By.CSS_SELECTOR, sel):
                    if b.is_displayed() and "not interested" not in (b.text or "").lower():
                        submit_btn = b
                        break
                if submit_btn:
                    break

            if not submit_btn:
                return {"status": "MANUAL_REQUIRED", "reason": "Apply button not found in modal"}

            orig_handle = getattr(driver, "current_window_handle", None)
            before_handles = list(getattr(driver, "window_handles", []) or [])

            human_click(driver, submit_btn)

            # Wait briefly to detect whether clicking Apply opened an external company-portal tab
            new_handles = []
            deadline = time.time() + 4.0
            while time.time() < deadline:
                cur_handles = list(getattr(driver, "window_handles", []) or [])
                new_handles = [h for h in cur_handles if h not in before_handles]
                if new_handles:
                    break
                time.sleep(0.3)

            if new_handles or mode == "EXTERNAL_REDIRECT_BUTTON":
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

                self._handle_post_apply_popups(driver)
                saved_url = ext_url or source_url
                print_lg(
                    f"[InstahyreApplier] EXTERNAL '{title}' @ '{company}' ({job_id}) -> {saved_url} (external tab closed)."
                )
                self.tracker.record_state(
                    {
                        "platform": "instahyre",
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

            human_delay(1.2, 2.0, action="click")
            self._handle_post_apply_popups(driver)
            print_lg(f"[InstahyreApplier] SUBMITTED '{title}' @ '{company}' ({job_id}).")

            self.tracker.record_state(
                {
                    "platform": "instahyre",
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
                            run_id="instahyre_run",
                            platform="instahyre",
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
            if self.automation_bridge:
                try:
                    self.automation_bridge.dismiss_intervention()
                except Exception:
                    pass
