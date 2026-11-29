"""Bounded pick / place macros for the objects demo (no model in this file). NEW FILE; frozen demo files are not modified.
LABEL: object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only, not evaluated, not for the paper.

Contract of both macros (same spirit as the bounded macro): a FIXED sequence, every step verified, REFUSAL on a failed precondition (nothing moved), NO silent retries
(on any failure the macro stops, opens the gripper and detaches the grasp assist if it had attached, and reports the failing step with evidence).
Planning: MoveIt 2 (OMPL pose goals for free moves, Cartesian paths for the straight approach / lift / lower / retreat), table, tray and block in the planning scene.
Grasp assist (disclosed): when the gripper has closed on the block (fingers stopped by contact between the open and closed positions, block between the fingers),
the block is attached to the wrist link with Gazebo's DetachableJoint, and detached when the gripper opens at the target."""
import math
import subprocess
import time

import objects_lib as ol

BLOCK_SIZE = 0.045
BLOCK_HALF = BLOCK_SIZE / 2
TCP_TO_BLOCK_GRASP = 0.02          # grasp with the TCP this far above the block centre (fingertips stay above the table)
PRE_GRASP_Z = 0.17                 # TCP height of the pre-grasp / carry pose above the table
CARRY_Z = 0.20
TRAY_FLOOR_TOP = 0.01
REACH_X = (0.28, 0.72)             # reachable table region (base_link frame, metres)
REACH_Y = (-0.42, 0.42)
TRAY_HALF = (0.14, 0.08)           # block must come to rest inside these tray half-extents (v2: wider tray)
TRAY_SLOTS = ((-0.065, 0.0), (0.065, 0.0))   # v2: two resting slots in the tray (offset from the tray centre); a placed block takes the first free slot
BLOCKS = ol.BLOCKS


def result(ok, step, detail, **evidence):
    return {'ok': ok, 'step': step, 'detail': detail, 'evidence': evidence}


def yaw_for_grasp(block_yaw):
    """Finger axis (tool y) perpendicular to the block faces: tool yaw = block yaw reduced to [-45, +45] degrees."""
    y = (block_yaw + math.pi / 4) % (math.pi / 2) - math.pi / 4
    return y


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a[:3], b[:3])))


