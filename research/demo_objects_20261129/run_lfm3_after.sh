#!/usr/bin/env bash
# v3: lfm3:1.7b only (needs Ollama >= 0.40.13; owner approved a second instance of 0.40.17, the version Levinson's exam used, from OUR OWN folder on the lab data disk, separate port 11440,
# our own model folder models-lfm3; run AFTER the other models finished). Logged as a VERSION DEVIATION (the other models ran on 0.40.6). Never touches Levinson's Ollama (11435), folder or processes.
# Waits for the main driver (DRIVER_DONE in runs/v3_summary.log), then: start instance -> tunnel relay on 11440 -> pull lfm3 -> run the same rehearsal -> stop instance and relay.
# LABEL: demonstration only, not evaluated, not for the paper.
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D"
PY=/home/martin/.local/share/rosa-envs/research/bin/python
R=/media/naeem/d1/marvel-proj/runtime
SUM=runs/v3_summary.log
until grep -q DRIVER_DONE $SUM 2>/dev/null; do sleep 60; done
echo "$(date -Is) lfm3: main driver finished; starting the Ollama 0.40.17 instance (port 11440, our folder) [VERSION DEVIATION from 0.40.6]" | tee -a $SUM
ssh.exe -o BatchMode=yes lab-rosa "tmux kill-session -t marvel-objv3-ollama17 2>/dev/null; mkdir -p $R/../models-lfm3; tmux new-session -d -s marvel-objv3-ollama17 \"cd $R && HOME=$R/home OLLAMA_HOST=127.0.0.1:11440 OLLAMA_MODELS=/media/naeem/d1/marvel-proj/models-lfm3 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_KEEP_ALIVE=5m $R/ollama-0.40.17/bin/ollama serve > $R/logs/objv3-ollama17.log 2>&1\"; sleep 6; curl -s -m 5 127.0.0.1:11440/api/version" 2>&1 | tail -1 | tee -a $SUM
tmux kill-session -t lab_tunnel17 2>/dev/null
tmux new-session -d -s lab_tunnel17 "while true; do $PY -B lab_tunnel_relay.py 11440 11440 >> runs/lab_tunnel17.log 2>&1; sleep 3; done"
sleep 5
echo "$(date -Is) lfm3: pull" | tee -a $SUM
ssh.exe -o BatchMode=yes lab-rosa "HOME=$R/home OLLAMA_HOST=127.0.0.1:11440 $R/ollama-0.40.17/bin/ollama pull lfm3:1.7b 2>&1 | tr '\r' '\n' | grep -vE '^\s*$' | tail -2; curl -s 127.0.0.1:11440/api/tags | python3 -c 'import sys,json;[print(m[\"name\"],m[\"digest\"][:12],round(m[\"size\"]/1e9,2)) for m in json.load(sys.stdin)[\"models\"]]'" 2>&1 | tee -a $SUM
# same driver, other endpoint
sed 's#^EP=http://127.0.0.1:11439#EP=${EP:-http://127.0.0.1:11440}#; s#marvel-proj/runtime/bin/ollama serve#marvel-proj/runtime/ollama-0.40.17/bin/ollama serve#' run_local_models.sh > run_local_models_lfm3.sh
chmod +x run_local_models_lfm3.sh
TAKE=01 ./run_local_models_lfm3.sh lfm3:1.7b
# stop the instance and the relay
ssh.exe -o BatchMode=yes lab-rosa "tmux kill-session -t marvel-objv3-ollama17 2>/dev/null; sleep 3; ps -eo pid,cmd | grep -c 'ollama-0.40.17/bin/ollama' ; nvidia-smi --query-gpu=memory.used --format=csv,noheader" 2>&1 | tail -2 | tee -a $SUM
tmux kill-session -t lab_tunnel17 2>/dev/null
echo "$(date -Is) LFM3_DONE" | tee -a $SUM
