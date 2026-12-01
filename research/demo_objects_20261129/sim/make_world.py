"""Generate the objects world SDF (study-local). LABEL: object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only.
World frame = robot base_link frame (the robot is spawned at the world origin, base_link identity), table top at z = 0 (same height as the robot base).
Usage: python make_world.py <out.sdf> [--block X Y YAW] [--blue X Y YAW] [--tray X Y]   (metres, radians; block at rest on the table, tray on the table)"""
import argparse
import math
from pathlib import Path

BLOCK_SIZE = 0.045            # 4.5 cm cube
TRAY = dict(floor=(0.40, 0.26, 0.01), wall=0.012, wall_h=0.03)   # v4: larger tray (v2 0.30 x 0.20) so four blocks fit
COLORS = {'red_block': '0.85 0.05 0.05 1', 'blue_block': '0.05 0.15 0.90 1', 'green_block': '0.10 0.70 0.15 1', 'yellow_block': '0.95 0.85 0.05 1'}


def block(name, x, y, yaw, z=None):
    s = BLOCK_SIZE
    z = s / 2 if z is None else z
    return f"""
    <model name="{name}">
      <pose>{x} {y} {z} 0 0 {yaw}</pose>
      <link name="block_link">
        <inertial><mass>0.05</mass><inertia><ixx>0.00002</ixx><iyy>0.00002</iyy><izz>0.00002</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia></inertial>
        <collision name="c"><geometry><box><size>{s} {s} {s}</size></box></geometry>
          <surface><friction><ode><mu>1.5</mu><mu2>1.5</mu2></ode></friction><contact><ode><kp>100000</kp><kd>100</kd></ode></contact></surface></collision>
        <visual name="v"><geometry><box><size>{s} {s} {s}</size></box></geometry>
          <material><ambient>{COLORS[name]}</ambient><diffuse>{COLORS[name]}</diffuse></material></visual>
      </link>
    </model>"""


def tray(x, y):
    fw, fd, fh = TRAY['floor']
    w, wh = TRAY['wall'], TRAY['wall_h']
    def box(name, px, py, pz, sx, sy, sz, color):
        return f"""
        <collision name="{name}_c"><pose>{px} {py} {pz} 0 0 0</pose><geometry><box><size>{sx} {sy} {sz}</size></box></geometry></collision>
        <visual name="{name}_v"><pose>{px} {py} {pz} 0 0 0</pose><geometry><box><size>{sx} {sy} {sz}</size></box></geometry>
          <material><ambient>{color}</ambient><diffuse>{color}</diffuse></material></visual>"""
    color = '0.15 0.35 0.75 1'
    parts = box('floor', 0, 0, fh / 2, fw, fd, fh, color)
    parts += box('wall_n', 0, fd / 2 - w / 2, fh + wh / 2, fw, w, wh, color) + box('wall_s', 0, -fd / 2 + w / 2, fh + wh / 2, fw, w, wh, color)
    parts += box('wall_e', fw / 2 - w / 2, 0, fh + wh / 2, w, fd, wh, color) + box('wall_w', -fw / 2 + w / 2, 0, fh + wh / 2, w, fd, wh, color)
    return f"""
    <model name="tray">
      <static>true</static>
      <pose>{x} {y} 0 0 0 0</pose>
      <link name="tray_link">{parts}
      </link>
    </model>"""


def world(red=(0.42, 0.12, 0.0), blue=(0.60, 0.06, 0.0), tray_xy=(0.45, -0.28), green=(0.36, 0.28, 0.0), yellow=(0.62, 0.28, 0.0)):
    return f"""<?xml version="1.0"?>
<!-- STUDY-LOCAL objects world. LABEL: object poses read from the simulator (ground truth); simulated gripper with grasp assist; demonstration only. -->
<sdf version="1.9">
  <world name="objects_world">
    <physics name="1ms" type="ignored"><max_step_size>0.002</max_step_size><real_time_factor>1.0</real_time_factor></physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <gravity>0 0 -9.8</gravity>
    <light type="directional" name="sun"><cast_shadows>true</cast_shadows><pose>0 0 10 0 0 0</pose><diffuse>0.9 0.9 0.9 1</diffuse><direction>-0.5 0.1 -0.9</direction></light>
    <model name="ground">
      <static>true</static>
      <link name="g"><collision name="c"><pose>0 0 -0.7 0 0 0</pose><geometry><plane><normal>0 0 1</normal><size>10 10</size></plane></geometry></collision>
        <visual name="v"><pose>0 0 -0.7 0 0 0</pose><geometry><plane><normal>0 0 1</normal><size>10 10</size></plane></geometry><material><ambient>0.75 0.75 0.75 1</ambient><diffuse>0.75 0.75 0.75 1</diffuse></material></visual></link>
    </model>
    <model name="table">
      <static>true</static>
      <pose>0.55 0 -0.35 0 0 0</pose>
      <link name="table_link">
        <collision name="c"><geometry><box><size>1.0 1.2 0.70</size></box></geometry></collision>
        <visual name="v"><geometry><box><size>1.0 1.2 0.70</size></box></geometry><material><ambient>0.6 0.45 0.3 1</ambient><diffuse>0.6 0.45 0.3 1</diffuse></material></visual>
      </link>
    </model>{block('red_block', *red)}{block('blue_block', *blue)}{block('green_block', *green)}{block('yellow_block', *yellow)}{tray(*tray_xy)}
  </world>
</sdf>
"""


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--block', nargs=3, type=float, default=[0.42, 0.12, 0.0], help='red block x y yaw')
    ap.add_argument('--blue', nargs=3, type=float, default=[0.60, 0.06, 0.0], help='blue block x y yaw')
    ap.add_argument('--green', nargs=3, type=float, default=[0.36, 0.28, 0.0], help='green block x y yaw')
    ap.add_argument('--yellow', nargs=3, type=float, default=[0.62, 0.28, 0.0], help='yellow block x y yaw')
    ap.add_argument('--tray', nargs=2, type=float, default=[0.45, -0.28])
    a = ap.parse_args()
    Path(a.out).write_text(world(tuple(a.block), tuple(a.blue), tuple(a.tray), tuple(a.green), tuple(a.yellow)), encoding='utf-8')
    print(a.out)
