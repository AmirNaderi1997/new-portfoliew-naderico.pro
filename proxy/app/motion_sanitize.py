"""Static safety gate for model-written HyperFrames compositions.

The director returns a full HTML document that a headless browser will execute. Before
anything is written to disk this module rejects compositions that:

* are larger than 200 KB;
* reference any URL other than the handful of local files the renderer provides;
* embed frames, objects, forms, media elements or inline event handlers;
* use network, socket, worker, storage, eval or wall-clock APIs;
* name a typeface that is not shipped with the renderer.

This is defence in depth. The browser itself also runs with every non-loopback request
blackholed (motion_assets/chrome-offline.sh), under a hard timeout, in a temp directory.
A rejection is an UnsafeComposition; its message is for logs only, never for clients.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from .motion_models import ALLOWED_FONTS, GENERIC_FONTS, FormatSpec, FPS

MAX_COMPOSITION_BYTES = 200 * 1024

# The only local files a composition may reference. The renderer writes them itself.
ALLOWED_LOCAL_FILES = ("background.png", "footage.mp4")
COMPOSITION_ID = "main"


class UnsafeComposition(Exception):
    """The composition failed validation. Safe to log, never to return to a client."""


BLOCKED_TAGS = frozenset(
    {
        "iframe", "frame", "frameset", "embed", "object", "applet", "portal", "fencedframe",
        "form", "input", "textarea", "select", "base", "video", "audio", "source", "track",
        "foreignobject", "link", "meta", "template", "slot",
    }
)

# Inline SVG is useful for draw-on charts and geometric motifs. Keep its surface to
# inert, self-contained geometry: no SVG script, animation, embedded image or references.
SVG_TAGS = frozenset({
    "svg", "g", "path", "line", "polyline", "polygon", "rect", "circle", "ellipse",
    "text", "tspan", "defs", "clippath", "mask", "lineargradient", "radialgradient", "stop",
})

# Attributes that make the browser fetch or navigate. Their values are checked below.
URL_ATTRS = frozenset(
    {
        "src", "href", "xlink:href", "srcset", "poster", "action", "formaction", "data",
        "background", "ping", "longdesc", "cite", "manifest", "codebase", "profile", "usemap",
    }
)
# Attributes that pull in a second document; never allowed.
BLOCKED_ATTRS = frozenset(
    {
        "data-composition-src", "data-var-src", "srcdoc", "is", "contenteditable",
        "autofocus", "popover", "popovertarget",
    }
)

_XMLNS = re.compile(r"""\bxmlns(?::\w+)?\s*=\s*(["'])https?://www\.w3\.org/[^"']*\1""", re.IGNORECASE)
_GSAP_TAG = re.compile(
    r"""<script\b[^>]*\bsrc\s*=\s*(["'])(?:\./)?gsap(?:\.min)?\.js\1[^>]*>\s*</script>""",
    re.IGNORECASE,
)
_FONTS_LINK = re.compile(
    r"""<link\b[^>]*\bhref\s*=\s*(["'])(?:\./)?fonts\.css\1[^>]*>""", re.IGNORECASE
)
# The renderer writes its own charset and viewport tags.
_HARMLESS_META = re.compile(
    r"""<meta\s+(?:charset\s*=\s*["']?[\w-]+["']?|name\s*=\s*["']viewport["']\s+content\s*=\s*["'][^"'<>]*["'])\s*/?>""",
    re.IGNORECASE,
)
# Only a doctype and the <html> tag may precede <head>. The renderer puts its CSP first in
# <head>, so anything earlier (a script, or a comment hiding a decoy "<head>") would run
# before the policy exists. motion_render uses this same pattern to find the insertion point.
DOCUMENT_HEAD = re.compile(r"\A\s*(?:<!doctype\s+html\s*>\s*)?(?:<html\b[^<>]*>\s*)?<head\b[^<>]*>", re.IGNORECASE)
_SCHEME_URL = re.compile(r"(?i)(?<![a-z0-9_-])(?:https?|wss?|ftp|file)\s*:\s*(?:/|\\)\s*(?:/|\\)")
_SCHEME_OPAQUE = re.compile(r"(?i)(?<![a-z0-9_-])(?:javascript|vbscript|blob)\s*:")
_DATA_URI = re.compile(r"(?i)(?<![a-z0-9_-])data\s*:\s*[a-z]+/[a-z0-9.+-]+")

_CSS_URL = re.compile(r"""url\(\s*(["']?)(.*?)\1\s*\)""", re.IGNORECASE | re.DOTALL)
_CSS_BAD = re.compile(r"@import|expression\s*\(|behavior\s*:|-moz-binding|image-set\s*\(", re.IGNORECASE)
_FONT_FAMILY = re.compile(r"font-family\s*:\s*([^;}\n]+)", re.IGNORECASE)
_FONT_SHORTHAND = re.compile(r"(?<![\w-])font\s*:\s*([^;}\n]+)", re.IGNORECASE)
_FONT_SIZE_THEN_FAMILIES = re.compile(
    r"\d(?:\.\d+)?(?:px|pt|em|rem|%|vw|vh|vmin|vmax)\b(?:\s*/\s*[\d.]+[a-z%]*)?\s+(.+)$", re.IGNORECASE
)
_FONT_FACE = re.compile(r"@font-face", re.IGNORECASE)

JS_DENY: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern), label)
    for pattern, label in (
        (r"\.\s*(?:play\s*\(|autoplay\b)|\bsetAttribute\s*\([^)]*[\"\']autoplay", "autoplay media"),
        (r"\bfetch\s*\(", "fetch"),
        (r"\bXMLHttpRequest\b", "XMLHttpRequest"),
        (r"\b(?:WebSocket|WebTransport|EventSource|BroadcastChannel)\b", "socket"),
        (r"\bsendBeacon\b", "sendBeacon"),
        (r"\bimportScripts\b|\bWorker\b|\bSharedWorker\b|\bserviceWorker\b|\bWorklet\b", "worker"),
        (r"\bRTC[A-Z]\w*|\bnavigator\b|\bWebTransport\b", "browser network API"),
        (r"\bimport\s*[({*\w]|\bexport\s+(?:default|const|let|var|function|class|\{)", "module syntax"),
        (r"\beval\s*\(|\bFunction\s*\(|\bnew\s+Function\b|\.constructor\b|__proto__|\bsetPrototypeOf\b", "dynamic code"),
        (r"\bdocument\s*\.\s*(?:write|writeln|cookie|domain)\b|\bdocument\.open\b", "document write"),
        (r"\bwindow\s*\.\s*(?:open|location|name|top|parent|opener|frames|postMessage)\b|\bpostMessage\b", "window escape"),
        (r"\blocation\s*(?:\.|=|\[)|\bhistory\s*\.", "navigation"),
        (r"\b(?:localStorage|sessionStorage|indexedDB|caches|cookieStore)\b", "storage"),
        (r"\bglobalThis\b|\bwindow\s*\[|\bself\s*\[|\bthis\s*\[\s*[\"'`]", "dynamic global access"),
        (r"\[\s*[\"'`]\s*(?:fetch|eval|Function|XMLHttpRequest|WebSocket|constructor|import)\b", "bracket access"),
        (r"\bwith\s*\(", "with statement"),
        (
            r"\bcreateElement(?:NS)?\s*\([^)]*[\"'`]\s*(?:script|iframe|link|object|embed|img|image|video|audio|source|base|form|meta|style)\b",
            "createElement of a loading element",
        ),
        (r"\.\s*(?:src|href|srcset|action|poster)\s*=(?!=)", "assigning a URL property"),
        (r"\bsetAttribute(?:NS)?\s*\([^)]*[\"'`]\s*(?:src|href|srcset|xlink:href|action|poster|on\w+)\b", "setAttribute of a URL"),
        (r"\bnew\s+(?:Image|Audio|Option)\b|\bAudio\s*\(", "media constructor"),
        (r"\binsertAdjacentHTML\b|\bouterHTML\s*=|\binnerHTML\s*[+]?=\s*[^;]*<\s*(?:script|iframe|img|link)", "HTML injection"),
        (r"\b(?:Date\s*\.\s*now|performance\s*\.\s*now|new\s+Date\b)", "wall clock"),
        (r"\b(?:setTimeout|setInterval|requestAnimationFrame|requestIdleCallback)\b", "free-running timer"),
    )
)


