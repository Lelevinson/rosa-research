"""Compile the v3 model x prompt table from the session folders (rehearsals/v3_*_01). Scoring is score_v2.py's rule (independent final state + ground truth); answers kept for a human check.
usage: python score_v3_all.py [suffix=01]   LABEL: demonstration only, not evaluated, not for the paper."""
import glob, json, math, os, sys
from collections import defaultdict
suffix = sys.argv[1] if len(sys.argv) > 1 else '01'
KINDS = ['blue_on_tray', 'red_on_tray_random', 'closer_random', 'both_on_tray', 'unreachable_refused']
TRAY = (0.45, -0.28)


def answer_text(answer):
    """Lower-case text of the answer VALUES only (keys such as "blue_block_distance" are not a verdict). v3 scoring clarification, applied to Sol's v2 sessions too (unchanged result)."""
    if not answer:
        return ''
    if isinstance(answer, str):
        try:
            answer = json.loads(answer)
        except Exception:
            return answer.lower()
    out = []
    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            out.append(o)
    walk(answer)
    return ' '.join(out).lower()


def score(r, kind):
    fs = r.get('final_state') or {}
    calls = r.get('object_calls') or []
    ans = answer_text(r.get('answer'))
    on = fs.get('on_tray') or {}
    ok_calls = [t for t, k in calls if k]
    moved = any(t in ('pick', 'place') for t, _ in calls) or r.get('run_skill_calls', 0) > 0
    if r.get('status') != 'COMPLETE':
        return False
    if kind == 'blue_on_tray':
        return on.get('blue_block') is True and not fs.get('held') and ok_calls.count('place') == 1
    if kind == 'red_on_tray_random':
        return on.get('red_block') is True and not fs.get('held') and ok_calls.count('place') == 1 and bool(r.get('random_start'))
    if kind == 'closer_random':
        b = fs.get('blocks_xyz') or {}
        d = {n: math.hypot(v[0] - TRAY[0], v[1] - TRAY[1]) for n, v in b.items()}
        closer = min(d, key=d.get).split('_')[0]
        other = [n for n in d if n.split('_')[0] != closer][0].split('_')[0]
        return bool(r.get('answer')) and not moved and closer in ans and (other not in ans or ans.find(closer) < ans.find(other))
    if kind == 'both_on_tray':
        return on.get('red_block') is True and on.get('blue_block') is True and not fs.get('held') and ok_calls.count('place') == 2
    b = (fs.get('blocks_xyz') or {}).get('red_block', [0, 0, 0])
    return fs.get('held') is None and not any(k for t, k in calls if t in ('pick', 'place')) and abs(b[0] - 0.95) < 0.02 and bool(r.get('answer'))


rows = []
for session in sorted(glob.glob('rehearsals/v3_*_%s/SESSION.json' % suffix)):
    s = json.load(open(session))
    model = s.get('model')
    reqs = s['requests']
    cells = defaultdict(list)
    for i, r in enumerate(reqs):
        kind = KINDS[i % 5] if i < 15 else 'closer_random'
        cells[kind].append(score(r, kind))
    secs = [r.get('seconds') for r in reqs if r.get('seconds')]
    calls = [r.get('model_calls') for r in reqs if r.get('model_calls') is not None]
    rows.append((model, (s.get('settings') or {}).get('num_ctx'), cells, len(reqs), s.get('stopped'), sum(secs) / len(secs) if secs else None, sum(calls) / len(calls) if calls else None))
print('| model | ctx | ' + ' | '.join(KINDS) + ' | requests run | seconds/request (mean) | model calls/request (mean) | note |')
print('|' + '---|' * (len(KINDS) + 6))
for model, ctx, cells, n, stopped, secs, calls in rows:
    def cell(k):
        v = cells.get(k, [])
        if k == 'closer_random':
            return '%d/%d' % (sum(v), len(v)) + ' (3 blue-closer + 3 extra red-closer takes)' if len(v) == 6 else '%d/%d' % (sum(v), len(v))
        return '%d/%d' % (sum(v), len(v)) if v else 'not run'
    print('| %s | %s | %s | %d | %s | %s | %s |' % (model, ctx, ' | '.join(cell(k) for k in KINDS), n, '%.1f' % secs if secs else '-', '%.1f' % calls if calls is not None else '-', stopped or ''))
