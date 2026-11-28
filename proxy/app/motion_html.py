"""Jarvis Opus writes only the animation HTML from a fixed Sarovi storyboard."""
from __future__ import annotations
import json
import logging
import re
from .jarvis import TextClient
from .motion_models import MotionPlan, FormatSpec
from .motion_sanitize import sanitize_composition, UnsafeComposition
from .upstream import UpstreamError

log = logging.getLogger("art-proxy.motion")

HTML_PROMPT = """Write the final HTML/CSS/GSAP animation for the supplied validated storyboard.
Return ONLY a complete self-contained HTML document, without Markdown or JSON.
The storyboard, narration, protected quotations, facts, scene count and scene timings are fixed.
Create connected motion with visible consequences and purposeful transitions, not static slides.
Use a root div data-composition-id='main', data-width, data-height and data-duration matching
its format. Every scene is a direct child section with class='clip scene', id='s1', 's2', etc.,
and its exact data-start/data-duration from the storyboard. Each scene must contain a .canvas
child styled position:absolute;inset:0;overflow:hidden so full-frame transition clipping works.
Do not add scene-overlap transitions;
the server injects those. Never target a .clip scene element (#s1, #s2, etc.) with
GSAP opacity, autoAlpha, visibility, display or transforms. Animate inner artwork only;
HyperFrames owns scene visibility and the server owns .canvas handoffs.
Never combine a CSS transform with GSAP x/y/scale/rotation on the same element.
Use layout top/left for positioning and GSAP set/fromTo for all animated transforms.
Never tween left, top, right, bottom, width, height, margin, padding or font-size: they snap
to whole pixels and stutter. Move things with x, y, xPercent, yPercent, scale and rotation.
Use local gsap.min.js and fonts.css if needed; no external resources,
network, media elements, event handlers, timers, wall-clock APIs, modules or dynamic imports.
Create gsap.timeline({paused:true}) and assign it to window.__timelines['main'].
Use only Inter, Space Grotesk, Bebas Neue, Playfair Display and Vazirmatn fonts.
Keep all meaningful text inside the supplied safe box. Reserve the caption band exclusively
for subtitles that the server adds later. Never add your own burned-in subtitle layer.
Give every text block its own zone: no artwork (shapes, SVG, images, rules, connector lines)
may sit under or over text unless the text is on a solid plate that wholly contains it. Keep
text at least 96px from the left and right edges. Keep every illustrated subject wholly inside
the frame while it is on screen; only entrances and exits may cross the edge. Settle each scene
on a complete, uncropped composition before its handoff.
Preserve Persian text as whole shaped words, dir='rtl', with Vazirmatn; never split letters.
Use the reference HTML for timing and safety, but author the final animation for this brief.
Do not change any narration or translate, shorten, duplicate or paraphrase protected quotes.
"""


# Composer families whose own page passed independent visual review (quality/motion/). Opus
# rewrites of those pages scored 7.6, 7.6 and 5.9 on 2026-10-27, so they ship as composed.
REVIEWED_FAMILIES = ("workflow-film", "produce-film")
_ROOT_CLASS = re.compile(r"<[^>]*\bdata-composition-id=['\"]main['\"][^>]*>", re.IGNORECASE)
_CLASS = re.compile(r"\bclass=(['\"])(.*?)\1", re.IGNORECASE | re.DOTALL)


def reviewed_family(html: str | None) -> str:
    """The reviewed composer family of a composed page, or "" when Opus should author it."""
    root = _ROOT_CLASS.search(html or "")
    match = _CLASS.search(root.group(0)) if root else None
    classes = match.group(2).split() if match else []
    return next((family for family in REVIEWED_FAMILIES if family in classes), "")


_DOCUMENT_START = re.compile(r"<!doctype\s+html|<html\b", re.IGNORECASE)
_FENCE = re.compile(r"```(?:html)?[ \t]*\n(.*?)\n?```", re.IGNORECASE | re.DOTALL)


def extract_document(text: str) -> str:
    """The HTML document in a writer's answer, without a Markdown fence or a sentence around it."""
    text = text.strip()
    fenced = _FENCE.search(text)
    if fenced and _DOCUMENT_START.search(fenced.group(1)):
        text = fenced.group(1).strip()
    start = _DOCUMENT_START.search(text)
    if start and start.start():
        text = text[start.start():]
    end = text.lower().rfind('</html>')
    return text[:end + len('</html>')] if end >= 0 else text


