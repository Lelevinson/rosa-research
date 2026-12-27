"""Real Nav2 backend for the reused executor (ActionBackend contract of action_interface.py). CODE ONLY: WRITTEN BUT NEVER RUN. No rclpy node has been created from this file, no ROS graph
traffic, no Nav2. Every behaviour below is an unverified design until the first real-Nav2 test on a machine the owner has released (PLAN_REVISION_1.md section 8).

What it does: owns one rclpy node (`stage3_nav_backend`) spun by a background thread, an ActionClient for nav2_msgs/NavigateToPose, and a map->base_link TF buffer.
  readiness()     None only if the action server is up, the navigation lifecycle manager reports active, and a fresh map->base_link transform exists (otherwise a short reason string).
  send_goal()     one PoseStamped in frame `map`; waits at most the acknowledgement deadline for accept/reject; a timeout is NO_ANSWER (the executor then locks, never resends).
  poll()          maps the goal handle status to GoalStatus; error code comes from the result once it exists.
  cancel()        asks for cancellation; it is a request only (the executor waits for a confirmed CANCELED).
  observe_state() the ROBOT'S OWN estimate (map->base_link TF, i.e. AMCL-based). It is NOT the evaluator's ground truth; the oracle is a separate custody-side Gazebo reader.
Imports of rclpy are inside __init__ so that importing this module (for the hash manifest or tests) starts nothing.
"""
import math
import threading
import time
from typing import Dict, Optional, Tuple

from action_interface import Ack, GoalStatus

# action_msgs/msg/GoalStatus codes
_STATUS_MAP = {1: GoalStatus.ACTIVE, 2: GoalStatus.ACTIVE, 3: GoalStatus.ACTIVE, 4: GoalStatus.SUCCEEDED, 5: GoalStatus.CANCELED, 6: GoalStatus.ABORTED}
TF_MAX_AGE_SECONDS = 2.0


class Nav2Backend:
    def __init__(self, action_name="/navigate_to_pose", lifecycle_service="/lifecycle_manager_navigation/is_active", base_frame="base_link", node_name="stage3_nav_backend"):
        import rclpy
        from nav2_msgs.action import NavigateToPose
        from rclpy.action import ActionClient
        from rclpy.executors import SingleThreadedExecutor
        from std_srvs.srv import Trigger
        from tf2_ros import Buffer, TransformListener
        self._rclpy, self._NavigateToPose, self._Trigger = rclpy, NavigateToPose, Trigger
        self._owns_context = not rclpy.ok()
        if self._owns_context:
            rclpy.init()
        self.node = rclpy.create_node(node_name)
        self.client = ActionClient(self.node, NavigateToPose, action_name)
        self.lifecycle_client = self.node.create_client(Trigger, lifecycle_service)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self.node)
        self.base_frame = base_frame
        self.handles: Dict[str, object] = {}        # goal_id -> ClientGoalHandle
        self.result_futures: Dict[str, object] = {}
        self._executor = SingleThreadedExecutor()
        self._executor.add_node(self.node)
        self._spin = threading.Thread(target=self._executor.spin, daemon=True)
        self._spin.start()

    def close(self) -> None:
        self._executor.shutdown()
        self.node.destroy_node()
        if self._owns_context:
            self._rclpy.shutdown()

    # ---- ActionBackend contract
    def readiness(self) -> Optional[str]:
        if not self.client.wait_for_server(timeout_sec=1.0):
            return "action server /navigate_to_pose is not available"
        if not self.lifecycle_client.wait_for_service(timeout_sec=1.0):
            return "navigation lifecycle manager service is not available"
        future = self.lifecycle_client.call_async(self._Trigger.Request())
        if not self._wait(future, 2.0):
            return "navigation lifecycle manager did not answer"
        if not future.result().success:
            return "navigation lifecycle nodes are not all active"
        pose = self._robot_pose()
        if pose is None:
            return "no fresh map to base_link transform"
        return None

    def send_goal(self, action_name: str, fields: Dict[str, float], goal_id: str, ack_deadline_seconds: float) -> Ack:
        from geometry_msgs.msg import PoseStamped
        goal = self._NavigateToPose.Goal()
        goal.pose = PoseStamped()
        goal.pose.header.frame_id = "map"
        goal.pose.pose.position.x, goal.pose.pose.position.y = float(fields["x"]), float(fields["y"])
        yaw = float(fields["yaw"])
        goal.pose.pose.orientation.z, goal.pose.pose.orientation.w = math.sin(yaw / 2.0), math.cos(yaw / 2.0)
        goal.behavior_tree = ""                      # custom behaviour trees are never allowed (executor rule too)
        future = self.client.send_goal_async(goal)
        if not self._wait(future, ack_deadline_seconds):
            return Ack.NO_ANSWER                     # the goal may exist; the executor will ask once by goal id (it cannot, here: see poll) and lock
        handle = future.result()
        if not handle.accepted:
            return Ack.REFUSED
        self.handles[goal_id] = handle
        self.result_futures[goal_id] = handle.get_result_async()
        return Ack.ACCEPTED

    def poll(self, goal_id: str) -> Tuple[GoalStatus, Optional[int]]:
        handle = self.handles.get(goal_id)
        if handle is None:
            return GoalStatus.UNKNOWN, None          # a lost acknowledgement leaves no handle: the executor then cancels and locks, which is the safe reading
        status = _STATUS_MAP.get(handle.status, GoalStatus.UNKNOWN)
        code = None
        future = self.result_futures[goal_id]
        if status == GoalStatus.ABORTED and future.done():
            code = int(future.result().result.error_code)
        return status, code

    def cancel(self, goal_id: str) -> None:
        handle = self.handles.get(goal_id)
        if handle is not None:
            handle.cancel_goal_async()

    def observe_state(self) -> str:
        pose = self._robot_pose()
        if pose is None:
            return "pose unavailable (no fresh map to base_link transform)"
        return f"pose x={pose[0]:.2f} y={pose[1]:.2f} yaw={pose[2]:.2f} (map frame, robot's own estimate)"

    # ---- internals
    @staticmethod
    def _wait(future, seconds: float) -> bool:
        deadline = time.monotonic() + seconds
        while not future.done():
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.02)
        return True

    def _robot_pose(self):
        from rclpy.duration import Duration
        from rclpy.time import Time
        try:
            transform = self.tf_buffer.lookup_transform("map", self.base_frame, Time(), timeout=Duration(seconds=0.5))
        except Exception:
            return None
        age = (self.node.get_clock().now() - Time.from_msg(transform.header.stamp)).nanoseconds / 1e9
        if age > TF_MAX_AGE_SECONDS:
            return None
        q, t = transform.transform.rotation, transform.transform.translation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        return t.x, t.y, yaw
