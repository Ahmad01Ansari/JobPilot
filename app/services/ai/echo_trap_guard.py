"""Deterministic Echo-Trap and Factual Grounding Audit for AI-generated application drafts.

Prevents AI drafts (cover letters, outreach pitches, QnA responses) from:
1. Lifting 5+ word verbatim phrases from job postings or company pages.
2. Echoing informal posting buzzwords/slang ("rockstar", "ninja", "messy", etc.).
3. Introducing ungrounded years or years-of-experience claims absent from verified profile facts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Dict, Iterable, List, Optional, Set


_WORD_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9'+.#-]*", re.IGNORECASE)
_QUOTED_SEGMENT_RE = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d')
_YEAR_RE = re.compile(r"\b(?:19\d{2}|20[0-3]\d)\b")
_YEARS_EXP_RE = re.compile(r"\b(\d+(?:\.\d+)?)\+?\s+years?(?:\s+of)?\s+experience\b", re.IGNORECASE)

VOICE_BUZZWORDS = (
    "rockstar",
    "ninja",
    "guru",
    "wizard",
    "10x",
    "create leverage",
    "move the needle",
    "hit the ground running",
    "wear many hats",
    "fast-paced environment",
    "synergy",
    "game-changer",
    "messy",
)


@dataclass
class DraftAuditResult:
    """Structured findings from Echo-Trap and Factual Grounding checks."""

    is_clean: bool
    phrase_lifts: List[str] = field(default_factory=list)
    voice_echoes: List[str] = field(default_factory=list)
    ungrounded_claims: List[str] = field(default_factory=list)


def _flatten_strings(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        out: List[str] = []
        for v in value.values():
            out.extend(_flatten_strings(v))
        return out
    if isinstance(value, (list, tuple, set)):
        out = []
        for item in value:
            out.extend(_flatten_strings(item))
        return out
    return [str(value)]


class EchoTrapGuard:
    """Detects posting echo traps and ungrounded numeric/date claims in AI drafts."""

    GROUNDING_AND_ECHO_DIRECTIVE = (
        "DRAFTING & GROUNDING RULES: Reuse hard technical keywords (tools, frameworks, certifications) "
        "literally for ATS matching, but NEVER copy 5+ word phrases verbatim or echo informal posting slang. "
        "Every date, company name, title, and quantitative metric MUST come strictly from verified candidate facts; "
        "never invent or inflate experience."
    )

    @staticmethod
    def detect_phrase_lifts(draft: str, source_text: str, min_words: int = 5) -> List[str]:
        """Return verbatim n-gram phrases (>= min_words) lifted from source_text into draft."""
        if not draft or not source_text or min_words < 2:
            return []

        source_tokens = [t.lower() for t in _WORD_TOKEN_RE.findall(source_text)]
        if len(source_tokens) < min_words:
            return []

        source_ngrams: Set[tuple[str, ...]] = {
            tuple(source_tokens[i : i + min_words])
            for i in range(len(source_tokens) - min_words + 1)
        }

        unquoted_draft = _QUOTED_SEGMENT_RE.sub(" ", draft)
        draft_tokens = [t.lower() for t in _WORD_TOKEN_RE.findall(unquoted_draft)]
        if len(draft_tokens) < min_words:
            return []

        lifts: List[str] = []
        seen: Set[str] = set()
        for i in range(len(draft_tokens) - min_words + 1):
            gram = tuple(draft_tokens[i : i + min_words])
            if gram in source_ngrams:
                phrase = " ".join(gram)
                if phrase not in seen:
                    seen.add(phrase)
                    lifts.append(phrase)
        return lifts

    @staticmethod
    def detect_voice_echoes(
        draft: str,
        source_text: str,
        buzzwords: Iterable[str] = VOICE_BUZZWORDS,
    ) -> List[str]:
        """Return informal buzzwords present in both source_text and draft."""
        if not draft or not source_text:
            return []
        draft_low = draft.lower()
        source_low = source_text.lower()
        hits: List[str] = []
        for phrase in buzzwords:
            pat = rf"(?<!\w){re.escape(phrase.lower())}(?!\w)"
            if re.search(pat, source_low) and re.search(pat, draft_low):
                hits.append(phrase)
        return hits

    @staticmethod
    def audit_grounding(draft: str, verified_facts: Dict[str, Any]) -> List[str]:
        """Flag years or years-of-experience claims in draft absent from verified_facts."""
        if not draft:
            return []

        facts_blob = " ".join(_flatten_strings(verified_facts))
        verified_years = set(_YEAR_RE.findall(facts_blob))
        issues: List[str] = []

        for year in sorted(set(_YEAR_RE.findall(draft))):
            if verified_years and year not in verified_years:
                issues.append(f"Ungrounded year '{year}' not found in verified profile facts.")

        declared_exp = verified_facts.get("years_of_experience")
        if declared_exp is not None:
            try:
                max_exp = float(declared_exp)
                for m in _YEARS_EXP_RE.finditer(draft):
                    claimed = float(m.group(1))
                    if claimed > max_exp + 0.5:
                        issues.append(
                            f"Ungrounded experience claim '{m.group(0)}' exceeds verified {max_exp:g} years."
                        )
            except (TypeError, ValueError):
                pass

        return issues

    @classmethod
    def audit_draft(
        cls,
        draft: str,
        source_text: str = "",
        verified_facts: Optional[Dict[str, Any]] = None,
    ) -> DraftAuditResult:
        """Run full Echo-Trap and Factual Grounding audit on a generated draft."""
        lifts = cls.detect_phrase_lifts(draft, source_text) if source_text else []
        echoes = cls.detect_voice_echoes(draft, source_text) if source_text else []
        ungrounded = cls.audit_grounding(draft, verified_facts) if verified_facts else []
        return DraftAuditResult(
            is_clean=not (lifts or echoes or ungrounded),
            phrase_lifts=lifts,
            voice_echoes=echoes,
            ungrounded_claims=ungrounded,
        )
