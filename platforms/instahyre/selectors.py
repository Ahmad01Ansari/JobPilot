"""Centralized CSS and XPath selectors for InstaHyre (instahyre.com)."""

BASE_URL = "https://www.instahyre.com"
LOGIN_URL = "https://www.instahyre.com/login/"
PROFILE_URL = "https://www.instahyre.com/candidate/profile/"
OPPORTUNITIES_URL = "https://www.instahyre.com/candidate/opportunities/?matching=true"

# Login DOM
LOGIN_EMAIL_SELECTORS = ("#email", "input[name='email']", "input[type='email']")
LOGIN_PASSWORD_SELECTORS = ("#password", "input[name='password']", "input[type='password']")
LOGIN_SUBMIT_SELECTORS = ("button[type='submit']", "input[type='submit']")

# Auth State Indicators
LOGGED_IN_URL_HINTS = ("/candidate/opportunities", "/candidate/profile", "/candidate/home")
CLOUDFLARE_TITLE_HINTS = ("just a moment", "attention required", "security verification")

# Profile Page (/candidate/profile/)
PROFILE_RESUME_INPUT = ("#resume-input", "input[ng-model='resumeFile']", "input[type='file'][name='file']")
PROFILE_SALARY_INPUT = ("input[name='current_salary']", "input[ng-model='candidate.jsp.current_salary']")
PROFILE_SOCIAL_SELECTORS = {
    "linkedin_url": ("#linkedin", "input[name='linkedin']"),
    "github_url": ("#github", "input[name='github']"),
    "portfolio_url": ("#website", "input[name='website']"),
}
PROFILE_CURRENT_LOC_INPUT = ("#current-location-selectized",)
PROFILE_PREFERRED_LOC_INPUT = ("#preferred-location-selectized",)
PROFILE_SKILLS_INPUT = ("#name-selectized", "input[placeholder*='skills']")
PROFILE_SAVE_BUTTONS = (
    "button[ng-click*='Save']",
    "button[ng-click*='save']",
    "button[type='submit']",
    "button.btn-success",
)

# Opportunities Page (/candidate/opportunities/)
OPP_CARD_SELECTORS = (".employer-block", "[ng-repeat*='opp in opportunities']")
OPP_VIEW_LINK_SELECTORS = (
    "a#employer-profile-opportunity",
    "a[ng-click*='openApplyModal']",
    "button[ng-click*='openApplyModal']",
)
OPP_NOT_INTERESTED_SELECTORS = ("button[ng-click*='submitChoice(opp, false)']", "a[ng-click*='submitChoice(opp, false)']")
OPP_SEARCH_INPUT_SELECTORS = (
    "#skills-drop-select-job-search-selectized",
    "input[placeholder*='Enter skills or title']",
)
OPP_RESET_BUTTON_SELECTORS = ("button[ng-click*='resetFilters']", "a[ng-click*='resetFilters']")
OPP_SEARCH_BUTTON_SELECTORS = ("button[ng-click*='searchCustomJobs']", "button.search-btn")

# Apply Modal & Dual-Mode Detection
APPLY_MODAL_SELECTORS = (
    ".application-modal",
    ".candidate-apply-modal",
    ".modal.in",
    ".modal.show",
    ".modal-dialog",
    "[role='dialog']",
)
APPLY_SUBMIT_SELECTORS = (
    "button.btn-primary",
    "button[ng-click*='apply']",
    "button[ng-click*='submit']",
)
EXTERNAL_APPLY_SELECTORS = (
    "a[target='_blank'][href*='http']",
    "a[ng-href*='http']",
)
MODAL_CLOSE_SELECTORS = (
    "button.close",
    ".close-button",
    "button[data-dismiss='modal']",
    "button[ng-click*='close']",
    "button[ng-click*='cancel']",
)
