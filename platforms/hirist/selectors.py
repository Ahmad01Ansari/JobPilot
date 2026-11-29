"""Centralized DOM selectors and URL constants for Hirist (hirist.tech)."""

HOME_URL = "https://www.hirist.tech/"
MYPROFILE_URL = "https://www.hirist.tech/myprofile"

# Authentication selectors ("Use Password to Login" modal)
LOGIN_IDENTIFIER_SELECTORS = [
    "input[placeholder*='registered email' i]",
    "input[name='email']",
    "input[type='email']",
    "input[name='otpIdentifier']",
]

LOGIN_PASSWORD_SELECTORS = [
    "input[type='password']",
    "input[placeholder*='password' i]",
    "input[name='password']",
]

# Homepage / Search UI selectors
SEARCH_QUERY_INPUT_SELECTORS = [
    "input[name='query']",
    "input[placeholder*='Search Jobs' i]",
]

SEARCH_LOCATION_INPUT_SELECTORS = [
    "input[name='loc']",
]

SEARCH_EXPERIENCE_INPUT_SELECTORS = [
    "input[name='experience']",
]

JOB_CARD_LINK_SELECTORS = [
    "a[href*='/j/']",
]

# Job detail & Apply selectors
APPLY_BUTTON_SELECTORS = [
    "button.MuiButton-contained",
    "button[class*='apply' i]",
]

# Profile page (/myprofile) selectors
PROFILE_FILE_INPUT_SELECTORS = [
    "input[type='file']",
]

PROFILE_SKILL_AUTOCOMPLETE_SELECTORS = [
    "[role='listbox'] [role='option']",
    ".MuiAutocomplete-listbox li",
    ".dropdown-menu li",
]
