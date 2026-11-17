"""Where the board lay on the floor for every placement, from the tape measurements
in configs/floor_points.yaml. All positions in metres, world coordinates."""

import math

import numpy as np


def chalk_positions(cfg):
    """x, y of every chalk mark. O = p1 A is (0, 0), R is at (0, -o_to_r)."""
    length = cfg["o_to_r"]
    points = {"p1 A": (0.0, 0.0)}
    for name, (from_o, from_r, side) in cfg["marks"].items():
        # the point is from_o away from O and from_r away from R: two circles that cross
        y = (from_r ** 2 - from_o ** 2 - length ** 2) / (2 * length)
        x = math.sqrt(max(from_o ** 2 - y ** 2, 0.0))
        points[name] = (side * x, y)
    return points


def placements(cfg):
    """For every placement: (pattern corner A, direction along A -> B, direction into the board)."""
    chalk = chalk_positions(cfg)
    along = cfg["border"]["along"]
    across = cfg["border"]["across"]
    result = {}
    for p in cfg["placements"]:
        a = np.array(chalk[f"{p} A"])
        b = np.array(chalk[f"{p} B"])
        u = (b - a) / np.linalg.norm(b - a)     # along the edge A -> B
        n = np.array([u[1], -u[0]])             # 90 degrees from u, pointing into the board
        corner = a + along * u + across * n     # chalk is at the plate corner, the pattern starts inside
        result[p] = (corner, u, n)
    return result


def board_to_world(points, corner, u, n):
    """Board points (x, y on the pattern, metres) -> world points (x, y, z = 0)."""
    xy = corner + np.outer(points[:, 0], u) + np.outer(points[:, 1], n)
    return np.column_stack([xy, np.zeros(len(points))])