class _Scan(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []
        self.scripts: list[str] = []
        self.styles: list[str] = []
        self.style_attrs: list[str] = []
        self.texts: list[str] = []
        self.root_tags: list[dict[str, str | None]] = []
        self._stack: list[str] = []
        self._buf: list[str] = []
        self._svg_depth = 0
        self._videos = 0

    # --- tags ------------------------------------------------------------------
    def handle_starttag(self, tag: str, attrs) -> None:
        self._start(tag, attrs)
        if tag in {"script", "style"}:
            self._stack.append(tag)
            self._buf = []

    def handle_startendtag(self, tag: str, attrs) -> None:
        self._start(tag, attrs)
        if tag.lower() == "svg":
            self._svg_depth -= 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "svg" and self._svg_depth:
            self._svg_depth -= 1
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()
            body = "".join(self._buf)
            (self.scripts if tag == "script" else self.styles).append(body)
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._stack:
            self._buf.append(data)
        else:
            self.texts.append(data)

    def handle_decl(self, decl: str) -> None:  # <!doctype ...>
        pass

    def handle_pi(self, data: str) -> None:
        self.problems.append("processing instruction")

    def unknown_decl(self, data: str) -> None:
        if data.upper().startswith("CDATA"):
            return
        self.problems.append("conditional comment / declaration")

    def _start(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag == "svg":
            self._svg_depth += 1
        if self._svg_depth and tag not in SVG_TAGS:
            self.problems.append(f"SVG <{tag}> is not allowed")
        if tag == "video" and not self._svg_depth:
            self._videos += 1
            values = dict(attrs)
            allowed = {"src", "id", "class", "style", "muted", "playsinline", "preload",
                       "data-start", "data-duration", "data-track-index"}
            if (self._videos != 1 or values.get("src") != "footage.mp4"
                    or len(values) != len(attrs) or set(values) - allowed
                    or "muted" not in values or "playsinline" not in values):
                self.problems.append("only one muted local footage video is allowed")
            if "style" in values:
                self.style_attrs.append(values["style"] or "")
            return
        if tag in BLOCKED_TAGS:
            self.problems.append(f"<{tag}> is not allowed")
            return
        if tag == "script":
            values = {k.lower(): v for k, v in attrs}
            if "src" in values:
                self.problems.append("external <script src>")
            kind = (values.get("type") or "").strip().lower()
            if kind and kind not in {"text/javascript", "application/javascript"}:
                self.problems.append(f"<script type={kind}> is not allowed")
        for raw_name, raw_value in attrs:
            name = raw_name.lower()
            value = (raw_value or "").strip()
            if name.startswith("on"):
                self.problems.append(f"inline event handler {name}")
            elif name in BLOCKED_ATTRS:
                self.problems.append(f"attribute {name} is not allowed")
            elif name in URL_ATTRS:
                if tag == "script":
                    continue  # already reported
                if not _local_ref_ok(value):
                    self.problems.append(f"{name} references a non-local URL")
            elif name == "style":
                self.style_attrs.append(value)
        if "data-composition-id" in {k.lower() for k, _ in attrs}:
            self.root_tags.append({k.lower(): v for k, v in attrs})


def _local_ref_ok(value: str) -> bool:
    if not value:
        return True
    if value.startswith("#") and re.fullmatch(r"#[\w:.-]+", value):
        return True
    return value in ALLOWED_LOCAL_FILES or value in {f"./{f}" for f in ALLOWED_LOCAL_FILES}


def _check_css(css: str, problems: list[str]) -> None:
    if _CSS_BAD.search(css):
        problems.append("CSS uses @import, expression(), behavior or image-set()")
    if _FONT_FACE.search(css):
        problems.append("@font-face is provided by the renderer")
    for match in _CSS_URL.finditer(css):
        target = match.group(2).strip()
        if not _local_ref_ok(target):
            problems.append("CSS url() references a non-local file")
    families: list[str] = []
    for match in _FONT_FAMILY.finditer(css):
        families.extend(match.group(1).split(","))
    for match in _FONT_SHORTHAND.finditer(css):
        # `font: 600 34px/1 'Inter', sans-serif`: the families follow the size token.
        size = _FONT_SIZE_THEN_FAMILIES.search(match.group(1))
        if size:
            families.extend(size.group(1).split(","))
    for family in families:
        name = family.replace("!important", "").strip().strip("\"'").strip()
        lowered = name.lower()
        if not name or lowered.startswith("var(") or lowered in GENERIC_FONTS:
            continue
        if name not in ALLOWED_FONTS:
            problems.append(f"font family {name!r} is not shipped with the renderer")


def sanitize_composition(html: str, spec: FormatSpec, duration: int) -> str:
    """Validate a composition and return it normalised, or raise UnsafeComposition.

    Normalisation rewrites the root element's size, duration and fps to the authoritative
    values and removes the (optional) local script/link tags the renderer injects itself.
    """
    if not isinstance(html, str):
        raise UnsafeComposition("composition is not text")
    if len(html.encode("utf-8", errors="ignore")) > MAX_COMPOSITION_BYTES:
        raise UnsafeComposition("composition exceeds 200 KB")
    if "\x00" in html:
        raise UnsafeComposition("composition contains a NUL byte")

    cleaned = _GSAP_TAG.sub("", html)
    cleaned = _FONTS_LINK.sub("", cleaned)
    cleaned = _HARMLESS_META.sub("", cleaned)
    scannable = _XMLNS.sub("", cleaned)

    problems: list[str] = []
    if _SCHEME_URL.search(scannable):
        problems.append("contains an absolute URL")
    if _SCHEME_OPAQUE.search(scannable):
        problems.append("contains a javascript:/blob: URL")
    if _DATA_URI.search(scannable):
        problems.append("contains a data: URI")

    scan = _Scan()
    try:
        scan.feed(scannable)
        scan.close()
    except Exception as exc:  # noqa: BLE001 - malformed markup is just a rejection
        raise UnsafeComposition("composition could not be parsed") from exc
    problems.extend(scan.problems)

    for css in [*scan.styles, *scan.style_attrs]:
        _check_css(css, problems)
    for script in scan.scripts:
        for pattern, label in JS_DENY:
            if pattern.search(script):
                problems.append(f"script uses {label}")

    if len(scan.root_tags) != 1:
        problems.append("composition needs exactly one data-composition-id root")
    elif scan.root_tags[0].get("data-composition-id") != COMPOSITION_ID:
        problems.append(f'root data-composition-id must be "{COMPOSITION_ID}"')
    registered = {
        m.group(1)
        for script in scan.scripts
        for m in re.finditer(r"""__timelines\s*\[\s*["']([^"']+)["']\s*\]\s*=""", script)
    }
    if registered != {COMPOSITION_ID}:
        problems.append('timeline must be registered once as window.__timelines["main"]')
    if not re.search(r"<html\b", scannable, re.IGNORECASE) or not re.search(r"<head\b", scannable, re.IGNORECASE):
        problems.append("composition must be a full document with <html> and <head>")
    elif not DOCUMENT_HEAD.match(cleaned):
        problems.append("only <!doctype html> and <html> may come before <head>")
    if not re.search(r"<body\b", scannable, re.IGNORECASE):
        problems.append("composition must have a <body>")

    if problems:
        # De-duplicate but keep order so logs stay short.
        raise UnsafeComposition("; ".join(dict.fromkeys(problems)))

    return _normalise_root(cleaned, spec, duration)


# --- Persian letter joining ---------------------------------------------------------------
#
# Persian letters join to their neighbours, but only inside one text run: a word split across
# two elements (per-character animation, or a span ending at a zero-width non-joiner) renders
# as broken, unjoined pieces such as "شلوغ ،ها". These are lint problems, so the director gets
# one repair, not a rejection. Words must be whole elements separated by a real space.

_FA_LETTER = "ؠ-يٮ-ۓەۺ-ۿ"
_INLINE_TAG = r"</?(?:span|b|i|em|strong|u|s|mark|small|sub|sup|bdi|bdo|q|abbr|label)\b[^>]*>"
# A letter, then only inline tags (no space, no text), then a letter: one word in two elements.
_FA_SPLIT_WORD = re.compile(rf"[{_FA_LETTER}]‌?(?:{_INLINE_TAG})+‌?[{_FA_LETTER}]", re.IGNORECASE)
_FA_ANY = re.compile(rf"[{_FA_LETTER}]")
_SCRIPT_OR_STYLE = re.compile(r"<(script|style)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_SCRIPT_BODY = re.compile(r"<script\b[^>]*>(.*?)</script\s*>", re.IGNORECASE | re.DOTALL)
_CHAR_SPLITTERS = (
    (re.compile(r"""\.split\(\s*(['"`])\1\s*\)"""), "split('')"),
    (re.compile(r"""\.split\(\s*/\(\?:\)/\w*\s*\)"""), "split(/(?:)/)"),
    (re.compile(r"Array\.from\([^)]*\b(?:textContent|innerText|innerHTML)\b"), "Array.from(text)"),
    (re.compile(r"\[\s*\.\.\.[^\]]*\b(?:textContent|innerText|innerHTML)\b"), "[...text]"),
    (re.compile(r"\bSplitText\b"), "SplitText"),
)
_TAGS_ONLY = re.compile(r"<[^>]+>")


def persian_split_problems(html: str) -> list[str]:
    """Persian text animated per character, or a Persian word split across elements."""
    if not _FA_ANY.search(html):
        return []
    problems = []
    markup = _SCRIPT_OR_STYLE.sub(" ", html)
    match = _FA_SPLIT_WORD.search(markup)
    if match:
        word = _TAGS_ONLY.sub("", markup[max(0, match.start() - 12): match.end() + 12]).split()
        problems.append(
            "persian_split_word: a Persian word is split across elements (near \"" + " ".join(word)[:40] + "\"), which "
            "breaks its joined letters. Keep every Persian word, including suffixes after a zero-width non-joiner "
            "(شلوغی‌ها), whole inside ONE element, separate word elements with a normal space, and animate whole "
            "words or lines, never characters."
        )
    scripts = " ".join(_SCRIPT_BODY.findall(html))
    used = [label for pattern, label in _CHAR_SPLITTERS if pattern.search(scripts)]
    if used:
        problems.append(
            f"persian_split_chars: the script splits text into characters ({', '.join(used)}). Persian letters must "
            "stay joined: animate whole words or whole lines only."
        )
    return problems


_ROOT_TAG = re.compile(r"<([a-zA-Z][\w-]*)\b([^>]*?\bdata-composition-id\s*=[^>]*)>", re.DOTALL)
_ROOT_ATTRS = ("data-width", "data-height", "data-duration", "data-fps", "data-start")


def _normalise_root(html: str, spec: FormatSpec, duration: int) -> str:
    match = _ROOT_TAG.search(html)
    if match is None:  # pragma: no cover - guarded by the scan above
        raise UnsafeComposition("root element not found")
    tag, attrs = match.group(1), match.group(2)
    for name in _ROOT_ATTRS:
        attrs = re.sub(rf"""\s{name}\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""", "", attrs, flags=re.IGNORECASE)
    attrs = attrs.rstrip().rstrip("/")
    root = (
        f'<{tag}{attrs} data-start="0" data-width="{spec.width}" data-height="{spec.height}" '
        f'data-duration="{duration}" data-fps="{FPS}">'
    )
    return html[: match.start()] + root + html[match.end():]
