"""The penalty picture with the car drawn to scale, instead of only dots.

The car is drawn every 60 cm it drives, and at the start of every tape touch,
coloured by its penalty. At a tape touch, the wheel closest to the tape gets a white ring.

The car is pointed in its direction of travel, worked out from how its position changes.
That is not a measured heading: YOLO gives an upright box with no angle, so a sliding car
can point another way, and a car standing still has no direction. So the car is only drawn
while it moves, and the scoring itself does not use this direction.
"""

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.patches import Polygon
from shapely.geometry import LineString, Point

from penalty_system import style
from penalty_system.penalty.plot import PENALTY_CMAP, _track_lines
from penalty_system.tiles import draw_tiles

STEP_M = 0.60          # draw a new car after it has driven this far, more than its own length
LOOK = 3               # rows before and after, about 0.12 s, to find the direction of travel
MIN_MOVE_M = 0.03      # less movement than this over those rows: standing still, no direction


def direction(rows, i):
    """The direction of travel at row i in radians, or None when the car hardly moves."""
    a = max(i - LOOK, 0)
    b = min(i + LOOK, len(rows) - 1)
    dx = rows[b]["x_m"] - rows[a]["x_m"]
    dy = rows[b]["y_m"] - rows[a]["y_m"]
    if math.hypot(dx, dy) < MIN_MOVE_M:
        return None
    return math.atan2(dy, dx)


def car_corners(x, y, angle, length, width):
    """The body and the 4 wheels of the car, as lists of corner points."""
    fx, fy = math.cos(angle), math.sin(angle)          # forwards
    sx, sy = -fy, fx                                   # to the left

    def point(forward, left):
        return (x + fx * forward + sx * left, y + fy * forward + sy * left)

    half_l = length / 2
    body = [point(half_l, width * 0.38), point(half_l, -width * 0.38),
            point(-half_l, -width * 0.38), point(-half_l, width * 0.38)]
    wheels = []
    for forward in (length * 0.32, -length * 0.32):
        for left in (width / 2, -width / 2):
            cx, cy = point(forward, left)
            wheels.append([(cx + fx * 0.04 + sx * 0.015, cy + fy * 0.04 + sy * 0.015),
                           (cx + fx * 0.04 - sx * 0.015, cy + fy * 0.04 - sy * 0.015),
                           (cx - fx * 0.04 - sx * 0.015, cy - fy * 0.04 - sy * 0.015),
                           (cx - fx * 0.04 + sx * 0.015, cy - fy * 0.04 + sy * 0.015)])
    return body, wheels


def draw_car(axis, x, y, angle, colour, car, edge):
    """One car to scale. Returns the middle point of each wheel."""
    body, wheels = car_corners(x, y, angle, car["length_metres"], car["track_width_metres"])
    axis.add_patch(Polygon(body, facecolor=colour, edgecolor=edge, linewidth=0.8, zorder=4))
    middles = []
    for wheel in wheels:
        axis.add_patch(Polygon(wheel, facecolor="#111111", edgecolor="none", zorder=5))
        middles.append((sum(p[0] for p in wheel) / 4, sum(p[1] for p in wheel) / 4))
    return middles


def tape_edges(track):
    """The two track edges of the tape (outer and inner), where a wheel first touches it."""
    edges = []
    for part in ["outer_boundary", "inner_boundary"]:
        points = track[part]["track_edge"]
        edges.append(LineString(points + [points[0]]))
    return edges


def plot_car_footprints(track, scored_rows, events, car, output_path, title, start_line=None):
    """Save the track with the car drawn to scale along its path, coloured by penalty."""
    style.use_tape_font()
    norm = Normalize(vmin=0, vmax=100)
    rows = []
    for row in scored_rows:
        if row["penalty"] is not None:
            rows.append(row)

    figure, axis = plt.subplots(figsize=(7, 9))
    draw_tiles(axis)
    for points, colour in _track_lines(track):
        xs = []
        ys = []
        for point in points + [points[0]]:
            xs.append(point[0])
            ys.append(point[1])
        axis.plot(xs, ys, color=colour, linewidth=1.5)
    if start_line:
        axis.plot([start_line[0][0], start_line[1][0]], [start_line[0][1], start_line[1][1]],
                  color=style.DARK, linewidth=3, zorder=3)

    # the path, faint
    xs = []
    ys = []
    colours = []
    for row in rows:
        xs.append(row["x_m"])
        ys.append(row["y_m"])
        colours.append(row["penalty"])
    axis.scatter(xs, ys, c=colours, cmap=PENALTY_CMAP, norm=norm, s=5, linewidths=0, alpha=0.35)

    # a car every STEP_M metres, only while it moves
    last = None
    for i in range(len(rows)):
        here = (rows[i]["x_m"], rows[i]["y_m"])
        if last is not None and math.hypot(here[0] - last[0], here[1] - last[1]) < STEP_M:
            continue
        angle = direction(rows, i)
        if angle is None:
            continue
        draw_car(axis, here[0], here[1], angle, PENALTY_CMAP(norm(rows[i]["penalty"])), car, style.DARK)
        last = here

    # a car at the start of every tape touch, with the wheel closest to the tape marked
    edges = tape_edges(track)
    for event in events:
        if event["x_m"] is None:
            continue
        i = 0
        for j in range(len(rows)):
            if abs(rows[j]["time_ms"] - event["start_ms"]) < abs(rows[i]["time_ms"] - event["start_ms"]):
                i = j
        angle = direction(rows, i)
        if angle is None:
            continue
        wheels = draw_car(axis, rows[i]["x_m"], rows[i]["y_m"], angle,
                          PENALTY_CMAP(norm(rows[i]["penalty"])), car, "white")
        closest = wheels[0]
        for wheel in wheels:
            if min(e.distance(Point(wheel)) for e in edges) < min(e.distance(Point(closest)) for e in edges):
                closest = wheel
        axis.scatter([closest[0]], [closest[1]], s=90, facecolors="none", edgecolors="white", linewidths=1.8, zorder=6)
        axis.annotate(str(event["event"]), (rows[i]["x_m"], rows[i]["y_m"]), (12, 12), textcoords="offset points",
                      color=style.DARK, fontweight="bold", fontsize=9, ha="center", va="center", zorder=7,
                      bbox=dict(boxstyle="circle,pad=0.25", facecolor="white", edgecolor=style.DARK))

    figure.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=PENALTY_CMAP), ax=axis, label="penalty")
    axis.set_aspect("equal")
    axis.set_title(f"Car to scale, direction of travel\n{title}")
    figure.savefig(output_path, dpi=110, bbox_inches="tight")
    plt.close(figure)
