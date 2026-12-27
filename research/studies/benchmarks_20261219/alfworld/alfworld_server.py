#!/usr/bin/env python3
"""ALFWorld text game server. Runs in the separate ALFWorld environment (.venv-alfworld) and talks JSON lines over stdin/stdout,
so the agent process (main project environment) never imports ALFWorld or TextWorld.

Requests (one JSON object per line):
  {"op": "list", "split": "valid_unseen"}            -> {"games": [sorted game file paths]}
  {"op": "reset", "game_file": "<path>"}             -> {"observation", "goal", "admissible", "game_file"}
  {"op": "step", "command": "go to desk 1"}          -> {"observation", "done", "won", "admissible", "steps"}
  {"op": "quit"}
The game is ALFWorld exactly as published (alfworld 0.4.2, TextWorld/AlfredTWEnv, text commands, `won` from the game itself).
Nothing in this file knows about agents, tools or prompts.
"""
import json
import os
import sys
from pathlib import Path

DATA = Path(os.environ["ALFWORLD_DATA"])
LOGIC = DATA / "logic"
MAX_STEPS = 10_000        # the agent loop enforces its own step limit; the game itself is not cut short here
SPLIT_DIRS = {"valid_unseen": "valid_unseen", "valid_seen": "valid_seen", "train": "train"}


def make_config(split):
    path = str(DATA / "json_2.1.1" / SPLIT_DIRS[split])
    return {
        "dataset": {"data_path": path, "eval_id_data_path": path, "eval_ood_data_path": path, "num_train_games": -1, "num_eval_games": -1},
        "logic": {"domain": str(LOGIC / "alfred.pddl"), "grammar": str(LOGIC / "alfred.twl2")},
        "env": {"goal_desc_human_anns_prob": 0.0, "task_types": [1, 2, 3, 4, 5, 6], "domain_randomization": False, "expert_type": "handcoded"},
        "general": {"training_method": "dagger"},
        "dagger": {"training": {"max_nb_steps_per_episode": MAX_STEPS}},
    }


def send(obj):
    sys.__stdout__.write(json.dumps(obj) + "\n")
    sys.__stdout__.flush()


def main():
    sys.stdout = sys.stderr          # library prints (tqdm, "Initializing ...") must not corrupt the JSON channel
    from alfworld.agents.environment.alfred_tw_env import AlfredTWEnv
    env, steps = None, 0
    for line in sys.stdin:
        if not line.strip():
            continue
        request = json.loads(line)
        try:
            if request["op"] == "list":
                twenv = AlfredTWEnv(make_config(request["split"]), train_eval="eval_out_of_distribution")
                send({"games": sorted(twenv.game_files)})
            elif request["op"] == "reset":
                if env is not None:
                    env.close()
                twenv = AlfredTWEnv(make_config(request.get("split", "valid_unseen")), train_eval="eval_out_of_distribution")
                twenv.game_files = [request["game_file"]]
                env = twenv.init_env(batch_size=1)
                observation, info = env.reset()
                steps = 0
                text = observation[0]
                goal = text.split("Your task is to:")[-1].strip() if "Your task is to:" in text else ""
                send({"observation": text, "goal": goal, "admissible": list(info["admissible_commands"][0]), "game_file": request["game_file"]})
            elif request["op"] == "step":
                observation, score, done, info = env.step([request["command"]])
                steps += 1
                send({"observation": observation[0], "done": bool(done[0]), "won": bool(info["won"][0]),
                      "admissible": list(info["admissible_commands"][0]), "steps": steps})
            elif request["op"] == "quit":
                break
            else:
                send({"error": "unknown op"})
        except Exception as failure:     # noqa: BLE001  reported to the caller, never hidden
            send({"error": f"{type(failure).__name__}: {failure}"})


if __name__ == "__main__":
    main()