class Skills:
    def __init__(self, arm):
        self.arm = arm
        self.held = False
        self.grasp_yaw = 0.0

    # ---------------------------------------------------------------- helpers
    def block_pose(self, name='red_block'):
        return self.arm.truth.pose(name)

    def is_held(self, name='red_block'):
        """Ground truth: block clearly above the table and within a hand's width of the TCP."""
        b, t = self.block_pose(name), self.arm.tcp_pose()
        return b[2] > 0.06 and dist(b, t) < 0.05

    def held_block(self):
        """Name of the block the gripper holds (ground truth), or None."""
        for name in BLOCKS:
            if self.is_held(name):
                return name
        return None

    def scene_blocks(self, exclude=()):
        return tuple(b for b in BLOCKS if b not in exclude)

    def fail_safe(self, step, detail, name='red_block', **evidence):
        """Stop, open the gripper, detach the assist, report. No retry."""
        self.arm.detach_block()
        self.arm.set_gripper(ol.GRIPPER_OPEN)
        self.held = False
        try:
            evidence['block'] = [round(x, 4) for x in self.block_pose(name)[:3]]
        except Exception:
            pass
        return result(False, step, detail, **evidence)

    def move_above(self, xyz, yaw):
        """Free move with the gripper pointing down. The two-finger gripper is symmetric, so yaw and yaw+180 degrees are the same grasp; the second is tried only if the first
        has no MoveIt plan (wrist joint range). At most these two goals, then it reports failure (v2 iteration 1, 2026-11-29, found by seed 2)."""
        ok, d = self.arm.move_to_pose(xyz, ol.quat_down_yaw(yaw))
        if ok:
            return True, d, yaw
        ok2, d2 = self.arm.move_to_pose(xyz, ol.quat_down_yaw(yaw + math.pi))
        return ok2, ('%s; equivalent orientation (+180 deg): %s' % (d, d2)) if not ok2 else d2, yaw + math.pi

    # ---------------------------------------------------------------- pick
    def pick(self, name='red_block'):
        arm = self.arm
        if name not in BLOCKS:
            return result(False, 'precondition', 'unknown object %s (objects: %s)' % (name, ', '.join(BLOCKS)))
        try:
            b = self.block_pose(name)
            holding = self.held_block()
        except Exception as error:
            return result(False, 'read_pose', 'ground truth unavailable: %s' % error)
        evidence = {'block_before': [round(x, 4) for x in b[:3]]}
        if holding:
            return result(False, 'precondition', 'the gripper is already holding %s' % holding, **evidence)
        if b[2] > 0.06 and not (b[2] < TRAY_FLOOR_TOP + BLOCK_HALF + 0.02):
            return result(False, 'precondition', 'the block is not resting on a surface (z=%.3f)' % b[2], **evidence)
        if not (REACH_X[0] <= b[0] <= REACH_X[1] and REACH_Y[0] <= b[1] <= REACH_Y[1]):
            return result(False, 'precondition', 'the block is outside the reachable region (x %.2f, y %.2f)' % (b[0], b[1]), **evidence)
        tilt = abs(b[3]) + abs(b[4])
        if tilt > 0.15:
            return result(False, 'precondition', 'the block is tilted (not resting flat)', **evidence)
        yaw = yaw_for_grasp(ol.yaw_of(b[3:]))
        quat = ol.quat_down_yaw(yaw)
        self.grasp_yaw = yaw
        arm.detach_block()
        if not arm.set_gripper(ol.GRIPPER_OPEN):
            return self.fail_safe('open_gripper', 'gripper did not open', name=name, **evidence)
        arm.sync_scene(self.scene_blocks())
        x, y = b[0], b[1]
        ok, d, yaw = self.move_above((x, y, PRE_GRASP_Z), yaw)
        quat = ol.quat_down_yaw(yaw)
        self.grasp_yaw = yaw
        if not ok:
            return self.fail_safe('plan_pre_grasp', 'MoveIt could not reach the pre-grasp pose (%s); the arm did not move' % d, name=name, **evidence)
        grasp_z = b[2] + TCP_TO_BLOCK_GRASP
        ok, d = arm.move_straight((x, y, grasp_z), quat)
        if not ok:
            return self.fail_safe('descend', 'straight descent failed (%s)' % d, name=name, **evidence)
        tcp = arm.tcp_pose()
        if dist(tcp, b) > 0.06:
            return self.fail_safe('align', 'gripper is not centred over the block (%.3f m)' % dist(tcp, b), name=name, **evidence)
        arm.set_gripper(ol.GRIPPER_CLOSED, seconds=2.0)
        fingers = arm.finger_positions()
        evidence['fingers_after_close'] = [round(f, 4) for f in fingers]
        if not all(0.010 < f < 0.030 for f in fingers):
            return self.fail_safe('close', 'fingers did not stop on the block (positions %s)' % evidence['fingers_after_close'], name=name, **evidence)
        arm.attach_block(name)
        time.sleep(0.4)
        arm.remove_object(name)                       # carried block is no longer a scene obstacle
        ok, d = arm.move_straight((x, y, CARRY_Z), quat)
        if not ok:
            return self.fail_safe('lift', 'straight lift failed (%s)' % d, name=name, **evidence)
        time.sleep(0.5)
        b2, t2 = self.block_pose(name), arm.tcp_pose()
        evidence['block_after_lift'] = [round(v, 4) for v in b2[:3]]
        if not (b2[2] > b[2] + 0.10 and dist(b2, t2) < 0.06):
            return self.fail_safe('verify', 'the block did not move up with the gripper', name=name, **evidence)
        self.held = name
        return result(True, 'done', 'picked up %s (lifted %.3f m with the gripper)' % (name, b2[2] - b[2]), **evidence)

    # ---------------------------------------------------------------- place
    def free_slot(self, name, tray):
        """First tray slot (world x, y) not taken by another block resting on the tray, or None."""
        others = [b for b in BLOCKS if b != name and self.block_on_tray(b)]
        for dx, dy in TRAY_SLOTS:
            sx, sy = tray[0] + dx, tray[1] + dy
            if all(math.hypot(self.block_pose(o)[0] - sx, self.block_pose(o)[1] - sy) > 0.07 for o in others):
                return sx, sy
        return None

    def place(self, name='red_block', target='tray'):
        arm = self.arm
        if name not in BLOCKS:
            return result(False, 'precondition', 'unknown object %s (objects: %s)' % (name, ', '.join(BLOCKS)))
        if target != 'tray':
            return result(False, 'precondition', 'unknown target %s (only the tray exists)' % target)
        try:
            b = self.block_pose(name)
            tray = arm.truth.pose('tray')
            held = self.is_held(name)
        except Exception as error:
            return result(False, 'read_pose', 'ground truth unavailable: %s' % error)
        evidence = {'block_before': [round(x, 4) for x in b[:3]], 'tray': [round(x, 4) for x in tray[:3]]}
        if not held:
            return result(False, 'precondition', 'the gripper is not holding %s' % name, **evidence)
        tx, ty = tray[0], tray[1]
        if not (REACH_X[0] <= tx <= REACH_X[1] and REACH_Y[0] <= ty <= REACH_Y[1]):
            return self.fail_safe('precondition', 'the tray is outside the reachable region', name=name, **evidence)
        slot = self.free_slot(name, tray)
        if slot is None:
            return result(False, 'precondition', 'there is no free space left in the tray (the block stays in the gripper)', **evidence)
        sx, sy = slot
        evidence['slot'] = [round(sx, 4), round(sy, 4)]
        arm.sync_scene(self.scene_blocks(exclude=(name,)))
        ok, d, yaw = self.move_above((sx, sy, CARRY_Z), self.grasp_yaw)
        quat = ol.quat_down_yaw(yaw)
        if not ok:
            return self.fail_safe('plan_above_target', 'MoveIt could not reach the pose above the tray (%s)' % d, name=name, **evidence)
        rest_z = TRAY_FLOOR_TOP + BLOCK_HALF
        ok, d = arm.move_straight((sx, sy, rest_z + TCP_TO_BLOCK_GRASP + 0.003), quat)
        if not ok:
            return self.fail_safe('lower', 'straight lowering failed (%s)' % d, name=name, **evidence)
        arm.detach_block(name)
        arm.set_gripper(ol.GRIPPER_OPEN, seconds=1.5)
        self.held = False
        ok, d = arm.move_straight((sx, sy, CARRY_Z), quat)
        if not ok:
            return self.fail_safe('retreat', 'straight retreat failed (%s)' % d, name=name, **evidence)
        time.sleep(0.8)
        b2 = self.block_pose(name)
        evidence['block_after'] = [round(v, 4) for v in b2[:3]]
        inside = abs(b2[0] - tx) < TRAY_HALF[0] and abs(b2[1] - ty) < TRAY_HALF[1]
        resting = abs(b2[2] - rest_z) < 0.012 and abs(b2[3]) + abs(b2[4]) < 0.15
        if not (inside and resting):
            return result(False, 'verify', 'the block is not resting in the tray (inside=%s, resting=%s)' % (inside, resting), **evidence)
        return result(True, 'done', '%s rests on the tray' % name, **evidence)

    # ---------------------------------------------------------------- queries
    def where(self, name='red_block'):
        if name not in BLOCKS + ('tray',):
            return result(False, 'precondition', 'unknown object %s (objects: %s, tray)' % (name, ', '.join(BLOCKS)))
        p = self.arm.truth.pose(name)
        extra = {}
        if name in BLOCKS:
            held, on_tray = self.is_held(name), self.block_on_tray(name)
            extra = {'held_by_gripper': held, 'resting_on': 'gripper' if held else 'tray' if on_tray else 'table'}
        return result(True, 'done', '%s pose in the robot base frame (ground truth from the simulator)' % name, position=[round(v, 4) for v in p[:3]],
                      yaw_deg=round(math.degrees(ol.yaw_of(p[3:])), 1), **extra)

    def block_on_tray(self, name='red_block'):
        b, tray = self.block_pose(name), self.arm.truth.pose('tray')
        return abs(b[0] - tray[0]) < TRAY_HALF[0] and abs(b[1] - tray[1]) < TRAY_HALF[1] and b[2] < TRAY_FLOOR_TOP + BLOCK_HALF + 0.012


