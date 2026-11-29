"""v2 scripted check (no model): two blocks, tray slots, random starts, unreachable refusal. usage: m_v2_scripted.py <gz_partition.txt> <out.json>
LABEL: object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only, not evaluated, not for the paper."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import objects_lib as ol
import objects_skills as sk
partition = Path(sys.argv[1]).read_text().strip()
arm = ol.ObjectsArm(partition)
skills = sk.Skills(arm)
rows = []


def case(label, layout, steps):
    row = {'case': label, 'layout': layout}
    ok, ev = sk.reset_world(arm, layout, partition)
    row['reset_ok'] = ok
    if not ok:
        row['status'] = 'RESET_FAILED_NOT_RUN'; row['reset'] = ev; rows.append(row); print(row, flush=True); return
    t0, out, good = time.time(), [], True
    for kind, name in steps:
        r = skills.pick(name) if kind == 'pick' else skills.place(name)
        out.append((kind, name, r['ok'], r['step'], r['detail'][:90]))
        good = good and (r['ok'] == (kind != 'pick_refused'))
        if not r['ok']:
            break
    row.update(steps=out, seconds=round(time.time() - t0, 1), tray={n: skills.block_on_tray(n) for n in ol.BLOCKS}, success=all(o[2] for o in out) and len(out) == len(steps))
    rows.append(row)
    print(label, 'success', row['success'], row['tray'], [o[2:4] for o in out], flush=True)
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=1, default=str))


dflt = sk.DEFAULT_LAYOUT
SEEDS = [int(v) for v in sys.argv[3].split(',')] if len(sys.argv) > 3 else None   # optional: only these random seeds (red block), then stop
if SEEDS:
    for seed in SEEDS:
        case('random_red_seed%d' % seed, sk.random_layout(seed), [('pick', 'red_block'), ('place', 'red_block')])
    print('SUMMARY', sum(bool(r.get('success')) for r in rows), '/', len(rows)); arm.close(); sys.exit(0)
for rep in range(2):
    case('both_default_%d' % rep, dflt, [('pick', 'red_block'), ('place', 'red_block'), ('pick', 'blue_block'), ('place', 'blue_block')])
for rep in range(2):
    case('blue_first_%d' % rep, dflt, [('pick', 'blue_block'), ('place', 'blue_block')])
for seed in (1, 2, 3, 4):
    lay = sk.random_layout(seed)
    case('random_red_seed%d' % seed, lay, [('pick', 'red_block'), ('place', 'red_block')])
# unreachable: pick must be refused (success here = refused without moving)
ok, ev = sk.reset_world(arm, {**dflt, 'red_block': sk.UNREACHABLE_RED}, partition)
j0 = arm.joint_state()
r = skills.pick('red_block')
j1 = arm.joint_state()
moved = max(abs(j0[n] - j1[n]) for n in ol.ARM_JOINTS) > 0.01
rows.append({'case': 'unreachable_red', 'reset_ok': ok, 'pick': r, 'arm_moved': moved, 'success': (not r['ok']) and r['step'] == 'precondition' and not moved})
print('unreachable', rows[-1]['success'], r['detail'], flush=True)
Path(sys.argv[2]).write_text(json.dumps(rows, indent=1, default=str))
print('SUMMARY', sum(bool(r.get('success')) for r in rows), '/', len(rows))
arm.close()
