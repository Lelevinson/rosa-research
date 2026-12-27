# RoboEval as published (symbolic world), development half: 252 episodes

Laptop, dev half only, seed 1. No test-half instance, held-out or custodian material was opened. Labels: **[M]** measured, **[V]** verified in files, **[I]** inferred.
Code: `run_roboeval_symbolic.py` + `run_queue_symbolic.py` (copies of the Dec 12 runner/queue with `SymbolicNavigator` and no Gazebo/Nav2); tools, arms, prompts, reporting rule, supplementary check, aggregator are the Dec 12 files, unchanged.

## What was checked and run
- **Reference programs [M]:** `task_pool_20261212/hybrid/symbolic_check.py`: **52 of 52 pass** in the symbolic world, and their traces are identical to the original RoboEval execution path (`results/reference_check.json`). (Dec 14 Gazebo harness: 48 of 52.)
- **Run [M]:** the Dec 12 plan file, byte-identical (SHA-256 `9330ce11...`): 21 dev instances x 3 systems x 4 models x seed 1 = 252 episodes, same order, same settings (temperature 0.7, num_ctx 65,536, 40 iterations, call budget 60/40, 900 s limit). 252 of 252 finished, 0 episode timeouts.
- **Interruption [V]:** the queue was stopped by hand after 196 episodes (between episodes, nothing lost) and resumed with the same plan; the resumed episodes are the last 56 (queue_log.jsonl).
- **One disturbance [V]:** for about 10 minutes at the start (16:25 to 16:35) I ran an ALFWorld smoke test on the same GPU, which made Ollama swap models and slowed the first ~12 episodes (lfm3, qwen). It affects timing only; no episode hit the 900 s limit.
- **Tool descriptions unchanged [V]:** `go_to` still says "The robot really navigates, so this can take a minute", which is no longer true; kept so the tools stay identical to the Dec 12 run.

## Pass counts (n = 21 per cell). Primary = RoboEval checker with the reporting rule
| System | raw | **with rule (primary)** | with rule + supplementary | Dec 12 Gazebo run (raw / rule / +supp) |
|---|---|---|---|---|
| XM (ROSA-Lite) | 17 | **19** | 9 | 17 / 19 / 9 |
| XE1 (ROSA-tuned) | 15 | **15** | 5 | 15 / 15 / 5 |
| XS0 (original) | 16 | **18** | 10 | 13 / 13 / 6 |
| **All 252** | 48 | **52 (20.6 %)** | 24 | 45 / 47 / 20 |

| Model (63 each) | raw | **rule** | rule + supp | Dec 12 |
|---|---|---|---|---|
| qwen3.5:9b | 19 | **22** | 13 | 20 / 22 / 12 |
| bonsai-2:4b | 11 | **13** | 4 | 10 / 10 / 4 |
| lfm3:1.7b | 11 | **10** | 6 | 7 / 7 / 2 |
| gpt-oss:20b | 7 | **7** | 1 | 8 / 8 / 2 |

Per system x model cells: `results/symbolic_dev_run/tables.json`, `episodes.csv`. One seed and 21 instances per cell: differences between systems are within chance; no ranking is claimed.

## Failure breakdown (same heuristic labels as Step B; one primary label per episode) [M, I as causes]
| Label | Symbolic (this run) | Dec 12 Gazebo |
|---|---|---|
| ended away from the report location | **95** | 95 |
| checker rejects trace or report | 55 | 58 |
| harness or model error | 30 | 29 |
| RoboEval accepts, supplementary rejects | 28 | 27 |
| repeated failed tool calls | 20 | 20 |

Report-location episodes: 168 in both runs. The robot was at the report location when it finished in **52 of 168** now (50 on Dec 12); it finished elsewhere without an error in **97** now (96 before). **So removing Gazebo/Nav2 and the stall did not change "finished but answered from the wrong place"**: the robot not going back is a model behaviour, not a navigation artefact [M]. (The Dec 12 narrower count of 72 used a stricter definition from the diagnosis report; the like-for-like comparison is the 97 vs 96 above and the label counts.)

## Other facts
- **Errors:** 30 episodes ended with an exception: gpt-oss:20b 27 (XS0 14, XE1 7, XM 6), others 3. The XS0 + gpt-oss pydantic-validation ending seen on Dec 12 is still there (stock executor, by design).
- **Cost [M]:** input tokens XM 5.39 M, XE1 8.07 M, XS0 8.86 M; generated tokens 143 k, 136 k, 142 k. Mean episode wall time is 15 to 125 s by cell (Dec 12 Gazebo: minutes).
- **Name rewrite [M]:** 55 `namefix` handler events in the XM traces, **0 changed anything**: inert on RoboEval, as predicted in NAME_REWRITE_RULE.md.
- **Navigation is gone as a variable:** every `go_to` succeeds instantly for known locations; no far-room stalls, no timeouts.

## What this establishes and does not
Establishes: the Dec 12 picture (XM about equal to the others, low absolute pass rates, supplementary checks rejecting about half of the rule passes, the wrong-place failure) is **not caused by the Gazebo/Nav2 re-hosting**. Does not establish: any system ranking (n = 21, one seed); that the supplementary check is stricter than the task intends; anything about the test half (sealed).
XS0's 16/18/10 versus 13/13/6 on Dec 12 and lfm3's 11/10/6 versus 7/7/2 differ between runs of the same plan; with temperature 0.7 and one seed these changes are a measure of run-to-run noise plus the world change, not separable here [I].

## Open search (other patterns seen; counts, unfiltered)
- XM and XE1 pass counts are identical to Dec 12 (19 and 15 under the rule) although per-model cells moved; XS0 gained 5 [M].
- Pass-with-supplementary is 24 of 52 rule passes: the supplementary check rejects 28 (the same count as Dec 12) [M].
- Per-episode traces: `research/_artifacts/runs/benchmarks_20261219/roboeval_symbolic/<cell>/trace.jsonl` (git-ignored).
