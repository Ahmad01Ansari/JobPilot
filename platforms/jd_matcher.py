"""Shared, multi-user job description and candidate skills matching gate."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

# Only clearly unrelated non-target roles, always bypassed if present in the user's search_terms
NEGATIVE_ROLE_KEYWORDS: Tuple[str, ...] = (
    "telecaller",
    "telesales",
    "steward",
    "welder",
    "delivery boy",
    "delivery executive",
    "counsellor",
    "counselor",
    "merchandiser",
    "assessor",
)

GENERIC_ROLE_SUFFIXES = {
    "developer",
    "engineer",
    "intern",
    "jobs",
    "job",
    "associate",
    "junior",
    "senior",
    "executive",
    "manager",
    "lead",
    "specialist",
}


def extract_search_tokens(search_terms: Optional[List[str]]) -> set[str]:
    """Extract meaningful domain/role tokens from a user's configured search terms."""
    tokens: set[str] = set()
    for term in search_terms or []:
        for tok in re.findall(r"[a-z0-9]+", str(term).lower()):
            if len(tok) >= 2 and tok not in GENERIC_ROLE_SUFFIXES:
                tokens.add(tok)
    return tokens


def is_title_relevant_for_user(
    title: str,
    search_terms: Optional[List[str]] = None,
    user_bad_words: Optional[List[str]] = None,
    raw_text: str = "",
) -> Tuple[bool, str]:
    """Check title relevance strictly against the active user's search_terms and bad_words."""
    t_low = (title or "").strip().lower()
    if not t_low:
        return False, "Empty job title"

    search_blob = " ".join(str(t).lower() for t in (search_terms or []))
    search_tokens = extract_search_tokens(search_terms)

    # User's explicit bad_words always apply; universal non-tech negatives skip anything the user searched for
    for w in (user_bad_words or []):
        w_low = str(w).strip().lower()
        if w_low and w_low not in search_blob and re.search(rf"\b{re.escape(w_low)}\b", t_low):
            return False, f"Excluded keyword '{w_low}'"

    for neg in NEGATIVE_ROLE_KEYWORDS:
        if neg not in search_blob and re.search(rf"\b{re.escape(neg)}\b", t_low):
            return False, f"Unrelated role keyword '{neg}'"

    if not search_tokens:
        return True, "No search-term filter configured"

    haystack = f"{t_low} {(raw_text or '').lower()}"
    if any(re.search(rf"\b{re.escape(tok)}\b", haystack) for tok in search_tokens):
        return True, "Matches user's configured search terms"

    return False, "Unrelated role title for configured search terms"


def load_candidate_skills(user_id: int = 1) -> List[str]:
    """Load the active user's own skills from ProfileService and config_loader."""
    skills: List[str] = []
    try:
        from app.services.profile_service import ProfileService

        user, _, prof = ProfileService().get_primary_user_profile()
        uid = int(user.id) if user and getattr(user, "id", None) else user_id
        if prof:
            for attr in ("skills", "primary_skills", "secondary_skills"):
                raw = getattr(prof, attr, None) or []
                if isinstance(raw, list):
                    for item in raw:
                        val = str(item.get("name", item) if isinstance(item, dict) else item).strip()
                        if val and val.lower() not in {x.lower() for x in skills}:
                            skills.append(val)
        if not skills:
            from modules.config_loader import get_skills

            for item in get_skills(user_id=uid) or []:
                val = str(item).strip()
                if val and val.lower() not in {x.lower() for x in skills}:
                    skills.append(val)
    except Exception:
        pass
    return skills


def evaluate_profile_jd_match(
    title: str,
    description: str,
    job_skills: Optional[List[str]] = None,
    user_id: int = 1,
    candidate_skills: Optional[List[str]] = None,
    search_terms: Optional[List[str]] = None,
) -> Tuple[bool, str]:
    """Check whether a job's title, skills, and description match the active user's profile."""
    t_low = (title or "").strip().lower()
    search_blob = " ".join(str(t).lower() for t in (search_terms or []))
    for neg in NEGATIVE_ROLE_KEYWORDS:
        if neg not in search_blob and re.search(rf"\b{re.escape(neg)}\b", t_low):
            return False, f"Unrelated role keyword '{neg}'"

    skills = [
        str(s.get("name", s) if isinstance(s, dict) else s).strip().lower()
        for s in (candidate_skills if candidate_skills is not None else load_candidate_skills(user_id=user_id))
        if str(s).strip()
    ]

    # If the user hasn't populated profile skills yet, fall back to their search_terms tokens
    if not skills and search_terms:
        skills = sorted(extract_search_tokens(search_terms))

    desc_low = (description or "").lower()
    j_skills = [str(s).strip().lower() for s in (job_skills or []) if str(s).strip()]
    if (not desc_low or len(desc_low) < 100) and not j_skills:
        return True, "No/sparse JD/skills text extracted; relying on title relevance"

    if not skills:
        return True, "No candidate skills configured; relying on title relevance"

    corpus = f"{t_low}\n{' '.join(j_skills)}\n{desc_low}"
    matched = [
        sk for sk in skills
        if len(sk) >= 2 and re.search(rf"\b{re.escape(sk)}\b", corpus)
    ]

    if not matched:
        return False, "No candidate skill overlap in job description or required skills"

    if len(matched) < 2 and (len(desc_low) >= 100 or bool(j_skills)):
        return False, f"Insufficient skill overlap ({', '.join(matched)}); need at least 2 matching profile skills"

    if j_skills:
        tag_hits = [
            js for js in j_skills
            if any(re.search(rf"\b{re.escape(sk)}\b", js) or re.search(rf"\b{re.escape(js)}\b", sk) for sk in skills)
        ]
        overlap_ratio = len(tag_hits) / max(len(j_skills), 1)
        if len(tag_hits) < 2 and overlap_ratio < 0.30:
            return False, (
                f"Low JD skill tag overlap ({len(tag_hits)}/{len(j_skills)}: {', '.join(j_skills[:5])})"
            )

    return True, f"Matched profile skills ({len(matched)}): {', '.join(matched[:6])}"
