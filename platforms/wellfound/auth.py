"""Authentication, session persistence, and challenge pause handling for Wellfound."""

from __future__ import annotations

from typing import Any, Optional, Tuple

from selenium.webdriver.common.by import By

from app.services.secrets_service import SecretsService
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.wellfound.selectors import (
    JOBS_URL,
    LOGIN_EMAIL_SELECTORS,
    LOGIN_PASSWORD_SELECTORS,
    LOGIN_SUBMIT_SELECTORS,
    LOGIN_URL,
)


class WellfoundAuth:
    """Handles Wellfound session verification, credential login, and human-in-the-loop challenges."""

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
        """Detect active Cloudflare/DataDome/CAPTCHA blocking gates (not passive login scripts)."""
        title = (getattr(driver, "title", "") or "").lower()
        cur_url = (getattr(driver, "current_url", "") or "").lower()
        if "just a moment" in title or "attention required" in title or "captcha-delivery" in cur_url:
            return True
        if "/login" not in cur_url:
            src = (getattr(driver, "page_source", "") or "").lower()
            if "performing security verification" in src or "verify you are human" in src:
                return True
        return False

    @staticmethod
    def is_logged_in(driver: Any) -> bool:
        """Return True if the current Wellfound session is authenticated."""
        cur_url = (getattr(driver, "current_url", "") or "").lower()
        if "/login" in cur_url or "/signup" in cur_url:
            return False
        if any(seg in cur_url for seg in ("/jobs", "/profile")):
            try:
                if driver.find_elements(By.CSS_SELECTOR, "[data-test='UserMenu'], [data-test='CandidateLeftNav']"):
                    return True
            except Exception:
                pass
            return "wellfound.com" in cur_url
        return False

    @staticmethod
    def _find_first_visible(driver: Any, selectors: list[str]) -> Optional[Any]:
        for sel in selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None

    def _pause_for_human_challenge(self, reason: str) -> None:
        print_lg(f"[WellfoundAuth] Challenge detected: {reason}")
        if self.automation_bridge and hasattr(self.automation_bridge, "handle_intervention"):
            try:
                from app.services.automation_events import InterventionType

                self.automation_bridge.handle_intervention(
                    InterventionType.CAPTCHA_DETECTED,
                    message=reason,
                    platform="wellfound",
                )
            except Exception:
                pass

    def _get_credentials(self) -> Tuple[Optional[str], Optional[str]]:
        return self.secrets_service.get_platform_credentials("wellfound")

    def ensure_authenticated(self, wait_timeout: int = 120) -> bool:
        """Verify existing session or sign in with stored SecretsService credentials."""
        driver = self.browser.start()
        driver.get(JOBS_URL)
        human_delay(2.5, 4.0, action="page_load")

        if self.is_cloudflare_or_captcha(driver):
            self._pause_for_human_challenge(
                "Security challenge detected on Wellfound. Please complete verification in the browser."
            )

        if self.is_logged_in(driver):
            print_lg("[WellfoundAuth] Active authenticated session confirmed.")
            return True

        driver.get(LOGIN_URL)
        human_delay(2.0, 3.5, action="page_load")

        email, password = self._get_credentials()
        if not email or not password:
            print_lg("[WellfoundAuth] No stored Wellfound credentials found in SecretsService.")
            return False

        email_el = self._find_first_visible(driver, LOGIN_EMAIL_SELECTORS)
        pwd_el = self._find_first_visible(driver, LOGIN_PASSWORD_SELECTORS)
        submit_el = self._find_first_visible(driver, LOGIN_SUBMIT_SELECTORS)
        if not email_el or not pwd_el or not submit_el:
            print_lg("[WellfoundAuth] Login form fields not found on Wellfound /login.")
            return False

        human_type(email_el, email)
        human_delay(0.4, 0.8, action="type")
        human_type(pwd_el, password)
        human_delay(0.4, 0.8, action="type")
        human_click(driver, submit_el)
        human_delay(4.0, 6.0, action="page_load")

        if self.is_cloudflare_or_captcha(driver):
            self._pause_for_human_challenge(
                "Wellfound requested security verification after login. Complete it in the browser."
            )
            human_delay(2.0, 3.0, action="page_load")

        if self.is_logged_in(driver):
            print_lg("[WellfoundAuth] Login successful; session cookies persisted.")
            return True

        print_lg(f"[WellfoundAuth] Login did not reach authenticated page (url={driver.current_url}).")
        return False
