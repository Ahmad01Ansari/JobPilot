"""Authentication, session persistence, and OTP/login handling for Hirist."""

from __future__ import annotations

import time
from typing import Any, Optional, Tuple

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from app.services.secrets_service import SecretsService
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.hirist.selectors import (
    HOME_URL,
    LOGIN_IDENTIFIER_SELECTORS,
    LOGIN_PASSWORD_SELECTORS,
    MYPROFILE_URL,
)


class HiristAuth:
    """Handles Hirist session verification, OTP/password login, and human-in-the-loop pause."""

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
        src = (getattr(driver, "page_source", "") or "").lower()
        if "just a moment" in title or "attention required" in title:
            return True
        if "performing security verification" in src or "verify you are human" in src:
            return True
        return False

    @staticmethod
    def is_logged_in(driver: Any) -> bool:
        """Return True when Hirist auth cookies or /myprofile controls are present."""
        cur_url = (getattr(driver, "current_url", "") or "").lower()
        try:
            cookies = {c.get("name"): c.get("value") for c in (driver.get_cookies() or [])}
            for ck in ("hirist_seeker_enc", "HIRIST_CK1", "token", "access_token", "auth_token", "hirist_token", "session"):
                if cookies.get(ck):
                    return True
        except Exception:
            pass

        try:
            login_btns = [
                b for b in driver.find_elements(By.CSS_SELECTOR, "header button, nav button, button")
                if b.is_displayed() and (b.text or "").strip().lower() in ("login", "sign in")
            ]
            if "/myprofile" in cur_url and not login_btns:
                return True
        except Exception:
            pass
        return False

    def _get_credentials(self) -> Tuple[str, str]:
        """Fetch Hirist credentials from SecretsService without logging secrets."""
        email, password = self.secrets_service.get_platform_credentials("hirist")
        return (email or "").strip(), (password or "").strip()

    def _pause_for_human_verification(self, reason: str, timeout_s: int = 180) -> bool:
        """Pause cleanly via AutomationBridge until OTP/CAPTCHA/login completes."""
        print_lg(f"[HiristAuth] {reason}")
        if self.automation_bridge is not None:
            try:
                self.automation_bridge.request_intervention(
                    title="Hirist Verification Required",
                    message=reason,
                    platform="hirist",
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
        """Verify existing session or initiate login on Hirist."""
        driver = self.browser.start()
        try:
            driver.get(MYPROFILE_URL)
            human_delay(2.5, 3.5, action="page_load")
        except Exception as e:
            print_lg(f"[HiristAuth] Navigation warning: {e}")

        if self.is_logged_in(driver):
            print_lg("[HiristAuth] Active authenticated session confirmed.")
            return True

        email, password = self._get_credentials()
        if not email:
            return self._pause_for_human_verification(
                "Hirist credentials are not configured in Settings. Please sign in manually in the open browser."
            )

        try:
            driver.get(HOME_URL)
            human_delay(2.0, 3.0, action="page_load")
            for btn in driver.find_elements(By.CSS_SELECTOR, "button, a"):
                if btn.is_displayed() and (btn.text or "").strip().lower() == "login":
                    human_click(driver, btn)
                    human_delay(1.2, 1.8, action="open_login_modal")
                    break

            # Switch from OTP view to Password login view ("Use Password to Login")
            for el in driver.find_elements(By.XPATH, "//*[normalize-space(text())='Use Password to Login']"):
                try:
                    if el.is_displayed():
                        human_click(driver, el)
                        human_delay(1.0, 1.6, action="switch_to_password")
                        break
                except Exception:
                    continue

            id_el = None
            for sel in LOGIN_IDENTIFIER_SELECTORS:
                found = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if found:
                    id_el = found[0]
                    break

            pwd_el = None
            for sel in LOGIN_PASSWORD_SELECTORS:
                found = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if found:
                    pwd_el = found[0]
                    break

            if id_el and pwd_el:
                id_el.clear()
                human_type(id_el, email)
                pwd_el.clear()
                human_type(pwd_el, password)
                modal_scope = None
                for sel in ("[role='dialog']", ".MuiDialog-root", ".MuiDrawer-root"):
                    m_els = [m for m in driver.find_elements(By.CSS_SELECTOR, sel) if m.is_displayed()]
                    if m_els:
                        modal_scope = m_els[0]
                        break
                root = modal_scope or driver
                clicked_submit = False
                for btn in root.find_elements(By.CSS_SELECTOR, "button[type='submit'], button"):
                    txt = (btn.text or "").strip().lower()
                    if btn.is_displayed() and txt.startswith("login") and "recruiter" not in txt:
                        human_click(driver, btn)
                        clicked_submit = True
                        break
                if not clicked_submit:
                    pwd_el.send_keys(Keys.ENTER)
                human_delay(3.5, 4.5, action="submit_password")

            if self.is_logged_in(driver):
                print_lg("[HiristAuth] Authenticated successfully via password login.")
                return True
        except Exception as e:
            print_lg(f"[HiristAuth] Automated login step paused: {e}")

        return self._pause_for_human_verification(
            "Please enter the Hirist OTP / complete sign-in in the open browser window."
        )
