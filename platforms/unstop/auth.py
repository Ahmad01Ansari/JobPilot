"""Authentication, session persistence, and password login for Unstop."""

from __future__ import annotations

import time
from typing import Any, Optional, Tuple

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from app.services.secrets_service import SecretsService
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.unstop.selectors import (
    HOME_URL,
    LOGIN_EMAIL_SELECTORS,
    LOGIN_PASSWORD_SELECTORS,
    LOGIN_SUBMIT_SELECTORS,
    LOGIN_URL,
    LOGIN_WITH_PASSWORD_SELECTORS,
)


class UnstopAuth:
    """Handles Unstop session verification, Login-with-Password flow, and CAPTCHA pause."""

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
        """Detect blocking Cloudflare/reCAPTCHA challenge gates."""
        title = (getattr(driver, "title", "") or "").lower()
        cur_url = (getattr(driver, "current_url", "") or "").lower()
        if "just a moment" in title or "attention required" in title:
            return True
        if "/auth/login" not in cur_url:
            src = (getattr(driver, "page_source", "") or "").lower()
            if "performing security verification" in src or "verify you are human" in src:
                return True
        return False

    @staticmethod
    def is_logged_in(driver: Any) -> bool:
        """Return True only when Unstop auth cookies or logged-in user controls are present."""
        cur_url = (getattr(driver, "current_url", "") or "").lower()
        if "/auth/" in cur_url:
            return False
        try:
            # Unauthenticated header shows Login button or Enter Email prompt
            for el in driver.find_elements(
                By.CSS_SELECTOR,
                "a[href*='/auth/login'], input#email, input[placeholder*='Enter Email'], header button, header a",
            ):
                if not el.is_displayed():
                    continue
                txt = (el.text or "").strip().lower()
                if el.tag_name.lower() == "input" or txt in ("login", "sign in", "login / signup"):
                    return False
        except Exception:
            pass
        try:
            cookies = {c.get("name", "").lower() for c in (driver.get_cookies() or [])}
            if any(k in cookies for k in ("access_token", "token", "auth_token", "unstop_token", "remember_web", "jwt")):
                return True
        except Exception:
            pass
        try:
            if driver.find_elements(By.CSS_SELECTOR, "a[href*='/u/'], [class*='user_avatar'], [class*='profile_pic']"):
                return True
        except Exception:
            pass
        return False

    @staticmethod
    def _find_visible(driver: Any, selectors: list[str]) -> Optional[Any]:
        for sel in selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None

    def _pause_for_human_challenge(self, reason: str) -> None:
        print_lg(f"[UnstopAuth] Challenge/Verification required: {reason}")
        if self.automation_bridge and hasattr(self.automation_bridge, "handle_intervention"):
            try:
                from app.services.automation_events import InterventionType

                self.automation_bridge.handle_intervention(
                    InterventionType.CAPTCHA_DETECTED,
                    message=reason,
                    platform="unstop",
                )
            except Exception:
                pass

    def _get_credentials(self) -> Tuple[Optional[str], Optional[str]]:
        return self.secrets_service.get_platform_credentials("unstop")

    def ensure_authenticated(self, wait_timeout: int = 120) -> bool:
        """Verify existing Unstop session or sign in via 'Login with Password' (no OTP)."""
        driver = self.browser.start()
        driver.get(HOME_URL)
        human_delay(2.5, 4.0, action="page_load")

        if self.is_logged_in(driver):
            print_lg("[UnstopAuth] Active authenticated session confirmed.")
            return True

        driver.get(LOGIN_URL)
        try:
            WebDriverWait(driver, 15).until(
                lambda d: self._find_visible(d, LOGIN_EMAIL_SELECTORS) is not None
                or "/auth/" not in (d.current_url or "").lower()
            )
        except Exception:
            pass
        human_delay(0.8, 1.4, action="page_load")

        if self.is_logged_in(driver):
            print_lg("[UnstopAuth] Active authenticated session confirmed.")
            return True

        email, password = self._get_credentials()
        if not email or not password:
            print_lg("[UnstopAuth] No stored Unstop credentials found in SecretsService.")
            return False

        # Always select "Login with Password" (no OTP required)
        lwp_btn = self._find_visible(driver, LOGIN_WITH_PASSWORD_SELECTORS)
        if not lwp_btn:
            for b in driver.find_elements(By.CSS_SELECTOR, "button"):
                if b.is_displayed() and "login with password" in (b.text or "").lower():
                    lwp_btn = b
                    break
        if lwp_btn:
            human_click(driver, lwp_btn)
            try:
                WebDriverWait(driver, 8).until(
                    lambda d: self._find_visible(d, LOGIN_PASSWORD_SELECTORS) is not None
                )
            except Exception:
                pass
            human_delay(0.5, 0.9, action="click")

        email_el = self._find_visible(driver, LOGIN_EMAIL_SELECTORS)
        pwd_el = self._find_visible(driver, LOGIN_PASSWORD_SELECTORS)
        if email_el and pwd_el:
            email_el.click()
            human_type(email_el, email)
            human_delay(0.3, 0.6, action="type")
            pwd_el.click()
            human_type(pwd_el, password)
            human_delay(0.4, 0.7, action="type")

            try:
                driver.execute_script(
                    """
                    for (const el of [arguments[0], arguments[1]]) {
                        el.dispatchEvent(new Event('input', {bubbles: true}));
                        el.dispatchEvent(new Event('change', {bubbles: true}));
                        el.dispatchEvent(new Event('blur', {bubbles: true}));
                    }
                    """,
                    email_el,
                    pwd_el,
                )
            except Exception:
                pass

            submit_el = self._find_visible(driver, LOGIN_SUBMIT_SELECTORS)
            if submit_el:
                human_click(driver, submit_el)
                human_delay(4.0, 6.0, action="page_load")
        else:
            print_lg("[UnstopAuth] Email or Password input not visible on Unstop /auth/login; waiting for manual login.")

        if "/auth/login" in (driver.current_url or "").lower():
            # Unstop login is protected by reCAPTCHA; pause for one-time human completion if needed
            self._pause_for_human_challenge(
                "Unstop requires one-time reCAPTCHA/login completion in the visible browser. "
                "Complete it once and cookies will persist."
            )
            deadline = time.time() + max(10, min(wait_timeout, 120))
            while time.time() < deadline:
                if "/auth/login" not in (driver.current_url or "").lower():
                    break
                time.sleep(1.5)

        if self.is_logged_in(driver):
            print_lg("[UnstopAuth] Login successful; session cookies persisted.")
            return True

        print_lg(f"[UnstopAuth] Login did not reach authenticated page (url={driver.current_url}).")
        return False
