"""Build a deterministic, format-safe HyperFrames document from a storyboard."""
from __future__ import annotations

import html

from .motion_models import FormatSpec, MotionPlan


def _compose_exact_quote(plan: MotionPlan, spec: FormatSpec, duration: int, *, lang: str) -> str:
    """One approved typographic mechanism: whole words consolidate into exact copy.

    It is intentionally unavailable to multi-beat promos or quote plans with
    competing copy. Those continue through the ordinary compositor and its QA.
    """
    scene = plan.scenes[0]
    bg, fg, accent = plan.palette[:3]
    font = "Vazirmatn" if lang == "fa" else (plan.fonts[0] if plan.fonts else "Inter")
    words = scene.text.split()
    if not words or len(words) > 16:
        raise ValueError("exact quote preset needs one concise quote")
    size = min(int(spec.width * .19), int(spec.height * .115))
    if len(words) > 8:
        size = int(size * .76)
    word_html = " ".join(
        f"<span class='word word-{index}'>{html.escape(word)}</span>"
        for index, word in enumerate(words)
    )
    tweens = []
    # Let the reveal breathe across the film. A 10-second quote should not
    # become a still card after its first two seconds.
    spacing = min(2.0, max(.45, (duration * .68 - 1.1) / max(1, len(words) - 1)))
    for index in range(len(words)):
        start = .35 + index * spacing
        offset = (-1 if index % 2 else 1) * min(100, round(spec.width * .09))
        tweens.append(
            f"tl.fromTo('.word-{index}',{{x:{offset},y:{80 if index % 2 else -80},opacity:0,rotation:{-5 if index % 2 else 5}}},"
            f"{{x:0,y:0,opacity:1,rotation:0,duration:0.85,ease:'power3.out'}},{start:.3f});"
        )
    if len(words) > 1:
        sweep_at = min(duration - 1.4, .35 + (len(words) - 1) * spacing + .95)
        tweens.append(
            f"tl.fromTo('.rule',{{scaleX:0,transformOrigin:'right center'}},"
            f"{{scaleX:1,duration:0.75,ease:'power2.out'}},{sweep_at:.3f});"
        )
    direction = "rtl" if lang == "fa" else "ltr"
    # Select by meaning, not by a fixture's exact sentence. Whole shaped words
    # become the steps, then resolve into reading order without duplicate copy.
    stepping = (8 <= duration <= 15 and spec.height / spec.width >= 1.5
                and 2 <= len(words) <= 4 and all(len(word) <= 4 for word in words)
                and any(word.strip('.,!?،؟').casefold() in {"قدم", "گام", "step", "steps"}
                        for word in words))
    step_style = ""
    measure_script = ""
    if stepping:
        tweens = []
        size = int(size * .94)
        sign = 1 if lang == "fa" else -1
        rows = (len(words) + 1) // 2
        measure_script = (
            "const widths=Array.from(document.querySelectorAll('.word'),el=>el.getBoundingClientRect().width);"
            "const finalXs=[];"
            f"for(let i=0;i<widths.length;i+=2){{const gap={size * .28:.2f};"
            f"finalXs[i]=(i+1<widths.length?{sign}*(widths[i+1]+gap)/2:0);"
            f"if(i+1<widths.length)finalXs[i+1]={-sign}*(widths[i]+gap)/2;}}"
        )
        for index, word in enumerate(words):
            progress = index / (len(words) - 1)
            x = sign * spec.width * (.24 - .48 * progress)
            y = spec.height * (-.19 + .38 * progress)
            start = .12 + index * duration * .14
            entrance = (f"x:{x:.2f},y:{y + 85:.2f},opacity:0,scale:0.9"
                        if index else "x:0,y:0,opacity:1,scale:1.7")
            if index == 0:
                start = duration * .07
            tweens.append(
                f"tl.fromTo('.word-{index}',{{{entrance}}},"
                f"{{x:{x:.2f},y:{y:.2f},opacity:1,scale:1,duration:0.82,ease:'power3.out'}},{start:.3f});"
            )
            if index:
                # A landing affects the accumulated field, so the next word
                # visibly joins one structure rather than an isolated row.
                tweens.append(
                    f"tl.to('.quote',{{y:7,duration:0.12,ease:'power2.in'}},{start + .62:.3f});"
                    f"tl.to('.quote',{{y:0,duration:0.32,ease:'power2.out'}},{start + .74:.3f});"
                )
            final_y = (index // 2 - (rows - 1) / 2) * size * 1.35
            tweens.append(
                f"tl.to('.word-{index}',{{x:finalXs[{index}],duration:0.65,ease:'power3.inOut'}},{duration * .53:.3f});"
                f"tl.to('.word-{index}',{{y:{final_y:.2f},duration:0.85,ease:'power3.inOut'}},{duration * .60:.3f});"
            )
        accent_index = next(i for i, word in enumerate(words)
                            if word.strip('.,!?،؟').casefold() in {"قدم", "گام", "step", "steps"})
        step_style = f"""
.quote-wrap,.quote{{position:absolute;inset:0;max-width:none}}
.word{{position:absolute;left:50%;top:50%;margin:0;transform:translate(-50%,-50%);color:var(--fg)}}
.word:last-child{{color:var(--fg)}}
.word-{accent_index}{{color:var(--accent)}}
.rule{{display:none}}
"""
    style = f"""
:root{{--bg:{bg};--fg:{fg};--accent:{accent}}}
html,body{{margin:0;background:var(--bg);color:var(--fg);font-family:'{font}',sans-serif}}
#root{{position:relative;width:100%;height:100%;overflow:hidden;background:var(--bg)}}
.scene,.canvas{{position:absolute;inset:0}}
.safe{{position:absolute;left:{spec.safe_side}px;right:{spec.safe_side}px;top:{spec.safe_top}px;bottom:{spec.safe_bottom}px;display:flex;align-items:center;justify-content:center}}
.quote-wrap{{max-width:100%;text-align:center}}
.quote{{margin:0;max-width:100%;color:var(--fg);font:800 {size}px/1.23 '{font}',sans-serif;text-align:center;overflow-wrap:break-word}}
.word{{display:inline-block;white-space:nowrap;position:relative}}
.word:last-child{{color:var(--accent)}}
.rule{{width:25%;height:3px;margin:0.32em auto 0;background:var(--accent);border-radius:2px}}
{step_style}
"""
    return (
        f"<!doctype html><html lang='{lang}' dir='{direction}'><head><meta charset='UTF-8'>"
        f"<title>{html.escape(plan.title)}</title><style>{style}</style></head><body>"
        f"<div id='root' data-composition-id='main' data-start='0' data-width='{spec.width}' "
        f"data-height='{spec.height}' data-duration='{duration}'>"
        f"<section class='clip scene' id='s1' data-start='0' data-duration='{duration}'>"
        f"<div class='canvas'><div class='safe'><div class='quote-wrap'><h1 class='quote'>{word_html}</h1>"
        "<div class='rule' aria-hidden='true'></div></div></div></div></section></div>"
        "<script>document.fonts.ready.then(()=>{"
        + measure_script + "const tl=gsap.timeline({paused:true});"
        + "".join(tweens) + "window.__timelines['main']=tl;});</script></body></html>"
    )

