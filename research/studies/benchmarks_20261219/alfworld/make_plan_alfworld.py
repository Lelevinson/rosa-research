#!/usr/bin/env python3
"""Build the ALFWorld queue plan (the frozen protocol file). Deterministic from the seed. Plain python3.

Rounds of 6 consecutive games of games_order.json (one per task type). Inside a round: model-major (one warm-up per model per round), inside a
model the games in order, inside a game the three systems in a seeded random order. The plan lists ALL 134 games; the queue runs rounds in order until
the deadline, and the report uses only rounds that finished completely for all 12 system x model cells.
Usage: python3 make_plan_alfworld.py OUT.json
"""
import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261220
MODELS = ["lfm3:1.7b", "qwen3.5:9b", "gpt-oss:20b", "bonsai-2:4b"]   # same models as the RoboEval study
SYSTEMS = ["XM", "XE1", "XS0"]
ROUND = 6

order_file = HERE / "games_order.json"
order = json.loads(order_file.read_text())["order"]
rng = random.Random(SEED)
cells, segment = [], 0
for start in range(0, len(order), ROUND):
    games = order[start:start + ROUND]
    for model in MODELS:
        for item in games:
            systems = SYSTEMS[:]
            rng.shuffle(systems)
            for system in systems:
                name = f"{system}_r{item['rank']:03d}_{model.replace(':', '-').replace('.', '_')}_seed1"
                cells.append(dict(id=name, system=system, model=model, game=item["game"], task_type=item["task_type"], rank=item["rank"], seed=1, segment=segment,
                                  round=start // ROUND + 1))
        segment += 1
plan = dict(note="ALFWorld queue plan, frozen before the first model episode. Cells run in this order.", seed=SEED, games_order_sha256=hashlib.sha256(order_file.read_bytes()).hexdigest(),
            split="valid_unseen", stop_rule=None, cells=cells)
Path(sys.argv[1]).write_text(json.dumps(plan, indent=1) + "\n")
print(len(cells), "cells,", len(order), "games,", len(cells) // (len(MODELS) * len(SYSTEMS)), "rounds-ish")