def normalize_handoffs(plan: MotionPlan) -> MotionPlan:
    """Resolve server-owned recipe errors before freezing the HTML writer's input.

    HTML repairs cannot edit scene metadata. Preserve valid choices, timing and
    narration; replace only unsupported recipes or a third repeated handoff.
    """
    from .motion_transitions import RECIPES
    scenes = []
    handoffs: list[str] = []
    for index, scene in enumerate(plan.scenes):
        recipe = scene.transition
        if index and (recipe not in RECIPES or
                      len(handoffs) >= 2 and handoffs[-2:] == [recipe, recipe]):
            recipe = 'panel-wipe' if not handoffs or handoffs[-1] != 'panel-wipe' else 'push-left'
        scenes.append(scene if recipe == scene.transition else scene.model_copy(update={'transition': recipe}))
        if index:
            handoffs.append(recipe)
    return plan.model_copy(update={'scenes': scenes})


async def author_html(clients: list[TextClient], plan: MotionPlan, spec: FormatSpec,
                      duration: int, max_tokens: int, problems: list[str] | None = None) -> MotionPlan:
    if len(clients) != 1 or getattr(clients[0], 'provider', '') != 'jarvis' or clients[0].model != 'CLAUDE_OPUS_5_5':
        raise UpstreamError('Opus 5.5 HTML writer is not configured')
    plan = normalize_handoffs(plan)
    from .motion_subtitles import caption_band
    band = caption_band(plan.audio.burn_languages) if plan.audio else 0
    request = {
        'storyboard': plan.model_dump(exclude={'html', 'critique'}),
        'protected_quotes': plan.protected_quotes,
        'quote_only': plan.quote_only,
        'format': {'width': spec.width, 'height': spec.height, 'duration': duration,
                   'safe_left': spec.safe_side, 'safe_right': spec.width - spec.safe_side,
                   'safe_top': spec.safe_top, 'content_bottom': spec.height - spec.safe_bottom - band},
        'reference_html': plan.html,
        'repairs': problems or [],
    }
    system = HTML_PROMPT
    if plan.shots:
        system += ("\nAI FOOTAGE: the only permitted media exception is exactly one "
                   "<video id='bgvideo' class='background-video' src='footage.mp4' muted playsinline "
                   f"data-start='0' data-duration='{duration}' data-track-index='0'></video> "
                   "as the first root layer, full frame, object-fit:cover. Keep it visible throughout. "
                   "Use only light plates behind short text; no opaque background shapes, "
                   "background image, or invented illustrated world. Never call play(), change src, "
                   "or animate this video; HyperFrames seeks it. All other safety rules still apply.")
    for attempt in range(2):
        text = await clients[0].generate(system=system, user=json.dumps(request, ensure_ascii=False),
                                         max_tokens=max_tokens)
        document = extract_document(text)
        try:
            document = sanitize_composition(document, spec, duration)
            if plan.shots and not re.search(r"<video\b[^>]*\bid=['\"]bgvideo['\"]", document, re.IGNORECASE):
                raise UnsafeComposition("footage composition needs its background video")
            break
        except UnsafeComposition as exc:
            # The reason is our own bounded validation message, never the model's output.
            log.warning("motion Opus HTML failed validation (attempt %d, %d chars, document=%s): %s",
                        attempt + 1, len(text), bool(_DOCUMENT_START.search(text)), str(exc)[:300])
            if attempt:
                raise UpstreamError('Opus HTML failed validation') from exc
            # One answer that is prose, or a fragment, should not cost the visitor the video.
            request['repairs'] = [*request['repairs'], f"Your previous answer was rejected: {str(exc)[:300]}"]
    # Transition injection creates a .canvas when the author omitted one. Absolutely
    # positioned scene children otherwise leave that wrapper at zero height, making
    # reveal/zoom clip paths hide the incoming scene. Keep its frame deterministic.
    document = re.sub(r"<style\b[^>]*\bid=['\"]mv-html-frame['\"][^>]*>.*?</style>",
                      "", document, flags=re.IGNORECASE | re.DOTALL)
    frame_css = "<style id='mv-html-frame'>.clip.scene>.canvas{position:absolute;inset:0;overflow:hidden}</style>"
    document = re.sub(r"</head>", lambda _: frame_css + "</head>", document, count=1, flags=re.IGNORECASE)
    return plan.model_copy(update={'html': document})
