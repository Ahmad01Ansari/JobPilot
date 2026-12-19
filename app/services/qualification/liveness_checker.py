"""Zero-token job posting liveness and expiry detection."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import enum
import html
import re
import time
import unicodedata
from typing import Optional
import urllib.error
import urllib.request

from app.services.security.url_validator import URLSecurityValidator


class LivenessStatus(str, enum.Enum):
    """Status of a job posting's availability."""

    ACTIVE = "active"
    EXPIRED = "expired"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class LivenessResult:
    """Structured outcome of a liveness or expiry check."""

    status: LivenessStatus
    reason: str
    matched_pattern: Optional[str] = None
    http_status: Optional[int] = None


_EXPIRED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "job_no_longer_available",
        re.compile(r"\bjob\s+(?:is\s+)?no longer available\b", re.IGNORECASE),
    ),
    (
        "role_no_longer_open",
        re.compile(
            r"\b(?:job|position|role|posting|opening|requisition|listing)\b"
            r"[^.!?\n]{0,120}?\b(?:is|was)\s+no longer open"
            r"(?!\s+to\b(?!\s+(?:new\s+|all\s+|further\s+)?(?:applicants?|applications?|candidates?|submissions?|everyone|anyone|the\s+public)\b"
            r"(?!\s+(?:outside|in|from|who|based|residing|living|located|within|except|other|without|that|with|currently|not)\b)))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "position_filled",
        re.compile(
            r"\b(?:job|jobs|position|role|posting|opening|vacancy|requisition|req|listing)\b"
            r"[\s\S]{0,60}?(?<!\bapplication )(?<!\bform )has been filled\b(?!\s+out)",
            re.IGNORECASE,
        ),
    ),
    (
        "posting_expired",
        re.compile(
            r"\b(?:this job has expired|job posting has expired|posting has expired|requisition has been closed)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "applications_closed",
        re.compile(
            r"\b(?:applications?\s+(?:are|is)\s+now\s+closed|no\s+longer\s+accepting\s+applications?"
            r"(?!\s+(?:via|by|through|from)\s+(?:email|staffing|agencies|recruiters?)))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "multilingual_closed",
        re.compile(
            r"\b(?:cette offre n'est plus disponible|esta oferta ya no esta disponible|"
            r"diese stelle ist nicht mehr verfugbar|no longer accepting responses)\b",
            re.IGNORECASE,
        ),
    ),
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def normalize_for_match(text: str) -> str:
    """Normalize typographic quotes, diacritics, and whitespace for pattern matching."""
    if not isinstance(text, str) or not text:
        return ""
    cleaned = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u02bc", "'")
        .replace("\u2032", "'")
        .replace("\u00b4", "'")
        .replace("`", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2033", '"')
    )
    decomposed = unicodedata.normalize("NFD", cleaned)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", stripped).strip()


class JobLivenessChecker:
    """Zero-token deterministic checker for expired or closed job postings."""

    DEFAULT_TTL_SECONDS = 300.0
    MAX_CACHE_ENTRIES = 512

    def __init__(self, ttl_seconds: float = DEFAULT_TTL_SECONDS) -> None:
        self.ttl_seconds = ttl_seconds
        self._cache: OrderedDict[str, tuple[float, LivenessResult]] = OrderedDict()

    def check_text(self, text: str) -> LivenessResult:
        """Inspect job title, description, or page text for closure signals."""
        normalized = normalize_for_match(text)
        if not normalized:
            return LivenessResult(
                status=LivenessStatus.UNCERTAIN,
                reason="Empty posting text.",
            )

        for label, pattern in _EXPIRED_PATTERNS:
            if pattern.search(normalized):
                return LivenessResult(
                    status=LivenessStatus.EXPIRED,
                    reason=f"Matched closure banner ({label}).",
                    matched_pattern=label,
                )

        return LivenessResult(
            status=LivenessStatus.ACTIVE,
            reason="No closure or expiry signals detected.",
        )

    def check_url(self, url: str, timeout: float = 8.0) -> LivenessResult:
        """Perform a safe zero-token HTTP liveness check with TTL caching."""
        clean_url = (url or "").strip()
        if not clean_url:
            return LivenessResult(LivenessStatus.UNCERTAIN, "Empty URL.")

        is_safe, reason = URLSecurityValidator.is_safe_url(clean_url)
        if not is_safe:
            return LivenessResult(
                LivenessStatus.UNCERTAIN,
                f"URL failed security validation: {reason}",
            )

        now = time.monotonic()
        cached = self._cache.get(clean_url)
        if cached is not None:
            ts, result = cached
            if now - ts < self.ttl_seconds:
                self._cache.move_to_end(clean_url)
                return result
            self._cache.pop(clean_url, None)

        result = self._fetch_and_classify(clean_url, timeout=timeout)
        self._cache[clean_url] = (now, result)
        while len(self._cache) > self.MAX_CACHE_ENTRIES:
            self._cache.popitem(last=False)
        return result

    def _fetch_and_classify(self, url: str, timeout: float) -> LivenessResult:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = getattr(resp, "status", 200)
                final_url = resp.geturl() or url
                is_safe, reason = URLSecurityValidator.is_safe_url(final_url)
                if not is_safe:
                    return LivenessResult(
                        LivenessStatus.UNCERTAIN,
                        f"Redirect destination failed security validation: {reason}",
                        http_status=status_code,
                    )
                if status_code in (404, 410):
                    return LivenessResult(
                        LivenessStatus.EXPIRED,
                        f"HTTP {status_code} posting removed.",
                        http_status=status_code,
                    )
                raw_bytes = resp.read(200_000)
                body_text = html.unescape(
                    _HTML_TAG_RE.sub(" ", raw_bytes.decode("utf-8", errors="replace"))
                )
                text_result = self.check_text(body_text)
                return LivenessResult(
                    status=text_result.status,
                    reason=text_result.reason,
                    matched_pattern=text_result.matched_pattern,
                    http_status=status_code,
                )
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                return LivenessResult(
                    LivenessStatus.EXPIRED,
                    f"HTTP {exc.code} posting no longer exists.",
                    http_status=exc.code,
                )
            if exc.code in (401, 403, 429):
                return LivenessResult(
                    LivenessStatus.UNCERTAIN,
                    f"HTTP {exc.code} access/rate-limit wall; status unknown.",
                    http_status=exc.code,
                )
            return LivenessResult(
                LivenessStatus.UNCERTAIN,
                f"HTTP {exc.code} during liveness check.",
                http_status=exc.code,
            )
        except Exception as exc:
            return LivenessResult(
                LivenessStatus.UNCERTAIN,
                f"Network error during liveness check: {type(exc).__name__}",
            )
