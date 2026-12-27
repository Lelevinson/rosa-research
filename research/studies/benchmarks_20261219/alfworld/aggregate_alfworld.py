#!/usr/bin/env python3
"""Aggregate an ALFWorld queue run into episodes.csv and tables.json. Plain python3.  Usage: python3 aggregate_alfworld.py <run dir> <out dir>

Primary score = the game's own `won` flag. Only ROUNDS in which all 12 system x model cells have an outcome (finished or killed at the wall limit)
count for the headline tables ("complete rounds": the same games for every system and model). Cells of an incomplete round are listed separately.
A killed episode (wall limit) counts as not won. Token columns come from the model client's usage metadata (input = prompt tokens summed over requests).
"""
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

run_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
out_dir.mkdir(parents=True, exist_ok=True)
plan = json.loads((run_dir / "plan.json").read_text())
rows = []
for cell in plan["cells"]:
    d = run_dir / cell["id"]
    base = dict(cell=cell["id"], system=cell["system"], model=cell["model"], rank=cell["rank"], round=cell["round"], task_type=cell["task_type"])
    if (d / "result.json").exists():
        r = json.loads((d / "result.json").read_text())
        base.update(outcome="finished", won=bool(r["won"]), steps=r["steps"], invalid_actions=r["invalid_actions"], ending=r["ending"], error=r["error"],
                    model_requests=r["model_requests"], input_tokens=r["input_tokens"], output_tokens=r["output_tokens"], seconds=r["seconds"],
                    step_budget_used_up=r["step_budget_used_up"], namefix_events=r.get("namefix_events"), namefix_changed=r.get("namefix_changed"),
                    tool_errors_returned=r["tool_errors_returned"], task_tool_calls=r["task_tool_calls"], finish_tool_used=(r["ending"] == "final_answer"))
    elif (d / "episode_timeout.json").exists():
        base.update(outcome="episode_timeout", won=False, steps=None, invalid_actions=None, ending="killed_at_900s", error=None, model_requests=None,
                    input_tokens=None, output_tokens=None, seconds=900.0)
    else:
        base.update(outcome="not_run", won=None)
    rows.append(base)
fields = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("cell", "system", "model", "rank", "round", "task_type"), k))
with (out_dir / "episodes.csv").open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

per_round = defaultdict(list)
for r in rows:
    per_round[r["round"]].append(r)
complete = sorted(k for k, v in per_round.items() if all(x["outcome"] != "not_run" for x in v))
done_rows = [r for r in rows if r["round"] in complete]


def mean(values):
    values = [v for v in values if v is not None]
    return round(statistics.mean(values), 1) if values else None


def table(key_fn):
    groups = defaultdict(list)
    for r in done_rows:
        groups[key_fn(r)].append(r)
    out = {}
    for name, g in sorted(groups.items()):
        out[name] = dict(n=len(g), won=sum(bool(r["won"]) for r in g), win_rate=round(sum(bool(r["won"]) for r in g) / len(g), 3), timeouts=sum(r["outcome"] == "episode_timeout" for r in g),
                         errors=sum(1 for r in g if r.get("error")), steps_mean=mean(r["steps"] for r in g), invalid_actions_mean=mean(r["invalid_actions"] for r in g),
                         model_requests_mean=mean(r["model_requests"] for r in g), input_tokens_mean=mean(r["input_tokens"] for r in g), output_tokens_mean=mean(r["output_tokens"] for r in g),
                         input_tokens_total=sum(r["input_tokens"] or 0 for r in g), output_tokens_total=sum(r["output_tokens"] or 0 for r in g),
                         seconds_mean=mean(r["seconds"] for r in g), finish_tool_used=sum(bool(r.get("finish_tool_used")) for r in g),
                         step_budget_used_up=sum(bool(r.get("step_budget_used_up")) for r in g))
    return out


tables = dict(complete_rounds=complete, games_per_cell=len(complete) * 6, system_x_model=table(lambda r: f"{r['system']} | {r['model']}"), system=table(lambda r: r["system"]),
              model=table(lambda r: r["model"]), task_type_x_system=table(lambda r: f"{r['task_type']} | {r['system']}"),
              incomplete_cells_finished=sum(1 for r in rows if r["round"] not in complete and r["outcome"] != "not_run"),
              namefix_events_total=sum(r.get("namefix_events") or 0 for r in done_rows), namefix_changed_total=sum(r.get("namefix_changed") or 0 for r in done_rows))
(out_dir / "tables.json").write_text(json.dumps(tables, indent=1))
print("complete rounds:", complete, "games per cell:", len(complete) * 6)
for name, t in tables["system_x_model"].items():
    print(name, {k: t[k] for k in ("n", "won", "steps_mean", "timeouts", "errors", "input_tokens_mean", "output_tokens_mean")})
for name, t in tables["system"].items():
    print("ALL MODELS", name, {k: t[k] for k in ("n", "won", "win_rate")})
