# Stage 1, laptop stratum, tier 1 (EX-M against E1): first look, aggregate summary (2026-11-24)

Opened by the owner (explicit approval) after the laptop run ended tier 1 (1,798 done + 26 skipped = 1,824 cells). **Laptop stratum only; the lab stratum is not looked at and the two are never pooled.** Only aggregate numbers are kept here (machine-readable: [look.json](look.json)); no row, task id or trace was written to this folder. Held-out Stage 1 pool, 76 tasks, 4 core models, 3 seeds, planned 912 pairs.

## How it was computed
- Script: [analysis_rev3.py](../analysis_rev3_20261124/analysis_rev3.py) (sha256 `52d451ce31fa4602...`) wrapping the frozen `analyze_primary.py` (sha256 `8b18afc2e3a57196...`, unchanged). Command: `check` first (counts and integrity), then `analyze --prestart-expected 2 --result-look-approved --compaction-from <the Stage 1 bridge's own compaction rule>`. Frozen spec sha256 `f31770471f77...`; input file hashes are in `look.json`.
- **Quarantine rule (owner decision 2026-11-23):** primary = paired exclusion; sensitivity = worst case for M. Skipped cells: **26**, all `two attempts reached the model` (failed_after_requests twice): E1 bonsai-2:4b 9, E1 gpt-oss:20b 9, EX-M bonsai-2:4b 4, EX-M gpt-oss:20b 4; none for lfm3 or qwen3.5. They fall in **23 pairs** (3 pairs have both cells skipped); denominator **889 of 912**. No individual quarantine conflicted with a completed row; no pair was left pending.
- **A defect of the analysis script was found and fixed during this look (disclosure).** The first `analyze` run stopped at its own integrity gate: "1586 compact rows disagree with their accepted full row". Diagnosis by per-field counts (no outcomes): only the `ending` field differed, on 1,588 of 1,803 full rows (1,554 `answer` rows, 33 backend errors, 1 timeout), because the Stage 1 custody bridge replaces the queue's compaction (it maps its `answer` ending to supported or unsupported) and its full rows lack the `aborts` and `answer` keys that the script's default derivation used. Fix: the check now compares each compact row with the output of the compaction rule that produced it (and also compares `exact`, `supported_raw`, `name_fix_changed`), and fills `model` and `seed` of the two legacy pre-start rows from the cell id, as the queue's reconcile does. The statistics code was not changed. After the fix all 1,803 rows agree. **The script is therefore no longer the exact bytes Codex cleared; it needs a re-review of this diff** (tests: 22 for analysis_rev3, including the bridge case).

## Result of the frozen decision rule (laptop stratum)
| group | pairs | supported EX-M / E1 | difference (points) | 95% interval | token ratio | 95% interval | verdict |
|---|---:|---|---:|---|---:|---|---|
| **all rows (primary)** | 889 (76 tasks) | 333 / 280 | **+5.96** | +2.68 to +9.32 | **0.669** | 0.60 to 0.74 | **PASS** (a: lower bound above -5 holds; b: ratio upper bound below 0.80 holds) |
| without the 2 pre-start pairs | 887 | 331 / 279 | +5.86 | +2.56 to +9.24 | 0.669 | 0.60 to 0.74 | PASS |
| sensitivity, worst case for M (outcome only; tokens not imputed) | 912 | 333 / 298 | +3.84 | +0.44 to +7.13 | n/a | n/a | criterion (a) alone holds |
Status FINAL (889 planned and analysed). The interval is a 95% percentile bootstrap over tasks (10,000 draws, seed 20261122). 0 unpaired cells. Infrastructure rows: 0 for both systems (overall 0%), exam not compromised.

## Secondary (labelled secondary; per model, the pairs are not independent of the pooled number)
| model | pairs | supported M / E1 | difference | 95% interval | token ratio |
|---|---:|---|---:|---|---:|
| lfm3:1.7b | 228 | 69 / 43 | +11.40 | +6.14 to +17.11 | 0.924 |
| qwen3.5:9b | 228 | 142 / 119 | +10.09 | +3.51 to +16.67 | 0.563 |
| bonsai-2:4b | 217 | 59 / 55 | +1.84 | -4.11 to +7.80 | 0.550 |
| gpt-oss:20b | 216 | 63 / 63 | +0.00 | -7.34 to +7.41 | 0.544 |
- **Without pairs in which either episode is capped** (iteration cap, backend error, timeout, no answer, validation abort): 212 pairs removed, 677 left, difference **+2.36** (-1.60 to +6.32), token ratio 0.686. The pooled gain shrinks and its interval includes zero when capped pairs are removed.
- **Name fix both ways:** 7 answers rewritten; 2 episodes flipped unsupported to supported, 0 the other way; scored on the raw answer the difference is +5.74 (+2.49 to +9.03).

## What this does and does not establish
- It establishes what the frozen rule gives on **this stratum's tier 1**: the claim "no loss in supported-complete answers and a token ratio below 0.80" is met on the laptop's 889 analysed pairs. The primary and sensitivity both keep criterion (a).
- It does not establish an effect on the lab stratum, on tiers 2 to 4 (S0, F, ablations, extra models), on Stage 2 or 3, or a causal explanation of the gain. The per-model gains are heterogeneous (lfm3 and qwen3.5 up, gpt-oss and bonsai not distinguishable from zero) and the token ratio for lfm3 is near 0.92. The pooled difference is not robust to dropping capped pairs. One run of the analysis was made after the validator fix; no earlier run produced numbers (the first run stopped before any statistic).
- Skipped cells are concentrated in the two models that fail with errors after requests (bonsai, gpt-oss); the paired exclusion removes 23 of 912 pairs (2.5%) and the worst-case sensitivity does not reverse criterion (a).

## Open search (unfiltered; nothing opened beyond the aggregate)
- All 26 skipped cells are the same cause class (two attempts that reached the model) and only bonsai and gpt-oss; E1 has 18 of the 26 (9 + 9), EX-M 8. Whether E1 simply failed more often for these models or the per-system retry path differed was not examined (no trace was opened).
- 212 of 889 pairs (24%) contain a capped episode; the cap classes per system were not broken down here (the analyzer reports only the removal count).
- The lab run has 1 GPU-contended episode logged and 29 skips so far (status counts); the lab is not part of this look.
- The total of per-model pairs is 889 (217 + 216 + 228 + 228).
