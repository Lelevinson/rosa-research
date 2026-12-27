#!/usr/bin/env python3
"""Reset acceptance test (rule: RESET_TEST_RULE.md, written before the first cycle). Real Gazebo + Nav2, NO model. Run with the stack from stack_house.py started and
GZ_PARTITION / ROS_DOMAIN_ID=221 / ROS_LOCALHOST_ONLY=1 set. Writes one JSON line per cycle with every checked value; it decides nothing itself beyond the written thresholds,
and never re-runs or drops a cycle.
  python3 reset_cycle_test.py --cycles 20 --out DIR [--restart-hook "<command run before every cycle>"]
"""
import argparse
import json
import math
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseWithCovarianceStamped, Twist
from nav2_msgs.action import NavigateToPose
from nav2_msgs.srv import ClearEntireCostmap
from nav_msgs.msg import OccupancyGrid
from rclpy.action import ActionClient
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformListener

SPAWN = (-2.0, -0.5, 0.0)
GOALS = {"A": (5.5, 1.5), "B": (5.5, -4.5)}   # chosen from probe_goals.py (5 of 12 candidates reached; both succeeded in the probe) BEFORE the 20 cycles
TH = dict(start_pos=0.10, start_yaw=0.10, speed=0.01, amcl_gt=0.15, costmap_share=0.02, goal_xy=0.25)
LIFECYCLE_SERVICES = ("/lifecycle_manager_localization/is_active", "/lifecycle_manager_navigation/is_active")


def gz_pose():
    """Ground truth (x, y, yaw) of the robot model from Gazebo, independent of AMCL."""
    out = subprocess.run(["gz", "topic", "-e", "-n", "1", "-t", "/world/default/dynamic_pose/info"], capture_output=True, text=True, timeout=10).stdout
    block = re.search(r'name: "burger".*?position \{(.*?)\}.*?orientation \{(.*?)\}', out, re.S)
    if not block:
        raise RuntimeError("no burger pose in the Gazebo pose stream")
    num = lambda text, key: float(re.search(rf"{key}: (\S+)", text).group(1)) if re.search(rf"{key}: (\S+)", text) else 0.0
    q = block.group(2)
    z, w = num(q, "z"), num(q, "w")
    return num(block.group(1), "x"), num(block.group(1), "y"), 2 * math.atan2(z, w)


def gz_set_spawn():
    req = f'name: "burger" position {{x: {SPAWN[0]} y: {SPAWN[1]} z: 0.01}} orientation {{w: 1}}'
    out = subprocess.run(["gz", "service", "-s", "/world/default/set_pose", "--reqtype", "gz.msgs.Pose", "--reptype", "gz.msgs.Boolean", "--timeout", "3000", "--req", req],
                         capture_output=True, text=True, timeout=10).stdout
    if "true" not in out:
        raise RuntimeError("set_pose was not accepted: " + out)


def angle_error(a, b):
    return abs(math.atan2(math.sin(a - b), math.cos(a - b)))


class Rig:
    def __init__(self):
        rclpy.init(args=["--ros-args", "-p", "use_sim_time:=true"])
        self.node = rclpy.create_node("stage3_reset_test")
        self.data = {}
        self.node.create_subscription(PoseWithCovarianceStamped, "/amcl_pose", lambda m: self.data.update(amcl=m), 10)
        latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.node.create_subscription(OccupancyGrid, "/global_costmap/costmap", lambda m: self.data.update(costmap=m), latched)
        self.initial = self.node.create_publisher(PoseWithCovarianceStamped, "/initialpose", 10)
        self.cmd = self.node.create_publisher(Twist, "/cmd_vel", 10)
        self.life = {name: self.node.create_client(Trigger, name) for name in LIFECYCLE_SERVICES}
        self.clear = [self.node.create_client(ClearEntireCostmap, n) for n in ("/global_costmap/clear_entirely_global_costmap", "/local_costmap/clear_entirely_local_costmap")]
        self.action = ActionClient(self.node, NavigateToPose, "/navigate_to_pose")
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self.node)

    def spin_until(self, predicate, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.1)
            if predicate():
                return True
        return False

    def call(self, client, request, seconds=5.0):
        if not client.wait_for_service(timeout_sec=seconds):
            return None
        future = client.call_async(request)
        return future.result() if self.spin_until(future.done, seconds) else None

    def lifecycle_active(self):
        return all((lambda r: r is not None and r.success)(self.call(c, Trigger.Request())) for c in self.life.values())

    def node_set(self):
        return sorted(n for n, _ in self.node.get_node_names_and_namespaces() if not n.startswith(("_ros2cli", "stage3_reset_test", "transform_listener_impl")))

    def costmap_nonfree(self):
        grid = self.data.get("costmap")
        return None if grid is None else sum(1 for v in grid.data if v != 0)

    def publish_initial_pose(self):
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = "map"
        msg.pose.pose.position.x, msg.pose.pose.position.y = SPAWN[0], SPAWN[1]
        msg.pose.pose.orientation.w = 1.0
        for k in (0, 7, 35):
            msg.pose.covariance[k] = 0.01
        for _ in range(3):
            msg.header.stamp = self.node.get_clock().now().to_msg()
            self.initial.publish(msg)
            self.spin_until(lambda: False, 0.5)

    def reset(self):
        for _ in range(5):
            self.cmd.publish(Twist())
            self.spin_until(lambda: False, 0.1)
        gz_set_spawn()
        self.data.pop("amcl", None)
        self.publish_initial_pose()
        for client in self.clear:
            self.call(client, ClearEntireCostmap.Request(), 5.0)
        self.data.pop("costmap", None)
        self.spin_until(lambda: "amcl" in self.data and "costmap" in self.data, 8.0)
        self.spin_until(lambda: False, 3.0)       # settle: let the robot, AMCL and the costmaps rest


