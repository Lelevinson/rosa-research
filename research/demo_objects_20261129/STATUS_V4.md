# Objects demo v4: handoff report (2026-12-02)

Demonstration only. Not evaluated. Not for the paper.
Labels to say out loud: object poses are read from the simulator (ground truth); the gripper is simulated with grasp assist.

Written for: Martin, to hand to Claude chat. Short sentences on purpose.

## 1. What was asked
- More coloured blocks, a larger tray, and prompts like "stack the blocks" or "put a block outside the tray".
- Test the new prompts with Qwen, then bonsai, then Sol.
- Keep v3 untouched as the safe version.

## 2. What was built (branch `member/martin-objects-v4`, made from v3)
Folder: `wt-objects4/research/demo_objects_20261129/`
- 4 blocks: red, blue, green, yellow (same size).
- Larger tray (0.40 x 0.26 m) with 4 resting slots.
- `place(object, target)` now accepts three targets:
  - `tray`
  - `table` (a free spot on the table outside the tray)
  - `on_<block>` (stack on another block, at most 3 high)
- `pick` refuses a block that has another block on top. The arm does not move.
- `get_object_pose` now also says what a block rests on and which block is on top.
- Limits: at most 4 picks and 4 places per request (v3 had 2 and 2). One object tool per model reply, as before.
- Agent rules text updated for the new blocks and targets. Nothing else in the agent changed. No per-model tuning.
- `demo.py --version v4` starts it (v3 is the default). Menu: `Model:`. Commands are printed at start.
- Files: `objects_skills.py`, `objects_lib.py`, `objects_agent.py`, `fakes_objects.py`, `sim/make_world.py`, `sim/start_sim.sh`, `sim/ur5e_gripper.urdf.xacro`, `m_v4_scripted.py`, `m_v4_requests.txt`, `score_v4.py`, `run_v4_scripted.sh`, runbook section "v4".
- The frozen demo was not touched.

## 3. Tests
- Unit tests (no simulator, no model): 40 pass (27 old + 13 new: stacking, towers, table, four slots, refusals, fallback).
- Live scripted check in the real simulator, no model:
  - First full set: 10 of 11. One miss: a random layout (seed 6) where MoveIt found no plan.
  - After fixes: seeds 6, 7, 8 all pass (3 of 3). All four blocks on the tray: 4 of 4 repeats. The case that failed for Qwen (request 13) passes.
  - Refusals pass: pick of a block under a stack, and the unreachable red block (the arm does not move).

## 4. Bugs found and fixed tonight (iterations, all logged)
1. The first start crashed Gazebo. Cause: my edit copied the red-block grasp plugin three times, so red was welded three times. Fixed: one plugin per block.
2. Qwen request 13 (stack green on yellow, far corner) failed. Cause: for stacks I lifted the arm 6 cm too high, out of comfortable reach. Fixed: normal carry height.
3. MoveIt (OMPL) sometimes finds no plan for a goal that is reachable (error 99999). Fixed with a bounded second round: each free move gets up to 4 goals (two grasp turns, strict then slightly looser tolerance). `pick` gets ONE fallback through the home pose. Then it reports the failure. No retry loop.
4. Reading block positions (`gz topic`) timed out once after 15 s and ended a Qwen session. Fixed: the read is repeated up to 3 times (infrastructure only).
5. The random start region was moved a little away from the edge of the arm's reach (y up to 0.31).

## 4b. Tool text fix found by Sol (applied to all models)
- The pick and place descriptions said "once per block". The real limit is four in total, and a block may be picked again after it was placed. Sol refused prompt #12 because of this wrong text. Fixed.
- Added one sentence to the rules: the model has no calculation tool and does the distance arithmetic itself. Sol had said "no calculation tool is available" for the farthest and closest questions. Qwen and bonsai had already done the arithmetic themselves.
- This is a fix for every model, not tuning for one model. The Sol try 3 result is with this text. Qwen and bonsai still have to be rerun with this text (see below).

## 5. Model rehearsals (one take per prompt, 13 prompts, same agent and prompt for every model)
The 13 prompts are in `m_v4_requests.txt`. Scoring is from the independent final state (`score_v4.py`).

