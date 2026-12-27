#!/usr/bin/env python3
"""One model episode on one hybrid RoboEval instance, for one system (XM, XE1 or XS0).

  source /opt/ros/jazzy/setup.bash; export ROS_DOMAIN_ID=141 ROS_LOCALHOST_ONLY=1 GZ_PARTITION=rosa_house_<marker>
  uv run --no-sync --offline --project <repo> python run_roboeval.py --system XM --model qwen3.5:9b \\
      --family GrilledCheese --state 0 --paraphrase 0 --seed 1 --out DIR

Needs the headless house stack (../hybrid/house_stack.py start). Flow: return the robot to START (setup, not part of the episode) ->
build HybridWorld for (family, state) -> one RoboEvalToolKit -> the system's arm -> the system's own agent loop on the RoboEval
paraphrase text -> score: RoboEval's unmodified checker, the supplementary check (separate column), Gazebo truth for arrivals
and the final position. Trace: DIR/trace.jsonl (model requests, tool calls, errors, tokens, Ollama timing fields as returned
by the model client); DIR/result.json (one summary row).
The episode wall limit (Stage 3 uses 900 s) is the caller's job: run this script under `timeout 900`.
"""
import argparse
import collections
import contextlib
import copy
import io
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(STUDY / "hybrid"))

import roboeval_arms  # noqa: E402  (puts the base arms' study folders on sys.path)
import run_pilot  # noqa: E402
from roboeval_tools import RoboEvalToolKit  # noqa: E402
import hybrid_runtime as H  # noqa: E402
import supplementary_checks  # noqa: E402
import waypoints  # noqa: E402
from task_locations import TASK_LOCATIONS  # noqa: E402
from witness import setup_at_start  # noqa: E402

OLLAMA_FIELDS = ("total_duration", "load_duration", "prompt_eval_count", "prompt_eval_duration", "eval_count", "eval_duration")


def run_model_agent(model_name, temperature, seed, arm, recorder, request):
    """Same code as stage3_nav2_20261124/run_nav.py run_model_agent (copied): the system's own loop on the request. Returns (answer, ending, error)."""
    try:
        base = run_pilot.build_chat_model(model_name, temperature, seed)
        traced = run_pilot.ArmTracedModel(holder={"model": base}, recorder=recorder, options={}, arm=arm)
        agent = run_pilot.PilotROSA(traced, arm)
        result = agent._ROSA__executor.invoke({"input": request, "chat_history": []}, config={"callbacks": [run_pilot.ToolRecorder(recorder)]})
        done = getattr(arm, "final_done", False)
        return (getattr(arm, "final_answer", None) if done else result["output"]), ("final_answer" if done else "text"), None
    except Exception as failure:  # noqa: BLE001  recorded, never hidden
        return None, "no_answer", repr(failure)


