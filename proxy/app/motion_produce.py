"""Subject-grounded farm-to-doorstep illustration in one persistent SVG world.

This is local, bounded composition code, never executable model output. The subject
router requires both fresh produce and delivery/packing intent in English or Persian.
"""
from __future__ import annotations

import colorsys
import re
from .motion_models import MotionPlan

_PRODUCE = re.compile(r'\b(?:vegetables?|produce|fresh greens|farm|harvest)\b|(?<!\w)سبزی(?:جات)?(?!\w)|مزرعه|برداشت', re.I)
_DELIVERY = re.compile(r'\b(?:deliver\w*|box|pack\w*|subscription|doorstep|home)\b|تحویل|ارسال|جعبه|بسته|اشتراک|سبد|خانه|خونه', re.I)


def produce_delivery_subject(text: str) -> bool:
    return bool(_PRODUCE.search(text) and _DELIVERY.search(text))


def is_produce_delivery(plan: MotionPlan) -> bool:
    return produce_delivery_subject(' '.join([
        plan.concept.visual_metaphor, plan.concept.motif, *plan.concept.beats,
    ]))


def produce_colors(palette: list[str]) -> tuple[str, str]:
    """Assign semantic illustration colors independently of model palette ordering.

    The generic accent may be the orange in a cream/olive/orange palette. Leaves
    need the green, and carton faces need the warm color, not the text's charcoal.
    No supplied brand artwork is recolored; these are conceptual local illustrations.
    """
    greens, cartons = [], []
    for color in palette:
        rgb = tuple(int(color[i:i+2], 16) / 255 for i in (1,3,5))
        hue, saturation, value = colorsys.rgb_to_hsv(*rgb)
        if .17 <= hue <= .48 and saturation >= .20 and .20 <= value <= .85:
            greens.append(color)
        if .035 <= hue <= .16 and saturation >= .25 and .35 <= value <= .95:
            cartons.append(color)
    # Neutral editorial illustration defaults when the palette lacks these roles.
    return (sorted(greens)[0] if greens else '#5D783D',
            sorted(cartons)[0] if cartons else '#C17648')


_LEAF = 'M0 110 C-165 55-205-135 0-240 C205-135 165 55 0 110Z'
_VEINS = 'M0 100V-195 M0-100L-65-152 M0-30L85-98 M0 40L-80-28'


def produce_markup() -> str:
    rows = ''.join(f"<path d='M-500 {760+i*45} Q200 {560+i*45} 900 {790+i*45}'/>" for i in range(5))
    return (
        "<svg class='produce-stage' viewBox='0 0 1000 1000' aria-hidden='true'>"
        "<g id='produce-camera'>"
        "<g id='produce-field' class='produce-field'>"
        "<path class='field-soil' d='M-500 690Q50 470 620 655L1070 900H-500Z'/>"
        f"<g class='field-rows'>{rows}</g>"
        "<g class='field-sprouts'>"
        "<path d='M40 642q-50-75-95-30q25 60 95 30q50-90 96-40q-20 60-96 40Z'/>"
        "<path d='M220 610q-50-75-95-30q25 60 95 30q50-90 96-40q-20 60-96 40Z'/></g></g>"
        "<path class='produce-road' d='M500 730C660 730 660 560 820 560S1050 580 1210 580S1450 750 1630 750'/>"
        "<path id='produce-route' class='produce-route' pathLength='1' d='M500 730C660 730 660 560 820 560S1050 580 1210 580S1450 750 1630 750'/>"
        "<g id='produce-home' class='produce-home'>"
        "<path class='home-wall' d='M1530 380L1790 190L2050 380V750H1530Z'/>"
        "<path class='home-roof' d='M1495 403L1790 182L2085 403'/>"
        "<path class='home-window' d='M1840 420H1960V540H1840Z M1900 420V540 M1840 480H1960'/>"
        "<path class='home-doorway' d='M1600 750V485Q1600 420 1670 420Q1740 420 1740 485V750Z'/>"
        "<path id='produce-door' class='home-door' d='M1600 750V485Q1600 420 1670 420Q1740 420 1740 485V750Z'/>"
        "<path class='home-step' d='M1530 750H1810L1840 785H1500Z'/>"
        "</g>"
        "<g id='produce-parcel'>"
        "<ellipse id='produce-shadow' cx='0' cy='310' rx='175' ry='18'/>"
        "<g id='produce-box-back' class='produce-box'>"
        "<path class='box-inside' d='M-150 50L0-35L150 50L0 135Z'/></g>"
        f"<g id='produce-leaf'><path class='hero-leaf' d='{_LEAF}'/><path class='leaf-veins' d='{_VEINS}'/></g>"
        "<g id='produce-box-front' class='produce-box'>"
        "<path class='box-left' d='M-150 50L0 135V300L-150 215Z'/>"
        "<path class='box-right' d='M0 135L150 50V215L0 300Z'/>"
        "<path class='box-score' d='M-100 120L-50 148M50 148L100 120'/></g>"
        "<polygon id='produce-flap-left' class='box-flap-left' points='-150,50 0,-35 -120,-110 -270,-25'/>"
        "<polygon id='produce-flap-right' class='box-flap-right' points='0,-35 150,50 270,-25 120,-110'/>"
        "<path id='produce-seam' class='box-seam' d='M0-35V135'/>"
        "</g></g></svg>"
    )


