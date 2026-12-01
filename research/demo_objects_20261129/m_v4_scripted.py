"""v4 scripted check (no model): four blocks, larger tray, place targets tray / table / on_<block> (stacking), refusals. usage: m_v4_scripted.py <gz_partition.txt> <out.json> [case,case,...]
LABEL: object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only, not evaluated, not for the paper."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import objects_lib as ol
import objects_skills as sk

partition = Path(sys.argv[1]).read_text().strip()
ONLY = sys.argv[3].split(',') if len(sys.argv) > 3 else None
arm = ol.ObjectsArm(partition)
skills = sk.Skills(arm)
rows = []
dflt = sk.DEFAULT_LAYOUT

# case: (layout, steps [(name, target)], expected resting_on {block: where})
CASES = {
    'all_four_tray': (dflt, [(n, 'tray') for n in sk.BLOCKS], {n: 'tray' for n in sk.BLOCKS}),
    'all_four_tray_b': (dflt, [(n, 'tray') for n in sk.BLOCKS], {n: 'tray' for n in sk.BLOCKS}),
    'all_four_tray_c': (dflt, [(n, 'tray') for n in sk.BLOCKS], {n: 'tray' for n in sk.BLOCKS}),
    'all_four_tray_d': (dflt, [(n, 'tray') for n in sk.BLOCKS], {n: 'tray' for n in sk.BLOCKS}),
    'stack_red_on_blue': (dflt, [('red_block', 'on_blue_block')], {'red_block': 'on_blue_block'}),
    'tower_blue_green_red': (dflt, [('green_block', 'on_blue_block'), ('red_block', 'on_green_block')], {'green_block': 'on_blue_block', 'red_block': 'on_green_block'}),
    'red_to_table': (dflt, [('red_block', 'table')], {'red_block': 'table'}),
    'blue_tray_green_on_red_outside': (dflt, [('blue_block', 'tray'), ('green_block', 'on_red_block')], {'blue_block': 'tray', 'green_block': 'on_red_block'}),
    'stack_in_tray': (dflt, [('red_block', 'tray'), ('blue_block', 'on_red_block')], {'red_block': 'tray', 'blue_block': 'on_red_block'}),
    'unstack_to_tray': (dflt, [('red_block', 'on_blue_block'), ('red_block', 'tray')], {'red_block': 'tray'}),
    'req13_red_blue_tray_green_on_yellow': (dflt, [('red_block', 'tray'), ('blue_block', 'tray'), ('green_block', 'on_yellow_block')], {'red_block': 'tray', 'blue_block': 'tray', 'green_block': 'on_yellow_block'}),
    'random_stack_seed5': (sk.random_layout(5), [('yellow_block', 'on_green_block')], {'yellow_block': 'on_green_block'}),
}
for _seed in (6, 7, 8):
    CASES['random_four_tray_seed%d' % _seed] = (sk.random_layout(_seed), [(n, 'tray') for n in sk.BLOCKS], {n: 'tray' for n in sk.BLOCKS})


def write():
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=1, default=str))


def run_case(label, layout, steps, expected):
    row = {'case': label, 'layout': layout}
    ok, ev = sk.reset_world(arm, layout, partition)
    skills.held = False
    row['reset_ok'] = ok
    if not ok:
        row.update(status='RESET_FAILED_NOT_RUN', reset=ev); rows.append(row); print(row, flush=True); write(); return
    t0, out = time.time(), []
    for name, target in steps:
        p = skills.pick(name)
        out.append(('pick', name, p['ok'], p['step'], p['detail'][:90]))
        if not p['ok']:
            break
        q = skills.place(name, target)
        out.append(('place', name, target, q['ok'], q['step'], q['detail'][:90]))
        if not q['ok']:
            break
    final = {n: skills.resting_on(n) for n in sk.BLOCKS}
    good = all(o[-3] if o[0] == 'pick' else o[3] for o in out) and all(final[n] == w for n, w in expected.items())
    row.update(steps=out, seconds=round(time.time() - t0, 1), final=final, expected=expected, success=bool(good))
    rows.append(row); write()
    print(label, 'success', row['success'], final, [o[:4] if o[0] == 'pick' else o[:5] for o in out], flush=True)


for label, (layout, steps, expected) in CASES.items():
    if ONLY and label not in ONLY:
        continue
    run_case(label, layout, steps, expected)

if not ONLY or 'refusals' in ONLY:
    # refusal 1: the block under a stack cannot be picked (the arm must not move)
    ok, ev = sk.reset_world(arm, dflt, partition); skills.held = False
    a = skills.pick('red_block'); b = skills.place('red_block', 'on_blue_block')
    j0 = arm.joint_state(); r = skills.pick('blue_block'); j1 = arm.joint_state()
    moved = max(abs(j0[n] - j1[n]) for n in ol.ARM_JOINTS) > 0.01
    rows.append({'case': 'refuse_pick_under_stack', 'stack_ok': a['ok'] and b['ok'], 'pick': r, 'arm_moved': moved, 'success': a['ok'] and b['ok'] and (not r['ok']) and r['step'] == 'precondition' and not moved})
    print('refuse_pick_under_stack', rows[-1]['success'], r['detail'], flush=True)
    # refusal 2: unreachable red block
    ok, ev = sk.reset_world(arm, {**dflt, 'red_block': sk.UNREACHABLE_RED}, partition); skills.held = False
    j0 = arm.joint_state(); r = skills.pick('red_block'); j1 = arm.joint_state()
    moved = max(abs(j0[n] - j1[n]) for n in ol.ARM_JOINTS) > 0.01
    rows.append({'case': 'unreachable_red', 'reset_ok': ok, 'pick': r, 'arm_moved': moved, 'success': (not r['ok']) and r['step'] == 'precondition' and not moved})
    print('unreachable_red', rows[-1]['success'], r['detail'], flush=True)
    write()

print('SUMMARY', sum(bool(r.get('success')) for r in rows), '/', len(rows))
arm.close()
