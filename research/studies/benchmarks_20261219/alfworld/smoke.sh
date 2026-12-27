#!/bin/bash
# ALFWorld smoke test: games rank 1-3 of games_order.json x 3 systems, lfm3:1.7b (small and fast), seed 1. Output dir given as $1.
export ROSA_OLLAMA_URL=http://172.30.80.1:11434
cd "$(dirname "$0")"
for rank in 1 2 3; do
  game=$(python3 -c "import json;print(json.load(open('games_order.json'))['order'][$rank-1]['game'])")
  for system in XM XE1 XS0; do
    dir="$1/${system}_rank${rank}"
    [ -e "$dir/result.json" ] && continue
    rm -rf "$dir"
    timeout 900 uv run --no-sync --offline --project <REPO> python -B run_alfworld.py --system $system --model lfm3:1.7b --game "$game" --seed 1 --out "$dir" > "$1/${system}_rank${rank}.log" 2>&1
  done
done
echo finished > "$1/DONE"
