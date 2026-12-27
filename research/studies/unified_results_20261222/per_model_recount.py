#!/usr/bin/env python3
"""Per-model recount for RoboEval symbolic (dev half) and ALFWorld (108 games). Saved data only; no model run; no existing file changed. Plain python3.
Writes PER_MODEL_BENCHMARKS.md (tables + checks) and per_model_checks.json."""
import csv, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
S = HERE.parent / "benchmarks_20261219"
MODELS = ["lfm3:1.7b", "bonsai-2:4b", "qwen3.5:9b", "gpt-oss:20b"]
SYSTEMS = [("XM", "ROSA-Lite"), ("XE1", "ROSA-tuned"), ("XS0", "original ROSA")]

def load(path, success_col, keep=lambda r: True):
    cell = {}
    for r in csv.DictReader(open(path)):
        if r["outcome"] == "not_run" or not keep(r):
            continue
        k = (r["system"], r["model"])
        c = cell.setdefault(k, dict(n=0, wins=0, tokens=0))
        c["n"] += 1
        c["wins"] += r[success_col] == "True"
        c["tokens"] += int(float(r["input_tokens"] or 0))
    return cell

def table(cell, per_model_n):
    head = "| Model | " + " | ".join(f"{label}: successes (%)" + " | " + f"{label}: input tokens total (mean per episode)" for _, label in SYSTEMS) + " |"
    lines = [head, "|---|" + "---|---|" * len(SYSTEMS)]
    for m in MODELS + ["TOTAL"]:
        parts = []
        for s, _ in SYSTEMS:
            c = [cell[(s, x)] for x in MODELS] if m == "TOTAL" else [cell[(s, m)]]
            n, w, t = sum(x["n"] for x in c), sum(x["wins"] for x in c), sum(x["tokens"] for x in c)
            parts.append(f"{w} of {n} ({100 * w / n:.1f}%) | {t:,} ({t / n:,.0f})")
        lines.append(f"| **{m}** | " + " | ".join(parts) + " |" if m == "TOTAL" else f"| {m} | " + " | ".join(parts) + " |")
    return "\n".join(lines)

rob = load(S / "roboeval_symbolic/results/symbolic_dev_run/episodes.csv", "roboeval_rule")
alf = load(S / "alfworld/results/alfworld_main_18_rounds/episodes.csv", "won")
assert all(rob[(s, m)]["n"] == 21 for s, _ in SYSTEMS for m in MODELS)
assert all(alf[(s, m)]["n"] == 108 for s, _ in SYSTEMS for m in MODELS)

checks = {}
# published: ALFWorld tables.json (exact), RoboEval tables.json (pass_with_rule exact; input_tokens_mean rounded to 0.1) and the report totals (rounded to 3 digits)
at = json.loads((S / "alfworld/results/alfworld_main_18_rounds/tables.json").read_text())
rt = json.loads((S / "roboeval_symbolic/results/symbolic_dev_run/tables.json").read_text())
mismatch = []
for s, _ in SYSTEMS:
    for m in MODELS:
        a = at["system_x_model"][f"{s} | {m}"]
        if (a["won"], a["input_tokens_total"] if "input_tokens_total" in a else None) != (alf[(s, m)]["wins"], alf[(s, m)]["tokens"]):
            mismatch.append(("alfworld", s, m, a["won"], a.get("input_tokens_total"), alf[(s, m)]["wins"], alf[(s, m)]["tokens"]))
        r = rt["system_x_model"][f"{s} | {m}"]
        if r["pass_with_rule"] != rob[(s, m)]["wins"]:
            mismatch.append(("roboeval passes", s, m, r["pass_with_rule"], rob[(s, m)]["wins"]))
        if abs(r["input_tokens_mean"] * 21 - rob[(s, m)]["tokens"]) > 21 * 0.05 + 1:
            mismatch.append(("roboeval tokens vs table mean", s, m, r["input_tokens_mean"] * 21, rob[(s, m)]["tokens"]))
pub_alf_sys = {"XM": (74, 31257328), "XE1": (90, 71710364), "XS0": (83, 53443721)}     # RESULTS_ALFWORLD.md / earlier summary
pub_rob_sys = {"XM": (19, 5.39e6), "XE1": (15, 8.07e6), "XS0": (18, 8.86e6)}            # REPORT_ROBOEVAL_SYMBOLIC.md (tokens rounded to 3 digits)
for s, _ in SYSTEMS:
    w = sum(alf[(s, m)]["wins"] for m in MODELS); t = sum(alf[(s, m)]["tokens"] for m in MODELS)
    if (w, t) != pub_alf_sys[s]:
        mismatch.append(("alfworld system total", s, pub_alf_sys[s], (w, t)))
    w = sum(rob[(s, m)]["wins"] for m in MODELS); t = sum(rob[(s, m)]["tokens"] for m in MODELS)
    if w != pub_rob_sys[s][0] or abs(t - pub_rob_sys[s][1]) > 0.005e6:
        mismatch.append(("roboeval system total", s, pub_rob_sys[s], (w, t)))
checks["mismatches"] = mismatch
checks["roboeval_system_totals"] = {s: (sum(rob[(s, m)]["wins"] for m in MODELS), sum(rob[(s, m)]["tokens"] for m in MODELS)) for s, _ in SYSTEMS}
checks["alfworld_system_totals"] = {s: (sum(alf[(s, m)]["wins"] for m in MODELS), sum(alf[(s, m)]["tokens"] for m in MODELS)) for s, _ in SYSTEMS}
(HERE / "per_model_checks.json").write_text(json.dumps(checks, indent=1))
(HERE / "_rob_table.md").write_text(table(rob, 21) + "\n")
(HERE / "_alf_table.md").write_text(table(alf, 108) + "\n")
print(json.dumps(checks, indent=1)); print(table(rob, 21)); print(); print(table(alf, 108))
