# Where to find each result

| Result | File (in `research/studies/`) |
|---|---|
| All results in one table | `unified_results_20261222/UNIFIED_RESULTS.md` |
| Results per model, Stages 1 to 3 | `unified_results_20261222/PER_MODEL_STAGES.md` |
| Results per model, RoboEval and ALFWorld | `unified_results_20261222/PER_MODEL_BENCHMARKS.md` |
| Stage 1, main test, lab and laptop | `stage1_lab_tier1_look_20261124/`, `stage1_laptop_tier1_look_20261124/` |
| Stage 1, original ROSA and MetaTool port | `stage1_lab_crosstier_look_20261126/`, `stage1_lab_tier2_look_20261125/` |
| Stage 1, ROSA-Lite with one part removed | `stage1_lab_tier3_look_20261127/` |
| Stage 1, three further models | `stage1_lab_tier4_look_20261128/` |
| Stage 2 | `stage2_lab_look_20261124/` |
| Stage 3 | the Stage 3 rows of the two unified files above |
| RoboEval, one row per run | `benchmarks_20261219/roboeval_symbolic/results/symbolic_dev_run/episodes.csv` |
| ALFWorld, one row per run | `benchmarks_20261219/alfworld/results/alfworld_main_18_rounds/episodes.csv` (use only rows with `outcome` = `finished`) |

Also here:
- [STAGES_1_TO_3_FAULT_CHECK.md](STAGES_1_TO_3_FAULT_CHECK.md): the set-up faults and the evidence for them. It names some files of an unfinished study that is not part of this release.
- `HASHES_STAGE1.sha256` to `HASHES_STAGE3.sha256`: the SHA-256 values fixed before the runs, with their dated revisions, and `check_hashes.py`, which compares them with this copy. The last lines of each list are the original hash records themselves.
- [LEFT_OUT.md](LEFT_OUT.md): what is not here and why.
- [TESTS.md](TESTS.md): which tests were run for this release.

Old study reports may link to files that are not in this release.

## Corrections
The study reports are kept as they were written. Where a report and the main [README](../../README.md) differ, the README is right. Known wrong or loose sentences:
1. ALFWorld report, "40 to 55 % fewer input tokens": the exact numbers are 42% fewer than original ROSA and 56% fewer than ROSA-tuned.
2. ALFWorld report, "the ordering is consistent across Qwen and Bonsai": for Bonsai, ROSA-tuned and original ROSA are equal (21 and 21 games).
3. ALFWorld report, "mostly validation errors (90 episodes)" for original ROSA: 90 is the number of all errors. 69 are wrong arguments, 19 are unreadable tool calls and 2 are other errors.
4. Unified results, "clearly ahead on the three ROSA-built task sets": this is not true against ROSA-tuned in Stage 3 (-1.4 points, range -13.0 to +8.7).
5. "Because its tool menu is short": plausible, but not tested on the two outside benchmarks. On ALFWorld only the two baselines carried ROS tools, which explains part of the token saving there.
