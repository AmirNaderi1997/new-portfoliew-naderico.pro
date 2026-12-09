"""Subtitles for motion videos: timing, cue layout, SRT/VTT files and the burned-in layer.

Timing. The Whisper route returns text only (no segments or word timestamps), so cues take
the voice's own timing: every script line is a separate clip placed on its scene, and its cue
spans the clip. The scene sync gate (below) holds both to the scene windows. A sung TTS take
is one piece, so its lines are estimated from their share of the characters and snapped to
silencedetect pauses; a song over music follows the scene windows.

Text. The transcript of the generated audio is the subtitle text. It is mapped back onto the
script lines with a word alignment, so the cue boundaries follow the script.

Burned-in subtitles are not drawn by ffmpeg: they are a timed caption layer inside the
HyperFrames composition, so Persian is shaped and laid out right to left by Chrome with the
shipped Vazirmatn font, inside the safe area, and the result passes the same sanitizer and
browser layout check as the rest of the video.
"""
from __future__ import annotations

import difflib
import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser

from .motion_models import FormatSpec
from .motion_quality import Check, normalize, to_persian_digits

MAX_LINE_CHARS = 42
MAX_LINES = 2
MIN_CUE_S = 1.0
SNAP_WINDOW_S = 0.7
CAPTION_FONT_PX = 40


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str

    @property
    def lines(self) -> list[str]:
        return wrap(self.text)


# --- layout -------------------------------------------------------------------------------


def wrap(text: str, width: int = MAX_LINE_CHARS) -> list[str]:
    """Greedy word wrap. A single word longer than the width stays on its own line."""
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def balanced_lines(text: str, width: int = MAX_LINE_CHARS) -> list[str]:
    """Two lines of similar length read better than a full line over a short one."""
    lines = wrap(text, width)
    if len(lines) != 2:
        return lines
    words = text.split()
    best = lines
    for cut in range(1, len(words)):
        a, b = " ".join(words[:cut]), " ".join(words[cut:])
        if len(a) <= width and len(b) <= width and abs(len(a) - len(b)) < abs(len(best[0]) - len(best[1])):
            best = [a, b]
    return best


def split_text(text: str) -> list[str]:
    """Split text into pieces that each fit in one cue (two lines of 42 characters)."""
    pieces: list[str] = []
    lines = wrap(text)
    for i in range(0, len(lines), MAX_LINES):
        pieces.append(" ".join(lines[i:i + MAX_LINES]))
    return pieces or [text]


def build_cues(timed_lines: list[tuple[float, float, str]], duration: float) -> list[Cue]:
    """Turn timed script lines into readable cues: split long lines, merge too-short cues."""
    cues: list[Cue] = []
    for start, end, text in timed_lines:
        text = " ".join(text.split())
        if not text:
            continue
        pieces = split_text(text)
        total = sum(len(p) for p in pieces)
        t = start
        for piece in pieces:
            share = (end - start) * len(piece) / total
            cues.append(Cue(round(t, 3), round(t + share, 3), piece))
            t += share
    return enforce_timing(cues, duration)


def enforce_timing(cues: list[Cue], duration: float) -> list[Cue]:
    """No overlaps, nothing past the end, every cue on screen for at least MIN_CUE_S."""
    fixed: list[Cue] = []
    for cue in sorted(cues, key=lambda c: c.start):
        start = max(cue.start, fixed[-1].end if fixed else 0.0)
        end = min(max(cue.end, start + MIN_CUE_S), duration)
        if fixed and end - start < MIN_CUE_S:
            # Too short even after extending: merge it into the previous cue if it still fits.
            merged = f"{fixed[-1].text} {cue.text}"
            if len(wrap(merged)) <= MAX_LINES:
                fixed[-1] = Cue(fixed[-1].start, max(end, fixed[-1].end), merged)
                continue
            start = max(fixed[-1].start + MIN_CUE_S, end - MIN_CUE_S)
            fixed[-1] = Cue(fixed[-1].start, start, fixed[-1].text)
        fixed.append(Cue(round(start, 3), round(end, 3), cue.text))
    # Close tiny gaps so a line does not blink off and back on.
    out = []
    for i, cue in enumerate(fixed):
        end = cue.end
        if i + 1 < len(fixed) and 0 < fixed[i + 1].start - end < 0.25:
            end = fixed[i + 1].start
        out.append(Cue(cue.start, round(end, 3), cue.text))
    return out


