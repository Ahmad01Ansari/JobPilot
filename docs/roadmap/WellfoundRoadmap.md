# JobPilot — Wellfound Automation Roadmap

**Document Version:** 1.0.0  
**Target Portal:** `https://wellfound.com/` (`/login`, `/profile/edit`, `/profile/edit/resume`, `/jobs`)  
**Reference Documents:**
- [InstaHyre Roadmap](file:///home/ahmad10raza/Documents/Mastering/JobPilot/docs/roadmap/InstahyreRoadmap.md)
- [BasePlatform Interface](file:///home/ahmad10raza/Documents/Mastering/JobPilot/platforms/base_platform.py)
- [Universal Automation Agent Roadmap](file:///home/ahmad10raza/Documents/Mastering/JobPilot/docs/roadmap/UniversalAutomationAgent.md)

---

## Safeguards Retained from InstaHyre

1. **Single Isolated Visible Chrome Session:** `WellfoundBrowser` uses `~/.jobpilot-wellfound-profile` with `cleanup_stale_profile_locks` and `undetected_chromedriver` (`version_main` matched to installed Chrome).
2. **SecretsService Credentials:** Credentials are stored encrypted in `SecretsService` and never logged or committed.
3. **Live DOM Verified Selectors:** Every selector in `platforms/wellfound/selectors.py` was verified against live Wellfound `/login`, `/profile/edit`, `/profile/edit/resume`, and `/jobs` DOM.
4. **One-Click Profile Setup:** Both `Platforms -> Wellfound -> Setup Profile` and AI Copilot `setup wellfound profile` launch `setup_profile` directly via `candidate_context["wellfound_mode"]` without altering saved `apply_mode`.
5. **Keyword-Driven Search Loop:** `WellfoundRotator` processes initial `/jobs` results and then iterates through all configured `search_terms` via Wellfound's React-Select search bar.
6. **External Portal Tab Capture & Cleanup:** `WellfoundApplier` tracks `window_handles` before clicking Apply, switches to any opened external tab to capture `application_url`, closes the external tab, and persists `state="EXTERNAL"` (`COMPANY_PORTAL`) with `application_url` and `description` inside `ApplicationTracker.record_state(job_dict, ...)`.
