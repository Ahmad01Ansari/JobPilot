"""Job card and detail page parser for Internshala."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional

from selenium.webdriver.common.by import By

from platforms.internshala.selectors import JOB_TITLE_LINK_SELECTORS


class InternshalaJobParser:
    """Extracts structured job metadata from Internshala listing cards and detail pages."""

    @staticmethod
    def _extract_job_id(url: str, title: str, company: str) -> str:
        """Build a deterministic external job ID from Internshala job URL or fallback hash."""
        clean = (url or "").split("?")[0].rstrip("/")
        match = re.search(r"(\d{6,})$", clean)
        if match:
            return f"internshala_{match.group(1)}"
        slug = clean.split("/")[-1] if clean else ""
        if slug and len(slug) > 8:
            digest = hashlib.sha1(slug.encode("utf-8")).hexdigest()[:12]
            return f"internshala_{digest}"
        raw = f"{title}|{company}|{clean}".encode("utf-8")
        return f"internshala_{hashlib.sha1(raw).hexdigest()[:12]}"

    @classmethod
    def parse_card(cls, card: Any) -> Optional[Dict[str, Any]]:
        """Extract summary metadata from one `.individual_internship` card element."""
        try:
            url = ""
            title = ""
            for sel in JOB_TITLE_LINK_SELECTORS:
                links = card.find_elements(By.CSS_SELECTOR, sel)
                if links:
                    link = links[0]
                    url = (link.get_attribute("href") or "").strip()
                    title = (link.text or link.get_attribute("title") or "").strip()
                    if url and title:
                        break

            if not url or not title:
                return None

            company = ""
            for sel in (".company-name", ".company_name", "p.company-name", ".heading_6.company_name"):
                els = card.find_elements(By.CSS_SELECTOR, sel)
                if els and (els[0].text or "").strip():
                    company = els[0].text.strip()
                    break

            location = ""
            for sel in (".locations span a", ".locations a", ".location_link", "#location_names"):
                els = card.find_elements(By.CSS_SELECTOR, sel)
                if els and (els[0].text or "").strip():
                    location = ", ".join(e.text.strip() for e in els if (e.text or "").strip())
                    break

            salary = ""
            for sel in (".stipend", ".salary", ".desktop-text"):
                els = card.find_elements(By.CSS_SELECTOR, sel)
                if els and (els[0].text or "").strip():
                    salary = els[0].text.strip()
                    break

            job_id = cls._extract_job_id(url, title, company)
            return {
                "job_id": job_id,
                "title": title,
                "company": company or "Unknown Company",
                "location": location or "India",
                "salary": salary,
                "url": url,
                "platform": "internshala",
            }
        except Exception:
            return None

    @classmethod
    def parse_detail(cls, driver: Any, summary: Dict[str, Any]) -> Dict[str, Any]:
        """Enrich job summary dictionary with description, skills, and apply-type signals."""
        data = dict(summary)
        try:
            desc_parts: List[str] = []
            for sel in (".internship_details", ".text-container", ".about_job", ".job-description"):
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    txt = (el.text or "").strip()
                    if txt:
                        desc_parts.append(txt)
            if desc_parts:
                data["description"] = "\n".join(desc_parts)[:6000]

            skills: List[str] = []
            for el in driver.find_elements(By.CSS_SELECTOR, ".round_tabs_container .round_tabs, .skills_container .round_tabs"):
                txt = (el.text or "").strip()
                if txt and txt not in skills:
                    skills.append(txt)
            if skills:
                data["skills"] = skills
        except Exception:
            pass
        return data
