"""Sanity check of the scoring path (no model): get the game's own expert plan for 2 valid_unseen games and replay it through alfworld_server.py.
`won` must become true at the last step. Run with the ALFWorld environment: ALFWORLD_DATA=$PWD/data .venv-alfworld/bin/python verify_won_flag.py"""
import json, os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import alfworld_server as S
from alfworld.agents.environment.alfred_tw_env import AlfredTWEnv
order = json.loads((HERE / "games_order.json").read_text())["order"]
games = [str(HERE / "data/json_2.1.1/valid_unseen" / order[i]["game"]) for i in (1, 2)]   # rank 2 and 3
sys.stdout = sys.stderr
plans = {}
for g in games:
    twenv = AlfredTWEnv(S.make_config("valid_unseen"), train_eval="train")
    twenv.game_files = [g]
    env = twenv.init_env(batch_size=1)
    obs, info = env.reset()
    plan, done = [], False
    while not done and len(plan) < 60:      # the expert gives only the NEXT action at each state
        command = info["extra.expert_plan"][0][0]
        plan.append(command)
        obs, score, done, info = env.step([command]); done = done[0]
    plans[g] = plan
    env.close()
sys.stdout = sys.__stdout__
proc = subprocess.Popen([str(HERE / ".venv-alfworld/bin/python"), "-B", str(HERE / "alfworld_server.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=dict(os.environ, ALFWORLD_DATA=str(HERE / "data")))
def call(**r):
    proc.stdin.write(json.dumps(r) + "\n"); proc.stdin.flush(); return json.loads(proc.stdout.readline())
for g, plan in plans.items():
    start = call(op="reset", game_file=g)
    print(start["goal"], "| plan length", len(plan), plan[:3], file=sys.stderr)
    for command in plan[:-1]:
        reply = call(op="step", command=command)
    print("  admissible with 'move'/'put' before the last step:", [a for a in reply["admissible"] if a.split()[0] in ("move", "put")])
    for variant in ("put " + plan[-1].split(" ", 1)[1].replace(" to ", " in/on "), plan[-1]):
        trial = call(op="step", command=variant)
        print("  try:", variant, "->", trial["observation"][:60], "| won:", trial["won"])
        if trial["won"]:
            break
    reply = trial
    print("  last command:", plan[-1], "| done:", reply["done"], "| won:", reply["won"], "| observation:", reply["observation"][:80])
call(op="quit")
