#!/usr/bin/env python3
"""Fix the order in which ALFWorld games are played, BEFORE any model run. Plain python3 (needs the ALFWorld venv only for the game list).

Split: `valid_unseen` (134 games; ALFWorld's `eval_out_of_distribution`, the split ReAct-style papers report). The 134 games come from the
published ALFWorld data (json_2.1.1 + tw-pddl) in sorted path order. Seed 20261219 shuffles the games inside each of the 6 ALFWorld task types;
the order is then round-robin over the types (type 1 game 1, type 2 game 1, ..., type 6 game 1, type 1 game 2, ...), so every prefix whose length is a
multiple of 6 contains the same number of games of each task type. Every system and model plays the same games. Output: games_order.json.
"""
import json
import os
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261219
process = subprocess.Popen([str(HERE / ".venv-alfworld/bin/python"), "-B", str(HERE / "alfworld_server.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, text=True, env=dict(os.environ, ALFWORLD_DATA=str(HERE / "data")))
process.stdin.write(json.dumps({"op": "list", "split": "valid_unseen"}) + "\n")
process.stdin.flush()
games = json.loads(process.stdout.readline())["games"]
process.stdin.write(json.dumps({"op": "quit"}) + "\n")
process.stdin.flush()
by_type = {}
for path in games:
    relative = os.path.relpath(path, HERE / "data" / "json_2.1.1" / "valid_unseen")
    task_type = relative.split("-")[0]               # e.g. look_at_obj_in_light, pick_and_place_simple
    by_type.setdefault(task_type, []).append(relative)
rng = random.Random(SEED)
for task_type in sorted(by_type):
    rng.shuffle(by_type[task_type])
order = []
for round_index in range(max(len(v) for v in by_type.values())):
    for task_type in sorted(by_type):
        if round_index < len(by_type[task_type]):
            order.append(dict(game=by_type[task_type][round_index], task_type=task_type, rank=len(order) + 1))
(HERE / "games_order.json").write_text(json.dumps(dict(split="valid_unseen", seed=SEED, n_games=len(games), per_type={k: len(v) for k, v in sorted(by_type.items())}, order=order), indent=1))
print(len(order), {k: len(v) for k, v in sorted(by_type.items())})
