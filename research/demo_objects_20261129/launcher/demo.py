"""One-click launcher for the objects demo (Windows, plain Python, no Git Bash needed).

  python demo.py                 menu: sol / bonsai / qwen
  python demo.py --model sol     Sol (laptop only, safest)
  python demo.py --model bonsai  local bonsai-2:4b on the lab GPU
  python demo.py --model qwen    local qwen3.5:9b on the lab GPU
  python demo.py --version v4    four blocks, larger tray, stacking (new)
  python demo.py --where local   run the model on this laptop (Ollama on Windows) instead of the lab
  python demo.py --where lab     run the model on the lab GPU over SSH (default)
  python demo.py --dry-run       print every step, run nothing
  python demo.py --no-viewer     do not open the Gazebo window

Local models: checks the lab GPU is free, starts OUR Ollama on the lab (never Levinson's), starts the tunnel, warms the model up, runs the demo, then stops
the Ollama and the tunnel again (also when you press Ctrl+C). Gazebo and MoveIt always run on the laptop (WSL).
LABEL: object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only, not evaluated, not for the paper."""
import argparse
import json
import socket
import subprocess
import sys
import threading
import time
import urllib.request

DISTRO = 'Ubuntu-24.04'
ROOT = '/mnt/c/Proj/robotics/introtorobotics'
DEMOS = {'v3': ROOT + '/wt-objects3/research/demo_objects_20261129', 'v4': ROOT + '/wt-objects4/research/demo_objects_20261129'}
DEMO = DEMOS['v3']
PY = '/home/martin/.local/share/rosa-envs/research/bin/python'
LAB = '/media/naeem/d1/marvel-proj'
PORT = 11439
EP = 'http://127.0.0.1:%d' % PORT
OLLAMA_SESSION = 'marvel-objv3-ollama'
TUNNEL_SESSION = 'lab_tunnel'
MODELS = {'sol': None, 'bonsai': 'bonsai-2:4b', 'qwen': 'qwen3.5:9b'}
PROMPTS = '''
Commands:
  reset            arm home, gripper open, blocks back to the start layout
  random <seed>    random block positions, e.g. random 1000
  fixed            back to the default block positions
  unreachable      move the red block out of the arm's reach
  quit             stop the demo
'''

DRY = False
LOCAL_OLLAMA = 11434      # the Ollama that runs on Windows
RELAY_PORT = 11440        # Windows port that WSL talks to (forwarded to the Windows Ollama)


def _pipe(a, b):
    try:
        while True:
            data = a.recv(65536)
            if not data:
                break
            b.sendall(data)
    except Exception:
        pass
    finally:
        for sock in (a, b):
            try:
                sock.close()
            except Exception:
                pass


def _serve_relay(srv):
    while True:
        try:
            c, _ = srv.accept()
            u = socket.create_connection(('127.0.0.1', LOCAL_OLLAMA))
        except OSError:
            return
        threading.Thread(target=_pipe, args=(c, u), daemon=True).start()
        threading.Thread(target=_pipe, args=(u, c), daemon=True).start()


def say(text):
    print('[demo] ' + text, flush=True)


def wsl_args(cmd):
    return ['wsl.exe', '-d', DISTRO, '--', 'bash', '-c', cmd]


def run(args, label, check=False, timeout=120, interactive=False):
    say(label + (' (dry run)' if DRY else ''))
    if DRY:
        print('    ' + ' '.join(args), flush=True)
        return 0, ''
    if interactive:
        return subprocess.call(args), ''
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, 'timeout'
    out = (p.stdout or '') + (p.stderr or '')
    if check and p.returncode != 0:
        say('FAILED: ' + label + '\n' + out.strip()[-600:])
        raise SystemExit(1)
    return p.returncode, out


