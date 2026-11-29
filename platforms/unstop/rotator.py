"""Main orchestrator for Unstop automation (Profile Setup + Keyword-Driven Job Apply)."""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import quote_plus

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from modules.config_loader import get_platform
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from modules.tracker import ApplicationTracker
from platforms.unstop.applier import UnstopApplier
from platforms.unstop.auth import UnstopAuth
from platforms.unstop.browser import UnstopBrowser
from platforms.unstop.parser import UnstopJobParser
from platforms.unstop.profile_sync import UnstopProfileSync
from platforms.unstop.selectors import JOB_CARD_SELECTORS, JOBS_URL, SEARCH_INPUT_SELECTORS


class UnstopRotator:
    """Runs Unstop in either 'setup_profile' or 'apply_jobs' mode."""

    def __init__(
        self,
        browser: Optional[UnstopBrowser] = None,
        tracker: Optional[ApplicationTracker] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        cfg = get_platform("unstop", user_id=user_id) or {}
        self.user_id = user_id
        self.browser = browser or UnstopBrowser(headless=False)
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.automation_bridge = automation_bridge
        self.auth = UnstopAuth(self.browser, automation_bridge=automation_bridge)
        self.profile_sync = UnstopProfileSync(self.browser, self.auth, user_id=user_id)
        self.applier = UnstopApplier(
            self.browser,
            tracker=self.tracker,
            automation_bridge=automation_bridge,
            apply_mode=str(cfg.get("apply_mode", "easy_apply_only")),
            pause_before_submit=bool(cfg.get("pause_before_submit", False)),
            user_id=user_id,
        )

    @staticmethod
    def _search_keyword(driver: Any, keyword: str) -> bool:
        """Navigate with searchTerm query param and reinforce via Unstop's Search Jobs input."""
        try:
            driver.get(f"{JOBS_URL}&searchTerm={quote_plus(keyword)}")
            human_delay(2.2, 3.4, action="page_load")
            for sel in SEARCH_INPUT_SELECTORS:
                els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                if not els:
                    continue
                inp = els[0]
                if (inp.get_attribute("value") or "").strip().lower() != keyword.lower():
                    inp.click()
                    inp.send_keys(Keys.CONTROL, "a")
                    inp.send_keys(Keys.BACKSPACE)
                    human_type(inp, keyword)
                    human_delay(0.5, 0.8, action="type")
                    inp.send_keys(Keys.RETURN)
                    human_delay(2.2, 3.2, action="page_load")
                break
            print_lg(f"[UnstopRotator] Switched search keyword to '{keyword}'.")
            return True
        except Exception:
            return False

    @staticmethod
    def _is_relevant_job(meta: Dict[str, Any], search_terms: List[str], neg_words: List[str]) -> tuple[bool, str]:
        """Validate job title/summary against the active user's configured search_terms and bad_words."""
        from platforms.jd_matcher import is_title_relevant_for_user

        return is_title_relevant_for_user(
            title=str(meta.get("title") or ""),
            search_terms=search_terms,
            user_bad_words=neg_words,
            raw_text=str(meta.get("raw_text") or ""),
        )

    def run(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, Any]:
        """Execute Unstop automation in 'setup_profile' or 'apply_jobs' mode."""
        cfg = get_platform("unstop", user_id=self.user_id) or {}
        run_mode = (mode or cfg.get("mode") or "apply_jobs").strip().lower()

        if run_mode == "setup_profile":
            sync_res = self.profile_sync.sync_profile()
            return {
                "mode": "setup_profile",
                "success": sync_res.success,
                "updated_fields": sync_res.updated_fields,
                "skipped_fields": sync_res.skipped_fields,
                "errors": sync_res.errors,
            }

        stats: Dict[str, Any] = {
            "mode": "apply_jobs",
            "discovered": 0,
            "submitted": 0,
            "external": 0,
            "skipped": 0,
            "failed": 0,
        }

        if not self.auth.ensure_authenticated():
            print_lg("[UnstopRotator] Authentication failed. Halting run.")
            return stats

        driver = self.browser.driver
        neg_words = [str(w).strip().lower() for w in (cfg.get("negative_title_words") or []) if str(w).strip()]
        daily_goal = int(cfg.get("daily_application_goal", 30) or 30)
        max_pages = int(cfg.get("max_pages_per_search", 3) or 3)
        search_terms: List[str] = [
            str(t).strip()
            for t in (
                cfg.get("search_terms")
                or ["RPA Developer", "Automation Anywhere Developer", "Automation Engineer", "Python Automation"]
            )
            if str(t).strip()
        ]
        seen_ids: set[str] = set()

        def _process_visible_jobs(source_label: str) -> int:
            cards = []
            for sel in JOB_CARD_SELECTORS:
                cards = [c for c in driver.find_elements(By.CSS_SELECTOR, sel) if c.is_displayed()]
                if cards:
                    break
            print_lg(f"[UnstopRotator] [{source_label}] Discovered {len(cards)} job card(s).")

            candidates: List[Dict[str, Any]] = []
            for card in cards:
                meta = UnstopJobParser.parse_card(card)
                jid = meta["job_id"]
                if jid in seen_ids:
                    continue
                seen_ids.add(jid)
                candidates.append(meta)

            for meta in candidates:
                if stop_check and stop_check():
                    break
                if stats["submitted"] >= daily_goal:
                    break

                stats["discovered"] += 1
                if self.automation_bridge and hasattr(self.automation_bridge, "handle_job_discovered"):
                    try:
                        from app.services.automation_events import JobDiscoveredEvent

                        self.automation_bridge.handle_job_discovered(
                            JobDiscoveredEvent(
                                run_id="unstop_run",
                                platform="unstop",
                                external_job_id=str(meta["job_id"]),
                                title=meta["title"],
                                company=meta["company"],
                                location=meta.get("location", "India"),
                                source_url=meta.get("source_url", ""),
                            )
                        )
                    except Exception:
                        pass

                is_rel, rel_reason = self._is_relevant_job(meta, search_terms, neg_words)
                if self.automation_bridge and hasattr(self.automation_bridge, "handle_job_evaluated"):
                    try:
                        from app.services.automation_events import JobEvaluatedEvent

                        self.automation_bridge.handle_job_evaluated(
                            JobEvaluatedEvent(
                                run_id="unstop_run",
                                platform="unstop",
                                external_job_id=str(meta["job_id"]),
                                title=meta["title"],
                                company=meta["company"],
                                qualified=is_rel,
                                reason=rel_reason,
                            )
                        )
                    except Exception:
                        pass

                if not is_rel:
                    stats["skipped"] += 1
                    print_lg(f"[UnstopRotator] Skipping '{meta['title']}' @ '{meta['company']}': {rel_reason}.")
                    continue

                if self.tracker.is_already_applied(meta["job_id"], platform="unstop"):
                    stats["skipped"] += 1
                    continue

                try:
                    res = self.applier.apply(meta)
                except Exception as exc:
                    print_lg(f"[UnstopRotator] Error applying to '{meta['title']}' @ '{meta['company']}': {exc}")
                    res = {"status": "FAILED", "reason": str(exc)}
                st = res.get("status", "FAILED")
                if st == "SUBMITTED":
                    stats["submitted"] += 1
                elif st == "EXTERNAL":
                    stats["external"] += 1
                elif st == "SKIPPED":
                    stats["skipped"] += 1
                else:
                    stats["failed"] += 1
            return len(candidates)

        def _advance_page() -> bool:
            before_count = len(seen_ids)
            try:
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                human_delay(1.8, 2.8, action="page_load")
                for btn in driver.find_elements(By.CSS_SELECTOR, "button, a"):
                    if btn.is_displayed() and any(k in (btn.text or "").lower() for k in ("load more", "show more", "next")):
                        human_click(driver, btn)
                        human_delay(2.0, 3.0, action="page_load")
                        break
                for sel in JOB_CARD_SELECTORS:
                    for c in driver.find_elements(By.CSS_SELECTOR, sel):
                        if UnstopJobParser.parse_card(c)["job_id"] not in seen_ids:
                            return True
            except Exception:
                pass
            return len(seen_ids) > before_count

        for term in search_terms:
            if stop_check and stop_check():
                break
            if stats["submitted"] >= daily_goal:
                break
            if self._search_keyword(driver, term):
                for page_num in range(1, max_pages + 1):
                    if stop_check and stop_check():
                        break
                    if stats["submitted"] >= daily_goal:
                        break
                    _process_visible_jobs(f"Search:{term}:p{page_num}")
                    if page_num < max_pages and not _advance_page():
                        break

        print_lg(f"[UnstopRotator] Session finished: {stats}")
        return stats
