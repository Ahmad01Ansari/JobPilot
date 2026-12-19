"""Deterministic fact-grounding and placeholder gate for AI-generated candidate documents."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import List, Optional, Sequence


_PLACEHOLDER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\{\{[^{}]{1,60}\}\}"),
    re.compile(
        r"\[(?:your|candidate|company|recruiter|role|position|date|insert|name|email|phone)[^\]]{0,40}\]",
        re.IGNORECASE,
    ),
    re.compile(r"<(?:insert|your|company|role)[^>]{0,40}>", re.IGNORECASE),
    re.compile(r"\b(?:TODO|TBD|FIXME)\b"),
)

_DEFAULT_FORBIDDEN_PHRASES: tuple[str, ...] = (
    "as an ai",
    "delighted to express my keen interest",
    "results-driven visionary",
    "synergistic paradigm",
)

_METRIC_CLAIM_RE = re.compile(
    r"(?<!\w)(?:\$\d+(?:\.\d+)?[kmbKMB]?|\d+(?:\.\d+)?%|\d+(?:\.\d+)?x)(?!\w)"
)

_YEARS_CLAIM_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\+?\s+years?\s+(?:of\s+)?(?:experience|exp)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class FactGroundingReport:
    """Result of deterministic fact-grounding verification."""

    passed: bool
    placeholder_leaks: List[str] = field(default_factory=list)
    ungrounded_claims: List[str] = field(default_factory=list)
    forbidden_phrases: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class FactGroundingGate:
    """Verifies AI-generated outreach drafts and resumes against verified candidate sources."""

    def __init__(self, extra_forbidden: Optional[Sequence[str]] = None) -> None:
        self.forbidden_phrases = tuple(
            p.lower().strip()
            for p in (*_DEFAULT_FORBIDDEN_PHRASES, *(extra_forbidden or ()))
            if p and p.strip()
        )

    def verify(
        self,
        generated_text: str,
        source_texts: Sequence[str],
        candidate_years: Optional[float] = None,
    ) -> FactGroundingReport:
        """Check generated text for unresolved placeholders, forbidden phrases, and ungrounded metrics."""
        text = (generated_text or "").strip()
        if not text:
            return FactGroundingReport(
                passed=False,
                warnings=["Generated text is empty."],
            )

        placeholder_leaks: List[str] = []
        for pattern in _PLACEHOLDER_PATTERNS:
            for match in pattern.findall(text):
                if match not in placeholder_leaks:
                    placeholder_leaks.append(match)

        lowered = text.lower()
        found_forbidden = [p for p in self.forbidden_phrases if p in lowered]

        combined_sources = "\n".join(s for s in source_texts if s).lower()
        ungrounded_claims: List[str] = []

        if combined_sources:
            for metric in _METRIC_CLAIM_RE.findall(text):
                m_low = metric.lower()
                variants = {m_low}
                if m_low.endswith("%"):
                    variants.add(f"{m_low[:-1]} percent")
                if not any(v in combined_sources for v in variants):
                    if metric not in ungrounded_claims:
                        ungrounded_claims.append(metric)

        if candidate_years is not None:
            for years_str in _YEARS_CLAIM_RE.findall(text):
                try:
                    claimed = float(years_str)
                except ValueError:
                    continue
                if claimed > candidate_years + 0.5:
                    claim_label = f"{years_str} years experience (verified: {candidate_years:g})"
                    if claim_label not in ungrounded_claims:
                        ungrounded_claims.append(claim_label)

        warnings: List[str] = []
        if placeholder_leaks:
            warnings.append(f"Unresolved placeholders: {', '.join(placeholder_leaks)}")
        if ungrounded_claims:
            warnings.append(f"Ungrounded numeric/experience claims: {', '.join(ungrounded_claims)}")
        if found_forbidden:
            warnings.append(f"Forbidden phrases detected: {', '.join(found_forbidden)}")

        passed = not (placeholder_leaks or ungrounded_claims or found_forbidden)
        return FactGroundingReport(
            passed=passed,
            placeholder_leaks=placeholder_leaks,
            ungrounded_claims=ungrounded_claims,
            forbidden_phrases=found_forbidden,
            warnings=warnings,
        )
