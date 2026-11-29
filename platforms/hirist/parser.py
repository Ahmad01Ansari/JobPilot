"""Job card and detail page parser for Hirist (hirist.tech)."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional

from selenium.webdriver.common.by import By


class HiristJobParser:
    """Extracts structured job metadata from Hirist search cards and detail pages."""

    @staticmethod
    def _extract_job_id(url: str, title: str, company: str) -> str:
        """Build a deterministic external job ID from Hirist job URL."""
        clean = (url or "").split("?")[0].rstrip("/")
        match = re.search(r"-(\d{5,})$", clean)
        if match:
            return f"hirist_{match.group(1)}"
        raw = f"{title}|{company}|{clean}".encode("utf-8")
        return f"hirist_{hashlib.sha1(raw).hexdigest()[:12]}"

    @classmethod
    def parse_link(cls, link_el: Any) -> Optional[Dict[str, Any]]:
        """Extract summary metadata from an `a[href*='/j/']` listing link and its card container."""
        try:
            url = (link_el.get_attribute("href") or "").strip()
            raw_text = (link_el.text or "").strip()
            if not url or "/j/" not in url or not raw_text:
                return None

            lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
            headline = lines[0] if lines else raw_text
            company = "Unknown Company"
            title = headline
            if " - " in headline:
                parts = headline.split(" - ", 1)
                if len(parts[0]) <= 45 and len(parts[1]) >= 4:
                    company = parts[0].strip()
                    title = parts[1].strip()

            location = "India"
            for ln in lines[1:]:
                if not re.search(r"\b\d+\s*-\s*\d+\s*yrs?\b|\bLPA\b|\bPosted\b", ln, re.I):
                    location = ln
                    break

            job_id = cls._extract_job_id(url, title, company)
            return {
                "job_id": job_id,
                "title": title,
                "company": company,
                "location": location,
                "url": url,
                "platform": "hirist",
            }
        except Exception:
            return None

    @classmethod
    def parse_detail(cls, driver: Any, summary: Dict[str, Any]) -> Dict[str, Any]:
        """Enrich job summary dictionary with full description and skill chips."""
        data = dict(summary)
        try:
            h1_els = driver.find_elements(By.CSS_SELECTOR, "h1")
            if h1_els and (h1_els[0].text or "").strip():
                h1_txt = h1_els[0].text.strip()
                if " - " in h1_txt and data.get("company") == "Unknown Company":
                    c, t = h1_txt.split(" - ", 1)
                    data["company"] = c.strip()
                    data["title"] = t.strip()

            body_text = ""
            for sel in ("main", "[class*='description' i]", "[class*='job-detail' i]", "article", "body"):
                els = driver.find_elements(By.CSS_SELECTOR, sel)
                if els and (els[0].text or "").strip():
                    body_text = els[0].text.strip()
                    break
            if body_text:
                data["description"] = body_text[:6000]

            _NON_SKILL_BADGES = {
                "may work from home",
                "work from home",
                "women candidates preferred",
                "diversity inclusive",
                "walk-in",
                "immediate joiner",
            }
            skills: List[str] = []
            for el in driver.find_elements(By.CSS_SELECTOR, ".MuiChip-label, [class*='skill' i] span, [class*='tag' i]"):
                txt = (el.text or "").strip()
                if (
                    2 <= len(txt) <= 40
                    and txt.lower() not in _NON_SKILL_BADGES
                    and txt not in skills
                    and not txt.startswith("+")
                ):
                    skills.append(txt)
            if skills:
                data["skills"] = skills[:20]
        except Exception:
            pass
        return data
