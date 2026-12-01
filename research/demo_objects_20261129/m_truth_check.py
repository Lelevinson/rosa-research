"""Check the long-lived pose subscriber on the live simulation: values vs one-shot reads, freshness after a move, timing, subscriber restart. usage: m_truth_check.py <gz_partition.txt>"""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import objects_lib as ol
import objects_skills as sk

partition = Path(sys.argv[1]).read_text().strip()
arm = ol.ObjectsArm(partition)
time.sleep(1.0)
ok_all, worst = True, 0.0


def oneshot():
    r = subprocess.run(['gz', 'topic', '-e', '-t', '/world/objects_world/pose/info', '-n', '1'], capture_output=True, text=True, timeout=20, env={**os.environ, 'GZ_PARTITION': partition})
    return ol.parse_gz_poses(r.stdout)


def compare(label):
    global ok_all, worst
    t0 = time.time(); a = arm.truth.all(); dt = time.time() - t0
    b = oneshot()
    for n in list(ol.BLOCKS) + ['tray']:
        if n not in a or n not in b:
            print(label, n, 'MISSING', n in a, n in b); ok_all = False; continue
        d = max(abs(x - y) for x, y in zip(a[n][:3], b[n][:3])); worst = max(worst, d)
        print(label, n, 'stream', [round(v, 4) for v in a[n][:3]], 'oneshot', [round(v, 4) for v in b[n][:3]], 'diff', round(d, 5))
    print(label, 'stream read took %.3f s' % dt)


compare('static')
sk.gz_set_pose(partition, 'red_block', (0.5, 0.0, 0.0235), 0.3)
time.sleep(1.5)
compare('after move')
p = arm.truth.pose('red_block')
moved = abs(p[0] - 0.5) < 0.01 and abs(p[1]) < 0.01
print('moved block read back at', [round(v, 3) for v in p[:3]], 'ok' if moved else 'WRONG')
t0 = time.time()
for i in range(20):
    arm.truth.all()
print('20 reads: %.2f s' % (time.time() - t0))
arm.truth._proc.kill(); time.sleep(0.5)       # subscriber dies: the next read must restart it
p = arm.truth.pose('red_block')
restarted = abs(p[0] - 0.5) < 0.01
print('after killing the subscriber: read ok' if restarted else 'RESTART FAILED')
print('TRUTH_CHECK', 'OK' if ok_all and worst < 0.01 and moved and restarted else 'MISMATCH', 'worst diff', round(worst, 5))
arm.close()
