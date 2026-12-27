# Stage 1, lab stratum, tier 4 (extra models): first look, aggregate summary (owner-approved; written 2026-11-29)

Lab stratum only (the laptop did not run tier 4). Aggregates only: no row, task id, task text or answer is in this file. Raw evidence: `research/_artifacts/stage1-lab-tier4-20261129/` (Git-ignored, 422 MB, laptop copy of the lab data). Script and its raw printout: [tier4_descriptive_look.py](tier4_descriptive_look.py), [tier4_output.txt](tier4_output.txt).

## What tier 4 contains (read from the frozen files, not from memory)
The documents describe tier 4 in two ways, and only one of them was run.
- **Frozen spec `exam_spec_stage1.json`** (sha256 `f31770471f77...`, the same spec the tier-3 look cites; `freeze_package_20261121/`, tier list printed from the file): `tier4_extra_models` = systems **EX-M and E1**, pool **held_out_v2**, **seeds 1, 2, 3**, models **llama3.1:8b, ministral-3:8b, granite4.2:8b**. 76 tasks x 3 models x 3 seeds x 2 systems = **1,368 cells**, 684 pairs. `make_exam_spec.py` (`EXTRA_MODELS`) and `freeze_package_20261121/README.md` ("tier 4 1,368", "extras") say the same; the owner decision of 2026-11-24 also calls tier 4 "extra models".
- The other description ("ablation arms on the Nav2 and turtlesim pools plus a third seed everywhere") is the older draft wording in `PROTOCOL_DRAFT_v3_20261121.md` item 0 and was **not** what the frozen queue ran: the ablation arms are tier 3, and the frozen spec has one pool (held_out_v2).
- What the lab actually ran (from the queue's own logs, `lab-queue-verification.json`): run `stage1_lab_20261123`, tier `tier4_extra_models`, state `finished_with_skips`: **1,335 done + 33 skipped = 1,368**, 51 blocks, 8 contended attempts (set aside in `compact_lab_contended.jsonl`), seeds 1/2/3 = 449/444/442 finished cells. The plan reconstructed from the finished and quarantined cells has 684 pairs with both systems, 76 tasks, the three extra models and three seeds: it equals the frozen spec.

## What was run, and what was NOT the frozen analysis
**The frozen analyser `analysis_rev3.py` (check, then analyze) could not be run on this machine.** It rebuilds the planned cells from the custodian's task-list file (`ROSA_HELDOUT_V2_TASKS`); `check` stops with "environment variable ROSA_HELDOUT_V2_TASKS must point to the custodian's task list file". That file is a custodian file and is not available here, and I did not open or search any custodian folder to find it. The tier-3 look ran on the lab itself, where the variable is set.

Instead, `tier4_descriptive_look.py` re-implements the documented definitions of `analyze_primary.py` and `analysis_rev3.py` on the opaque queue logs. **This is NOT the frozen analysis; it is descriptive.** It was written the same way as my independent tier-3 re-pairing, which reproduced the published tier-3 table in counts and point estimates and to within 0.2 points in the intervals ([../verification_20261127/REPORT.md](../verification_20261127/REPORT.md) section C). Tier 4 needs **no cross-tier shim**: both systems are in tier 4, so EX-M and E1 pair inside the tier.
- Plan: finished cells (`RESULTS_LOG_lab.jsonl`) plus quarantined cells (`INTERRUPTED_lab.jsonl`, event `quarantined`; all 33 have the reason "second interrupted or failed attempt with model requests"). Check printed: 1,335 + 33 = 1,368 cells, 684 pairs, all with both systems.
- Integrity check: the compact rows and the full log agree on supported, tokens and ending in all 1,335 rows (multiset comparison; 0 differences). `supported` is `supported_complete` (name fix applied), as the analyser's `flag()` prefers it.
- Rules (all pre-set): paired exclusion is primary (a pair leaves if either cell was skipped); worst case for M (a skipped M cell fails, a skipped E1 cell succeeds, both skipped: M fails and E1 succeeds) is the sensitivity and has no token ratio; 95% intervals by a task-cluster bootstrap, 10,000 draws, `random.Random(20261122)`, percentile rule; "capped" = iteration_cap, backend_error, timeout, no_answer, validation_abort.
- **Next step to make it a frozen look:** rerun `analysis_rev3.py check` then `analyze --result-look-approved --compaction-from <the Stage 1 bridge>` on the machine that holds the custodian task list (the owner or Codex), and compare with this table. No verdict is computed here: tier 4 is descriptive by design (extra models, not the primary comparison).

## Result (lab stratum, EX-M minus E1)
Difference in supported-complete, points; positive = EX-M better. Token ratio = EX-M tokens / E1 tokens (below 1 = EX-M cheaper). Infrastructure cells: 0 of 670 (EX-M) and 0 of 665 (E1); no system flagged.

| scope | pairs (of 684) | supported EX-M / E1 | difference (95% interval) | token ratio (95% interval) | worst case for M | without capped pairs |
|---|---:|---|---|---|---|---|
| **all three extra models** | **661** | **153 / 102** | **+7.7** (+4.5 to +11.0) | **0.600** (0.50 to 0.71) | +4.7 (+0.4 to +8.8) | +6.1 (+2.0 to +10.0), 512 pairs |
| granite4.2:8b (secondary) | 222 | 76 / 66 | +4.5 (-1.4 to +10.8) | 0.570 (0.46 to 0.69) | +1.8 (-4.8 to +8.3) | +3.1 (-3.1 to +9.5), 192 pairs |
| llama3.1:8b (secondary) | 228 | 9 / 0 | +3.9 (+1.3 to +7.0) | 0.677 (0.44 to 1.03) | +3.9 (+1.3 to +7.0) | +2.3 (+0.6 to +4.9), 171 pairs |
| ministral-3:8b (secondary) | 211 | 68 / 36 | **+15.2** (+8.5 to +21.8) | 0.744 (0.59 to 0.93) | +8.3 (**-0.4** to +16.7) | +14.1 (+5.4 to +22.8), 149 pairs |

Pairs excluded: 23 (33 skipped cells; 10 pairs had both cells skipped): granite 6, llama 0, ministral 17. Skipped cells by arm and model: E1 granite 6, E1 ministral 13, EX-M ministral 14.

## Reading (descriptive, not a verdict)
- Pooled over the three extra models, EX-M is above E1 by about 8 points at about 60% of the tokens; the worst-case sensitivity keeps the sign (interval just above zero) and without capped pairs the difference stays positive.
- The pooled number is carried by **ministral** (+15.2). Granite's interval includes zero. **Llama is a floor case:** E1 succeeded in 0 of 228 cells and EX-M in 9 of 228, so its "+3.9" says only that EX-M is not zero; the wide token-ratio interval (0.44 to 1.03) reflects that.
- **ministral also lost the most cells** (27 of the 33 skips, 17 of the 23 excluded pairs); its worst case is the only one whose lower bound is below zero.
- The name fix changed 9 EX-M answers (EX-M supported 153 with it, 152 on the raw answers, all pairs included); it does not decide the sign anywhere.
- Capped endings (iteration cap, backend error, timeout, no answer): EX-M 71 of 670 finished cells (timeout 5, no_answer 54, backend_error 12), E1 112 of 665 (timeout 5, no_answer 87, backend_error 20). Dropping capped pairs removes 149 of 661 pairs.

## Limits
- **Not the frozen analysis** (see above): no verdict, no "FINAL" status check against the plan by the frozen code, no outcome-field check by `analysis_rev3.py`. Pair counts and plan equal the frozen spec.
- One stratum (lab), three extra models only, EX-M and E1 only, one pool. The core four models and the other arms are in tiers 1-3; nothing here is pooled with them or with the laptop stratum (the laptop did not run tier 4).
- Tier 4 was run after the main tiers (same frozen code and models), so time drift (8 contended attempts, set aside) is possible and was not examined.
- Skips are not random: 27 of 33 in one model (ministral); the sensitivity is a bound, not an estimate.
- Per-model rows are secondary and small (about 220 pairs each). No traces, answers or task text were opened.

## Open search (unfiltered; counts from the queue logs, no content)
- ministral has the failure pattern: 83 `failed_after_requests` interruption events in tier 4, **67 of them on ministral** (EX-M 35, E1 32), 16 on granite (EX-M 1, E1 15), none on llama. Reason string in all 83: "attempt line without result after model requests". Why one model fails more than the others (server, model or fixture) was not investigated.
- llama3.1:8b: E1 0 of 228, EX-M 9 of 228 supported. Whether this is a tool-calling incapacity of that model with these prompts or a harness incompatibility was not examined (compare the gpt-oss `blacklist=''` finding for XS0 in Stage 3, [../verification_20261127/REPORT.md](../verification_20261127/REPORT.md) section D).
- EX-M uses fewer tokens (median 7,830 against 14,543 per cell) at about the same wall time (23.4 s against 22.1 s median).
- E1 ends without an answer more often than EX-M (87 against 54 `no_answer` cells); cause not read.
- EX-M supported by seed: 51 / 56 / 46 of about 223 per seed; E1: 38 / 32 / 32 of about 221. No seed reverses the sign.
- The first look on this tier is the first time these three models appear in any result; no earlier tier-4 number exists to compare with.
