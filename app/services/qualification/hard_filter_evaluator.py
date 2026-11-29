"""Deterministic Hard Filter Evaluator for Job Qualification.

Enforces absolute constraints: company blacklists, negative title words, and irrelevant disciplines.
"""

from typing import Any, Dict, List, Optional, Set
import re

from app.services.dto.qualification_dto import CandidateQualificationContext, JobQualificationInput


class HardFilterEvaluator:
    """Evaluates hard deterministic exclusion constraints."""

    _CLEARANCE_RE = re.compile(
        r"\b(?:security\s+clearance\s+required|must\s+hold\s+(?:an?\s+)?(?:active\s+)?(?:security|secret|top\s+secret|ts/sci)\s+clearance|active\s+(?:secret|top\s+secret|ts/sci)\s+clearance)\b",
        re.IGNORECASE,
    )
    _NO_SPONSORSHIP_RE = re.compile(
        r"\b(?:no\s+visa\s+sponsorship|unable\s+to\s+sponsor|will\s+not\s+sponsor|sponsorship\s+(?:is\s+)?not\s+available|citizenship\s+required|must\s+be\s+a\s+(?:u\.?s\.?\s+)?citizen|permanent\s+resident\s+required)\b",
        re.IGNORECASE,
    )
    _KNOWN_LANGUAGES = (
        "english", "hindi", "german", "french", "spanish", "dutch", "danish",
        "swedish", "norwegian", "japanese", "mandarin", "chinese", "arabic",
        "portuguese", "italian", "polish", "russian", "korean",
    )
    _LANG_PATTERNS = {
        lang: re.compile(
            rf"\b(?:fluent\s+(?:in\s+)?{lang}|native\s+{lang}|{lang}\s+(?:fluency|proficiency)\s+required|must\s+(?:speak|be\s+fluent\s+in)\s+{lang}|fluent\s+{lang}\s+required)\b",
            re.IGNORECASE,
        )
        for lang in _KNOWN_LANGUAGES
    }

    @classmethod
    def evaluate(
        cls,
        job: JobQualificationInput,
        context: CandidateQualificationContext,
    ) -> List[Dict[str, Any]]:
        """Evaluates all hard filters and returns a list of failures (if any)."""
        failures: List[Dict[str, Any]] = []

        # 1. Company Blacklist Check
        comp_clean = (job.company_name or "").strip().lower()
        if comp_clean:
            for bl_comp in context.blacklisted_companies:
                bl_clean = bl_comp.strip().lower()
                if bl_clean and (bl_clean == comp_clean or bl_clean in comp_clean):
                    failures.append({
                        "rule": "COMPANY_BLACKLIST",
                        "passed": False,
                        "reason": f"Company '{job.company_name}' is in candidate exclusion blacklist ('{bl_comp}').",
                    })
                    break

        # 2. Negative Title Keywords Check
        title_clean = (job.title or "").strip().lower()
        if title_clean:
            for neg_kw in context.negative_title_keywords:
                neg_kw_clean = neg_kw.strip().lower()
                if not neg_kw_clean:
                    continue
                # Match word boundary
                pattern = rf"(?<!\w){re.escape(neg_kw_clean)}(?!\w)"
                if re.search(pattern, title_clean):
                    failures.append({
                        "rule": "NEGATIVE_TITLE_KEYWORD",
                        "passed": False,
                        "reason": f"Job title '{job.title}' contains excluded keyword '{neg_kw}'.",
                    })
                    break

        # 3. Eligibility & Language Gates
        desc = (job.description or "").strip()
        if desc:
            if not context.has_security_clearance and cls._CLEARANCE_RE.search(desc):
                failures.append({
                    "rule": "ELIGIBILITY_CLEARANCE",
                    "passed": False,
                    "reason": "Job requires an active security clearance not held by the candidate.",
                })

            if context.requires_visa_sponsorship and cls._NO_SPONSORSHIP_RE.search(desc):
                failures.append({
                    "rule": "ELIGIBILITY_WORK_AUTH",
                    "passed": False,
                    "reason": "Job restricts sponsorship or requires citizenship/permanent residency.",
                })

            if context.spoken_languages:
                spoken = {lang.strip().lower() for lang in context.spoken_languages if lang.strip()}
                for lang, pat in cls._LANG_PATTERNS.items():
                    if lang not in spoken and pat.search(desc):
                        failures.append({
                            "rule": "LANGUAGE_REQUIREMENT",
                            "passed": False,
                            "reason": f"Job requires fluency in '{lang}', which is not in candidate's spoken languages.",
                        })
                        break

        return failures
