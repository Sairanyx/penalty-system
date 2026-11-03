"""
The 4 cameras' car positions in metres -> one car position every 40 ms.

    uv run python scripts/fusion/fuse_session_example_working.py --session 2026-10-13_s01_track2_centre

Input:  data/processed/<session>/world/cam1.csv ... cam4.csv   (from detections_to_world.py)
        data/raw/<session>/session.yaml                        (flash_ms per camera)
Output: data/processed/<session>/fused.csv
        columns: time_ms, x_m, y_m, confidence, cameras, spread_m, status
        time_ms is from the flash, so 0 is the flash for every camera.
        This is what penalties (Hetvi) reads, see docs/pipeline/fusion_penalties.md
"""

import argparse
import csv
from statistics import median

import yaml

from penalty_system import config
from penalty_system.fusion.fuse_example_working import fuse_positions

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
STEP_MS = 40        # one fused position every 40 ms, about one frame per camera
OUTLIER_M = 0.10    # a camera further than this from the others is left out


def read_flash(session):
    """flash_ms per camera from session.yaml, e.g. {"cam1": 11716, ...}"""
    path = config.raw_dir(config.load_config()) / session / "session.yaml"
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["flash_ms"]


def read_camera(path, flash_ms):
    """One world csv -> list of rows with the time synced on the flash. Rows before the flash are dropped."""
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            synced = float(r["time_ms"]) - flash_ms
            if synced < 0:
                continue
            rows.append({"time": synced, "x_m": float(r["x_m"]), "y_m": float(r["y_m"]),
                         "confidence": float(r["confidence"])})
    return rows


def snap_to_grid(rows):
    """Puts every row on its nearest grid point (0, 40, 80 ...). If two rows land on the same point, the closer one stays."""
    grid = {}
    for r in rows:
        point = round(r["time"] / STEP_MS) * STEP_MS
        if point not in grid or abs(r["time"] - point) < abs(grid[point]["time"] - point):
            grid[point] = r
    return grid


def round_or_empty(value):
    """None (unknown) becomes an empty cell, numbers get 4 decimals."""
    return "" if value is None else round(value, 4)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="e.g. 2026-10-13_s01_track2_centre")
    args = parser.parse_args()

    folder = config.processed_dir(config.load_config()) / args.session
    flash = read_flash(args.session)

    # every camera on the same grid
    grids = {}
    for cam in CAMERAS:
        path = folder / "world" / f"{cam}.csv"
        if not path.exists():
            print(f"{cam}: no world file, skipped")
            continue
        grids[cam] = snap_to_grid(read_camera(path, flash[cam]))
        print(f"{cam}: {len(grids[cam])} grid points")

    # every grid point from the flash to the last row, also the ones no camera saw
    last = max(max(grid) for grid in grids.values())
    times = list(range(0, last + STEP_MS, STEP_MS))

    observations = []
    for cam, grid in grids.items():
        for point, r in grid.items():
            observations.append({"camera": cam, "time_ms": point, "x_m": r["x_m"], "y_m": r["y_m"],
                                 "confidence": r["confidence"]})

    fused = fuse_positions(times, observations, outlier_threshold_m=OUTLIER_M)

    with open(folder / "fused.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time_ms", "x_m", "y_m", "confidence", "cameras", "spread_m", "status"])
        for row in fused:
            writer.writerow([row["time_ms"], round_or_empty(row["x_m"]), round_or_empty(row["y_m"]),
                             round_or_empty(row["confidence"]), row["cameras"], round_or_empty(row["spread_m"]),
                             row["status"]])

    measured = [row for row in fused if row["status"] == "measured"]
    spreads = [row["spread_m"] for row in measured if row["spread_m"] is not None]
    print(f"{len(fused)} grid points, {len(measured)} measured, median spread {median(spreads):.3f} m")
    print(f"Saved to {folder / 'fused.csv'}")


if __name__ == "__main__":
    main()