# --- timing -------------------------------------------------------------------------------


def place_lines(
    lines: list[str], *, speech_start: float, speech_end: float, pauses: list[tuple[float, float]], language: str = "en",
) -> list[tuple[float, float]]:
    """Estimate each line's (start, end) inside the spoken span and snap boundaries to pauses."""
    weights = [max(1, len(normalize(line, language).replace(" ", ""))) for line in lines]
    total = sum(weights)
    span = max(0.1, speech_end - speech_start)
    inner = [(a, b) for a, b in pauses if speech_start < a and b < speech_end]
    boundaries = [speech_start]
    acc = 0
    for w in weights[:-1]:
        acc += w
        guess = speech_start + span * acc / total
        near = [(abs((a + b) / 2 - guess), a, b) for a, b in inner if abs((a + b) / 2 - guess) <= SNAP_WINDOW_S]
        if near:
            _, a, b = min(near)
            guess = (a + b) / 2
        boundaries.append(max(guess, boundaries[-1] + 0.2))
    boundaries.append(speech_end)
    return [(round(boundaries[i], 3), round(boundaries[i + 1], 3)) for i in range(len(lines))]


# --- scene timing ---------------------------------------------------------------------------
#
# A voiced line belongs to a scene: it may start at most SYNC_EARLY_S before that scene appears
# and must end before the next scene starts plus SYNC_LATE_S. The windows come from the
# composition itself (the timed children of the root), because that is what is on screen; the
# storyboard's scene list is only a fallback.

SYNC_EARLY_S = 0.2
SYNC_LATE_S = 0.3
MIN_SPEECH_COVERAGE = 0.6
SCENE_LEAD_S = 0.15  # the scene's entrance starts first, the voice follows a beat later
LINE_GAP_S = 0.2  # between two lines voiced in the same scene
SCENE_END_MARGIN_S = 0.05

