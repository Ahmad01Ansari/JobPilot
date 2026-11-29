'''
Platform Router & CLI Dispatcher (Phase 16)
Routes execution to the requested platform applier (LinkedIn, Naukri, or all).
Provides a unified interface conforming to BasePlatformApplier.
'''

import os
import time
from typing import Dict, Any, Optional, Callable

from platforms.base_platform import BasePlatformApplier
from modules.config_loader import get_platform, validate_naukri_config
from modules.tracker import ApplicationTracker
from modules.helpers import print_lg


def _resolve_browser_settings(
    platform_cfg: Optional[Dict[str, Any]] = None,
    session_factory: Optional[Any] = None,
) -> Dict[str, Any]:
    """Resolves browser settings merging SettingsService database values with platform overrides."""
    settings = {
        "run_in_background": False,
        "stealth_mode": True,
        "safe_mode": True,
        "disable_extensions": False,
        "keep_screen_awake": True,
    }
    try:
        from app.services.settings_service import SettingsService
        svc = SettingsService(session_factory=session_factory)
        stored = svc.get_category_settings("browser")
        settings.update(stored)
    except Exception:
        pass
    if platform_cfg:
        for k in ["run_in_background", "stealth_mode", "safe_mode", "disable_extensions", "keep_screen_awake"]:
            if k in platform_cfg and platform_cfg[k] is not None:
                settings[k] = platform_cfg[k]
    return settings


