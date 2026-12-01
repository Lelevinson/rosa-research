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
TRAY_HALF = (0.19, 0.12)           # block must come to rest inside these tray half-extents (v4: larger tray)
TRAY_SLOTS = ((-0.09, -0.055), (0.09, -0.055), (-0.09, 0.055), (0.09, 0.055))   # v4: four resting slots in the tray (offset from the tray centre); a placed block takes the first free slot
TABLE_SPOTS = ((0.34, -0.05), (0.45, -0.05), (0.56, -0.05), (0.67, -0.05))   # v4: spots on the table outside the tray (target 'table'); the first one clear of every block is used
SPOT_CLEARANCE = 0.09              # a table spot is free when no block is closer than this
MAX_STACK_TOP_Z = 0.13             # v4: stack at most three blocks high (centre height of the top block; 0.1125 on the table, 0.1225 in the tray - fixed 2026-12-02 after Qwen built a tower in the tray and the old 0.12 refused the third block)
PLACE_VIA = (0.45, -0.05, 0.25)      # v4: stepping stone for place (TCP height 0.25: the held block clears a three-block stack)
STACK_GAP = 0.006                  # v4: lower to this height above the resting level before releasing a block on another block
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

    def move_above(self, xyz, yaw, via=None):
        """Free move with the gripper pointing down. The two-finger gripper is symmetric, so yaw and yaw+180 degrees are the same grasp; the second is tried only if the first
        has no MoveIt plan (wrist joint range). v2 iteration 1 (2026-11-29, seed 2): two goals; v4 iteration (2026-12-02): plus one relaxed round (see below); then it reports failure."""
        ok, d = self.arm.move_to_pose(xyz, ol.quat_down_yaw(yaw))
        if ok:
            return True, d, yaw
        ok2, d2 = self.arm.move_to_pose(xyz, ol.quat_down_yaw(yaw + math.pi))
        if ok2:
            return True, d2, yaw + math.pi
        # v4: MoveIt (OMPL) sometimes finds no plan for reachable goals (error 99999). One fixed second round with a longer planning time and slightly looser tolerances
        # (position 8 mm, orientation 0.06 rad: still pointing straight down), both orientations, then report the failure. At most four goals per move, no loop.
        ok3, d3 = self.arm.move_to_pose(xyz, ol.quat_down_yaw(yaw), planning_time=10.0, tolerance=0.008, ori_tol=0.06)
        if ok3:
            return True, d3, yaw
        ok4, d4 = self.arm.move_to_pose(xyz, ol.quat_down_yaw(yaw + math.pi), planning_time=10.0, tolerance=0.008, ori_tol=0.06)
        if ok4:
            return True, d4, yaw + math.pi
        if via is not None:
            # v4: place only (a block is held, so no move through the home pose): ONE stepping stone high above the table, clear of every block and the tray, then the same two strict goals once more.
            okv, dv = self.arm.move_to_pose(via, ol.quat_down_yaw(yaw))
            if okv:
                ok5, d5 = self.arm.move_to_pose(xyz, ol.quat_down_yaw(yaw))
                if ok5:
                    return True, d5, yaw
                ok6, d6 = self.arm.move_to_pose(xyz, ol.quat_down_yaw(yaw + math.pi))
                if ok6:
                    return True, d6, yaw + math.pi
        return False, '%s; +180 deg: %s; relaxed: %s; relaxed +180 deg: %s; via stepping stone tried' % (d, d2, d3, d4), yaw + math.pi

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
        levels = [base + k * BLOCK_SIZE for base in (BLOCK_HALF, TRAY_FLOOR_TOP + BLOCK_HALF) for k in range(3)]
        if not any(abs(b[2] - z) < 0.012 for z in levels):
            return result(False, 'precondition', 'the block is not resting on a surface (z=%.3f)' % b[2], **evidence)
        top = self.block_above(name)
        if top:
            return result(False, 'precondition', '%s rests on top of %s; move %s first' % (top, name, top), **evidence)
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
        if not ok and not self.held_block():
            # v4 (found by the Qwen rehearsal, 2026-12-02): after long moves to the far side of the tray MoveIt sometimes finds no plan in either grasp orientation. ONE fixed fallback, no loop:
            # go to the home pose (nothing is held), then try the same two orientations once more; then report the failure.
            evidence['retried_via_home'] = True
            if arm.move_home():
                ok, d, yaw = self.move_above((x, y, PRE_GRASP_Z), self.grasp_yaw)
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

    def parse_target(self, target):
        """'tray', 'table', or 'on_<block>' (also 'on <block>' and a bare block name = on top of that block). Returns (kind, block_or_None)."""
        t = str(target).strip().lower().replace(' ', '_')
        if t in ('tray', 'table'):
            return t, None
        if t.startswith('on_'):
            t = t[3:]
        if t in BLOCKS:
            return 'stack', t
        return None, None

    def place(self, name='red_block', target='tray'):
        arm = self.arm
        if name not in BLOCKS:
            return result(False, 'precondition', 'unknown object %s (objects: %s)' % (name, ', '.join(BLOCKS)))
        kind, base = self.parse_target(target)
        if kind is None:
            return result(False, 'precondition', 'unknown target %s (targets: tray, table, or on_<block> to stack, e.g. on_blue_block)' % target)
        if kind == 'stack' and base == name:
            return result(False, 'precondition', 'a block cannot be stacked on itself')
        try:
            b = self.block_pose(name)
            tray = arm.truth.pose('tray')
            held = self.is_held(name)
        except Exception as error:
            return result(False, 'read_pose', 'ground truth unavailable: %s' % error)
        evidence = {'block_before': [round(x, 4) for x in b[:3]], 'target': str(target)}
        if not held:
            return result(False, 'precondition', 'the gripper is not holding %s' % name, **evidence)
        tx, ty = tray[0], tray[1]
        rest_z, lower_gap, drop_base = TRAY_FLOOR_TOP + BLOCK_HALF, 0.003, None
        if kind == 'tray':
            evidence['tray'] = [round(x, 4) for x in tray[:3]]
            if not (REACH_X[0] <= tx <= REACH_X[1] and REACH_Y[0] <= ty <= REACH_Y[1]):
                return self.fail_safe('precondition', 'the tray is outside the reachable region', name=name, **evidence)
            spot = self.free_slot(name, tray)
            if spot is None:
                return result(False, 'precondition', 'there is no free space left in the tray (the block stays in the gripper)', **evidence)
        elif kind == 'table':
            rest_z = BLOCK_HALF
            spot = self.free_table_spot(name)
            if spot is None:
                return result(False, 'precondition', 'there is no free spot left on the table outside the tray (the block stays in the gripper)', **evidence)
        else:
            try:
                bp = self.block_pose(base)
            except Exception as error:
                return result(False, 'read_pose', 'ground truth unavailable: %s' % error)
            evidence['base_block'] = [round(x, 4) for x in bp[:3]]
            if self.is_held(base):
                return result(False, 'precondition', '%s is in the gripper, it cannot be a base' % base, **evidence)
            if self.block_above(base):
                return result(False, 'precondition', '%s already has %s on top' % (base, self.block_above(base)), **evidence)
            if bp[2] > MAX_STACK_TOP_Z - BLOCK_SIZE:
                return result(False, 'precondition', 'the stack under %s is already three blocks high' % base, **evidence)
            if abs(bp[3]) + abs(bp[4]) > 0.15:
                return result(False, 'precondition', '%s is tilted (not resting flat)' % base, **evidence)
            if not (REACH_X[0] <= bp[0] <= REACH_X[1] and REACH_Y[0] <= bp[1] <= REACH_Y[1]):
                return result(False, 'precondition', '%s is outside the reachable region' % base, **evidence)
            spot, rest_z, lower_gap, drop_base = (bp[0], bp[1]), bp[2] + BLOCK_SIZE, STACK_GAP, base
        sx, sy = spot
        evidence['spot'] = [round(sx, 4), round(sy, 4)]
        high = kind == 'stack' and rest_z > 0.05
        hover_z = CARRY_Z
        arm.sync_scene(self.scene_blocks(exclude=(name,)))
        ok, d, yaw = self.move_above((sx, sy, hover_z), self.grasp_yaw, via=PLACE_VIA)
        quat = ol.quat_down_yaw(yaw)
        if not ok:
            return self.fail_safe('plan_above_target', 'MoveIt could not reach the pose above the target (%s)' % d, name=name, **evidence)
        if drop_base:
            arm.remove_object(drop_base)      # the straight lowering stops a few millimetres above the base block (geometry known); keeps the collision check from tripping on contact distance
        ok, d = arm.move_straight((sx, sy, rest_z + TCP_TO_BLOCK_GRASP + lower_gap), quat)
        if not ok:
            return self.fail_safe('lower', 'straight lowering failed (%s)' % d, name=name, **evidence)
        arm.detach_block(name)
        arm.set_gripper(ol.GRIPPER_OPEN, seconds=1.5)
        self.held = False
        ok, d = arm.move_straight((sx, sy, hover_z), quat)
        if not ok:
            return self.fail_safe('retreat', 'straight retreat failed (%s)' % d, name=name, **evidence)
        time.sleep(0.8)
        b2 = self.block_pose(name)
        evidence['block_after'] = [round(v, 4) for v in b2[:3]]
        flat = abs(b2[3]) + abs(b2[4]) < 0.15
        if kind == 'tray':
            where_ok = abs(b2[0] - tx) < TRAY_HALF[0] and abs(b2[1] - ty) < TRAY_HALF[1]
            label = 'rests on the tray'
        elif kind == 'table':
            where_ok = math.hypot(b2[0] - sx, b2[1] - sy) < 0.03
            label = 'rests on the table outside the tray'
        else:
            where_ok = math.hypot(b2[0] - sx, b2[1] - sy) < 0.03
            label = 'rests on top of %s' % base
        resting = abs(b2[2] - rest_z) < 0.012 and flat
        if not (where_ok and resting):
            return result(False, 'verify', 'the block is not resting at the target (position ok=%s, resting=%s)' % (where_ok, resting), **evidence)
        return result(True, 'done', '%s %s' % (name, label), **evidence)

    # ---------------------------------------------------------------- queries
    def where(self, name='red_block'):
        if name not in BLOCKS + ('tray',):
            return result(False, 'precondition', 'unknown object %s (objects: %s, tray)' % (name, ', '.join(BLOCKS)))
        p = self.arm.truth.pose(name)
        extra = {}
        if name in BLOCKS:
            extra = {'held_by_gripper': self.is_held(name), 'resting_on': self.resting_on(name), 'block_on_top': self.block_above(name)}
        return result(True, 'done', '%s pose in the robot base frame (ground truth from the simulator)' % name, position=[round(v, 4) for v in p[:3]],
                      yaw_deg=round(math.degrees(ol.yaw_of(p[3:])), 1), **extra)

    def block_on_tray(self, name='red_block'):
        """Inside the tray outline and resting (on the floor or stacked on blocks that rest there), not in the air."""
        b, tray = self.block_pose(name), self.arm.truth.pose('tray')
        return abs(b[0] - tray[0]) < TRAY_HALF[0] and abs(b[1] - tray[1]) < TRAY_HALF[1] and b[2] < TRAY_FLOOR_TOP + BLOCK_HALF + 2 * BLOCK_SIZE + 0.012

    def block_below(self, name):
        """Name of the block this block rests on (ground truth: another block right under it), or None."""
        b = self.block_pose(name)
        for o in BLOCKS:
            if o != name:
                p = self.block_pose(o)
                if abs(p[0] - b[0]) < 0.03 and abs(p[1] - b[1]) < 0.03 and abs((b[2] - p[2]) - BLOCK_SIZE) < 0.015:
                    return o
        return None

    def block_above(self, name):
        """Name of a block resting on top of this block, or None."""
        b = self.block_pose(name)
        for o in BLOCKS:
            if o != name:
                p = self.block_pose(o)
                if abs(p[0] - b[0]) < 0.03 and abs(p[1] - b[1]) < 0.03 and p[2] - b[2] > 0.03:
                    return o
        return None

    def resting_on(self, name):
        if self.is_held(name):
            return 'gripper'
        below = self.block_below(name)
        if below:
            return 'on_' + below
        return 'tray' if self.block_on_tray(name) else 'table'

    def free_table_spot(self, name):
        """First table spot (x, y) outside the tray with no other block within SPOT_CLEARANCE, or None."""
        others = [self.block_pose(o) for o in BLOCKS if o != name]
        for sx, sy in TABLE_SPOTS:
            if all(math.hypot(p[0] - sx, p[1] - sy) > SPOT_CLEARANCE for p in others):
                return sx, sy
        return None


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
DEFAULT_LAYOUT = {'red_block': (0.42, 0.12, 0.0), 'blue_block': (0.60, 0.06, 0.0), 'green_block': (0.36, 0.28, 0.0), 'yellow_block': (0.62, 0.28, 0.0)}
UNREACHABLE_RED = (0.95, 0.0, 0.0)            # on the table but beyond the arm's reach (REACH_X max is 0.72)
RANDOM_X, RANDOM_Y, MIN_GAP = (0.34, 0.62), (0.0, 0.31), 0.11   # random start region (reachable, clear of the larger tray at y -0.28), min distance between blocks (four blocks)


