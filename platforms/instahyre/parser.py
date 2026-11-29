"""DOM and HTML fixture parser for InstaHyre opportunity cards and modals."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

from selenium.webdriver.common.by import By

from app.services.security.url_validator import URLClassification, URLSecurityValidator


class InstahyreJobParser:
    """Extracts normalized job metadata and apply-mode signals from InstaHyre DOM."""

    @staticmethod
    def derive_job_id(company: str, title: str, href: Optional[str] = None) -> str:
        """Return a deterministic job ID from href or company+title."""
        if href:
            m = re.search(r"/job-(\d+)|[?&]opp_id=(\d+)|/(\d{4,})", href)
            if m:
                return next(g for g in m.groups() if g)
        digest = hashlib.sha256(f"{company.strip().lower()}|{title.strip().lower()}".encode("utf-8")).hexdigest()[:12]
        return f"ih_{digest}"

    @classmethod
    def parse_card(cls, card: Any) -> Dict[str, Any]:
        """Extract normalized opportunity fields from a `.employer-block` WebElement."""
        raw_text = (getattr(card, "text", "") or "").strip()
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]

        company = "Unknown"
        title = "Unknown Title"
        location = "India"
        experience_text = ""

        # Heuristic line parsing from InstaHyre .employer-block card text
        if lines:
            header = lines[0]
            if " - " in header:
                parts = header.split(" - ", 1)
                company = parts[0].strip() or company
                title = parts[1].strip() or title
            else:
                company = header
        if len(lines) > 1 and title == "Unknown Title":
            title = lines[1]

        for ln in lines:
            if re.search(r"\d+\s*-\s*\d+\s*years|\d+\+?\s*years", ln, re.I):
                experience_text = ln
            elif any(city in ln.lower() for city in ("bengaluru", "bangalore", "delhi", "mumbai", "hyderabad", "pune", "noida", "gurgaon", "chennai", "remote", "india")):
                if len(ln) < 80:
                    location = ln

        href = None
        try:
            links = card.find_elements(By.CSS_SELECTOR, "a#employer-profile-opportunity, a")
            for link in links:
                h = link.get_attribute("href")
                if h:
                    href = h
                    break
        except Exception:
            pass

        job_id = cls.derive_job_id(company, title, href)
        return {
            "platform": "instahyre",
            "job_id": job_id,
            "title": title,
            "company": company,
            "location": location,
            "experience_text": experience_text,
            "source_url": href or "https://www.instahyre.com/candidate/opportunities/?matching=true",
            "raw_text": raw_text,
        }

    @staticmethod
    def classify_modal_apply_mode(modal: Any) -> Dict[str, Optional[str]]:
        """Detect whether an open InstaHyre modal is Easy Apply, External Redirect, Already Applied, or External Link."""
        try:
            # 1. Inspect primary Apply / Sourced-Careers buttons inside the modal
            for btn in modal.find_elements(
                By.CSS_SELECTOR,
                "button.btn-primary, button[ng-click*='apply'], button.sourced-careers-apply",
            ):
                txt = (getattr(btn, "text", "") or "").strip().lower()
                cls_attr = (btn.get_attribute("class") or "").lower()
                inner_html = (btn.get_attribute("innerHTML") or "").lower()
                is_vis = getattr(btn, "is_displayed", lambda: True)()
                if not is_vis:
                    continue

                if "applied" in txt:
                    return {"mode": "ALREADY_APPLIED", "external_url": None}

                if (
                    "sourced-careers-apply" in cls_attr
                    or "external-link" in inner_html
                    or "company site" in txt
                    or "external" in txt
                ):
                    return {"mode": "EXTERNAL_REDIRECT_BUTTON", "external_url": None}

                if txt in ("apply", "easy apply", "apply now"):
                    return {"mode": "EASY_APPLY", "external_url": None}

            # 2. Only treat an action link whose text indicates applying externally as EXTERNAL
            links = modal.find_elements(By.CSS_SELECTOR, "a[href*='http']")
            for link in links:
                href = (link.get_attribute("href") or "").strip()
                txt = (getattr(link, "text", "") or "").strip().lower()
                if not href:
                    continue
                host = (urlsplit(href).hostname or "").lower()
                if host and "instahyre.com" not in host and any(k in txt for k in ("apply", "portal", "career")):
                    cls_res, _ = URLSecurityValidator.classify_url(href)
                    if cls_res != URLClassification.BLOCKED:
                        return {"mode": "EXTERNAL", "external_url": href}
        except Exception:
            pass
        return {"mode": "EASY_APPLY", "external_url": None}
