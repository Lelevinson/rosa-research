#!/usr/bin/env python3
"""Per-model tables for Stage 1 (lab), Stage 2 turtlesim (lab) and Stage 3 Nav2. Saved aggregates only; no model run; no existing file changed. Plain python3.
Stage 1 and Stage 2: ONLY the per-model aggregates of the published look.json files are read (no per-task row, trace or task text). Whatever they do not contain is "not available".
Stage 3: the numeric columns system, model, input_tokens, codex_success, ending_class of the owner-approved scoring file per_cell.csv (no task text; the task label column is not read).
Writes per_model_stages_checks.json and the tables that PER_MODEL_STAGES.md embeds."""
import csv, json, re, statistics
from pathlib import Path
HERE = Path(__file__).resolve().parent
ST = HERE.parent
MODELS = ["lfm3:1.7b", "bonsai-2:4b", "qwen3.5:9b", "gpt-oss:20b"]
NA = "not available"
mismatch, out = [], {}

def load(name):
    return json.loads((ST / name / "look.json").read_text())

def pm_from(comp):
    return comp["per_model_secondary"] if "per_model_secondary" in comp else comp["per_model"]

# ---------------- Stage 1 lab: EX-M and E1 from the tier-1 look; S0 (and the EX-M cells paired with it) from the cross-tier look c1
t1 = load("stage1_lab_tier1_look_20261124")["results"]["all"]["primary"]
c1 = load("stage1_lab_crosstier_look_20261126")["comparisons"]["c1"]
s1 = {"pairs_note": "tier-1 look (EX-M vs E1): 879 pairs; cross-tier look (EX-M vs S0): 873 pairs; the two looks drop different pairs",
      "tier1": pm_from(t1), "cross": pm_from(c1), "tier1_total": t1["primary_comparison"], "cross_total": c1["primary_comparison"]}
for key in ("tier1", "cross"):
    tot = s1[key + "_total"]
    for field in ("pairs", "supported_primary", "supported_baseline", "tokens_primary", "tokens_baseline"):
        if sum(s1[key][m][field] for m in MODELS) != tot[field]:
            mismatch.append(("stage1", key, field, sum(s1[key][m][field] for m in MODELS), tot[field]))
out["stage1"] = s1

# ---------------- Stage 2 lab
j2 = load("stage2_lab_look_20261124")["comparisons"]
s2 = {}
for name in ("XM_vs_XE1", "XM_vs_XS0"):
    p = j2[name]["results"]["primary"]
    s2[name] = dict(per_model=pm_from(p), total=p["primary_comparison"])
    for field in ("pairs", "supported_primary", "supported_baseline", "tokens_primary", "tokens_baseline"):
        if sum(s2[name]["per_model"][m][field] for m in MODELS) != s2[name]["total"][field]:
            mismatch.append(("stage2", name, field, sum(s2[name]["per_model"][m][field] for m in MODELS), s2[name]["total"][field]))
out["stage2"] = s2
# every per-model line: the stored difference and token ratio must follow from the stored counts
def consistent(label, d):
    if abs(100 * (d["supported_primary"] - d["supported_baseline"]) / d["pairs"] - d["difference_points"]) > 1e-9 or abs(d["tokens_primary"] / d["tokens_baseline"] - d["token_ratio"]) > 1e-9:
        mismatch.append(("counts do not reproduce stored difference/ratio", label))
for key in ("tier1", "cross"):
    for m in MODELS:
        consistent(("stage1", key, m), s1[key][m])
for name in s2:
    for m in MODELS:
        consistent(("stage2", name, m), s2[name]["per_model"][m])

# ---------------- Stage 3: per cell (run) from per_cell.csv, scored cells (as in the published tables)
path = Path("<REPO>/research/studies/stage3_nav2_20261124/results/real_run_scoring/per_cell.csv")
all_rows = list(csv.DictReader(open(path)))
rows = [r for r in all_rows if r["ending_class"] == "scored"]            # successes: scored cells, as in the published by-model table
assert len(rows) == 212
token_rows = [r for r in all_rows if r["input_tokens"] != ""]            # tokens: every run that has token data (the 2 wall-limit timeouts have none); this reproduces the published medians
assert len(token_rows) == 214
s3 = {}
for system in ("XM", "XE1", "XS0"):
    for model in MODELS + ["TOTAL"]:
        sel = [r for r in rows if r["system"] == system and (model == "TOTAL" or r["model"] == model.replace(":", "_").replace(".", "_"))]
        tsel = [r for r in token_rows if r["system"] == system and (model == "TOTAL" or r["model"] == model.replace(":", "_").replace(".", "_"))]
        tokens = [int(r["input_tokens"]) for r in tsel]
        scored_tokens = [int(r["input_tokens"]) for r in sel]
        s3[(system, model)] = dict(n=len(sel), wins=sum(r["codex_success"] == "True" for r in sel), n_token_runs=len(tsel), mean=statistics.mean(tokens), median=statistics.median(tokens),
                                   total=sum(tokens), median_scored_only=statistics.median(scored_tokens), mean_scored_only=statistics.mean(scored_tokens))