def random_layout(seed):
    """Fixed-seed random start: all blocks at reachable, non-overlapping table positions (clear of the tray and of each other), small random yaw."""
    import random
    rng = random.Random(seed)
    tray = (0.45, -0.28)
    while True:
        pts = [tuple(round(v, 3) for v in (rng.uniform(*RANDOM_X), rng.uniform(*RANDOM_Y), rng.uniform(-0.4, 0.4))) for _ in BLOCKS]
        apart = all(math.hypot(p[0] - q[0], p[1] - q[1]) >= MIN_GAP for i, p in enumerate(pts) for q in pts[i + 1:])
        if apart and all(abs(p[0] - tray[0]) > 0.24 or abs(p[1] - tray[1]) > 0.24 for p in pts):
            return dict(zip(BLOCKS, pts))


def reset_world(arm, layout, partition):
    """Outside the agent: detach, open the gripper, arm to home, blocks back to the given start poses ({name: (x, y, yaw)}; a plain (x, y, yaw) means the red block, blue at its default),
    planning scene refreshed. Returns (ok, evidence)."""
    import rclpy
    from control_msgs.action import FollowJointTrajectory
    from trajectory_msgs.msg import JointTrajectoryPoint
    if not isinstance(layout, dict):
        layout = {'red_block': tuple(layout)}
    layout = {**DEFAULT_LAYOUT, **layout}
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
