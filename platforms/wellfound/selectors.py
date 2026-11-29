"""Centralized DOM selectors for Wellfound (AngelList) automation."""

LOGIN_URL = "https://wellfound.com/login"
JOBS_URL = "https://wellfound.com/jobs"
PROFILE_EDIT_URL = "https://wellfound.com/profile/edit"
PROFILE_RESUME_URL = "https://wellfound.com/profile/edit/resume"

# Login page selectors (verified live on https://wellfound.com/login)
LOGIN_EMAIL_SELECTORS = [
    "#user_email",
    "input[name='username']",
    "input[type='email']",
]
LOGIN_PASSWORD_SELECTORS = [
    "#user_password",
    "input[name='password']",
    "input[type='password']",
]
LOGIN_SUBMIT_SELECTORS = [
    "input[type='submit'][name='commit']",
    "button[type='submit']",
]

# Profile edit selectors (verified live on https://wellfound.com/profile/edit)
PROFILE_NAME_SELECTORS = ["#form-input--name", "input[name='name']"]
PROFILE_PRIMARY_ROLE_INPUT = "#react-select-form-input--primaryRole-input"
PROFILE_OPEN_ROLES_INPUT = "#react-select-form-input--roleIds-input"
PROFILE_BIO_SELECTORS = ["#form-input--bio", "textarea[name='bio']"]
PROFILE_WHAT_BUILT_SELECTORS = ["#form-input--whatIveBuilt", "textarea[name='whatIveBuilt']"]
PROFILE_WEBSITE_SELECTORS = ["#form-input--onlineBioUrl", "input[name='onlineBioUrl']"]
PROFILE_LINKEDIN_SELECTORS = ["#form-input--linkedinUrl", "input[name='linkedinUrl']"]
PROFILE_GITHUB_SELECTORS = ["#form-input--githubUrl", "input[name='githubUrl']"]
PROFILE_SKILLS_INPUT_SELECTORS = [
    "input[placeholder*='Python, React']",
    "input[id^='downshift-'][id$='-input']",
]
PROFILE_SAVE_SELECTORS = [
    "button[type='submit']",
    "button[data-test='Button']",
]
RESUME_FILE_INPUT_SELECTORS = [
    "input[type='file']",
]

# Jobs search & listing selectors (verified live on https://wellfound.com/jobs)
SEARCH_ROLE_BUTTON_SELECTORS = [
    "button[data-test='SearchBar-RoleSelect-FocusButton']",
]
SEARCH_ROLE_INPUT_SELECTORS = [
    "input[id^='react-select-'][id$='-input']",
    "[data-test='SearchBar'] input",
]
JOB_CARD_SELECTORS = [
    "[data-test='StartupResult']",
]
JOB_LINK_SELECTORS = [
    "a[href*='/jobs/']",
]

# Job detail & Apply modal selectors (verified live on /jobs/<id>-<slug>)
JOB_DETAIL_SELECTORS = [
    "[data-test='JobDetail']",
    "main",
]
APPLY_MODAL_SELECTORS = [
    "div[role='dialog']",
    "[data-test='JobApplicationModal']",
    "[class*='styles_modal']",
]
APPLY_BUTTON_SELECTORS = [
    "button[data-test='Button']",
    "button[type='submit']",
    "a[target='_blank']",
]
MODAL_CLOSE_SELECTORS = [
    "button[aria-label='Close']",
    "button[data-test='close-button']",
    "button.close",
]