PRODUCE_CSS = """
.produce-film .world{left:0;top:0;width:100%;height:100%;overflow:hidden}
.produce-stage{position:absolute;left:0;top:6%;width:100%;aspect-ratio:1;overflow:hidden}
.produce-film .motion-mark{display:none}
.produce-film .scene .safe{justify-content:flex-end;align-items:center;text-align:center;padding-bottom:13%;gap:0}
.produce-film .scene .headline{font-size:104px;line-height:1.16;max-width:860px;letter-spacing:0}
.produce-film[dir=rtl] .headline{font-family:'Vazirmatn',sans-serif}
.produce-film .scene:last-of-type .headline{font-size:112px}
.field-soil{fill:color-mix(in srgb,var(--accent) 10%,var(--bg))}
.field-rows{fill:none;stroke:color-mix(in srgb,var(--accent) 25%,var(--bg));stroke-width:5}
.field-sprouts,.hero-leaf{fill:var(--accent)}
.leaf-veins{fill:none;stroke:var(--bg);stroke-width:5;stroke-linecap:round;stroke-linejoin:round;opacity:.7}
.produce-road{fill:none;stroke:color-mix(in srgb,var(--fg) 10%,var(--bg));stroke-width:8;stroke-linecap:round}
.produce-route{fill:none;stroke:color-mix(in srgb,var(--fg) 25%,var(--bg));stroke-width:8;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1}
#produce-shadow{fill:var(--fg);opacity:.12}
.box-inside{fill:color-mix(in srgb,var(--fg) 40%,var(--secondary))}
.box-left,.box-flap-left{fill:var(--secondary)}
.box-right,.box-flap-right{fill:color-mix(in srgb,var(--secondary) 78%,var(--bg))}
.box-score,.box-seam{fill:none;stroke:color-mix(in srgb,var(--fg) 40%,var(--secondary));stroke-width:5;stroke-linecap:round}
.home-wall{fill:color-mix(in srgb,var(--fg) 8%,var(--bg))}
.home-roof{fill:none;stroke:var(--fg);stroke-width:12;stroke-linecap:round;stroke-linejoin:round}
.home-window{fill:none;stroke:var(--fg);stroke-width:6}
.home-doorway{fill:var(--fg)}.home-door{fill:var(--accent)}
.home-step{fill:color-mix(in srgb,var(--fg) 20%,var(--bg))}
.produce-compact .produce-stage{left:8%;top:0;width:84%}
.produce-compact .scene .safe{padding-bottom:15%}
.produce-compact .scene .headline{font-size:80px;max-width:860px}
.produce-compact .scene:last-of-type .headline{font-size:88px}
"""


