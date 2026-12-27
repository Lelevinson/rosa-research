"""Check every command template of the adapter against the game's own expert plans for the first 12 games of games_order.json (2 per task type):
collect the verb patterns the expert uses and the admissible-command verbs. Run: ALFWORLD_DATA=$PWD/data .venv-alfworld/bin/python verify_templates.py"""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import alfworld_server as S
from alfworld.agents.environment.alfred_tw_env import AlfredTWEnv
order = json.loads((HERE / "games_order.json").read_text())["order"][:12]
patterns, admissible_verbs = {}, set()
real = sys.stdout
sys.stdout = sys.stderr
for item in order:
    g = str(HERE / "data/json_2.1.1/valid_unseen" / item["game"])
    twenv = AlfredTWEnv(S.make_config("valid_unseen"), train_eval="train")
    twenv.game_files = [g]
    env = twenv.init_env(batch_size=1)
    obs, info = env.reset()
    done, n = False, 0
    while not done and n < 80:
        command = info["extra.expert_plan"][0][0]
        for a in info["admissible_commands"][0]:
            admissible_verbs.add(re.sub(r"\b\w+ \d+\b", "<X>", a))
        pattern = re.sub(r"\b\w+ \d+\b", "<X>", command)
        patterns.setdefault(pattern, command)
        obs, _, done, info = env.step([command]); done = done[0]; n += 1
    env.close()
sys.stdout = real
print("expert command patterns (pattern -> example):")
for k, v in sorted(patterns.items()): print("  ", k, "->", v)
print("admissible command patterns:")
for k in sorted(admissible_verbs): print("  ", k)
