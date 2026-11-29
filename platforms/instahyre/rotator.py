"""Orchestrator for InstaHyre Profile Setup (Mode 1) and Opportunity Apply (Mode 2)."""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from modules.config_loader import get_platform
from modules.helpers import print_lg
from modules.human_behavior import human_delay, human_type
from modules.tracker import ApplicationTracker
from platforms.instahyre.applier import InstahyreApplier
from platforms.instahyre.auth import InstahyreAuth
from platforms.instahyre.browser import InstahyreBrowser
from platforms.instahyre.parser import InstahyreJobParser
from platforms.instahyre.profile_sync import InstahyreProfileSync
from platforms.instahyre.selectors import (
    OPPORTUNITIES_URL,
    OPP_CARD_SELECTORS,
    OPP_RESET_BUTTON_SELECTORS,
    OPP_SEARCH_BUTTON_SELECTORS,
    OPP_SEARCH_INPUT_SELECTORS,
)


class InstahyreRotator:
    """Runs InstaHyre in either 'setup_profile' or 'apply_jobs' mode."""

    def __init__(
        self,
        browser: Optional[InstahyreBrowser] = None,
        tracker: Optional[ApplicationTracker] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        self.browser = browser or InstahyreBrowser(headless=False)
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.automation_bridge = automation_bridge
        self.user_id = user_id
        self.auth = InstahyreAuth(browser=self.browser, automation_bridge=self.automation_bridge)
        self.profile_sync = InstahyreProfileSync(browser=self.browser, auth=self.auth, user_id=self.user_id)

        cfg = get_platform("instahyre", user_id=self.user_id) or {}
        self.applier = InstahyreApplier(
            browser=self.browser,
            tracker=self.tracker,
            automation_bridge=self.automation_bridge,
            apply_mode=str(cfg.get("apply_mode", "easy_apply_only")),
            pause_before_submit=bool(cfg.get("pause_before_submit", False)),
            user_id=self.user_id,
        )

    def run(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, Any]:
        """Execute InstaHyre automation in 'setup_profile' or 'apply_jobs' mode."""
        cfg = get_platform("instahyre", user_id=self.user_id) or {}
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
            print_lg("[InstahyreRotator] Authentication failed. Halting run.")
            return stats

        driver = self.browser.driver
        driver.get(OPPORTUNITIES_URL)
        human_delay(2.5, 4.0, action="page_load")

        neg_words = [str(w).strip().lower() for w in (cfg.get("negative_title_words") or []) if str(w).strip()]
        daily_goal = int(cfg.get("daily_application_goal", 30) or 30)
        search_terms: List[str] = [
            str(t).strip()
            for t in (cfg.get("search_terms") or ["RPA Developer", "AI Automation", "Python Automation"])
            if str(t).strip()
        ]
        seen_ids: set[str] = set()

        def _process_visible_cards(source_label: str) -> None:
            cards = []
            for sel in OPP_CARD_SELECTORS:
                cards = driver.find_elements(By.CSS_SELECTOR, sel)
                if cards:
                    break
            print_lg(f"[InstahyreRotator] [{source_label}] Discovered {len(cards)} opportunity card(s).")

            for card in cards:
                if stop_check and stop_check():
                    break
                if stats["submitted"] >= daily_goal:
                    break

                meta = InstahyreJobParser.parse_card(card)
                jid = meta["job_id"]
                if jid in seen_ids:
                    continue
                seen_ids.add(jid)
                stats["discovered"] += 1

                title_low = meta["title"].lower()
                if any(re.search(rf"\b{re.escape(w)}\b", title_low) for w in neg_words):
                    stats["skipped"] += 1
                    continue

                if self.tracker.is_already_applied(jid, platform="instahyre"):
                    stats["skipped"] += 1
                    continue

                res = self.applier.apply(card, meta)
                st = res.get("status", "FAILED")
                if st == "SUBMITTED":
                    stats["submitted"] += 1
                elif st == "EXTERNAL":
                    stats["external"] += 1
                elif st == "SKIPPED":
                    stats["skipped"] += 1
                else:
                    stats["failed"] += 1

        # 1. Process any Recommended jobs first
        _process_visible_cards("Recommended")

        # 2. Search every keyword from Job Search Strategy sequentially
        for term in search_terms:
            if stop_check and stop_check():
                break
            if stats["submitted"] >= daily_goal:
                break

            if self._search_keyword(driver, term):
                _process_visible_cards(f"Search:{term}")
            else:
                print_lg(f"[InstahyreRotator] Could not trigger search for '{term}'.")

        return stats

    @staticmethod
    def _search_keyword(driver: Any, keyword: str) -> bool:
        """Reset previous filters, type keyword into InstaHyre search bar, and click Search."""
        try:
            for r_sel in OPP_RESET_BUTTON_SELECTORS:
                r_btns = driver.find_elements(By.CSS_SELECTOR, r_sel)
                if r_btns and r_btns[0].is_displayed():
                    driver.execute_script("arguments[0].click();", r_btns[0])
                    human_delay(0.8, 1.4, action="click")
                    break

            search_inp = None
            for sel in OPP_SEARCH_INPUT_SELECTORS:
                elems = driver.find_elements(By.CSS_SELECTOR, sel)
                if elems and elems[0].is_displayed():
                    search_inp = elems[0]
                    break

            if not search_inp:
                return False

            human_type(search_inp, keyword)
            human_delay(0.8, 1.4, action="typing")
            search_inp.send_keys(Keys.RETURN)
            human_delay(0.6, 1.0, action="click")

            for s_sel in OPP_SEARCH_BUTTON_SELECTORS:
                s_btns = driver.find_elements(By.CSS_SELECTOR, s_sel)
                if s_btns and s_btns[0].is_displayed():
                    driver.execute_script("arguments[0].click();", s_btns[0])
                    human_delay(3.0, 4.5, action="page_load")
                    return True
        except Exception as exc:
            print_lg(f"[InstahyreRotator] Search error for '{keyword}': {exc}")
        return False
