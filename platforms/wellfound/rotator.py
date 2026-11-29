"""Main orchestrator for Wellfound automation (Profile Setup + Keyword-Driven Job Apply)."""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from modules.config_loader import get_platform
from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from modules.tracker import ApplicationTracker
from platforms.wellfound.applier import WellfoundApplier
from platforms.wellfound.auth import WellfoundAuth
from platforms.wellfound.browser import WellfoundBrowser
from platforms.wellfound.parser import WellfoundJobParser
from platforms.wellfound.profile_sync import WellfoundProfileSync
from platforms.wellfound.selectors import (
    JOB_CARD_SELECTORS,
    JOBS_URL,
    SEARCH_ROLE_BUTTON_SELECTORS,
    SEARCH_ROLE_INPUT_SELECTORS,
)


class WellfoundRotator:
    """Runs Wellfound in either 'setup_profile' or 'apply_jobs' mode."""

    def __init__(
        self,
        browser: Optional[WellfoundBrowser] = None,
        tracker: Optional[ApplicationTracker] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        cfg = get_platform("wellfound", user_id=user_id) or {}
        self.user_id = user_id
        self.browser = browser or WellfoundBrowser(headless=False)
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.automation_bridge = automation_bridge
        self.auth = WellfoundAuth(self.browser, automation_bridge=automation_bridge)
        self.profile_sync = WellfoundProfileSync(self.browser, self.auth, user_id=user_id)
        self.applier = WellfoundApplier(
            self.browser,
            tracker=self.tracker,
            automation_bridge=automation_bridge,
            apply_mode=str(cfg.get("apply_mode", "easy_apply_only")),
            pause_before_submit=bool(cfg.get("pause_before_submit", False)),
            user_id=user_id,
        )

    @staticmethod
    def _clear_existing_role_chips(driver: Any, inp: Any) -> None:
        """Remove any default or previous search chips (e.g. 'Full-Stack Engineer x') before typing a new keyword."""
        for _ in range(6):
            removed = False
            for sel in (
                "[data-test='RoleSelectWrapper'] [aria-label^='Remove']",
                "[data-test='SearchBar'] [aria-label^='Remove']",
                "[data-test='SearchBar-RoleSelect-FocusButton'] svg",
            ):
                try:
                    els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
                    if els:
                        human_click(driver, els[0])
                        human_delay(0.3, 0.5, action="click")
                        removed = True
                        break
                except Exception:
                    continue
            if not removed:
                break
        # Fallback: React-Select removes the previous chip on Backspace when input is empty
        if inp is not None:
            for _ in range(4):
                try:
                    btn_els = driver.find_elements(By.CSS_SELECTOR, SEARCH_ROLE_BUTTON_SELECTORS[0])
                    btn_txt = (btn_els[0].text or "").strip().lower() if btn_els else ""
                    if not btn_txt or "search" in btn_txt or "select" in btn_txt:
                        break
                    inp.send_keys(Keys.BACKSPACE)
                    human_delay(0.2, 0.4, action="type")
                except Exception:
                    break

    @classmethod
    def _search_keyword(cls, driver: Any, keyword: str) -> bool:
        """Clear existing Wellfound role chips, enter keyword, and submit search."""
        try:
            for sel in SEARCH_ROLE_BUTTON_SELECTORS:
                btns = driver.find_elements(By.CSS_SELECTOR, sel)
                if btns and btns[0].is_displayed():
                    human_click(driver, btns[0])
                    human_delay(0.8, 1.3, action="click")
                    break
            for sel in SEARCH_ROLE_INPUT_SELECTORS:
                inps = driver.find_elements(By.CSS_SELECTOR, sel)
                if inps and inps[0].is_displayed():
                    cls._clear_existing_role_chips(driver, inps[0])
                    human_type(inps[0], keyword)
                    human_delay(1.0, 1.6, action="type")
                    # Prefer clicking Wellfound's "Search for <keyword>" or exact option if shown
                    clicked_opt = False
                    try:
                        opts = [
                            o
                            for o in driver.find_elements(By.CSS_SELECTOR, "[id^='react-select-'][id*='-option-']")
                            if o.is_displayed()
                        ]
                        for o in opts:
                            otxt = (o.text or "").strip().lower()
                            if otxt.startswith("search for") or otxt == keyword.lower():
                                human_click(driver, o)
                                clicked_opt = True
                                break
                    except Exception:
                        pass
                    if not clicked_opt:
                        inps[0].send_keys(Keys.RETURN)
                    human_delay(2.5, 3.8, action="page_load")
                    print_lg(f"[WellfoundRotator] Switched search keyword to '{keyword}'.")
                    return True
        except Exception as exc:
            print_lg(f"[WellfoundRotator] Keyword search failed for '{keyword}': {exc}")
        return False

    def run(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, Any]:
        """Execute Wellfound automation in 'setup_profile' or 'apply_jobs' mode."""
        cfg = get_platform("wellfound", user_id=self.user_id) or {}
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
            print_lg("[WellfoundRotator] Authentication failed. Halting run.")
            return stats

        driver = self.browser.driver
        neg_words = [str(w).strip().lower() for w in (cfg.get("negative_title_words") or []) if str(w).strip()]
        daily_goal = int(cfg.get("daily_application_goal", 30) or 30)
        search_terms: List[str] = [
            str(t).strip()
            for t in (cfg.get("search_terms") or ["RPA Developer", "Python Automation Engineer"])
            if str(t).strip()
        ]
        seen_ids: set[str] = set()

        def _process_visible_jobs(source_label: str) -> None:
            cards = []
            for sel in JOB_CARD_SELECTORS:
                cards = driver.find_elements(By.CSS_SELECTOR, sel)
                if cards:
                    break
            print_lg(f"[WellfoundRotator] [{source_label}] Discovered {len(cards)} startup result(s).")

            # Snapshot job metadata before navigating to individual job detail pages
            candidates: List[Dict[str, Any]] = []
            for card in cards:
                meta = WellfoundJobParser.parse_card(card)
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
                from platforms.jd_matcher import is_title_relevant_for_user

                relevant, _ = is_title_relevant_for_user(
                    title=meta["title"],
                    search_terms=search_terms,
                    user_bad_words=neg_words,
                )
                if not relevant:
                    stats["skipped"] += 1
                    continue

                if self.tracker.is_already_applied(meta["job_id"], platform="wellfound"):
                    stats["skipped"] += 1
                    continue

                res = self.applier.apply(meta)
                st = res.get("status", "FAILED")
                if st == "SUBMITTED":
                    stats["submitted"] += 1
                elif st == "EXTERNAL":
                    stats["external"] += 1
                elif st == "SKIPPED":
                    stats["skipped"] += 1
                else:
                    stats["failed"] += 1

        def _advance_to_next_page(current_page: int) -> bool:
            """Advance to page current_page + 1 via pagination buttons or scroll/load-more."""
            next_num = str(current_page + 1)
            for sel in (
                "a[aria-label='Next']",
                "button[aria-label='Next']",
                "[data-test*='Pagination'] a",
                "[data-test*='Pagination'] button",
                "nav[aria-label*='Pagination'] a",
                "nav[aria-label*='Pagination'] button",
            ):
                try:
                    for el in driver.find_elements(By.CSS_SELECTOR, sel):
                        if not el.is_displayed():
                            continue
                        txt = (el.text or "").strip().lower()
                        aria = (el.get_attribute("aria-label") or "").strip().lower()
                        if txt in (next_num, "next", ">") or "next" in aria:
                            human_click(driver, el)
                            human_delay(2.2, 3.5, action="page_load")
                            return True
                except Exception:
                    continue

            # Fallback: infinite scroll / "Load more" button on Wellfound
            before_count = len(seen_ids)
            try:
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                human_delay(1.8, 2.8, action="page_load")
                for btn in driver.find_elements(By.CSS_SELECTOR, "button"):
                    if btn.is_displayed() and any(k in (btn.text or "").lower() for k in ("load more", "show more")):
                        human_click(driver, btn)
                        human_delay(2.0, 3.2, action="page_load")
                        break
                for sel in JOB_CARD_SELECTORS:
                    for c in driver.find_elements(By.CSS_SELECTOR, sel):
                        if WellfoundJobParser.parse_card(c)["job_id"] not in seen_ids:
                            return True
            except Exception:
                pass
            return len(seen_ids) > before_count

        max_pages = int(cfg.get("max_pages_per_search", 3) or 3)

        def _process_paginated(source_label: str) -> None:
            for page_num in range(1, max_pages + 1):
                if stop_check and stop_check():
                    break
                if stats["submitted"] >= daily_goal:
                    break
                _process_visible_jobs(f"{source_label}:p{page_num}")
                if page_num < max_pages and not _advance_to_next_page(page_num):
                    break

        driver.get(JOBS_URL)
        human_delay(2.5, 4.0, action="page_load")
        _process_paginated("Recommended")

        for term in search_terms:
            if stop_check and stop_check():
                break
            if stats["submitted"] >= daily_goal:
                break
            driver.get(JOBS_URL)
            human_delay(2.0, 3.0, action="page_load")
            if self._search_keyword(driver, term):
                _process_paginated(f"Search:{term}")

        print_lg(f"[WellfoundRotator] Session finished: {stats}")
        return stats