def lab(cmd, label, check=False, timeout=60):
    return run(['ssh.exe', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', 'lab-rosa', cmd], label, check, timeout)


def wsl(cmd, label, check=False, timeout=120, interactive=False):
    return run(wsl_args(cmd), label, check, timeout, interactive)


def gpu_free():
    rc, out = lab('bash %s/runtime/lab_gpu_check.sh' % LAB, 'lab: check that nobody else uses the GPU (read-only)', timeout=60)
    if DRY:
        return True
    try:
        info = json.loads(out.strip().splitlines()[-1])
    except Exception:
        say('Cannot read the lab GPU check (VPN on? lab reachable?): ' + out.strip()[-300:])
        return False
    say('GPU: %s MiB used, foreign processes: %s' % (info.get('gpu_mem_used_mib'), info.get('foreign')))
    return not info.get('foreign')


def start_local(tag, ctx, cpu=False):
    if cpu:
        say('CPU mode: our Ollama on the lab runs on the CPU only. The GPU and the other jobs on it are not touched. It is slow.')
    elif not gpu_free():
        say('STOP: the lab GPU is not free (or not reachable). Use Sol, or try again later.')
        raise SystemExit(2)
    ollama = ("tmux kill-session -t %s 2>/dev/null; tmux new-session -d -s %s 'cd %s/runtime && HOME=%s/runtime/home OLLAMA_HOST=127.0.0.1:%d "
              "OLLAMA_MODELS=%s/models OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_KEEP_ALIVE=5m %s%s/runtime/bin/ollama serve > %s/runtime/logs/objv3-ollama.log 2>&1'"
              % (OLLAMA_SESSION, OLLAMA_SESSION, LAB, LAB, PORT, LAB, 'CUDA_VISIBLE_DEVICES=-1 ' if cpu else '', LAB, LAB))
    lab(ollama, 'lab: start OUR Ollama (port %d, our model folder)' % PORT, check=True)
    tunnel = ("tmux kill-session -t %s 2>/dev/null; tmux new-session -d -s %s 'cd %s && while true; do %s -B lab_tunnel_relay.py %d %d >> runs/lab_tunnel.log 2>&1; sleep 3; done'"
              % (TUNNEL_SESSION, TUNNEL_SESSION, DEMO, PY, PORT, PORT))
    wsl(tunnel, 'laptop: start the tunnel to the lab', check=True)
    say('waiting for our Ollama through the tunnel ...')
    ok = DRY
    for _ in range(30):
        if DRY:
            break
        rc, out = wsl('curl -s -m 5 %s/api/version' % EP, 'check Ollama', timeout=30)
        if 'version' in out:
            say('Ollama answers: ' + out.strip())
            ok = True
            break
        time.sleep(3)
    if not ok:
        say('STOP: our Ollama does not answer through the tunnel.')
        raise SystemExit(3)
    rc, out = wsl('cd %s && %s -B warm_local.py %s %d %s' % (DEMO, PY, tag, ctx, EP), 'warm up %s (loads it onto the lab GPU, can take a minute)' % tag, timeout=900)
    if not DRY:
        say(out.strip()[-200:])
        if rc != 0 and not (cpu and rc == 3):
            say('STOP: the model did not load fully on the GPU (see above).')
            raise SystemExit(4)


def start_laptop(tag, ctx):
    """Model on this laptop: the Windows Ollama. WSL cannot see Windows localhost, so a small relay inside this script forwards a Windows port to it."""
    global EP
    say('model on this laptop (RTX 4050, 6 GB). The lab is not used.')
    try:
        tags = [m['name'] for m in json.load(urllib.request.urlopen('http://127.0.0.1:%d/api/tags' % LOCAL_OLLAMA, timeout=10))['models']]
    except Exception:
        say('STOP: Ollama is not running on this laptop (start the Ollama app first).')
        raise SystemExit(3)
    if tag not in tags:
        say('STOP: %s is not installed on this laptop (installed: %s). Use --where lab, or a model that is installed.' % (tag, ', '.join(tags) or 'none'))
        raise SystemExit(3)
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('0.0.0.0', RELAY_PORT))
    srv.listen(8)
    threading.Thread(target=_serve_relay, args=(srv,), daemon=True).start()
    if DRY:
        return
    rc, out = wsl("ip route | grep default | cut -d' ' -f3", 'find the Windows address seen from WSL', timeout=30)
    gw = out.strip().splitlines()[-1] if out.strip() else ''
    EP = 'http://%s:%d' % (gw, RELAY_PORT)
    rc, out = wsl('curl -s -m 8 %s/api/version' % EP, 'check that WSL reaches the laptop Ollama', timeout=30)
    if 'version' not in out:
        say('STOP: WSL cannot reach the laptop Ollama at %s (Windows firewall? allow Python on private networks).' % EP)
        raise SystemExit(3)
    say('Ollama answers: ' + out.strip())
    rc, out = wsl('cd %s && %s -B warm_local.py %s %d %s' % (DEMO, PY, tag, ctx, EP), 'warm up %s on the laptop (can take a few minutes)' % tag, timeout=1200)
    say(out.strip()[-200:])
    if rc not in (0, 3):
        say('STOP: the laptop Ollama could not load the model (see above). Qwen3.5 needs a newer Ollama than the one installed here (0.24); update Ollama on Windows, or use --where lab.')
        raise SystemExit(4)
    if rc == 3:
        say('Note: the model does not fit the 6 GB GPU fully; part runs on the CPU, so it is slow.')


def stop_local():
    say('stopping our Ollama on the lab and the tunnel ...')
    wsl("tmux kill-session -t %s 2>/dev/null; echo done" % TUNNEL_SESSION, 'laptop: stop the tunnel', timeout=30)
    lab('tmux kill-session -t %s 2>/dev/null; sleep 3; nvidia-smi --query-gpu=memory.used --format=csv,noheader' % OLLAMA_SESSION, 'lab: stop our Ollama (GPU should fall to about 362 MiB)', timeout=60)


def main():
    global DRY
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', choices=list(MODELS))
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-viewer', action='store_true')
    ap.add_argument('--where', choices=['lab', 'local'], help='lab = model on the lab GPU over SSH (default); local = model on this laptop')
    ap.add_argument('--version', choices=list(DEMOS), default='v3', help='v3 = two blocks (tested); v4 = four blocks, larger tray, stacking and table targets')
    ap.add_argument('--requests', help='scripted run: a requests file in the demo folder (one request or command per line) instead of typing')
    ap.add_argument('--num-ctx', type=int, default=65536)
    a = ap.parse_args()
    DRY = a.dry_run
    global DEMO
    DEMO = DEMOS[a.version]
    print(PROMPTS, flush=True)
    key = a.model
    while key not in MODELS:
        key = input('Model: ').strip().lower() or 'sol'
    tag = MODELS[key]
    where = a.where
    if tag and not where:
        while where not in ('lab', 'local'):
            where = input('Run the model on the lab (SSH) or on this laptop? [lab/local] ').strip().lower() or 'lab'
    name = 'show_%s_%s' % (time.strftime('%m%d_%H%M'), key)
    say('model: %s | where: %s | run name: %s' % (tag or 'Sol', {'lab': 'lab GPU over SSH', 'cpu': 'lab CPU only (slow)', 'local': 'this laptop'}[where] if tag else 'hosted', name))
    rc, out = wsl('echo ok', 'check WSL', timeout=60)
    if not DRY and 'ok' not in out:
        say('WSL does not answer: ' + out[-200:])
        return 1
    viewer = None
    try:
        if tag and where in ('lab', 'cpu'):
            start_local(tag, a.num_ctx, cpu=(where == 'cpu'))
        elif tag:
            start_laptop(tag, min(a.num_ctx, 32768))
        else:
            say('Sol needs its sign-in to be valid. If it says invalid_grant, sign in again first.')
        wsl('cd %s && ./cleanup_tmux.sh > /dev/null 2>&1; echo cleaned' % DEMO, 'laptop: clean leftovers of earlier runs', timeout=120)
        if not a.no_viewer and not DRY:
            say('opening the Gazebo window in about 40 s (it waits for the simulator)')
            viewer = subprocess.Popen(wsl_args('cd %s && ./watch_gui_objects.sh runs/%s/gz_partition.txt' % (DEMO, name)), creationflags=0x08000000,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ctx = a.num_ctx if where in ('lab', 'cpu') else min(a.num_ctx, 32768)
        extra = '' if not tag else "EXTRA_ARGS='--model %s --endpoint %s --num-ctx %d%s' " % (tag, EP, ctx, ' --gpu-guard' if where == 'lab' else '')
        say('starting the simulator and the demo (about 60 s) ...')
        wsl('cd %s && %s./run_objects_demo.sh %s %s' % (DEMO, extra, name, a.requests or ''), 'run the demo', interactive=True)
    except KeyboardInterrupt:
        say('Ctrl+C: cleaning up')
    finally:
        if viewer:
            viewer.terminate()
        wsl('cd %s && ./cleanup_tmux.sh > /dev/null 2>&1; echo cleaned' % DEMO, 'laptop: stop simulator and leftovers', timeout=120)
        if tag and where in ('lab', 'cpu'):
            stop_local()
        say('done.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
