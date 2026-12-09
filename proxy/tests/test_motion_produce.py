"""Subject preservation, native transitions and supported format safety."""
import asyncio
import json
from pathlib import Path

import pytest
from app.motion_compose import compose_storyboard
from app.motion_director import MotionDirector
from app.motion_models import FORMATS, MotionPlan
from app.motion_produce import is_produce_delivery, produce_delivery_subject
from app.motion_sanitize import sanitize_composition
from app.motion_transitions import inject_transitions
from tests.test_motion import ScriptedText, plan_json


@pytest.mark.parametrize('prompt', [
    'Fresh vegetable subscription box delivered from farm to home',
    'یک برگ تازه از مزرعه تا سبد سبزیجات خانه',
    'Farm harvest packed for doorstep delivery',
])
def test_delivery_subject_survives_auto_direction(prompt):
    value = json.loads(plan_json())
    client = ScriptedText(json.dumps({k:v for k,v in value.items() if k != 'html'}))
    client.provider, client.model = 'avalai', 'anthropic/claude-sonnet-5'
    plan = asyncio.run(MotionDirector(client).direct(
        prompt=prompt, lang='fa', spec=FORMATS['reel'], duration=10,
        style='auto', category='general', recent_styles=[{'mechanism':'object_transformation'}],
    ))
    assert is_produce_delivery(plan)
    assert 'produce-parcel' in plan.html and 'produce-home' in plan.html
    assert "id='morph-core'" not in plan.html


@pytest.mark.parametrize('prompt', ['A calm leaf growing in a garden', 'برگ درخت و آرامش',
                                    'Parcel delivery to the office', 'Workflow tasks form a plan'])
def test_other_subjects_do_not_inherit_produce_world(prompt):
    assert not produce_delivery_subject(prompt)


@pytest.mark.parametrize('format', FORMATS)
@pytest.mark.parametrize('duration', [3, 15, 30])
def test_delivery_keeps_bounded_native_timeline_and_scene_audio_windows(format, duration):
    value = json.loads(plan_json())
    value['concept']['motif'] = 'Fresh vegetables from farm packed for home delivery'
    for i, scene in enumerate(value['scenes']):
        scene.update(start=i*duration/len(value['scenes']), duration=duration/len(value['scenes']))
    plan = MotionPlan.model_validate(value)
    spec = FORMATS[format]
    document = sanitize_composition(compose_storyboard(plan,spec,duration,lang='fa'),spec,duration)
    assert "data-native-handoffs='1'" in document
    assert 'produce-route' in document and 'produce-flap-left' in document
    assert 'morph-orbit' not in document.split('<body>')[1]  # no generic overlay geometry
    handed = inject_transitions(plan.model_copy(update={'html':document}),duration)
    assert 'motion-dynamic-handoffs' not in handed.html
    assert handed._pre_injection_windows == [(s.start,s.duration) for s in plan.scenes]
    assert [s.text for s in handed.scenes] == [s.text for s in plan.scenes]


def test_produce_palette_roles_do_not_depend_on_model_order():
    from itertools import permutations
    from app.motion_produce import produce_colors
    palette = ['#F3ECDC', '#292D24', '#5D783D', '#C17648']
    for order in permutations(palette):
        assert produce_colors(list(order)) == ('#5D783D', '#C17648')
    assert produce_colors(['#FFFFFF','#121212','#FF0000']) == ('#5D783D','#C17648')


@pytest.mark.parametrize('format,size', [('reel',96),('post',80),('square',80)])
def test_long_persian_cta_keeps_exact_words_in_bounded_type(format,size):
    value = json.loads(plan_json())
    value['concept']['motif'] = 'Fresh farm produce packed for home delivery'
    exact = 'سبزینه، اولین سبدت را سفارش بده'
    value['scenes'][-1]['text'] = exact
    document = compose_storyboard(MotionPlan.model_validate(value),FORMATS[format],10,lang='fa')
    assert f"style='font-size:{size}px'>{exact}</h1>" in document
