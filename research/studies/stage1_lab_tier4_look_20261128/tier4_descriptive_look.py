"""Stage 1 tier 4 (extra models, EX-M vs E1, lab stratum): DESCRIPTIVE look. NOT the frozen analysis: analysis_rev3.py could not be run because it rebuilds the plan from the custodian's task list
(ROSA_HELDOUT_V2_TASKS), which is not available on the laptop. The plan is reconstructed here from the queue's own logs instead: finished cells (RESULTS_LOG_lab.jsonl) plus quarantined cells
(INTERRUPTED_lab.jsonl, event 'quarantined'). Reads opaque ids and aggregate fields only. Prints aggregates only.
Definitions are those of the frozen analyze_primary.py header and analysis_rev3.py docstring (re-implemented, not imported):
  pair = (pool, task, model, seed); primary = pairs where both cells finished; difference = 100*(supported M - supported E1)/pairs; token ratio = total (input+output) tokens M / E1;
  95% interval = task-cluster bootstrap, 10000 draws, random.Random(20261122), percentile sorted[floor(.025 d)], sorted[d-1-floor(.025 d)];
  worst case for M: a skipped M cell = failure, a skipped E1 cell = success, both skipped = M fails and E1 succeeds, observed counterpart kept (no token ratio);
  capped endings = iteration_cap, backend_error, timeout, no_answer, validation_abort. 'supported' = supported_complete (as the analyzer's flag() prefers it).
Usage: python3 -I tier4_descriptive_look.py <queue dir holding RESULTS_LOG_lab.jsonl and INTERRUPTED_lab.jsonl> <compact_lab.jsonl>"""
import json, sys, random, collections
queue, compact_path = sys.argv[1], sys.argv[2]
full = [json.loads(l) for l in open(f"{queue}/RESULTS_LOG_lab.jsonl")]
ledger = [json.loads(l) for l in open(f"{queue}/INTERRUPTED_lab.jsonl")]
compact = [json.loads(l) for l in open(compact_path)]
CAPPED = {"iteration_cap", "backend_error", "timeout", "no_answer", "validation_abort"}
PRIMARY, BASELINE = "EX-M", "E1"
assert len({r["cell_id"] + str(r["seed"]) for r in full}) == len(full), "duplicate full rows"
# plan = finished cells + quarantined cells (cell_id = pool|task|system|model|seed)
planned = {}
for r in full:
    planned[(r["pool"], r["task"], r["system"], r["model"], r["seed"])] = r
skipped = set()
for e in ledger:
    if e.get("event") == "quarantined":
        pool, task, system, model, seed = e["cell_id"].split("|")
        key = (pool, task, system, model, int(seed)); assert key not in planned, "quarantined cell also finished"
        skipped.add(key)
cells = set(planned) | skipped
pairs = collections.defaultdict(dict)
for pool, task, system, model, seed in cells:
    pairs[(pool, task, model, seed)][system] = (pool, task, system, model, seed)
print("plan check: finished", len(planned), "skipped", len(skipped), "planned cells", len(cells), "planned pairs", len(pairs),
      "| pairs with both systems planned:", sum(1 for v in pairs.values() if set(v) == {PRIMARY, BASELINE}),
      "| tasks", len({k[1] for k in pairs}), "models", sorted({k[2] for k in pairs}), "seeds", sorted({k[3] for k in pairs}))
# integrity: compact (aggregate rows) against the full log on the fields the analyzer reads
# compact rows carry a differently salted pair/task id and the compactor maps ending 'answer' to 'supported'/'unsupported', so compare the two files as multisets of (system, model, seed, supported, input tokens, output tokens, ending)
sig_full = collections.Counter((r["system"], r["model"], r["seed"], bool(r["supported_complete"]), r["input_tokens"], r["output_tokens"], ("supported" if r["supported_complete"] else "unsupported") if r["ending"] == "answer" else r["ending"]) for r in full)
sig_compact = collections.Counter((c["system"], c["model"], c["seed"], bool(c["supported"]), c["input_tokens"], c["output_tokens"], c["ending"]) for c in compact)
print("compact rows", len(compact), "| full rows", len(full), "| rows that differ between compact and full on supported/tokens/ending (multiset comparison):", sum(((sig_full - sig_compact) + (sig_compact - sig_full)).values()))
tok = lambda r: (r["input_tokens"] or 0) + (r["output_tokens"] or 0)
def pct(v):
    v = sorted(v); d = len(v); c = int(0.025 * d); return v[c], v[d - 1 - c]
