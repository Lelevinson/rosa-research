#!/usr/bin/env python3
"""Build the Step B queue plan (and the Part 2 smoke plan). Deterministic from the seed; the plan file is the frozen protocol.

Step B: the 21 dev instances of ../step_b_dev_plan.json x 3 systems x 4 models x seed 1 = 252 episodes.
Order: BLOCK 1 first (36 episodes = 3 instances x 3 systems x 4 models, so every system and every model is represented when the stop rule
is evaluated), then BLOCK 2 (the other 18 instances). Inside a block the order is model-major (one warm-up per model per block); inside a
model the instances in plan order, inside an instance the three systems in a seeded random order.
Block 1 instances: 3 different dev families drawn at random (seed below), then one random instance of each family; WeatherPoll's
expected-timeout state is allowed but not forced.
Usage: python3 make_plan.py step_b|smoke OUT.json
"""
import json
import random
import sys
from pathlib import Path

STUDY = Path(__file__).resolve().parent.parent
SEED = 20261214          # drawn once, before any Step B episode (date of the owner decision to run Step B + 1; no other seed tried)
MODELS = ['lfm3:1.7b', 'qwen3.5:9b', 'gpt-oss:20b', 'bonsai-2:4b']
SYSTEMS = ['XM', 'XE1', 'XS0']


def cell(instance, model, system, seed, segment):
    name = f"{system}_{instance['family']}_s{instance['state']}_p{instance['paraphrase']}_{model.replace(':', '-').replace('.', '_')}_seed{seed}"
    return dict(id=name, model=model, system=system, family=instance['family'], state=instance['state'], paraphrase=instance['paraphrase'],
                seed=seed, expects_timeout=instance['expects_timeout'], segment=segment)


def build_step_b():
    plan = json.loads((STUDY / 'step_b_dev_plan.json').read_text())
    instances = plan['instances']
    rng = random.Random(SEED)
    families = sorted({i['family'] for i in instances})
    block1_families = rng.sample(families, 3)
    block1 = [rng.choice([i for i in instances if i['family'] == f]) for f in block1_families]
    block1_ids = {i['instance_id'] for i in block1}
    block2 = [i for i in instances if i['instance_id'] not in block1_ids]
    cells, segment = [], 0
    for block in (block1, block2):
        for model in MODELS:
            for instance in block:
                systems = SYSTEMS[:]
                rng.shuffle(systems)
                for system in systems:
                    cells.append(cell(instance, model, system, 1, segment))
            segment += 1
    assert len(cells) == 252 and len({c['id'] for c in cells}) == 252
    return dict(note='STEP B queue plan, frozen before the first episode. Cells run in this order.', seed=SEED, block1_instances=sorted(block1_ids),
                step_b_dev_plan_sha256=__import__('hashlib').sha256((STUDY / 'step_b_dev_plan.json').read_bytes()).hexdigest(),
                stop_rule=dict(after_episodes=36, pass_column='roboeval_checker_passed_with_rule', stop_if_passes_at_most=2,
                               text='after the first 36 episodes (3 systems x 4 models represented), if 2 or fewer episodes pass the RoboEval checker under the reporting rule, stop and report'),
                cells=cells)


def build_smoke():
    """Part 2: the same 6 episodes as the Step A smoke run (2 dev instances x 3 systems, qwen3.5:9b, seed 1), re-run with the reporting rule."""
    cells = []
    for family in ('GrilledCheese', 'StaplerSupply'):
        for system in SYSTEMS:
            cells.append(cell(dict(family=family, state=0, paraphrase=0, expects_timeout=False), 'qwen3.5:9b', system, 1, 0))
    return dict(note='Part 2 smoke plan: same 6 episodes as Step A smoke, with the reporting rule.', cells=cells, stop_rule=None)


if __name__ == '__main__':
    plan = build_step_b() if sys.argv[1] == 'step_b' else build_smoke()
    Path(sys.argv[2]).write_text(json.dumps(plan, indent=1) + '\n')
    print(len(plan['cells']), 'cells;', plan.get('block1_instances'))
