# Tests run for this release (2026-12-27)

Computer: Ubuntu 24.04 (WSL), ROS 2 Jazzy, Python 3.12. **No GPU and no model:** the model server address pointed to a closed port. The simulated turtle ran for real in the Stage 2 tests.

| Test folder | Passed | Failed | Skipped |
|---|---:|---:|---:|
| `tests/` (ROSA's own tests; the ROS 1 tests are skipped) | 81 | 0 | 42 |
| `exam_arms_20261121/tests` | 9 | 3 (a) | 0 |
| `small_model_harness_20261115/tests` | 29 | 0 | 1 |
| `steady_loop_ablation_20261117/tests` | 10 | 0 | 0 |
| `name_fix_applied_20261117/tests` | 11 | 0 | 0 |
| `fairness_errors_as_text_20261117/tests` | 4 | 0 | 0 |
| `final_exam_draft_20261118/exam_queue/tests` | 46 | 0 (b) | 0 |
| `final_exam_draft_20261118/exam_queue/tests_rev2` | 48 | 1 (c) | 0 |
| `final_exam_draft_20261118/freeze_package_20261121/tests` | 13 | 0 | 1 |
| `analysis_rev3_20261124`, `analysis_rev4_20261126`, `analysis_rev5_20261126` | 97 | 0 | 0 |
| `action_dev_switch_20261118`, `action_tool_s1_20261118`, `action_tool_s2_20261118` | 45 | 0 | 0 |
| `exam_actions_20261121/tests` | 52 | 6 (a) | 0 |
| `stage23_plan_20261123/tests`, `stage2_analysis_20261124/tests` | 18 | 0 | 0 |

(a) These need files that are not in this release ([LEFT_OUT.md](LEFT_OUT.md)).
(b) In the full run 3 of the 46 failed, because an earlier, interrupted run had left files in the folder they share. Run again alone, they passed.
(c) This test compares with the first version of the run queue. `queue_core.py` is now the second version, so the comparison cannot hold.

Run one folder at a time. ROS brings its own pytest plugins, which need to be switched off:

```bash
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ROSA_OLLAMA_URL=http://127.0.0.1:1
uv run --with pytest python -m pytest -q research/studies/exam_arms_20261121/tests
```

**Also tested:** the example with the scripted model for all three systems; the import of the Stage 1 systems, the Stage 2 run code and the ALFWorld adapter; the counts of RoboEval (19, 15, 18 of 84) and ALFWorld (74, 90, 83 of 432), recomputed from the result tables.
**Not tested:** anything with a real model, new runs of any stage or benchmark, and an installation on a fresh computer.
