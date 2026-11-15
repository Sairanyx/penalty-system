"""Plot fused car positions on top of the configured track map."""

import argparse
import csv

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from penalty_system import config


def _track_lines(track: dict) -> list[tuple[list, str]]:
    lines: list[tuple[list, str]] = []
    for boundary_name in ("outer_boundary", "inner_boundary"):
        boundary = track.get(boundary_name) or {}
        if isinstance(boundary, dict):
            for key in ("outside_edge", "track_edge", "infield_edge"):
                points = boundary.get(key)
                if points:
                    lines.append((points, "orange"))
        elif boundary:
            lines.append((boundary, "orange"))
    centre = track.get("centre_line") or []
    if centre:
        lines.append((centre, "grey"))
    return lines


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="session folder name")
    session = parser.parse_args().session
    folder = config.processed_dir() / session

    with (folder / "fused.csv").open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row["status"] == "measured"]
    track = config.load_config("track")

    figure, axis = plt.subplots(figsize=(7, 9))
    for points, color in _track_lines(track):
        xs = [point[0] for point in points] + [points[0][0]]
        ys = [point[1] for point in points] + [points[0][1]]
        axis.plot(xs, ys, color=color, linewidth=1)

    if rows:
        dots = axis.scatter(
            [float(row["x_m"]) for row in rows],
            [float(row["y_m"]) for row in rows],
            c=[float(row["spread_m"] or 0) for row in rows],
            s=4,
            cmap="viridis",
            vmax=0.15,
        )
        figure.colorbar(dots, label="spread_m")
    axis.set_aspect("equal")
    axis.set_title(f"fused.csv on track.yaml, {session}")
    output = folder / "fused_check.png"
    figure.savefig(output, dpi=110, bbox_inches="tight")
    plt.close(figure)
    print(f"{len(rows)} measured rows, saved to {output}")


if __name__ == "__main__":
    main()
