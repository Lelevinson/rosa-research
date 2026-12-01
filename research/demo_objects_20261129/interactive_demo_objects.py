"""Interactive terminal demo WITH objects (Milestone 4/5). NEW FILE; the frozen demo is imported, never modified.
LABEL: merged method (Levinson M + Martin bounded macro) plus object tools, Sol; object poses read from the simulator (ground truth); simulated gripper with grasp assist;
demonstration only, not evaluated, not for the paper.
Needs the objects simulation + MoveIt already running (run_objects_demo.sh starts everything). Usage:
  python interactive_demo_objects.py <new output folder> <gz_partition.txt> [--requests-file FILE] [--block "x y yaw"] [--model sol|<ollama tag>] [--endpoint URL] [--num-ctx N] [--gpu-guard]
  v3: --model runs the same agent with a LOCAL model through our Ollama on the lab GPU (reached by the laptop through lab_tunnel_relay.py on 127.0.0.1:11439); default sol.
Commands at the prompt:  reset (arm home, gripper open, blocks back to their start poses)  |  random <seed> (from now on every request starts from a fixed-seed random layout of the two blocks)
  |  fixed (back to the default layout)  |  unreachable (red block moved out of the arm's reach, for the refusal demo)  |  quit.
Without 'random' the world is NOT reset between requests (so 'pick' then 'place' can be separate requests).  v2: second (blue) block."""
import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault('ROS_DOMAIN_ID', '231')
os.environ.update(ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST', LANGCHAIN_TRACING='false', LANGCHAIN_TRACING_V2='false', LANGSMITH_TRACING='false')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'demo_merged_20261122'))
sys.path.insert(0, os.environ.get('ROSA_RESEARCH_SRC', '/mnt/c/Proj/robotics/introtorobotics/rosa-research/src'))
from merged_demo import his_m  # noqa: E402
from merged_demo.events import EventLog  # noqa: E402
from merged_demo.skill_tool import SkillRunner, ur5e_registry  # noqa: E402

import interactive_demo as base  # noqa: E402
import objects_lib as ol  # noqa: E402
import objects_skills as sk  # noqa: E402
from objects_agent import ObjectTools, make_objects_arm_class  # noqa: E402

say, short, BAR = base.say, base.short, base.BAR
LABEL = 'merged method (Levinson M + Martin bounded macro) + object tools, Sol; ground-truth poses; simulated gripper with grasp assist; demonstration only, not evaluated'


class ObjectsPrinter(base.LivePrinter):
    def show(self, kind, v):
        if kind == 'macro_object_call_end':
            say('   [object] %s -> %s: %s' % (v.get('tool'), 'OK' if v.get('ok') else ('REFUSED' if v.get('refused') else 'FAILED at ' + str(v.get('step'))), short(v.get('detail'), 160)))
        elif kind == 'macro_object_call_start':
            return
        else:
            super().show(kind, v)


def make_local_chat(args, meta):
    """Same construction as the lab runner: settings temperature 0, seed 42, thinking off, same num_ctx for every prompt; llama3.1 uses the native-schema-v1 profile. No per-model tuning."""
    kwargs = dict(model=args.model, base_url=args.endpoint, num_ctx=args.num_ctx, num_predict=4096, temperature=0, seed=42, use_mmap=True, streaming=False,
                  reasoning=False, cache=False, client_kwargs={'timeout': 300})
    if args.model.partition(':')[0] == 'llama3.1':
        from rosa_backends.tool_contract_ollama import ToolContractOllama, PROFILE_VERSION
        meta['profile'] = PROFILE_VERSION
        return ToolContractOllama(**kwargs)
    from rosa_backends.chat_ollama import ConfiguredChatOllama
    return ConfiguredChatOllama(**kwargs)


def gpu_guard(args):
    """Foreign-process check on the lab GPU (read-only, key login). Waits 15 minutes and rechecks while anything that is not ours uses the GPU."""
    import subprocess
    while True:
        try:
            out = subprocess.run(['ssh.exe', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', 'lab-rosa', 'bash /media/naeem/d1/marvel-proj/runtime/lab_gpu_check.sh'], capture_output=True, text=True, timeout=60).stdout
            info = json.loads(out.strip().splitlines()[-1])
        except Exception as error:
            info = {'foreign': None, 'error': repr(error)}
        if info.get('foreign') == []:
            return info
        say('   [gpu-guard] %s - waiting 15 minutes' % info)
        time.sleep(900)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('output')
    ap.add_argument('partition_file')
    ap.add_argument('--requests-file')
    ap.add_argument('--block', default='0.42 0.12 0.0', help='red block start pose used by "reset" (must match the simulation)')
    ap.add_argument('--blue', default='0.60 0.06 0.0', help='blue block start pose used by "reset" (must match the simulation)')
    ap.add_argument('--green', default='0.36 0.28 0.0', help='green block start pose used by "reset" (must match the simulation)')
    ap.add_argument('--yellow', default='0.62 0.28 0.0', help='yellow block start pose used by "reset" (must match the simulation)')
    ap.add_argument('--random-seed', type=int, default=None, help='start every request from a fixed-seed random layout (seed + request number); same as the "random <seed>" command')
    ap.add_argument('--request-budget', type=int, default=400)
    ap.add_argument('--model', default='sol', help='sol (remembered sign-in, laptop) or a local Ollama tag served by our Ollama on the lab')
    ap.add_argument('--endpoint', default='http://127.0.0.1:11439', help='our Ollama (through the tunnel relay)')
    ap.add_argument('--num-ctx', type=int, default=65536, help='context for local models (same value for all prompts of a model)')
    ap.add_argument('--max-consecutive-errors', type=int, default=0, help='stop the session after this many consecutive crashed/harness-error requests (0 = never)')
    ap.add_argument('--deadline', default=None, help='local time YYYY-MM-DDTHH:MM; no new request is started after it')
    ap.add_argument('--gpu-guard', action='store_true', help='before every request check on the lab that no foreign process uses the GPU; wait 15 min and recheck if one does')
    args = ap.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    scripted = [l.strip() for l in Path(args.requests_file).read_text(encoding='utf-8').splitlines() if l.strip() and not l.startswith('#')] if args.requests_file else None
    partition = Path(args.partition_file).read_text().strip()
    layout0 = {'red_block': tuple(float(v) for v in args.block.split()), 'blue_block': tuple(float(v) for v in args.blue.split()),
               'green_block': tuple(float(v) for v in args.green.split()), 'yellow_block': tuple(float(v) for v in args.yellow.split())}
    state = {'seed': args.random_seed}
    h = his_m.load()
    from rosa_reliability.ros_arm import ArmTransport, JOINTS
    from rosa_reliability.ros_readiness import ArmReadinessTransport
    from rosa_auth.remembered import remembered_session
    from rosa_auth.responses import SiwcBackend
    from rosa_backends.chat_siwc import ChatSiwc
    registry = ur5e_registry()
    movement = inspection = observer = session = arm_obj = None
    meta = {'label': LABEL, 'started': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'model': args.model, 'endpoint': None if args.model == 'sol' else args.endpoint,
            'settings': None if args.model == 'sol' else {'num_ctx': args.num_ctx, 'num_predict': 4096, 'temperature': 0, 'seed': 42, 'use_mmap': True, 'reasoning': False, 'max_iterations': h['run_pilot'].MAX_ITERATIONS}, 'his_commit': his_m.COMMIT, 'requests': []}
    try:
        say(BAR); say('  ROSA interactive demo with objects'); say('  ' + LABEL); say(BAR)
        arm_obj = ol.ObjectsArm(partition)
        skills = sk.Skills(arm_obj)
        movement, inspection, observer = ArmTransport(), ArmReadinessTransport(), ArmTransport(read_only=True)
        if args.model == 'sol':
            session = remembered_session(request_budget=args.request_budget, status={})
            auth = session.__enter__()
            chat = ChatSiwc(model='gpt-6.1-sol', backend=SiwcBackend(request_budget=args.request_budget, token_provider=auth.access_token))
        else:
            chat = make_local_chat(args, meta)
        ok, info = sk.reset_world(arm_obj, layout0, partition)
        say('World reset: %s %s' % ('ok' if ok else 'PROBLEM', info))
        say('Type a request, or: reset | random <seed> | fixed | unreachable | quit')
        queue, number, errors_in_a_row = (list(scripted) if scripted is not None else None), 0, 0
        while True:
            if queue is not None:
                if not queue:
                    break
                line = queue.pop(0); say(''); say('request> ' + line)
            else:
                try:
                    line = input('\nrequest> ').strip()
                except EOFError:
                    break
            if not line:
                continue
            if line.lower() in ('quit', 'exit'):
                break
            word = line.lower().split()
            if word[0] == 'reset':
                ok, info = sk.reset_world(arm_obj, layout0, partition); skills.held = False
                say('World reset: %s %s' % ('ok' if ok else 'PROBLEM', info)); continue
            if word[0] == 'random' and len(word) == 2 and word[1].lstrip('-').isdigit():
                state['seed'] = int(word[1]); say('Random start ON: every request starts from a fixed-seed random layout (seed %d + request number).' % state['seed']); continue
            if word[0] == 'fixed':
                state['seed'] = None; say('Random start OFF (default layout).'); continue
            if word[0] == 'unreachable':
                lay = {**layout0, 'red_block': sk.UNREACHABLE_RED}
                ok, info = sk.reset_world(arm_obj, lay, partition); skills.held = False
                say('World set with the RED block out of reach: %s %s' % ('ok' if ok else 'PROBLEM', info)); continue
            if args.deadline and time.strftime('%Y-%m-%dT%H:%M') >= args.deadline:
                say('Deadline %s reached: no new request is started.' % args.deadline)
                meta['stopped'] = 'deadline'
                break
            if args.gpu_guard and args.model != 'sol':
                record_guard = gpu_guard(args)
            number += 1
            folder = out / ('req_%02d' % number); folder.mkdir()
            record = {'n': number, 'request': line}
            meta['requests'].append(record)
            if state['seed'] is not None:
                layout = sk.random_layout(state['seed'] + number)
                ok, info = sk.reset_world(arm_obj, layout, partition); skills.held = False
                record['random_start'] = {'seed': state['seed'] + number, 'layout': layout, 'reset_ok': ok}
                say('Random start (seed %d): %s %s' % (state['seed'] + number, 'ok' if ok else 'PROBLEM', {k: v for k, v in layout.items()}))
            say(BAR); say('REQUEST %d: %s' % (number, line)); say(BAR)
            recorder = h['Recorder'](folder / 'trace.jsonl')
            printer = ObjectsPrinter(recorder)
            log = EventLog(sink=recorder)
            runner = SkillRunner(registry, {'state': movement, 'inspection': inspection}, log)
            tools = ObjectTools(skills, log)
            arm = make_objects_arm_class(h)(recorder, dict(env='objects_demo_interactive', task={'id': 'typed', 'request': line, 'floor': 0}, ns=''), runner, tools)
            recorder.add('episode_start', label=LABEL, task='typed', request=line, model='sol', take=number, prompt_sha256=h['run_pilot'].prompt_hash(arm.prompt_messages),
                         prompts=arm.prompt_messages, max_iterations=h['run_pilot'].MAX_ITERATIONS)
            h['ros2'].execute_ros_command = sys.modules['menu_run_study'].guarded_native(recorder)
            answer = error = None
            started = time.perf_counter()
            try:
                model = h['run_pilot'].ArmTracedModel(holder={'model': chat}, recorder=recorder, options={}, arm=arm)
                agent = h['run_pilot'].PilotROSA(model, arm)
                answer = agent._ROSA__executor.invoke({'input': line, 'chat_history': []}, config={'callbacks': [h['ToolRecorder'](recorder)]})['output']
            except Exception as failure:
                error = repr(failure)
            finally:
                arm.close()
            seconds = round(time.perf_counter() - started, 1)
            recorder.add('episode_end', answer=answer, error=error, seconds=seconds)
            poses = arm_obj.truth.all()
            block, tray = poses['red_block'], poses['tray']
            held = skills.held_block()
            on_tray = {n: skills.block_on_tray(n) for n in ol.BLOCKS}
            final = observer.read('/ur5e', list(JOINTS))
            record.update(status='COMPLETE' if answer else 'NO_ANSWER' if not error else 'ERROR', answer=answer, error=error, model_calls=printer.model_calls,
                          object_calls=[(e['tool'], e['ok']) for e in log.of('object_call_end')], run_skill_calls=runner.calls, seconds=seconds,
                          final_state={'blocks_xyz': {n: [round(v, 3) for v in poses[n][:3]] for n in ol.BLOCKS}, 'tray_xyz': [round(v, 3) for v in tray[:3]], 'held': held, 'on_tray': on_tray, 'joints': {k: round(v, 3) for k, v in final.items()}})
            say(''); say(BAR)
            say('ANSWER: %s' % (answer if answer else ('ERROR: ' + str(error) if error else '(no answer)')))
            say('Independent final state: ' + '; '.join('%s x %.3f y %.3f z %.3f' % (n, *poses[n][:3]) for n in ol.BLOCKS) + '; held by gripper: %s; on the tray: %s' % (held or 'nothing', [n for n, v in on_tray.items() if v] or 'none'))
            say('Model %s: model calls %d, object calls %d, skill calls %d, %.1f s' % (args.model, printer.model_calls, len(log.of('object_call_end')), runner.calls, seconds))
            say(BAR)
            errors_in_a_row = errors_in_a_row + 1 if record['status'] == 'ERROR' else 0
            if args.max_consecutive_errors and errors_in_a_row >= args.max_consecutive_errors:
                say('Stopping the session: %d consecutive crashed requests.' % errors_in_a_row)
                meta['stopped'] = 'consecutive_errors'
                (folder / 'answer.json').write_text(json.dumps(record, indent=1, default=str), encoding='utf-8')
                break
            (folder / 'answer.json').write_text(json.dumps(record, indent=1, default=str), encoding='utf-8')
            (out / 'SESSION.json').write_text(json.dumps(meta, indent=1, default=str), encoding='utf-8')
    finally:
        for item in (movement, inspection, observer):
            try:
                if item:
                    item.close()
            except Exception:
                pass
        if arm_obj:
            try:
                arm_obj.close()
            except Exception:
                pass
        if session:
            try:
                session.__exit__(None, None, None)
            except Exception:
                pass
        meta['ended'] = time.strftime('%Y-%m-%dT%H:%M:%S%z')
        (out / 'SESSION.json').write_text(json.dumps(meta, indent=1, default=str), encoding='utf-8')
        say('Session closed (the simulation keeps running; stop it with stop_sim.sh).')


if __name__ == '__main__':
    main()
