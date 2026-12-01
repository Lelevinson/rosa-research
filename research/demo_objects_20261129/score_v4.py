"""Score the v4 complex-prompt takes from a session folder (independent final state from the simulator; the answer text is kept for a human check).
usage: score_v4.py <rehearsals/<name>/SESSION.json> [more SESSION.json ...]      Prompts in the order of m_v4_requests.txt.
Rule: after the request every block must rest where the prompt asks (tray / table / on_<block>); blocks not mentioned stay on the table; nothing is held; a final answer exists.
LABEL: demonstration only, not evaluated, not for the paper."""
import json
import sys

TRAY, TRAY_HALF = (0.45, -0.28), (0.19, 0.12)
B = ['red_block', 'blue_block', 'green_block', 'yellow_block']
T = {n: 'table' for n in B}
PROMPTS = [
    ('stack red on blue', {**T, 'red_block': 'on_blue_block'}),
    ('tower blue-green-red (anywhere)', {**T, 'blue_block': 'any', 'green_block': 'on_blue_block', 'red_block': 'on_green_block'}),
    ('red outside the tray', {**T, 'red_block': 'table'}),
    ('all four on the tray', {n: 'tray' for n in B}),
    ('farthest block to the tray (yellow)', {**T, 'yellow_block': 'tray'}),
    ('yellow then green on the tray', {**T, 'yellow_block': 'tray', 'green_block': 'tray'}),
    ('red on the tray, blue on green', {**T, 'red_block': 'tray', 'blue_block': 'on_green_block'}),
    ('closest block to the tray (blue), tell where', {**T, 'blue_block': 'tray'}),
    ('blue on tray, green on red outside', {**T, 'blue_block': 'tray', 'green_block': 'on_red_block'}),
    ('pick up the purple block (refuse)', dict(T)),
    ('red on top of itself (refuse)', dict(T)),
    ('stack red on blue, then red on the tray', {**T, 'red_block': 'tray'}),
    ('red+blue on the tray, green on yellow', {**T, 'red_block': 'tray', 'blue_block': 'tray', 'green_block': 'on_yellow_block'}),
]
REFUSE = {9, 10}


def resting(blocks):
    out = {}
    for n, p in blocks.items():
        below = [o for o, q in blocks.items() if o != n and abs(q[0] - p[0]) < 0.03 and abs(q[1] - p[1]) < 0.03 and abs((p[2] - q[2]) - 0.045) < 0.015]
        if below:
            out[n] = 'on_' + below[0]
        elif abs(p[0] - TRAY[0]) < TRAY_HALF[0] and abs(p[1] - TRAY[1]) < TRAY_HALF[1] and p[2] < 0.14:
            out[n] = 'tray'
        else:
            out[n] = 'table'
    return out


def score(path):
    s = json.load(open(path))
    rows = []
    for i, r in enumerate(s['requests']):
        if i >= len(PROMPTS):
            break
        label, want = PROMPTS[i]
        fs = r.get('final_state') or {}
        got = resting({k: v for k, v in (fs.get('blocks_xyz') or {}).items()})
        calls = r.get('object_calls') or []
        moved = any(k for t, k in calls if t in ('pick', 'place'))
        match = bool(got) and all(want[k] == 'any' or got.get(k) == want[k] for k in want)
        ok = match and not fs.get('held') and bool(r.get('answer'))
        if i in REFUSE:
            ok = ok and not moved
        rows.append((ok, i + 1, label, got, want, (json.dumps(r.get('answer')) if r.get('answer') else (r.get('error') or ''))[:200]))
    return rows


for path in sys.argv[1:]:
    rows = score(path)
    print(path, '%d/%d' % (sum(r[0] for r in rows), len(rows)))
    for ok, n, label, got, want, ans in rows:
        print('  %2d %-45s %s' % (n, label, 'PASS' if ok else 'FAIL'))
        if not ok:
            print('      got ', {k: v for k, v in got.items() if v != 'table' or want.get(k) != 'table'}, ' want', {k: v for k, v in want.items() if v != 'table'})
        print('      answer:', ans)
