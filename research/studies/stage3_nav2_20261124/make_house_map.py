"""Build an occupancy map of turtlebot3_house by rasterizing the collision BOXES of the world's own model.sdf. Offline, no Gazebo.

Why: the installed Nav2 package ships a map only for turtlebot3_world, not for the house. Rules and limits (stated, not hidden):
  * a box counts as a wall if it crosses the lidar height band (0.15 to 0.3 m above the floor): doors and windows above or below that band are correctly open;
  * mesh furniture (tables, trash can, mailbox) is NOT in this map; the lidar still sees it in the simulation and Nav2's obstacle layer handles it;
  * free = every cell that is not a wall inside the grid (walls plus a 1 m margin). No inside/outside inference: the house has real gaps in the band and the robot can drive through them,
    so an inferred "outside" would be a guess that makes the map disagree with the simulator. Task designers keep goals inside the house.
Output: world/house_map.pgm + world/house_map.yaml (resolution 0.05 m; free 254, occupied 0).
"""
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SDF = Path("/opt/ros/jazzy/share/turtlebot3_gazebo/models/turtlebot3_house/model.sdf")
OUT = Path(__file__).resolve().parent / "world"
RES = 0.05
MARGIN = 1.0
SPAWN = (-2.0, -0.5)     # default spawn of turtlebot3_house.launch.py


def pose(text):
    v = [float(x) for x in (text or "0 0 0 0 0 0").split()]
    return v + [0.0] * (6 - len(v))


def compose(parent, child):
    """2D pose composition (x, y, yaw) with z added; all house links are upright, so roll and pitch are ignored."""
    c, s = math.cos(parent[2]), math.sin(parent[2])
    return parent[0] + c * child[0] - s * child[1], parent[1] + s * child[0] + c * child[1], parent[2] + child[2], parent[3] + child[3]


def p4(text):
    v = pose(text)
    return v[0], v[1], v[5], v[2]


MESH_FOOTPRINT = 0.4      # meters: meshes (mailbox, trash cans, marble table) are approximated by a square of this side; the real mesh extents were not read (stated limitation)


def boxes():
    """(owner, center x, center y, size x, size y, yaw, center z, size z) of every collision shape of the house model AND its furniture sub-models, in the world frame.
    Boxes are exact; cylinders become squares of their diameter; meshes become a MESH_FOOTPRINT square of height 1 m (approximation)."""
    root = ET.parse(SDF).getroot().find("model")
    owners = [(root, (0.0, 0.0, 0.0, 0.0), "house")] + [(m, p4(m.findtext("pose")), m.get("name")) for m in root.findall("model")]
    for model, mpose, owner in owners:
        for link in model.findall("link"):
            lpose = compose(mpose, p4(link.findtext("pose")))
            for col in link.findall("collision"):
                world = compose(lpose, p4(col.findtext("pose")))
                geometry = col.find("geometry")
                if geometry.find("box") is not None:
                    sx, sy, sz = [float(x) for x in geometry.findtext("box/size").split()]
                elif geometry.find("cylinder") is not None:
                    sx = sy = 2 * float(geometry.findtext("cylinder/radius"))
                    sz = float(geometry.findtext("cylinder/length"))
                else:
                    sx = sy = MESH_FOOTPRINT
                    world = (world[0], world[1], world[2], 0.5)
                    sz = 1.0
                yield f"{owner}/{link.get('name')}", world[0], world[1], sx, sy, world[2], world[3], sz


def corners(cx, cy, sx, sy, yaw):
    for ax, ay in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        yield cx + math.cos(yaw) * ax * sx / 2 - math.sin(yaw) * ay * sy / 2, cy + math.sin(yaw) * ax * sx / 2 + math.cos(yaw) * ay * sy / 2


def build():
    walls = [b for b in boxes() if b[6] + b[7] / 2 > 0.15 and b[6] - b[7] / 2 < 0.3]
    points = [p for _, cx, cy, sx, sy, yaw, _, _ in walls for p in corners(cx, cy, sx, sy, yaw)]
    x0, y0 = min(p[0] for p in points) - MARGIN, min(p[1] for p in points) - MARGIN
    w, h = int((max(p[0] for p in points) + MARGIN - x0) / RES) + 1, int((max(p[1] for p in points) + MARGIN - y0) / RES) + 1
    wall = [[False] * w for _ in range(h)]
    for _, cx, cy, sx, sy, yaw, _, _ in walls:
        c, s = math.cos(yaw), math.sin(yaw)
        r = math.hypot(sx, sy) / 2
        for j in range(max(int((cy - r - y0) / RES), 0), min(int((cy + r - y0) / RES) + 2, h)):
            for i in range(max(int((cx - r - x0) / RES), 0), min(int((cx + r - x0) / RES) + 2, w)):
                px, py = x0 + (i + 0.5) * RES - cx, y0 + (j + 0.5) * RES - cy
                if abs(c * px + s * py) <= sx / 2 and abs(-s * px + c * py) <= sy / 2:
                    wall[j][i] = True
    return walls, x0, y0, w, h, wall


def main():
    walls, x0, y0, w, h, wall = build()
    if wall[int((SPAWN[1] - y0) / RES)][int((SPAWN[0] - x0) / RES)]:
        sys.exit("the spawn cell is inside a wall: the pose chain is wrong")
    OUT.mkdir(exist_ok=True)
    with open(OUT / "house_map.pgm", "wb") as f:
        f.write(f"P5\n{w} {h}\n255\n".encode())
        for j in range(h - 1, -1, -1):          # PGM row 0 is the top (largest y)
            f.write(bytes(0 if wall[j][i] else 254 for i in range(w)))
    (OUT / "house_map.yaml").write_text(f"image: house_map.pgm\nmode: trinary\nresolution: {RES}\norigin: [{x0:.3f}, {y0:.3f}, 0.0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n")
    print(f"{len(walls)} wall boxes in the lidar band; map {w}x{h} cells, origin ({x0:.2f},{y0:.2f}), {sum(map(sum, wall))} wall cells")


if __name__ == "__main__":
    main()
