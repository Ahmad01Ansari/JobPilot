# Hirist Automation Roadmap

## Overview
End-to-end Hirist (`https://www.hirist.tech/`) automation engine integrated into JobPilot AI with two execution modes:
1. `setup_profile`: Synchronizes resume PDF, skills (`WebDriverWait` autocomplete), and profile sections on `/myprofile` against the active JobPilot user profile.
2. `apply_jobs`: UI-driven keyword search (`input[name='query']` + `Search`), multi-user title & JD/skills matching (`platforms/jd_matcher.py`), isolated tab Easy Apply submission, AI screening answers, and external redirect capture.

## Verification
- Unit & contract tests: `.venv/bin/python -m unittest tests/test_hirist_platform.py`
- Pre-flight config check: `.venv/bin/python runAiBot.py --platform hirist --check-config`
- Headless UI check: `.venv/bin/python run_desktop.py --offscreen --test-run`
