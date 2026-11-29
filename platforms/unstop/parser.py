"""DOM and HTML fixture parser for Unstop job cards and apply states."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, Optional
from urllib.parse import urlsplit

from selenium.webdriver.common.by import By

from app.services.security.url_validator import URLClassification, URLSecurityValidator


class UnstopJobParser:
    """Extracts normalized job metadata and apply-mode signals from Unstop DOM."""

    @staticmethod
    def derive_job_id(company: str, title: str, href: Optional[str] = None) -> str:
        """Return a deterministic job ID from Unstop job URL (trailing numeric id) or company+title."""
        if href:
            m = re.search(r"-(\d{5,})(?:[/?#]|$)|/jobs/(\d+)", href)
            if m:
                return next(g for g in m.groups() if g)
        digest = hashlib.sha256(f"{company.strip().lower()}|{title.strip().lower()}".encode("utf-8")).hexdigest()[:12]
        return f"us_{digest}"

    @classmethod
    def parse_card(cls, card: Any) -> Dict[str, Any]:
        """Extract normalized job fields from an Unstop `a[href*='/jobs/']` job card."""
        raw_text = (getattr(card, "text", "") or "").strip()
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]

        title = lines[0] if lines else "Unknown Title"
        company = lines[1] if len(lines) > 1 else "Unknown"
        location = "India"
        for ln in lines:
            low = ln.lower()
            if any(city in low for city in ("remote", "bengaluru", "bangalore", "delhi", "mumbai", "hyderabad", "pune", "noida", "gurgaon", "chennai", "in office", "hybrid")):
                if len(ln) < 70:
                    location = ln
                    break

        href = (card.get_attribute("href") or "").strip()
        job_id = cls.derive_job_id(company, title, href)
        return {
            "platform": "unstop",
            "job_id": job_id,
            "title": title,
            "company": company,
            "location": location,
            "source_url": href or "https://unstop.com/job?oppstatus=open",
            "raw_text": raw_text,
        }

    @staticmethod
    def classify_apply_mode(container: Any) -> Dict[str, Optional[str]]:
        """Detect whether an Unstop job detail page is Easy Apply, Already Applied, or External."""
        try:
            for btn in container.find_elements(By.CSS_SELECTOR, "#un-register-btn, .register_btn, button, a[class*='apply']"):
                txt = (getattr(btn, "text", "") or "").strip().lower()
                is_vis = getattr(btn, "is_displayed", lambda: True)()
                if not is_vis or not txt:
                    continue
                if txt in ("applied", "already applied", "registered") or "already applied" in txt:
                    return {"mode": "ALREADY_APPLIED", "external_url": None}
                if any(k in txt for k in ("company site", "external", "apply on company", "visit website")):
                    return {"mode": "EXTERNAL_REDIRECT_BUTTON", "external_url": None}
                if txt in ("apply", "apply now", "quick apply", "register", "submit application"):
                    return {"mode": "EASY_APPLY", "external_url": None}

            for link in container.find_elements(By.CSS_SELECTOR, "a[href*='http']"):
                href = (link.get_attribute("href") or "").strip()
                txt = (getattr(link, "text", "") or "").strip().lower()
                if not href:
                    continue
                host = (urlsplit(href).hostname or "").lower()
                if host and "unstop.com" not in host and any(k in txt for k in ("apply", "career", "portal")):
                    cls_res, _ = URLSecurityValidator.classify_url(href)
                    if cls_res != URLClassification.BLOCKED:
                        return {"mode": "EXTERNAL", "external_url": href}
        except Exception:
            pass
        return {"mode": "EASY_APPLY", "external_url": None}
