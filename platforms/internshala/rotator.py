"""Main orchestrator for Internshala automation (Profile Setup + Keyword-Driven Job Apply)."""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

from modules.config_loader import get_platform
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from modules.tracker import ApplicationTracker
from platforms.internshala.applier import InternshalaApplier
from platforms.internshala.auth import InternshalaAuth
from platforms.internshala.browser import InternshalaBrowser
from platforms.internshala.parser import InternshalaJobParser
from platforms.internshala.profile_sync import InternshalaProfileSync
from platforms.internshala.selectors import (
    EXPERIENCE_FILTER_INPUT_SELECTORS,
    EXPERIENCE_FILTER_OPTION_SELECTORS,
    JOB_CARD_SELECTORS,
    JOBS_BASE_URL,
    PAGINATION_NEXT_SELECTORS,
    PROFILE_FILTER_INPUT_SELECTORS,
    PROFILE_FILTER_OPTION_SELECTORS,
    SEARCH_INPUT_SELECTORS,
    SEARCH_SUBMIT_SELECTORS,
)


class InternshalaRotator:
    """Runs Internshala in either 'setup_profile' or 'apply_jobs' mode."""

    NEGATIVE_TITLE_KEYWORDS = (
        "sales",
        "telecaller",
        "business development",
        "shopify",
        "wordpress",
        "salesforce",
        "flutter",
        "android",
        "frontend",
        "civil",
        "mechanical",
        "design engineer",
        "graphic",
        "content writer",
        "hr ",
        "human resources",
        "recruiter",
        "marketing",
        "finance",
        "accountant",
        "assessor",
        "merchandiser",
        "counsellor",
        "counselor",
        "delivery",
        "technician",
        "steward",
        "welder",
        "medical",
    )

    def __init__(
        self,
        browser: Optional[InternshalaBrowser] = None,
        tracker: Optional[ApplicationTracker] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        cfg = get_platform("internshala", user_id=user_id) or {}
        self.user_id = int(user_id or 1)
        self.browser = browser or InternshalaBrowser(headless=False)
        self.tracker = tracker or ApplicationTracker(user_id=self.user_id)
        self.automation_bridge = automation_bridge
        self.auth = InternshalaAuth(self.browser, automation_bridge=automation_bridge)
        self.profile_sync = InternshalaProfileSync(self.browser, self.auth, user_id=self.user_id)
        self.applier = InternshalaApplier(
            self.browser,
            tracker=self.tracker,
            automation_bridge=automation_bridge,
            apply_mode=str(cfg.get("apply_mode", "easy_apply_only")),
            pause_before_submit=bool(cfg.get("pause_before_submit", False)),
            user_id=self.user_id,
        )

    @classmethod
    def _is_relevant_job(
        cls,
        title: str,
        search_terms: List[str],
        neg_words: Optional[List[str]] = None,
    ) -> tuple[bool, str]:
        """Validate job title strictly against the active user's search_terms and exclusions."""
        from platforms.jd_matcher import is_title_relevant_for_user

        return is_title_relevant_for_user(
            title=title,
            search_terms=search_terms,
            user_bad_words=neg_words,
        )

    @staticmethod
    def _find_visible(driver: Any, selectors: List[str]) -> Optional[Any]:
        """Return first displayed element matching any CSS selector."""
        for sel in selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None

    @classmethod
    def _apply_experience_filter(cls, driver: Any, years_exp: str) -> None:
        """Select Years of experience in the sidebar Chosen filter when available."""
        if not years_exp:
            return
        exp_inp = cls._find_visible(driver, EXPERIENCE_FILTER_INPUT_SELECTORS)
        if not exp_inp:
            return
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", exp_inp)
            human_click(driver, exp_inp)
            human_delay(0.4, 0.8, action="open_exp_filter")
            options = driver.find_elements(By.CSS_SELECTOR, EXPERIENCE_FILTER_OPTION_SELECTORS[0])
            target_tok = "fresher" if str(years_exp).strip() in ("0", "0.0") else str(years_exp).strip().split(".")[0]
            for opt in options:
                txt = (opt.text or "").lower()
                if opt.is_displayed() and (target_tok in txt or ("1" in target_tok and "1 year" in txt)):
                    human_click(driver, opt)
                    human_delay(1.2, 1.8, action="apply_exp_filter")
                    return
            exp_inp.send_keys(Keys.ESCAPE)
        except Exception:
            pass

    @classmethod
    def _search_via_ui(cls, driver: Any, keyword: str, years_exp: str = "") -> bool:
        """Navigate to /jobs/ and search via Profile filter or sidebar Search input (no URL manipulation)."""
        try:
            driver.get(JOBS_BASE_URL)
            human_delay(2.0, 3.0, action="page_load")

            # 1. Try Profile Chosen dropdown first (e.g., 'AI Agent Development', 'Python', 'Automation')
            prof_inp = cls._find_visible(driver, PROFILE_FILTER_INPUT_SELECTORS)
            if prof_inp:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", prof_inp)
                human_click(driver, prof_inp)
                prof_inp.send_keys(Keys.CONTROL, "a")
                prof_inp.send_keys(Keys.BACKSPACE)
                human_type(prof_inp, keyword)
                human_delay(0.8, 1.4, action="filter_dropdown")

                opts = [
                    o for o in driver.find_elements(By.CSS_SELECTOR, PROFILE_FILTER_OPTION_SELECTORS[0])
                    if o.is_displayed() and "no results" not in (o.text or "").lower()
                ]
                if opts:
                    human_click(driver, opts[0])
                    human_delay(2.0, 3.0, action="profile_filter_apply")
                    cls._apply_experience_filter(driver, years_exp)
                    return True
                prof_inp.send_keys(Keys.ESCAPE)

            # 2. Fallback to sidebar Search input (#keywords) + magnifying glass button
            kw_inp = cls._find_visible(driver, SEARCH_INPUT_SELECTORS)
            if kw_inp:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", kw_inp)
                human_click(driver, kw_inp)
                kw_inp.send_keys(Keys.CONTROL, "a")
                kw_inp.send_keys(Keys.BACKSPACE)
                human_type(kw_inp, keyword)
                search_btn = cls._find_visible(driver, SEARCH_SUBMIT_SELECTORS)
                if search_btn:
                    human_click(driver, search_btn)
                else:
                    kw_inp.send_keys(Keys.ENTER)
                human_delay(2.0, 3.0, action="search_submit")
                cls._apply_experience_filter(driver, years_exp)
                return True
        except Exception as e:
            print_lg(f"[InternshalaRotator] UI search warning for '{keyword}': {e}")
        return False

    def _discover_cards(self, driver: Any) -> List[Dict[str, Any]]:
        """Collect all parsed job card summaries from the current listing page."""
        cards = []
        for sel in JOB_CARD_SELECTORS:
            cards = driver.find_elements(By.CSS_SELECTOR, sel)
            if cards:
                break

        jobs: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        for card in cards:
            parsed = InternshalaJobParser.parse_card(card)
            if parsed and parsed["job_id"] not in seen_ids:
                seen_ids.add(parsed["job_id"])
                jobs.append(parsed)
        return jobs

    @staticmethod
    def _sync_discovered_jobs(jobs: List[Dict[str, Any]]) -> None:
        """Persist discovered Internshala jobs into the local Jobs ledger when available."""
        if not jobs:
            return
        try:
            from app.services.job_service import JobService

            svc = JobService()
            if hasattr(svc, "upsert_discovered_jobs"):
                svc.upsert_discovered_jobs(jobs, platform="internshala")
        except Exception:
            pass

    def run(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, Any]:
        """Execute Internshala profile setup or keyword-driven job application loop."""
        cfg = get_platform("internshala", user_id=self.user_id) or {}
        extra = cfg.get("extra_settings") or {}
        resolved_mode = (mode or extra.get("mode") or "apply_jobs").strip().lower()

        stats: Dict[str, Any] = {
            "platform": "internshala",
            "mode": resolved_mode,
            "discovered": 0,
            "evaluated": 0,
            "qualified": 0,
            "submitted": 0,
            "skipped": 0,
            "external": 0,
            "manual_required": 0,
            "failed": 0,
            "updated_fields": [],
        }

        if resolved_mode == "setup_profile":
            sync_res = self.profile_sync.sync_profile()
            stats["updated_fields"] = list(sync_res.updated_fields)
            stats["skipped_fields"] = list(sync_res.skipped_fields)
            stats["errors"] = list(sync_res.errors)
            return stats

        if not self.auth.ensure_logged_in():
            stats["errors"] = ["authentication_failed"]
            return stats

        driver = self.browser.start()
        search_terms = cfg.get("search_terms") or [
            "RPA Developer",
            "Automation Anywhere Developer",
            "Automation Engineer",
            "Python Automation",
        ]
        if isinstance(search_terms, str):
            search_terms = [t.strip() for t in search_terms.split(",") if t.strip()]

        max_pages = int(cfg.get("max_pages_per_search", 2) or 2)
        daily_goal = int(cfg.get("daily_application_goal", 30) or 30)
        years_exp = ""
        try:
            from app.services.profile_service import ProfileService

            _, _, prof = ProfileService().get_primary_user_profile()
            if prof and getattr(prof, "years_of_experience", None) is not None:
                years_exp = str(prof.years_of_experience)
        except Exception:
            pass

        for term in search_terms:
            if stop_check and stop_check():
                break
            if stats["submitted"] >= daily_goal:
                break

            print_lg(f"[InternshalaRotator] Searching via UI filter: '{term}'")
            if not self._search_via_ui(driver, term, years_exp=years_exp):
                continue

            for page in range(1, max_pages + 1):
                if stop_check and stop_check():
                    break
                if stats["submitted"] >= daily_goal:
                    break

                if page > 1:
                    next_btn = self._find_visible(driver, PAGINATION_NEXT_SELECTORS)
                    if not next_btn:
                        break
                    try:
                        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_btn)
                        human_click(driver, next_btn)
                        human_delay(2.0, 3.0, action="pagination_next")
                    except Exception:
                        break

                cards = self._discover_cards(driver)
                if not cards:
                    break

                stats["discovered"] += len(cards)
                print_lg(f"[InternshalaRotator] [Search:{term}:p{page}] Discovered {len(cards)} job card(s).")
                self._sync_discovered_jobs(cards)

                for job in cards:
                    if stop_check and stop_check():
                        break
                    if stats["submitted"] >= daily_goal:
                        break

                    stats["evaluated"] += 1
                    job_id = job["job_id"]
                    if self.tracker.is_already_applied(job_id=job_id, platform="internshala"):
                        stats["skipped"] += 1
                        continue

                    relevant, reason = self._is_relevant_job(job["title"], search_terms)
                    if not relevant:
                        stats["skipped"] += 1
                        print_lg(f"[InternshalaRotator] Skipping '{job['title']}' @ '{job['company']}': {reason}.")
                        continue

                    stats["qualified"] += 1
                    outcome = self.applier.apply_to_job(job)
                    if outcome == "SUBMITTED":
                        stats["submitted"] += 1
                    elif outcome == "EXTERNAL":
                        stats["external"] += 1
                    elif outcome == "MANUAL_REQUIRED":
                        stats["manual_required"] += 1
                    elif outcome == "SKIPPED":
                        stats["skipped"] += 1
                    else:
                        stats["failed"] += 1

        return stats
