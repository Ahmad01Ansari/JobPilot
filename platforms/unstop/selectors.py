"""Centralized DOM selectors for Unstop automation (verified live)."""

LOGIN_URL = "https://unstop.com/auth/login?returnUrl=%2F"
JOBS_URL = "https://unstop.com/job?oppstatus=open"
HOME_URL = "https://unstop.com/"
PROFILE_EDIT_URL = "https://unstop.com/profile"

# Login page selectors (verified live on https://unstop.com/auth/login?returnUrl=%2F)
LOGIN_WITH_PASSWORD_SELECTORS = [
    "button.otp_verify_popup__password",
    "button.gtm_otp_login_with_password_btn",
]
LOGIN_EMAIL_SELECTORS = [
    "input#email",
    "input[type='email']",
    "input[placeholder*='Enter Email']",
]
LOGIN_PASSWORD_SELECTORS = [
    "input[type='password']",
]
LOGIN_SUBMIT_SELECTORS = [
    "button.gtm_login_btn",
    "button[type='submit']",
]

# Jobs search & listing selectors (verified live on https://unstop.com/job?oppstatus=open)
SEARCH_INPUT_SELECTORS = [
    "input#un-input-0",
    "input[placeholder*='Search Jobs']",
]
JOB_CARD_SELECTORS = [
    "a[href*='/jobs/']",
]
JOB_DETAIL_SELECTORS = [
    "main",
    ".job_description",
    ".opportunity-details",
]
APPLY_BUTTON_SELECTORS = [
    "#un-register-btn",
    ".register_btn",
    "button.apply_btn",
    "button[class*='apply']",
    "a[class*='apply']",
    "button.un-button",
]
APPLY_MODAL_SELECTORS = [
    "div[role='dialog']",
    ".mat-dialog-container",
    ".modal-content",
]
MODAL_CLOSE_SELECTORS = [
    "button[aria-label='Close']",
    "button.close",
    ".mat-dialog-container button[mat-dialog-close]",
]
RESUME_FILE_INPUT_SELECTORS = [
    "input[type='file']",
]
