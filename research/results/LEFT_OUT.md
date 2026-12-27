# What is not in this release, and why

## Kept private on purpose
- **Held-out tasks of Stages 1 to 3:** task texts, answers and results per task. They can then be used again.
- **The whole folder `custodian_stage1_20261121`.** It connects the Stage 1 run to the held-out tasks. It is left out for now because the held-out tests will be repeated. Without it, Stage 1 cannot run.
- **Other files that say more about the held-out tasks than our paper does,** for the same reason:
  - Stage 1: `final_exam_draft_20261118/PROTOCOL_DRAFT.md`. The success rule is still here, in `freeze_package_20261121/SUCCESS_AND_INVALIDATION_DRAFT.md`.
  - Stage 2: `PROTOCOL_STAGE2_DRAFT.md`, and in `exam_actions_20261121/`: `custodian.py`, `custodian_fixture.py`, `tests/test_custody_path.py`.
  - Stage 3: in `stage3_nav2_20261124/` the run, judge, scoring, claim-reading and tool code, the development tasks, three rule documents and the tests.
- **RoboEval tasks we keep sealed.** Five files of our RoboEval adapter name them: `hybrid_runtime.py`, `supplementary_checks.py`, `task_locations.py`, `TOOL_SPEC.md` and `reference_solutions.py` in `task_pool_20261212/hybrid/`, and also two test files and the check of the reference programs. Small placeholders stand in for the modules that other code imports (also `waypoints.py` and `witness.py`, which work only together with them). So the RoboEval code can be read here, but not run.

## Files with fixed hashes that are missing
Hashed files are published unchanged or not at all.

| File | Reason |
|---|---|
| `exam_actions_20261121/lab_autostop_stage1_tier1.sh` | lab paths and account; not needed to understand the work |
| `stage2_protocol_20261124/RUNBOOK_TIMING_LIVE_CHECK_FREEZE.md` | lab address, paths and account |
| `final_exam_draft_20261118/RUNBOOK.md` | lab paths and account |
| the files named under "Kept private on purpose" | reason given there. `check_hashes.py` lists each one that has a fixed hash |
| five notes in `exam_dress_rehearsal_20261122/` | rehearsal notes, not needed; one holds a private path |

## Not needed, or too large
- Raw traces of all runs, and three test inputs cut from them. Nine tests need left-out files and fail here ([TESTS.md](TESTS.md)).
- Model files and game files. Get them from Ollama and ALFWorld.
- RoboEval's own code. The README links to the exact version.
- Private notes, work logs, reviews and instructions for AI assistants.
- A later study on raising accuracy. It is not finished.

## Kept with a private path
`FREEZE.json`, `NAV2_CONFIG_FREEZE.json` and `stack_world.py` have fixed hashes and are unchanged. They contain the user name of the computer they were made on.

## Changed
In six files without fixed hashes a private path was replaced by `<REPO>` or `<HOME>`: put your own path there. They are `smoke.sh` (ALFWorld), `FORGE_ENV.md`, `run_stage3_real.sh`, `stack_house.py`, `unified_recount.py` and `per_model_stages_recount.py`.
