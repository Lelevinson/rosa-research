#!/usr/bin/env python3
"""Recount for the unified table. NO model runs, no GPU, no existing result or report is changed. Plain python3.  Output: unified_table.json, recount_checks.json.

METHOD (identical for every task set): the frozen Stage 1 analyser's own `bootstrap` function (final_exam_draft_20261118/freeze_package_20261121/analyze_primary.py,
sha256 8b18afc2...; imported, not copied): a cluster bootstrap over TASKS (a task carries all its models and seeds), 10,000 draws, Python random.Random(20261122), 95% percentile
interval; difference = (supported primary - supported baseline) / pairs in points; token ratio = total (input + output) tokens of the primary over the baseline on the same pairs.
SOURCES: RoboEval symbolic, ALFWorld and Stage 3 are RECOUNTED here from local per-episode data. Stage 1 (lab, laptop) and Stage 2 (lab) are NOT recountable here: their per-task rows exist only in
the held-out custody / on the lab host; the published aggregates (look.json files, produced with the same frozen analyser) are read, not recomputed.
"""
import csv
import importlib.util
import json
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
ROOT = STUDIES.parent.parent
ANALYSER = STUDIES / "final_exam_draft_20261118/freeze_package_20261121/analyze_primary.py"
EXPECTED_SHA = "8b18afc2e3a57196b3c0340636503f5d26646a31ea3520ea646f08cd31b21bf3"
assert hashlib.sha256(ANALYSER.read_bytes()).hexdigest() == EXPECTED_SHA, "frozen analyser changed"
spec = importlib.util.spec_from_file_location("analyze_primary", ANALYSER)
AP = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AP)
DRAWS, SEED = 10000, 20261122


def to_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def compare(pairs):
    """pairs: list of (task_key, primary_row, baseline_row); rows are dicts with supported, input_tokens, output_tokens."""
    r = AP.bootstrap(pairs, DRAWS, SEED)
    n = r["pairs"]
    return dict(pairs=n, tasks=r["tasks"], success_primary=r["supported_primary"], success_baseline=r["supported_baseline"],
                pct_primary=100 * r["supported_primary"] / n, pct_baseline=100 * r["supported_baseline"] / n,
                diff_points=r["difference_points"], diff_interval=list(r["difference_interval"]),
                token_ratio=r["token_ratio"], ratio_interval=list(r["ratio_interval"]), tokens_primary=r["tokens_primary"], tokens_baseline=r["tokens_baseline"])


def row(success, input_tokens, output_tokens):
    return dict(supported=bool(success), input_tokens=to_int(input_tokens), output_tokens=to_int(output_tokens))


out, checks = {}, {}

# ---- RoboEval symbolic, development half: task = instance (family, state, paraphrase) = 21; pair = (instance, model), seed 1; success = RoboEval checker with the reporting rule (primary, P1)
rows = list(csv.DictReader(open(STUDIES / "benchmarks_20261219/roboeval_symbolic/results/symbolic_dev_run/episodes.csv")))
by = {}
for r in rows:
    by[(r["system"], (r["family"], r["state"], r["paraphrase"]), r["model"], r["seed"])] = row(r["roboeval_rule"] == "True", r["input_tokens"], r["output_tokens"])
cells = sorted({k[1:] for k in by})
assert len(cells) == 84 and len({c[0] for c in cells}) == 21
for name, base in (("vs_XE1", "XE1"), ("vs_XS0", "XS0")):
    pairs = [(c[0], by[("XM",) + c], by[(base,) + c]) for c in cells]
    out.setdefault("RoboEval symbolic (dev half)", {})[name] = compare(pairs)
checks["roboeval_pass_counts_by_system_published_19_15_18"] = {s: sum(v["supported"] for k, v in by.items() if k[0] == s) for s in ("XM", "XE1", "XS0")}

# ---- ALFWorld: task = game (108); pair = (game, model), seed 1; success = the game's own `won`; complete rounds 1-18 only
rows = [r for r in csv.DictReader(open(STUDIES / "benchmarks_20261219/alfworld/results/alfworld_main_18_rounds/episodes.csv")) if r["outcome"] != "not_run"]
by = {}
for r in rows:
    by[(r["system"], r["rank"], r["model"])] = row(r["won"] == "True", r["input_tokens"], r["output_tokens"])
cells = sorted({k[1:] for k in by})
assert len(cells) == 432 and len({c[0] for c in cells}) == 108
for name, base in (("vs_XE1", "XE1"), ("vs_XS0", "XS0")):
    pairs = [(c[0], by[("XM",) + c], by[(base,) + c]) for c in cells]
    out.setdefault("ALFWorld (108 games)", {})[name] = compare(pairs)
