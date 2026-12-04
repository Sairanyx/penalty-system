"""Plot fused car positions on top of the configured track map."""

import argparse
import csv
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from penalty_system import config, style
from penalty_system.tiles import draw_tiles
from tqdm import tqdm

SPREAD_LABEL = "Camera spread (m)\nhow far apart the cameras saw the car, lower = they agree more"


def _track_lines(track: dict) -> list[tuple[list, str]]:
    lines: list[tuple[list, str]] = []
    for boundary_name in ("outer_boundary", "inner_boundary"):
        boundary = track.get(boundary_name) or {}
        if isinstance(boundary, dict):
            for key in ("outside_edge", "track_edge", "infield_edge"):
                points = boundary.get(key)
                if points:
                    lines.append((points, style.TAPE_ORANGE))
        elif boundary:
            lines.append((boundary, style.TAPE_ORANGE))
    centre = track.get("centre_line") or []
    if centre:
        lines.append((centre, style.GREY))
    return lines


def _draw_map(axis, rows: list[dict], track: dict, start_line) -> object | None:
    draw_tiles(axis)                       # the floor tiles, light grey in the background
    for points, color in _track_lines(track):
        xs = [point[0] for point in points] + [points[0][0]]
        ys = [point[1] for point in points] + [points[0][1]]
        axis.plot(xs, ys, color=color, linewidth=1.5)

    axis.plot(
        [start_line[0][0], start_line[1][0]],
        [start_line[0][1], start_line[1][1]],
        color=style.DARK,
        linewidth=3,
    )
    dots = None
    if rows:
        dots = axis.scatter(
            [float(row["x_m"]) for row in rows],
            [float(row["y_m"]) for row in rows],
            c=[float(row["spread_m"] or 0) for row in rows],
            s=7,
            linewidths=0,                  # no outline, so the dots are as thin as the penalty ones
            cmap="viridis",
            vmax=0.15,
        )
    axis.set_aspect("equal")
    return dots


def _lap_title(lap: int, final_lap: int) -> str:
    if lap == 0:
        suffix = " (before start)"
    elif lap == final_lap:
        suffix = " (not finished)"
    else:
        suffix = ""
    return f"Lap {lap}{suffix}"


def main() -> None:
    style.use_tape_font()
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="session folder name")
    session = parser.parse_args().session
    folder = config.processed_dir() / session

    with (folder / "fused.csv").open(newline="", encoding="utf-8") as stream:
        all_rows = list(csv.DictReader(stream))
    rows = [row for row in all_rows if row["status"] == "measured"]
    laps = sorted({int(row["lap"]) for row in all_rows})
    final_lap = max(laps)
    track = config.load_config("track")
    start_line = config.load_config("laps")["start_line"]

    figure, axis = plt.subplots(figsize=(7, 9))
    dots = _draw_map(axis, rows, track, start_line)
    axis.set_title(f"Car path\nWhole run, {session}")
    output = folder / "fused_check.png"
    if dots is not None:
        figure.colorbar(dots, label=SPREAD_LABEL)
    figure.savefig(output, dpi=110, bbox_inches="tight")
    plt.close(figure)
    print(f"{len(rows)} measured rows, saved to {output}")

    for lap in tqdm(laps, desc="  Track maps", unit="lap", ncols=70):
        lap_rows = [
            row
            for row in all_rows
            if int(row["lap"]) == lap and row["status"] == "measured"
        ]
        lap_folder = folder / "laps" / f"lap{lap}"
        lap_folder.mkdir(parents=True, exist_ok=True)
        figure, axis = plt.subplots(figsize=(7, 9))
        dots = _draw_map(axis, lap_rows, track, start_line)
        axis.set_title(f"Car path\n{_lap_title(lap, final_lap)}, {session}")
        if dots is not None:
            figure.colorbar(dots, label=SPREAD_LABEL)
        output = lap_folder / "fused_check.png"
        figure.savefig(output, dpi=110, bbox_inches="tight")
        plt.close(figure)
        print(
            f"{_lap_title(lap, final_lap)}: {len(lap_rows)} measured rows, "
            f"saved to {output}"
        )

    columns = 3
    row_count = math.ceil(len(laps) / columns)
    figure, axes = plt.subplots(
        row_count,
        columns,
        figsize=(5 * columns, 4 * row_count),
        squeeze=False,
        sharex=True,
        sharey=True,                       # every lap map the same scale
    )
    all_lap_axes = []
    shared_dots = None
    for index, lap in enumerate(laps):
        axis = axes.flat[index]
        lap_rows = [
            row
            for row in all_rows
            if int(row["lap"]) == lap and row["status"] == "measured"
        ]
        dots = _draw_map(axis, lap_rows, track, start_line)
        if shared_dots is None and dots is not None:
            shared_dots = dots
        axis.set_title(_lap_title(lap, final_lap))
        axis.tick_params(labelbottom=True, labelleft=True)   # numbers on every map, also with the shared scale
        all_lap_axes.append(axis)
    for axis in list(axes.flat)[len(laps) :]:
        axis.set_visible(False)
    if shared_dots is not None:
        figure.colorbar(shared_dots, ax=all_lap_axes, label=SPREAD_LABEL, shrink=0.8)
    output = folder / "fused_laps.png"
    figure.suptitle(f"Car path\nAll laps, {session}", fontsize=16, fontweight="bold",
                    color=style.DARK, y=0.96, va="bottom")       # above the lap titles, not on them
    figure.savefig(output, dpi=130, bbox_inches="tight")
    plt.close(figure)
    print(f"saved all lap maps to {output}")


if __name__ == "__main__":
    main()
