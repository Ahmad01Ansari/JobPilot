"""Profile synchronization and 5-step onboarding wizard handler for Hirist."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

from modules.helpers import print_lg
from modules.human_behavior import human_click, human_delay, human_type
from platforms.hirist.selectors import (
    MYPROFILE_URL,
    PROFILE_FILE_INPUT_SELECTORS,
    PROFILE_SKILL_AUTOCOMPLETE_SELECTORS,
)


@dataclass
class ProfileSyncResult:
    """Structured result for Hirist profile sync and validation."""

    updated_fields: List[str] = field(default_factory=list)
    skipped_fields: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    resume_uploaded: bool = False
    verified: bool = False


class HiristProfileSync:
    """Validates and synchronizes JobPilot profile and resume onto Hirist."""

    STEP1_URL = "https://www.hirist.tech/registration/addPersonalDetails?profiletype=1&ur=ur&pd=pd&has=1"

    def __init__(self, browser: Any, auth: Any, user_id: int = 1):
        self.browser = browser
        self.auth = auth
        self.user_id = int(user_id or 1)

    @staticmethod
    def _to_lakhs(raw_ctc: Any, default_lakhs: str) -> str:
        """Convert CTC value (either Lakhs like '6' or INR like '600000') into Lakhs string."""
        if raw_ctc is None:
            return default_lakhs
        digits = re.findall(r"\d+(?:\.\d+)?", str(raw_ctc))
        if not digits:
            return default_lakhs
        val = float(digits[0])
        if val >= 10000:
            val = val / 100000.0
        return str(max(1, int(round(val))))

    def _load_jobpilot_profile(self) -> Dict[str, Any]:
        """Load active user's profile, skills, work experiences, education, and default resume."""
        bio = ""
        active_uid = self.user_id
        skills: List[str] = []
        work_experiences: List[Dict[str, Any]] = []
        education_history: List[Dict[str, Any]] = []
        resume_path = ""
        full_name = ""
        phone = ""
        linkedin = ""
        github = ""
        portfolio = ""
        projects: List[Dict[str, Any]] = []
        gender = "Male"
        current_city = "Delhi"
        years_exp = 2
        current_ctc = "5"
        expected_ctc = "8"
        notice_days = 0

        try:
            from app.services.profile_service import ProfileService
            from app.services.resume_service import ResumeService
            from modules.config_loader import get_personal

            user, personal, prof = ProfileService().get_primary_user_profile()
            if user and getattr(user, "id", None):
                active_uid = int(user.id)
            p_cfg = get_personal(user_id=active_uid) or {}

            full_name = (
                f"{getattr(personal, 'first_name', '') or p_cfg.get('first_name', '')} "
                f"{getattr(personal, 'last_name', '') or p_cfg.get('last_name', '')}"
            ).strip()
            raw_phone = str(getattr(personal, "phone_number", "") or p_cfg.get("phone_number", "") or "").strip()
            phone = "".join(c for c in raw_phone if c.isdigit())[-10:]

            g_val = str(p_cfg.get("gender") or "Male").strip().capitalize()
            if g_val in ("Male", "Female"):
                gender = g_val

            city_val = str(getattr(personal, "current_city", "") or p_cfg.get("current_city", "") or "").strip()
            if city_val and city_val.lower() != "india":
                current_city = city_val

            if prof:
                bio = str(getattr(prof, "summary", "") or getattr(prof, "headline", "") or "").strip()
                linkedin = str(getattr(prof, "linkedin_url", "") or "").strip()
                github = str(getattr(prof, "github_url", "") or "").strip()
                portfolio = str(getattr(prof, "portfolio_url", "") or "").strip()
                raw_proj = getattr(prof, "projects", None) or []
                if isinstance(raw_proj, list):
                    projects = [p for p in raw_proj if isinstance(p, dict)]
                if getattr(prof, "years_of_experience", None) is not None:
                    years_exp = int(float(prof.years_of_experience))
                current_ctc = self._to_lakhs(getattr(prof, "current_ctc", None), "5")
                expected_ctc = self._to_lakhs(getattr(prof, "expected_ctc", None), "8")
                if getattr(prof, "notice_period_days", None) is not None:
                    notice_days = int(prof.notice_period_days)

                for attr in ("skills", "primary_skills", "secondary_skills"):
                    raw = getattr(prof, attr, None) or []
                    if isinstance(raw, list):
                        for s in raw:
                            val = str(s.get("name", s) if isinstance(s, dict) else s).strip()
                            if val and val.lower() not in {x.lower() for x in skills}:
                                skills.append(val)
                raw_exp = getattr(prof, "work_experiences", None) or []
                if isinstance(raw_exp, list):
                    work_experiences = [e for e in raw_exp if isinstance(e, dict)]
                raw_edu = getattr(prof, "education_history", None) or []
                if isinstance(raw_edu, list):
                    education_history = [e for e in raw_edu if isinstance(e, dict)]

            res = ResumeService().get_default_resume(user_id=active_uid)
            if res and getattr(res, "file_path", None) and os.path.isfile(res.file_path):
                resume_path = res.file_path
        except Exception as e:
            print_lg(f"[HiristProfileSync] Profile load warning: {e}")

        return {
            "skills": skills,
            "bio": bio,
            "work_experiences": work_experiences,
            "education_history": education_history,
            "resume_path": resume_path,
            "full_name": full_name,
            "phone": phone,
            "linkedin": linkedin,
            "github": github,
            "portfolio": portfolio,
            "projects": projects,
            "gender": gender,
            "current_city": current_city,
            "years_exp": years_exp,
            "current_ctc": current_ctc,
            "expected_ctc": expected_ctc,
            "notice_days": notice_days,
        }

    @staticmethod
    def _clear_and_type(driver: Any, el: Any, text: str) -> None:
        """Scroll into view and clear a React/MUI controlled input before typing."""
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
        try:
            ActionChains(driver).move_to_element(el).click().key_down(Keys.CONTROL).send_keys("a").key_up(Keys.CONTROL).send_keys(Keys.BACKSPACE).perform()
            if text:
                human_type(el, text)
        except Exception:
            driver.execute_script(
                """
                const input = arguments[0], val = arguments[1];
                const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                setter.call(input, val);
                input.dispatchEvent(new Event('input', {bubbles: true}));
                input.dispatchEvent(new Event('change', {bubbles: true}));
                """,
                el,
                text or "",
            )

    @staticmethod
    def _pick_mui_select(driver: Any, select_id: str, preferred_terms: List[str]) -> bool:
        """Open a MUI combobox by ID and select the best option matching preferred_terms."""
        try:
            try:
                WebDriverWait(driver, 2.0).until(
                    lambda d: not any(b.is_displayed() for b in d.find_elements(By.CSS_SELECTOR, ".MuiBackdrop-root"))
                )
            except Exception:
                pass
            box = driver.find_element(By.ID, select_id)
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", box)
            human_click(driver, box)
            try:
                opts = WebDriverWait(driver, 2.5).until(
                    lambda d: [
                        o for o in d.find_elements(By.CSS_SELECTOR, "[role='listbox'] [role='option'], .MuiMenuItem-root")
                        if o.is_displayed()
                    ]
                )
            except Exception:
                ActionChains(driver).move_to_element(box).click().perform()
                opts = WebDriverWait(driver, 2.0).until(
                    lambda d: [
                        o for o in d.find_elements(By.CSS_SELECTOR, "[role='listbox'] [role='option'], .MuiMenuItem-root")
                        if o.is_displayed()
                    ]
                )
            picked = None
            # Exact match pass first, then substring match pass
            for term in preferred_terms:
                t_low = term.lower().strip()
                for o in opts:
                    if (o.text or "").strip().lower() == t_low:
                        picked = o
                        break
                if picked:
                    break
            if not picked:
                for term in preferred_terms:
                    t_low = term.lower().strip()
                    for o in opts:
                        if t_low and t_low in (o.text or "").strip().lower():
                            picked = o
                            break
                    if picked:
                        break
            if not picked and opts:
                picked = opts[0]
            if picked:
                driver.execute_script("arguments[0].scrollIntoView({block:'nearest'});", picked)
                picked.click()
                try:
                    WebDriverWait(driver, 2.0).until(
                        lambda d: not any(b.is_displayed() for b in d.find_elements(By.CSS_SELECTOR, ".MuiBackdrop-root"))
                    )
                except Exception:
                    pass
                return True
        except Exception:
            try:
                driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            except Exception:
                pass
        return False

    @staticmethod
    def _click_save_next(driver: Any) -> bool:
        """Click Save & Next / Submit / Finish button and wait for Next.js route transition."""
        pre_url = driver.current_url or ""
        for sel in ("button[type='submit']", "button"):
            for btn in driver.find_elements(By.CSS_SELECTOR, sel):
                try:
                    txt = (btn.text or "").strip().lower()
                    if btn.is_displayed() and any(k in txt for k in ("save & next", "save and next", "finish", "submit")):
                        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                        human_click(driver, btn)
                        try:
                            WebDriverWait(driver, 8.0).until(lambda d: (d.current_url or "") != pre_url)
                        except Exception:
                            human_delay(1.5, 2.0, action="step_submit_wait")
                        return True
                except Exception:
                    continue
        return False

    def _complete_step1_personal(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        """Fill Step 1/5 Personal Details without double-typing after resume parse."""
        resume_path = profile.get("resume_path", "")
        already_uploaded = "upload new resume" in (driver.page_source or "").lower()
        if not already_uploaded and resume_path and os.path.isfile(resume_path):
            for sel in PROFILE_FILE_INPUT_SELECTORS:
                inputs = driver.find_elements(By.CSS_SELECTOR, sel)
                if inputs:
                    inputs[0].send_keys(resume_path)
                    # Wait for Hirist's resume parser to finish auto-filling before we write fields
                    human_delay(3.5, 4.5, action="resume_parse_wait")
                    result.resume_uploaded = True
                    result.updated_fields.append("resume")
                    break
        elif already_uploaded:
            result.resume_uploaded = True

        for field_name, val, label in (
            ("name", profile.get("full_name", ""), "full_name"),
            ("phoneNumber", profile.get("phone", ""), "phone"),
            ("linkedin", profile.get("linkedin", ""), "linkedin"),
            ("github", profile.get("github", ""), "github"),
        ):
            if not val:
                continue
            els = [e for e in driver.find_elements(By.CSS_SELECTOR, f"input[name='{field_name}']") if e.is_displayed()]
            if els:
                self._clear_and_type(driver, els[0], val)
                result.updated_fields.append(label)

        gender = profile.get("gender", "Male")
        for g in driver.find_elements(By.XPATH, f"//*[normalize-space(text())='{gender}']"):
            if g.is_displayed():
                is_already_selected = driver.execute_script(
                    "const c = arguments[0].closest('.MuiChip-root') || arguments[0];"
                    "return (c.className || '').includes('MuiChip-filled');",
                    g,
                )
                if not is_already_selected:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", g)
                    try:
                        ActionChains(driver).move_to_element(g).click().perform()
                    except Exception:
                        driver.execute_script("arguments[0].click();", g)
                    human_delay(0.3, 0.5, action="select_gender")
                break

        city_terms = [profile.get("current_city", "Delhi"), "delhi", "noida", "bengaluru"]
        if self._pick_mui_select(driver, "lotus-select-currentlocation", city_terms):
            result.updated_fields.append("current_location")

        # Click Suggested Locations chips directly inside #preferredlocations only if none selected yet
        pref_selected = 0
        try:
            pref_container = driver.find_element(By.ID, "preferredlocations")
            existing_chips = pref_container.find_elements(By.CSS_SELECTOR, ".MuiChip-filled")
            if existing_chips:
                pref_selected = len(existing_chips)
            else:
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});", pref_container)
                for chip_name in ("Delhi", "Bengaluru / Bangalore", "Gurgaon / Gurugram"):
                    for el in pref_container.find_elements(By.XPATH, f".//*[normalize-space(text())='{chip_name}']"):
                        if el.is_displayed():
                            try:
                                ActionChains(driver).move_to_element(el).click().perform()
                            except Exception:
                                driver.execute_script("arguments[0].click();", el)
                            pref_selected += 1
                            human_delay(0.25, 0.4, action="select_pref_chip")
                            break
                    if pref_selected >= 2:
                        break
        except Exception:
            pass
        if pref_selected > 0:
            result.updated_fields.append("preferred_locations")
        self._click_save_next(driver)

    def _complete_step2_education(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        """Fill Step 2/5 Educational Background."""
        edu_list = profile.get("education_history") or []
        edu = edu_list[0] if edu_list else {}
        inst_name = str(edu.get("institution") or edu.get("school") or "Krishna Engineering College, Ghaziabad").strip()
        degree = str(edu.get("degree") or "b.tech").lower()
        start_yr = str(edu.get("start_year") or "2020")
        end_yr = str(edu.get("end_year") or "2024")

        inst_els = [e for e in driver.find_elements(By.CSS_SELECTOR, "input[name='ed-institute-0']") if e.is_displayed()]
        if inst_els:
            self._clear_and_type(driver, inst_els[0], inst_name)
            human_delay(0.8, 1.2, action="inst_autocomplete")
            for o in driver.find_elements(By.CSS_SELECTOR, "[role='listbox'] [role='option'], .MuiAutocomplete-option"):
                if o.is_displayed():
                    human_click(driver, o)
                    break

        self._pick_mui_select(driver, "lotus-select-ed-degree-0", [degree, "b tech", "b.tech", "bachelor"])
        self._pick_mui_select(driver, "lotus-select-ed-courseType-0", ["full time", "full-time"])
        self._pick_mui_select(driver, "lotus-select-ed-batchFrom-0", [start_yr, "2020"])
        self._pick_mui_select(driver, "lotus-select-ed-batchTo-0", [end_yr, "2024"])
        result.updated_fields.append("education")
        self._click_save_next(driver)

    def _complete_step3_work(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        """Fill Step 3/5 Professional Details (industry, skills, salary, notice period, experience)."""
        exps = profile.get("work_experiences") or []
        is_fresher = len(exps) == 0 and int(profile.get("years_exp", 0) or 0) == 0
        if is_fresher:
            driver.execute_script("""
                const el = [...document.querySelectorAll('div, span, p, button')].find(
                    e => e.offsetParent !== null && /fresher/i.test((e.innerText || '').trim()) && (e.innerText || '').trim().length < 40
                );
                if (el) { el.scrollIntoView({block: 'center'}); el.click(); }
            """)
            human_delay(1.0, 1.5, action="select_work_status")
        else:
            driver.execute_script("""
                const el = [...document.querySelectorAll('div, span, p, button')].find(
                    e => e.offsetParent !== null && /experienced/i.test((e.innerText || '').trim()) && (e.innerText || '').trim().length < 40
                );
                if (el) { el.scrollIntoView({block: 'center'}); el.click(); }
            """)
            try:
                WebDriverWait(driver, 5.0).until(
                    lambda d: any(x.is_displayed() for x in d.find_elements(By.ID, "lotus-select-industry"))
                )
            except Exception:
                pass

        if not is_fresher:
            self._pick_mui_select(driver, "lotus-select-industry", ["it-software", "software", "internet", "it services", "tech"])
            human_delay(0.8, 1.2, action="load_functional_area")
            self._pick_mui_select(driver, "lotus-select-functionalArea", ["software", "engineering", "qa", "automation", "analytics"])
            try:
                fa_text = (driver.find_element(By.ID, "lotus-select-functionalArea").text or "").strip().lower()
                if "select functional area" in fa_text:
                    human_delay(0.8, 1.2, action="retry_functional_area")
                    self._pick_mui_select(driver, "lotus-select-functionalArea", ["software", "engineering", "qa", "automation", "analytics"])
            except Exception:
                pass
            yr_str = str(max(1, int(profile.get("years_exp", 2) or 2)))
            self._pick_mui_select(driver, "lotus-select-expYear", [yr_str, "2", "1"])
            self._pick_mui_select(driver, "lotus-select-expMonth", ["3", "6", "0"])

            # Skills Used (max 15)
            added_skills = 0
            for sk in (profile.get("skills") or [])[:10]:
                try:
                    skill_inps = [e for e in driver.find_elements(By.CSS_SELECTOR, "input[name='searchText']") if e.is_displayed()]
                    if not skill_inps:
                        break
                    s_inp = skill_inps[0]
                    self._clear_and_type(driver, s_inp, sk)
                    def _find_opt(d: Any) -> Optional[Any]:
                        for sel in PROFILE_SKILL_AUTOCOMPLETE_SELECTORS:
                            opts = [o for o in d.find_elements(By.CSS_SELECTOR, sel) if o.is_displayed()]
                            if opts:
                                return opts[0]
                        return d.execute_script(
                            """
                            const term = (arguments[0] || '').toLowerCase();
                            return Array.from(document.querySelectorAll('span, div, li'))
                                .filter(e => e.children.length === 0 && e.offsetParent !== null)
                                .find(e => {
                                    const t = (e.innerText || '').trim().toLowerCase();
                                    return t && t.length < 40 && (t === term || t.startsWith(term));
                                }) || null;
                            """,
                            sk,
                        )

                    opt = WebDriverWait(driver, 2.5).until(_find_opt)
                    human_click(driver, opt)
                    added_skills += 1
                except Exception:
                    try:
                        s_inps = [e for e in driver.find_elements(By.CSS_SELECTOR, "input[name='searchText']") if e.is_displayed()]
                        if s_inps:
                            self._clear_and_type(driver, s_inps[0], "")
                        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
                    except Exception:
                        pass
            if added_skills:
                result.updated_fields.append(f"skills (+{added_skills})")

            for sal_name, sal_val in (
                ("annualsalary", profile.get("current_ctc", "5")),
                ("expectedsalary", profile.get("expected_ctc", "8")),
            ):
                s_els = [e for e in driver.find_elements(By.CSS_SELECTOR, f"input[name='{sal_name}']") if e.is_displayed()]
                if s_els:
                    self._clear_and_type(driver, s_els[0], str(sal_val))

            notice_label = "Immediately Available" if int(profile.get("notice_days", 0) or 0) <= 15 else "1 month"
            for el in driver.find_elements(By.XPATH, f"//*[normalize-space(text())='{notice_label}']"):
                if el.is_displayed():
                    is_selected = driver.execute_script(
                        "const c = arguments[0].closest('.MuiChip-root, button') || arguments[0];"
                        "return (c.className || '').includes('MuiChip-filled');",
                        el,
                    )
                    if not is_selected:
                        driver.execute_script(
                            "const t = arguments[0].closest('.MuiChip-root, button') || arguments[0];"
                            "t.scrollIntoView({block:'center'}); t.click();",
                            el,
                        )
                        human_delay(0.3, 0.5, action="select_notice_period")
                    break

            exp0 = exps[0] if exps else {}
            desig_interactive = driver.execute_script("""
                const el = document.querySelector("input[name='experiences[0].designation']");
                if (!el) return false;
                el.scrollIntoView({block: 'center'});
                const r = el.getBoundingClientRect();
                if (!r.width || !r.height) return false;
                const topEl = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
                return topEl === el;
            """)
            if not desig_interactive:
                driver.execute_script("""
                    const el = [...document.querySelectorAll('button, div, span, p')].reverse().find(
                        e => /add your professional experience/i.test((e.innerText || '').trim()) && (e.innerText || '').trim().length < 50
                    );
                    if (el) { el.scrollIntoView({block: 'center'}); el.click(); }
                """)
                human_delay(0.8, 1.2, action="expand_experience")
            for fid, val in (
                ("experiences[0].designation", str(exp0.get("title") or "RPA Developer")),
                ("experiences[0].organisation", str(exp0.get("company") or "AventIQ AI")),
            ):
                els = [e for e in driver.find_elements(By.CSS_SELECTOR, f"input[name='{fid}']") if e.is_displayed()]
                if els:
                    self._clear_and_type(driver, els[0], val)

            self._pick_mui_select(driver, "lotus-select-startmonth-0", [str(exp0.get("start_month") or "nov").lower(), "jan"])
            self._pick_mui_select(driver, "lotus-select-startyear-0", [str(exp0.get("start_year") or "2024"), "2024"])
            if exp0.get("is_current", True):
                cb = driver.find_elements(By.CSS_SELECTOR, "input[name='isCurrentRole-0']")
                if cb and not cb[0].is_selected():
                    driver.execute_script("arguments[0].click();", cb[0])
            result.updated_fields.append("work_experience")

        self._click_save_next(driver)

    def _complete_step4_ai_portfolio(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        """Fill Step 4/6 AI Portfolio (project name, description, models/tech, showcase link)."""
        if not any(e.is_displayed() for e in driver.find_elements(By.CSS_SELECTOR, "input[name='projects.0.name']")):
            for btn in driver.find_elements(By.CSS_SELECTOR, "button"):
                if btn.is_displayed() and "add ai project" in (btn.text or "").lower():
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                    human_click(driver, btn)
                    try:
                        WebDriverWait(driver, 4.0).until(
                            lambda d: any(e.is_displayed() for e in d.find_elements(By.CSS_SELECTOR, "input[name='projects.0.name']"))
                        )
                    except Exception:
                        pass
                    break

        projects = profile.get("projects") or []
        proj0 = projects[0] if projects else {}
        exps = profile.get("work_experiences") or []
        exp0 = exps[0] if exps else {}

        proj_name = str(
            proj0.get("name")
            or proj0.get("title")
            or exp0.get("title")
            or "AI & RPA Workflow Automation"
        ).strip()[:120]
        proj_desc = str(
            proj0.get("description")
            or exp0.get("description")
            or profile.get("bio")
            or "Designed and implemented scalable Python and AI-driven automation workflows."
        ).strip()[:500]
        proj_tech = str(
            proj0.get("technologies")
            or proj0.get("usageDetails")
            or ", ".join((profile.get("skills") or ["Python", "Automation"])[:6])
        ).strip()[:200]
        proj_link = str(
            proj0.get("url")
            or proj0.get("github_url")
            or proj0.get("link")
            or profile.get("github")
            or profile.get("portfolio")
            or "N/A"
        ).strip()

        for sel, val in (
            ("input[name='projects.0.name']", proj_name),
            ("textarea[name='projects.0.description']", proj_desc),
            ("input[name='projects.0.usageDetails']", proj_tech),
            ("input[name='projects.0.showcase']", proj_link),
        ):
            els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed()]
            if els and not (els[0].get_attribute("value") or "").strip() and val:
                self._clear_and_type(driver, els[0], val)

        result.updated_fields.append("ai_portfolio")
        self._click_save_next(driver)

    def _complete_step5_additional(self, driver: Any, profile: Dict[str, Any], result: ProfileSyncResult) -> None:
        """Fill Step 5/6 Additional Information (About summary) and advance."""
        bio = (profile.get("bio") or "").strip()[:500]
        if bio:
            for ta in driver.find_elements(By.CSS_SELECTOR, "textarea"):
                try:
                    if ta.is_displayed() and not (ta.get_attribute("value") or "").strip():
                        self._clear_and_type(driver, ta, bio)
                        result.updated_fields.append("about")
                        break
                except Exception:
                    continue
        self._click_save_next(driver)

    def sync_profile(self) -> ProfileSyncResult:
        """Execute full Hirist profile audit and 5-step onboarding synchronization."""
        result = ProfileSyncResult()
        if not self.auth.ensure_logged_in():
            result.errors.append("authentication_failed")
            return result

        driver = self.browser.start()
        profile = self._load_jobpilot_profile()

        try:
            driver.get(self.STEP1_URL)
            human_delay(2.5, 3.5, action="page_load")

            completed_steps: set[str] = set()
            for _ in range(8):
                cur = (driver.current_url or "").lower()
                if "addpersonaldetails" in cur and "step1" not in completed_steps:
                    completed_steps.add("step1")
                    self._complete_step1_personal(driver, profile, result)
                elif "addeducationaldetails" in cur and "step2" not in completed_steps:
                    completed_steps.add("step2")
                    self._complete_step2_education(driver, profile, result)
                elif "addworkexperience" in cur and "step3" not in completed_steps:
                    completed_steps.add("step3")
                    self._complete_step3_work(driver, profile, result)
                elif "addaiportfolio" in cur and "step4" not in completed_steps:
                    completed_steps.add("step4")
                    self._complete_step4_ai_portfolio(driver, profile, result)
                elif "addadditionaldetails" in cur and "step5" not in completed_steps:
                    completed_steps.add("step5")
                    self._complete_step5_additional(driver, profile, result)
                elif "/registration/" in cur:
                    pre = driver.current_url or ""
                    if "addaudiovideoprofile" in cur or not self._click_save_next(driver):
                        clicked = driver.execute_script("""
                            const el = [...document.querySelectorAll('button, a, p, span, div')].reverse().find(
                                e => e.offsetParent !== null && /^(skip|continue|next)$/i.test((e.innerText || '').trim())
                            );
                            if (el) { el.scrollIntoView({block:'center'}); el.click(); return true; }
                            return false;
                        """)
                        if clicked:
                            try:
                                WebDriverWait(driver, 6.0).until(lambda d: (d.current_url or "") != pre)
                            except Exception:
                                human_delay(1.5, 2.5, action="skip_step")
                        else:
                            break
                else:
                    break

            last_reg_url = (driver.current_url or "").lower()
            driver.get(MYPROFILE_URL)
            human_delay(2.0, 3.0, action="page_load")
            final_url = (driver.current_url or "").lower()
            result.verified = ("/registration/" not in last_reg_url) and ("/registration/" not in final_url)
            if not result.verified:
                result.errors.append(f"onboarding_incomplete:{last_reg_url}")
            print_lg(f"[HiristProfileSync] Completed: updated={result.updated_fields}, skipped={result.skipped_fields}")
        except Exception as e:
            result.errors.append(f"profile_sync_exception: {e}")
            print_lg(f"[HiristProfileSync] Error: {e}")

        return result
