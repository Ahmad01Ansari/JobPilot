"""Authentication and Cloudflare/CAPTCHA gate handler for InstaHyre."""

from __future__ import annotations

import time
from typing import Any, Optional

from selenium.webdriver.common.by import By

from app.services.secrets_service import SecretsService
from modules.human_behavior import human_click, human_delay, human_type
from modules.helpers import print_lg
from platforms.instahyre.selectors import (
    CLOUDFLARE_TITLE_HINTS,
    LOGGED_IN_URL_HINTS,
    LOGIN_EMAIL_SELECTORS,
    LOGIN_PASSWORD_SELECTORS,
    LOGIN_SUBMIT_SELECTORS,
    LOGIN_URL,
    OPPORTUNITIES_URL,
)


class InstahyreAuth:
    """Handles session detection, automated credential login, and human CAPTCHA fallback."""

    def __init__(
        self,
        browser: Any,
        secrets_service: Optional[SecretsService] = None,
        automation_bridge: Optional[Any] = None,
    ):
        self.browser = browser
        self.secrets_service = secrets_service or SecretsService()
        self.automation_bridge = automation_bridge

    @staticmethod
    def is_cloudflare_or_captcha(driver: Any) -> bool:
        """Return True if Cloudflare or Turnstile challenge is blocking the page."""
        try:
            title = (driver.title or "").lower()
            if any(hint in title for hint in CLOUDFLARE_TITLE_HINTS):
                return True
            src = (driver.page_source or "").lower()
            return "performing security verification" in src or "cf-turnstile" in src
        except Exception:
            return False

    @staticmethod
    def is_logged_in(driver: Any) -> bool:
        """Return True when currently on an authenticated InstaHyre candidate route."""
        try:
            url = (driver.current_url or "").lower()
            if "/login" in url:
                return False
            if any(hint in url for hint in LOGGED_IN_URL_HINTS):
                # Double-check login inputs aren't rendered inline
                email_els = driver.find_elements(By.CSS_SELECTOR, LOGIN_EMAIL_SELECTORS[0])
                if not any(el.is_displayed() for el in email_els):
                    return True
            return False
        except Exception:
            return False

    def _wait_out_captcha_if_needed(self, driver: Any, timeout: int = 120) -> bool:
        """Pause and emit human intervention only if Cloudflare/CAPTCHA blocks automation."""
        if not self.is_cloudflare_or_captcha(driver):
            return True

        print_lg("[InstahyreAuth] Cloudflare/CAPTCHA challenge detected. Pausing for human verification...")
        if self.automation_bridge:
            try:
                from app.services.automation_events import AutomationInterventionEvent, InterventionType

                self.automation_bridge.reset_captcha_status()
                self.automation_bridge.handle_intervention(
                    AutomationInterventionEvent(
                        run_id="instahyre_auth",
                        platform="instahyre",
                        intervention_type=InterventionType.CAPTCHA_DETECTED,
                        message="InstaHyre requires Cloudflare/CAPTCHA verification in Chrome.",
                        action_url=driver.current_url,
                    )
                )
            except Exception:
                pass

        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.automation_bridge and self.automation_bridge.is_captcha_cancelled_by_user():
                return False
            if not self.is_cloudflare_or_captcha(driver):
                if self.automation_bridge:
                    try:
                        self.automation_bridge.dismiss_intervention()
                    except Exception:
                        pass
                return True
            time.sleep(1.5)
        return False

    def ensure_authenticated(self, max_wait_seconds: int = 120) -> bool:
        """Verify active session or log in automatically using SecretsService credentials."""
        driver = self.browser.driver or self.browser.start()
        driver.get(OPPORTUNITIES_URL)
        human_delay(2.5, 4.0, action="page_load")

        if not self._wait_out_captcha_if_needed(driver, timeout=max_wait_seconds):
            return False

        if self.is_logged_in(driver):
            print_lg("[InstahyreAuth] Active authenticated session confirmed.")
            return True

        email, password = self.secrets_service.get_platform_credentials("instahyre")
        if not email or not password:
            print_lg("[InstahyreAuth] Missing InstaHyre credentials in SecretsService.")
            return False

        if "/login" not in (driver.current_url or "").lower():
            driver.get(LOGIN_URL)
            human_delay(2.0, 3.5, action="page_load")
            if not self._wait_out_captcha_if_needed(driver, timeout=max_wait_seconds):
                return False

        email_el = self._find_first_visible(driver, LOGIN_EMAIL_SELECTORS)
        pass_el = self._find_first_visible(driver, LOGIN_PASSWORD_SELECTORS)
        submit_el = self._find_first_visible(driver, LOGIN_SUBMIT_SELECTORS)

        if not (email_el and pass_el and submit_el):
            print_lg("[InstahyreAuth] Login form elements not found on page.")
            return self.is_logged_in(driver)

        human_type(email_el, email)
        human_delay(0.4, 0.9, action="typing")
        human_type(pass_el, password)
        human_delay(0.5, 1.0, action="click")
        human_click(driver, submit_el)
        human_delay(4.0, 6.0, action="page_load")

        if not self._wait_out_captcha_if_needed(driver, timeout=max_wait_seconds):
            return False

        ok = self.is_logged_in(driver)
        if ok:
            print_lg("[InstahyreAuth] Automated credential login succeeded.")
        else:
            print_lg(f"[InstahyreAuth] Login did not reach candidate dashboard (url={driver.current_url}).")
        return ok

    @staticmethod
    def _find_first_visible(driver: Any, selectors: tuple[str, ...]) -> Optional[Any]:
        for sel in selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None