| Run | Result | Notes |
|---|---|---|
| Qwen3.5 9B, round 1 (code before fixes 2-4) | 11 of 13 | Miss #4 (all four on the tray): MoveIt found no plan for the third block, Qwen reported "partially completed" (honest). Miss #13: far-corner stack failure (bug 2). |
| Qwen3.5 9B, round 2 | 4 of 4 before it was paused | Stopped when another lab user started on the GPU. |
| Qwen3.5 9B, round 3 | 6 of 6 before a crash | Crash = bug 4 (one position read timed out). Not a Qwen error. |
| bonsai-2:4b, round 3 | 4 of 4 before it was stopped | Stopped because Levinson's exam started on the GPU. |
| Sol, try 1 | 1 of 13 | From request 2 on, the service returned `SafeError('error')`. It was temporary: a probe about 1 hour later worked. I never tried to sign in. |
| Sol, try 2 (old tool text) | 9 of 13 | #4: MoveIt found no plan, Sol reported it honestly. #5 and #8 (farthest / closest block): Sol said it had no calculation tool. #12 (unstack then place): Sol said the tools allow one pick per block. The last three came from my tool text, see section 4b. |
| **Sol, try 3 (corrected tool text)** | **13 of 13** | All 13 prompts pass, including all four blocks on the tray, the tower, the distance questions and both refusals. |

### Still open when I wrote this
- Qwen and bonsai have not yet completed a full 13-prompt run on the final code. Reason: Levinson's exam is using the lab GPU (his `rosa_exam` Ollama, 8.5 GB). The demo waits for a free GPU and I do not touch his job.
- A driver (`run_v4_models.sh`) keeps retrying every 15 minutes. If it finishes, the results are in `v4_models_summary.log` and the sessions under `wt-objects4/research/demo_objects_20261129/rehearsals/`. Score a session with `python score_v4.py <session>/SESSION.json`.
- What Qwen and bonsai showed so far (before the last text fix): Qwen 11 of 13 in round 1 and 6 of 6 later before a crash; bonsai 4 of 4 before it was stopped. All four-block, stacking and refusal prompts passed for them at least once.

## 5b. Is the Qwen demo able to run? (v3 and v4)
- Yes. Qwen ran the full demo through the same launcher: round 1 completed all 13 v4 prompts (11 passed), and later runs passed 6 of 6 prompts before an unrelated crash.
- Things that probably caused your difficulties (not confirmed, I could not see your screen):
  1. The first version of the launcher started our Ollama with a relative path, so the GPU guard did not recognise it as ours and waited 15 minutes for itself. Fixed.
  2. The guard waits (it looks like a freeze) whenever another process uses the lab GPU. Seen tonight: a `deepfake` Python job, `rustdesk`, and Levinson's exam. rustdesk is now ignored; the others are real and the guard correctly waits. The screen only says `[gpu-guard] ... waiting 15 minutes`.
  3. The lab needs the right VPN. Cloudflare WARP was on and the lab connection timed out until it was switched off.
  4. Typing into the demo through a pipe does not work; type at the `request>` prompt.
- If the lab is busy tomorrow, pick `sol`. It needs no lab.

## 6. GPU rules followed
- The GPU guard checks the lab before the demo starts and before every request.
- When someone else used the GPU (a `deepfake` Python job at one point, then Levinson's exam), the demo waited. I never touched their processes or files.
- Our Ollama unloads the model after 5 minutes idle, and it is stopped after each run.
- Right now nothing of ours is on the lab GPU.
- One extra fix to the guard earlier tonight: it ignores the `rustdesk` remote-desktop app (not a compute job).

## 7. Prompts that worked live (Qwen, bonsai) and how they behave
- Stack red on blue, tower of three, red on the table outside the tray: pass.
- All four on the tray: pass after the fixes (takes about 2.5 minutes).
- Farthest block to the tray, closest block and "tell me where it ended up": pass (Qwen computed the distances itself).
- Refusals: "Pick up the purple block" and "put the red block on top of itself" are refused with no arm movement.
- Qwen and bonsai print short explanations before tool calls (`model says:`). Sol prints none.

## 8. How to start (Windows, no Git Bash)
- v3 (tested): `python C:\Proj\robotics\introtorobotics\demo.py` or `demo.bat`.
- v4: `python C:\Proj\robotics\introtorobotics\demo.py --version v4`.
- Menu question: `Model:` then type `sol`, `bonsai` or `qwen`.
- Local models need the VPN (not Cloudflare WARP) and a free lab GPU.

## 9. Honest limits
- v4 is new. Each prompt was run once per model. Not a study.
- MoveIt planning failures still happen about 1 in 15 moves. The demo then reports the failure and the arm does not retry endlessly. If it happens live, say so.
- A four-block request takes 2 to 3 minutes.
- The tray, table and block poses come from the simulator, not from a camera.

## 10. Not pushed
Nothing was pushed to GitHub. Local commits only (v3 and v4 branches).
