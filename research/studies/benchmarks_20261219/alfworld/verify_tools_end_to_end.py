"""End-to-end check of the 12 ALFWorld TOOLS (no model): for 6 games (one per task type, ranks 1-6) take the game's own expert plan, translate each
command into the tool call that should produce it, run it through AlfworldToolKit (the same objects the agents get), and require game_won at the end.
Run in the main environment: uv run --no-sync --offline --project <repo> python verify_tools_end_to_end.py   (the expert plans come from the ALFWorld venv)"""
import json, os, re, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from alfworld_tools import AlfworldGame, AlfworldToolKit

class Recorder:
    def add(self, *a, **k): pass

order = json.loads((HERE / "games_order.json").read_text())["order"][:6]
helper = r'''
import json, sys
sys.path.insert(0, %r)
import alfworld_server as S
from alfworld.agents.environment.alfred_tw_env import AlfredTWEnv
sys.stdout = sys.stderr
g = sys.argv[1]
twenv = AlfredTWEnv(S.make_config("valid_unseen"), train_eval="train"); twenv.game_files = [g]
env = twenv.init_env(batch_size=1); obs, info = env.reset(); plan, done = [], False
while not done and len(plan) < 200:
    c = info["extra.expert_plan"][0][0]; plan.append(c); obs, _, done, info = env.step([c]); done = done[0]
sys.__stdout__.write(json.dumps(plan))
''' % str(HERE)
def to_call(command):
    for pattern, tool, names in (
        (r"go to (.+)", "go_to", ["receptacle"]), (r"open (.+)", "open_receptacle", ["receptacle"]), (r"close (.+)", "close_receptacle", ["receptacle"]),
        (r"take (.+) from (.+)", "take", ["obj", "receptacle"]), (r"move (.+) to (.+)", "put", ["obj", "receptacle"]), (r"use (.+)", "use", ["obj"]),
        (r"clean (.+) with (.+)", "clean", ["obj", "receptacle"]), (r"heat (.+) with (.+)", "heat", ["obj", "receptacle"]),
        (r"cool (.+) with (.+)", "cool", ["obj", "receptacle"]), (r"examine (.+)", "examine", ["obj"]), (r"look", "look", []), (r"inventory", "inventory", [])):
        m = re.fullmatch(pattern, command)
        if m:
            return tool, dict(zip(names, m.groups()))
    raise ValueError(command)
failures = 0
for item in order:
    game_file = str(HERE / "data/json_2.1.1/valid_unseen" / item["game"])
    plan = json.loads(subprocess.run([str(HERE / ".venv-alfworld/bin/python"), "-c", helper, game_file], capture_output=True, text=True,
                                     env=dict(os.environ, ALFWORLD_DATA=str(HERE / "data"))).stdout)
    game = AlfworldGame(); game.reset(game_file)
    kit = AlfworldToolKit(game, Recorder(), budget=200)
    tools = {t.name: t for t in kit.tools()}
    plan = [c for c in plan if c != "help"]      # the expert sometimes issues `help` (no tool for it; it changes nothing)
    for command in plan:
        tool, arguments = to_call(command)
        tools[tool].invoke(arguments)
    print(f"{item['task_type']:34s} plan {len(plan):2d} steps  tools used {sorted({to_call(c)[0] for c in plan})}  invalid {kit.invalid_actions}  WON {kit.won}")
    failures += not kit.won
    game.close()
print("ALL 6 WON" if not failures else f"{failures} NOT WON")
