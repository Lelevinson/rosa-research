#!/usr/bin/env bash
# Read-only GPU guard for the lab (ours only). Prints one JSON line: foreign compute processes (not our Ollama trees, not desktop daemons) and memory used.
# Our Ollama servers: runtime/bin (0.40.6) and runtime/ollama-0.40.17/bin (lfm3 only). Levinson's lives under rosa_exam and never matches.
OURS=$(pgrep -f "marvel-proj/runtime/(bin|ollama-0.40.17/bin)/ollama serve" | tr '\n' ' ')
TREE=""
for r in $OURS; do
  TREE="$TREE $r $(ps -eo pid,ppid | awk -v r=$r 'BEGIN{p[r]=1} {if(p[$2]){p[$1]=1; print $1}}' | tr '\n' ' ')"
done
python3 - "$TREE" <<'PY'
import json, subprocess, sys
tree = set(sys.argv[1].split())
apps = subprocess.run(['nvidia-smi', '--query-compute-apps=pid,process_name,used_memory', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout.strip().splitlines()
mem = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout.strip()
ignore = ('gnome-remote-desktop', 'rustdesk', 'Xorg', 'gnome-shell', 'Xwayland')
foreign = []
for line in apps:
    pid, name, used = [x.strip() for x in line.split(',')]
    if pid in tree or any(i in name for i in ignore):
        continue
    if int(used) < 1024:   # small idle process (for example an idle model server of someone else): it cannot get in the way of a 7 GB model on a 16 GB GPU; we never touch it
        continue
    foreign.append({'pid': pid, 'name': name, 'mib': used})
print(json.dumps({'foreign': foreign, 'gpu_mem_used_mib': mem, 'our_ollama_pids': sorted(tree)[:3]}))
PY
