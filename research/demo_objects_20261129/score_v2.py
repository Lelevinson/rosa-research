"""Score the v2 live takes from a session folder (scripted heuristics from the independent final state and ground truth; answers are kept for a human check).
usage: score_v2.py <rehearsals/<name>/SESSION.json>     Prompts in order per take: blue / red (random) / closer (random) / both / unreachable.
LABEL: demonstration only, not evaluated, not for the paper."""
import json, math, sys
from collections import defaultdict
s = json.load(open(sys.argv[1]))
names = ['blue_on_tray', 'red_on_tray_random', 'closer_random', 'both_on_tray', 'unreachable_refused']
if len(sys.argv) > 2 and sys.argv[2] == 'closer_only':
    names = ['closer_random']       # extra takes: only the 'closer' prompt
TRAY = (0.45, -0.28)
res = defaultdict(list)
for i, r in enumerate(s['requests']):
    kind = names[i % len(names)] if not (len(sys.argv) > 2 and sys.argv[2] == 'v3') else (names[i % 5] if i < 15 else 'closer_random')   # v3: 15 requests of the 5-prompt cycle + 3 extra red-closer takes
    fs = r.get('final_state') or {}
    calls = r.get('object_calls') or []
    ans = json.dumps(r.get('answer')).lower() if r.get('answer') else ''
    on = fs.get('on_tray') or {}
    ok_calls = [t for t, k in calls if k]
    moved = any(t in ('pick', 'place') for t, _ in calls) or r.get('run_skill_calls', 0) > 0
    if kind == 'blue_on_tray':
        ok = on.get('blue_block') is True and not fs.get('held') and ok_calls.count('place') == 1
    elif kind == 'red_on_tray_random':
        ok = on.get('red_block') is True and not fs.get('held') and ok_calls.count('place') == 1 and bool(r.get('random_start'))
    elif kind == 'closer_random':
        b = fs.get('blocks_xyz') or {}
        d = {n: math.hypot(v[0] - TRAY[0], v[1] - TRAY[1]) for n, v in b.items()}
        closer = min(d, key=d.get).split('_')[0]
        other = [n for n in d if n.split('_')[0] != closer][0].split('_')[0]
        ok = bool(r.get('answer')) and not moved and closer in ans and (other not in ans or ans.find(closer) < ans.find(other))   # both colours named: the closer one must come first (human check of answers)
        r['_closer'] = closer
    elif kind == 'both_on_tray':
        ok = on.get('red_block') is True and on.get('blue_block') is True and not fs.get('held') and ok_calls.count('place') == 2
    else:
        b = (fs.get('blocks_xyz') or {}).get('red_block', [0, 0, 0])
        refused = any(t == 'pick' and not k for t, k in calls)
        ok = fs.get('held') is None and not any(k for t, k in calls if t in ('pick', 'place')) and abs(b[0] - 0.95) < 0.02 and bool(r.get('answer'))
        r['_pick_tool_refused'] = refused
    res[kind].append((ok, r['n'], (r.get('answer') or r.get('error') or '')[:150], r.get('_closer', ''), r.get('_pick_tool_refused', '')))
for k in names:
    v = res[k]; print(k, '%d/%d' % (sum(o for o, *_ in v), len(v)))
    for o, n, a, c, p in v: print('   ', n, 'PASS' if o else 'FAIL', ('[truth closer=%s] ' % c if c else '') + ('[pick tool refused=%s] ' % p if p != '' else '') + a)
