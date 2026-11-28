"""Director mode: ask the text model for art parameters and validate the answer.

The model is asked for one JSON object. We tolerate code fences and surrounding prose,
then require the object to pass ArtParams. Anything else is a DirectorError.
"""
from __future__ import annotations

import json

from pydantic import ValidationError

from .schemas import ArtParams

SYSTEM_PROMPT = """You are an art director designing generative art for a flow-field particle engine on a dark canvas.

Given a user's description, respond with ONE JSON object. No markdown fences, no commentary, no explanation — just the JSON.

Schema (all keys required, exact names, exact types):
{
  "title_en": string (1-60 chars) — a short, evocative English title capturing the artwork's mood,
  "title_fa": string (1-60 chars) — the same title naturally written in Persian (not transliterated),
  "palette": array of 3-6 hex colors like "#1a2b3c" — a harmonious palette that evokes the scene. Vary hue, saturation and lightness for depth. Avoid all-similar or clashing colors,
  "background": one hex color — dark colors (#000000 to #2a2a2a range) work best on the canvas,
  "noise_scale": number 0.001-0.01 — controls flow-field scale. Lower (0.001-0.003) = broad sweeping currents, higher (0.006-0.01) = tight intricate swirls,
  "particle_count": integer 100-5000 — more particles = denser texture. Use 200-800 for sparse/minimal scenes, 1500-4000 for dense/energetic ones,
  "speed": number 0.5-5.0 — particle velocity. Calm scenes: 0.5-1.5. Dynamic scenes: 2.5-5.0,
  "stroke": "dot" or "line" — "dot" for pointillist/starfield looks, "line" for flowing trails,
  "flow": "swirl", "wind", "orbit", or "burst" — choose the composition from the description: swirl for turbulent knots, wind for directional storms or rain, orbit for calm circular motion, burst for explosions or radiating light,
  "shapes": array of 0-3 items from ["circle", "ring", "square"] — geometric accents placed on the canvas. Use [] for pure particle flow, add shapes for structure,
  "seed": integer 0-999999 — any value for reproducibility
}

Examples:

User: "sunset over Si-o-se-pol bridge"
{"title_en":"Amber Arches","title_fa":"طاق‌های کهربایی","palette":["#ff6b35","#f7c59f","#e8a87c","#d16b3e","#1a0a00"],"background":"#0d0500","noise_scale":0.004,"particle_count":2200,"speed":1.2,"stroke":"line","flow":"orbit","shapes":["ring"],"seed":330}

User: "neon Tehran rain at midnight"
{"title_en":"Neon Downpour","title_fa":"رگبار نئونی","palette":["#00f0ff","#ff00e4","#39ff14","#ffaa00"],"background":"#0a0014","noise_scale":0.007,"particle_count":3500,"speed":3.8,"stroke":"dot","flow":"wind","shapes":[],"seed":912}

User: "غروب روی سی‌وسه‌پل"
{"title_en":"Bridge of Light","title_fa":"پل نور","palette":["#e8651a","#ffb347","#ffe0b2","#c25b10","#3d1200"],"background":"#0f0600","noise_scale":0.003,"particle_count":1800,"speed":1.0,"stroke":"line","flow":"burst","shapes":["ring","circle"],"seed":613}

Choose the flow from the scene's motion, not from the examples above. Match the palette and energy to the description. Vary your choices between prompts — don't repeat the same flow, palette or settings by habit."""

_DECODER = json.JSONDecoder()


class DirectorError(Exception):
    """The model's output could not be turned into valid ArtParams."""


def build_user_input(prompt: str, lang: str) -> str:
    language = "Persian" if lang == "fa" else "English"
    return f"Describe the artwork (titles should feel natural in {language}):\n{prompt}"


def extract_json_object(text: str) -> dict:
    """Find the first JSON object in text, tolerating fences and surrounding prose."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    start = cleaned.find("{")
    if start == -1:
        raise DirectorError("no JSON object in model output")
    try:
        value, _ = _DECODER.raw_decode(cleaned, start)
    except json.JSONDecodeError as exc:
        raise DirectorError("model output is not valid JSON") from exc
    if not isinstance(value, dict):
        raise DirectorError("model output is not a JSON object")
    return value


def parse_art_params(text: str) -> ArtParams:
    data = extract_json_object(text)
    try:
        return ArtParams.model_validate(data)
    except ValidationError as exc:
        raise DirectorError("model output failed validation") from exc