_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _SceneScan(HTMLParser):
    """Timed direct children of the data-composition-id root: [(start, duration), ...]."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.root_depth: int | None = None
        self.stage_depth: int | None = None
        self.done = False
        self.scenes: list[tuple[float, float]] = []

    def handle_starttag(self, tag, attrs) -> None:
        values = {k.lower(): (v or "") for k, v in attrs}
        if self.root_depth is None and "data-composition-id" in values:
            self.root_depth = self.depth
        elif values.get("id") == "mv-scene-stage" and self.root_depth is not None and self.depth == self.root_depth + 1:
            self.stage_depth = self.depth
        elif (not self.done and self.root_depth is not None and self.depth == (self.stage_depth if self.stage_depth is not None else self.root_depth) + 1 and "data-start" in values
              and "mv-cap" not in values.get("class", "").split()):  # burned-in captions are not scenes
            try:
                start, length = float(values["data-start"]), float(values.get("data-duration", ""))
            except ValueError:
                start, length = -1.0, -1.0
            if start >= 0 and length > 0:
                self.scenes.append((start, length))
        if tag.lower() not in _VOID:
            self.depth += 1

    def handle_startendtag(self, tag, attrs) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in _VOID:
            self.depth -= 1

    def handle_endtag(self, tag) -> None:
        if tag.lower() in _VOID:
            return
        self.depth -= 1
        if self.stage_depth is not None and self.depth <= self.stage_depth:
            self.stage_depth = None
        if self.root_depth is not None and self.depth <= self.root_depth:
            self.done = True


def scene_windows(scenes: list[tuple[float, float]], duration: float) -> list[tuple[float, float]]:
    """(start, duration) scenes -> on-screen windows (start, the next scene's start or the end)."""
    starts = sorted({round(s, 3) for s, d in scenes if 0 <= s < duration and d > 0})
    return [(start, starts[i + 1] if i + 1 < len(starts) else float(duration)) for i, start in enumerate(starts)]


def composition_scenes(composition: str, duration: float) -> list[tuple[float, float]]:
    """The scene windows the composition really shows, or [] when it has none."""
    scan = _SceneScan()
    try:
        scan.feed(composition)
        scan.close()
    except Exception:  # noqa: BLE001 - a composition we cannot read has no usable timing
        return []
    return scene_windows(scan.scenes, duration)


def assign_scenes(planned: list[tuple[float, float]], windows: list[tuple[float, float]]) -> list[int]:
    """The scene each script line is voiced in: one line per scene when the counts match,
    otherwise the scene under the line's planned midpoint (never going backwards)."""
    if len(planned) == len(windows):
        return list(range(len(planned)))
    out: list[int] = []
    last = 0
    for start, end in planned:
        middle = (start + end) / 2
        last = max(last, max((i for i, (a, _) in enumerate(windows) if a <= middle + 1e-6), default=0))
        out.append(last)
    return out


def scene_limits(scene: int, windows: list[tuple[float, float]], duration: float, *, lead_in: float, tail: float) -> tuple[float, float]:
    """When the voice may start in this scene, and when it should be done."""
    begin, end = windows[scene]
    limit = duration - tail if scene == len(windows) - 1 else end - SCENE_END_MARGIN_S
    return max(begin + SCENE_LEAD_S, lead_in), limit


def place_in_scenes(
    lengths: list[float], scenes: list[int], windows: list[tuple[float, float]], duration: float, *,
    max_tempo: float, lead_in: float = 0.3, tail: float = 0.5,
) -> tuple[list[tuple[float, float]], list[float], dict[int, float]]:
    """Start each scene's lines on that scene, back to back, speeding a crowded scene up by at
    most `max_tempo`. Returns the (start, end) of every line, its tempo, and per scene the
    speed-up it would have needed (above `max_tempo` means it does not fit)."""
    spans: list[tuple[float, float]] = [(0.0, 0.0)] * len(lengths)
    tempos = [1.0] * len(lengths)
    needed: dict[int, float] = {}
    for scene in sorted(set(scenes)):
        members = [i for i, s in enumerate(scenes) if s == scene]
        at, limit = scene_limits(scene, windows, duration, lead_in=lead_in, tail=tail)
        room = max(0.1, limit - at - LINE_GAP_S * (len(members) - 1))
        needed[scene] = round(max(1.0, sum(lengths[i] for i in members) / room), 4)
        tempo = min(needed[scene], max_tempo)
        for i in members:
            spans[i] = (round(at, 3), round(at + lengths[i] / tempo, 3))
            tempos[i] = tempo
            at += lengths[i] / tempo + LINE_GAP_S
    return spans, tempos, needed


def continuous_spans(lengths: list[float], *, lead_in: float = 0.3, gap: float = 0.25) -> list[tuple[float, float]]:
    """Fallback without scene timing: the lines one after another from the lead-in."""
    spans, at = [], lead_in
    for length in lengths:
        spans.append((round(at, 3), round(at + length, 3)))
        at += length + gap
    return spans


@dataclass(frozen=True)
class Sync:
    early_s: float  # worst start before its scene (negative: every line starts inside it)
    late_s: float  # worst end after the next scene starts (negative: every line ends in time)

    @property
    def passed(self) -> bool:
        return self.early_s <= SYNC_EARLY_S + 1e-6 and self.late_s <= SYNC_LATE_S + 1e-6

    def checks(self, label: str) -> list[Check]:
        return [
            Check(f"{label}_early_s", self.early_s <= SYNC_EARLY_S + 1e-6, self.early_s, f"<= {SYNC_EARLY_S}",
                  "worst start before its scene appears"),
            Check(f"{label}_late_s", self.late_s <= SYNC_LATE_S + 1e-6, self.late_s, f"<= {SYNC_LATE_S}",
                  "worst end after the next scene starts"),
        ]


def sync_of(spans: list[tuple[float, float]], windows: list[tuple[float, float]]) -> Sync:
    """How far each span strays from its own scene window (the lists are matched one to one)."""
    early = max((begin - start for (start, _), (begin, _) in zip(spans, windows)), default=-1.0)
    late = max((stop - end for (_, stop), (_, end) in zip(spans, windows)), default=-1.0)
    return Sync(round(early, 2), round(late, 2))


def coverage_of(spans: list[tuple[float, float]], duration: float) -> float:
    """Share of the video with voice."""
    return round(sum(max(0.0, b - a) for a, b in spans) / duration, 3) if duration else 0.0


def cue_scene_windows(cues: list[Cue], spans: list[tuple[float, float]], windows: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The scene window of each cue: the window of the voiced line it overlaps most."""
    out = []
    for cue in cues:
        overlap = [max(0.0, min(cue.end, b) - max(cue.start, a)) for a, b in spans]
        if max(overlap, default=0.0) > 0:
            index = overlap.index(max(overlap))
        else:
            middle = (cue.start + cue.end) / 2
            index = min(range(len(spans)), key=lambda i: abs((spans[i][0] + spans[i][1]) / 2 - middle))
        out.append(windows[index])
    return out


def cue_sync(cues: list[Cue], spans: list[tuple[float, float]], windows: list[tuple[float, float]]) -> Sync:
    if not cues or not spans:
        return Sync(-1.0, -1.0)
    return sync_of([(c.start, c.end) for c in cues], cue_scene_windows(cues, spans, windows))


def speech_span(pauses: list[tuple[float, float]], length: float) -> tuple[float, float]:
    """First and last moment with sound in a take of `length` seconds."""
    start, end = 0.0, length
    for a, b in pauses:
        if a <= 0.01:
            start = max(start, b)
        if b >= length - 0.01:
            end = min(end, a)
    return (start, end) if end > start else (0.0, length)


def mid_silences(pauses: list[tuple[float, float]], length: float) -> list[float]:
    """Lengths of the pauses between the first and the last sound."""
    start, end = speech_span(pauses, length)
    return [round(b - a, 3) for a, b in pauses if a > start and b < end]


# --- transcript -> lines ------------------------------------------------------------------


SAME_WORD_RATIO = 0.6


def align_transcript(lines: list[str], transcript: str, language: str) -> list[str]:
    """Split the transcript into the script's lines (same count), following a word alignment.

    The words are the ones Whisper heard. Where a heard word is the script's word (equal once
    normalised, or a near miss such as شلوقی for شلوغی), the script's spelling is shown, so a
    transcription slip never reaches the screen while a genuinely different word still does.
    """
    script_words: list[tuple[int, str]] = [(i, w) for i, line in enumerate(lines) for w in line.split()]
    heard = transcript.split()
    if not script_words or not heard:
        return list(lines)
    a = [normalize(w, language) for _, w in script_words]
    b = [normalize(w, language) for w in heard]
    owner = [-1] * len(heard)
    shown = list(heard)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for k in range(j2 - j1):
                line, word = script_words[i1 + k]
                owner[j1 + k] = line
                if tag == "equal" or difflib.SequenceMatcher(a=a[i1 + k], b=b[j1 + k]).ratio() >= SAME_WORD_RATIO:
                    shown[j1 + k] = word
        elif tag == "replace" and difflib.SequenceMatcher(a="".join(a[i1:i2]), b="".join(b[j1:j2])).ratio() >= SAME_WORD_RATIO:
            # Same words split differently (شلوغی‌ها heard as "شلوقی ها"): show the script's words,
            # spread over the heard slots in order.
            for j in range(j1, j2):
                shown[j] = ""
            for k in range(i1, i2):
                j = j1 + (k - i1) * (j2 - j1) // (i2 - i1)
                line, word = script_words[k]
                shown[j] = f"{shown[j]} {word}".strip()
                if owner[j] == -1:
                    owner[j] = line
    # Unmatched transcript words belong to the line of the nearest matched word before them.
    last = 0
    for j in range(len(owner)):
        if owner[j] == -1:
            owner[j] = last
        last = owner[j]
    out = []
    for i in range(len(lines)):
        words = [shown[j] for j in range(len(heard)) if owner[j] == i and shown[j]]
        # An omitted line must stay empty so the voice gate can verify its clip.
        out.append(" ".join(words))
    return out


def caption_fidelity_problems(lines: list[str], transcript: str, language: str) -> list[str]:
    """Find lines where captions would differ from the approved spoken script.

    CER is averaged over the whole take, so one changed content word can pass it. A
    near miss corrected by align_transcript is safe; an unresolved substitution is
    not. The public voice gate reports only line numbers; local sample diagnostics
    can record word differences for review.
    """
    return caption_line_problems(lines, align_transcript(lines, transcript, language), language)


def caption_line_problems(lines: list[str], captions: list[str], language: str) -> list[str]:
    """Check already aligned caption lines without aligning them a second time."""
    return [f"line {i}" for i, (script, caption) in enumerate(zip(lines, captions), 1)
            if normalize(script, language) != normalize(caption, language)]


def caption_difference_details(lines: list[str], captions: list[str], language: str) -> list[str]:
    """Give a short word diff so a failed voice gate can be diagnosed later."""
    details = []
    for i, (script, caption) in enumerate(zip(lines, captions), 1):
        expected, heard = normalize(script, language).split(), normalize(caption, language).split()
        changes = []
        for tag, a0, a1, b0, b1 in difflib.SequenceMatcher(a=expected, b=heard, autojunk=False).get_opcodes():
            if tag != "equal":
                changes.append(f"{' '.join(expected[a0:a1]) or '∅'}→{' '.join(heard[b0:b1]) or '∅'}")
        if changes:
            details.append(f"line {i}: {', '.join(changes[:2])}")
    return details


def display_text(text: str, language: str) -> str:
    text = " ".join(text.split())
    return to_persian_digits(text) if language == "fa" else text


# --- files --------------------------------------------------------------------------------


def _stamp(seconds: float, sep: str) -> str:
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_srt(cues: list[Cue]) -> str:
    blocks = [f"{i}\n{_stamp(c.start, ',')} --> {_stamp(c.end, ',')}\n" + "\n".join(balanced_lines(c.text))
              for i, c in enumerate(cues, 1)]
    return "\n\n".join(blocks) + "\n"


def to_vtt(cues: list[Cue]) -> str:
    blocks = [f"{_stamp(c.start, '.')} --> {_stamp(c.end, '.')}\n" + "\n".join(balanced_lines(c.text)) for c in cues]
    return "WEBVTT\n\n" + "\n\n".join(blocks) + "\n"


_SRT_BLOCK = re.compile(r"^\d+\n(\d\d:\d\d:\d\d,\d{3}) --> (\d\d:\d\d:\d\d,\d{3})\n(.+)$", re.DOTALL)


def parse_srt(text: str) -> list[Cue]:
    """Read our own SRT back (used by tests and the e2e report)."""
    def seconds(stamp: str) -> float:
        h, m, rest = stamp.split(":")
        s, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000

    cues = []
    for block in text.strip().split("\n\n"):
        match = _SRT_BLOCK.match(block.strip())
        if match is None:
            raise ValueError("malformed SRT block")
        cues.append(Cue(seconds(match.group(1)), seconds(match.group(2)), " ".join(match.group(3).split("\n"))))
    return cues


# --- the gate -----------------------------------------------------------------------------


def check_cues(cues: list[Cue], duration: float, label: str) -> list[Check]:
    longest = max((len(line) for cue in cues for line in balanced_lines(cue.text)), default=0)
    most_lines = max((len(balanced_lines(cue.text)) for cue in cues), default=0)
    shortest = min((cue.end - cue.start for cue in cues), default=0.0)
    overlaps = sum(1 for a, b in zip(cues, cues[1:]) if b.start < a.end - 1e-6)
    outside = sum(1 for c in cues if c.start < 0 or c.end > duration + 1e-6 or c.end <= c.start)
    return [
        Check(f"{label}_cues", bool(cues), len(cues), ">= 1"),
        Check(f"{label}_line_chars", longest <= MAX_LINE_CHARS, longest, f"<= {MAX_LINE_CHARS}"),
        Check(f"{label}_lines_per_cue", most_lines <= MAX_LINES, most_lines, f"<= {MAX_LINES}"),
        Check(f"{label}_min_on_screen_s", shortest >= MIN_CUE_S - 1e-6, round(shortest, 2), f">= {MIN_CUE_S}"),
        Check(f"{label}_overlaps", overlaps == 0, overlaps, "0"),
        Check(f"{label}_within_video", outside == 0, outside, "0"),
    ]


# --- burned-in caption layer --------------------------------------------------------------


CAPTION_MARGIN_PX = 24
CAPTION_GAP_PX = 10
CAPTION_HOLD_S = 1.2  # longest pause a burned-in line is held across
_PADDING_PX = 20


def _slot_height(language: str, font_px: int) -> int:
    """Room for two caption lines of this language (Persian needs taller lines)."""
    line_height = 1.5 if language == "fa" else 1.32
    return int(round(MAX_LINES * font_px * line_height + _PADDING_PX))


def _fonts(count: int, font_px: int = CAPTION_FONT_PX) -> list[int]:
    return [font_px] + [font_px - 6] * (count - 1)


def caption_band(languages: list[str]) -> int:
    """Pixels at the bottom of the safe box the burned-in subtitles need."""
    if not languages:
        return 0
    slots = [_slot_height(lang, font) for lang, font in zip(languages, _fonts(len(languages)))]
    return CAPTION_MARGIN_PX + sum(slots) + CAPTION_GAP_PX * (len(slots) - 1) + 16


def caption_layer(tracks: list[tuple[str, list[Cue]]], spec: FormatSpec, *, font_px: int = CAPTION_FONT_PX) -> tuple[str, str]:
    """CSS and the timed caption clips for the composition root.

    `tracks` is [(language, cues), ...] in display order (top first). Each track sits in its
    own fixed slot above the bottom safe margin and is timed independently, so a translated
    line that needed two cues never pushes the other language around.
    """
    if not tracks:
        return "", ""
    fonts = _fonts(len(tracks), font_px)
    css = [
        f".mv-cap{{position:absolute;left:{spec.safe_side}px;right:{spec.safe_side}px;z-index:60;display:flex;"
        "flex-direction:column;justify-content:flex-end;align-items:center;pointer-events:none}",
        ".mv-cap p{margin:0;max-width:100%;padding:10px 22px;border-radius:14px;background:rgba(8,8,12,0.74);"
        "color:#f7f4ee;font-family:'Inter','Vazirmatn',sans-serif;font-weight:600;line-height:1.32;"
        "text-align:center;white-space:pre-line;overflow-wrap:anywhere}",
        ".mv-cap p[lang='fa']{font-family:'Vazirmatn',sans-serif;line-height:1.5}",
    ]
    clips = []
    bottom = spec.safe_bottom + CAPTION_MARGIN_PX
    # Lay the slots out bottom-up: the last track sits lowest.
    positions: list[tuple[int, int]] = []
    for (language, _), font in reversed(list(zip(tracks, fonts))):
        height = _slot_height(language, font)
        positions.append((bottom, height))
        bottom += height + CAPTION_GAP_PX
    positions.reverse()
    for n, ((language, cues), font, (slot_bottom, height)) in enumerate(zip(tracks, fonts, positions)):
        css.append(f".mv-cap-t{n}{{bottom:{slot_bottom}px;height:{height}px}}.mv-cap-t{n} p{{font-size:{font}px}}")
        direction = "rtl" if language == "fa" else "ltr"
        for i, cue in enumerate(cues):
            text = "\n".join(balanced_lines(display_text(cue.text, language)))
            # Across a scene cut the voice pauses for under a second; keep the line up until the
            # next one so the subtitle band never blinks empty between two spoken lines.
            end = cue.end
            if i + 1 < len(cues) and 0 < cues[i + 1].start - end <= CAPTION_HOLD_S:
                end = cues[i + 1].start
            clips.append(
                f"<div class='clip mv-cap mv-cap-t{n}' id='mv-cap-{n}-{i + 1}' data-start='{cue.start:.3f}' "
                f"data-duration='{max(0.04, end - cue.start):.3f}'>"
                f"<p lang='{language}' dir='{direction}'>{html.escape(text, quote=True)}</p></div>"
            )
    return "".join(css), "\n".join(clips)


_ROOT_OPEN = re.compile(r"<([a-zA-Z][\w-]*)\b[^>]*\bdata-composition-id\s*=[^>]*>", re.DOTALL)


def inject_captions(composition: str, css: str, clips: str) -> str:
    """Add the caption clips as the root's last children and their CSS to the head."""
    if not clips:
        return composition
    match = _ROOT_OPEN.search(composition)
    if match is None:
        raise ValueError("composition root not found")
    # Find the root's matching close tag by counting same-name tags after it.
    tag = match.group(1).lower()
    depth, pos = 1, match.end()
    pattern = re.compile(rf"<(/?){tag}\b[^>]*?(/?)>", re.IGNORECASE)
    for m in pattern.finditer(composition, pos):
        if m.group(1):
            depth -= 1
        elif not m.group(2):
            depth += 1
        if depth == 0:
            composition = composition[: m.start()] + clips + "\n" + composition[m.start():]
            break
    else:
        raise ValueError("composition root is not closed")
    head_end = composition.lower().find("</head>")
    if head_end == -1:
        raise ValueError("composition has no </head>")
    return composition[:head_end] + f"<style id='mv-captions'>{css}</style>" + composition[head_end:]


def reserve_caption_space(composition: str, spec: FormatSpec, languages: list[str]) -> str:
    """Fit the existing scene safe area above captions without changing its timeline.

    A separate wrapper preserves every scene's own GSAP transforms. Captions are
    added outside this wrapper afterwards, so their size and positions stay fixed.
    The normal layout gate still rejects collisions within the scene itself.
    """
    band = caption_band(languages)
    if not band:
        return composition
    if 'id="mv-scene-stage"' in composition:
        raise ValueError("caption space already reserved")
    match = _ROOT_OPEN.search(composition)
    if match is None:
        raise ValueError("composition root not found")
    tag = match.group(1).lower()
    depth = 1
    end = None
    for token in re.finditer(rf"<(/?){tag}\b[^>]*?(/?)>", composition[match.end():], re.IGNORECASE):
        if token.group(1):
            depth -= 1
        elif not token.group(2):
            depth += 1
        if depth == 0:
            end = match.end() + token.start()
            break
    if end is None:
        raise ValueError("composition root is not closed")
    safe_height = spec.height - spec.safe_top - spec.safe_bottom
    scale = (safe_height - band) / safe_height
    if scale <= 0:
        raise ValueError("caption band exceeds the safe area")
    offset = spec.safe_top * (1 - scale)
    wrapper = (f'<div id="mv-scene-stage" style="position:absolute;inset:0;'
               f'transform-origin:50% 0;transform:translateY({offset:.6f}px) scale({scale:.9f})">')
    return (composition[:match.end()] + wrapper + composition[match.end():end]
            + '</div>' + composition[end:])
