#!/usr/bin/env python3
"""Resumable episode queue for the task-pool study (Part 2 smoke and Step B). Plain python3, no dependencies.

  python3 -B run_queue.py --plan step_b_queue_plan.json --out <runs dir>

For each cell of the plan, in plan order: skip it when its result already exists on disk (so a restart continues where the run stopped);
warm the model up once per segment (Stage 3 rule: a short request with the real context size, never scored); run
../step_a/run_roboeval.py for the cell in its own process group under a 900 s wall limit; append one line to <out>/queue_log.jsonl.
Nothing in the plan, the systems, the prompts or the tasks is changed by this script.

Outcomes written per cell: result.json (written by run_roboeval.py) or, when the process had to be killed at the wall limit,
episode_timeout.json (scored as not passed in every column; not retried, as in Stage 3). A pre-start failure (robot could not reach START,
or the process crashed before it wrote anything) is retried once; the failed attempt directory is kept with a `.failed_N` suffix.
Stop rules: the plan's stop_rule (pass count after N episodes) and, as an infrastructure guard, two consecutive pre-start failures or an
unreachable Ollama server for 10 minutes. A stop writes <out>/STOPPED.json with the reason and exits; rerunning resumes unless the stop rule fired.
"""
import argparse
import json
import os
import signal
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP_A = HERE.parent / 'step_a'
REPO = HERE.parents[3]
OLLAMA = os.environ.get('ROSA_OLLAMA_URL', 'http://172.30.80.1:11434')
EPISODE_WALL_LIMIT_S = 900


def now():
    return time.strftime('%Y-%m-%dT%H:%M:%S%z')


def http_json(path, body=None, timeout=15):
    request = urllib.request.Request(OLLAMA + path, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read() or b'null')


def ollama_up():
    try:
        http_json('/api/tags')
        return True
    except Exception:  # noqa: BLE001
        return False


def warm_up(model):
    """Same request as stage3_nav2_20261124/stage3_queue.py warm_up (copied): real context size, think off, 8 tokens, keep_alive 30m."""
    started = time.time()
    try:
        http_json('/api/chat', dict(model=model, messages=[dict(role='user', content='Reply with OK.')], stream=False, think=False,
                                    options=dict(num_ctx=65536, num_predict=8, temperature=0.7), keep_alive='30m'), timeout=900)
        return 'ok', round(time.time() - started, 1)
    except Exception as failure:  # noqa: BLE001
        return repr(failure)[:80], round(time.time() - started, 1)


def unload(model):
    try:
        http_json('/api/generate', dict(model=model, keep_alive=0), timeout=60)
    except Exception:  # noqa: BLE001
        pass


class GpuSampler(threading.Thread):
    """GPU utilisation and memory every 5 s during an episode (the laptop GPU is shared by Gazebo and Ollama); summary goes to the queue log."""
    def __init__(self):
        super().__init__(daemon=True)
        self.samples, self.stop = [], threading.Event()

    def run(self):
        while not self.stop.is_set():
            try:
                out = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10).stdout
                util, mem = [float(x) for x in out.strip().split(',')]
                self.samples.append((util, mem))
            except Exception:  # noqa: BLE001
                pass
            self.stop.wait(5)

    def summary(self):
        if not self.samples:
            return None
        utils = [u for u, _ in self.samples]
        return dict(n=len(utils), util_mean=round(sum(utils) / len(utils), 1), util_max=max(utils), mem_max_mib=max(m for _, m in self.samples))


def run_episode(cell, directory):
    marker = json.loads(Path('/tmp/rosa-taskpool-house-owned/state.json').read_text())['marker']
    command = (f"source /opt/ros/jazzy/setup.bash && export ROS_DOMAIN_ID=141 ROS_LOCALHOST_ONLY=1 GZ_PARTITION=rosa_house_{marker} && "
               f"cd {STEP_A} && exec uv run --no-sync --offline --project {REPO} python -B run_roboeval.py --system {cell['system']} --model {cell['model']} "
               f"--family {cell['family']} --state {cell['state']} --paraphrase {cell['paraphrase']} --seed {cell['seed']} --out {directory}")
    gpu = GpuSampler()
    gpu.start()
    started = time.time()
    process = subprocess.Popen(['bash', '-c', command], start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    timed_out = False
    try:
        output, _ = process.communicate(timeout=EPISODE_WALL_LIMIT_S)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGKILL)
        output, _ = process.communicate()
    gpu.stop.set()
    return dict(returncode=process.returncode, timed_out=timed_out, seconds=round(time.time() - started, 1), gpu=gpu.summary(), tail=(output or '')[-1500:])


def cell_state(out, cell):
    directory = out / cell['id']
    if (directory / 'result.json').exists():
        return 'done'
    if (directory / 'episode_timeout.json').exists():
        return 'timeout'
    return 'todo'


