# JobPilot — InstaHyre Automation Roadmap

**Document Version:** 1.0.0  
**Target Portal:** `https://www.instahyre.com/` (`/candidate/profile/`, `/candidate/opportunities/`)  
**Reference Documents:**
- [Naukri Roadmap](file:///home/ahmad10raza/Documents/Mastering/JobPilot/docs/roadmap/naukri360/roadmap.md)
- [Indeed Visual Research Report](file:///home/ahmad10raza/Documents/Mastering/JobPilot/docs/indeed_visual_research_report.md)
- [BasePlatform Interface](file:///home/ahmad10raza/Documents/Mastering/JobPilot/platforms/base_platform.py)
- [Universal Automation Agent Roadmap](file:///home/ahmad10raza/Documents/Mastering/JobPilot/docs/roadmap/UniversalAutomationAgent.md)

---

## Target Architecture

```text
                         runAiBot.py / Desktop UI
                                    │
                                    ▼
                           ┌────────────────┐
                           │ PlatformRouter │
                           └────────┬───────┘
                                    │
                          ┌─────────┴─────────┐
                          ▼                   ▼
                 InstahyreMode:          InstahyreMode:
               SETUP_PROFILE              APPLY_JOBS
                     │                        │
                     ▼                        ▼
          /candidate/profile/     /candidate/opportunities/
          (Sync JobPilot DB       (Discover -> Qualify ->
           Profile, Exp,           Easy Apply / Company Portal)
           Projects, Links,                   │
           Resume PDF)                        ▼
                                    ApplicationTracker
                                    + AutomationBridge
```

---

## Phase 1 — Discovery & Architecture Alignment

### Goal
Align InstaHyre with JobPilot's standard modular platform contract (`platforms/instahyre/`), credential storage (`SecretsService`), and UI configuration (`PlatformService` + Settings).

### Deliverables
1. **Module Layout (`platforms/instahyre/`):**
   - `__init__.py`
   - `browser.py` (`InstahyreBrowser` using `~/.jobpilot-instahyre-profile` via `AppPaths.get_profiles_dir()` and `cleanup_stale_profile_locks`)
   - `auth.py` (`InstahyreAuth` — persistent session check, credential login via `SecretsService`, Cloudflare/CAPTCHA human-in-the-loop pause via `AutomationBridge`)
   - `profile_sync.py` (`InstahyreProfileSync` — Mode 1: **Set up your profile**)
   - `selectors.py` (centralized CSS/XPath selectors with multi-fallback tuples)
   - `search.py` & `parser.py` (opportunity discovery, job ID extraction, Easy Apply vs Company Portal classification)
   - `applier.py`, `form.py`, `submitter.py` (Mode 2: **Apply to jobs** — Easy Apply + External Company Portal)
   - `rotator.py` (orchestrates search rotation, qualification, dedup, and submission)
2. **Configuration & Secrets Parity:**
   - Add `"instahyre"` to `SUPPORTED_PLATFORMS` in `platforms/base_platform.py`, `PlatformService`, and `URLSecurityValidator.PLATFORM_DOMAINS` (`instahyre.com`).
   - Store credentials exclusively in `SecretsService` (never in `config/profile.json`, logs, or docs).
   - Add `instahyre` run mode option (`apply_jobs` vs `setup_profile`) and `apply_mode` (`easy_apply_only` vs `hybrid`) matching Naukri/Indeed/Foundit/Glassdoor.

---

## Phase 2 — Live UI & DOM Element Discovery

### Live Discovery Finding (Completed Baseline Check)
- **Cloudflare Protection Detected:** Probing `https://www.instahyre.com/candidate/profile/` and `/candidate/opportunities/` in headless Chrome returned Cloudflare's `"Just a moment... / Performing security verification"` gate (`0` form fields visible).
- **Mandatory Architectural Consequence:**
  - InstaHyre automation **must** run in **visible (non-headless) Chrome** with an isolated persistent profile (`~/.jobpilot-instahyre-profile`), matching Indeed and Foundit.
  - Whenever Cloudflare/Turnstile appears, `InstahyreAuth` / `CaptchaDetector` must pause via `AutomationBridge.handle_intervention(InterventionType.CAPTCHA_DETECTED)` and let the user complete verification once (cookies persist in the profile afterward).

### Interactive DOM Audit Checklist (To Run in Visible Chrome Session)
1. **Login & Auth Flow:**
   - Capture exact selectors for email input, password input, login submit button, and any post-login onboarding/phone/OTP modals.
2. **Profile Setup Tabs (`/candidate/profile/`):**
   - Map all profile sections and modals:
     - Personal / Basic details (name, phone, current location, preferred locations, notice period, CTC/expected CTC)
     - Work Experience (add/edit company, role, start/end dates, description)
     - Projects & Portfolio / GitHub / LinkedIn URLs
     - Skills tags (typeahead autocomplete behavior)
     - Resume upload (`input[type='file']`)
     - Any confirmation/save toast or unsaved-changes modal
3. **Opportunities & Apply Flows (`/candidate/opportunities/`):**
   - Map filter controls (role/skills, location, experience, salary), opportunity cards, and pagination/infinite scroll.
   - Map **Easy Apply** ("Apply" modal / one-click / screening questions) vs **Company Portal** (external redirect URL / new tab handoff to `UniversalApplicationAgent` or `EXTERNAL` tracking).
   - Document all dismissible popups/banners (profile completion prompts, referral/newsletter modals, "Interested / Not Interested" dialogs).

---

## Phase 3 — Mode 1: "Set Up Your Profile" Automation

### Goal
Provide a dedicated **"Set Up InstaHyre Profile"** action (CLI `--platform instahyre --mode setup-profile` and UI button in Settings/Platforms) that syncs the user's verified JobPilot profile into `/candidate/profile/`.

### Workflow
1. Launch `InstahyreBrowser` (visible Chrome, persistent profile) and verify authentication (`InstahyreAuth.ensure_authenticated()`).
2. Load verified candidate snapshot from `ProfileService` + `ResumeService` (`User`, `Profile`, `ProfessionalProfile`, work experiences, education, projects, links, default PDF resume).
3. Navigate to `https://www.instahyre.com/candidate/profile/` and sequentially update:
   - Basic info & compensation/notice period
   - Skills (typeahead selection with verification)
   - Work Experience entries (idempotent check to avoid duplicating existing entries)
   - Projects & Links (GitHub, LinkedIn, Portfolio)
   - Default Resume PDF upload (via `ResumeService.get_default_resume()`)
4. Dismiss any unexpected modals, verify save confirmation, and return a structured `ProfileSyncResult` (fields updated, skipped, warnings).

---

## Phase 4 — Mode 2: Job Discovery & Dual-Mode Apply Engine

### Goal
Implement full search, qualification, and dual-mode application (`Easy Apply` + `Company Portal`) with full parity to Naukri, Indeed, Glassdoor, and Foundit.

### Workflow
1. **Discovery (`search.py` & `parser.py`):**
   - Navigate to `/candidate/opportunities/`, apply user search filters, extract job ID, title, company, location, experience range, skills, and apply type (`EASY_APPLY` vs `EXTERNAL`).
2. **Qualification & Deduplication:**
   - Run `QualificationEngine` (including Eligibility & Language Gates, negative title keywords, experience bounds, and `JobDeduplicationService`).
3. **Dual-Mode Apply (`applier.py`, `form.py`, `submitter.py`):**
   - **Easy Apply:** Click Apply, handle any inline confirmation or screening questions via `QnAEngine` (with `PromptSecurityGuard` + `EchoTrapGuard` and `AutomationBridge` human-in-the-loop pause if unanswered), verify submission confirmation, and record `SUBMITTED` in `ApplicationTracker`.
   - **Company Portal:** Extract external URL, validate via `URLSecurityValidator`, and either record `EXTERNAL` (Easy Apply Only mode) or hand off to `UniversalApplicationAgent` (Hybrid mode) depending on `apply_mode`.
4. **Safety & Error Discipline:**
   - Never swallow errors silently (`FAILED` vs `STATUS_UNKNOWN` vs `MANUAL_REQUIRED`).
   - Always dismiss modals/interventions between jobs so no stale popup leaks across applications.

---

## Phase 5 — Batched Testing, Error Discovery & Hardening

### Test Batches
1. **Batch 1 — Unit & Contract Tests (Offline):**
   - `tests/test_instahyre_config_and_secrets.py`: `SecretsService` wiring, `PlatformService` config, `URLSecurityValidator` domain allowance.
   - `tests/test_instahyre_parser_and_selectors.py`: HTML fixture parsing for opportunity cards, Easy Apply vs Company Portal classification, and profile tab DOM fixtures.
2. **Batch 2 — Profile Sync & Applier Scenario Tests (Mocked Driver):**
   - `tests/test_instahyre_profile_sync.py`: Idempotent experience/project sync, resume upload, modal dismissal.
   - `tests/test_instahyre_applier_and_rotator.py`: Easy Apply submission, screening QnA + `AutomationBridge` pause, Company Portal external handling, `pause_before_submit` gate, and Cloudflare `CAPTCHA_DETECTED` pause.
3. **Batch 3 — Live Verification & Bug Triage:**
   - Run visible Chrome session (`--check-config`, Mode 1 profile sync dry/live check, Mode 2 opportunity scan + apply test).
   - Triage any DOM/selector drift or unexpected popups, add regression tests, and run full 3-gate release check (`py_compile`, `unittest`, `run_desktop.py --offscreen --test-run`).
