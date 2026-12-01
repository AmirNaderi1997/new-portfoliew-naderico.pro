"""Bounded task-to-plan choreography; no product UI or model-written executable code."""
from __future__ import annotations
import html
import re
from .motion_models import MotionPlan
from . import motion_workflow_reference as reference

_WORKFLOW = re.compile(r"\b(?:tasks?|workflow|teamwork|daily plan|team(?:'s)? work|scattered work)\b|گردش.?کار|وظایف|کارهای تیم|برنامه.?روز", re.I)


def workflow_subject(text: str) -> bool:
    return bool(_WORKFLOW.search(text))


def is_workflow(plan: MotionPlan) -> bool:
    return workflow_subject(" ".join([
        plan.concept.visual_metaphor, plan.concept.motif, *plan.concept.beats,
    ]))


# Plausible defaults when the planner leaves out the task titles or the team.
_ITEMS = {
    "en": ["Fix login bug", "Client call", "Write report", "Review designs", "Plan sprint", "Team standup"],
    "fa": ["رفع خطای ورود", "تماس با مشتری", "نوشتن گزارش", "بررسی طرح‌ها", "برنامه‌ی هفته", "جلسه‌ی تیم"],
}
_TEAM = {"en": ["Sara", "Omid", "Lena"], "fa": ["سارا", "امید", "نیما"]}
_TODAY = {"en": "Today", "fa": "امروز"}


def _title_size(title: str) -> int:
    """A size at which the title stays inside its card, with margin, even before the card widens."""
    # About 0.58 em per character in the shipped sans faces; 170 of the card's 260 units are free.
    return max(16, min(25, int(170 / (0.58 * max(len(title), 1)))))


def workflow_markup(lang: str = "en", items: list[str] | None = None, team: list[str] | None = None) -> str:
    if not items and not team:
        return reference.workflow_markup()
    lang = lang if lang in _ITEMS else "en"
    items = (list(items or []) + _ITEMS[lang])[:6] if len(items or []) < 6 else list(items)[:6]
    team = (list(team or []) + _TEAM[lang])[:3] if len(team or []) < 3 else list(team)[:3]
    rtl = lang == "fa"
    # A task card: an open checkbox, its real title and a shorter detail line.
    title_at = "x='236' text-anchor='start' direction='rtl'" if rtl else "x='70' text-anchor='start'"
    tasks = "".join(
        f"<g id='task-{i}' class='workflow-task task-{'ab'[i % 2]}'><rect class='task-card' width='260' height='116' rx='8'/>"
        "<rect class='task-box' x='20' y='40' width='34' height='34' rx='6'/>"
        f"<text class='task-title' {title_at} y='58' font-size='{_title_size(items[i])}'>{html.escape(items[i])}</text>"
        "<g class='task-lines'><path class='task-detail' d='M70 84 H150'/></g></g>"
        for i in range(6)
    )
    # The small team: one member owns each lane of the finished plan, shown by initial and name.
    members = "".join(
        f"<g id='member-{i}' class='workflow-member member-{'abc'[i]}'><circle class='member-disc' r='40'/>"
        f"<text class='member-initial' y='13' text-anchor='middle'>{html.escape(name[0].upper())}</text>"
        f"<text class='member-name' y='70' text-anchor='middle'>{html.escape(name)}</text></g>"
        for i, name in enumerate(team)
    )
    # Priority is a signal-strength mark beside each lane, so the only numbers on screen are the steps.
    priorities = "".join(
        f"<g id='workflow-priority-{lane}' class='workflow-priority' transform='translate(828 {278 + lane * 200})'>"
        + "".join(
            f"<rect class='{'bar-on' if bar < 3 - lane else 'bar-off'}' x='{bar * 16}' y='{20 - (16 + bar * 12)}' "
            f"width='11' height='{16 + bar * 12}' rx='3'/>" for bar in range(3)
        )
        + "</g>"
        for lane in range(3)
    )
    # The brief's three steps, numbered and lit in order above the work they describe.
    digits = "۱۲۳" if lang == "fa" else "123"
    # Persian reads right to left, so its steps run that way too.
    x = [670, 500, 330] if lang == "fa" else [330, 500, 670]
    steps = "".join(
        f"<g transform='translate({x[k]} 92)'><circle class='step-off' r='34'/>"
        f"<g id='workflow-step-{k}' class='workflow-step'><circle r='34'/>"
        f"<text y='14' text-anchor='middle'>{digits[k]}</text></g></g>"
        for k in range(3)
    )
    return (
        "<svg class='workflow-stage' viewBox='0 0 1000 1000' aria-hidden='true'>"
        "<g class='workflow-steps'>"
        "<path class='step-rail' d='M364 92 H466 M534 92 H636'/>"
        f"<path id='workflow-rail-0' class='step-fill' pathLength='1' d='M{x[0] + (34 if x[0] < x[1] else -34)} 92 H{x[1] + (-34 if x[0] < x[1] else 34)}'/>"
        f"<path id='workflow-rail-1' class='step-fill' pathLength='1' d='M{x[1] + (34 if x[1] < x[2] else -34)} 92 H{x[2] + (-34 if x[1] < x[2] else 34)}'/>"
        f"{steps}</g>"
        f"<text id='workflow-today' class='workflow-today' x='{900 if rtl else 40}' y='172' "
        f"text-anchor='{'end' if rtl else 'start'}'>{_TODAY[lang]}</text>"
        "<rect id='workflow-frame' class='workflow-frame' pathLength='1' x='22' y='190' width='900' height='576' rx='30'/>"
        "<g id='workflow-route' class='workflow-route'>"
        "<path id='workflow-link-0' pathLength='1' d='M510 278 H570'/>"
        "<path id='workflow-link-1' pathLength='1' d='M510 478 H570'/>"
        "<path id='workflow-link-2' pathLength='1' d='M510 678 H570'/></g>"
        f"{tasks}"
        "<path id='workflow-spine' class='workflow-spine' pathLength='1' d='M194 278 H158 V678 H194'/>"
        f"{members}<g class='workflow-priorities'>{priorities}</g></svg>"
    )


