"""Draw the floor tile maps, with all numbers from the config files.

    uv run python scripts/track/make_tile_map.py

Saves three pages in docs/calibration/, as PDF and as PNG in images/:
    tile_map         the tile names and the distances from p1
    tile_map_boards  where the calibration board lay for p1 to p13
    tile_map_track   the track on the tiles
"""

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42      # real letters in the PDF, so no viewer cuts bits off
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon

from penalty_system import config, style
from penalty_system.calibration.floor import chalk_positions
from penalty_system.tiles import tile_at, tile_shapes

TILES = config.load_config("tiles")
SIZE = TILES["tile_size"]
TOP = TILES["top_y"]
RIGHT = TILES["right_x"]
BOTTOM = TOP - len(TILES["rows"]) * SIZE
LEFT = RIGHT - 6 * SIZE                       # the widest rows have 6 tiles
RED = "#C0392B"
OUTPUT = config.PROJECT_ROOT / "docs" / "calibration"


def draw_tiles(axis, label_colour):
    """The tiles with their names, and which end is which."""
    for name, corners in tile_shapes():
        axis.add_patch(Polygon(corners, facecolor="#444544", edgecolor="white", linewidth=1.5))
        middle = np.mean(corners, axis=0)
        axis.text(middle[0], middle[1], name, ha="center", va="center", fontweight="bold", color=label_colour)

    axis.text((LEFT + RIGHT) / 2, TOP + 0.2, "cam1 / cam2 end", ha="center", color=style.DARK)
    axis.text((LEFT + RIGHT) / 2, BOTTOM - 0.3, "cam3 / cam4 end (R)", ha="center", color=style.DARK)
    axis.set_xlim(LEFT - 0.3, RIGHT + 0.3)
    axis.set_ylim(BOTTOM - 0.45, TOP + 0.4)
    axis.set_aspect("equal")
    axis.axis("off")


def draw_start_line(axis):
    """The start line from laps.yaml, black with a white edge so it shows on the dark tiles."""
    (x1, y1), (x2, y2) = config.load_config("laps")["start_line"]
    x2 = min(x2, RIGHT)                       # stop at the edge of the tiles
    axis.plot([x1, x2], [y1, y2], color="white", linewidth=8, zorder=4, solid_capstyle="butt")
    axis.plot([x1, x2], [y1, y2], color="black", linewidth=5, zorder=4, solid_capstyle="butt")


def save_page(name, title, lines, draw):
    """One A4 page: the drawing on the left, a title and a few lines on the right."""
    figure = plt.figure(figsize=(11.69, 8.27))
    axis = figure.add_axes([0.03, 0.06, 0.50, 0.84])
    draw(axis)
    figure.text(0.57, 0.88, title, fontsize=22, fontweight="bold", color=style.DARK)
    for i, line in enumerate(lines):
        figure.text(0.57, 0.82 - i * 0.04, line, fontsize=12, color=style.DARK)
    figure.savefig(OUTPUT / f"{name}.pdf")
    figure.savefig(OUTPUT / "images" / f"{name}.png", dpi=110)
    plt.close(figure)
    print(f"Saved {OUTPUT / name}.pdf")


def tiles_with_distances(axis):
    """Page 1: the tile names, the start line and the distances from p1 to the edges."""
    draw_tiles(axis, style.TAPE_ORANGE)
    draw_start_line(axis)
    for x, y in [(0, TOP), (0, BOTTOM), (LEFT, 0), (RIGHT, 0)]:
        axis.annotate("", xy=(x, y), xytext=(0, 0), arrowprops=dict(arrowstyle="->", color=RED, lw=1.4))
        axis.text(x / 2 + 0.05, y / 2 + 0.05, f"{abs(x + y):.2f} m", color=RED, fontweight="bold",
                  bbox=dict(facecolor="white", edgecolor="none"))
    axis.plot([0], [0], "o", color=RED)


def tiles_with_boards(axis):
    """Page 2: where the calibration board lay for each placement."""
    draw_tiles(axis, "#8A8A8A")
    floor = config.load_config("floor_points")
    chalk = chalk_positions(floor)
    for p in floor["placements"]:
        a = np.array(chalk[f"{p} A"])
        b = np.array(chalk[f"{p} B"])
        along = (b - a) / np.linalg.norm(b - a)
        into = np.array([along[1], -along[0]])          # from the A -> B edge into the board
        corners = [a, b, b + 0.595 * into, a + 0.595 * into]
        axis.add_patch(Polygon(corners, facecolor="none", edgecolor=style.TAPE_ORANGE, linewidth=1.5))
        middle = np.mean(corners, axis=0)
        axis.text(middle[0], middle[1], p, ha="center", va="center", fontweight="bold",
                  bbox=dict(boxstyle="round", facecolor="white", edgecolor=style.TAPE_ORANGE))


def tiles_with_track(axis):
    """Page 3: the tape, the centre line and the start line on the tiles."""
    draw_tiles(axis, "#8A8A8A")
    track = config.load_config("track")
    lines = [(track["centre_line"], "white")]
    for part in ["outer_boundary", "inner_boundary"]:
        for edge in track[part]:
            lines.append((track[part][edge], style.TAPE_ORANGE))
    for points, colour in lines:
        loop = np.array(points + [points[0]])
        axis.plot(loop[:, 0], loop[:, 1], color=colour, linewidth=2)
    draw_start_line(axis)


def main():
    """Draw and save the three tile map pages."""
    style.use_tape_font()
    save_page("tile_map", "Track tiles", [
        f"Mats of {SIZE * 100:.0f} x {SIZE * 100:.0f} cm, named row letter + number, like G2.",
        "Stand at the cam1 / cam2 end: row A is closest,",
        "numbers count from your left (the p7 side).",
        f"Cut tiles: {TILES['bottom_half'][0]} only its bottom half, {TILES['top_left_half'][0]} only its top-left half.",
        "Rows H and I are one tile shorter: H1 and I1 sit under G2.",
        f"Red: p1, the world origin (0, 0), in {tile_at(0, 0)}, and its distance to the edges.",
        "Black: the start line.",
    ], tiles_with_distances)
    save_page("tile_map_boards", "Calibration boards", [
        "Where the board lay for each placement, p1 to p13.",
        "From configs/floor_points.yaml.",
    ], tiles_with_boards)
    save_page("tile_map_track", "Track on the tiles", [
        "Orange: the tape. White: the centre line. Black: the start line.",
    ], tiles_with_track)


if __name__ == "__main__":
    main()