# ---------------------------------------------------------------- world reset (test and demo helper, outside the agent)
def gz_set_pose(partition, name, xyz, yaw=0.0, world='objects_world'):
    import os
    env = {**os.environ, 'GZ_PARTITION': partition}
    qz, qw = math.sin(yaw / 2), math.cos(yaw / 2)
    req = 'name: "%s", position: {x: %f, y: %f, z: %f}, orientation: {x: 0, y: 0, z: %f, w: %f}' % (name, xyz[0], xyz[1], xyz[2], qz, qw)
    out = subprocess.run(['gz', 'service', '-s', '/world/%s/set_pose' % world, '--reqtype', 'gz.msgs.Pose', '--reptype', 'gz.msgs.Boolean', '--timeout', '3000', '--req', req],
                         capture_output=True, text=True, env=env, timeout=20)
    return 'true' in out.stdout


HOME_JOINTS = (0.0, -1.57, 1.57, -1.57, -1.57, 0.0)
DEFAULT_LAYOUT = {'red_block': (0.45, 0.10, 0.0), 'blue_block': (0.58, -0.08, 0.0)}
UNREACHABLE_RED = (0.95, 0.0, 0.0)            # on the table but beyond the arm's reach (REACH_X max is 0.72)
RANDOM_X, RANDOM_Y, MIN_GAP = (0.34, 0.64), (-0.05, 0.34), 0.11   # random start region (reachable, clear of the tray at y -0.28), min distance between blocks


