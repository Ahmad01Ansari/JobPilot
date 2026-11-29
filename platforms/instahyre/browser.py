"""Isolated persistent Chrome session manager for InstaHyre."""

from __future__ import annotations

import os
from typing import Any, Optional

from modules.browser_lock import cleanup_stale_profile_locks
from modules.helpers import print_lg
from modules.open_chrome import ensure_ssl_certificates, find_chrome_executable, get_installed_chrome_major_version
from modules.stealth import apply_stealth_to_driver


def get_default_instahyre_profile_dir() -> str:
    """Return persistent Chrome profile directory for InstaHyre."""
    return os.path.expanduser("~/.jobpilot-instahyre-profile")


class InstahyreBrowser:
    """Manages an isolated, visible Chrome session with persistent cookies for InstaHyre."""

    def __init__(
        self,
        profile_dir: Optional[str] = None,
        headless: bool = False,
    ):
        self.profile_dir = profile_dir or get_default_instahyre_profile_dir()
        # InstaHyre serves Cloudflare challenges to headless Chrome; default to visible mode.
        self.headless = bool(headless)
        self.driver: Optional[Any] = None

    def start(self) -> Any:
        """Launch or reuse the Chrome WebDriver instance."""
        if self.driver is not None:
            return self.driver

        ensure_ssl_certificates()
        os.makedirs(self.profile_dir, exist_ok=True)
        cleanup_stale_profile_locks(self.profile_dir)

        import undetected_chromedriver as uc

        opts = uc.ChromeOptions()
        opts.add_argument("--window-size=1440,900")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-popup-blocking")
        if self.headless:
            opts.add_argument("--headless=new")

        chrome_ver = get_installed_chrome_major_version()
        chrome_path = find_chrome_executable()
        kwargs: dict[str, Any] = {"options": opts, "user_data_dir": self.profile_dir}
        if chrome_ver:
            kwargs["version_main"] = chrome_ver
        if chrome_path:
            kwargs["browser_executable_path"] = chrome_path

        self.driver = uc.Chrome(**kwargs)
        try:
            apply_stealth_to_driver(self.driver)
        except Exception:
            pass
        print_lg(f"[InstahyreBrowser] Started Chrome with profile: {self.profile_dir}")
        return self.driver

    def close(self) -> None:
        """Close the browser cleanly."""
        if self.driver is not None:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
