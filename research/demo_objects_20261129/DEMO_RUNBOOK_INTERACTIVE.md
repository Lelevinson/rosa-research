# Interactive demo runbook (Milestone 0), Sol only, laptop

**Always show this label:** merged method (Levinson M + Martin bounded macro), Sol, demonstration only, not evaluated. Credit: method M components (Levinson); bounded macro `run_skill` (Martin).
This file is NEW and separate: the frozen `research/demo_merged_20261122/DEMO_RUNBOOK.md` is not modified (it remains the fallback arm-demo runbook).

## Before the audience (5 min)
1. Laptop on power; close heavy programs (Gazebo + Sol use a lot of memory; WSL has about 7 GB).
2. Nothing else on Gazebo: in WSL `ps -eo cmd | grep -E "gz sim|ros2_control_node" | grep -v grep` must print nothing (else `pkill -INT -f "ros2 launch ur_simulation_gz"; pkill -f "gz sim"; pkill -f ros2_control_node`).
3. Sol sign-in must still work (it expires). If a run says `invalid_grant`, sign in again BEFORE the show; never on stage.
4. His files at `C:\Proj\robotics\introtorobotics\his-M-e233cf5\` (the script verifies all 26 hashes before use).

## Start (Windows terminal, Git Bash, large font)
```
MSYS_NO_PATHCONV=1 wsl.exe -d Ubuntu-24.04 -- bash -c 'cd /mnt/c/Proj/robotics/introtorobotics/wt-objects/research/demo_objects_20261129 && source /opt/ros/jazzy/setup.bash && /home/martin/.local/share/rosa-envs/research/bin/python -B interactive_demo.py rehearsals/show_01'
```
Use a NEW folder name every time (`show_02`, ...). It starts the simulator (about 30 s), opens the Sol session, resets the arm to home, then shows `request>`.

## At the prompt
- Type one request and press Enter. The tool calls print live (`model asks`, `>> tool`, `<< result`, `[macro] ...`), then `ANSWER`, the independent final state and the counts.
- `reset` puts the arm back to home. `quit` (or Ctrl+D) closes the simulator.
- The arm is reset to home before each request (so every request starts the same). Use `--keep-state` to turn that off.
- Prompts that worked in the rehearsal (frozen arm demo style):
  1. `Which node publishes /joint_states, and what are the current shoulder_pan_joint and wrist_3_joint positions? Answer as a JSON object.` (his method: menu tools)
  2. `Check that the arm is ready to move. If it is ready, move it to park_right. Report readiness and the final shoulder_pan_joint position as a JSON object.` (macro: inspection, then movement)
  3. `Move the arm to stage_left, then confirm with a fresh joint sample. Report the final wrist_3_joint position as a JSON object.` (macro movement, verified)

## Rehearsal without typing (what was run)
`bash run_interactive_tmux.sh <name> rehearsal0_requests.txt` runs the 9 requests in a detached WSL tmux session with the log in `rehearsals/<name>.log` (survives a VS Code restart).

## If it stalls
Ctrl+C, then `pkill -INT -f "ros2 launch ur_simulation_gz"; pkill -f "gz sim"; pkill -f ros2_control_node` in WSL. Fall back to the recorded backup video (`demo_merged_20261122/DEMO_BACKUP_take8_visual.mp4`) and say it is a recording.

---

# Objects demo (pick and place) - Sol, laptop

**Always show this label:** object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only, not evaluated. Merged method (Levinson M + Martin bounded macro) plus object tools. The existing arm demo above stays the fallback.
**Say plainly:** the arm sees objects through the simulator (it is told where the block is, it does not use a camera). The gripper is a simple simulated two-finger gripper; when it has closed on the block the simulator attaches the block to the gripper ("grasp assist") and detaches it when the gripper opens. Motion planning is MoveIt 2.

## Start (one command, Windows terminal, Git Bash, large font)
```
MSYS_NO_PATHCONV=1 wsl.exe -d Ubuntu-24.04 -- bash -c 'cd /mnt/c/Proj/robotics/introtorobotics/wt-objects/research/demo_objects_20261129 && ./run_objects_demo.sh show_01'
```
Use a NEW name each time (`show_02`, ...). It starts the simulation and MoveIt (about 60 s), opens the Sol session, sets the world to its start pose (arm home, gripper open, red block at x 0.45 y 0.10, tray at x 0.45 y -0.28), then shows `request>`. At the end (`quit`) it stops the simulation. Before starting: nothing else on Gazebo (`./cleanup_tmux.sh` in WSL cleans our own leftovers); Sol sign-in must work (sign in again BEFORE the show if it says `invalid_grant`).
Optional 3D view (viewer only): in a second WSL terminal `./watch_gui_objects.sh runs/show_01/gz_partition.txt` right after starting; the window opens after about 25 s with the camera on the table.

## Prompts that were rehearsed live with Sol (3 takes each, all passed in the v2 prompt, `STATUS.md`)
1. `Where is the red block?` reads the pose (ground truth) and answers.
2. `Pick up the red block.` pick routine (read pose, move above, descend, close, grasp assist, lift, verify it moved up with the gripper).
3. `Put the red block on the tray.` pick then place (lower, open and detach, retreat, verify it rests in the tray).
4. `Put the red block on the tray.` again, when it is already there: it says it is already satisfied and does not move.
5. `Make me a cup of coffee.` out of scope: it refuses and does not move.
At the prompt: `reset` puts the arm home, opens the gripper and puts the block back; `quit` ends. The world is NOT reset between requests, so you can pick and place as separate requests.

## What you will see
Every tool call prints live (`model asks`, `>> tool`, `[object] pick -> OK`, `<< result`), then `ANSWER`, the independent final state (block position, held, on tray) and the counts. Each pick or place takes about 15 s.

## Limits (say them)
One red block and one tray; reachable table region only; laptop physics; the grasp assist, not friction, holds the block; ground-truth poses; Sol only; hand-picked prompts, a demonstration, not an evaluation. Pick-and-place that fails reports the failing step and does not retry.

## If it stalls
Ctrl+C, `./cleanup_tmux.sh` in WSL, then show the recorded video `DEMO_BACKUP_objects_take1_visual.mp4` (zoomed Gazebo view with the real tool-call log, say it is a recording) or run the arm demo from the first part of this runbook.

---

# Objects demo v2 (two blocks) - branch member/martin-objects-v2, Sol, laptop

**Labels (say them):** object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only, not evaluated. The first objects demo (branch member/martin-objects) and the arm demo stay as fallbacks.
Same one-command start as above, from the folder `wt-objects2/research/demo_objects_20261129`:
```
MSYS_NO_PATHCONV=1 wsl.exe -d Ubuntu-24.04 -- bash -c 'cd /mnt/c/Proj/robotics/introtorobotics/wt-objects2/research/demo_objects_20261129 && ./run_objects_demo.sh show_01'
```
Start layout: red block x 0.45 y 0.10, blue block x 0.58 y -0.08, tray x 0.45 y -0.28 (wider tray than v1: two blocks fit side by side).

## Commands at the prompt (not sent to the model)
- `reset` arm home, gripper open, both blocks back to the start layout.
- `random <seed>` from now on every request starts from a fixed-seed random layout of both blocks (reachable, not overlapping, clear of the tray); seed used is seed + request number and is printed and logged. `fixed` turns it off.
- `unreachable` puts the RED block out of the arm's reach (x 0.95) for the refusal demo.
- `quit`.

## Prompts rehearsed live with Sol (3 takes each; results in `STATUS.md`)
1. `Put the blue block on the tray` (start layout)
2. `Put the red block on the tray` after `random 1000` (random positions)
3. `Which block is closer to the tray?` after `random 2000` (the model reads both poses and computes; answer is checked against ground truth)
4. `Put both blocks on the tray` (start layout; two pick-and-place rounds, about 70 s; the blocks take two different tray slots)
5. `Pick up the red block` after `unreachable`: the pick tool refuses ("outside the reachable region"); the arm does not move.
Order used in the rehearsal: `fixed`, `reset`, prompt 1, `random 1000`, prompt 2, `random 2000`, prompt 3, `fixed`, `reset`, prompt 4, `unreachable`, prompt 5 (file `m5_requests_v2.txt`).

## Say plainly
Each pick or place takes about 15 s. A free move is tried once with the grasp turned one way and, only if MoveIt has no plan, once turned 180 degrees (the gripper is symmetric); then it reports the failure. Nothing is retried beyond that. The arm sees objects through the simulator, not a camera.

## Fallback video
`DEMO_BACKUP_objects_v2_both_blocks_visual.mp4` (80 s, "Put both blocks on the tray", zoomed Gazebo view with both blocks next to the real tool-call log; say it is a recording). Older: `DEMO_BACKUP_objects_take1_visual.mp4` (one block).

---

# v3: local models on the lab GPU (branch member/martin-objects-v3) - demonstration only, not evaluated
Same labels as v2. Only if you want a LOCAL model instead of Sol (Sol is the safe default). Gazebo and MoveIt stay on the laptop; only the model runs on the lab GPU.
1. Lab: check `bash /media/naeem/d1/marvel-proj/runtime/lab_gpu_check.sh` (via `ssh lab-rosa`): `foreign` must be empty, else someone else uses the GPU. Then start OUR Ollama (never Levinson's, port 11435): `tmux new-session -d -s marvel-objv3-ollama "cd /media/naeem/d1/marvel-proj/runtime && HOME=/media/naeem/d1/marvel-proj/runtime/home OLLAMA_HOST=127.0.0.1:11439 OLLAMA_MODELS=/media/naeem/d1/marvel-proj/models OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 /media/naeem/d1/marvel-proj/runtime/bin/ollama serve"`.
2. Laptop (WSL): in a tmux session run `python -B lab_tunnel_relay.py 11439 11439` from this folder (research env python; it uses the Windows ssh.exe key login, no password).
3. Start the demo: `EXTRA_ARGS="--model bonsai-2:4b --num-ctx 65536 --gpu-guard" ./run_objects_demo.sh show_01` (best model of the rehearsal; qwen3.5:9b is the runner-up). Same prompts as v2.
4. Afterwards stop the Ollama tmux session on the lab and the tunnel; the GPU should show about 362 MiB (desktop daemon only).
Fallback videos: `DEMO_BACKUP_objects_v3_bonsai_both_blocks_visual.mp4` (local bonsai-2:4b), `DEMO_BACKUP_objects_v2_both_blocks_visual.mp4` (Sol).

---

# v4: four blocks, larger tray, stacking (branch member/martin-objects-v4) - demonstration only, not evaluated
Labels as before: object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only, not evaluated, not for the paper. v3 stays the tested default; v4 is optional.
Start (Windows, no Git Bash needed): `python C:\Proj\robotics\introtorobotics\demo.py --version v4` (menu: sol / bonsai / qwen), or `demo.bat --version v4`. Without `--version v4` it starts v3.
What is new:
- Four blocks: red_block, blue_block, green_block, yellow_block (same size). Larger tray with four slots.
- `place(object, target)` targets: `tray`, `table` (a free spot on the table outside the tray), `on_<block>` (stack on another block, at most three high).
- A block with another block on top cannot be picked (refused, the arm does not move). The pick limit is four per request.
- Same commands: reset, random <seed>, fixed, unreachable, quit.
Prompts to try (see `STATUS_V4.md` / the report for which ones worked with which model):
- Stack the red block on top of the blue block.
- Build a tower with the blue block at the bottom, the green block in the middle and the red block on top.
- Put the red block outside the tray, on the table.
- Put all four blocks on the tray.
- Put the block that is farthest from the tray on the tray.
- Put the yellow block on the tray first, then the green block.
- Put the red block on the tray and the blue block on top of the green block.
- Which block is closest to the tray? Put it on the tray and tell me where it ended up.
- Put the blue block on the tray, then stack the green block on top of the red block outside the tray.
- Pick up the purple block. (refused: no such block)
- Put the red block on top of itself. (refused)
Notes: each pick or place takes about 15 s, so a four-block request takes 2 to 3 minutes. MoveIt sometimes finds no plan for a reachable goal; each move gets up to four goals and `pick` one fallback via the home pose, then the tool reports the failure and the arm does not retry again (say so if it happens). Check: `python m_v4_scripted.py` (no model; `run_v4_scripted.sh <name>` in WSL) passed 13/13 plus 4/4 repeats of the four-blocks-on-the-tray case.