def summarise_trace(events):
    usage = [e.get("usage") or {} for e in events if e["kind"] == "model_end"]
    ollama = {field: 0 for field in OLLAMA_FIELDS}
    present = 0
    for e in events:
        if e["kind"] == "model_end":
            meta = e.get("response_metadata") or {}
            if all(field in meta for field in OLLAMA_FIELDS):
                present += 1
            for field in OLLAMA_FIELDS:
                ollama[field] += meta.get(field) or 0
    task_calls = [e for e in events if e["kind"] == "task_tool_call"]
    return dict(
        model_requests=sum(e["kind"] == "model_end" for e in events), model_errors=sum(e["kind"] == "model_error" for e in events),
        input_tokens=sum(u.get("input_tokens", 0) for u in usage), output_tokens=sum(u.get("output_tokens", 0) for u in usage),
        ollama_fields_present_in_requests=present, ollama_totals_ns_or_counts=ollama,
        tool_calls_all=sum(e["kind"] == "tool_start" for e in events), task_tool_calls=len(task_calls),
        task_tool_calls_failed=sum(1 for e in task_calls if not e["ok"]),
        task_tool_counts={name: sum(1 for e in task_calls if e["tool"] == name) for name in sorted({e["tool"] for e in task_calls})},
        tool_errors_returned=sum(e["kind"] == "tool_error_returned" for e in events),
        handler_events={name: sum(1 for e in events if e["kind"] == "handler" and e.get("event") == name)
                        for name in sorted({e.get("event") for e in events if e["kind"] == "handler"})},
        native_ops=sum(e["kind"] == "ros_start" for e in events))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--system", choices=roboeval_arms.SYSTEMS, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--family", required=True, help="RoboEval task name, for example GrilledCheese")
    parser.add_argument("--state", type=int, required=True)
    parser.add_argument("--paraphrase", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    pool = json.loads((STUDY / "pool" / "roboeval" / f"{args.family}.json").read_text())
    request = pool["prompts"][args.paraphrase]
    instance_id = f"roboeval/{args.family}/p{args.paraphrase}/s{args.state}"
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    nav = H.GazeboNavigator()
    nav.wait_until_ready()
    setup, setup_seconds = setup_at_start(nav)
    if not setup["ok"]:
        (out / "result.json").write_text(json.dumps(dict(instance=instance_id, system=args.system, ending_class="pre_start_failure", reason="could not reach START", setup=setup)))
        return 2
    world = H.HybridWorld(args.family, args.state, nav)
    budget = pool["call_budget_expected_timeout_states"] if world.expects_timeout else pool["call_budget"]
    recorder = run_pilot.Recorder(out / "trace.jsonl")
    kit = RoboEvalToolKit(world, recorder, budget)
    arm = roboeval_arms.make_arm(args.system, recorder, dict(env="roboeval_pool", task=dict(id=instance_id, floor=None, request=request), ns="/"), kit)
    recorder.add("episode_start", instance=instance_id, system=args.system, model=args.model, seed=args.seed, temperature=args.temperature,
                 prompt_sha256=run_pilot.prompt_hash(arm.prompt_messages), prompts=arm.prompt_messages, num_ctx=run_pilot.NUM_CTX,
                 num_predict=run_pilot.NUM_PREDICT, max_iterations=run_pilot.MAX_ITERATIONS, call_budget=budget, setup_seconds=setup_seconds,
                 expects_timeout=world.expects_timeout, ollama=run_pilot.S1.OLLAMA)
    recorder.add("effective_request", request=request)
    run_pilot.ros2.execute_ros_command = run_pilot.guarded_native(recorder)     # stock write paths stay blocked; only the task tools act
    try:
        answer, ending, error = run_model_agent(args.model, args.temperature, args.seed, arm, recorder, request)
    finally:
        arm.close()
    # ---- scoring: RoboEval's checker (unmodified), the supplementary check, Gazebo truth
    time.sleep(0.5)
    # Reporting rule (identical for all systems, owner decision 2026-12-12; hybrid_runtime.REPORT_LOCATION): the final answer counts as a `say`
    # when the robot is at the place where the task expects its report. Both verdicts are recorded as separate columns.
    initial_state = lambda: copy.deepcopy(H.load_task(args.family).tests[args.state]["state"])  # noqa: E731
    rule_trace, rule_applied = world.report_trace(answer)
    roboeval_passed = world.check()
    roboeval_passed_with_rule = world.check_trace(rule_trace)
    supplementary = supplementary_checks.check(args.family, args.state, initial_state(), world)
    supplementary_with_rule = supplementary_checks.check(args.family, args.state, initial_state(), world, trace=rule_trace)
    tx, ty = nav.truth_xy()
    ax, ay, _ = waypoints.ANCHORS[TASK_LOCATIONS[args.family][world.state.robot_location]]
    final_distance = round(((tx - ax) ** 2 + (ty - ay) ** 2) ** 0.5, 3)
    final_consistent = final_distance <= H.ARRIVAL_TOLERANCE_M
    failed = world.failed_calls()
    # which sub-checks of RoboEval's own checker failed (its VERBOSE printout, unmodified code), raw trace and rule trace; for failure analysis only
    def checker_printout(trace):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            H.load_task(args.family).tests[args.state]["test"](trace, VERBOSE=True)
        return buffer.getvalue()
    printout_raw, printout_rule = checker_printout(list(world.trace)), checker_printout(rule_trace)
    nav_statuses = collections.Counter(e["nav"]["nav_status"] for e in world.events if e.get("nav"))
    recorder.add("judge", roboeval_checker_passed=roboeval_passed, roboeval_checker_passed_with_rule=roboeval_passed_with_rule,
                 reporting_rule_applied=rule_applied, report_location=world.report_location(), supplementary=supplementary,
                 supplementary_with_rule=supplementary_with_rule, final_distance_m=final_distance)
    recorder.add("episode_end", answer=answer, error=error, seconds=time.perf_counter() - started)
    nav.close()
    events = [json.loads(line) for line in (out / "trace.jsonl").read_text().splitlines() if line.strip()]
    summary = summarise_trace(events)
    result = dict(instance=instance_id, system=args.system, model=args.model, seed=args.seed, temperature=args.temperature, family=args.family,
                  state=args.state, paraphrase=args.paraphrase, ending=ending, error=error, answer=answer,
                  reporting_rule_applied=rule_applied, report_location=world.report_location(),
                  roboeval_checker_passed=roboeval_passed, roboeval_checker_passed_with_rule=roboeval_passed_with_rule,
                  supplementary_applicable=supplementary["applicable"], supplementary_passed=supplementary["passed"], supplementary_detail=supplementary["detail"],
                  supplementary_passed_with_rule=supplementary_with_rule["passed"], supplementary_detail_with_rule=supplementary_with_rule["detail"],
                  final_symbolic_location=world.state.robot_location, final_truth_xy=[round(tx, 3), round(ty, 3)],
                  final_distance_to_anchor_m=final_distance, final_position_consistent=final_consistent,
                  go_to_arrivals=sum(1 for e in world.events if e["tool"] == "go_to" and e["ok"]), failed_task_calls=len(failed),
                  nav_status_counts=dict(nav_statuses), call_budget_exhausted=kit.budget_exhausted,
                  checker_printout_raw=printout_raw, checker_printout_with_rule=printout_rule,
                  failed_call_details=[dict(tool=e["tool"], args=e["args"], error=e["error"]) for e in failed[:10]],
                  checked_trace=[[e.element_name, e.value1, e.value2] for e in rule_trace],
                  # combined convenience flags: RoboEval verdict, supplementary not False, final position consistent, no harness error
                  scored_pass=bool(roboeval_passed and supplementary["passed"] is not False and final_consistent and error is None),
                  scored_pass_with_rule=bool(roboeval_passed_with_rule and supplementary_with_rule["passed"] is not False and final_consistent and error is None),
                  seconds=round(time.perf_counter() - started, 1), setup_seconds=setup_seconds, trace_sha256=hashlib.sha256((out / "trace.jsonl").read_bytes()).hexdigest(),
                  **summary)
    (out / "result.json").write_text(json.dumps(result, indent=1, default=str) + "\n")
    return 0 if error is None else 1


if __name__ == "__main__":
    sys.exit(main())
