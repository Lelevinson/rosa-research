"""Compares the released files with the SHA-256 values fixed for Stages 1, 2 and 3. Plain Python, no installation:
  python3 research/results/check_hashes.py
A file is "same", "different" or "not in this release". Files left out on purpose are named in LEFT_OUT.md."""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
different = 0
for stage in (1, 2, 3):
    same, missing = 0, []
    for line in (HERE / f"HASHES_STAGE{stage}.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        if not path.is_file():
            missing.append(name)
        elif hashlib.sha256(path.read_bytes()).hexdigest() == expected:
            same += 1
        else:
            different += 1
            print(f"DIFFERENT  {name}")
    print(f"Stage {stage}: {same} same, {len(missing)} not in this release")
    for name in missing:
        print(f"    not in this release: {name}")
sys.exit(1 if different else 0)
