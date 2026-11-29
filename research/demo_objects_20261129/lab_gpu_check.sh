#!/usr/bin/env bash
# Read-only GPU guard for the lab (ours only). Prints one JSON line: foreign compute processes (not our Ollama tree, not desktop daemons) and memory used.
OURS=$(pgrep -f "marvel-proj/runtime/bin/ollama serve" | head -1)
TREE=""
if [ -n "$OURS" ]; then
  TREE="$OURS $(ps -eo pid,ppid | awk -v r=$OURS 'BEGIN{p[r]=1} {if(p[$2]){p[$1]=1; print $1}}' | tr '\n' ' ')"
fi
python3 - "$TREE" <<'PY'
import json, subprocess, sys
tree = set(sys.argv[1].split())
apps = subprocess.run(['nvidia-smi', '--query-compute-apps=pid,process_name,used_memory', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout.strip().splitlines()
mem = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout.strip()
ignore = ('gnome-remote-desktop', 'Xorg', 'gnome-shell', 'Xwayland')
foreign = []
for line in apps:
    pid, name, used = [x.strip() for x in line.split(',')]
    if pid in tree or any(i in name for i in ignore):
        continue
    foreign.append({'pid': pid, 'name': name, 'mib': used})
print(json.dumps({'foreign': foreign, 'gpu_mem_used_mib': mem, 'our_ollama_pid': sorted(tree)[0] if tree else None}))
PY