checks["alfworld_wins_by_system_published_74_90_83"] = {s: sum(v["supported"] for k, v in by.items() if k[0] == s) for s in ("XM", "XE1", "XS0")}

# ---- Stage 3 Nav2: task = T01..; unit = (seed, model, task); success = primary success under the Codex labels (owner-approved scoring, no text); timeouts count as not successful (no tokens);
#      the 2 post-start oracle-loss cells are UNSCORED: their units (all three systems) leave the paired set -> 70 complete units, as in the published paired analysis
S3 = ROOT / "research-stage3-placeholder"
S3 = Path("<REPO>/research/studies/stage3_nav2_20261124/results/real_run_scoring/per_cell.csv")
rows = list(csv.DictReader(open(S3)))
lost_units = {(r["seed"], r["model"], r["task"]) for r in rows if r["ending_class"] == "post_start_oracle_loss"}
by = {}
for r in rows:
    unit = (r["seed"], r["model"], r["task"])
    if unit in lost_units:
        continue
    by[(r["system"], unit)] = row(r["codex_success"] == "True", r["input_tokens"], r["output_tokens"])
units = sorted({k[1] for k in by})
for name, base in (("vs_XE1", "XE1"), ("vs_XS0", "XS0")):
    pairs = [(u[2], by[("XM", u)], by[(base, u)]) for u in units]
    out.setdefault("Stage 3 Nav2 (laptop)", {})[name] = compare(pairs)
checks["stage3_units_published_70"] = len(units)
checks["stage3_success_in_the_70_units_by_system_published_diffs_-0.014_and_+0.314"] = {s: sum(v["supported"] for k, v in by.items() if k[0] == s) for s in ("XM", "XE1", "XS0")}
checks["stage3_scored_cell_success_published_55_55_32"] = {s: sum(r["codex_success"] == "True" for r in rows if r["system"] == s) for s in ("XM", "XE1", "XS0")}

# ---- published sets (read, not recomputed)
def pub(d):
    return dict(pairs=d["pairs"], tasks=d["tasks"], success_primary=d["supported_primary"], success_baseline=d["supported_baseline"],
                pct_primary=100 * d["supported_primary"] / d["pairs"], pct_baseline=100 * d["supported_baseline"] / d["pairs"], diff_points=d["difference_points"],
                diff_interval=d["difference_interval"], token_ratio=d["token_ratio"], ratio_interval=d["ratio_interval"], tokens_primary=d["tokens_primary"], tokens_baseline=d["tokens_baseline"])
lab = json.loads((STUDIES / "stage1_lab_tier1_look_20261124/look.json").read_text())
laptop = json.loads((STUDIES / "stage1_laptop_tier1_look_20261124/look.json").read_text())
cross = json.loads((STUDIES / "stage1_lab_crosstier_look_20261126/look.json").read_text())
s2 = json.loads((STUDIES / "stage2_lab_look_20261124/look.json").read_text())
out["Stage 1 lab (published)"] = {"vs_XE1": pub(lab["results"]["all"]["primary"]["primary_comparison"]), "vs_XS0": pub(cross["comparisons"]["c1"]["primary_comparison"])}
out["Stage 1 laptop (published)"] = {"vs_XE1": pub(laptop["results"]["all"]["primary"]["primary_comparison"]), "vs_XS0": None}
out["Stage 2 turtlesim lab (published)"] = {"vs_XE1": pub(s2["comparisons"]["XM_vs_XE1"]["results"]["primary"]["primary_comparison"]),
                                           "vs_XS0": pub(s2["comparisons"]["XM_vs_XS0"]["results"]["primary"]["primary_comparison"])}
(HERE / "unified_table.json").write_text(json.dumps(out, indent=1))
(HERE / "recount_checks.json").write_text(json.dumps(checks, indent=1))
for name, v in out.items():
    for k, c in v.items():
        if c:
            print(f"{name:36s} {k:7s} pairs {c['pairs']:4d} tasks {c['tasks']:3d} | XM {c['pct_primary']:5.1f}% vs {c['pct_baseline']:5.1f}% | diff {c['diff_points']:+6.2f} ({c['diff_interval'][0]:+.2f} to {c['diff_interval'][1]:+.2f}) | tokens {c['token_ratio']:.3f} ({c['ratio_interval'][0]:.3f} to {c['ratio_interval'][1]:.3f})")
print(json.dumps(checks, indent=1))
