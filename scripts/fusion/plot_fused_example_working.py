"""
Draws fused.csv on top of the track map, to check fusion by eye.

    uv run python scripts/fusion/plot_fused_example_working.py --session 2026-10-13_s01_track2_centre

Input:  data/processed/<session>/fused.csv and configs/track.yaml
Output: data/processed/<session>/fused_check.png
        The dots should follow the track. Colour = spread_m, how far apart the cameras were.
"""

import argparse
import csv

import matplotlib
matplotlib.use("Agg")    # only save to a file, no window
import matplotlib.pyplot as plt

from penalty_system import config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="e.g. 2026-10-13_s01_track2_centre")
    args = parser.parse_args()

    folder = config.processed_dir(config.load_config()) / args.session
    track = config.load_config("track")

    with open(folder / "fused.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "measured"]

    fig, ax = plt.subplots(figsize=(7, 9))

    # the tape edges in orange, the white line in grey
    tape = [track["outer_boundary"]["track_edge"], track["outer_boundary"]["outside_edge"],
            track["inner_boundary"]["track_edge"], track["inner_boundary"]["infield_edge"]]
    for line in tape + [track["centre_line"]]:
        xs = [p[0] for p in line] + [line[0][0]]    # repeat the first point to close the loop
        ys = [p[1] for p in line] + [line[0][1]]
        ax.plot(xs, ys, color="grey" if line is track["centre_line"] else "orange", linewidth=1)

    # spread of 1 camera rows is empty, draw those as 0
    dots = ax.scatter([float(r["x_m"]) for r in rows], [float(r["y_m"]) for r in rows],
                      c=[float(r["spread_m"] or 0) for r in rows], s=4, cmap="viridis", vmax=0.15)

    fig.colorbar(dots, label="spread_m")
    ax.set_aspect("equal")    # 1 m is the same length in x and y
    ax.set_title(f"fused.csv on track.yaml, {args.session}")
    fig.savefig(folder / "fused_check.png", dpi=110, bbox_inches="tight")
    print(f"{len(rows)} measured rows, saved to {folder / 'fused_check.png'}")


if __name__ == "__main__":
    main()
