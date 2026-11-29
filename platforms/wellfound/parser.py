"""DOM and HTML fixture parser for Wellfound job cards and apply states."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, Optional
from urllib.parse import urlsplit

from selenium.webdriver.common.by import By

from app.services.security.url_validator import URLClassification, URLSecurityValidator


class WellfoundJobParser:
    """Extracts normalized job metadata and apply-mode signals from Wellfound DOM."""

    @staticmethod
    def derive_job_id(company: str, title: str, href: Optional[str] = None) -> str:
        """Return a deterministic job ID from Wellfound job URL or company+title."""
        if href:
            m = re.search(r"/jobs/(\d+)", href)
            if m:
                return m.group(1)
        digest = hashlib.sha256(f"{company.strip().lower()}|{title.strip().lower()}".encode("utf-8")).hexdigest()[:12]
        return f"wf_{digest}"

    @classmethod
    def parse_card(cls, card: Any) -> Dict[str, Any]:
        """Extract normalized job fields from a `[data-test='StartupResult']` card or job link."""
        raw_text = (getattr(card, "text", "") or "").strip()
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]

        company = lines[0] if lines else "Unknown"
        title = "Unknown Title"
        location = "Remote"
        href: Optional[str] = None

        try:
            links = card.find_elements(By.CSS_SELECTOR, "a[href*='/jobs/']")
            for link in links:
                h = (link.get_attribute("href") or "").strip()
                if not h or any(x in h for x in ("/home", "/applications", "/messages", "/starred", "/hidden")):
                    continue
                href = h
                link_lines = [ln.strip() for ln in (getattr(link, "text", "") or "").splitlines() if ln.strip()]
                if link_lines:
                    title = link_lines[0]
                break
        except Exception:
            pass

        if title == "Unknown Title" and len(lines) > 1:
            title = lines[1]

        for ln in lines:
            low = ln.lower()
            if any(city in low for city in ("remote", "bengaluru", "bangalore", "delhi", "mumbai", "hyderabad", "pune", "india", "usa", "san francisco", "new york")):
                if len(ln) < 70:
                    location = ln
                    break

        job_id = cls.derive_job_id(company, title, href)
        return {
            "platform": "wellfound",
            "job_id": job_id,
            "title": title,
            "company": company,
            "location": location,
            "source_url": href or "https://wellfound.com/jobs",
            "raw_text": raw_text,
        }

    @staticmethod
    def classify_apply_mode(container: Any) -> Dict[str, Optional[str]]:
        """Detect whether a Wellfound job detail/modal is Easy Apply, Already Applied, or External."""
        try:
            for btn in container.find_elements(By.CSS_SELECTOR, "button[data-test='Button'], button[type='submit'], button"):
                txt = (getattr(btn, "text", "") or "").strip().lower()
                is_vis = getattr(btn, "is_displayed", lambda: True)()
                if not is_vis:
                    continue
                if txt in ("applied", "application sent") or "already applied" in txt:
                    return {"mode": "ALREADY_APPLIED", "external_url": None}
                if any(k in txt for k in ("company site", "external", "apply externally")):
                    return {"mode": "EXTERNAL_REDIRECT_BUTTON", "external_url": None}
                if txt in ("apply", "apply now", "send application"):
                    return {"mode": "EASY_APPLY", "external_url": None}

            for link in container.find_elements(By.CSS_SELECTOR, "a[href*='http']"):
                href = (link.get_attribute("href") or "").strip()
                txt = (getattr(link, "text", "") or "").strip().lower()
                if not href:
                    continue
                host = (urlsplit(href).hostname or "").lower()
                if host and "wellfound.com" not in host and "angel.co" not in host and any(k in txt for k in ("apply", "career", "portal")):
                    cls_res, _ = URLSecurityValidator.classify_url(href)
                    if cls_res != URLClassification.BLOCKED:
                        return {"mode": "EXTERNAL", "external_url": href}
        except Exception:
            pass
        return {"mode": "EASY_APPLY", "external_url": None}
