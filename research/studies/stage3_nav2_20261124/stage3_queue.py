#!/usr/bin/env python3
"""Queue driver for the REAL Stage 3 run on the LAPTOP (owner decision 2026-11-26: the primary run is on the laptop, the exact frozen environment). Written 2026-11-26. NOT YET RUN against a real
custody bridge; the plan, resume, status and stop logic are tested with a stub worker (tests/test_stage3_queue.py).

    python3 stage3_queue.py plan   [--task-ids a,b,c]                    print the plan size and the first cells (task ids come from the custody bridge's task_ids(), opaque)
    python3 stage3_queue.py run    --run NAME [--root DIR] [--task-ids ...] [--seeds 1001,1002] [--allow-unfrozen] [--dry-run --worker-cmd "..."]
    python3 stage3_queue.py status --run NAME [--root DIR]                whitelisted counts only (no task id, no answer, no trace)

PLAN (fixed here, before any cell): seeds first (all cells of seed 1001 before any cell of 1002, so an interruption leaves complete seeds behind); within a seed by MODEL (one warm-up call per
model); within a model by TASK; for each (seed, model, task) the three systems XM, XE1, XS0 are ADJACENT, so a comparison unit is complete or absent, never half. The order of the three systems
rotates deterministically with (seed index + task index) so that no system always goes first. the number of cells is tasks x 3 systems x 4 models x seeds, with the tasks taken from the bridge's task_ids() (never a hardcoded count; the pool is 9 tasks, so 216 cells for 2 seeds).
RESUME: a cell with `custody_result.json` is done and is never run again; a cell folder without it (interrupted) is moved to `interrupted/` (kept, never deleted) and the cell is run again; a cell
recorded in `skipped.jsonl` stays skipped unless --retry-skipped. A worker killed at the wall limit (900 s per cell, identical for every system) is an OUTCOME (`episode_timeout`), not retried.
RETRY POLICY (as the dev runs): a pre-start fixture failure or a worker that left no result is retried ONCE; a second failure skips the cell and is recorded; 3 skips in a row pause the queue
(`paused_infrastructure`) instead of burning through the plan.
RULES KEPT: seeds of 101-105 and anything below 1001 are refused; no *_RUNNING file of another party in ~/rosa_stage3_laptop_lock/ (BUILDER_RUNNING is created before and deleted only after a clean
stop); the frozen files must pass `freeze_stage3.py check` (unless --allow-unfrozen, for rehearsals only); a custody bridge is required (no dev bridge fallback); Ollama is never started by this driver;
a STOP file in the run folder ends the queue after the current cell.
STATUS file `status_laptop.json` (compatible with the monitor's fields): state, done, skipped, total, per-seed counts, current model and system (never the task), heartbeat, disk, GPU, Ollama.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
MODELS = ["lfm3:1.7b", "qwen3.5:9b", "gpt-oss:20b", "bonsai-2:4b"]          # the four core models (exam_spec_stage2.json)
SYSTEMS = ["XM", "XE1", "XS0"]
SEEDS = [1001, 1002]
FIRST_REAL_SEED = 1001
CELL_WALL_SECONDS = 900
CONSECUTIVE_SKIPS_TO_PAUSE = 3
LOCK_DIR = Path.home() / "rosa_stage3_laptop_lock"
DEFAULT_ROOT = REPO / "research" / "_artifacts" / "exam"
HEARTBEAT_SECONDS = 20


# ---------------------------------------------------------------- plan
def valid_seed(seed: int) -> bool:
    return seed >= FIRST_REAL_SEED


def make_plan(task_ids, seeds=SEEDS, models=MODELS, systems=SYSTEMS):
    if not all(valid_seed(s) for s in seeds):
        raise ValueError(f"seeds must be {FIRST_REAL_SEED} or higher (101-105 were used in the custodian's checks): {seeds}")
    plan = []
    for seed_index, seed in enumerate(seeds):
        for model in models:
            for task_index, task in enumerate(task_ids):
                shift = (seed_index + task_index) % len(systems)
                for system in systems[shift:] + systems[:shift]:
                    plan.append(dict(seed=seed, model=model, task=task, system=system, id=f"{seed}:{model}:{task}:{system}"))
    return plan


def rehearsal_plan(cells_text, model, seed):
    """REHEARSAL ONLY: an explicit list "task:SYSTEM[:wall_seconds],..." run with one model and one rehearsal seed (below 1001, outside 101-105). A cell may carry its own wall limit (a TEST-ONLY forced
    timeout, to check that the next episode recovers after a worker was killed mid-navigation). Results never mix with the real run: the run name must contain 'rehearsal'."""
    if seed >= FIRST_REAL_SEED or 101 <= seed <= 105:
        raise ValueError(f"a rehearsal seed must be below {FIRST_REAL_SEED} and outside 101-105: {seed}")
    plan = []
    for item in cells_text.split(","):
        parts = item.strip().split(":")
        if len(parts) not in (2, 3) or parts[1] not in SYSTEMS:
            raise ValueError(f"bad cell {item!r}: use task:SYSTEM or task:SYSTEM:wall_seconds")
        cell = dict(seed=seed, model=model, task=parts[0], system=parts[1], id=f"{seed}:{model}:{parts[0]}:{parts[1]}")
        if len(parts) == 3:
            cell["wall"] = int(parts[2])
        plan.append(cell)
    return plan


def plan_sha256(plan) -> str:
    return hashlib.sha256(json.dumps([c["id"] for c in plan]).encode()).hexdigest()


def cell_folder(root: Path, cell) -> Path:
    safe = cell["model"].replace(":", "_").replace(".", "_")
    return root / "cells" / f"{cell['seed']}__{safe}__{cell['task']}__{cell['system']}"


def bridge_task_ids():
    path = os.environ.get("ROSA_ACTION_BRIDGE_FILE")
    if not path or not Path(path).is_file():
        raise SystemExit("ROSA_ACTION_BRIDGE_FILE must name the custody bridge file (the real run never uses the dev bridge)")
    spec = importlib.util.spec_from_file_location("custody_nav_bridge_ids", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "task_ids", None)):
        raise SystemExit("the custody bridge must provide task_ids() -> list of opaque task ids (CUSTODY_BRIDGE_SPEC.md section 11); it must not start anything")
    ids = list(module.task_ids())
    if len(set(ids)) != len(ids) or not all(isinstance(i, str) and i for i in ids):
        raise SystemExit("task_ids() must return distinct non-empty strings")
    return ids


# ---------------------------------------------------------------- status
class Status:
    def __init__(self, folder: Path, total: int, seeds):
        self.path, self.lock = folder / "status_laptop.json", threading.Lock()
        self.data = dict(machine="laptop", state="starting", done=0, skipped=0, total=total, seeds={str(s): dict(done=0, skipped=0, total=0) for s in seeds}, started_at=time.time(),
                         heartbeat_at=time.time(), last_progress_at=time.time(), active_tier=None, current_cell=None, ollama_ok=None, disk_free_gb=None, gpu_used_mib=None, gpu_total_mib=None, exit_code=None)
        self._gpu_at = 0.0

    def update(self, **values):
        with self.lock:
            self.data.update(values, heartbeat_at=time.time())
            self.data["disk_free_gb"] = round(shutil.disk_usage(self.path.parent).free / 1e9, 1)
            if time.time() - self._gpu_at > 60:
                self._gpu_at = time.time()
                gpu = nvidia_query()
                if gpu:
                    self.data["gpu_used_mib"], self.data["gpu_total_mib"] = gpu
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data))
            os.replace(tmp, self.path)

    def progress(self):
        with self.lock:
            self.data["last_progress_at"] = time.time()


def nvidia_query():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
        used, total = out.stdout.splitlines()[0].split(",")
        return int(used), int(total)
    except Exception:  # noqa: BLE001  a missing nvidia-smi is not an error of the queue
        return None


def read_status(folder: Path):
    path = folder / "status_laptop.json"
    if not path.exists():
        return None
    status = json.loads(path.read_text())
    keep = ("state", "done", "skipped", "total", "seeds", "active_tier", "current_cell", "ollama_ok", "disk_free_gb", "gpu_used_mib", "gpu_total_mib", "exit_code")
    out = {k: status.get(k) for k in keep}
    out["heartbeat_age_s"] = round(time.time() - status["heartbeat_at"], 1)
    out["last_progress_age_s"] = round(time.time() - status["last_progress_at"], 1)
    return out


# ---------------------------------------------------------------- infrastructure
def ollama_get(url, path, timeout=6):
    try:
        with urllib.request.urlopen(url + path, timeout=timeout) as response:
            return json.loads(response.read().decode())
    except Exception:  # noqa: BLE001
        return None


def warm_up(url, model):
    """One short request per model with the same context size and settings as the real requests (the real ones use num_ctx 65536, think off); never a cell, never scored."""
    body = json.dumps(dict(model=model, messages=[dict(role="user", content="Reply with OK.")], stream=False, think=False, options=dict(num_ctx=65536, num_predict=8, temperature=0.7), keep_alive="30m")).encode()
    started = time.time()
    try:
        request = urllib.request.Request(url + "/api/chat", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=600) as response:
            code = response.status
    except Exception as failure:  # noqa: BLE001
        code = repr(failure)[:60]
    return code, round(time.time() - started, 1)


def unload_models(url, models):
    """At the end of a run (never in a dry run): ask Ollama to unload every model the plan used (keep_alive 0), so the GPU is free for the next user. Returns the number still loaded afterwards."""
    for model in sorted(models):
        try:
            request = urllib.request.Request(url + "/api/generate", data=json.dumps(dict(model=model, keep_alive=0)).encode(), headers={"Content-Type": "application/json"})
            urllib.request.urlopen(request, timeout=30).read()
        except Exception:  # noqa: BLE001  reported through the count below
            pass
    loaded = ollama_get(url, "/api/ps")
    return None if loaded is None else len(loaded.get("models", []))


def preflight(args, plan):
    problems = []
    if not args.dry_run:
        if any(LOCK_DIR.glob("*_RUNNING")):
            problems.append(f"a *_RUNNING file exists in {LOCK_DIR}: {[p.name for p in LOCK_DIR.glob('*_RUNNING')]}")
        if not args.allow_unfrozen:
            check = subprocess.run([sys.executable, str(HERE / "freeze_stage3.py"), "check"], capture_output=True, text=True)
            if check.returncode != 0:
                problems.append("freeze_stage3.py check failed: " + check.stdout.strip()[:300])
        if ollama_get(args.ollama, "/api/ps") is None:
            problems.append(f"Ollama is not reachable at {args.ollama} (this driver never starts it)")
        if not os.environ.get("ROSA_ACTION_CUSTODY_DIR"):
            problems.append("ROSA_ACTION_CUSTODY_DIR is not set")
    return problems


def run_worker(args, cell, folder: Path):
    wall = cell.get("wall", args.cell_seconds)                       # only a rehearsal cell may carry its own (shorter) limit
    """Runs one cell in a subprocess with the wall limit. Returns (return_code, timed_out)."""
    template = args.worker_cmd or f"{shlex.quote(sys.executable)} {shlex.quote(str(HERE / 'run_nav_real.py'))} episode --task {{task}} --arm {{arm}} --model {{model}} --seed {{seed}} --out {{out}}"
    command = shlex.split(template.format(task=cell["task"], arm=cell["system"], model=cell["model"], seed=cell["seed"], out=str(folder)))
    log = open(folder.parent / (folder.name + ".worker.log"), "w")
    process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        return process.wait(timeout=wall), False
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        return process.returncode, True
    finally:
        log.close()


def result_of(folder: Path):
    path = folder / "custody_result.json"
    return json.loads(path.read_text()) if path.exists() else None


def run_queue(args, plan, root: Path):
    root.mkdir(parents=True, exist_ok=True)
    (root / "cells").mkdir(exist_ok=True)
    (root / "plan.json").write_text(json.dumps(dict(plan_sha256=plan_sha256(plan), cells=len(plan), seeds=sorted({c["seed"] for c in plan}), models=MODELS, systems=SYSTEMS), indent=1))
    status = Status(root, len(plan), sorted({c["seed"] for c in plan}))
    for cell in plan:
        status.data["seeds"][str(cell["seed"])]["total"] += 1
    skipped = {json.loads(line)["id"] for line in (root / "skipped.jsonl").read_text().splitlines()} if (root / "skipped.jsonl").exists() else set()
    stop_flag = root / "STOP"
    state = {"consecutive_skips": 0}
    stopper = threading.Event()

    def heartbeat():
        while not stopper.wait(HEARTBEAT_SECONDS):
            status.update(ollama_ok=None if args.dry_run else ollama_get(args.ollama, "/api/ps") is not None)
    threading.Thread(target=heartbeat, daemon=True).start()

    def count():
        done = sum(1 for c in plan if result_of(cell_folder(root, c)) is not None)
        status.data["done"], status.data["skipped"] = done, sum(1 for c in plan if c["id"] in skipped and result_of(cell_folder(root, c)) is None)
        for seed in status.data["seeds"]:
            cells = [c for c in plan if str(c["seed"]) == seed]
            status.data["seeds"][seed].update(done=sum(1 for c in cells if result_of(cell_folder(root, c)) is not None), skipped=sum(1 for c in cells if c["id"] in skipped and result_of(cell_folder(root, c)) is None))

    count()
    status.update(state="running")
    final_state, warmed_model = "finished", None
    for cell in plan:
        folder = cell_folder(root, cell)
        if result_of(folder) is not None or (cell["id"] in skipped and not args.retry_skipped):
            continue
        if stop_flag.exists():
            final_state = "stopped"
            break
        if folder.exists():                                   # interrupted earlier: keep it, run the cell again
            (root / "interrupted").mkdir(exist_ok=True)
            shutil.move(str(folder), str(root / "interrupted" / f"{folder.name}_{int(time.time())}"))
        if not args.dry_run and cell["model"] != warmed_model:
            status.update(current_cell=f"{cell['seed']}:{cell['model']}:warmup", active_tier=f"seed{cell['seed']}")
            code, seconds = warm_up(args.ollama, cell["model"])
            with open(root / "warmup.log", "a") as handle:
                handle.write(f"{time.strftime('%F %T')} seed {cell['seed']} {cell['model']} http={code} {seconds}s\n")
            warmed_model = cell["model"]
        status.update(current_cell=f"{cell['seed']}:{cell['model']}:{cell['system']}", active_tier=f"seed{cell['seed']}")
        outcome = None
        for attempt in (1, 2):
            code, timed_out = run_worker(args, cell, folder)
            result = result_of(folder)
            if timed_out:                                     # an outcome, not retried
                folder.mkdir(exist_ok=True)
                (folder / "custody_result.json").write_text(json.dumps(dict(arm=cell["system"], model=cell["model"], seed=cell["seed"], task=cell["task"], ending_class="episode_timeout", seconds=cell.get("wall", args.cell_seconds))))
                outcome = "timeout"
                break
            if result is not None and result.get("ending_class") != "pre_start_fixture_failure":
                outcome = "done"
                break
            if folder.exists():                               # keep the failed attempt (never overwrite an earlier one), retry once
                number = 1
                while (folder.parent / f"{folder.name}_attempt{number}").exists():
                    number += 1
                folder.rename(folder.parent / f"{folder.name}_attempt{number}")
        if outcome is None:
            with open(root / "skipped.jsonl", "a") as handle:
                handle.write(json.dumps(dict(id=cell["id"], reason="two failed attempts (pre-start fixture failure or no result)", at=time.strftime("%F %T"))) + "\n")
            skipped.add(cell["id"])
            state["consecutive_skips"] += 1
        else:
            state["consecutive_skips"] = 0
            status.progress()
        count()
        status.update()
        if state["consecutive_skips"] >= CONSECUTIVE_SKIPS_TO_PAUSE:
            final_state = "paused_infrastructure"
            break
    count()
    status.update(state=final_state, current_cell=None)
    stopper.set()
    return final_state


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("plan", "run", "status"))
    parser.add_argument("--run", default="stage3_laptop_20261127")
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--task-ids")
    parser.add_argument("--seeds", default=",".join(str(s) for s in SEEDS))
    parser.add_argument("--ollama", default=os.environ.get("ROSA_OLLAMA_URL", "http://172.30.80.1:11434"))
    parser.add_argument("--cell-seconds", type=int, default=CELL_WALL_SECONDS)
    parser.add_argument("--allow-unfrozen", action="store_true")
    parser.add_argument("--retry-skipped", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="rehearsal with a stub worker: no lock, no Ollama, no freeze check, no warm-up")
    parser.add_argument("--worker-cmd")
    parser.add_argument("--rehearsal", action="store_true", help="rehearsal with the real worker and the custody bridge on an explicit cell list; separate run name; rehearsal seed")
    parser.add_argument("--cells", help="rehearsal only: task:SYSTEM[:wall_seconds],...")
    parser.add_argument("--rehearsal-model", default="lfm3:1.7b")
    parser.add_argument("--rehearsal-seed", type=int, default=7)
    args = parser.parse_args()
    root = Path(args.root) / args.run
    if args.command == "status":
        print(json.dumps(read_status(root) or "no status file yet"))
        return 0
    seeds = [int(s) for s in args.seeds.split(",")]
    if args.rehearsal:
        if "rehearsal" not in args.run or not args.cells:
            raise SystemExit("a rehearsal needs a run name containing 'rehearsal' and --cells")
        os.environ["STAGE3_REHEARSAL"] = "1"                 # inherited by the worker
        plan = rehearsal_plan(args.cells, args.rehearsal_model, args.rehearsal_seed)
        ids = sorted({c["task"] for c in plan})
    else:
        if "rehearsal" in args.run:
            raise SystemExit("the real run's name must not contain 'rehearsal'")
        ids = args.task_ids.split(",") if args.task_ids else bridge_task_ids()
        plan = make_plan(ids, seeds)
    if args.command == "plan":
        print(f"{len(plan)} cells ({len(ids)} tasks x {len(SYSTEMS)} systems x {len(MODELS)} models x {len(seeds)} seeds); plan sha256 {plan_sha256(plan)}")
        for cell in plan[:6]:
            print(" ", cell["seed"], cell["model"], cell["system"], "(task id hidden)" if not args.task_ids else cell["task"])
        return 0
    if args.dry_run and not args.worker_cmd:
        raise SystemExit("--dry-run needs --worker-cmd")
    problems = preflight(args, plan)
    if (root / "STOP").exists():
        problems.append(f"a STOP file exists in {root}: remove it to resume (touching it again later stops the queue after the current cell)")
    if problems:
        print("REFUSING TO START:\n- " + "\n- ".join(problems))
        return 1
    lock_file = LOCK_DIR / "BUILDER_RUNNING"
    if not args.dry_run:
        lock_file.write_text(time.strftime("%F %T") + " stage3_queue\n")
    final = run_queue(args, plan, root)
    clean = True
    if not args.dry_run:
        print("models still loaded in Ollama after the unload:", unload_models(args.ollama, {c["model"] for c in plan}))
        stop = subprocess.run([sys.executable, str(HERE / "run_nav_real.py"), "session-stop"], capture_output=True, text=True)
        clean = stop.returncode == 0
        if clean:
            lock_file.unlink(missing_ok=True)
        else:
            print("session_stop FAILED; BUILDER_RUNNING kept:", stop.stdout[-200:], stop.stderr[-200:])
    print("queue ended:", final)
    return 0 if final in ("finished", "stopped") and clean else 1


if __name__ == "__main__":
    sys.exit(main())
