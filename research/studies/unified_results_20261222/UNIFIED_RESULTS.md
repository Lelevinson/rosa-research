# Unified results: ROSA-Lite against ROSA-tuned and original ROSA, five task sets (recount, 2026-12-22)

Recount only: no model run, no GPU, no existing result or report changed. Code: [unified_recount.py](unified_recount.py); output: `unified_table.json`, `recount_checks.json`. No held-out task text was opened, printed or copied.
ROSA-Lite = XM (EX-M in Stage 1), ROSA-tuned = XE1 (E1), original ROSA = XS0 (S0). All four core models in every set.

**Method, the same everywhere (the Stage 1 method).** Cluster bootstrap that resamples whole tasks (RoboEval: instances; ALFWorld: games; Stage 3: the nine tasks) and keeps every model and seed of a task together; 10,000 draws, seed 20261122, 95% percentile interval. Difference = ROSA-Lite minus the other system, in percentage points, on the same pairs. Token ratio = total (input + generated) tokens of ROSA-Lite divided by those of the other system on the same pairs (a ratio below 1 means ROSA-Lite used fewer). The numbers for RoboEval, ALFWorld and Stage 3 are computed with the frozen Stage 1 analyser's own `bootstrap` function (`analyze_primary.py`, sha256 `8b18afc2...`, hash checked, imported unchanged).

## Table
| Task set | Comparison | Pairs | Success %, ROSA-Lite / other | Difference, points (95% range) | Total-token ratio, ROSA-Lite / other (95% range) | Numbers |
|---|---|---:|---|---|---|---|
| Stage 1, lab (76 tasks) | vs ROSA-tuned | 879 | 37.8 / 33.8 | +4.0 (+0.2 to +7.8) | 0.62 (0.56 to 0.68) | published (not recountable here) |
| Stage 1, lab (76 tasks) | vs original ROSA | 873 | 37.3 / 23.6 | +13.7 (+9.4 to +18.3) | 0.76 (0.68 to 0.85) | published (not recountable here) |
| Stage 1, laptop (76 tasks) | vs ROSA-tuned | 889 | 37.5 / 31.5 | +6.0 (+2.7 to +9.3) | 0.67 (0.60 to 0.74) | published (not recountable here) |
| Stage 1, laptop (76 tasks) | vs original ROSA | | | | | not run (no original-ROSA runs) |
| Stage 2 turtlesim, lab (14 tasks) | vs ROSA-tuned | 168 | 90.5 / 79.8 | +10.7 (+4.8 to +17.3) | 0.20 (0.15 to 0.30) | published (not recountable here) |
| Stage 2 turtlesim, lab (14 tasks) | vs original ROSA | 168 | 90.5 / 56.5 | +33.9 (+28.0 to +39.3) | 0.27 (0.22 to 0.34) | published (not recountable here) |
| Stage 3 Nav2, laptop (9 tasks) | vs ROSA-tuned | 70 | 77.1 / 78.6 | -1.4 (-13.0 to +8.7) | 0.85 (0.60 to 1.19) | recounted here |
| Stage 3 Nav2, laptop (9 tasks) | vs original ROSA | 70 | 77.1 / 45.7 | +31.4 (+17.9 to +43.7) | 0.95 (0.67 to 1.28) | recounted here |
| RoboEval symbolic, dev half (21 instances) | vs ROSA-tuned | 84 | 22.6 / 17.9 | +4.8 (-4.8 to +14.3) | 0.67 (0.46 to 1.04) | recounted here |
| RoboEval symbolic, dev half (21 instances) | vs original ROSA | 84 | 22.6 / 21.4 | +1.2 (-7.1 to +11.9) | 0.61 (0.43 to 0.88) | recounted here |
| ALFWorld (108 games) | vs ROSA-tuned | 432 | 17.1 / 20.8 | -3.7 (-7.9 to +0.2) | 0.44 (0.40 to 0.48) | recounted here |
| ALFWorld (108 games) | vs original ROSA | 432 | 17.1 / 19.2 | -2.1 (-6.0 to +1.9) | 0.59 (0.53 to 0.66) | recounted here |

