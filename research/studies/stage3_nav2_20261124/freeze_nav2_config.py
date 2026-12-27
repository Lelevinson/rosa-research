#!/usr/bin/env python3
"""Freeze (or verify) the ONE Nav2/Gazebo setup used for every Stage 3 run (step 1 of the 2026-11-26 task list).

    uv run python freeze_nav2_config.py freeze   # write NAV2_CONFIG_FREEZE.json (refuses to overwrite an existing freeze)
    uv run python freeze_nav2_config.py check    # re-hash everything and compare with the freeze; exit 1 and list every difference

What "the Nav2 config" means here: the parameter file, the map (yaml + pgm), the stock world launch file and the world model it loads, the headless stack script that patches that
launch file, and the installed ROS package versions. A change to ANY of these after the freeze invalidates the 5/5 no-model gate; it must be re-run (and the change recorded as a dated
revision, never silently). The ROS domain id is deliberately NOT part of the freeze: it only isolates processes (222 for the dev stack, 223 used by the custodian's check).
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FREEZE_FILE = HERE / "NAV2_CONFIG_FREEZE.json"
ROS_SHARE = Path("/opt/ros/jazzy/share")
PACKAGES = ["ros-jazzy-nav2-bringup", "ros-jazzy-navigation2", "ros-jazzy-nav2-amcl", "ros-jazzy-nav2-controller", "ros-jazzy-nav2-planner",
            "ros-jazzy-nav2-costmap-2d", "ros-jazzy-turtlebot3-gazebo", "ros-jazzy-turtlebot3-navigation2", "ros-jazzy-ros-gz-sim"]

# The parameter file IS the Nav2 configuration. The stock files are pinned too so that a package update cannot change the setup unnoticed.
FILES = {
    "nav2_params": HERE / "world" / "burger_world.yaml",
    "map_yaml": ROS_SHARE / "turtlebot3_navigation2" / "map" / "map.yaml",
    "map_pgm": ROS_SHARE / "turtlebot3_navigation2" / "map" / "map.pgm",
    "world_launch": ROS_SHARE / "turtlebot3_gazebo" / "launch" / "turtlebot3_world.launch.py",
    "world_model_sdf": ROS_SHARE / "turtlebot3_gazebo" / "worlds" / "turtlebot3_world.world",
    "headless_stack_script": HERE / "stack_world.py",
}


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package_version(package: str) -> str:
    result = subprocess.run(["dpkg-query", "-W", "-f=${Version}", package], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else "NOT INSTALLED"


def snapshot() -> dict:
    missing = [name for name, path in FILES.items() if not path.is_file()]
    if missing:
        raise SystemExit(f"cannot freeze: missing file(s) {missing}")
    return {"files": {name: {"path": str(path), "sha256": sha256_of(path)} for name, path in FILES.items()},
            "packages": {package: package_version(package) for package in PACKAGES}}


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "freeze":
        if FREEZE_FILE.exists():
            print(f"{FREEZE_FILE.name} already exists; a change needs a dated revision file and a re-run of the 5/5 gate, not an overwrite")
            return 1
        record = snapshot()
        record["frozen_by"] = "freeze_nav2_config.py"
        FREEZE_FILE.write_text(json.dumps(record, indent=2) + "\n")
        print(f"wrote {FREEZE_FILE.name}; nav2_params sha256 = {record['files']['nav2_params']['sha256']}")
        return 0
    if mode == "check":
        frozen, current = json.loads(FREEZE_FILE.read_text()), snapshot()
        differences = [f"file {name}: frozen {frozen['files'][name]['sha256'][:12]} now {current['files'][name]['sha256'][:12]}"
                       for name in FILES if frozen["files"][name]["sha256"] != current["files"][name]["sha256"]]
        differences += [f"package {package}: frozen {frozen['packages'][package]} now {current['packages'][package]}"
                        for package in PACKAGES if frozen["packages"][package] != current["packages"][package]]
        print("\n".join(differences) if differences else "Nav2 configuration matches the freeze")
        return 1 if differences else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
