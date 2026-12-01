"""Warm-up for the local-model demo (runs in WSL, stdlib only): loads the model into our Ollama (through the tunnel) so the first request is fast, and prints how much of it sits on the GPU.
usage: python warm_local.py <model> <num_ctx> [endpoint]      LABEL: demonstration only, not evaluated, not for the paper."""
import json
import sys
import urllib.request

model, ctx = sys.argv[1], int(sys.argv[2])
base = sys.argv[3] if len(sys.argv) > 3 else 'http://127.0.0.1:11439'


def call(path, body=None, timeout=600):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


tags = [m['name'] for m in call('/api/tags', timeout=20)['models']]
if model not in tags:
    print('MODEL NOT FOUND in our Ollama:', model, 'available:', tags)
    sys.exit(2)
call('/api/generate', {'model': model, 'prompt': '', 'keep_alive': '45m', 'options': {'num_ctx': ctx}, 'stream': False})
for m in call('/api/ps', timeout=20)['models']:
    if m['name'] == model:
        pct = round(100.0 * m.get('size_vram', 0) / max(m['size'], 1))
        print('loaded %s ctx %d: %d%% on the GPU' % (model, ctx, pct))
        sys.exit(0 if pct >= 99 else 3)
print('model not listed as loaded')
sys.exit(4)
