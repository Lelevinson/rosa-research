#!/usr/bin/env bash
# v3 overnight driver (WSL, detached in tmux): rehearse the v2 prompts with LOCAL models served by OUR Ollama on the lab GPU (through lab_tunnel_relay.py on 127.0.0.1:11439).
# For every model: wait while anything foreign uses the lab GPU, load-only check for the context (65536, else 32768/16384/8192), run the requests file with the same agent/prompt/tools as v2,
# unload, confirm the GPU is free of ours. Stops starting new models at the deadline. Gazebo/MoveIt run on the laptop (run_objects_demo.sh).
# usage: run_local_models.sh <tag> [<tag> ...]      env: REQ (requests file, default m5_requests_v3.txt), DEADLINE (default 2026-12-01T11:45), TAKE (label suffix)
# LABEL: object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only, not evaluated, not for the paper.
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D"
PY=/home/martin/.local/share/rosa-envs/research/bin/python
EP=${EP:-http://127.0.0.1:11440}
REQ=${REQ:-m5_requests_v3.txt}
DEADLINE=${DEADLINE:-2026-12-01T11:45}
TAKE=${TAKE:-01}
SUM=runs/v3_summary.log
guard() {   # prints the lab guard JSON line; echoes "free" when no foreign GPU user
  ssh.exe -o BatchMode=yes -o ConnectTimeout=15 lab-rosa 'bash /media/naeem/d1/marvel-proj/runtime/lab_gpu_check.sh' 2>/dev/null | tail -1
}
wait_free() {
  while true; do
    G=$(guard)
    echo "$G" | grep -q '"foreign": \[\]' && return 0
    echo "$(date -Is) foreign GPU user or no answer: $G - waiting 15 min" | tee -a $SUM
    [ "$(date +%Y-%m-%dT%H:%M)" \> "$DEADLINE" ] && return 1
    sleep 900
  done
}
unload() { curl -s -m 60 $EP/api/generate -d "{\"model\":\"$1\",\"prompt\":\"\",\"keep_alive\":0}" > /dev/null; }
for TAG in "$@"; do
  [ "$(date +%Y-%m-%dT%H:%M)" \> "$DEADLINE" ] && { echo "$(date -Is) $TAG: deadline passed, not started" | tee -a $SUM; continue; }
  if ! curl -s -m 20 $EP/api/tags | grep -q "\"name\":\"$TAG\""; then echo "$(date -Is) $TAG: NOT AVAILABLE in our Ollama (not pulled or the pull failed); skipped" | tee -a $SUM; continue; fi
  wait_free || { echo "$(date -Is) $TAG: GPU never free before the deadline; skipped" | tee -a $SUM; continue; }
  CTX=""
  for C in 65536 32768 16384 8192; do
    R=$($PY -B ../demo_merged_20261122/lab_load_check.py "$TAG" $C $EP 2>&1 | tail -1)
    echo "$(date -Is) $TAG load check ctx $C: $R" | tee -a $SUM
    echo "$R" | grep -q '"fully_on_gpu": true' && { CTX=$C; break; }
  done
  [ -z "$CTX" ] && { echo "$(date -Is) $TAG: does not fit fully on the GPU at 8192; skipped" | tee -a $SUM; unload "$TAG"; continue; }
  SLUG=$(echo "$TAG" | tr ':./' '___')
  NAME="v3_${SLUG}_${TAKE}"
  echo "$(date -Is) $TAG: start $NAME ctx $CTX" | tee -a $SUM
  EXTRA_ARGS="--model $TAG --endpoint $EP --num-ctx $CTX --gpu-guard --max-consecutive-errors 2 --deadline $DEADLINE" ./run_objects_demo.sh "$NAME" "$REQ" > "runs/${NAME}_driver.log" 2>&1
  echo "$(date -Is) $TAG: finished $NAME (exit $?)" | tee -a $SUM
  unload "$TAG"
  sleep 5
  echo "$(date -Is) after $TAG: $(guard)" | tee -a $SUM
done
echo "$(date -Is) DRIVER_DONE" | tee -a $SUM