"Success" keeps each set's own definition: Stage 1 and 2 = supported-complete answer; Stage 3 = correct robot outcome by Gazebo truth and no false claim (Codex labels); RoboEval = RoboEval checker with the reporting rule; ALFWorld = the game's own `won`. Exclusion rules are each set's own: Stage 1 paired exclusion of quarantined cells (879, 873 and 889 of 912 pairs); Stage 3 leaves out the two units with an unscored oracle-loss cell (70 of 72 units; the two wall-limit timeouts count as failures with no tokens); RoboEval none (252 of 252 finished); ALFWorld the 18 complete rounds (108 of 134 games).

## In plain English
- **Tokens: ROSA-Lite used fewer tokens than the other systems in every set** (ratio below 1 in all 11 filled rows). The saving is large in Stage 2 (about a fifth to a quarter), Stage 1 (0.6 to 0.8) and ALFWorld (0.4 to 0.6). It is smaller in Stage 3 (0.85 and 0.95) and its range reaches above 1; the RoboEval range against ROSA-tuned also reaches above 1 (21 instances only).
- **Success: ROSA-Lite is clearly ahead on the three ROSA-built task sets and shows no gain on the two outside benchmarks.** In Stage 1 (both machines) and Stage 2 the interval is above zero against every comparator available (+4 to +6 points against ROSA-tuned in Stage 1, +11 in Stage 2; +14 and +34 against original ROSA). In Stage 3 it is far ahead of original ROSA (+31) and level with ROSA-tuned (-1.4, range -13 to +9).
- **On the two third-party benchmarks the picture is flat or slightly negative.** RoboEval: +5 and +1 points, ranges wide (-5 to +14, -7 to +12). ALFWorld: -3.7 and -2.1 points, ranges include zero (upper ends +0.2 and +1.9), so ROSA-Lite is not shown to be worse, but it is not better either.
- **Read the gaps against original ROSA with care.** Part of it comes from the stock tool loop ending on schema errors rather than from worse decisions (Stage 2: gpt-oss ends in a validation abort in 35 of 42 cells; Stage 3: many original-ROSA cells end without an answer). The Stage 1 comparison with original ROSA is cross-tier (run in different queue blocks), a weaker comparison than the one against ROSA-tuned.

## Checks against published numbers (nothing was replaced)
- **Reproduced:** RoboEval passes XM 19, XE1 15, XS0 18 of 84; ALFWorld wins 74, 90, 83 of 432 (the earlier reports); Stage 3: the 70 complete units, scored-cell successes 55, 55, 32, and the paired point differences -1/70 = -0.014 and +22/70 = +0.314 as published.
- **Mismatch, reported not replaced:** the Stage 3 report's intervals (-0.114 to +0.086 and +0.171 to +0.443) came from a bootstrap over (seed, model, task) units; with whole-task resampling over 9 tasks the ranges are wider (-13.0 to +8.7 and +17.9 to +43.7 points). The point estimates are identical. Also, the Stage 3 report quotes median input tokens (XM 19,814 against XE1 44,355 and XS0 50,868, ratios about 0.45 and 0.39); the total-token ratios here are 0.85 and 0.95, because totals are dominated by long episodes, a different statistic.
- **Not recountable here:** Stage 1 (lab, laptop) and Stage 2 (lab). Their per-task rows exist only in the held-out custody and on the lab host, which I do not open. Their rows above are copied by program from the published `look.json` files (same frozen analyser, same bootstrap, owner-approved looks), so their interval reproduction was **not** checked here. If you want it checked, the lab-host owner can re-run the frozen analyser (it prints exactly these fields), or you approve a read of the aggregates.

## Limits
Different numbers of tasks (76, 14, 9, 21, 108) and seeds (3, 3, 2, 1, 1), different success definitions, laptop and lab never pooled, no multiplicity correction, one run per cell. Stage 1 to 3 use held-out tasks written for ROSA's domain; RoboEval and ALFWorld are third-party, ROSA-Lite's tool menu there is the benchmark's own tools only (ALFWorld) and its name rewrite never fired.

## Open search (other patterns seen; counts)
- The smallest token ratio against ROSA-tuned is Stage 2 (0.20); the largest is Stage 3 (0.85). Whether this follows from the tool menu, the finish tool or something else was not examined [measured counts only].
- ALFWorld and Stage 3 against ROSA-tuned are the only rows where the point difference is negative (-3.7, -1.4); both ranges include zero.
- Stage 1 lab and laptop agree in sign and size within their ranges (+4.0 and +6.0).