def stop_rule_fires(out, plan):
    """Evaluate the plan's pass-count stop rule on the first `after_episodes` cells (once; the result is logged). True when the run must stop."""
    stop = plan['stop_rule']
    first = plan['cells'][:stop['after_episodes']]
    passes = 0
    for c in first:
        path = out / c['id'] / 'result.json'
        if path.exists() and json.loads(path.read_text()).get(stop['pass_column']) is True:
            passes += 1
    return passes, passes <= stop['stop_if_passes_at_most']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    plan = json.loads(Path(args.plan).read_text())
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'plan.json').write_text(json.dumps(plan, indent=1))
    log = out / 'queue_log.jsonl'
    def log_line(**fields):
        with log.open('a') as handle:
            handle.write(json.dumps(dict(time=now(), **fields)) + '\n')

    if (out / 'STOPPED.json').exists():
        print('a stop rule already fired for this run directory; read', out / 'STOPPED.json')
        return 3
    stop = plan.get('stop_rule')
    warmed, previous_model, consecutive_prestart, rule_evaluated = None, None, 0, False
    log_line(event='queue_start', cells=len(plan['cells']), pending=sum(cell_state(out, c) == 'todo' for c in plan['cells']))
    for index, cell in enumerate(plan['cells']):
        if stop and index >= stop['after_episodes'] and not rule_evaluated:
            # evaluated before the first cell beyond the window, also after a restart; every cell of the window is finished or skipped by now
            passes, must_stop = stop_rule_fires(out, plan)
            rule_evaluated = True
            log_line(event='stop_rule_evaluated', episodes=stop['after_episodes'], passes=passes, threshold=stop['stop_if_passes_at_most'], stop=must_stop)
            if must_stop:
                (out / 'STOPPED.json').write_text(json.dumps(dict(reason='stop_rule', episodes=stop['after_episodes'], passes=passes, rule=stop, at=now())))
                log_line(event='stopped', reason='stop_rule', passes=passes)
                return 6
        if cell_state(out, cell) != 'todo':
            continue
        directory = out / cell['id']
        if directory.exists():     # an earlier attempt that never wrote a result (queue or machine stopped): keep it, run again
            n = 1
            while (out / f"{cell['id']}.interrupted_{n}").exists():
                n += 1
            directory.rename(out / f"{cell['id']}.interrupted_{n}")
            log_line(event='interrupted_attempt_kept', cell=cell['id'], kept_as=f"{cell['id']}.interrupted_{n}")
        waited = 0
        while not ollama_up():
            if waited >= 600:
                (out / 'STOPPED.json').write_text(json.dumps(dict(reason='ollama_unreachable_10_min', at=now(), next_cell=cell['id'])))
                log_line(event='stopped', reason='ollama_unreachable')
                return 4
            time.sleep(30)
            waited += 30
        if warmed != (cell['model'], cell['segment']):
            if previous_model and previous_model != cell['model']:
                unload(previous_model)
            code, seconds = warm_up(cell['model'])
            log_line(event='warm_up', model=cell['model'], segment=cell['segment'], result=code, seconds=seconds)
            warmed, previous_model = (cell['model'], cell['segment']), cell['model']
        for attempt in (1, 2):
            if directory.exists():
                directory.rename(out / f"{cell['id']}.failed_{attempt - 1}")
            outcome = run_episode(cell, directory)
            result_path = directory / 'result.json'
            result = json.loads(result_path.read_text()) if result_path.exists() else None
            prestart = outcome['timed_out'] is False and (result is None or result.get('ending_class') == 'pre_start_failure')
            if outcome['timed_out']:
                directory.mkdir(parents=True, exist_ok=True)
                (directory / 'episode_timeout.json').write_text(json.dumps(dict(cell=cell, wall_limit_s=EPISODE_WALL_LIMIT_S, note='killed at the wall limit; scored as not passed in all columns; not retried')))
            log_line(event='episode', cell=cell['id'], index=index, attempt=attempt, **{k: v for k, v in outcome.items() if k != 'tail'},
                     outcome='episode_timeout' if outcome['timed_out'] else ('pre_start_failure' if prestart else 'finished'),
                     passed_with_rule=None if result is None else result.get('roboeval_checker_passed_with_rule'),
                     passed_raw=None if result is None else result.get('roboeval_checker_passed'),
                     tail=outcome['tail'] if (prestart or outcome['returncode'] not in (0, 1)) else None)
            if not prestart:
                consecutive_prestart = 0
                break
            consecutive_prestart += 1
            time.sleep(20)
        if prestart:     # second attempt failed too: the cell is skipped and counted
            log_line(event='cell_skipped_after_retry', cell=cell['id'])
            if consecutive_prestart >= 2:
                (out / 'STOPPED.json').write_text(json.dumps(dict(reason='two_consecutive_pre_start_failures', at=now(), cell=cell['id'])))
                log_line(event='stopped', reason='two_consecutive_pre_start_failures')
                return 5
    log_line(event='queue_finished', todo_left=sum(cell_state(out, c) == 'todo' for c in plan['cells']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
