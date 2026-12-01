"""The approved reference and its recipe are immutable until a new review is supplied."""
import hashlib
import json
from pathlib import Path

from app.motion_compose import compose_storyboard
from app.motion_models import FORMATS, MotionPlan

BASE = Path(__file__).resolve().parents[2] / 'quality/motion/baseline-9'


def test_quality_checkpoint_assets_are_intact():
    manifest = json.loads((BASE / 'manifest.json').read_text())
    for name, expected in manifest['files'].items():
        assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == expected, name
    critic = json.loads((BASE / 'critic.json').read_text())
    assert critic['critic'] == 'independent' and critic['verdict'] == 'pass'
    assert not critic['hardFailures']
    assert sum(critic['scores'].values()) / len(critic['scores']) >= 9
    assert manifest['files']['video.mp4'] == critic['candidateMedia']['sha256']


def test_approved_workflow_composition_has_not_changed():
    plan = MotionPlan.model_validate_json((BASE / 'plan.json').read_text())
    document = compose_storyboard(plan, FORMATS['reel'], 15, lang='en')
    assert hashlib.sha256(document.encode()).hexdigest() == (BASE / 'composition.sha256').read_text().strip(), (
        'The approved workflow recipe changed. Render and independently review the exact change; '
        'never refresh this digest simply to make a test pass.'
    )


def test_workflow_without_details_does_not_invent_task_titles_or_people():
    plan = MotionPlan.model_validate_json((BASE / 'plan.json').read_text())
    for language in ('en', 'fa'):
        document = compose_storyboard(plan, FORMATS['reel'], 15, lang=language)
        assert all(f"id='task-{i}'" in document for i in range(6))
        assert "class='task-title'" not in document
        assert "class='member-name'" not in document
        assert "Fix login bug" not in document and "Sara" not in document


def test_explicit_workflow_details_keep_the_named_composition():
    plan = MotionPlan.model_validate_json((BASE / 'plan.json').read_text())
    plan.concept.items = ['Design & research', 'Implement API', 'Review', 'Test', 'Release', 'Document']
    plan.concept.team = ['Ava', 'Amir', 'Mina']
    document = compose_storyboard(plan, FORMATS['reel'], 15, lang='en')
    assert 'Design &amp; research' in document
    assert all(name in document for name in plan.concept.items[1:] + plan.concept.team)
    assert "class='member-name'" in document


def test_release_gate_rejects_score_inflation_and_unreviewed_media(tmp_path):
    import runpy
    import pytest
    gate = runpy.run_path(str(BASE.parents[2] / 'scripts/check-motion-release.py'))
    review = json.loads((BASE / 'critic.json').read_text())
    assert gate['validate_review'](review,9) == 9
    with pytest.raises(ValueError, match='below'):
        gate['validate_review'](review,9.5)
    review['critic'] = 'builder'
    with pytest.raises(ValueError, match='Independent'):
        gate['validate_review'](review,9)
    review['critic'] = 'independent'
    review['hardFailures'] = ['cropped focal action']
    with pytest.raises(ValueError, match='Independent'):
        gate['validate_review'](review,9)