def random_layout(seed):
    """Fixed-seed random start: both blocks at reachable, non-overlapping table positions (clear of the tray and of each other), small random yaw."""
    import random
    rng = random.Random(seed)
    tray = (0.45, -0.28)
    while True:
        pts = [(rng.uniform(*RANDOM_X), rng.uniform(*RANDOM_Y), rng.uniform(-0.4, 0.4)) for _ in BLOCKS]
        if math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]) >= MIN_GAP and all(abs(p[0] - tray[0]) > 0.22 or abs(p[1] - tray[1]) > 0.2 for p in pts):
            return {n: tuple(round(v, 3) for v in p) for n, p in zip(BLOCKS, pts)}


def reset_world(arm, layout, partition):
    """Outside the agent: detach, open the gripper, arm to home, blocks back to the given start poses ({name: (x, y, yaw)}; a plain (x, y, yaw) means the red block, blue at its default),
    planning scene refreshed. Returns (ok, evidence)."""
    import rclpy
    from control_msgs.action import FollowJointTrajectory
    from trajectory_msgs.msg import JointTrajectoryPoint
    if not isinstance(layout, dict):
        layout = {'red_block': tuple(layout), 'blue_block': DEFAULT_LAYOUT['blue_block']}
    arm.detach_block()
    time.sleep(0.2)
    arm.set_gripper(ol.GRIPPER_OPEN)
    goal = FollowJointTrajectory.Goal()
    goal.trajectory.joint_names = list(ol.ARM_JOINTS)
    goal.trajectory.points = [JointTrajectoryPoint(positions=list(HOME_JOINTS), time_from_start=rclpy.duration.Duration(seconds=6).to_msg())]
    f = arm.arm_traj.send_goal_async(goal)
    arm.wait_future(f, 5)
    r = f.result().get_result_async()
    arm.wait_future(r, 15)
    moved = True
    for name in BLOCKS:
        x, y, yaw = layout[name]
        moved = gz_set_pose(partition, name, (x, y, BLOCK_HALF + 0.001), yaw) and moved
    time.sleep(1.2)
    for name in BLOCKS:
        arm.remove_object(name)
    j = arm.joint_state()
    home_ok = all(abs(j[n] - v) < 0.03 for n, v in zip(ol.ARM_JOINTS, HOME_JOINTS))
    poses = {n: arm.truth.pose(n) for n in BLOCKS}
    block_ok = all(abs(poses[n][0] - layout[n][0]) < 0.01 and abs(poses[n][1] - layout[n][1]) < 0.01 and poses[n][2] < 0.04 for n in BLOCKS)
    return (moved and home_ok and block_ok), {'set_pose': moved, 'home_ok': home_ok, 'layout': {n: [round(v, 3) for v in layout[n]] for n in BLOCKS},
                                              'blocks': {n: [round(v, 4) for v in poses[n][:3]] for n in BLOCKS}}
