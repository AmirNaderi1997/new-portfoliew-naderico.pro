"""Quality gates for the soundtrack, the subtitles and the final file.

Every check produces a row in a QualityReport, which is stored with the job and returned to
the client. A failed gate is repaired once by the caller; if it still fails the job fails.
A soft check never fails its section: when it does not pass it is a warning, shown with the
result, because the video is still fine to deliver (a locked quote that leaves part of the video
silent, a TTS take with a few clipped peaks that the master no longer has).

Text comparison is done on normalised text: Persian letter variants and digits are unified,
number words become digits ("twenty five" == "25", "بیست و پنج" == "۲۵"), "%" becomes a word
and punctuation goes, because Whisper and the script legitimately differ there.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

# Character error rate limits (spec): voice-over per language, and a looser one for songs.
CER_LIMITS = {"en": 0.10, "fa": 0.15}
SONG_CER_LIMIT = 0.40
MEANING_MIN = 0.85
MAX_MID_SILENCE_S = 1.5
MAX_AV_DRIFT_S = 0.2
TARGET_LUFS = -14.0
LUFS_TOLERANCE = 1.5

_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_TO_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_ARABIC_VARIANTS = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ة": "ه", "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "ۀ": "ه", "٫": ".", "٬": ","})
_DIACRITICS = re.compile(r"[ً-ٰٟـ]")
_PERSIAN_LETTER = re.compile(r"[؀-ۿ]")
_LATIN_LETTER = re.compile(r"[A-Za-z]")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

_EN_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_EN_TENS = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if i >= 2}
_FA_UNITS = {"صفر": 0, "یک": 1, "دو": 2, "سه": 3, "چهار": 4, "پنج": 5, "شش": 6, "هفت": 7, "هشت": 8, "نه": 9, "ده": 10,
             "یازده": 11, "دوازده": 12, "سیزده": 13, "چهارده": 14, "پانزده": 15, "شانزده": 16, "هفده": 17, "هجده": 18, "نوزده": 19}
_FA_TENS = {"بیست": 20, "سی": 30, "چهل": 40, "پنجاه": 50, "شصت": 60, "هفتاد": 70, "هشتاد": 80, "نود": 90}
_FA_HUNDREDS = {"صد": 100, "یکصد": 100, "دویست": 200, "سیصد": 300, "چهارصد": 400, "پانصد": 500, "ششصد": 600, "هفتصد": 700, "هشتصد": 800, "نهصد": 900}


def to_persian_digits(text: str) -> str:
    """Persian digits for display, except inside Latin tokens such as a SALE20 code."""
    text = re.sub(r"(?<![A-Za-z0-9])\d+(?![A-Za-z0-9])", lambda m: m.group(0).translate(_TO_PERSIAN_DIGITS), text)
    return re.sub(r"(?<=[۰-۹])%", "٪", text)


def _can_extend(total: int | None, value: int) -> bool:
    """Whether a number word continues the number so far: 100 + 20, 20 + 5, but not 5 + 5."""
    if total is None:
        return True
    if total % 100 == 0:
        return value < 100
    return total % 10 == 0 and total % 100 >= 20 and value < 10


def _words_to_digits(words: list[str], language: str) -> list[str]:
    """Collapse runs of number words into one digit token ("twenty five" -> "25")."""
    conjunction = "و" if language == "fa" else "and"
    values = {**_FA_UNITS, **_FA_TENS, **_FA_HUNDREDS} if language == "fa" else {**_EN_UNITS, **_EN_TENS}
    out: list[str] = []
    total: int | None = None
    pending_and = False

    def flush() -> None:
        nonlocal total, pending_and
        if total is not None:
            out.append(str(total))
        if pending_and:
            out.append(conjunction)
        total, pending_and = None, False

    for word in words:
        value = values.get(word)
        if value is not None and _can_extend(total, value):
            total, pending_and = (total or 0) + value, False
            continue
        if language == "en" and word == "hundred" and total is not None and 0 < total < 10:
            total *= 100
            continue
        if word == conjunction and total is not None and not pending_and:
            pending_and = True
            continue
        flush()
        if value is not None:
            total = value
            continue
        out.append(word)
    flush()
    return out


def normalize(text: str, language: str) -> str:
    """A comparison form: lower case, unified letters and digits, no punctuation."""
    text = unicodedata.normalize("NFKC", text).translate(_ARABIC_VARIANTS).translate(_PERSIAN_DIGITS).lower()
    text = _DIACRITICS.sub("", text).replace("‌", "")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 1,000 -> 1000
    text = re.sub(r"[%٪]", " درصد " if language == "fa" else " percent ", text)
    text = "".join(ch if unicodedata.category(ch)[0] in "LN" else " " for ch in text)
    return " ".join(_words_to_digits(text.split(), language))


def cer(reference: str, hypothesis: str, language: str, *, free_ends: bool = False) -> float:
    """Character error rate of hypothesis against reference, ignoring spaces.

    free_ends lets the hypothesis carry extra material before and after the reference at no
    cost: a song's ad-libs or an instrumental "yeah" around the lyrics are not errors.
    """
    ref = normalize(reference, language).replace(" ", "")
    hyp = normalize(hypothesis, language).replace(" ", "")
    if not ref:
        return 0.0 if not hyp else 1.0
    previous = [0] * (len(hyp) + 1) if free_ends else list(range(len(hyp) + 1))
    for i, rc in enumerate(ref, 1):
        current = [i] + [0] * len(hyp)
        for j, hc in enumerate(hyp, 1):
            current[j] = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (rc != hc))
        previous = current
    distance = min(previous) if free_ends else previous[-1]
    return round(min(1.0, distance / len(ref)), 4)


def language_ratio(text: str, language: str) -> float:
    """Share of letters written in the expected script (Persian or Latin)."""
    persian = len(_PERSIAN_LETTER.findall(text))
    latin = len(_LATIN_LETTER.findall(text))
    if persian + latin == 0:
        return 0.0
    return round((persian if language == "fa" else latin) / (persian + latin), 3)


def quote_script(text: str) -> str | None:
    """The language a quoted span is written in: "fa", "en", or None when it has no letters.

    A quote of digits or a bare "%" belongs to no script, so it can be read aloud as it is in
    either language.
    """
    persian = len(_PERSIAN_LETTER.findall(text))
    latin = len(_LATIN_LETTER.findall(text))
    if persian == latin == 0:
        return None
    return "fa" if persian >= latin else "en"


def numbers_in(text: str) -> Counter:
    """The numbers in a text, normalised (Persian digits, 1,000 == 1000, ۲۰٪ == 20%)."""
    plain = unicodedata.normalize("NFKC", text).translate(_ARABIC_VARIANTS).translate(_PERSIAN_DIGITS)
    plain = re.sub(r"(?<=\d),(?=\d{3}\b)", "", plain)
    return Counter(m.group(0).rstrip(".,") for m in _NUMBER.finditer(plain))


def quote_normalize(text: str) -> str:
    """Ignore only punctuation, whitespace and ZWNJ; do not paraphrase or fold letters."""
    return "".join(c for c in text if not c.isspace() and c != "\u200c"
                   and not unicodedata.category(c).startswith("P"))


def quote_check(plan, *, burned_caption_text: str = "") -> Check:
    """Require the original quote in speech and in visible scene text or rendered captions.

    Caption text must come from the actual track selected for burning, not a request
    setting or the intended script. Download-only and translated tracks do not count.
    """
    quotes = plan.protected_quotes
    spoken = quote_normalize(plan.narration.text if plan.narration else "")
    screen = quote_normalize(" ".join(s.text for s in plan.scenes))
    captions = quote_normalize(burned_caption_text)
    missing_spoken = [q for q in quotes if quote_normalize(q) not in spoken]
    missing_screen = [q for q in quotes if quote_normalize(q) not in screen and quote_normalize(q) not in captions]
    missing = [q for q in quotes if q in missing_spoken or q in missing_screen]
    extra = bool(plan.quote_only and len(quotes) == 1 and spoken != quote_normalize(quotes[0]))
    details = []
    if missing_spoken:
        details.append(f"{len(missing_spoken)} quote(s) missing from narration")
    if missing_screen:
        details.append(f"{len(missing_screen)} quote(s) missing from scene text and burned-in subtitles")
    if extra:
        details.append("narration differs from the exact quote-only script")
    return Check("quote_verbatim", not missing and not extra, len(missing) + int(extra and not missing),
                 "exact quote only" if plan.quote_only else "0 missing quotes", "; ".join(details))


def word_count(text: str) -> int:
    return len(text.split())


@dataclass
class Check:
    name: str
    passed: bool
    value: Any = None
    limit: str = ""
    detail: str = ""
    soft: bool = False

    @property
    def warning(self) -> bool:
        return self.soft and not self.passed

    def as_dict(self) -> dict:
        row = {"name": self.name, "passed": self.passed, "value": self.value, "limit": self.limit}
        if self.detail:
            row["detail"] = self.detail[:200]
        if self.warning:
            row["warning"] = True
        return row


@dataclass
class QualityReport:
    sections: dict[str, dict] = field(default_factory=dict)

    def record(self, section: str, checks: list[Check], *, attempt: int = 1, note: str = "") -> bool:
        """Store a section's checks; it passes when every check passes or is only a warning."""
        passed = all(c.passed or c.soft for c in checks)
        entry = {"passed": passed, "attempts": attempt, "checks": [c.as_dict() for c in checks]}
        if note:
            entry["note"] = note
        self.sections[section] = entry
        return passed

    def skip(self, section: str, reason: str) -> None:
        self.sections[section] = {"passed": True, "skipped": True, "note": reason, "attempts": 0, "checks": []}

    def supersede(self, section: str, note: str) -> None:
        """Keep a rejected attempt in the report without letting it fail the job (song -> speech)."""
        if section in self.sections:
            self.sections[section].update(gating=False, note=note)

    @property
    def passed(self) -> bool:
        return all(s["passed"] for s in self.sections.values() if s.get("gating", True))

    def as_dict(self) -> dict:
        return {"passed": self.passed, "sections": self.sections}


class QualityError(Exception):
    """A quality gate failed after its one repair. The message is for logs only."""
