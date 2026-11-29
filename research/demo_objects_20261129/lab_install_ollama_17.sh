#!/usr/bin/env bash
# Our own copy of Ollama 0.40.17 (for lfm3 only). Data disk only, nothing started here.
R=/media/naeem/d1/marvel-proj/runtime/ollama-0.40.17
cd $R || exit 1
V=v0.40.17
curl -sL -o ollama-linux-amd64.tar.zst https://github.com/ollama/ollama/releases/download/$V/ollama-linux-amd64.tar.zst
curl -sL -o sha256sum.txt https://github.com/ollama/ollama/releases/download/$V/sha256sum.txt
grep ollama-linux-amd64.tar.zst sha256sum.txt > want.txt; sha256sum ollama-linux-amd64.tar.zst > got.txt
echo want: $(cut -d' ' -f1 want.txt); echo got:  $(cut -d' ' -f1 got.txt)
if [ "$(cut -d' ' -f1 want.txt)" = "$(cut -d' ' -f1 got.txt)" ]; then tar --zstd -xf ollama-linux-amd64.tar.zst && ls bin && HOME=/media/naeem/d1/marvel-proj/runtime/home ./bin/ollama --version 2>&1 | tail -1; else echo HASH_MISMATCH; fi
echo INSTALL_DONE
