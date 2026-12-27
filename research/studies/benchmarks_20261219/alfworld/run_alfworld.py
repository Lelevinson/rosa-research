#!/usr/bin/env python3
"""One model episode on one ALFWorld game, for one system (XM, XE1 or XS0). Spec: ALFWORLD_ADAPTER.md (frozen).

  uv run --no-sync --offline --project <repo> python run_alfworld.py --system XM --model qwen3.5:9b --game <path under valid_unseen> --seed 1 --out DIR

Flow: start the game server, reset the game, build the 12 tools, the system's arm, run the system's own agent loop on the game's opening text,
score with the game's own `won` flag. DIR/trace.jsonl = model requests, tool calls, tokens; DIR/result.json = one summary row.
The 900 s wall limit is the caller's job (run under `timeout 900`).
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent.parent / "task_pool_20261212"
sys.path.insert(0, str(STUDY / "step_a"))
sys.path.insert(0, str(HERE))

import alfworld_arms  # noqa: E402  (puts the base arms' study folders on sys.path)
import run_pilot  # noqa: E402
import run_roboeval  # noqa: E402  (run_model_agent and summarise_trace are reused unchanged)
from alfworld_tools import STEP_BUDGET, AlfworldGame, AlfworldToolKit  # noqa: E402

GAME_ROOT = HERE / "data" / "json_2.1.1" / "valid_unseen"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--system", choices=alfworld_arms.SYSTEMS, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--game", required=True, help="game directory relative to data/json_2.1.1/valid_unseen, as in games_order.json")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    game = AlfworldGame()
    try:
        opening = game.reset(str(GAME_ROOT / args.game))
        request = opening["observation"].strip()
        recorder = run_pilot.Recorder(out / "trace.jsonl")
        kit = AlfworldToolKit(game, recorder, STEP_BUDGET)
        instance_id = f"alfworld/valid_unseen/{args.game.split('/')[0]}"
        arm = alfworld_arms.make_arm(args.system, recorder, dict(env="alfworld", task=dict(id=instance_id, floor=None, request=request), ns="/"), kit)
        recorder.add("episode_start", instance=instance_id, system=args.system, model=args.model, seed=args.seed, temperature=args.temperature,
                     prompt_sha256=run_pilot.prompt_hash(arm.prompt_messages), prompts=arm.prompt_messages, num_ctx=run_pilot.NUM_CTX,
                     num_predict=run_pilot.NUM_PREDICT, max_iterations=run_pilot.MAX_ITERATIONS, step_budget=STEP_BUDGET, ollama=run_pilot.S1.OLLAMA,
                     goal=opening["goal"])
        recorder.add("effective_request", request=request)
        run_pilot.ros2.execute_ros_command = run_pilot.guarded_native(recorder)     # stock write paths stay blocked; only the ALFWorld tools act
        try:
            answer, ending, error = run_roboeval.run_model_agent(args.model, args.temperature, args.seed, arm, recorder, request)
        finally:
            arm.close()
        recorder.add("judge", won=kit.won, steps=kit.steps, invalid_actions=kit.invalid_actions)
        recorder.add("episode_end", answer=answer, error=error, seconds=time.perf_counter() - started)
    finally:
        game.close()
    events = [json.loads(line) for line in (out / "trace.jsonl").read_text().splitlines() if line.strip()]
    summary = run_roboeval.summarise_trace(events)
    namefix_events = [e for e in events if e["kind"] == "handler" and e.get("event") == "namefix"]
    result = dict(instance=instance_id, game=args.game, task_type=args.game.split("-")[0], system=args.system, model=args.model, seed=args.seed,
                  temperature=args.temperature, goal=opening["goal"], ending=ending, error=error, answer=answer,
                  won=kit.won, game_done=kit.done, steps=kit.steps, invalid_actions=kit.invalid_actions, step_budget_used_up=(kit.steps >= STEP_BUDGET and not kit.won),
                  commands=kit.commands, namefix_events=len(namefix_events), namefix_changed=sum(1 for e in namefix_events if e.get("changed")),
                  seconds=round(time.perf_counter() - started, 1), trace_sha256=hashlib.sha256((out / "trace.jsonl").read_bytes()).hexdigest(), **summary)
    (out / "result.json").write_text(json.dumps(result, indent=1, default=str) + "\n")
    return 0 if error is None else 1


if __name__ == "__main__":
    sys.exit(main())
