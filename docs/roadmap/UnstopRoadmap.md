# JobPilot — Unstop Automation Roadmap

**Document Version:** 1.0.0  
**Target Portal:** `https://unstop.com/` (`/auth/login?returnUrl=%2F`, `/profile`, `/job?oppstatus=open`)  
**Reference Documents:**
- [InstaHyre Roadmap](file:///home/ahmad10raza/Documents/Mastering/JobPilot/docs/roadmap/InstahyreRoadmap.md)
- [Wellfound Roadmap](file:///home/ahmad10raza/Documents/Mastering/JobPilot/docs/roadmap/WellfoundRoadmap.md)
- [BasePlatform Interface](file:///home/ahmad10raza/Documents/Mastering/JobPilot/platforms/base_platform.py)

---

## Safeguards Retained from InstaHyre & Wellfound

1. **Single Isolated Visible Chrome Session:** `UnstopBrowser` uses `~/.jobpilot-unstop-profile` with `cleanup_stale_profile_locks`, `undetected_chromedriver`, `--disable-popup-blocking`, and `--disable-notifications`.
2. **Password Login + Human-in-the-Loop CAPTCHA:** `UnstopAuth` selects `Login with Password` (no OTP), fills `SecretsService` credentials, dispatches Angular input/change events, and pauses via `AutomationBridge` (`CAPTCHA_DETECTED`) if reCAPTCHA requires one-time human completion.
3. **One-Click Profile Setup:** Both `Platforms -> Unstop -> Setup Profile` and AI Copilot `setup unstop profile` launch `setup_profile` directly via `candidate_context["unstop_mode"]`.
4. **Native New-Tab Job Opening + Keyword Search:** `UnstopRotator` iterates across `['RPA Developer', 'Automation Anywhere Developer', 'Automation Engineer', 'Python Automation']` with pagination; `UnstopApplier` opens each job in a native `switch_to.new_window("tab")` tab and closes it cleanly.
5. **Real-Time AI Answers & External Tab Cleanup:** Company/role-specific questions always query AI in real time; external portal tabs are captured, closed, and persisted as `EXTERNAL` (`COMPANY_PORTAL`) with `application_url` and `description`.