WORKFLOW_CSS = """
.workflow-film .world.mechanism-assembly{left:0;top:0;width:100%;height:100%;transform-origin:50% 30%}
.workflow-stage{position:absolute;left:7%;top:6%;width:86%;aspect-ratio:1;overflow:visible}
.task-a .task-card{fill:var(--fg)}.task-b .task-card{fill:var(--accent)}
.workflow-task .task-box{fill:none;stroke:var(--bg);stroke-width:5;opacity:.85}
.workflow-task .task-title{fill:var(--bg);font-weight:700}
.workflow-task .task-lines path{fill:none;stroke:var(--bg);stroke-linecap:round}
.workflow-task .task-detail{stroke-width:10;opacity:.45}
.workflow-route path,.workflow-spine,.workflow-frame{fill:none;stroke:var(--accent);stroke-width:12;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:1;stroke-dashoffset:1}
.workflow-route path{stroke:var(--fg);opacity:.34}.workflow-spine{stroke-width:7;opacity:.5}
.workflow-frame{stroke:var(--fg);stroke-width:6;opacity:.38}
.member-a .member-disc{fill:var(--fg)}.member-b .member-disc{fill:var(--accent)}
.member-c .member-disc{fill:color-mix(in srgb,var(--fg) 55%,var(--accent))}
.member-initial{fill:var(--bg);font-size:38px;font-weight:700}.member-name{fill:var(--fg);font-size:26px;font-weight:600}
.workflow-today{fill:var(--fg);font-size:34px;font-weight:700;opacity:0}
.workflow-priority .bar-on{fill:var(--accent)}.workflow-priority .bar-off{fill:var(--fg);opacity:.18}
.step-off{fill:var(--bg);stroke:var(--fg);stroke-width:5;opacity:.35}
.step-rail{fill:none;stroke:var(--fg);stroke-width:5;opacity:.2}
.step-fill{fill:none;stroke:var(--accent);stroke-width:7;stroke-dasharray:1;stroke-dashoffset:1}
.workflow-step circle{fill:var(--accent)}.workflow-step text{fill:var(--bg);font-size:38px;font-weight:700}
.workflow-film .motion-mark{display:none}
.workflow-film .mechanism-assembly ~ .scene .safe{top:57%;justify-content:flex-start;align-items:center;text-align:center;padding:0;gap:0}
.workflow-film .mechanism-assembly ~ .scene .headline{font-size:var(--wf-size,112px);line-height:1.08;max-width:900px;text-transform:none;font-style:normal;font-weight:700;letter-spacing:-.02em}
.workflow-compact .workflow-stage{left:calc(50% - 26vh);top:3vh;width:52vh}
.workflow-compact .mechanism-assembly ~ .scene .safe{top:56%}
.workflow-compact .mechanism-assembly ~ .scene .headline{font-size:var(--wf-size,84px)}
"""


