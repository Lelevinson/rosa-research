#!/usr/bin/env bash
# our Ollama only (port 11439), our model folder; logs to runtime/logs
R=/media/naeem/d1/marvel-proj/runtime
export HOME=$R/home OLLAMA_HOST=127.0.0.1:11439
for m in "$@"; do
  echo "=== $m $(date -Is)"
  $R/bin/ollama pull "$m" 2>&1 | tr '\r' '\n' | sed 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | grep -vE '^\s*$' | tail -3
done
echo PULLS_DONE
