"""Deterministic transition injection: overlap windows and GSAP handoff recipes.

Runs after the director returns and after sanitizing. Legacy full-document compositions
get overlapping clip windows and matching GSAP handoffs from fixed recipes. Locally
composed storyboards keep one continuous world and own their copy handoffs. Audio and
subtitle scene windows stay on the original boundaries so voice sync is unchanged.
"""
from __future__ import annotations

import logging
import re
from html.parser import HTMLParser
from typing import TYPE_CHECKING

from .motion_dynamic import continuous_handoff_tweens

if TYPE_CHECKING:
    from .motion_models import FormatSpec, MotionPlan

log = logging.getLogger("art-proxy.motion")

# How long a handoff runs. The outgoing clip stays on screen for exactly that long, so the
# whole move is seen; at 0.45 s the samples read as quick switches in three-frame reviews.
HANDOFF_S = 0.6
OVERLAP_S = HANDOFF_S
# Model exit tweens this close before a non-cut boundary are dropped: the transition is the exit.
EXIT_WINDOW_S = 1.5
# Model entrances this soon after a non-cut boundary start early enough to finish
# when the incoming clip becomes visible.
ENTRANCE_WINDOW_S = 0.8

# ---------------------------------------------------------------------------
# Recipe library — keyed by Scene.transition
# ---------------------------------------------------------------------------

# Outgoing canvases move, scale, blur or clip but never fade: HyperFrames lints a full-frame
# canvas that is faded to 0 as an overlay that "starts visible", and the incoming scene paints
# on top of it anyway. Outgoing tweens are tl.to so each canvas has a single fromTo baseline.
# Geometric recipes show the incoming canvas at full strength when the handoff starts;
# a fade on top of the geometry reads as ghosted type. Blur-swap alone crossfades.
_EASE_IN = "power3.in"
_EASE_OUT = "power3.out"
_EASE_INOUT = "power3.inOut"


def _wipe_clip_paths(rtl: bool) -> tuple[str, str]:
    """Keep the animated inset percentage on the same edge for both keyframes."""
    if rtl:
        return "inset(0 0 0 100%)", "inset(0 0 0 0%)"
    return "inset(0 100% 0 0)", "inset(0 0% 0 0)"


