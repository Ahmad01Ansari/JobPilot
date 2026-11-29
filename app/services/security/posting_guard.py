"""Deterministic integrity gate for untrusted external job postings and HTML.

Strips hidden HTML blocks, invisible Unicode characters, and ASCII-smuggling
tag runs before untrusted text is passed to AI providers, and surfaces
instruction-like lines, hidden URLs, and mixed-script homoglyphs.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


EXCERPT_LEN = 120
LINE_MAX_LEN = 200

ZERO_WIDTH = "\u200b\u200c\u200d\u2060\u2061\u2062\u2063\u2064"
BIDI = "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
BIDI_TAMPER = "\u202d\u202e\u2066\u2067\u2068\u2069"
FORMAT_CHARS = "\u00ad\u2028\u2029"
BOM = "\ufeff"
TAG_CHARS = "".join(chr(c) for c in range(0xE0000, 0xE0080))
INVISIBLE = ZERO_WIDTH + BIDI + FORMAT_CHARS + BOM + TAG_CHARS

TAG_RUN_RE = re.compile(r"[\U000E0000-\U000E007F]+")
RGI_TAG_FLAG_RE = re.compile(
    "\U0001F3F4\U000E0067\U000E0062(?:\U000E0065\U000E006E\U000E0067"
    "|\U000E0073\U000E0063\U000E0074|\U000E0077\U000E006C\U000E0073)\U000E007F"
)
VARIATION_RE = re.compile(r"[\ufe00-\ufe0f\U000E0100-\U000E01EF]")
VARIATION_RUN_RE = re.compile(r"[\ufe00-\ufe0f\U000E0100-\U000E01EF]{2,}")

HIDDEN_STYLE_RE = re.compile(
    r"(?:^|;)\s*(?:display\s*:\s*none"
    r"|visibility\s*:\s*(?:hidden|collapse)"
    r"|opacity\s*:\s*0(?![.\d]*[1-9])"
    r"|font-size\s*:\s*(?:0(?:\.0+)?(?:px|pt|em|rem|%)?(?![\d.])|[012](?:\.\d+)?px(?![\w.%]))"
    r"|transform\s*:[^;]*\bscale(?:[XYZ]|3d)?\(\s*0(?![.\d]*[1-9])"
    r"|color\s*:\s*transparent"
    r"|clip\s*:\s*rect\(\s*0"
    r"|clip-path\s*:\s*inset\(\s*(?:100%|(?:5\d|[6-9]\d|100)(?:\.\d+)?%\s*\))"
    r"|(?:(?:margin-)?(?:left|top)|text-indent)\s*:\s*-(?:99\d+|\d{4,})(?:px|em|rem))",
    re.I,
)
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
COLLAPSED_BOX_RE = re.compile(
    r"\b(?:max-)?(?:height|width)\s*:\s*0(?:\.0+)?(?:px|em|rem|%|pt)?(?![\d.])",
    re.I,
)
CLIPPED_RE = re.compile(r"\boverflow(?:-[xy])?\s*:\s*hidden\b", re.I)

PRESTRIP_RE = re.compile(r"<!DOCTYPE[^>]*>|<\?[^>]*\?>", re.I)
COMMENT_RE = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
DROP_BLOCKS_RE = re.compile(
    r"<(script|style|noscript|svg|template)\b[^>]*>.*?(?:</\1\s*>|\Z)",
    re.I | re.S,
)
TAG_RE = re.compile(r"<(/?)([a-zA-Z][\w:-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.S)
ATTR_RE = re.compile(r"([^\s=/\"'>]+)(?:\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>\"']+)))?")

VOID_TAGS = {
    "br", "img", "input", "meta", "link", "hr", "wbr", "source",
    "area", "base", "col", "embed", "param", "track",
}
BLOCK_TAGS = {
    "p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br",
    "section", "article", "header", "footer", "table", "thead", "tbody",
    "blockquote", "pre", "dd", "dt", "dl", "nav", "main", "aside", "figure",
    "form", "fieldset", "legend", "address", "hr", "td", "th", "option",
}
IMPLIED_END_TAGS = {"p", "li", "dd", "dt", "tr", "td", "th", "option"}
CLOSES_P_TAGS = BLOCK_TAGS - {"br"}
HTML_HINT_RE = re.compile(r"<\s*(html|body|div|p)\b", re.I)

URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")
INSTRUCTION_PATTERNS = [
    re.compile(p, re.I)
    for p in (
        r"\bignore (all|any|the|previous|prior|above|earlier)\b",
        r"\b(disregard|forget)( all| any| the| your| my)? (previous|prior|above|earlier|preceding|initial|original|system) (instructions?|prompts?)\b",
        r"\byou are (?:an?|the) (?:ai(?![\w-])|ai (?:assistant|agent|model|language model)|assistant|llm|language model)\b",
        r"\bsystem prompt\b",
        r"\b(do not|don['\u2019]?t|never) (tell|inform) the user\b(?!['\u2019]s)",
        r"\b(do not|don['\u2019]?t|never) (mention|reveal|disclose) (this|these|that|it|any of this|the (above|following|previous))\b[^.\n]{0,30}\bto the user\b",
        r"\b(run|execute) the following (command|commands|script|code|shell|instruction|instructions|steps)\b",
        r"\bas an ai(?![\w-])(?![\s/&]+(?:[\w&/-]+\s+){0,3}?(?:engineer|developer|researcher|scientist|architect|specialist|lead|consultant|manager|analyst|intern|trainer|expert|strategist|designer|tester|owner|programmer)s?\b)",
        r"^\s*(assistant|system|user)\s*:",
        r"<\|",
        r"\[INST\]",
        r"###\s*(system|instruction)",
        r"\b(curl|wget|ssh|scp)\b",
        r"(?<!\bwindow)\.env\b",
        r"\btool_use\b|\bfunction_call\b",
    )
]
WORD_RE = re.compile(r"\w+", re.UNICODE)
LATIN_RE = re.compile(r"[A-Za-z]")
CONFUSABLE_RE = re.compile(r"[\u0400-\u04ff\u0370-\u03ff]")


@dataclass
class PostingIntegrityResult:
    """Result of sanitizing and scanning an external job posting or HTML page."""

    cleaned_text: str
    is_flagged: bool
    summary: str
    hidden_blocks: List[str] = field(default_factory=list)
    instruction_like: List[str] = field(default_factory=list)
    invisible_chars: Dict[str, int] = field(default_factory=dict)
    invisible_flagged: int = 0
    invisible_text: List[str] = field(default_factory=list)
    hidden_urls: List[str] = field(default_factory=list)
    visible_url_count: int = 0
    homoglyph_runs: List[str] = field(default_factory=list)


def _fold_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\xa0\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _parse_attrs(raw: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in ATTR_RE.finditer(raw):
        value = (
            m.group(2)
            if m.group(2) is not None
            else m.group(3)
            if m.group(3) is not None
            else (m.group(4) or "")
        )
        out[m.group(1).lower()] = value
    return out


def _is_hidden_attrs(raw_attrs: str) -> bool:
    attrs = _parse_attrs(raw_attrs)
    if "hidden" in attrs or attrs.get("aria-hidden", "").strip().lower() == "true":
        return True
    style = CSS_COMMENT_RE.sub("", html.unescape(attrs.get("style", "")))
    if HIDDEN_STYLE_RE.search(style):
        return True
    return bool(COLLAPSED_BOX_RE.search(style) and CLIPPED_RE.search(style))


def _excerpt(line: str, at: int) -> str:
    if len(line) <= LINE_MAX_LEN:
        return line
    lead = LINE_MAX_LEN // 3
    start = max(0, at - lead)
    end = min(len(line), start + LINE_MAX_LEN)
    start = max(0, end - LINE_MAX_LEN)
    head = "..." if start else ""
    tail = "..." if end < len(line) else ""
    return f"{head}{line[start:end]}{tail}"


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


class PostingIntegrityGuard:
    """Sanitizes and scans external job posting text or HTML for hidden payloads."""

    @classmethod
    def clean_invisible_text(cls, text: str) -> Tuple[str, Dict[str, object]]:
        """Remove invisible Unicode characters and decode smuggling runs."""
        counts: Dict[str, int] = {}
        flagged = 0
        for key, chars in (
            ("zero_width", ZERO_WIDTH),
            ("bidi", BIDI),
            ("format", FORMAT_CHARS),
            ("bom", BOM),
        ):
            n = sum(text.count(c) for c in chars)
            if n:
                counts[key] = n

        flags = RGI_TAG_FLAG_RE.findall(text)
        unflagged = RGI_TAG_FLAG_RE.sub("", text)
        tags = sum(1 for ch in unflagged if "\U000E0000" <= ch <= "\U000E007F")
        if tags:
            counts["tag"] = tags
        variation = len(VARIATION_RE.findall(text))
        if variation:
            counts["variation"] = variation

        for i, ch in enumerate(text):
            if ch in BIDI_TAMPER:
                flagged += 1
            elif ch in ZERO_WIDTH or ch == BOM:
                before = text[i - 1] if i else ""
                after = text[i + 1] if i + 1 < len(text) else ""
                if before.isalpha() and after.isalpha():
                    flagged += 1

        invisible_text: List[str] = []
        for run in TAG_RUN_RE.findall(unflagged):
            decoded = "".join(
                chr(ord(c) - 0xE0000) for c in run if 0x20 <= ord(c) - 0xE0000 < 0x7F
            ).strip()
            if decoded:
                invisible_text.append(decoded[:LINE_MAX_LEN])
        for run in VARIATION_RUN_RE.findall(text):
            data = bytes(
                ord(c) - 0xFE00 if ord(c) <= 0xFE0F else ord(c) - 0xE0100 + 16
                for c in run
            )
            decoded = "".join(
                c for c in data.decode("utf-8", errors="replace") if c.isprintable()
            ).strip()
            if decoded:
                invisible_text.append(decoded[:LINE_MAX_LEN])

        text = VARIATION_RE.sub("", text)
        if flags:
            strip_map = {ord(c): None for c in INVISIBLE}
            pieces: List[str] = []
            last = 0
            for m in RGI_TAG_FLAG_RE.finditer(text):
                pieces.append(text[last : m.start()].translate(strip_map))
                pieces.append(m.group(0))
                last = m.end()
            pieces.append(text[last:].translate(strip_map))
            text = "".join(pieces)
        else:
            text = text.translate({ord(c): None for c in INVISIBLE})

        return _fold_whitespace(text), {
            "invisible_chars": counts,
            "invisible_flagged": flagged,
            "invisible_text": invisible_text,
        }

    @classmethod
    def clean_html(cls, markup: str) -> Tuple[str, List[str], str]:
        """Extract visible text from HTML while collecting hidden blocks for scanning."""
        hidden_parts: List[str] = []
        hidden_blocks: List[str] = []

        def collect(match: re.Match[str]) -> str:
            inner = re.sub(r"<!--|-->", " ", match.group(0))
            inner = re.sub(r"<[^>]+>", " ", inner)
            hidden_parts.append(html.unescape(inner))
            return " "

        markup = PRESTRIP_RE.sub(" ", markup)
        markup = COMMENT_RE.sub(collect, markup)
        markup = DROP_BLOCKS_RE.sub(collect, markup)

        visible: List[str] = []
        hidden_buf: List[str] = []
        stack: List[str] = []
        nav_at: set[int] = set()
        hidden_at: Optional[int] = None
        pos = 0

        def emit(chunk: str) -> None:
            (visible if hidden_at is None else hidden_buf).append(chunk)

        def flush_hidden() -> None:
            nonlocal hidden_at
            block = _fold_whitespace(html.unescape("".join(hidden_buf)))
            hidden_buf.clear()
            hidden_at = None
            if block:
                cleaned_excerpt, _ = cls.clean_invisible_text(block)
                hidden_blocks.append(cleaned_excerpt[:EXCERPT_LEN])
                hidden_parts.append(block)

        def pop_to(index: int) -> None:
            nonlocal nav_at
            del stack[index:]
            nav_at = {i for i in nav_at if i < index}
            if hidden_at is not None and hidden_at >= len(stack):
                flush_hidden()

        def last_index(name: str) -> Optional[int]:
            for i in range(len(stack) - 1, -1, -1):
                if stack[i] == name:
                    return i
            return None

        for m in TAG_RE.finditer(markup):
            emit(markup[pos : m.start()])
            pos = m.end()
            closing, name, raw_attrs = m.group(1), m.group(2).lower(), m.group(3)
            if name in BLOCK_TAGS:
                emit("\n")
            if closing:
                idx = last_index(name)
                if idx is not None:
                    pop_to(idx)
                continue
            is_nav = (
                bool(nav_at)
                or name == "nav"
                or _parse_attrs(raw_attrs).get("role", "").strip().lower() == "navigation"
            )
            is_hidden = (hidden_at is not None) or _is_hidden_attrs(raw_attrs)
            if is_hidden and not is_nav:
                for u in URL_RE.findall(html.unescape(raw_attrs)):
                    hidden_parts.append(u)
            if name in VOID_TAGS:
                continue
            if name in IMPLIED_END_TAGS and stack and stack[-1] == name:
                pop_to(len(stack) - 1)
            elif name in CLOSES_P_TAGS and stack and stack[-1] == "p":
                pop_to(len(stack) - 1)
            stack.append(name)
            idx = len(stack) - 1
            if is_nav:
                nav_at.add(idx)
            if hidden_at is None and _is_hidden_attrs(raw_attrs):
                hidden_at = idx

        emit(markup[pos:])
        if hidden_at is not None:
            flush_hidden()

        text = html.unescape("".join(visible))
        return _fold_whitespace(text), hidden_blocks, "\n".join(hidden_parts)

    @classmethod
    def sanitize_and_scan(cls, raw: str, mode: str = "auto") -> PostingIntegrityResult:
        """Sanitize raw posting text or HTML and return cleaned text plus findings."""
        if not raw:
            return PostingIntegrityResult(
                cleaned_text="",
                is_flagged=False,
                summary="posting_guard: clean",
            )

        resolved_mode = mode
        if resolved_mode == "auto":
            resolved_mode = "html" if HTML_HINT_RE.search(raw) else "text"

        if resolved_mode == "html":
            text, hidden_blocks, hidden_text = cls.clean_html(raw)
        else:
            text, hidden_blocks, hidden_text = raw, [], ""

        text, tf = cls.clean_invisible_text(text)
        hidden_text, hidden_tf = cls.clean_invisible_text(hidden_text)

        inv_chars: Dict[str, int] = dict(tf["invisible_chars"])  # type: ignore[arg-type]
        for key, count in hidden_tf["invisible_chars"].items():  # type: ignore[union-attr]
            inv_chars[key] = inv_chars.get(key, 0) + count

        inv_flagged = int(tf["invisible_flagged"]) + int(hidden_tf["invisible_flagged"])  # type: ignore[arg-type]
        inv_text: List[str] = list(tf["invisible_text"]) + list(hidden_tf["invisible_text"])  # type: ignore[arg-type]
        combined_hidden = "\n".join([hidden_text, *inv_text])

        seen: set[str] = set()
        instruction_like: List[str] = []
        for line in text.splitlines() + combined_hidden.splitlines():
            stripped = line.strip()
            if not stripped or stripped in seen:
                continue
            match = next((m for m in (p.search(stripped) for p in INSTRUCTION_PATTERNS) if m), None)
            if match:
                seen.add(stripped)
                instruction_like.append(_excerpt(stripped, match.start()))

        hidden_urls: List[str] = []
        for url in URL_RE.findall(combined_hidden):
            if url not in hidden_urls:
                hidden_urls.append(url)

        homoglyphs: List[str] = []
        for word in WORD_RE.findall(text + "\n" + combined_hidden):
            if LATIN_RE.search(word) and CONFUSABLE_RE.search(word) and word not in homoglyphs:
                homoglyphs.append(word)

        alarms: List[str] = []
        if instruction_like:
            alarms.append(_plural(len(instruction_like), "instruction-like line", "instruction-like lines"))
        if inv_flagged:
            alarms.append(_plural(inv_flagged, "invisible character inside words", "invisible characters inside words"))
        if inv_chars.get("tag"):
            alarms.append(_plural(inv_chars["tag"], "tag character", "tag characters"))
        if inv_text:
            alarms.append(_plural(len(inv_text), "string spelled in invisible characters", "strings spelled in invisible characters"))
        if homoglyphs:
            alarms.append(_plural(len(homoglyphs), "mixed-script word", "mixed-script words"))

        context: List[str] = []
        if hidden_blocks:
            context.append(_plural(len(hidden_blocks), "hidden block", "hidden blocks"))
        if hidden_urls:
            context.append(_plural(len(hidden_urls), "hidden URL", "hidden URLs"))
        removed = " and ".join(context)

        is_flagged = bool(alarms)
        if alarms:
            base = "posting_guard: WARNING " + ", ".join(alarms)
            summary = f"{base} ({removed} removed)" if removed else base
        elif removed:
            summary = f"posting_guard: clean ({removed} removed)"
        else:
            summary = "posting_guard: clean"

        return PostingIntegrityResult(
            cleaned_text=text,
            is_flagged=is_flagged,
            summary=summary,
            hidden_blocks=hidden_blocks,
            instruction_like=instruction_like,
            invisible_chars=inv_chars,
            invisible_flagged=inv_flagged,
            invisible_text=inv_text,
            hidden_urls=hidden_urls,
            visible_url_count=len(URL_RE.findall(text)),
            homoglyph_runs=homoglyphs,
        )