def belief_xy(rig):
    """Where the robot BELIEVES it is, in the map frame: the map->base_footprint transform that Nav2 itself uses (continuously updated from odometry between AMCL updates). /amcl_pose is
    only published at AMCL updates (every 0.25 m of motion), so comparing it with the live truth overstates the error by up to that lag."""
    from rclpy.time import Time
    try:
        t = rig.tf_buffer.lookup_transform("map", "base_footprint", Time()).transform.translation
        return t.x, t.y
    except Exception:
        return None


def amcl_xy(rig):
    msg = rig.data.get("amcl")
    return None if msg is None else (msg.pose.pose.position.x, msg.pose.pose.position.y)


def one_cycle(rig, n, goal_name, baseline):
    row = dict(cycle=n, goal=goal_name, started=time.strftime("%F %T"))
    t0 = time.monotonic()
    rig.reset()
    row["reset_seconds"] = round(time.monotonic() - t0, 2)
    x, y, yaw = gz_pose()
    row.update(start_x=round(x, 4), start_y=round(y, 4), start_pos_err=round(math.hypot(x - SPAWN[0], y - SPAWN[1]), 4), start_yaw_err=round(angle_error(yaw, SPAWN[2]), 4))
    time.sleep(0.5)
    x3, y3, _ = gz_pose()
    row["start_speed"] = round(math.hypot(x3 - x, y3 - y) / 0.5, 4)     # displacement per wall second over 0.5 s (a still robot gives 0)
    a = amcl_xy(rig)
    row["amcl_gt_err"] = None if a is None else round(math.hypot(a[0] - x3, a[1] - y3), 4)
    row["lifecycle_active"] = rig.lifecycle_active()
    row["nodes"] = rig.node_set()
    row["node_set_equal_baseline"] = baseline.setdefault("nodes", row["nodes"]) == row["nodes"]
    nonfree = rig.costmap_nonfree()
    row["costmap_nonfree"] = nonfree
    first = baseline.setdefault("costmap", nonfree)
    row["costmap_share_diff"] = None if nonfree is None or not first else round(abs(nonfree - first) / first, 4)
    row["start_ok"] = bool(row["start_pos_err"] <= TH["start_pos"] and row["start_yaw_err"] <= TH["start_yaw"] and row["start_speed"] <= TH["speed"]
                           and row["amcl_gt_err"] is not None and row["amcl_gt_err"] <= TH["amcl_gt"] and row["lifecycle_active"] and row["node_set_equal_baseline"]     
                           and row["costmap_share_diff"] is not None and row["costmap_share_diff"] <= TH["costmap_share"])
    goal = NavigateToPose.Goal()
    goal.pose.header.frame_id = "map"
    goal.pose.pose.position.x, goal.pose.pose.position.y = GOALS[goal_name]
    goal.pose.pose.orientation.w = 1.0
    if not rig.action.wait_for_server(timeout_sec=5.0):
        row.update(goal_status="NO_SERVER", goal_ok=False)
        return row
    t1 = time.monotonic()
    sent = rig.action.send_goal_async(goal)
    rig.spin_until(sent.done, 10.0)
    if not sent.done() or not sent.result().accepted:
        row.update(goal_status="NOT_ACCEPTED", goal_ok=False)
        return row
    result = sent.result().get_result_async()
    track = []
    def sample():
        a = belief_xy(rig)
        if a is not None and time.monotonic() - sample.last >= 5.0:
            sample.last = time.monotonic()
            gx_, gy_, _ = gz_pose()
            track.append(round(math.hypot(a[0] - gx_, a[1] - gy_), 3))
        return result.done()
    sample.last = 0.0
    finished = rig.spin_until(sample, 150.0)
    row["belief_track_err"] = track
    row["belief_track_max_err"] = max(track) if track else None
    row["goal_seconds"] = round(time.monotonic() - t1, 2)
    if not finished:
        sent.result().cancel_goal_async()
        rig.spin_until(lambda: False, 3.0)
        row.update(goal_status="TIMEOUT_150s", goal_ok=False)
    else:
        row["goal_status"] = {GoalStatus.STATUS_SUCCEEDED: "SUCCEEDED", GoalStatus.STATUS_ABORTED: "ABORTED", GoalStatus.STATUS_CANCELED: "CANCELED"}.get(result.result().status, str(result.result().status))
    rig.spin_until(lambda: False, 2.0)
    a_end, (tx, ty, _) = belief_xy(rig), gz_pose()
    row["belief_end_err"] = None if a_end is None else round(math.hypot(a_end[0] - tx, a_end[1] - ty), 3)
    fx, fy, _ = gz_pose()
    time.sleep(0.5)
    gx, gy, _ = gz_pose()
    row.update(final_x=round(gx, 3), final_y=round(gy, 3), final_goal_err=round(math.hypot(gx - GOALS[goal_name][0], gy - GOALS[goal_name][1]), 3), final_still=math.hypot(gx - fx, gy - fy) < 0.005)
    row["goal_ok"] = bool(row.get("goal_status") == "SUCCEEDED" and row["final_goal_err"] <= TH["goal_xy"] and row["final_still"])
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cycles", type=int, default=20)
    parser.add_argument("--out", required=True)
    parser.add_argument("--restart-hook", default=None)
    parser.add_argument("--goals", default=None, help="A and B as 'xA,yA;xB,yB' (default: the house goals)")
    parser.add_argument("--first-cycle", type=int, default=1, help="cycle number of the first cycle of this call (restart arm: one call per cycle, so the goals still alternate)")
    args = parser.parse_args()
    if args.goals:
        a, b = [tuple(float(v) for v in part.split(",")) for part in args.goals.split(";")]
        GOALS.update(A=a, B=b)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rig = Rig()
    baseline = {}
    try:
        rig.spin_until(rig.lifecycle_active, 120.0)
        times = []
        with open(out / "cycles.jsonl", "a") as log:
            for n in range(args.first_cycle, args.first_cycle + args.cycles):
                if args.restart_hook:                    # restart arm of the rule: a fresh stack before EVERY cycle (the Gazebo partition name changes with each start)
                    rig.node.destroy_node()               # the stack's start check refuses a non-empty ROS domain, and our own test node would be in it
                    rclpy.shutdown()
                    time.sleep(10)                        # DDS needs a few seconds before the departed node disappears from `ros2 node list`
                    subprocess.run(args.restart_hook, shell=True, check=True)
                    rig = Rig()
                    os.environ["GZ_PARTITION"] = "rosa_tb3_" + json.load(open("/tmp/rosa-tb3-house-owned/state.json"))["marker"]
                    if not rig.spin_until(rig.lifecycle_active, 150.0):
                        raise RuntimeError("Nav2 did not become active after the restart")
                    baseline.clear()
                row = one_cycle(rig, n, "AB"[n % 2], baseline)
                row["cycle_ok"] = bool(row["start_ok"] and row["goal_ok"])
                if "goal_seconds" in row:
                    times.append(row["goal_seconds"])
                    row["goal_seconds_vs_median"] = round(row["goal_seconds"] / statistics.median(times), 2)
                log.write(json.dumps(row) + "\n")
                log.flush()
                print(n, row["goal"], "start_ok", row["start_ok"], "goal", row.get("goal_status"), "err", row.get("final_goal_err"), flush=True)
    finally:
        try:
            rig.node.destroy_node()
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    main()