def _recipe_cut(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    return []


def _recipe_panel_wipe(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    clipped, revealed = _wipe_clip_paths(rtl)
    return [
        f"tl.set('{in_id} .canvas',{{opacity:1}},{t:.4f});",
        f"tl.fromTo('{in_id} .canvas',{{clipPath:'{clipped}'}},{{clipPath:'{revealed}',duration:{HANDOFF_S},ease:'{_EASE_OUT}'}},{t:.4f});",
    ]


def _recipe_push_left(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    out_x, in_x = (-100, 100) if not rtl else (100, -100)
    return [
        f"tl.to('{out_id} .canvas',{{xPercent:{out_x},duration:{HANDOFF_S},ease:'{_EASE_INOUT}'}},{t:.4f});",
        f"tl.set('{in_id} .canvas',{{opacity:1}},{t:.4f});",
        f"tl.fromTo('{in_id} .canvas',{{xPercent:{in_x}}},{{xPercent:0,duration:{HANDOFF_S},ease:'{_EASE_INOUT}'}},{t:.4f});",
    ]


def _recipe_push_right(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    out_x, in_x = (100, -100) if not rtl else (-100, 100)
    return [
        f"tl.to('{out_id} .canvas',{{xPercent:{out_x},duration:{HANDOFF_S},ease:'{_EASE_INOUT}'}},{t:.4f});",
        f"tl.set('{in_id} .canvas',{{opacity:1}},{t:.4f});",
        f"tl.fromTo('{in_id} .canvas',{{xPercent:{in_x}}},{{xPercent:0,duration:{HANDOFF_S},ease:'{_EASE_INOUT}'}},{t:.4f});",
    ]


def _recipe_iris(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    return [
        f"tl.set('{in_id} .canvas',{{opacity:1}},{t:.4f});",
        f"tl.fromTo('{in_id} .canvas',{{clipPath:'circle(0% at 50% 50%)'}},{{clipPath:'circle(75% at 50% 50%)',duration:{HANDOFF_S},ease:'power2.inOut'}},{t:.4f});",
    ]


def _recipe_zoom_through(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    clipped, revealed = _wipe_clip_paths(rtl)
    return [
        f"tl.to('{out_id} .canvas',{{scale:1.12,duration:{HANDOFF_S},ease:'{_EASE_INOUT}'}},{t:.4f});",
        f"tl.set('{in_id} .canvas',{{opacity:1}},{t:.4f});",
        f"tl.fromTo('{in_id} .canvas',{{scale:0.86,clipPath:'{clipped}'}},{{scale:1,clipPath:'{revealed}',duration:{HANDOFF_S},ease:'{_EASE_OUT}'}},{t:.4f});",
    ]


def _recipe_blur_swap(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    return [
        f"tl.to('{out_id} .canvas',{{filter:'blur(12px)',duration:{HANDOFF_S},ease:'{_EASE_IN}'}},{t:.4f});",
        f"tl.fromTo('{in_id} .canvas',{{filter:'blur(12px)',opacity:0}},{{filter:'blur(0px)',opacity:1,duration:{HANDOFF_S},ease:'{_EASE_OUT}'}},{t:.4f});",
    ]


def _recipe_flash(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    layer_id = f"#transition-flash-{out_id.lstrip('#').replace(' ', '-')}"
    clipped, revealed = _wipe_clip_paths(rtl)
    # xPercent is relative to the 5%-wide stripe, so 2000 traverses the frame.
    start, end = (0, 2000) if not rtl else (2000, 0)
    return [
        f"tl.set('{in_id} .canvas',{{opacity:1}},{t:.4f});",
        f"tl.fromTo('{in_id} .canvas',{{clipPath:'{clipped}'}},{{clipPath:'{revealed}',duration:{HANDOFF_S},ease:'{_EASE_OUT}'}},{t:.4f});",
        f"tl.fromTo('{layer_id}',{{xPercent:{start},opacity:0.8}},{{xPercent:{end},opacity:0,duration:{HANDOFF_S},ease:'{_EASE_OUT}'}},{t:.4f});",
    ]


def _recipe_split_slide(out_id: str, in_id: str, t: float, rtl: bool) -> list[str]:
    left_x, right_x = (-100, 100) if not rtl else (100, -100)
    return [
        f"tl.to('{out_id} .canvas',{{clipPath:'inset(0 50% 0 50%)',duration:{HANDOFF_S},ease:'{_EASE_IN}'}},{t:.4f});",
        f"tl.set('{in_id} .canvas',{{opacity:1}},{t:.4f});",
        f"tl.fromTo('{in_id} .canvas',{{xPercent:{right_x}}},{{xPercent:0,duration:{HANDOFF_S},ease:'{_EASE_OUT}'}},{t:.4f});",
    ]


RECIPES: dict[str, object] = {
    "cut": _recipe_cut,
    "panel-wipe": _recipe_panel_wipe,
    "push-left": _recipe_push_left,
    "push-right": _recipe_push_right,
    "iris": _recipe_iris,
    "zoom-through": _recipe_zoom_through,
    "blur-swap": _recipe_blur_swap,
    "colour-flash": _recipe_flash,
    "flash": _recipe_flash,
    "split-slide": _recipe_split_slide,
}


# ---------------------------------------------------------------------------
# HTML parser — extract clips by document order and locate structure
# ---------------------------------------------------------------------------

_VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "source", "track", "wbr",
})


class _CompositionParser(HTMLParser):
    """Parse a composition to find clips, root element, and script."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.root_depth: int | None = None
        self.root_end: int | None = None
        self.clips: list[dict] = []  # [{id, start, duration, tag_start, tag_end, has_canvas}]
        self._current_clip_depth: int | None = None
        self._current_clip_idx: int | None = None
        self._found_canvas_in_clip = False
        self.rtl = False
        self.script_ranges: list[tuple[int, int]] = []
        self._in_script = False
        self._script_start = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k.lower(): (v or "") for k, v in attrs}
        pos = self.getpos()

        if tag.lower() == "html":
            self.rtl = values.get("dir", "").lower() == "rtl"

        if self.root_depth is None and "data-composition-id" in values:
            self.root_depth = self.depth

        elif (self.root_depth is not None and self.depth == self.root_depth + 1
              and "data-start" in values and "data-duration" in values
              and "clip" in values.get("class", "").split()):
            try:
                start = float(values["data-start"])
                dur = float(values["data-duration"])
            except ValueError:
                start, dur = -1.0, -1.0
            if start >= 0 and dur > 0:
                clip_id = values.get("id", "")
                self.clips.append({
                    "id": clip_id,
                    "start": start,
                    "duration": dur,
                    "has_canvas": False,
                })
                self._current_clip_depth = self.depth
                self._current_clip_idx = len(self.clips) - 1
                self._found_canvas_in_clip = False

        if (self._current_clip_idx is not None and self.depth == self._current_clip_depth + 1
                and "canvas" in values.get("class", "").split()):
            self.clips[self._current_clip_idx]["has_canvas"] = True

        if tag.lower() == "script":
            self._in_script = True
            self._script_start = self.getpos()

        if tag.lower() not in _VOID_TAGS:
            self.depth += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in _VOID_TAGS:
            self.depth -= 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in _VOID_TAGS:
            return
        self.depth -= 1
        if self._current_clip_depth is not None and self.depth < self._current_clip_depth:
            self._current_clip_depth = None
            self._current_clip_idx = None
        if self.root_depth is not None and self.depth == self.root_depth:
            self.root_end = self.getpos()


def _parse_composition(html: str) -> _CompositionParser:
    parser = _CompositionParser()
    parser.feed(html)
    parser.close()
    return parser


# Regex patterns that accept both single and double quotes for attribute values
_Q = r"""['\"]"""  # matches either quote
_ATTR_RE = r"""({q})([^'"]*)\1""".format(q=_Q)


def _re_attr(name: str) -> str:
    """Pattern matching name='value' or name=\"value\", capturing the value."""
    return rf"""\b{name}=['"](.*?)['"]"""


_SCRIPT_RE = re.compile(r"(<script\b[^>]*>)(.*?)(</script\s*>)", re.IGNORECASE | re.DOTALL)
_TIMELINE_RE = re.compile(r"window\.__timelines\[(['\"])main\1\]\s*=\s*tl\s*;")

# Any timeline tween with a literal target selector.
_ANY_TWEEN_RE = re.compile(
    r"""\btl\.(?:to|from|fromTo|set)\s*\(\s*(['"])(?P<target>[^'"]+)\1.*?\)\s*;""",
    re.DOTALL,
)
_ID_ATTR_RE = re.compile(r"""\bid=['"]([^'"]+)['"]""")


def _element_owners(html: str, scene_ids: list[str]) -> dict[str, str]:
    """Map every element id (and each scene id itself) to the scene section that holds it."""
    owners: dict[str, str] = {}
    for sid in scene_ids:
        if not sid:
            continue
        m = re.search(
            rf"""<section\b[^>]*\bid=['"]{re.escape(sid)}['"][^>]*>(.*?)</section>""", html, re.DOTALL
        )
        owners[sid] = sid
        if m:
            for eid in _ID_ATTR_RE.findall(m.group(1)):
                owners.setdefault(eid, sid)
    return owners


def _set_tween_position(full_match: str, position: float) -> str:
    """Replace a tween call's literal timeline position."""
    return re.sub(r"(,\s*)(\d+(?:\.\d+)?)(\s*\)\s*;?\s*)$", rf"\g<1>{position:.4f}\g<3>", full_match)


def _tween_position(full_match: str) -> float | None:
    """Extract the GSAP timeline position (last numeric argument) from a tween call."""
    m = re.search(r",\s*(\d+(?:\.\d+)?)\s*\)?\s*;?\s*$", full_match)
    return float(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# Core: inject_transitions
# ---------------------------------------------------------------------------


def inject_transitions(plan: "MotionPlan", duration: float) -> "MotionPlan":
    """Rewrite the plan's HTML with deterministic overlaps and handoff tweens.

    - Maps scenes to clips by document order, not by assuming sN ids.
    - Extends each outgoing clip's data-duration for an OVERLAP_S overlap (clamped at D).
    - Normalises model-made overlaps to exactly OVERLAP_S.
    - Wraps clip content in a .canvas div if missing.
    - Injects GSAP handoff tweens from the recipe library.
    - Strips model-written canvas tweens and nearby element exits on transitioned scenes.
    - Adds transition-flash layers inside the root [data-composition-id] element.
    - Stores pre-injection scene windows on the plan for voice/subtitle timing.
    - Narration/subtitle scene windows stay on original boundaries.
    """
    scenes = plan.scenes
    if len(scenes) < 2:
        return plan
    html = plan.html

    # Parse the composition to find clips by document order
    parsed = _parse_composition(html)
    clips = parsed.clips  # in document order

    if len(clips) < 2:
        return plan

    rtl = parsed.rtl

    # Map scenes to clips by document order (not by sN id assumption)
    n = min(len(scenes), len(clips))

    # Store pre-injection scene windows for audio timing
    pre_injection_windows = [(clips[i]["start"], clips[i]["duration"]) for i in range(n)]

    # The locally composed storyboard has one world that persists through every
    # beat. Full-frame slide recipes clip its foreground words into fragments and
    # create empty gaps, so the composer owns copy handoffs while its camera and
    # objects keep moving. Add small world-object handoffs at the original
    # boundaries; legacy full-document plans retain the recipe library.
    if "data-continuous-world='1'" in html or 'data-continuous-world="1"' in html:
        # The assembly pieces themselves carry its transitions. A second focus
        # ring or occluder adds unrelated motion and can cross the real join.
        if "data-native-handoffs='1'" in html:
            result = plan.model_copy(update={"html": html})
            object.__setattr__(result, "_pre_injection_windows", pre_injection_windows)
            return result
        marker = "/* motion-dynamic-handoffs */"
        if marker not in html:
            handoffs = continuous_handoff_tweens(plan.concept, scenes[:n])
            if handoffs:
                target = "window.__timelines['main']=tl;"
                if html.count(target) != 1:
                    raise ValueError("continuous composition is missing its main timeline")
                html = html.replace(target, marker + "".join(handoffs) + target, 1)
        result = plan.model_copy(update={"html": html})
        object.__setattr__(result, "_pre_injection_windows", pre_injection_windows)
        return result

    # 1) Detect and normalise model-made overlaps, compute new clip windows
    boundaries: list[float] = []
    new_windows: list[tuple[str, float, float]] = []  # (clip_id, start, duration)

    for i in range(n):
        clip = clips[i]
        scene = scenes[i]
        clip_id = clip["id"]
        start = clip["start"]
        dur = clip["duration"]

        if i > 0:
            prev_id, prev_start, prev_dur = new_windows[i - 1]
            prev_end = prev_start + prev_dur

            # The boundary is where the incoming scene starts
            boundary = start

            # Detect model-made overlap: if this clip starts before the previous ends
            model_overlap = max(0.0, prev_end - start)
            if model_overlap > 0:
                # Normalise: remove the model's overlap from the previous clip
                corrected_prev_dur = prev_dur - model_overlap
                new_windows[i - 1] = (prev_id, prev_start, corrected_prev_dur)
                boundary = prev_start + corrected_prev_dur

            boundaries.append(boundary)

            # Hard cuts do not have an overlapping handoff. Extending them makes
            # two complete scenes visible together and triggers content_overlap.
            if scene.transition in RECIPES and scene.transition != "cut":
                prev_id2, prev_start2, prev_dur2 = new_windows[i - 1]
                extended = prev_dur2 + OVERLAP_S
                if prev_start2 + extended > duration:
                    extended = duration - prev_start2
                new_windows[i - 1] = (prev_id2, prev_start2, extended)

        new_windows.append((clip_id, start, dur))

    # Don't clamp the last clip: the root's data-duration governs the video length,
    # and HyperFrames hides clips outside their window. Clamping would create a
    # mismatch with the plan's scene durations that the lint check flags.

    # 2) Update data-start and data-duration in HTML using quote-agnostic regexes
    for clip_id, start, dur in new_windows:
        if not clip_id:
            continue
        # Match id with either quote style
        html = re.sub(
            rf"""(<section\b[^>]*\bid=['"]{re.escape(clip_id)}['"][^>]*)\bdata-start=['"][^'"]*['"]""",
            rf'\1data-start="{start:g}"',
            html,
        )
        html = re.sub(
            rf"""(<section\b[^>]*\bid=['"]{re.escape(clip_id)}['"][^>]*)\bdata-duration=['"][^'"]*['"]""",
            rf'\1data-duration="{dur:g}"',
            html,
        )

    # 3) Wrap content in .canvas if missing; add opacity:0 to non-first scene canvases
    for i in range(n):
        clip = clips[i]
        clip_id = clip["id"]
        if not clip_id:
            continue

        if not clip["has_canvas"]:
            # Wrap content in a .canvas div
            section_re = re.compile(
                rf"""(<section\b[^>]*\bid=['"]{re.escape(clip_id)}['"][^>]*>)(.*?)(</section>)""",
                re.DOTALL,
            )
            m = section_re.search(html)
            if m:
                log.warning("Scene %s has no .canvas child — wrapping content", clip_id)
                inner = m.group(2)
                wrapped = f'<div class="canvas">{inner}</div>'
                html = html[:m.start(2)] + wrapped + html[m.end(2):]

        if i > 0 and i < len(scenes) and scenes[i].transition in RECIPES and scenes[i].transition != "cut":
            # The incoming canvas starts hidden; its recipe reveals it at the boundary.
            canvas_re = re.compile(
                rf"""<section\b[^>]*\bid=['"]{re.escape(clip_id)}['"][^>]*>\s*(<div\b[^>]*\bclass=['"][^'"]*\bcanvas\b[^'"]*['"][^>]*>)""",
                re.DOTALL,
            )
            m = canvas_re.search(html)
            if m:
                html = html[:m.start(1)] + _hide_tag(m.group(1)) + html[m.end(1):]
            else:
                log.warning("Scene %s: could not locate .canvas to set opacity:0", clip_id)

    # 4) Build transition tweens and flash layers
    flash_layers: list[str] = []
    transition_tweens: list[str] = []
    for i in range(1, n):
        scene = scenes[i]
        out_id = f"#{clips[i - 1]['id']}"
        in_id = f"#{clips[i]['id']}"
        boundary = boundaries[i - 1]
        recipe_fn = RECIPES.get(scene.transition, _recipe_cut)
        tweens = recipe_fn(out_id, in_id, boundary, rtl)
        if not tweens and scene.transition != "cut":
            log.warning("Scene %s: recipe %r produced no tweens", clips[i]["id"], scene.transition)
        transition_tweens.extend(tweens)

        if scene.transition in ("colour-flash", "flash"):
            layer_id = f"transition-flash-{out_id.lstrip('#')}"
            flash_layers.append(
                f'<div id="{layer_id}" style="position:absolute;top:0;bottom:0;left:0;width:5%;background:var(--accent,#fff);opacity:0;pointer-events:none;z-index:9999"></div>'
            )

    # 5) Fit the model's own tweens around the handoffs. The code owns every scene canvas,
    #    so model canvas tweens go. Near a non-cut boundary the transition is the exit, so
    #    the outgoing scene's exit tweens go; the incoming scene's entrances are pulled
    #    towards the boundary so the transition reveals content, not an empty background.
    owners = _element_owners(html, [clip["id"] for clip in clips[:n]])
    handoffs = {}  # scene id -> (boundary where it leaves, boundary where it enters)
    for i in range(1, n):
        if scenes[i].transition in RECIPES and scenes[i].transition != "cut":
            out_sid, in_sid = clips[i - 1]["id"], clips[i]["id"]
            handoffs.setdefault(out_sid, [None, None])[0] = boundaries[i - 1]
            handoffs.setdefault(in_sid, [None, None])[1] = boundaries[i - 1]

    def _fit_model_tweens(script: str) -> str:
        def fit(m: re.Match) -> str:
            full, target = m.group(), m.group("target").strip()
            if re.search(r"(?:^|\s)\.canvas\b", target):
                return ""
            element = target.split()[0].lstrip("#")
            # An id the HTML does not show still names its scene by the sN- convention.
            named = re.match(r"(s\d+)(?:-|$)", element)
            owner = owners.get(element) or (named.group(1) if named else None)
            leaves, enters = handoffs.get(owner, (None, None))
            t = _tween_position(full)
            if t is None:
                return full
            if leaves is not None and leaves - EXIT_WINDOW_S <= t <= leaves + OVERLAP_S and _is_exit_tween(full):
                return ""
            if enters is not None and enters < t <= enters + ENTRANCE_WINDOW_S:
                # Finish opacity entrances before the incoming clip becomes visible.
                # Otherwise its headline is still translucent in the first handoff frames.
                duration_m = re.search(r"\bduration\s*:\s*(\d+(?:\.\d+)?)", full)
                duration = float(duration_m.group(1)) if duration_m else 0.4
                pulled = max(0.0, enters - duration) if _is_opacity_entrance(full) else enters
                return _set_tween_position(full, pulled)
            return full

        return _ANY_TWEEN_RE.sub(fit, script)

    # 6) Inject tweens into the script
    def _rewrite_script(match: re.Match) -> str:
        open_tag, body, close_tag = match.group(1), match.group(2), match.group(3)
        body = _fit_model_tweens(body)
        timeline_m = _TIMELINE_RE.search(body)
        if not timeline_m:
            return match.group()
        insert_point = timeline_m.start()
        injected = "\n".join(transition_tweens)
        new_body = body[:insert_point] + injected + "\n" + body[insert_point:]
        return open_tag + new_body + close_tag

    html = _SCRIPT_RE.sub(_rewrite_script, html, count=1)

    # 7) Insert flash layers inside the root [data-composition-id] element
    if flash_layers:
        root_re = re.compile(
            r"""(<div\b[^>]*\bdata-composition-id=['"][^'"]*['"][^>]*>)""",
            re.IGNORECASE,
        )
        root_m = root_re.search(html)
        if root_m:
            insert_at = root_m.end()
            html = html[:insert_at] + "\n" + "\n".join(flash_layers) + html[insert_at:]

    result = plan.model_copy(update={"html": html})
    # Store pre-injection windows for audio/subtitle timing
    object.__setattr__(result, "_pre_injection_windows", pre_injection_windows)
    return result


def _hide_tag(tag: str) -> str:
    """Return an opening tag with opacity:0 first in its style, whatever quotes it uses."""
    m = re.search(r"""\bstyle=(['"])(.*?)\1""", tag, re.DOTALL)
    if not m:
        return tag[:-1].rstrip("/ ") + ' style="opacity:0">'
    quote, style = m.group(1), m.group(2)
    return f"{tag[:m.start()]}style={quote}opacity:0;{style}{quote}{tag[m.end():]}"


def _is_exit_tween(tween_str: str) -> bool:
    """Heuristic: does this tween animate toward invisible/offscreen?"""
    # A from tween describes the starting appearance. For fromTo, inspect only
    # the destination object: its starting opacity may be zero on an entrance.
    if re.search(r"\btl\.from\s*\(", tween_str):
        return False
    if re.search(r"\btl\.fromTo\s*\(", tween_str):
        destination = re.search(r"\}\s*,\s*\{([^}]*)\}", tween_str)
        tween_str = destination.group(1) if destination else ""
    exit_patterns = [
        "opacity:0", "opacity: 0",
        "xPercent:-100", "xPercent:100", "xPercent: -100", "xPercent: 100",
        "yPercent:-100", "yPercent:100",
        "scale:0", "scale:1.4",
        "blur(",
    ]
    return any(p in tween_str for p in exit_patterns)


def _is_opacity_entrance(tween_str: str) -> bool:
    return bool(re.search(r"\btl\.from(?:To)?\s*\(", tween_str) and
                re.search(r"\bopacity\s*:\s*0(?:\D|$)", tween_str))


def pre_injection_windows(plan: "MotionPlan") -> list[tuple[float, float]] | None:
    """Retrieve the pre-injection scene windows stored on the plan, if available."""
    return getattr(plan, "_pre_injection_windows", None)