def workflow_headline_size(text: str, compact: bool) -> int | None:
    """One heading style for the film; only a long line steps down a size, so it keeps to two lines."""
    if len(text) <= (22 if compact else 28):
        return None
    return 68 if compact else 92


def workflow_tweens(duration: int, has_background: bool, scene_starts: list[float] | None = None, *, rtl: bool = False, detailed: bool = True) -> list[str]:
    if not detailed:
        return reference.workflow_tweens(duration, has_background)
    # Each rectangle stays the same object from scattered source to finished plan.
    # Six tasks organize into three paired lanes; connections and priorities follow.
    tweens = ["tl.set('#world',{scale:1.08},0);"]
    if has_background:
        tweens.append(f"tl.fromTo('#bgimg',{{scale:1.02}},{{scale:1.08,duration:{duration},ease:'sine.inOut'}},0);")
    starts = [(170,170,-18),(600,230,16),(190,400,11),(630,500,-14),(200,640,-12),(600,720,18)]
    for i, (x, y, angle) in enumerate(starts):
        if i == 0:
            tweens.extend([
                "tl.set('#task-0',{x:370,y:300,rotation:-18,scale:2.6,transformOrigin:'130px 58px'},0);",
                f"tl.to('#task-0',{{x:{x},y:{y},scale:1,rotation:{angle},duration:{duration*.13:.3f},ease:'power3.inOut'}},.15);",
            ])
        else:
            tweens.extend([
                f"tl.set('#task-{i}',{{x:{x},y:{y},rotation:{angle},opacity:0,transformOrigin:'130px 58px'}},0);",
                f"tl.to('#task-{i}',{{opacity:1,duration:{duration*.04:.3f},ease:'power2.out'}},{duration*.025+i*.035:.3f});",
            ])
        lane = i // 2
        at = duration * (.08 + lane * .14 + (i % 2) * .02)
        tweens.append(
            f"tl.to('#task-{i}',{{x:{230 if i%2 == 0 else 570},y:{220+lane*200},rotation:0,"
            f"duration:{duration*.17:.3f},ease:'power3.inOut'}},{at:.3f});"
        )
    tweens.append(f"tl.to('#world',{{scale:1,duration:{duration*.14:.3f},ease:'power2.inOut'}},.18);")
    tweens.extend([
        "tl.set('.workflow-stage',{transformOrigin:'50% 28%'},0);",
        f"tl.to('.workflow-stage',{{scale:1.12,duration:{duration*.11:.3f},ease:'power2.inOut'}},{duration*.22:.3f});",
        f"tl.to('.workflow-stage',{{scale:1,duration:{duration*.13:.3f},ease:'power3.inOut'}},{duration*.47:.3f});",
    ])
    for lane in range(3):
        at = duration * (.27 + lane * .17)
        tweens.extend([
            f"tl.to('#workflow-link-{lane}',{{strokeDashoffset:0,duration:{duration*.07:.3f},ease:'power2.inOut'}},{at:.3f});",
            f"tl.to('#task-{lane*2+1}',{{x:230,duration:{duration*.10:.3f},ease:'power3.inOut'}},{at+duration*.035:.3f});",
            f"tl.to('#task-{lane*2} .task-card',{{scaleX:2.08,transformOrigin:'left center',duration:{duration*.10:.3f},ease:'power3.inOut'}},{at+duration*.035:.3f});",
            f"tl.to('#task-{lane*2} .task-lines',{{scaleX:2.08,transformOrigin:'left center',duration:{duration*.10:.3f},ease:'power3.inOut'}},{at+duration*.035:.3f});",
            # Once the lead card has room, its title grows to a size a phone can read.
            (f"tl.to('#task-{lane*2} .task-title',{{x:281,scale:1.45,transformOrigin:'right center',duration:{duration*.08:.3f},ease:'power3.out'}},{at+duration*.10:.3f});"
             if rtl else
             f"tl.to('#task-{lane*2} .task-title',{{scale:1.45,transformOrigin:'left center',duration:{duration*.08:.3f},ease:'power3.out'}},{at+duration*.10:.3f});"),
            # The partner card merges into the lead card and is gone, not left as a sliver;
            # its title goes first so two titles never overlap.
            f"tl.to('#task-{lane*2+1} .task-title',{{opacity:0,duration:{duration*.02:.3f},ease:'none'}},{at+duration*.03:.3f});",
            f"tl.to('#task-{lane*2+1}',{{opacity:0,duration:{duration*.045:.3f},ease:'power1.in'}},{at+duration*.04:.3f});",
            ])
    # The small team is on screen from the start; each member owns the lane that forms beside them.
    for i in range(3):
        tweens.append(
            f"tl.fromTo('#member-{i}',{{x:88,y:{278 + i*200},scale:0,opacity:0,transformOrigin:'50% 50%'}},"
            f"{{scale:1,opacity:1,duration:{duration*.04:.3f},ease:'back.out(2)'}},{duration*.15 + i*.12:.3f});"
        )
    for lane in range(3):
        at = duration * (.27 + lane * .17) + duration * .14
        tweens.append(
            f"tl.fromTo('#workflow-priority-{lane}',{{scale:0,opacity:0,transformOrigin:'50% 100%'}},"
            f"{{scale:1,opacity:1,duration:{duration*.05:.3f},ease:'back.out(2.2)'}},{at:.3f});"
        )
    # Each step lights as its scene begins: with a hook scene first, the last three scenes are
    # the steps; otherwise each step follows the motion it names (lanes, merges, the plan).
    starts = sorted(scene_starts or [])
    marks = starts[-3:] if len(starts) >= 4 else [duration * .06, duration * .30, duration * .70]
    for k, at in enumerate(marks):
        tweens.append(
            f"tl.fromTo('#workflow-step-{k}',{{scale:0,transformOrigin:'50% 50%'}},"
            f"{{scale:1,duration:{min(.45, duration*.03):.3f},ease:'back.out(2)'}},{at + .1:.3f});"
        )
        if k:
            tweens.append(
                f"tl.to('#workflow-rail-{k-1}',{{strokeDashoffset:0,duration:{min(.4, duration*.03):.3f},ease:'power2.inOut'}},{max(0, at - .3):.3f});"
            )
    # Third step: the prioritized, owned lanes close into one plan for the day.
    tweens.extend([
        f"tl.to('#workflow-spine',{{strokeDashoffset:0,duration:{duration*.13:.3f},ease:'power2.inOut'}},{duration*.72:.3f});",
        f"tl.to('#workflow-today',{{opacity:1,duration:{duration*.05:.3f},ease:'power2.out'}},{duration*.80:.3f});",
        f"tl.to('#workflow-frame',{{strokeDashoffset:0,duration:{duration*.14:.3f},ease:'power2.inOut'}},{duration*.76:.3f});",
        f"tl.to('#world',{{scale:1.04,duration:{duration*.10:.3f},ease:'power3.out'}},{duration*.80:.3f});",
    ])
    return tweens