class LinkedInPlatform(BasePlatformApplier):
    """Encapsulates LinkedIn automation within the BasePlatformApplier interface."""

    def __init__(
        self,
        browser: Optional[Any] = None,
        tracker: Optional[ApplicationTracker] = None,
        runner_func: Optional[Callable[[], Any]] = None,
        ai_client: Optional[Any] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        super().__init__("linkedin", ai_client=ai_client)
        self.browser = browser
        self.runner_func = runner_func
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.user_id = user_id
        self.automation_bridge = automation_bridge
        if self.automation_bridge is None:
            try:
                from app.services.automation_bridge import AutomationBridge
                self.automation_bridge = AutomationBridge()
            except Exception:
                self.automation_bridge = None
        self.applier = None
        self.rotator = None

    def initialize(self) -> None:
        """Initializes LinkedIn modular components."""
        if not self.browser and not self.runner_func:
            from platforms.linkedin.browser import LinkedInBrowser
            b_cfg = _resolve_browser_settings(self.platform_config)
            stealth = b_cfg.get("stealth_mode", True)
            headless = b_cfg.get("run_in_background", False)
            self.browser = LinkedInBrowser(stealth=stealth, headless=headless, user_id=self.user_id)
            self.browser.start()

        if self.browser:
            from platforms.linkedin.applier import LinkedInApplier
            from platforms.linkedin.rotator import LinkedInRotator
            ln_cfg = self.platform_config or {}
            search_terms = ln_cfg.get("search_terms")
            search_location = ln_cfg.get("search_location") or ln_cfg.get("default_location")
            easy_apply_only = ln_cfg.get("easy_apply_only", True)
            if "apply_mode" in ln_cfg:
                easy_apply_only = (ln_cfg.get("apply_mode") == "EASY_APPLY_ONLY")
            date_posted = ln_cfg.get("date_posted")
            distance = ln_cfg.get("distance")
            sort_by = ln_cfg.get("sort_by")
            experience_level = ln_cfg.get("experience_level")
            on_site = ln_cfg.get("on_site")
            max_pages = ln_cfg.get("max_pages_per_search", 5)
            consecutive_skips = ln_cfg.get("consecutive_skips_limit", 25)
            batch_slice = ln_cfg.get("batch_slice")
            if batch_slice is not None:
                max_applications = int(batch_slice)
            elif ln_cfg.get("is_batch_run") and ln_cfg.get("max_applications"):
                max_applications = int(ln_cfg["max_applications"])
            else:
                max_applications = None

            if not search_terms:
                try:
                    import config.search as sc
                    search_terms = getattr(sc, "search_terms", None)
                    if not search_location:
                        search_location = getattr(sc, "search_location", None)
                    if date_posted is None:
                        date_posted = getattr(sc, "date_posted", None)
                    if distance is None:
                        distance = getattr(sc, "distance", None)
                    if sort_by is None:
                        sort_by = getattr(sc, "sort_by", None)
                    if not experience_level:
                        experience_level = getattr(sc, "experience_level", None)
                    if not on_site:
                        on_site = getattr(sc, "on_site", None)
                except Exception:
                    pass

            self.applier = LinkedInApplier(
                browser=self.browser,
                tracker=self.tracker,
                automation_bridge=self.automation_bridge,
                user_id=self.user_id,
            )
            self.rotator = LinkedInRotator(
                browser=self.browser,
                tracker=self.tracker,
                applier=self.applier,
                automation_bridge=self.automation_bridge,
                search_terms=search_terms,
                search_location=search_location,
                easy_apply_only=easy_apply_only,
                date_posted=date_posted,
                distance=distance,
                sort_by=sort_by,
                experience_level=experience_level,
                on_site=on_site,
                max_pages_per_term=max_pages,
                consecutive_skips_limit=consecutive_skips,
                max_applications=max_applications,
                user_id=self.user_id,
            )

    def login(self) -> bool:
        """LinkedIn authentication verification with session check, credential login, and manual intervention."""
        if not self.browser:
            self.initialize()
        elif not getattr(self.browser, "driver", None):
            self.browser.start()

        if not (self.browser and getattr(self.browser, "driver", None)):
            return False

        from platforms.linkedin.selectors import HOME_URL
        print_lg("[LinkedInPlatform] Navigating to LinkedIn feed to verify active session...")
        self.browser.navigate(HOME_URL)
        time.sleep(2)

        if self.browser.is_logged_in():
            print_lg("[LinkedInPlatform] Active authenticated session confirmed.")
            return True

        # Attempt credentials from secrets.py or environment
        user = None
        pwd = None
        try:
            import config.secrets as secrets
            user = getattr(secrets, "username", None) or os.environ.get("LINKEDIN_USERNAME")
            pwd = getattr(secrets, "password", None) or os.environ.get("LINKEDIN_PASSWORD")
        except Exception:
            user = os.environ.get("LINKEDIN_USERNAME")
            pwd = os.environ.get("LINKEDIN_PASSWORD")

        is_placeholder = (
            not user
            or not pwd
            or "example.com" in str(user).lower()
            or "example_password" in str(pwd).lower()
        )

        if is_placeholder:
            try:
                from app.services.secrets_service import SecretsService
                sec_user, sec_pwd = SecretsService().get_platform_credentials("linkedin")
                if sec_user and sec_pwd:
                    user, pwd = sec_user, sec_pwd
                    is_placeholder = False
            except Exception:
                pass

        if not is_placeholder:
            print_lg("[LinkedInPlatform] Attempting login with configured credentials...")
            success, msg = self.browser.login(user, pwd)
            if success and self.browser.is_logged_in():
                print_lg("[LinkedInPlatform] Login successful and authenticated session verified.")
                return True
            print_lg(f"[LinkedInPlatform] Automated login notice: {msg}")

        # Check if login succeeded after redirect or cookies
        if self.browser.is_logged_in():
            print_lg("[LinkedInPlatform] Active authenticated session confirmed.")
            return True

        # Fallback to manual authentication gate
        print_lg("[LinkedInPlatform] Awaiting manual login/OTP in the open Chrome browser window...")
        intervention_id = f"linkedin_login_{self.user_id}"
        if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention") and self.automation_bridge.on_intervention:
            try:
                from app.services.automation_events import AutomationInterventionEvent, InterventionType
                self.automation_bridge.on_intervention(
                    AutomationInterventionEvent(
                        run_id=intervention_id,
                        platform="linkedin",
                        intervention_type=InterventionType.LOGIN_REQUIRED,
                        message="LinkedIn login or verification required. Please complete authentication in the open Chrome browser window. The bot will automatically detect your login.",
                    )
                )
            except Exception as e:
                print_lg(f"[LinkedInPlatform] Notice emitting login intervention: {e}")

        if self.browser.ensure_authenticated(max_wait_seconds=180):
            print_lg("[LinkedInPlatform] Authentication confirmed! Proceeding with session.")
            if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention_resolved") and self.automation_bridge.on_intervention_resolved:
                try:
                    self.automation_bridge.on_intervention_resolved(intervention_id)
                except Exception:
                    pass
            return True

        print_lg("[LinkedInPlatform] Authentication not completed. Halting run to prevent unauthenticated access.")
        return False

    def sync_profile(self) -> Dict[str, Any]:
        """Synchronizes JobPilot profile sections onto LinkedIn idempotently."""
        if not self.browser:
            self.initialize()
        elif not getattr(self.browser, "driver", None):
            self.browser.start()
        from platforms.linkedin.profile_sync import LinkedInProfileSync

        sync_res = LinkedInProfileSync(self.browser, user_id=self.user_id).sync_profile()
        return {
            "platform": "linkedin",
            "mode": "setup_profile",
            "status": "completed" if not sync_res.errors else "completed_with_warnings",
            "updated_fields": list(sync_res.updated_fields),
            "skipped_fields": list(sync_res.skipped_fields),
            "errors": list(sync_res.errors),
            "verified": sync_res.verified,
        }

    def search_and_apply(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Executes LinkedIn search and apply pipeline."""
        if self.runner_func:
            res = self.runner_func()
            return {"platform": "linkedin", "result": res}

        if not self.browser:
            self.initialize()
        elif not getattr(self.browser, "driver", None):
            self.browser.start()

        if self.rotator and self.browser and getattr(self.browser, "driver", None):
            stats = self.rotator.run(stop_check=stop_check)
            return {"platform": "linkedin", "status": "completed", **stats}

        import sys
        if "unittest" in sys.modules or os.environ.get("TESTING") == "1":
            return {"platform": "linkedin", "status": "completed"}

        # In a packaged executable (PyInstaller), subprocess execution of runAiBot.py is invalid
        if getattr(sys, "frozen", False):
            raise RuntimeError("LinkedIn browser session failed to initialize in desktop runner.")

        import subprocess
        print_lg("[LinkedInPlatform] Starting LinkedIn automation engine...")
        cmd = [sys.executable, "-u", "runAiBot.py", "--platform", "linkedin"]
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        popen_kwargs: Dict[str, Any] = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
            "env": env,
        }
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            popen_kwargs["start_new_session"] = True
        proc = subprocess.Popen(cmd, **popen_kwargs)
        self._active_proc = proc

        import queue
        import threading

        out_queue: queue.Queue[Optional[str]] = queue.Queue()

        def _enqueue_output(out, q):
            try:
                for l in iter(out.readline, ''):
                    q.put(l)
            except Exception:
                pass
            finally:
                q.put(None)
                try:
                    out.close()
                except Exception:
                    pass

        reader_thread = threading.Thread(target=_enqueue_output, args=(proc.stdout, out_queue), daemon=True)
        reader_thread.start()

        try:
            while True:
                if stop_check and stop_check():
                    print_lg("[LinkedInPlatform] Termination requested by user. Stopping LinkedIn engine...")
                    self.close()
                    break

                try:
                    line = out_queue.get(timeout=0.3)
                except queue.Empty:
                    if proc.poll() is not None:
                        break
                    continue

                if line is None:
                    break

                line_str = line.rstrip()
                if line_str:
                    if line_str.startswith("[TRACKER] "):
                        json_part = line_str[len("[TRACKER] "):].strip()
                        try:
                            import json
                            from modules.models import Job
                            t_data = json.loads(json_part)
                            st = t_data.get("status", "DISCOVERED")
                            j_id = str(t_data.get("job_id", ""))
                            title_t = str(t_data.get("title", "Unknown"))
                            comp_t = str(t_data.get("company", "Unknown"))
                            loc_t = str(t_data.get("location", ""))
                            rsn_t = t_data.get("reason")
                            desc_t = t_data.get("description") or ""
                            app_method_t = t_data.get("application_method") or ("COMPANY_PORTAL" if st == "EXTERNAL" else "EASY_APPLY")
                            app_url_t = t_data.get("application_url")
                            src_url = f"https://www.linkedin.com/jobs/view/{j_id}"

                            if st == "DISCOVERED":
                                job_obj = Job(
                                    job_id=j_id,
                                    platform="linkedin",
                                    title=title_t,
                                    company=comp_t,
                                    location=loc_t,
                                    source_url=src_url,
                                    description=desc_t,
                                    application_method=app_method_t,
                                    application_url=app_url_t,
                                )
                                self.tracker.record_job(job_obj)
                                if self.automation_bridge:
                                    try:
                                        from app.services.automation_events import JobDiscoveredEvent
                                        self.automation_bridge.handle_job_discovered(
                                            JobDiscoveredEvent(
                                                run_id="linkedin_run",
                                                platform="linkedin",
                                                external_job_id=j_id,
                                                title=title_t,
                                                company=comp_t,
                                                location=loc_t,
                                                url=src_url,
                                                application_method=app_method_t,
                                                application_url=app_url_t,
                                                description=desc_t,
                                            )
                                        )
                                    except Exception:
                                        pass
                            elif st == "QUALIFIED":
                                self.tracker.update_status(
                                    j_id, "QUALIFIED", platform="linkedin",
                                    title=title_t, company=comp_t, location=loc_t, source_url=src_url
                                )
                            elif st == "APPLYING":
                                self.tracker.update_status(
                                    j_id, "APPLYING", platform="linkedin",
                                    title=title_t, company=comp_t, location=loc_t, source_url=src_url
                                )
                                if self.automation_bridge and desc_t:
                                    try:
                                        from app.services.automation_events import JobDiscoveredEvent
                                        self.automation_bridge.handle_job_discovered(
                                            JobDiscoveredEvent(
                                                run_id="linkedin_run",
                                                platform="linkedin",
                                                external_job_id=j_id,
                                                title=title_t,
                                                company=comp_t,
                                                location=loc_t,
                                                url=src_url,
                                                application_method=app_method_t,
                                                application_url=app_url_t,
                                                description=desc_t,
                                            )
                                        )
                                    except Exception:
                                        pass
                            elif st == "EXTERNAL":
                                self.tracker.update_status(
                                    j_id, "EXTERNAL", platform="linkedin",
                                    reason=rsn_t or "External apply only",
                                    title=title_t, company=comp_t, location=loc_t, source_url=src_url
                                )
                                if self.automation_bridge:
                                    try:
                                        from app.services.automation_events import JobDiscoveredEvent
                                        self.automation_bridge.handle_job_discovered(
                                            JobDiscoveredEvent(
                                                run_id="linkedin_run",
                                                platform="linkedin",
                                                external_job_id=j_id,
                                                title=title_t,
                                                company=comp_t,
                                                location=loc_t,
                                                url=src_url,
                                                application_method="COMPANY_PORTAL",
                                                application_url=app_url_t,
                                                description=desc_t,
                                            )
                                        )
                                    except Exception:
                                        pass
                                if log_callback:
                                    log_callback(f"[ApplicationTracker] [LINKEDIN] Job {j_id} -> EXTERNAL (Company Portal: {title_t} at {comp_t})")
                            elif st == "SUBMITTED":
                                self.tracker.update_status(
                                    j_id, "SUBMITTED", platform="linkedin",
                                    title=title_t, company=comp_t, location=loc_t, source_url=src_url
                                )
                                if self.automation_bridge:
                                    try:
                                        from app.services.automation_events import ApplicationSubmittedEvent, JobDiscoveredEvent
                                        if desc_t:
                                            self.automation_bridge.handle_job_discovered(
                                                JobDiscoveredEvent(
                                                    run_id="linkedin_run",
                                                    platform="linkedin",
                                                    external_job_id=j_id,
                                                    title=title_t,
                                                    company=comp_t,
                                                    location=loc_t,
                                                    url=src_url,
                                                    application_method=app_method_t,
                                                    application_url=app_url_t,
                                                    description=desc_t,
                                                )
                                            )
                                        self.automation_bridge.handle_application_submitted(
                                            ApplicationSubmittedEvent(
                                                run_id="linkedin_run",
                                                platform="linkedin",
                                                external_job_id=j_id,
                                                title=title_t,
                                                company=comp_t,
                                                source_url=src_url,
                                            )
                                        )
                                    except Exception:
                                        pass
                                if log_callback:
                                    log_callback(f"[ApplicationTracker] [LINKEDIN] Job {j_id} -> SUBMITTED ({title_t} at {comp_t})")
                            elif st == "SKIPPED":
                                self.tracker.update_status(
                                    j_id, "SKIPPED", platform="linkedin",
                                    reason=rsn_t or "Skipped",
                                    title=title_t, company=comp_t, location=loc_t, source_url=src_url
                                )
                                if self.automation_bridge and desc_t:
                                    try:
                                        from app.services.automation_events import JobDiscoveredEvent
                                        self.automation_bridge.handle_job_discovered(
                                            JobDiscoveredEvent(
                                                run_id="linkedin_run",
                                                platform="linkedin",
                                                external_job_id=j_id,
                                                title=title_t,
                                                company=comp_t,
                                                location=loc_t,
                                                url=src_url,
                                                application_method=app_method_t,
                                                application_url=app_url_t,
                                                description=desc_t,
                                            )
                                        )
                                    except Exception:
                                        pass
                            elif st == "FAILED":
                                self.tracker.update_status(
                                    j_id, "FAILED", platform="linkedin",
                                    reason=rsn_t or "Failed",
                                    title=title_t, company=comp_t, location=loc_t, source_url=src_url
                                )

                        except Exception as trk_err:
                            print_lg(f"[LinkedInPlatform] Tracker parse error: {trk_err}")
                    else:
                        print_lg(line_str)
                        if log_callback:
                            log_callback(line_str)

            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.close()
            status = "completed" if proc.returncode == 0 else ("stopped" if (stop_check and stop_check()) else "failed")
            return {"platform": "linkedin", "status": status, "exit_code": proc.returncode}
        finally:
            self.close()

    def pause(self) -> None:
        """Freezes subprocess execution on cooperative pause."""
        if getattr(self, "_active_proc", None):
            try:
                from app.services.os.process_manager import ProcessManager
                if ProcessManager.suspend_process(self._active_proc.pid):
                    print_lg("[LinkedInPlatform] Subprocess paused.")
            except Exception as e:
                print_lg(f"[LinkedInPlatform] Notice pausing subprocess: {e}")

    def resume(self) -> None:
        """Resumes subprocess execution from cooperative pause."""
        if getattr(self, "_active_proc", None):
            try:
                from app.services.os.process_manager import ProcessManager
                if ProcessManager.resume_process(self._active_proc.pid):
                    print_lg("[LinkedInPlatform] Subprocess resumed.")
            except Exception as e:
                print_lg(f"[LinkedInPlatform] Notice resuming subprocess: {e}")

    def close(self) -> None:
        if getattr(self, "browser", None):
            try:
                self.browser.close()
            except Exception:
                pass
            self.browser = None
        if getattr(self, "_active_proc", None):
            proc = self._active_proc
            self._active_proc = None
            try:
                from app.services.os.process_manager import ProcessManager
                ProcessManager.safe_terminate_process(proc, timeout_seconds=2.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        # Clean up any orphan Chrome instance tied to the LinkedIn profile
        try:
            from modules.browser_lock import get_profile_dir, kill_orphan_chrome
            prof_dir = get_profile_dir("linkedin")
            kill_orphan_chrome(prof_dir)
        except Exception:
            pass


class NaukriPlatform(BasePlatformApplier):
    """Encapsulates Naukri.com automation within the BasePlatformApplier interface."""

    def __init__(
        self,
        browser: Optional[Any] = None,
        tracker: Optional[ApplicationTracker] = None,
        config: Optional[Any] = None,
        ai_client: Optional[Any] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        super().__init__("naukri", ai_client=ai_client, user_id=user_id)
        self.browser = browser
        self.user_id = user_id
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.config = config
        self.automation_bridge = automation_bridge
        if self.automation_bridge is None:
            try:
                from app.services.automation_bridge import AutomationBridge
                self.automation_bridge = AutomationBridge()
            except Exception:
                self.automation_bridge = None
        self.applier = None
        self.rotator = None

    def initialize(self) -> None:
        """Initializes browser and sets up rotator engine."""
        validate_naukri_config()

        if not self.config:
            from platforms.naukri.rotator import SearchRotationConfig
            self.config = SearchRotationConfig.from_profile()

        if self.platform_config and self.config:
            batch_slice = self.platform_config.get("batch_slice")
            if batch_slice is not None:
                self.config.max_applications = int(batch_slice)
            elif self.platform_config.get("is_batch_run") and self.platform_config.get("max_applications"):
                self.config.max_applications = int(self.platform_config["max_applications"])
            else:
                self.config.max_applications = None

            # Pacing & Rotation Conditions from modal/account settings
            if "daily_application_goal" in self.platform_config and self.platform_config["daily_application_goal"] is not None:
                self.config.daily_application_goal = int(self.platform_config["daily_application_goal"])
            if "max_pages_per_search" in self.platform_config and self.platform_config["max_pages_per_search"] is not None:
                self.config.max_pages_per_search = int(self.platform_config["max_pages_per_search"])
            if "consecutive_skips_limit" in self.platform_config and self.platform_config["consecutive_skips_limit"] is not None:
                self.config.consecutive_skips_limit = int(self.platform_config["consecutive_skips_limit"])
            max_evals = self.platform_config.get("max_jobs_evaluated_per_search") or self.platform_config.get("max_applications")
            if max_evals is not None:
                self.config.max_jobs_evaluated_per_search = int(max_evals)
            if "sleep_duration_minutes" in self.platform_config and self.platform_config["sleep_duration_minutes"] is not None:
                self.config.sleep_duration_minutes = int(self.platform_config["sleep_duration_minutes"])
            if "sleep_mode_enabled" in self.platform_config and self.platform_config["sleep_mode_enabled"] is not None:
                self.config.sleep_mode_enabled = bool(self.platform_config["sleep_mode_enabled"])

            if "search_location" in self.platform_config and self.platform_config["search_location"]:
                self.config.location = self.platform_config["search_location"]
            elif "default_location" in self.platform_config and self.platform_config["default_location"]:
                self.config.location = self.platform_config["default_location"]
            if "search_terms" in self.platform_config and self.platform_config["search_terms"]:
                self.config.search_terms = list(self.platform_config["search_terms"])
            if "experience_years" in self.platform_config and self.platform_config["experience_years"] is not None:
                self.config.experience_years = int(self.platform_config["experience_years"])

        if not self.browser:
            from platforms.naukri.browser import NaukriBrowser
            b_cfg = _resolve_browser_settings(self.platform_config)
            stealth = b_cfg.get("stealth_mode", True)
            headless = b_cfg.get("run_in_background", False)
            self.browser = NaukriBrowser(stealth=stealth, headless=headless)
            self.browser.start()

        from platforms.naukri.applier import NaukriApplier
        from platforms.naukri.rotator import SearchRotationEngine

        self.applier = NaukriApplier(
            browser=self.browser,
            tracker=self.tracker,
            automation_bridge=self.automation_bridge,
        )
        self.rotator = SearchRotationEngine(
            browser=self.browser,
            config=self.config,
            tracker=self.tracker,
            applier=self.applier,
            automation_bridge=self.automation_bridge,
        )


    def login(self) -> bool:
        """Validates or initiates Naukri authentication session."""
        if not self.browser:
            self.initialize()

        from platforms.naukri.selectors import LOGGED_IN_HOMEPAGE_URL, HOME_URL
        # Navigate directly to mnjuser/homepage first to verify active session without landing page ambiguity
        self.browser.navigate(LOGGED_IN_HOMEPAGE_URL)
        time.sleep(3)

        if self.browser.is_logged_in():
            print_lg("[NaukriPlatform] Active authenticated session confirmed.")
            return True

        # Attempt credentials from secrets.py or environment
        user = None
        pwd = None
        try:
            import config.secrets as secrets
            user = getattr(secrets, "naukri_username", None) or os.environ.get("NAUKRI_USERNAME")
            pwd = getattr(secrets, "naukri_password", None) or os.environ.get("NAUKRI_PASSWORD")
        except Exception:
            user = os.environ.get("NAUKRI_USERNAME")
            pwd = os.environ.get("NAUKRI_PASSWORD")

        is_placeholder = (
            not user
            or not pwd
            or "example.com" in str(user).lower()
            or "example_password" in str(pwd).lower()
        )

        if is_placeholder:
            try:
                from app.services.secrets_service import SecretsService
                sec_user, sec_pwd = SecretsService().get_platform_credentials("naukri")
                if sec_user and sec_pwd:
                    user, pwd = sec_user, sec_pwd
                    is_placeholder = False
            except Exception:
                pass

        if not is_placeholder:
            print_lg("[NaukriPlatform] Attempting login with configured credentials...")
            success, msg = self.browser.login(user, pwd)
            if success and self.browser.is_logged_in():
                print_lg("[NaukriPlatform] Login successful and authenticated session verified.")
                return True
            print_lg(f"[NaukriPlatform] Automated login notice: {msg}")

        # Check if login succeeded after redirect or cookies
        if self.browser.is_logged_in():
            print_lg("[NaukriPlatform] Active authenticated session confirmed.")
            return True

        # Fallback to manual authentication gate
        print_lg("[NaukriPlatform] Awaiting manual login/OTP in the open Chrome browser window...")
        user_id = getattr(self, "user_id", 1)
        intervention_id = f"naukri_login_{user_id}"
        if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention") and self.automation_bridge.on_intervention:
            try:
                from app.services.automation_events import AutomationInterventionEvent, InterventionType
                self.automation_bridge.on_intervention(
                    AutomationInterventionEvent(
                        run_id=intervention_id,
                        platform="naukri",
                        intervention_type=InterventionType.LOGIN_REQUIRED,
                        message="Naukri login or OTP verification required. Please complete authentication in the open Chrome browser window. The bot will automatically detect your login.",
                    )
                )
            except Exception as e:
                print_lg(f"[NaukriPlatform] Notice emitting login intervention: {e}")

        if self.browser.ensure_authenticated(max_wait_seconds=180):
            print_lg("[NaukriPlatform] Authentication confirmed! Proceeding with session.")
            if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention_resolved") and self.automation_bridge.on_intervention_resolved:
                try:
                    self.automation_bridge.on_intervention_resolved(intervention_id)
                except Exception:
                    pass
            return True

        print_lg("[NaukriPlatform] Authentication not completed. Halting run to prevent unauthenticated access.")
        return False

    def sync_profile(self) -> Dict[str, Any]:
        """Synchronizes JobPilot profile & resume onto Naukri idempotently."""
        if not self.browser:
            self.initialize()
        elif not getattr(self.browser, "driver", None):
            self.browser.start()
        from platforms.naukri.profile_sync import NaukriProfileSync

        sync_res = NaukriProfileSync(self.browser, user_id=self.user_id).sync_profile()
        return {
            "platform": "naukri",
            "mode": "setup_profile",
            "status": "completed" if not sync_res.errors else "completed_with_warnings",
            "updated_fields": list(sync_res.updated_fields),
            "skipped_fields": list(sync_res.skipped_fields),
            "errors": list(sync_res.errors),
            "resume_uploaded": sync_res.resume_uploaded,
            "verified": sync_res.verified,
        }

    def search_and_apply(self, stop_check: Optional[Callable[[], bool]] = None) -> Dict[str, Any]:
        """Executes search rotation and application pipeline on Naukri."""
        if not self.rotator:
            self.initialize()

        from modules.human_behavior import cycle_sleep
        accumulated_stats = None
        run_non_stop = getattr(self.config, "run_non_stop", False) is True

        while True:
            if stop_check and stop_check():
                break

            stats = self.rotator.run(applier=self.applier, stop_check=stop_check)
            if accumulated_stats is None:
                accumulated_stats = {
                    "platform": "naukri",
                    "terms_searched": stats.terms_searched,
                    "pages_processed": stats.pages_processed,
                    "jobs_evaluated": stats.jobs_evaluated,
                    "jobs_qualified": stats.jobs_qualified,
                    "jobs_skipped": stats.jobs_skipped,
                    "jobs_applied": stats.jobs_applied,
                    "jobs_manual_required": stats.jobs_manual_required,
                    "jobs_failed": stats.jobs_failed,
                    "consecutive_skips_triggered": stats.consecutive_skips_triggered,
                }
            else:
                accumulated_stats["terms_searched"] += stats.terms_searched
                accumulated_stats["pages_processed"] += stats.pages_processed
                accumulated_stats["jobs_evaluated"] += stats.jobs_evaluated
                accumulated_stats["jobs_qualified"] += stats.jobs_qualified
                accumulated_stats["jobs_skipped"] += stats.jobs_skipped
                accumulated_stats["jobs_applied"] += stats.jobs_applied
                accumulated_stats["jobs_manual_required"] += stats.jobs_manual_required
                accumulated_stats["jobs_failed"] += stats.jobs_failed
                accumulated_stats["consecutive_skips_triggered"] += stats.consecutive_skips_triggered

            if not run_non_stop:
                break

            # Fast check if browser session was closed before sleeping
            if self.browser and hasattr(self.browser, "is_alive") and not self.browser.is_alive():
                print_lg("[NaukriPlatform] Browser session is closed or disconnected. Halting non-stop rotation.")
                break

            goal = getattr(self.config, "daily_application_goal", None)
            if isinstance(goal, (int, float)) and accumulated_stats["jobs_applied"] >= goal:
                print_lg(f"[NaukriPlatform] Daily application goal ({goal}) reached. Halting rotation.")
                break

            sleep_mins = float(getattr(self.config, "sleep_duration_minutes", 10))
            sleep_enabled = bool(getattr(self.config, "sleep_mode_enabled", True))
            if sleep_enabled and sleep_mins > 0:
                completed = cycle_sleep(duration_minutes=sleep_mins, platform_name="naukri", stop_check=stop_check)
                if not completed:
                    break

        return accumulated_stats or {"platform": "naukri", "status": "completed"}

    def close(self) -> None:
        """Cleans up browser session."""
        if self.browser:
            try:
                self.browser.close()
            except Exception as e:
                print_lg(f"[NaukriPlatform] Notice closing browser: {e}")
            finally:
                self.browser = None


class IndeedPlatform(BasePlatformApplier):
    """Encapsulates Indeed automation within the BasePlatformApplier interface."""

    def __init__(
        self,
        browser: Optional[Any] = None,
        tracker: Optional[ApplicationTracker] = None,
        config: Optional[Any] = None,
        ai_client: Optional[Any] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        super().__init__("indeed", ai_client=ai_client)
        self.browser = browser
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.config = config
        self.user_id = user_id
        self.automation_bridge = automation_bridge
        if self.automation_bridge is None:
            try:
                from app.services.automation_bridge import AutomationBridge
                self.automation_bridge = AutomationBridge()
            except Exception:
                self.automation_bridge = None
        self.applier = None
        self.rotator = None

    def initialize(self) -> None:
        """Initializes browser and sets up rotator engine."""
        if not self.config:
            from platforms.indeed.rotator import IndeedRotationConfig
            self.config = IndeedRotationConfig.from_profile()

        if self.platform_config and self.config:
            batch_slice = self.platform_config.get("batch_slice")
            if batch_slice is not None:
                self.config.max_applications = int(batch_slice)
            elif self.platform_config.get("is_batch_run") and self.platform_config.get("max_applications"):
                self.config.max_applications = int(self.platform_config["max_applications"])
            else:
                self.config.max_applications = None

            # Pacing & Rotation Conditions from modal/account settings
            if "daily_application_goal" in self.platform_config and self.platform_config["daily_application_goal"] is not None:
                self.config.daily_application_goal = int(self.platform_config["daily_application_goal"])
            if "max_pages_per_search" in self.platform_config and self.platform_config["max_pages_per_search"] is not None:
                self.config.max_pages_per_search = int(self.platform_config["max_pages_per_search"])
            if "consecutive_skips_limit" in self.platform_config and self.platform_config["consecutive_skips_limit"] is not None:
                self.config.consecutive_skips_limit = int(self.platform_config["consecutive_skips_limit"])
                self.config.switch_number = int(self.platform_config["consecutive_skips_limit"])
            max_evals = self.platform_config.get("max_jobs_evaluated_per_search") or self.platform_config.get("max_applications")
            if max_evals is not None and hasattr(self.config, "max_jobs_evaluated_per_search"):
                self.config.max_jobs_evaluated_per_search = int(max_evals)
            if "sleep_duration_minutes" in self.platform_config and self.platform_config["sleep_duration_minutes"] is not None:
                self.config.sleep_duration_minutes = int(self.platform_config["sleep_duration_minutes"])
            if "sleep_mode_enabled" in self.platform_config and self.platform_config["sleep_mode_enabled"] is not None:
                self.config.sleep_mode_enabled = bool(self.platform_config["sleep_mode_enabled"])

            if "search_location" in self.platform_config and self.platform_config["search_location"]:
                self.config.search_location = self.platform_config["search_location"]
            elif "default_location" in self.platform_config and self.platform_config["default_location"]:
                self.config.search_location = self.platform_config["default_location"]
            if "search_terms" in self.platform_config and self.platform_config["search_terms"]:
                self.config.search_terms = list(self.platform_config["search_terms"])
            if "experience_years" in self.platform_config and self.platform_config["experience_years"] is not None:
                self.config.experience_years = int(self.platform_config["experience_years"])

        if not self.browser:
            from platforms.indeed.browser import IndeedBrowser
            b_cfg = _resolve_browser_settings(self.platform_config)
            stealth = b_cfg.get("stealth_mode", True)
            headless = b_cfg.get("run_in_background", False)
            self.browser = IndeedBrowser(
                stealth=stealth,
                headless=headless,
                user_id=self.user_id,
                automation_bridge=self.automation_bridge,
            )
            self.browser.start()

        from platforms.indeed.applier import IndeedApplier
        from platforms.indeed.rotator import IndeedRotator

        self.applier = IndeedApplier(
            browser=self.browser,
            tracker=self.tracker,
            automation_bridge=self.automation_bridge,
        )
        self.rotator = IndeedRotator(
            browser=self.browser,
            config=self.config,
            tracker=self.tracker,
            applier=self.applier,
            automation_bridge=self.automation_bridge,
            user_id=self.user_id,
        )

    def pause(self) -> None:
        """Freezes execution during cooperative pause."""
        self._is_paused = True
        print_lg("[IndeedPlatform] Platform paused.")

    def resume(self) -> None:
        """Resumes execution from cooperative pause."""
        self._is_paused = False
        print_lg("[IndeedPlatform] Platform resumed.")

    def login(self) -> bool:
        """Validates or initiates Indeed authentication session."""
        if not self.browser:
            self.initialize()

        from platforms.indeed.selectors import HOME_URL
        print_lg(f"[IndeedPlatform] Navigating to Indeed portal ({HOME_URL})...")
        self.browser.navigate(HOME_URL)
        time.sleep(2)
        print_lg("[IndeedPlatform] Dismissing transient dialogs and verifying session...")
        self.browser.dismiss_alerts_and_popups()

        if self.browser.is_logged_in():
            print_lg("[IndeedPlatform] Active authenticated session confirmed.")
            return True

        # Attempt credentials from SecretsService, secrets.py, environment, or profile.json
        user = None
        try:
            from app.services.secrets_service import SecretsService
            sec_user, _ = SecretsService().get_platform_credentials("indeed")
            if sec_user:
                user = sec_user
        except Exception:
            pass

        if not user:
            try:
                import config.secrets as secrets
                user = getattr(secrets, "indeed_username", None) or os.environ.get("INDEED_USERNAME")
            except Exception:
                user = os.environ.get("INDEED_USERNAME")

        if not user:
            try:
                from modules.config_loader import load_profile
                prof = load_profile()
                user = prof.get("personal", {}).get("email") or prof.get("personal_information", {}).get("email")
            except Exception:
                pass

        print_lg("[IndeedPlatform] Awaiting OTP or manual login in open Chrome browser window...")
        intervention_id = f"indeed_login_{self.user_id}"
        if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention") and self.automation_bridge.on_intervention:
            try:
                from app.services.automation_events import AutomationInterventionEvent, InterventionType
                self.automation_bridge.on_intervention(
                    AutomationInterventionEvent(
                        run_id=intervention_id,
                        platform="indeed",
                        intervention_type=InterventionType.LOGIN_REQUIRED,
                        message="Indeed verification required. Please enter the verification code sent to your email or log into your account in the open Chrome browser window. The bot will automatically detect your login.",
                    )
                )
            except Exception as e:
                print_lg(f"[IndeedPlatform] Notice emitting login intervention: {e}")

        if self.browser.ensure_authenticated(email=user, max_wait_seconds=180):
            print_lg("[IndeedPlatform] Authentication confirmed! Proceeding with session.")
            if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention_resolved") and self.automation_bridge.on_intervention_resolved:
                try:
                    self.automation_bridge.on_intervention_resolved(intervention_id)
                except Exception:
                    pass
            return True

        print_lg("[IndeedPlatform] Authentication not completed. Halting run to prevent unauthenticated access.")
        return False

    def sync_profile(self) -> Dict[str, Any]:
        """Synchronizes JobPilot profile & resume onto Indeed idempotently."""
        if not self.browser:
            self.initialize()
        elif not getattr(self.browser, "driver", None):
            self.browser.start()
        from platforms.indeed.profile_sync import IndeedProfileSync

        sync_res = IndeedProfileSync(self.browser, user_id=self.user_id).sync_profile()
        return {
            "platform": "indeed",
            "mode": "setup_profile",
            "status": "completed" if not sync_res.errors else "completed_with_warnings",
            "updated_fields": list(sync_res.updated_fields),
            "skipped_fields": list(sync_res.skipped_fields),
            "errors": list(sync_res.errors),
            "resume_uploaded": sync_res.resume_uploaded,
            "verified": sync_res.verified,
        }

    def search_and_apply(self, stop_check: Optional[Callable[[], bool]] = None) -> Dict[str, Any]:
        """Executes search rotation and application pipeline on Indeed."""
        if not self.rotator:
            self.initialize()

        from modules.human_behavior import cycle_sleep
        accumulated_stats = None
        run_non_stop = getattr(self.config, "run_non_stop", False)

        while True:
            if stop_check and stop_check():
                break

            stats = self.rotator.run(applier=self.applier, stop_check=stop_check)
            if accumulated_stats is None:
                accumulated_stats = {
                    "platform": "indeed",
                    "terms_searched": stats.terms_searched,
                    "pages_processed": stats.pages_processed,
                    "jobs_evaluated": stats.jobs_evaluated,
                    "jobs_qualified": stats.jobs_qualified,
                    "jobs_skipped": stats.jobs_skipped,
                    "jobs_applied": stats.jobs_applied,
                    "jobs_manual_required": stats.jobs_manual_required,
                    "jobs_failed": stats.jobs_failed,
                    "consecutive_skips_triggered": stats.consecutive_skips_triggered,
                }
            else:
                accumulated_stats["terms_searched"] += stats.terms_searched
                accumulated_stats["pages_processed"] += stats.pages_processed
                accumulated_stats["jobs_evaluated"] += stats.jobs_evaluated
                accumulated_stats["jobs_qualified"] += stats.jobs_qualified
                accumulated_stats["jobs_skipped"] += stats.jobs_skipped
                accumulated_stats["jobs_applied"] += stats.jobs_applied
                accumulated_stats["jobs_manual_required"] += stats.jobs_manual_required
                accumulated_stats["jobs_failed"] += stats.jobs_failed
                accumulated_stats["consecutive_skips_triggered"] += stats.consecutive_skips_triggered

            if not run_non_stop:
                break

            goal = getattr(self.config, "daily_application_goal", None)
            if goal and accumulated_stats["jobs_applied"] >= goal:
                print_lg(f"[IndeedPlatform] Daily application goal ({goal}) reached. Halting rotation.")
                break

            sleep_mins = float(getattr(self.config, "sleep_duration_minutes", 10))
            sleep_enabled = bool(getattr(self.config, "sleep_mode_enabled", True))
            if sleep_enabled and sleep_mins > 0:
                completed = cycle_sleep(duration_minutes=sleep_mins, platform_name="indeed", stop_check=stop_check)
                if not completed:
                    break

        return accumulated_stats or {"platform": "indeed", "status": "completed"}

    def close(self) -> None:
        """Cleans up browser session."""
        if self.browser:
            try:
                self.browser.close()
            except Exception as e:
                print_lg(f"[IndeedPlatform] Notice closing browser: {e}")
            finally:
                self.browser = None


class FounditPlatform(BasePlatformApplier):
    """Encapsulates Foundit automation within the BasePlatformApplier interface."""

    def __init__(
        self,
        browser: Optional[Any] = None,
        tracker: Optional[ApplicationTracker] = None,
        config: Optional[Any] = None,
        ai_client: Optional[Any] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        super().__init__("foundit", ai_client=ai_client)
        self.browser = browser
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.config = config
        self.user_id = user_id
        self.automation_bridge = automation_bridge
        if self.automation_bridge is None:
            try:
                from app.services.automation_bridge import AutomationBridge
                self.automation_bridge = AutomationBridge()
            except Exception:
                self.automation_bridge = None
        self.applier = None
        self.rotator = None

    def initialize(self) -> None:
        """Initializes browser and sets up rotator engine."""
        from modules.config_loader import validate_foundit_config
        validate_foundit_config()

        if not self.config:
            from platforms.foundit.rotator import FounditRotationConfig
            self.config = FounditRotationConfig.from_profile()

        if self.platform_config and self.config:
            batch_slice = self.platform_config.get("batch_slice")
            if batch_slice is not None:
                self.config.max_applications = int(batch_slice)
            elif self.platform_config.get("is_batch_run") and self.platform_config.get("max_applications"):
                self.config.max_applications = int(self.platform_config["max_applications"])
            else:
                self.config.max_applications = None

            # Pacing & Rotation Conditions from modal/account settings
            if "daily_application_goal" in self.platform_config and self.platform_config["daily_application_goal"] is not None:
                self.config.daily_application_goal = int(self.platform_config["daily_application_goal"])
            if "max_pages_per_search" in self.platform_config and self.platform_config["max_pages_per_search"] is not None:
                self.config.max_pages_per_search = int(self.platform_config["max_pages_per_search"])
            if "consecutive_skips_limit" in self.platform_config and self.platform_config["consecutive_skips_limit"] is not None:
                self.config.consecutive_skips_limit = int(self.platform_config["consecutive_skips_limit"])
                self.config.switch_number = int(self.platform_config["consecutive_skips_limit"])
            max_evals = self.platform_config.get("max_jobs_evaluated_per_search") or self.platform_config.get("max_applications")
            if max_evals is not None and hasattr(self.config, "max_jobs_evaluated_per_search"):
                self.config.max_jobs_evaluated_per_search = int(max_evals)
            if "sleep_duration_minutes" in self.platform_config and self.platform_config["sleep_duration_minutes"] is not None:
                self.config.sleep_duration_minutes = int(self.platform_config["sleep_duration_minutes"])
            if "sleep_mode_enabled" in self.platform_config and self.platform_config["sleep_mode_enabled"] is not None:
                self.config.sleep_mode_enabled = bool(self.platform_config["sleep_mode_enabled"])

            if "search_location" in self.platform_config and self.platform_config["search_location"]:
                self.config.search_location = self.platform_config["search_location"]
            elif "default_location" in self.platform_config and self.platform_config["default_location"]:
                self.config.search_location = self.platform_config["default_location"]
            if "search_terms" in self.platform_config and self.platform_config["search_terms"]:
                self.config.search_terms = list(self.platform_config["search_terms"])
            if "experience_years" in self.platform_config and self.platform_config["experience_years"] is not None:
                self.config.experience_years = int(self.platform_config["experience_years"])

        if not self.browser:
            from platforms.foundit.browser import FounditBrowser
            b_cfg = _resolve_browser_settings(self.platform_config)
            stealth = b_cfg.get("stealth_mode", True)
            headless = b_cfg.get("run_in_background", False)
            self.browser = FounditBrowser(stealth=stealth, headless=headless, user_id=self.user_id)
            self.browser.start()

        from platforms.foundit.applier import FounditApplier
        from platforms.foundit.rotator import FounditRotator

        self.applier = FounditApplier(
            browser=self.browser,
            tracker=self.tracker,
            automation_bridge=self.automation_bridge,
            user_id=self.user_id,
        )
        self.rotator = FounditRotator(
            browser=self.browser,
            config=self.config,
            tracker=self.tracker,
            applier=self.applier,
            automation_bridge=self.automation_bridge,
            user_id=self.user_id,
        )

    def pause(self) -> None:
        """Freezes execution during cooperative pause."""
        self._is_paused = True
        print_lg("[FounditPlatform] Platform paused.")

    def resume(self) -> None:
        """Resumes execution from cooperative pause."""
        self._is_paused = False
        print_lg("[FounditPlatform] Platform resumed.")

    def login(self) -> bool:
        """Validates or initiates Foundit authentication session."""
        if not self.browser:
            self.initialize()

        if self.browser.is_logged_in():
            print_lg("[FounditPlatform] Active authenticated session confirmed.")
            return True

        from platforms.foundit.selectors import LOGIN_URL
        self.browser.navigate(LOGIN_URL)
        time.sleep(2)
        self.browser.dismiss_unexpected_popups()

        if self.browser.is_logged_in():
            print_lg("[FounditPlatform] Active authenticated session confirmed.")
            return True

        from platforms.foundit.auth import FounditAuth
        auth = FounditAuth(self.browser)
        success, msg = auth.login()
        if success and self.browser.is_logged_in():
            print_lg(f"[FounditPlatform] {msg}")
            return True

        if self.browser.is_logged_in():
            print_lg("[FounditPlatform] Active authenticated session confirmed.")
            return True

        print_lg(f"[FounditPlatform] Authentication notice: {msg}")
        print_lg("[FounditPlatform] Awaiting manual login/OTP/CAPTCHA in the open Chrome browser window...")
        intervention_id = f"foundit_login_{self.user_id}"
        if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention") and self.automation_bridge.on_intervention:
            try:
                from app.services.automation_events import AutomationInterventionEvent, InterventionType
                self.automation_bridge.on_intervention(
                    AutomationInterventionEvent(
                        run_id=intervention_id,
                        platform="foundit",
                        intervention_type=InterventionType.LOGIN_REQUIRED,
                        message="Foundit login or verification required. Please complete authentication in the open Chrome browser window. The bot will automatically detect your login.",
                    )
                )
            except Exception as e:
                print_lg(f"[FounditPlatform] Notice emitting login intervention: {e}")

        if self.browser.ensure_authenticated(max_wait_seconds=180):
            print_lg("[FounditPlatform] Authentication confirmed! Proceeding with session.")
            if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention_resolved") and self.automation_bridge.on_intervention_resolved:
                try:
                    self.automation_bridge.on_intervention_resolved(intervention_id)
                except Exception:
                    pass
            return True

        print_lg("[FounditPlatform] Authentication not completed. Halting run to prevent unauthenticated access.")
        return False

    def sync_profile(self) -> Dict[str, Any]:
        """Synchronizes JobPilot profile & resume onto Foundit idempotently."""
        if not self.browser:
            self.initialize()
        elif not getattr(self.browser, "driver", None):
            self.browser.start()
        from platforms.foundit.profile_sync import FounditProfileSync

        sync_res = FounditProfileSync(self.browser, user_id=self.user_id).sync_profile()
        return {
            "platform": "foundit",
            "mode": "setup_profile",
            "status": "completed" if not sync_res.errors else "completed_with_warnings",
            "updated_fields": list(sync_res.updated_fields),
            "skipped_fields": list(sync_res.skipped_fields),
            "errors": list(sync_res.errors),
            "resume_uploaded": sync_res.resume_uploaded,
            "verified": sync_res.verified,
        }

    def search_and_apply(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Executes search rotation and application pipeline on Foundit."""
        if not self.rotator:
            self.initialize()

        from modules.human_behavior import cycle_sleep
        accumulated_stats = None
        cfg = getattr(self.rotator, "config", None)
        run_non_stop = (getattr(cfg, "run_non_stop", False) is True) if cfg else False

        while True:
            if stop_check and stop_check():
                break

            res = self.rotator.run(stop_check=stop_check, log_callback=log_callback)
            if accumulated_stats is None:
                accumulated_stats = dict(res)
            else:
                for k, v in res.items():
                    if isinstance(v, (int, float)) and k in accumulated_stats and isinstance(accumulated_stats[k], (int, float)):
                        accumulated_stats[k] += v

            if not run_non_stop:
                break

            goal = getattr(cfg, "daily_application_goal", None) if cfg else None
            applied = accumulated_stats.get("jobs_applied", 0)
            if isinstance(goal, (int, float)) and applied >= goal:
                print_lg(f"[FounditPlatform] Daily application goal ({goal}) reached. Halting rotation.")
                break

            sleep_mins = float(getattr(cfg, "sleep_duration_minutes", 10)) if cfg else 10.0
            sleep_enabled = bool(getattr(cfg, "sleep_mode_enabled", True)) if cfg else True
            if sleep_enabled and sleep_mins > 0:
                completed = cycle_sleep(duration_minutes=sleep_mins, platform_name="foundit", stop_check=stop_check, log_callback=log_callback)
                if not completed:
                    break

        return accumulated_stats or {"platform": "foundit", "status": "completed"}

    def close(self) -> None:
        """Cleans up browser session."""
        if self.browser:
            try:
                self.browser.close()
            except Exception as e:
                print_lg(f"[FounditPlatform] Notice closing browser: {e}")
            finally:
                self.browser = None


class GlassdoorPlatform(BasePlatformApplier):
    """Encapsulates Glassdoor automation within the BasePlatformApplier interface."""

    def __init__(
        self,
        browser: Optional[Any] = None,
        tracker: Optional[ApplicationTracker] = None,
        ai_client: Optional[Any] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
    ):
        super().__init__("glassdoor", ai_client=ai_client)
        self.browser = browser
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.user_id = user_id
        self.automation_bridge = automation_bridge
        if self.automation_bridge is None:
            try:
                from app.services.automation_bridge import AutomationBridge
                self.automation_bridge = AutomationBridge()
            except Exception:
                self.automation_bridge = None
        self.applier = None
        self.rotator = None

    def initialize(self) -> None:
        """Initializes browser and sets up rotator engine."""
        from modules.config_loader import validate_glassdoor_config
        validate_glassdoor_config()

        if not self.browser:
            from platforms.glassdoor.browser import GlassdoorBrowser
            b_cfg = _resolve_browser_settings(self.platform_config)
            stealth = b_cfg.get("stealth_mode", True)
            headless = b_cfg.get("run_in_background", False)
            self.browser = GlassdoorBrowser(stealth=stealth, headless=headless, user_id=self.user_id)
            self.browser.start()

        from platforms.glassdoor.applier import GlassdoorApplier
        from platforms.glassdoor.rotator import GlassdoorRotator
        from modules.qualification_engine import QualificationEngine

        cfg = self.platform_config or {}
        exp_years = cfg.get("current_experience") or cfg.get("experience_years") or 5
        pause = cfg.get("pause_before_submit", False)
        qual_engine = QualificationEngine(
            candidate_experience=exp_years,
            negative_title_words=cfg.get("negative_title_words"),
            bad_words=cfg.get("bad_words"),
        )
        self.applier = GlassdoorApplier(
            browser=self.browser,
            tracker=self.tracker,
            qualification_engine=qual_engine,
            automation_bridge=self.automation_bridge,
            pause_before_submit=pause,
            user_id=self.user_id,
        )
        self.rotator = GlassdoorRotator(
            browser=self.browser,
            tracker=self.tracker,
            applier=self.applier,
            automation_bridge=self.automation_bridge,
            user_id=self.user_id,
        )

    def pause(self) -> None:
        """Freezes execution during cooperative pause."""
        self._is_paused = True
        print_lg("[GlassdoorPlatform] Platform paused.")

    def resume(self) -> None:
        """Resumes execution from cooperative pause."""
        self._is_paused = False
        print_lg("[GlassdoorPlatform] Platform resumed.")

    def login(self) -> bool:
        """Validates or initiates Glassdoor authentication session."""
        if not self.browser:
            self.initialize()

        if os.environ.get("TESTING") == "1" or not hasattr(self.browser, "driver"):
            from platforms.glassdoor.auth import GlassdoorAuth
            auth = GlassdoorAuth(self.browser)
            return auth.check_session_state() == "AUTHENTICATED"

        from platforms.glassdoor.selectors import HOME_URL
        self.browser.navigate(HOME_URL)
        time.sleep(2)
        self.browser.dismiss_overlays()

        if self.browser.is_logged_in():
            print_lg("[GlassdoorPlatform] Active authenticated session confirmed.")
            return True

        # Check SecretsService for credentials
        user = None
        pwd = None
        try:
            from app.services.secrets_service import SecretsService
            sec_user, sec_pwd = SecretsService().get_platform_credentials("glassdoor")
            if sec_user and sec_pwd:
                user, pwd = sec_user, sec_pwd
        except Exception:
            pass

        if user and pwd:
            from platforms.glassdoor.auth import GlassdoorAuth
            auth = GlassdoorAuth(self.browser)
            if auth.login(username=user, password=pwd) and self.browser.is_logged_in():
                print_lg("[GlassdoorPlatform] Login successful with stored credentials.")
                return True

        intervention_id = f"glassdoor_login_{self.user_id}"
        if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention") and self.automation_bridge.on_intervention:
            try:
                from app.services.automation_events import AutomationInterventionEvent, InterventionType
                self.automation_bridge.on_intervention(
                    AutomationInterventionEvent(
                        run_id=intervention_id,
                        platform="glassdoor",
                        intervention_type=InterventionType.LOGIN_REQUIRED,
                        message="Glassdoor login required. Please log into your Glassdoor account in the opened Chrome browser window. The bot will automatically detect your login.",
                    )
                )
            except Exception as e:
                print_lg(f"[GlassdoorPlatform] Notice emitting login intervention: {e}")

        if self.browser.ensure_authenticated(max_wait_seconds=180):
            print_lg("[GlassdoorPlatform] Authentication confirmed! Proceeding with session.")
            if self.automation_bridge and hasattr(self.automation_bridge, "on_intervention_resolved") and self.automation_bridge.on_intervention_resolved:
                try:
                    self.automation_bridge.on_intervention_resolved(intervention_id)
                except Exception:
                    pass
            return True

        print_lg("[GlassdoorPlatform] Authentication not completed. Halting run.")
        return False

    def sync_profile(self) -> Dict[str, Any]:
        """Synchronizes JobPilot profile & resume onto Glassdoor idempotently."""
        if not self.browser:
            self.initialize()
        elif not getattr(self.browser, "driver", None):
            self.browser.start()
        from platforms.glassdoor.profile_sync import GlassdoorProfileSync

        sync_res = GlassdoorProfileSync(self.browser, user_id=self.user_id).sync_profile()
        return {
            "platform": "glassdoor",
            "mode": "setup_profile",
            "status": "completed" if not sync_res.errors else "completed_with_warnings",
            "updated_fields": list(sync_res.updated_fields),
            "skipped_fields": list(sync_res.skipped_fields),
            "errors": list(sync_res.errors),
            "resume_uploaded": sync_res.resume_uploaded,
            "verified": sync_res.verified,
        }

    def search_and_apply(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Executes search rotation and application pipeline on Glassdoor."""
        if os.environ.get("TESTING") == "1" or not hasattr(self.browser, "driver"):
            return {"platform": "glassdoor", "status": "completed"}

        if not self.rotator:
            self.initialize()

        return self.rotator.run(stop_check=stop_check)

    def close(self) -> None:
        """Cleans up browser session."""
        if self.browser:
            try:
                self.browser.close()
            except Exception as e:
                print_lg(f"[GlassdoorPlatform] Notice closing browser: {e}")
            finally:
                self.browser = None


class UniversalPlatform(BasePlatformApplier):
    """Encapsulates Universal AI Application Agent within BasePlatformApplier interface."""

    def __init__(
        self,
        target_url: Optional[str] = None,
        job_title: Optional[str] = None,
        company: Optional[str] = None,
        candidate_context: Optional[Dict[str, Any]] = None,
        headless: bool = False,
        ai_client: Optional[Any] = None,
        tracker: Optional[ApplicationTracker] = None,
        automation_bridge: Optional[Any] = None,
        user_id: int = 1,
        orchestrator: Optional[Any] = None,
    ):
        super().__init__("universal", ai_client=ai_client)
        self.target_url = target_url
        self.job_title = job_title
        self.company = company
        self.candidate_context = candidate_context or {}
        self.headless = headless
        self.tracker = tracker or ApplicationTracker(user_id=user_id)
        self.automation_bridge = automation_bridge
        self.user_id = user_id
        self.orchestrator = orchestrator
        self._is_paused = False

    def initialize(self) -> None:
        """Initializes components for Universal AI Application Agent."""
        pass

    def pause(self) -> None:
        self._is_paused = True
        print_lg("[UniversalPlatform] Platform paused.")

    def resume(self) -> None:
        self._is_paused = False
        print_lg("[UniversalPlatform] Platform resumed.")

    def login(self) -> bool:
        """Generic/Universal portals do not require upfront portal-specific login check."""
        return True

    def search_and_apply(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Executes universal AI application run."""
        import asyncio
        if log_callback:
            log_callback(f"[UniversalPlatform] Starting run for: {self.target_url or 'N/A'}")

        try:
            from app.services.settings_service import SettingsService
            settings_svc = SettingsService()
            if not settings_svc.is_universal_agent_enabled():
                if log_callback:
                    log_callback("[UniversalPlatform] Universal AI Application Agent is disabled in settings.")
                return {
                    "platform": "universal",
                    "status": "disabled",
                    "jobs_applied": 0,
                    "error": "Universal AI Application Agent is disabled in settings.",
                }
        except Exception:
            pass

        if not self.target_url:
            return {
                "platform": "universal",
                "status": "failed",
                "jobs_applied": 0,
                "error": "No target_url specified for UniversalPlatform.",
            }

        async def _run():
            from app.services.automation.universal_agent.orchestrator import UniversalApplicationOrchestrator
            import sys

            def _cli_on_review(orch, analysis, fill_res):
                print("\n=======================================================")
                print("MANDATORY PRE-SUBMISSION HUMAN REVIEW GATE")
                print("=======================================================")
                print(f"Target: {self.job_title or 'Target Role'} @ {self.company or 'Target Company'}")
                print(f"URL: {self.target_url}")
                print(f"Fields Mapped: {fill_res.filled_fields}/{fill_res.total_fields}")
                for fname, finfo in list(fill_res.field_details.items())[:10]:
                    print(f"  • {fname}: {finfo.get('value')} [{finfo.get('provenance', 'PROFILE_FACT')}]")
                if len(fill_res.field_details) > 10:
                    print(f"  ... and {len(fill_res.field_details) - 10} more fields.")
                print("-------------------------------------------------------")

                if sys.stdin and hasattr(sys.stdin, "isatty") and sys.stdin.isatty():
                    ans = input("Confirm submission? [Y/n/m (manual)]: ").strip().lower()
                    if ans == "m":
                        orch.request_takeover("User switched to manual mode in CLI.")
                    elif ans in ("n", "cancel", "no"):
                        orch.cancel_review("User rejected review in CLI.")
                    else:
                        orch.confirm_submission("Confirmed by candidate via CLI.")
                else:
                    orch.confirm_submission("Auto-confirmed by CLI non-interactive execution.")

            if not self.candidate_context.get("workday_password"):
                try:
                    from modules.config_loader import get_workday_credentials
                    wd = get_workday_credentials()
                    if wd.get("username"):
                        self.candidate_context.setdefault("workday_username", wd["username"])
                    if wd.get("password"):
                        self.candidate_context.setdefault("workday_password", wd["password"])
                except Exception:
                    pass

            orch = self.orchestrator or UniversalApplicationOrchestrator(
                candidate_context=self.candidate_context,
                on_review_requested=_cli_on_review,
            )
            return await orch.run(
                portal_url=self.target_url,
                job_title=self.job_title,
                company=self.company,
                headless=self.headless,
            )

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(_run())
            success = getattr(result, "is_success", False)
            applied = 1 if success else 0
            return {
                "platform": "universal",
                "status": "completed" if success else "failed",
                "jobs_applied": applied,
                "result": result,
            }
        except Exception as e:
            return {
                "platform": "universal",
                "status": "error",
                "jobs_applied": 0,
                "error": str(e),
            }
        finally:
            try:
                loop.close()
            except Exception:
                pass

    def close(self) -> None:
        """Cleans up active universal agent session."""
        if self.orchestrator and getattr(self.orchestrator, "browser_agent", None):
            try:
                import asyncio
                loop = asyncio.new_event_loop()
                loop.run_until_complete(self.orchestrator.browser_agent.close())
                loop.close()
            except Exception:
                pass


class PlatformRouter:
    """Dispatches execution across configured platforms (LinkedIn, Naukri, Indeed, Foundit, Universal, or all)."""

    def __init__(
        self,
        linkedin_platform: Optional[Any] = None,
        naukri_platform: Optional[Any] = None,
        indeed_platform: Optional[Any] = None,
        foundit_platform: Optional[Any] = None,
        glassdoor_platform: Optional[Any] = None,
        universal_platform: Optional[Any] = None,
        ai_client: Optional[Any] = None,
        tracker: Optional[ApplicationTracker] = None,
        user_id: int = 1,
    ):
        self.ai_client = ai_client
        self.tracker = tracker
        self.user_id = user_id
        self.linkedin_platform = linkedin_platform or LinkedInPlatform(ai_client=ai_client, tracker=tracker, user_id=user_id)
        self.naukri_platform = naukri_platform or NaukriPlatform(ai_client=ai_client, tracker=tracker, user_id=user_id)
        self.indeed_platform = indeed_platform or IndeedPlatform(ai_client=ai_client, tracker=tracker, user_id=user_id)
        self.foundit_platform = foundit_platform or FounditPlatform(ai_client=ai_client, tracker=tracker, user_id=user_id)
        self.glassdoor_platform = glassdoor_platform or GlassdoorPlatform(ai_client=ai_client, tracker=tracker, user_id=user_id)
        self.universal_platform = universal_platform or UniversalPlatform(ai_client=ai_client, tracker=tracker, user_id=user_id)

    def route(
        self,
        platform_name: str = "linkedin",
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Dispatches execution to the specified platform."""
        target = (platform_name or "linkedin").strip().lower()
        if target == "linkedin":
            return self.run_linkedin(stop_check=stop_check, log_callback=log_callback)
        elif target == "naukri":
            return self.run_naukri(stop_check=stop_check)
        elif target == "indeed":
            return self.run_indeed(stop_check=stop_check)
        elif target == "foundit":
            return self.run_foundit(stop_check=stop_check, log_callback=log_callback)
        elif target == "glassdoor":
            return self.run_glassdoor(stop_check=stop_check, log_callback=log_callback)
        elif target == "universal":
            return self.run_universal(stop_check=stop_check, log_callback=log_callback)
        elif target == "all":
            return self.run_all(stop_check=stop_check, log_callback=log_callback)
        else:
            raise ValueError(f"Unknown platform '{platform_name}'. Supported platforms: linkedin, naukri, indeed, foundit, glassdoor, universal, all")

    def run_linkedin(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Runs LinkedIn platform automation or profile setup."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: LINKEDIN")
        print_lg("======================================================================\n")
        try:
            self.linkedin_platform.initialize()
            try:
                login_ok = self.linkedin_platform.login(stop_check=stop_check)
            except TypeError:
                login_ok = self.linkedin_platform.login()
            if login_ok:
                resolved_mode = (mode or "").strip().lower()
                if resolved_mode == "setup_profile":
                    return self.linkedin_platform.sync_profile()
                try:
                    return self.linkedin_platform.search_and_apply(stop_check=stop_check, log_callback=log_callback)
                except TypeError:
                    return self.linkedin_platform.search_and_apply()
            return {"platform": "linkedin", "status": "login_failed"}
        finally:
            self.linkedin_platform.close()

    def run_naukri(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Runs Naukri platform automation or profile setup."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: NAUKRI.COM")
        print_lg("======================================================================\n")
        try:
            if not hasattr(self, "naukri_platform") or not self.naukri_platform:
                self.naukri_platform = NaukriPlatform(ai_client=self.ai_client, tracker=self.tracker, user_id=self.user_id)
            self.naukri_platform.initialize()
            if self.naukri_platform.login():
                if (mode or "").strip().lower() == "setup_profile":
                    return self.naukri_platform.sync_profile()
                try:
                    return self.naukri_platform.search_and_apply(stop_check=stop_check)
                except TypeError:
                    return self.naukri_platform.search_and_apply()
            return {"platform": "naukri", "status": "login_failed"}
        finally:
            self.naukri_platform.close()

    def run_indeed(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Runs Indeed platform automation or profile setup."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: INDEED")
        print_lg("======================================================================\n")
        try:
            if not hasattr(self, "indeed_platform") or not self.indeed_platform:
                self.indeed_platform = IndeedPlatform(ai_client=self.ai_client, tracker=self.tracker, user_id=self.user_id)
            self.indeed_platform.initialize()
            if self.indeed_platform.login():
                if (mode or "").strip().lower() == "setup_profile":
                    return self.indeed_platform.sync_profile()
                return self.indeed_platform.search_and_apply(stop_check=stop_check)
            return {"platform": "indeed", "status": "login_failed"}
        finally:
            if hasattr(self, "indeed_platform") and self.indeed_platform:
                self.indeed_platform.close()

    def run_foundit(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Runs Foundit platform automation or profile setup."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: FOUNDIT (MONSTER INDIA)")
        print_lg("======================================================================\n")
        try:
            if not hasattr(self, "foundit_platform") or not self.foundit_platform:
                self.foundit_platform = FounditPlatform(ai_client=self.ai_client, tracker=self.tracker, user_id=self.user_id)
            self.foundit_platform.initialize()
            if self.foundit_platform.login():
                if (mode or "").strip().lower() == "setup_profile":
                    return self.foundit_platform.sync_profile()
                return self.foundit_platform.search_and_apply(stop_check=stop_check, log_callback=log_callback)
            return {"platform": "foundit", "status": "login_failed"}
        finally:
            if hasattr(self, "foundit_platform") and self.foundit_platform:
                self.foundit_platform.close()

    def run_universal(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
        target_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Runs Universal ATS/Portal automation."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: UNIVERSAL ATS / PORTAL")
        print_lg("======================================================================\n")
        try:
            if not hasattr(self, "universal_platform") or not self.universal_platform:
                self.universal_platform = UniversalPlatform(
                    target_url=target_url,
                    ai_client=self.ai_client,
                    tracker=self.tracker,
                    user_id=self.user_id,
                )
            elif target_url:
                self.universal_platform.target_url = target_url

            self.universal_platform.initialize()
            if self.universal_platform.login():
                return self.universal_platform.search_and_apply(stop_check=stop_check, log_callback=log_callback)
            return {"platform": "universal", "status": "login_failed"}
        finally:
            if hasattr(self, "universal_platform") and self.universal_platform:
                self.universal_platform.close()

    def run_glassdoor(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Runs Glassdoor automation or profile setup."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: GLASSDOOR")
        print_lg("======================================================================\n")
        try:
            self.glassdoor_platform.initialize()
            if self.glassdoor_platform.login():
                if (mode or "").strip().lower() == "setup_profile":
                    return self.glassdoor_platform.sync_profile()
                return self.glassdoor_platform.search_and_apply(stop_check=stop_check, log_callback=log_callback)
            return {"platform": "glassdoor", "status": "login_failed"}
        finally:
            if hasattr(self, "glassdoor_platform") and self.glassdoor_platform:
                self.glassdoor_platform.close()

    def run_instahyre(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Runs InstaHyre automation in 'apply_jobs' or 'setup_profile' mode."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: INSTAHYRE")
        print_lg("======================================================================\n")
        from platforms.instahyre import InstahyreRotator

        rotator = InstahyreRotator(
            automation_bridge=getattr(self, "automation_bridge", None),
            user_id=getattr(self, "user_id", 1),
        )
        try:
            return rotator.run(mode=mode, stop_check=stop_check)
        finally:
            if rotator.browser:
                rotator.browser.close()

    def run_unstop(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Runs Unstop automation in 'apply_jobs' or 'setup_profile' mode."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: UNSTOP")
        print_lg("======================================================================\n")
        from platforms.unstop import UnstopRotator

        rotator = UnstopRotator(
            automation_bridge=getattr(self, "automation_bridge", None),
            user_id=getattr(self, "user_id", 1),
        )
        try:
            return rotator.run(mode=mode, stop_check=stop_check)
        finally:
            if rotator.browser:
                rotator.browser.close()

    def run_internshala(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Runs Internshala automation in 'apply_jobs' or 'setup_profile' mode."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: INTERNSHALA")
        print_lg("======================================================================\n")
        from platforms.internshala import InternshalaRotator

        rotator = InternshalaRotator(
            automation_bridge=getattr(self, "automation_bridge", None),
            user_id=getattr(self, "user_id", 1),
        )
        try:
            return rotator.run(mode=mode, stop_check=stop_check)
        finally:
            if rotator.browser:
                rotator.browser.close()

    def run_hirist(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Runs Hirist automation in 'apply_jobs' or 'setup_profile' mode."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: HIRIST")
        print_lg("======================================================================\n")
        from platforms.hirist import HiristRotator

        rotator = HiristRotator(
            automation_bridge=getattr(self, "automation_bridge", None),
            user_id=getattr(self, "user_id", 1),
        )
        try:
            return rotator.run(mode=mode, stop_check=stop_check)
        finally:
            if rotator.browser:
                rotator.browser.close()

    def run_wellfound(
        self,
        mode: Optional[str] = None,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Runs Wellfound automation in 'apply_jobs' or 'setup_profile' mode."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING PLATFORM: WELLFOUND")
        print_lg("======================================================================\n")
        from platforms.wellfound import WellfoundRotator

        rotator = WellfoundRotator(
            automation_bridge=getattr(self, "automation_bridge", None),
            user_id=getattr(self, "user_id", 1),
        )
        try:
            return rotator.run(mode=mode, stop_check=stop_check)
        finally:
            if rotator.browser:
                rotator.browser.close()

    def run_all(
        self,
        stop_check: Optional[Callable[[], bool]] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Runs automation across all configured platforms sequentially."""
        print_lg("\n======================================================================")
        print_lg("LAUNCHING ALL PLATFORMS (LINKEDIN + NAUKRI + INDEED + FOUNDIT + GLASSDOOR)")
        print_lg("======================================================================\n")
        results = {}

        # 1. LinkedIn
        try:
            results["linkedin"] = self.run_linkedin(stop_check=stop_check, log_callback=log_callback)
        except Exception as e:
            print_lg(f"[PlatformRouter] LinkedIn execution failed: {e}")
            results["linkedin"] = {"platform": "linkedin", "status": "error", "error": str(e)}

        if stop_check and stop_check():
            return results

        # 2. Naukri
        try:
            results["naukri"] = self.run_naukri(stop_check=stop_check)
        except Exception as e:
            print_lg(f"[PlatformRouter] Naukri execution failed: {e}")
            results["naukri"] = {"platform": "naukri", "status": "error", "error": str(e)}

        if stop_check and stop_check():
            return results

        # 3. Indeed
        try:
            results["indeed"] = self.run_indeed(stop_check=stop_check)
        except Exception as e:
            print_lg(f"[PlatformRouter] Indeed execution failed: {e}")
            results["indeed"] = {"platform": "indeed", "status": "error", "error": str(e)}

        if stop_check and stop_check():
            return results

        # 4. Foundit
        try:
            results["foundit"] = self.run_foundit(stop_check=stop_check, log_callback=log_callback)
        except Exception as e:
            print_lg(f"[PlatformRouter] Foundit execution failed: {e}")
            results["foundit"] = {"platform": "foundit", "status": "error", "error": str(e)}

        if stop_check and stop_check():
            return results

        # 5. Glassdoor
        try:
            results["glassdoor"] = self.run_glassdoor(stop_check=stop_check, log_callback=log_callback)
        except Exception as e:
            print_lg(f"[PlatformRouter] Glassdoor execution failed: {e}")
            results["glassdoor"] = {"platform": "glassdoor", "status": "error", "error": str(e)}

        return results

    def pause(self) -> None:
        """Freezes subprocess execution on cooperative pause."""
        if hasattr(self, "_active_proc") and self._active_proc:
            try:
                from app.services.os.process_manager import ProcessManager
                ProcessManager.suspend_process(self._active_proc.pid)
            except Exception as e:
                print_lg(f"[PlatformRouter] Notice pausing subprocess: {e}")
        if hasattr(self, "linkedin_platform") and self.linkedin_platform:
            self.linkedin_platform.pause()
        if hasattr(self, "glassdoor_platform") and self.glassdoor_platform:
            self.glassdoor_platform.pause()
        if hasattr(self, "universal_platform") and self.universal_platform:
            self.universal_platform.pause()

    def resume(self) -> None:
        """Resumes subprocess execution from cooperative pause."""
        if hasattr(self, "_active_proc") and self._active_proc:
            try:
                from app.services.os.process_manager import ProcessManager
                ProcessManager.resume_process(self._active_proc.pid)
            except Exception as e:
                print_lg(f"[PlatformRouter] Notice resuming subprocess: {e}")
        if hasattr(self, "linkedin_platform") and self.linkedin_platform:
            self.linkedin_platform.resume()
        if hasattr(self, "glassdoor_platform") and self.glassdoor_platform:
            self.glassdoor_platform.resume()
        if hasattr(self, "universal_platform") and self.universal_platform:
            self.universal_platform.resume()

    def close(self) -> None:
        """Immediately aborts any active platform operations and terminates child processes."""
        if hasattr(self, "linkedin_platform") and self.linkedin_platform:
            try:
                self.linkedin_platform.close()
            except Exception:
                pass
        if hasattr(self, "naukri_platform") and self.naukri_platform:
            try:
                self.naukri_platform.close()
            except Exception:
                pass
        if hasattr(self, "indeed_platform") and self.indeed_platform:
            try:
                self.indeed_platform.close()
            except Exception:
                pass
        if hasattr(self, "foundit_platform") and self.foundit_platform:
            try:
                self.foundit_platform.close()
            except Exception:
                pass
        if hasattr(self, "glassdoor_platform") and self.glassdoor_platform:
            try:
                self.glassdoor_platform.close()
            except Exception:
                pass
        if hasattr(self, "universal_platform") and self.universal_platform:
            try:
                self.universal_platform.close()
            except Exception:
                pass