out["stage3"] = {f"{k[0]}|{k[1]}": v for k, v in s3.items()}
text = (ST / "stage3_nav2_20261124/STAGE3_REAL_RUN_RESULTS.md").read_text()
block = text.split("## By model x system.")[1].split("```")[0].split("\n", 1)[1]
for line in block.splitlines():
    m = re.match(r"(\w+?)_(\w+): XM (\d+)/\d+ of (\d+) \| XE1 (\d+)/\d+ of (\d+) \| XS0 (\d+)/\d+ of (\d+)", line)
    if m:
        model = {"bonsai-2_4b": "bonsai-2:4b", "gpt-oss_20b": "gpt-oss:20b", "lfm3_1_7b": "lfm3:1.7b", "qwen3_5_9b": "qwen3.5:9b"}[m.group(1) + "_" + m.group(2)]
        g = [int(x) for x in m.groups()[2:]]
        for system, (w, n) in zip(("XM", "XE1", "XS0"), ((g[0], g[1]), (g[2], g[3]), (g[4], g[5]))):
            c = s3[(system, model)]
            if (c["wins"], c["n"]) != (w, n):
                mismatch.append(("stage3 per model", system, model, (w, n), (c["wins"], c["n"])))
pub_med = {"XM": 19814, "XE1": 44355, "XS0": 50868}
pub_tot = {"XM": (55, 70), "XE1": (55, 70), "XS0": (32, 72)}
for system in ("XM", "XE1", "XS0"):
    c = s3[(system, "TOTAL")]
    if c["median"] != pub_med[system]:
        mismatch.append(("stage3 median input tokens", system, pub_med[system], c["median"]))
    if (c["wins"], c["n"]) != pub_tot[system]:
        mismatch.append(("stage3 system total", system, pub_tot[system], (c["wins"], c["n"])))
out["mismatches"] = mismatch
(HERE / "per_model_stages_checks.json").write_text(json.dumps(out, indent=1, default=str))

def pct(w, n): return f"{w} of {n} ({100 * w / n:.1f}%)"
def md(lines): return "\n".join(lines)
# ---- Stage 1 table
rows1 = ["| Model | ROSA-Lite vs ROSA-tuned look: ROSA-Lite successes | ROSA-tuned successes | total tokens ROSA-Lite / ROSA-tuned (mean per run) | ROSA-Lite (cross-tier pairs) successes | original ROSA successes | total tokens ROSA-Lite / original ROSA (mean per run) |", "|---|---|---|---|---|---|---|"]
for m in MODELS + ["TOTAL"]:
    a = s1["tier1_total"] if m == "TOTAL" else s1["tier1"][m]; b = s1["cross_total"] if m == "TOTAL" else s1["cross"][m]
    rows1.append(f"| {'**TOTAL**' if m == 'TOTAL' else m} | {pct(a['supported_primary'], a['pairs'])} | {pct(a['supported_baseline'], a['pairs'])} | {a['tokens_primary']:,} ({a['tokens_primary'] / a['pairs']:,.0f}) / {a['tokens_baseline']:,} ({a['tokens_baseline'] / a['pairs']:,.0f}) | "
                 f"{pct(b['supported_primary'], b['pairs'])} | {pct(b['supported_baseline'], b['pairs'])} | {b['tokens_primary']:,} ({b['tokens_primary'] / b['pairs']:,.0f}) / {b['tokens_baseline']:,} ({b['tokens_baseline'] / b['pairs']:,.0f}) |")
# ---- Stage 2 table
rows2 = ["| Model | ROSA-Lite successes | ROSA-tuned successes | original ROSA successes | total tokens ROSA-Lite (mean per run) | ROSA-tuned | original ROSA |", "|---|---|---|---|---|---|---|"]
for m in MODELS + ["TOTAL"]:
    a = s2["XM_vs_XE1"]["total"] if m == "TOTAL" else s2["XM_vs_XE1"]["per_model"][m]
    b = s2["XM_vs_XS0"]["total"] if m == "TOTAL" else s2["XM_vs_XS0"]["per_model"][m]
    assert a["pairs"] == b["pairs"] and a["supported_primary"] == b["supported_primary"] and a["tokens_primary"] == b["tokens_primary"], "ROSA-Lite differs between the two comparisons"
    n = a["pairs"]
    rows2.append(f"| {'**TOTAL**' if m == 'TOTAL' else m} | {pct(a['supported_primary'], n)} | {pct(a['supported_baseline'], n)} | {pct(b['supported_baseline'], n)} | {a['tokens_primary']:,} ({a['tokens_primary'] / n:,.0f}) | {a['tokens_baseline']:,} ({a['tokens_baseline'] / n:,.0f}) | {b['tokens_baseline']:,} ({b['tokens_baseline'] / n:,.0f}) |")
# ---- Stage 3 table
rows3 = ["| Model | " + " | ".join(f"{label}: successes | {label}: input tokens per run, mean / median" for label in ("ROSA-Lite", "ROSA-tuned", "original ROSA")) + " |", "|---|---|---|---|---|---|---|"]
for m in MODELS + ["TOTAL"]:
    cells = []
    for system in ("XM", "XE1", "XS0"):
        c = s3[(system, m)]
        cells.append(f"{pct(c['wins'], c['n'])} | {c['mean']:,.0f} / {c['median']:,.0f} (n {c['n_token_runs']})")
    rows3.append(f"| {'**TOTAL**' if m == 'TOTAL' else m} | " + " | ".join(cells) + " |")
(HERE / "_stage_tables.json").write_text(json.dumps(dict(s1=md(rows1), s2=md(rows2), s3=md(rows3))))
print(md(rows1)); print(); print(md(rows2)); print(); print(md(rows3)); print(); print("MISMATCHES:", mismatch)
