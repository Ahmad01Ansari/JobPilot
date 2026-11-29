# Internshala Automation Roadmap

## Overview
End-to-end Internshala (`https://internshala.com/`) automation engine integrated into JobPilot AI with two execution modes:
1. `setup_profile`: Audits and synchronizes skills, career objective, and resume sections on `/student/resume` against the active JobPilot user profile.
2. `apply_jobs`: Keyword-driven job search (`/jobs/keywords-<slug>/page-<n>/`), relevance filtering, isolated tab Easy Apply submission, AI screening answers, and external redirect capture.

## Architecture
- `platforms/internshala/browser.py`: Isolated persistent Chrome session (`~/.jobpilot-internshala-profile`) using `undetected_chromedriver`, `cleanup_stale_profile_locks`, and `ensure_ssl_certificates`.
- `platforms/internshala/auth.py`: Cookie/session verification, encrypted password login via `SecretsService`, and cooperative human-in-the-loop pause via `AutomationBridge` for security gates.
- `platforms/internshala/profile_sync.py`: Validates `/student/resume` skills (`WebDriverWait` on autocomplete dropdowns) and career objective against `ProfileService`.
- `platforms/internshala/parser.py`: Extracts job cards (`.individual_internship`) and job detail descriptions/skills.
- `platforms/internshala/applier.py`: Validates URLs via `URLSecurityValidator`, opens jobs in isolated tabs, handles `confirm_availability` & `custom_question_radio_*`, generates real-time AI answers respecting `maxlength`, and verifies submission confirmation before recording `SUBMITTED`.
- `platforms/internshala/rotator.py`: Multi-keyword pagination loop, negative-keyword & domain relevance filter (`_is_relevant_job`), `JobSyncService` integration, and `ApplicationTracker` deduplication.

## Verification
- Unit & contract tests: `.venv/bin/python -m unittest tests/test_internshala_platform.py`
- Pre-flight config check: `.venv/bin/python runAiBot.py --platform internshala --check-config`
- Headless UI check: `.venv/bin/python run_desktop.py --offscreen --test-run`
