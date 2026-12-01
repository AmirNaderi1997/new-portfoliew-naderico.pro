"""Preserved abstract workflow choreography from motion-quality-9-20261026.

Used when no task titles or team members were supplied. Keep the emitted recipe
identical to quality/motion/baseline-9; named workflow details use the newer path.
"""
from __future__ import annotations


def workflow_markup() -> str:
    tasks = "".join(
        f"<g id='task-{i}' class='workflow-task'><rect width='260' height='116' rx='6'/>"
        "<path d='M34 58 H174'/></g>" for i in range(6)
    )
    return (
        "<svg class='workflow-stage' viewBox='0 0 1000 1000' aria-hidden='true'>"
        "<g id='workflow-route' class='workflow-route'>"
        "<path id='workflow-link-0' pathLength='1' d='M510 278 H570'/>"
        "<path id='workflow-link-1' pathLength='1' d='M510 478 H570'/>"
        "<path id='workflow-link-2' pathLength='1' d='M510 678 H570'/></g>"
        f"{tasks}"
        "<path id='workflow-spine' class='workflow-spine' pathLength='1' d='M194 278 H158 V678 H194'/>"
        "<g class='workflow-checks'>"
        "<path id='workflow-check-0' pathLength='1' d='m825 270 16 16 30-36'/>"
        "<path id='workflow-check-1' pathLength='1' d='m825 470 16 16 30-36'/>"
        "<path id='workflow-check-2' pathLength='1' d='m825 670 16 16 30-36'/></g></svg>"
    )


WORKFLOW_CSS = """
.workflow-film .world.mechanism-assembly{left:0;top:0;width:100%;height:100%;transform-origin:50% 42%}
.workflow-stage{position:absolute;left:1%;top:11%;width:98%;aspect-ratio:1;overflow:visible}
.workflow-task rect{fill:var(--accent)}.workflow-task:nth-of-type(2n) rect{fill:var(--fg)}
.workflow-task path{fill:none;stroke:var(--bg);stroke-width:24;stroke-linecap:round;opacity:.72}
.workflow-route path,.workflow-spine,.workflow-checks path{fill:none;stroke:var(--accent);stroke-width:12;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:1;stroke-dashoffset:1}
.workflow-route path{stroke:var(--fg);opacity:.34}.workflow-spine{stroke-width:7;opacity:.5}
.workflow-film .motion-mark{display:none}
.workflow-film .mechanism-assembly ~ .scene .safe{padding-bottom:8%;gap:0}
.workflow-film .mechanism-assembly ~ .scene .headline{font-size:112px;line-height:1.08;max-width:880px}
.workflow-film .mechanism-assembly ~ .scene:last-of-type .headline{font-size:124px}
.workflow-compact .workflow-stage{left:12%;top:4%;width:76%}
.workflow-compact .mechanism-assembly ~ .scene .headline{font-size:88px}
.workflow-compact .mechanism-assembly ~ .scene:last-of-type .headline{font-size:96px}
"""


def workflow_tweens(duration: int, has_background: bool) -> list[str]:
    # Each rectangle stays the same object from scattered source to finished plan.
    # Six tasks organize into three paired lanes; connections and checks follow.
    tweens = ["tl.set('#world',{scale:1.08},0);"]
    if has_background:
        tweens.append(f"tl.fromTo('#bgimg',{{scale:1.02}},{{scale:1.08,duration:{duration},ease:'sine.inOut'}},0);")
    starts = [(120,100,-18),(600,180,16),(70,390,11),(630,500,-14),(140,710,-12),(600,790,18)]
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
            f"tl.to('#task-{lane*2} rect',{{scaleX:2.08,transformOrigin:'left center',duration:{duration*.10:.3f},ease:'power3.inOut'}},{at+duration*.035:.3f});",
            f"tl.to('#task-{lane*2} path',{{scaleX:2.08,transformOrigin:'left center',duration:{duration*.10:.3f},ease:'power3.inOut'}},{at+duration*.035:.3f});",
            f"tl.to('#task-{lane*2+1} rect',{{scaleX:.08,transformOrigin:'left center',duration:{duration*.10:.3f},ease:'power3.inOut'}},{at+duration*.035:.3f});",
            f"tl.to('#task-{lane*2+1} path',{{opacity:0,duration:{duration*.04:.3f},ease:'none'}},{at+duration*.035:.3f});",
            f"tl.to('#workflow-check-{lane}',{{strokeDashoffset:0,duration:{duration*.05:.3f},ease:'power3.out'}},{at+duration*.14:.3f});",
        ])
    tweens.extend([
        f"tl.to('#workflow-spine',{{strokeDashoffset:0,duration:{duration*.13:.3f},ease:'power2.inOut'}},{duration*.72:.3f});",
        f"tl.to('#world',{{scale:1.06,duration:{duration*.10:.3f},ease:'power3.out'}},{duration*.78:.3f});",
    ])
    return tweens
