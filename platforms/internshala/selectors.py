"""Centralized DOM selectors and URL constants for Internshala."""

HOME_URL = "https://internshala.com/"
LOGIN_URL = "https://internshala.com/login/student"
DASHBOARD_URL = "https://internshala.com/student/dashboard"
RESUME_URL = "https://internshala.com/student/resume"
JOBS_BASE_URL = "https://internshala.com/jobs/"

# Authentication selectors
LOGIN_EMAIL_SELECTORS = [
    "input#email",
    "input[name='email']",
    "input[type='email']",
]

LOGIN_PASSWORD_SELECTORS = [
    "input#password",
    "input[name='password']",
    "input[type='password']",
]

LOGIN_SUBMIT_SELECTORS = [
    "button#login_submit",
    "#login_submit",
    "button[type='submit']",
]

# Job listing & sidebar filter selectors
PROFILE_FILTER_INPUT_SELECTORS = [
    "#select_category_chosen input.chosen-search-input",
]

PROFILE_FILTER_OPTION_SELECTORS = [
    "#select_category_chosen .chosen-results li.active-result",
]

EXPERIENCE_FILTER_INPUT_SELECTORS = [
    "#select_experience_chosen input.chosen-search-input",
]

EXPERIENCE_FILTER_OPTION_SELECTORS = [
    "#select_experience_chosen .chosen-results li.active-result",
]

SEARCH_INPUT_SELECTORS = [
    "input#keywords",
    "input[name='keywords']",
    "input.pop-job",
]

SEARCH_SUBMIT_SELECTORS = [
    ".search_btn_container button",
    ".search_btn_container",
]

JOB_CARD_SELECTORS = [
    ".individual_internship",
    "[id^='individual_internship_']",
]

JOB_TITLE_LINK_SELECTORS = [
    "a.job-title-href",
    ".job-internship-name a",
    "a[href*='/job/detail/']",
]

PAGINATION_NEXT_SELECTORS = [
    "a#navigation-forward:not(.disabled)",
    "a.next_page:not(.disabled)",
]

# Job detail & Easy Apply modal selectors
APPLY_BUTTON_SELECTORS = [
    "button#top_easy_apply_button",
    "button#easy_apply_button",
    "button.apply_now_btn",
    "a.apply_now_btn",
    "#continue_button",
]

EXTERNAL_APPLY_BUTTON_SELECTORS = [
    "a[href*='apply'][target='_blank']",
    "a.external_apply_btn",
    "button[data-external='true']",
]

PROCEED_TO_APPLICATION_SELECTORS = [
    "button#continue_button",
    "a#continue_button",
    "button.proceed_to_application",
]

SUBMIT_BUTTON_SELECTORS = [
    "input#submit",
    "button#submit",
    "input[type='submit'][value*='Submit' i]",
    "button[type='submit']",
]

MODAL_CLOSE_SELECTORS = [
    "button#easy_apply_modal_close",
    ".modal.show button.close",
]

# Profile / Resume page (/student/resume) selectors
SKILL_ITEM_SELECTORS = [
    "#prefilled-skills-detail-table .prefilled-skills-details-row",
    "#skills-section .detail_row",
]

SKILL_ADD_TRIGGER_SELECTORS = [
    "#skill-form-modal",
    "#add-skills",
    "#add_skills",
    "#skills-section .add_more_link",
    "[data-target*='skill']",
]

SKILL_INPUT_SELECTORS = [
    "#skill",
    "input[name='skill']",
    "#skill_name",
    "input[name='skill_name']",
    "input[placeholder*='skill' i]",
]

SKILL_MODAL_CLOSE_SELECTORS = [
    "#skill-modal-close",
    "#skill-modal button.close",
]

JOB_ADD_TRIGGER_SELECTORS = [
    "#job",
]

PROJECT_ADD_TRIGGER_SELECTORS = [
    "#project-resume",
]

ADDITIONAL_ADD_TRIGGER_SELECTORS = [
    "#additional-form-modal",
]

SKILL_AUTOCOMPLETE_OPTION_SELECTORS = [
    ".ui-autocomplete .ui-menu-item",
    ".autocomplete-suggestions .autocomplete-suggestion",
    ".dropdown-menu li a",
    ".tt-suggestion",
]

CAREER_OBJECTIVE_EDIT_SELECTORS = [
    "#edit-accomplishments",
    ".career_objective_edit",
]

PERSONAL_DETAILS_EDIT_SELECTORS = [
    "#personal_details_edit",
]

EXPERIENCE_EDIT_SELECTORS = [
    "#edit-experience",
    ".experiences_edit",
]

PROJECT_EDIT_SELECTORS = [
    "#edit-project",
    ".other_experiences_edit",
]

PORTFOLIO_ADD_SELECTORS = [
    "#add-work-sample",
    "#edit-work-sample",
    "[id*='work-sample']",
    "[id*='portfolio']",
]

MODAL_SAVE_SELECTORS = [
    ".modal.show button[type='submit']",
    ".modal.show input[type='submit']",
    "button#save_details",
    "button#submit_btn",
]
