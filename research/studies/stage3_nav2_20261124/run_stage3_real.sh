#!/bin/bash
# usage: run_stage3_real.sh RUN_NAME         the REAL Stage 3 run on the laptop. NOT YET RUN. Needs, before it starts: FREEZE_STAGE3.json (freeze_stage3.py apply, after the extractor validation),
# the custody bridge file and a mode-0700 custody directory (Codex provides both), Ollama reachable, no *_RUNNING file in ~/rosa_stage3_laptop_lock/. Start it inside tmux so that a closed terminal
# does not stop it:  tmux new -s stage3 'bash research/studies/stage3_nav2_20261124/run_stage3_real.sh stage3_laptop_20261127'
# Resume after any interruption: run the SAME command again (done cells are never run again, interrupted ones are kept and redone). Stop gracefully: touch <root>/<run>/STOP.
# Status (counts only): python3 stage3_queue.py status --run RUN_NAME
cd "$(dirname "$0")"
run="${1:?run name}"
export ROSA_OLLAMA_URL="${ROSA_OLLAMA_URL:-http://192.168.56.1:11434}"        # laptop-only address; the lab has its own
: "${ROSA_ACTION_BRIDGE_FILE:?the custody bridge file (the real run never uses the dev bridge)}"
: "${ROSA_ACTION_CUSTODY_DIR:?a mode-0700 custody directory}"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-223}" ROS_LOCALHOST_ONLY=1 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
source /opt/ros/jazzy/setup.bash
PY=<REPO>/.venv/bin/python
"$PY" stage3_queue.py run --run "$run" --ollama "$ROSA_OLLAMA_URL"
code=$?
if [ $code -ne 0 ]; then                      # a non-zero end is a crash for the monitor unless the queue itself ended as stopped
  "$PY" - "$run" "$code" <<'PYEOF'
import json, sys
from pathlib import Path
sys.path.insert(0, ".")
import stage3_queue as q
p = q.DEFAULT_ROOT / sys.argv[1] / "status_laptop.json"
if p.exists():
    s = json.loads(p.read_text())
    if s.get("state") in ("running", "starting"):
        s["state"], s["exit_code"] = "crashed", int(sys.argv[2])
        p.write_text(json.dumps(s))
PYEOF
fi
exit $code
