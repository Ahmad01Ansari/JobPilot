"""Main orchestrator for Hirist automation (Profile Setup + UI-Driven Job Apply)."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from modules.config_loader import get_platform
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from modules.tracker import ApplicationTracker
from platforms.hirist.applier import HiristApplier
from platforms.hirist.auth import HiristAuth
from platforms.hirist.browser import HiristBrowser
from platforms.hirist.parser import HiristJobParser
from platforms.hirist.profile_sync import HiristProfileSync
from platforms.hirist.selectors import HOME_URL, JOB_CARD_LINK_SELECTORS, SEARCH_QUERY_INPUT_SELECTORS
from platforms.jd_matcher import is_title_relevant_for_user


class HiristRotator:
    """Runs Hirist in either 'setup_profile' or 'apply_jobs' mode."""

    def __init__(
        self,
        browser: Optional[HiristBrowser] = None,
        tracker: Optional[ApplicationTracker] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        cfg = get_platform("hirist", user_id=user_id) or {}
        self.user_id = int(user_id or 1)
        self.browser = browser or HiristBrowser(headless=False)
        self.tracker = tracker or ApplicationTracker(user_id=self.user_id)
        self.automation_bridge = automation_bridge
        self.auth = HiristAuth(self.browser, automation_bridge=automation_bridge)
        self.profile_sync = HiristProfileSync(self.browser, self.auth, user_id=self.user_id)
        self.applier = HiristApplier(
            self.browser,
            tracker=self.tracker,
            automation_bridge=automation_bridge,
            apply_mode=str(cfg.get("apply_mode", "easy_apply_only")),
            pause_before_submit=bool(cfg.get("pause_before_submit", False)),
            user_id=self.user_id,
        )

    @staticmethod
    def _is_relevant_job(
        title: str,
        search_terms: List[str],
        neg_words: Optional[List[str]] = None,
    ) -> tuple[bool, str]:
        """Validate job title strictly against the active user's configured search_terms."""
        return is_title_relevant_for_user(
            title=title,
            search_terms=search_terms,
            user_bad_words=neg_words,
        )

    @staticmethod
    def _exp_bucket_label(years_exp: Optional[float]) -> Optional[str]:
        """Map numeric years_of_experience to Hirist search experience filter label."""
        if years_exp is None:
            return None
        y = float(years_exp)
        if y <= 1:
            return "0 - 1 yrs"
        if y <= 3:
            return "2 - 3 yrs"
        if y <= 6:
            return "4 - 6 yrs"
        if y <= 10:
            return "7 - 10 yrs"
        if y <= 15:
            return "11 - 15 yrs"
        if y <= 20:
            return "16 - 20 yrs"
        if y <= 25:
            return "21 - 25 yrs"
        return "26+ yrs"

    @staticmethod
    def _posting_bucket_label(
        date_posted: Optional[str] = None,
        freshness_days: Optional[int] = None,
    ) -> str:
        """Map PlatformConfig SEARCH FRESHNESS settings to Hirist Posting dropdown label."""
        if freshness_days is not None:
            try:
                d = int(freshness_days)
                if d <= 3:
                    return "< 3 Days"
                if d <= 7:
                    return "Last 1 Week"
                if d <= 15:
                    return "Last 2 Weeks"
                if d <= 31:
                    return "Last 1 Month"
                return "All Postings"
            except Exception:
                pass
        raw = (date_posted or "").strip().lower()
        if "24" in raw or "1 day" in raw or "3 day" in raw:
            return "< 3 Days"
        if "2 week" in raw or "14" in raw or "15" in raw:
            return "Last 2 Weeks"
        if "week" in raw:
            return "Last 1 Week"
        if "month" in raw:
            return "Last 1 Month"
        if "any" in raw or "all" in raw:
            return "All Postings"
        return "Last 2 Weeks"

    @staticmethod
    def _search_via_ui(
        driver: Any,
        keyword: str,
        years_exp: Optional[float] = None,
        posting_label: str = "Last 2 Weeks",
    ) -> bool:
        """Navigate to Hirist search workspace, apply Experience + Posting filters, and submit."""
        try:
            driver.get("https://www.hirist.tech/search/jobs")
            human_delay(2.5, 3.5, action="page_load")
            q_inp = None
            for sel in SEARCH_QUERY_INPUT_SELECTORS:
                els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if els:
                    q_inp = els[0]
                    break
            if not q_inp:
                return False

            q_inp.click()
            q_inp.send_keys(Keys.CONTROL, "a")
            q_inp.send_keys(Keys.BACKSPACE)
            human_type(q_inp, keyword)

            clicked = False
            for btn in driver.find_elements(By.CSS_SELECTOR, "button"):
                if btn.is_displayed() and (btn.text or "").strip().lower() == "search":
                    human_click(driver, btn)
                    clicked = True
                    break
            if not clicked:
                q_inp.send_keys(Keys.ENTER)

            human_delay(2.0, 3.0, action="search_results")

            # Apply Experience and Posting Date filters on the search results bar
            filters_applied = False
            exp_label = HiristRotator._exp_bucket_label(years_exp)
            if exp_label and driver.find_elements(By.ID, "lotus-select-experience"):
                if HiristProfileSync._pick_mui_select(driver, "lotus-select-experience", [exp_label]):
                    filters_applied = True
            if posting_label and driver.find_elements(By.ID, "lotus-select-posting"):
                if HiristProfileSync._pick_mui_select(driver, "lotus-select-posting", [posting_label, "Last 1 Month"]):
                    filters_applied = True
            if filters_applied:
                for btn in driver.find_elements(By.CSS_SELECTOR, "button"):
                    if btn.is_displayed() and (btn.text or "").strip().lower() == "apply":
                        human_click(driver, btn)
                        human_delay(2.0, 3.0, action="apply_search_filters")
                        break
            return True
        except Exception as e:
            print_lg(f"[HiristRotator] UI search error for '{keyword}': {e}")
            return False

    def _discover_cards(self, driver: Any) -> List[Dict[str, Any]]:
        """Collect all parsed Hirist job links on the current page."""
        jobs: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        for sel in JOB_CARD_LINK_SELECTORS:
            for link in driver.find_elements(By.CSS_SELECTOR, sel):
                parsed = HiristJobParser.parse_link(link)
                if parsed and parsed["job_id"] not in seen_ids:
                    seen_ids.add(parsed["job_id"])
                    jobs.append(parsed)
        return jobs

    def run(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, Any]:
        """Execute Hirist profile setup or UI-driven job application loop."""
        cfg = get_platform("hirist", user_id=self.user_id) or {}
        extra = cfg.get("extra_settings") or {}
        resolved_mode = (mode or extra.get("mode") or "apply_jobs").strip().lower()

        stats: Dict[str, Any] = {
            "platform": "hirist",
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

        neg_words = cfg.get("negative_title_words") or []
        daily_goal = int(cfg.get("daily_application_goal", 30) or 30)
        years_exp: Optional[float] = None
        if cfg.get("experience_years") is not None:
            try:
                years_exp = float(cfg.get("experience_years"))
            except Exception:
                years_exp = None
        if years_exp is None:
            try:
                from app.services.profile_service import ProfileService
                _, _, prof = ProfileService().get_primary_user_profile()
                if prof and getattr(prof, "years_of_experience", None) is not None:
                    years_exp = float(prof.years_of_experience)
            except Exception:
                pass
        posting_label = self._posting_bucket_label(
            date_posted=extra.get("posting_filter") or extra.get("date_posted"),
            freshness_days=extra.get("freshness_days"),
        )

        for term in search_terms:
            if stop_check and stop_check():
                break
            if stats["submitted"] >= daily_goal:
                break

            print_lg(f"[HiristRotator] Searching via UI: '{term}'")
            if not self._search_via_ui(driver, term, years_exp=years_exp, posting_label=posting_label):
                continue

            cards = self._discover_cards(driver)
            stats["discovered"] += len(cards)
            print_lg(f"[HiristRotator] [Search:{term}] Discovered {len(cards)} job card(s).")
            for card in cards:
                self.tracker.record_application(
                    platform="hirist",
                    job_id=card["job_id"],
                    title=card["title"],
                    company=card["company"],
                    location=card.get("location", ""),
                    url=card.get("url", ""),
                    status="DISCOVERED",
                )

            for job in cards:
                if stop_check and stop_check():
                    break
                if stats["submitted"] >= daily_goal:
                    break

                stats["evaluated"] += 1
                if self.tracker.is_already_applied(job_id=job["job_id"], platform="hirist"):
                    stats["skipped"] += 1
                    self.tracker.record_application(
                        platform="hirist",
                        job_id=job["job_id"],
                        title=job["title"],
                        company=job["company"],
                        location=job.get("location", ""),
                        url=job.get("url", ""),
                        status="SKIPPED",
                        reason="Already applied",
                    )
                    continue

                relevant, reason = self._is_relevant_job(job["title"], search_terms, neg_words=neg_words)
                if not relevant:
                    stats["skipped"] += 1
                    print_lg(f"[HiristRotator] Skipping '{job['title']}' @ '{job['company']}': {reason}.")
                    self.tracker.record_application(
                        platform="hirist",
                        job_id=job["job_id"],
                        title=job["title"],
                        company=job["company"],
                        location=job.get("location", ""),
                        url=job.get("url", ""),
                        status="SKIPPED",
                        reason=reason,
                    )
                    continue

                stats["qualified"] += 1
                outcome = self.applier.apply_to_job(job, search_terms=search_terms)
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
