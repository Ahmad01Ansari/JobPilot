"""Authentication, session persistence, and password login for Internshala."""

from __future__ import annotations

import time
from typing import Any, Optional, Tuple

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from app.services.secrets_service import SecretsService
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.internshala.selectors import (
    DASHBOARD_URL,
    LOGIN_EMAIL_SELECTORS,
    LOGIN_PASSWORD_SELECTORS,
    LOGIN_SUBMIT_SELECTORS,
    LOGIN_URL,
)


class InternshalaAuth:
    """Handles Internshala session verification, password login, and CAPTCHA pause."""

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
    def is_captcha_or_challenge(driver: Any) -> bool:
        """Detect blocking Cloudflare or reCAPTCHA challenge gates."""
        title = (getattr(driver, "title", "") or "").lower()
        cur_url = (getattr(driver, "current_url", "") or "").lower()
        if "just a moment" in title or "attention required" in title:
            return True
        if "/login" not in cur_url:
            src = (getattr(driver, "page_source", "") or "").lower()
            if "performing security verification" in src or "verify you are human" in src:
                return True
        return False

    @staticmethod
    def is_logged_in(driver: Any) -> bool:
        """Return True when Internshala auth cookies or student dashboard controls are present."""
        cur_url = (getattr(driver, "current_url", "") or "").lower()
        if "/login" in cur_url or "/registration/" in cur_url:
            return False
        try:
            cookies = {c.get("name"): c.get("value") for c in (driver.get_cookies() or [])}
            if str(cookies.get("is_logged_in", "")).strip() == "1" and cookies.get("sessionToken"):
                return True
        except Exception:
            pass
        if "/student/dashboard" in cur_url or "/student/resume" in cur_url:
            try:
                if driver.find_elements(By.CSS_SELECTOR, "#personal_details_edit, .profile_icon, .student_dashboard"):
                    return True
            except Exception:
                pass
        return False

    def _get_credentials(self) -> Tuple[str, str]:
        """Fetch Internshala credentials from SecretsService without logging secrets."""
        email, password = self.secrets_service.get_platform_credentials("internshala")
        return (email or "").strip(), (password or "").strip()

    def _pause_for_human_verification(self, reason: str, timeout_s: int = 180) -> bool:
        """Pause cleanly via AutomationBridge until the user resolves a login or CAPTCHA gate."""
        print_lg(f"[InternshalaAuth] {reason}")
        if self.automation_bridge is not None:
            try:
                self.automation_bridge.request_intervention(
                    title="Internshala Verification Required",
                    message=reason,
                    platform="internshala",
                )
            except Exception:
                pass

        deadline = time.time() + timeout_s
        driver = self.browser.driver
        while time.time() < deadline:
            if self.is_logged_in(driver):
                return True
            time.sleep(2.0)
        return self.is_logged_in(driver)

    def ensure_logged_in(self) -> bool:
        """Verify existing session or perform automatic student login."""
        driver = self.browser.start()
        try:
            driver.get(DASHBOARD_URL)
            human_delay(2.0, 3.0, action="page_load")
        except Exception as e:
            print_lg(f"[InternshalaAuth] Navigation warning: {e}")

        if self.is_logged_in(driver):
            print_lg("[InternshalaAuth] Active authenticated session confirmed.")
            return True

        email, password = self._get_credentials()
        if not email or not password:
            return self._pause_for_human_verification(
                "Internshala credentials are not configured in Settings. Please log in manually in the browser window."
            )

        try:
            driver.get(LOGIN_URL)
            human_delay(1.8, 2.8, action="page_load")
        except Exception as e:
            print_lg(f"[InternshalaAuth] Login page load warning: {e}")

        if self.is_captcha_or_challenge(driver):
            if not self._pause_for_human_verification("Please complete the security check in the Internshala browser window."):
                return False

        try:
            email_el = None
            for sel in LOGIN_EMAIL_SELECTORS:
                found = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if found:
                    email_el = found[0]
                    break

            pwd_el = None
            for sel in LOGIN_PASSWORD_SELECTORS:
                found = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if found:
                    pwd_el = found[0]
                    break

            if not email_el or not pwd_el:
                return self._pause_for_human_verification(
                    "Could not locate Internshala login inputs. Please sign in manually in the browser."
                )

            email_el.clear()
            human_type(email_el, email)
            pwd_el.clear()
            human_type(pwd_el, password)

            submit_btn = None
            for sel in LOGIN_SUBMIT_SELECTORS:
                found = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if found:
                    submit_btn = found[0]
                    break
            if submit_btn:
                human_click(driver, submit_btn)
            else:
                pwd_el.submit()

            WebDriverWait(driver, 15).until(lambda d: self.is_logged_in(d) or self.is_captcha_or_challenge(d))
            if self.is_captcha_or_challenge(driver):
                return self._pause_for_human_verification(
                    "Please complete the CAPTCHA in the Internshala browser window."
                )

            if self.is_logged_in(driver):
                print_lg("[InternshalaAuth] Authenticated successfully via student login.")
                return True
        except Exception as e:
            print_lg(f"[InternshalaAuth] Automated login attempt did not complete: {e}")

        return self._pause_for_human_verification(
            "Please complete Internshala login in the open browser window."
        )