def produce_tweens(duration: int) -> list[str]:
    """Macro growth → pack/fold → tracked route → doorstep/unpack → stable hold.

    All normalized times stay in the video; no repeat loops or independent decorative
    effects. Shared camera and package use the same world coordinate system.
    """
    def to(target: str, props: str, at: float, span: float, ease: str = 'power3.inOut') -> str:
        return f"tl.to('{target}',{{{props},duration:{duration*span:.3f},ease:'{ease}'}},{duration*at:.3f});"
    return [
        "tl.set('#produce-camera',{x:-400,y:-175,scale:1.8,svgOrigin:'0 0',smoothOrigin:false},0);",
        "tl.set('#produce-parcel',{x:500,y:430,svgOrigin:'0 0',smoothOrigin:false},0);",
        "tl.set('#produce-leaf',{y:30,scale:.7,rotation:-24,svgOrigin:'0 90',smoothOrigin:false},0);",
        "tl.set('.produce-box,#produce-flap-left,#produce-flap-right,#produce-seam',{opacity:0},0);",
        "tl.set('#produce-shadow',{scaleX:.4,opacity:0,transformOrigin:'center'},0);",
        "tl.set('#produce-home',{opacity:0},0);",
        to('#produce-leaf','scale:1,rotation:0,y:0',.005,.13,'power3.out'),
        to('#produce-camera','x:0,y:-20,scale:1',.11,.14),
        # The carton is opaque the moment it appears and grows into place: a fading carton
        # in front of the leaf read as see-through bands.
        f"tl.set('.produce-box,#produce-flap-left,#produce-flap-right',{{opacity:1}},{duration*.18:.3f});",
        f"tl.fromTo('#produce-box-back,#produce-flap-left,#produce-flap-right',{{scale:0,svgOrigin:'0 135',smoothOrigin:false}},"
        f"{{scale:1,duration:{duration*.06:.3f},ease:'power3.out'}},{duration*.18:.3f});",
        "tl.from('#produce-box-front',{scaleY:0,transformOrigin:'center top',duration:"+f"{duration*.09:.3f}"+",ease:'power3.out'},"+f"{duration*.18:.3f}"+");",
        to('#produce-shadow','opacity:.12,scaleX:1',.20,.07),
        to('#produce-leaf','y:80,scale:.48,rotation:-10',.245,.10),
        to('#produce-flap-left',"attr:{points:'-150,50 0,-35 0,135 -150,50'}",.32,.075),
        to('#produce-flap-right',"attr:{points:'0,-35 150,50 0,135 0,50'}",.345,.075),
        to('#produce-leaf','opacity:0',.36,.03,'none'),
        to('#produce-seam','opacity:.7',.40,.025),
        to('#produce-parcel','x:820,y:260',.43,.11),
        to('#produce-camera','x:-260,y:10,scale:1',.43,.11),
        to('#produce-route','strokeDashoffset:.64',.43,.11),
        to('#produce-parcel','x:1210,y:280',.54,.13),
        to('#produce-camera','x:-710,y:0,scale:1',.54,.13),
        to('#produce-route','strokeDashoffset:.29',.54,.13),
        to('#produce-home','opacity:1',.59,.09,'power2.out'),
        to('#produce-parcel','x:1630,y:500,scale:.68',.67,.09),
        to('#produce-camera','x:-1250,y:-5,scale:1',.67,.12),
        to('#produce-route','strokeDashoffset:0',.67,.12),
        to('#produce-parcel','y:546',.76,.035,'power3.out'),
        to('#produce-shadow','scaleX:.78,opacity:.18',.76,.035,'power3.out'),
        to('#produce-door',"scaleX:.12,svgOrigin:'1600 600',smoothOrigin:false",.79,.04),
        to('#produce-seam','opacity:0',.815,.02),
        to('#produce-flap-left',"attr:{points:'-150,50 0,-35 -120,-110 -270,-25'}",.83,.05),
        to('#produce-flap-right',"attr:{points:'0,-35 150,50 270,-25 120,-110'}",.835,.05),
        to('#produce-leaf','opacity:1,y:-50,scale:.60,rotation:0',.86,.055,'power3.out'),
        to('#produce-camera','x:-1400,y:-60,scale:1.10',.82,.08),
    ]
