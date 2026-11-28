#!/usr/bin/env python3
"""Verify release evidence is fresh and the reviewed visual floor is retained.

Independent review is a human/agent governance requirement, not cryptographic proof
of a reviewer's identity. Hashes prevent accidentally reusing evidence for new code.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SCORES = {'research_fidelity','reference_fidelity','concept_specificity','product_authenticity',
          'mobile_readability','composition','motion_causality','material_restraint'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_review(review, target):
    if review.get('critic') != 'independent' or review.get('verdict') != 'pass' or review.get('hardFailures') != []:
        raise ValueError('Independent passing review with no hard failures required')
    scores = review.get('scores', {})
    if set(scores) != SCORES or any(type(s) not in (int,float) or not 9 <= s <= 10 for s in scores.values()):
        raise ValueError('Every visual category must score at least9')
    average = sum(scores.values()) / len(scores)
    if average < target:
        raise ValueError(f'Actual mean {average} is below {target}; rounding is not acceptance')
    return average


def check(root=ROOT):
    folder = root / 'quality/motion'
    release = json.loads((folder/'release.json').read_text())
    paths = [*(root/'proxy/app').glob('motion*.py'),
             *(p for p in (root/'proxy/app/motion_assets').rglob('*') if p.is_file() and not p.name.startswith('.')),
             root/'proxy/Dockerfile', root/'proxy/requirements.txt', root/'proxy/app/speech.py']
    actual = {str(p.relative_to(root)): digest(p) for p in paths}
    if release['reviewedSource'] != actual:
        raise ValueError('Motion source changed since visual acceptance. Render and independently review the change.')
    for candidate in release['candidates']:
        if candidate['requiredMean'] < (9 if candidate['family']=='workflow-baseline' else 9.5):
            raise ValueError('The accepted quality floor cannot be lowered')
        if not {candidate['review'],candidate['video'],candidate['probe']}.issubset(candidate['files']):
            raise ValueError('The exact review, MP4 and probe must all be protected by hashes')
        for name, expected in candidate['files'].items():
            path = (root/name).resolve()
            if not path.is_relative_to(root.resolve()) or digest(path) != expected:
                raise ValueError('Missing or changed visual evidence: '+name)
        review = json.loads((root/candidate['review']).read_text())
        average = validate_review(review, candidate['requiredMean'])
        video = candidate['video']
        if review['candidateMedia']['sha256'] != candidate['files'][video]:
            raise ValueError('Review does not refer to this exact MP4')
        print(f"{candidate['family']}: exact media accepted at {average:.3f}; floor {candidate['requiredMean']}")
    if not any(c['family']=='workflow-baseline' and c['requiredMean']>=9 for c in release['candidates']):
        raise ValueError('The protected workflow9 baseline is required')
    print('MOTION RELEASE EVIDENCE PASSED')


if __name__ == '__main__':
    try:
        check()
    except (ValueError, KeyError, OSError, TypeError) as error:
        print('MOTION RELEASE BLOCKED:',error,file=sys.stderr)
        raise SystemExit(1)