def boot(items, d=10000, seed=20261122):
    """items: (task, supported M, supported E1, tokens M, tokens E1)"""
    by = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for t, ms, bs, mt, bt in items:
        c = by[t]; c[0] += 1; c[1] += ms; c[2] += bs; c[3] += mt; c[4] += bt
    tasks = list(by.values()); n = sum(t[0] for t in tasks); tot = [sum(t[i] for t in tasks) for i in range(5)]
    out = dict(pairs=n, tasks=len(tasks), sup_M=tot[1], sup_E1=tot[2], diff=100 * (tot[1] - tot[2]) / n if n else None, ratio=tot[3] / tot[4] if tot[4] else None, diff_ci=None, ratio_ci=None)
    if len(tasks) < 2: return out
    rng = random.Random(seed); dd, rr = [], []
    for _ in range(d):
        p = rng.choices(tasks, k=len(tasks)); m = sum(t[0] for t in p)
        dd.append(100 * (sum(t[1] for t in p) - sum(t[2] for t in p)) / m)
        den = sum(t[4] for t in p)
        if den: rr.append(sum(t[3] for t in p) / den)
    out["diff_ci"] = pct(dd); out["ratio_ci"] = pct(rr) if rr else None
    return out
def items_for(models=None, drop_capped=False):
    items = []
    for key, v in sorted(pairs.items()):
        if models and key[2] not in models: continue
        if v[PRIMARY] in skipped or v[BASELINE] in skipped: continue
        m, b = planned[v[PRIMARY]], planned[v[BASELINE]]
        if drop_capped and (m["ending"] in CAPPED or b["ending"] in CAPPED): continue
        items.append((key[1], int(bool(m["supported_complete"])), int(bool(b["supported_complete"])), tok(m), tok(b)))
    return items
def worst_items(models=None):
    items = []
    for key, v in sorted(pairs.items()):
        if models and key[2] not in models: continue
        ms = int(bool(planned[v[PRIMARY]]["supported_complete"])) if v[PRIMARY] not in skipped else 0
        bs = int(bool(planned[v[BASELINE]]["supported_complete"])) if v[BASELINE] not in skipped else 1
        items.append((key[1], ms, bs, 0, 1))
    return items
def show(label, models=None):
    main, unc, w = boot(items_for(models)), boot(items_for(models, True)), boot(worst_items(models))
    fmt = lambda c, n=1: "n/a" if c is None else f"{c[0]:+.{n}f} to {c[1]:+.{n}f}"
    print(f"\n{label}: pairs {main['pairs']} (excluded {sum(1 for k in pairs if (models is None or k[2] in models)) - main['pairs']}), tasks {main['tasks']}")
    print(f"  supported M / E1: {main['sup_M']} / {main['sup_E1']}; M minus E1 {main['diff']:+.2f} points ({fmt(main['diff_ci'], 2)})")
    print(f"  token ratio M/E1 {main['ratio']:.3f} ({main['ratio_ci'][0]:.3f} to {main['ratio_ci'][1]:.3f})")
    print(f"  worst case for M: {w['diff']:+.2f} ({fmt(w['diff_ci'], 2)}) over {w['pairs']} pairs")
    print(f"  without capped pairs: {unc['diff']:+.2f} ({fmt(unc['diff_ci'], 2)}), {unc['pairs']} pairs (removed {main['pairs'] - unc['pairs']})")
    return main
show("ALL EXTRA MODELS (lab stratum)")
for model in sorted({k[2] for k in pairs}): show(f"model {model} (secondary)", {model})
print("\n== skipped cells by system x model")
print(sorted(collections.Counter((k[2], k[3]) for k in skipped).items()))
print("== endings by system (finished cells)")
for s in (PRIMARY, BASELINE): print(s, dict(collections.Counter(r["ending"] for r in full if r["system"] == s)))
print("== capped share by system x model (finished cells)")
for s in (PRIMARY, BASELINE):
    for m in sorted({r["model"] for r in full}):
        rows = [r for r in full if r["system"] == s and r["model"] == m]; print(s, m, f"{sum(r['ending'] in CAPPED for r in rows)}/{len(rows)}", f"supported {sum(bool(r['supported_complete']) for r in rows)}/{len(rows)}")
print("== infrastructure share (ending == 'infrastructure' or zero requests) by system")
for s in (PRIMARY, BASELINE):
    rows = [r for r in full if r["system"] == s]; print(s, sum(r["ending"] == "infrastructure" or not r["llm_requests"] for r in rows), "of", len(rows))
