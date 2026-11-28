"""Bounded visual-style vocabulary and recent-result diversification.

The language models choose from this vocabulary; the local composer remains the only code
that turns those choices into HTML and motion.  Auto style may rotate a direction away from
recent successful jobs, but explicit style requests remain stable.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .motion_models import CreativeConcept


MECHANISMS = (
    "spatial_journey", "object_transformation", "assembly",
    "editorial_choreography", "data_causality", "product_interaction",
)
SURFACES = ("warm_light", "clean_dark", "light_grid", "dark_grid")
TOPOLOGIES = ("path", "orbit", "wall", "diagonal", "split_field", "layered_depth")
GRAPHIC_LANGUAGES = (
    "solid_geometric", "cut_paper", "outlined_technical", "editorial", "dimensional",
)
CAMERA_GRAMMARS = (
    "follow", "reveal", "pullback", "macro_push", "lateral_track", "locked_action",
)
TRANSITION_GRAMMARS = (
    "camera_bridge", "object_morph", "match_move", "occlusion", "spatial_handoff",
)
ENERGIES = ("low", "medium", "high")
RHYTHMS = ("steady", "building", "syncopated")
DEPTHS = ("flat", "layered", "deep")
ACCENT_EFFECTS = ("auto", "trace", "pulse", "slice", "assemble", "focus_shift")
TRANSITION_STRENGTHS = ("subtle", "balanced", "bold")

DEFAULT_EFFECTS = {
    "spatial_journey": "trace", "object_transformation": "pulse", "assembly": "assemble",
    "editorial_choreography": "slice", "data_causality": "trace", "product_interaction": "focus_shift",
}

FINGERPRINT_FIELDS = (
    "mechanism", "surface", "spatial_topology", "graphic_language",
    "camera_grammar", "transition_grammar", "visual_mode", "energy", "rhythm",
    "depth", "accent_effect", "transition_strength",
)

_CATEGORY_MECHANISMS = {
    "educational": ("spatial_journey", "object_transformation", "assembly", "data_causality"),
    "product_promo": ("object_transformation", "assembly", "editorial_choreography"),
    "quote": ("editorial_choreography", "object_transformation"),
    "event": ("spatial_journey", "assembly", "editorial_choreography"),
    "data": ("data_causality", "spatial_journey", "assembly"),
    "brand": ("editorial_choreography", "object_transformation", "assembly"),
    "typography": ("editorial_choreography", "object_transformation"),
    "general": ("spatial_journey", "object_transformation", "assembly", "editorial_choreography"),
}


def style_fingerprint(concept: "CreativeConcept") -> dict[str, str]:
    fingerprint = {field: str(getattr(concept, field)) for field in FINGERPRINT_FIELDS}
    if fingerprint["accent_effect"] == "auto":
        fingerprint["accent_effect"] = DEFAULT_EFFECTS.get(concept.mechanism, "trace")
    return fingerprint


def fingerprint_json(concept: "CreativeConcept") -> str:
    return json.dumps(style_fingerprint(concept), sort_keys=True, separators=(",", ":"))


def similarity(left: dict[str, str], right: dict[str, str]) -> float:
    return sum(left.get(field) == right.get(field) for field in FINGERPRINT_FIELDS) / len(FINGERPRINT_FIELDS)


def _brief_mechanism(prompt: str) -> str | None:
    """Keep an explicit physical action from being traded for novelty.

    This is deliberately narrow: broad topics still use the model's mechanism.
    Only a brief that names both separate parts and their assembly is locked.
    """
    words = prompt.casefold()
    if re.search(r"\b(?:tasks?|workflow)\b|وظایف|گردش.?کار", words) and re.search(
        r"\b(?:plan|organiz\w*|connect\w*|unif\w*)\b|برنامه|وصل|یکپارچه", words
    ):
        return "assembly"
    parts = re.search(r"\b(?:parts?|pieces?|modules?|fragments?|components?|shapes?)\b", words)
    assembly = re.search(r"\b(?:assembl(?:e|es|ed|ing|y)|converg(?:e|es|ed|ing)|join(?:s|ed|ing)?|come together)\b", words)
    if parts and assembly:
        return "assembly"
    if any(part in words for part in ("قطعه", "تکه", "ماژول", "اجزا")) and any(
        action in words for action in ("مونتاژ", "سرهم", "کنار هم", "به هم وصل", "ترکیب")
    ):
        return "assembly"
    return None


def diversify_direction(
    direction: dict, *, category: str, prompt: str, recent: list[dict[str, str]], explicit_style: bool,
) -> dict:
    """Choose a compatible, underused mechanism for Auto without adding a provider call.

    Product interaction is intentionally unavailable to the automatic abstract compositor:
    it requires a separately verified authentic product surface.
    """
    result = dict(direction)
    if explicit_style:
        return result
    required = _brief_mechanism(prompt)
    if required and result.get("mechanism") != required:
        result["mechanism"] = required
        result["accent_effect"] = DEFAULT_EFFECTS[required]
    if not recent:
        return result
    allowed = (required,) if required else _CATEGORY_MECHANISMS.get(category, _CATEGORY_MECHANISMS["general"])
    counts = Counter(item.get("mechanism") for item in recent)
    lowest = min(counts.get(mechanism, 0) for mechanism in allowed)
    candidates = [mechanism for mechanism in allowed if counts.get(mechanism, 0) == lowest]
    seed = int(hashlib.sha256(f"{category}\0{prompt}".encode()).hexdigest()[:8], 16)
    current = result.get("mechanism")
    if current in candidates and all(
        similarity({**result, "mechanism": current}, item) < 7 / len(FINGERPRINT_FIELDS)
        for item in recent[:8]
    ):
        return result
    result["mechanism"] = candidates[seed % len(candidates)]
    # Rotate topology and camera independently when a recent film is still too similar.
    result["spatial_topology"] = TOPOLOGIES[(seed // 7) % len(TOPOLOGIES)]
    result["camera_grammar"] = CAMERA_GRAMMARS[(seed // 13) % len(CAMERA_GRAMMARS)]
    result["transition_grammar"] = TRANSITION_GRAMMARS[(seed // 19) % len(TRANSITION_GRAMMARS)]
    result["rhythm"] = RHYTHMS[(seed // 23) % len(RHYTHMS)]
    result["depth"] = DEPTHS[(seed // 29) % len(DEPTHS)]
    result["accent_effect"] = DEFAULT_EFFECTS[result["mechanism"]]
    result["transition_strength"] = TRANSITION_STRENGTHS[(seed // 31) % len(TRANSITION_STRENGTHS)]
    return result
