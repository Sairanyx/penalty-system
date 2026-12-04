"""Sync camera world CSVs to the flash and write one fused session CSV."""

import argparse
import csv
from statistics import median

import yaml

from penalty_system import config
from penalty_system.fusion.fuse import CameraObservation, FusedPosition, fuse_positions
from tqdm import tqdm

CAMERAS = ("cam1", "cam2", "cam3", "cam4")
STEP_MS = 40
OUTLIER_M = 0.10
OUTPUT_FIELDS = (
    "time_ms", "x_m", "y_m", "confidence", "cameras", "spread_m", "status", "lap"
)


def read_flash(session: str) -> dict[str, float]:
    path = config.raw_dir() / session / "session.yaml"
    with path.open(encoding="utf-8") as stream:
        session_config = yaml.safe_load(stream) or {}
    flash = session_config.get("flash_ms")
    if not isinstance(flash, dict):
        raise ValueError(f"missing flash_ms mapping in {path}")
    return {camera: float(value) for camera, value in flash.items()}


def read_camera(path, flash_ms: float) -> list[dict[str, float]]:
    """Read world positions, sync to flash, and omit pre-flash rows."""
    rows = []
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            time_ms = float(row["time_ms"]) - flash_ms
            if time_ms < 0:
                continue
            rows.append(
                {
                    "time_ms": time_ms,
                    "x_m": float(row["x_m"]),
                    "y_m": float(row["y_m"]),
                    "confidence": float(row["confidence"]),
                }
            )
    return rows


def snap_to_grid(rows: list[dict[str, float]]) -> dict[int, dict[str, float]]:
    """Snap rows to 40 ms; keep the closest row on collisions."""
    grid: dict[int, dict[str, float]] = {}
    for row in rows:
        point_ms = round(row["time_ms"] / STEP_MS) * STEP_MS
        previous = grid.get(point_ms)
        if previous is None or abs(row["time_ms"] - point_ms) < abs(
            previous["time_ms"] - point_ms
        ):
            grid[point_ms] = row
    return grid


def _side(line_start, line_end, point) -> float:
    return (line_end[0] - line_start[0]) * (point[1] - line_start[1]) - (
        line_end[1] - line_start[1]
    ) * (point[0] - line_start[0])


def _crossed(line, start, end) -> int:
    p, q = line
    side_start = _side(p, q, start)
    side_end = _side(p, q, end)
    # A touch or a run along the line is not a crossing. add_laps() remembers
    # the last point off the line, so exact line points are handled cleanly.
    if side_start * side_end >= 0:
        return 0
    if (_side(start, end, p) < 0) == (_side(start, end, q) < 0):
        return 0
    return 1 if side_end > 0 else -1


def add_laps(rows: list[FusedPosition], line) -> None:
    lap = 0
    direction = 0
    previous = None
    for row in rows:
        if row["status"] == "measured":
            point = (row["x_m"], row["y_m"])
            side = _side(line[0], line[1], point)
            if previous is not None and side != 0:
                crossing = _crossed(line, previous, point)
                if crossing:
                    if direction == 0:
                        direction = crossing
                    lap += 1 if crossing == direction else -1
            if side != 0:
                previous = point
        row["lap"] = lap  # type: ignore[typeddict-unknown-key]


def _round_or_empty(value):
    return "" if value is None else round(value, 4)


def _write_fused_csv(path, rows) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "time_ms": row["time_ms"],
                    "x_m": _round_or_empty(row["x_m"]),
                    "y_m": _round_or_empty(row["y_m"]),
                    "confidence": _round_or_empty(row["confidence"]),
                    "cameras": row["cameras"],
                    "spread_m": _round_or_empty(row["spread_m"]),
                    "status": row["status"],
                    "lap": row["lap"],  # type: ignore[typeddict-item]
                }
            )


def _lap_label(lap: int, final_lap: int) -> str:
    if lap == 0:
        return " (before start)"
    if lap == final_lap:
        return " (not finished)"
    return ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="session folder name")
    session = parser.parse_args().session

    folder = config.processed_dir() / session
    flash = read_flash(session)
    grids: dict[str, dict[int, dict[str, float]]] = {}
    for camera in tqdm(CAMERAS, desc="  Fusion", unit="camera", ncols=70):
        path = folder / "world" / f"{camera}.csv"
        if camera not in flash:
            print(f"{camera}: no flash time, skipped")
        elif not path.exists():
            print(f"{camera}: no world file, skipped")
        else:
            grids[camera] = snap_to_grid(read_camera(path, flash[camera]))
            print(f"{camera}: {len(grids[camera])} grid points")

    nonempty = [grid for grid in grids.values() if grid]
    if not nonempty:
        raise ValueError(f"no post-flash world positions found for session {session!r}")

    last_ms = max(max(grid) for grid in nonempty)
    times = list(range(0, last_ms + STEP_MS, STEP_MS))
    observations: list[CameraObservation] = []
    for camera, grid in grids.items():
        observations.extend(
            {
                "camera": camera,
                "time_ms": point_ms,
                "x_m": row["x_m"],
                "y_m": row["y_m"],
                "confidence": row["confidence"],
            }
            for point_ms, row in grid.items()
        )

    fused = fuse_positions(times, observations, outlier_threshold_m=OUTLIER_M)
    add_laps(fused, config.load_config("laps")["start_line"])
    folder.mkdir(parents=True, exist_ok=True)
    _write_fused_csv(folder / "fused.csv", fused)
    rows_by_lap: dict[int, list[FusedPosition]] = {}
    for row in fused:
        lap = row["lap"]  # type: ignore[typeddict-item]
        rows_by_lap.setdefault(lap, []).append(row)

    final_lap = max(rows_by_lap)
    for lap, lap_rows in sorted(rows_by_lap.items()):
        lap_folder = folder / "laps" / f"lap{lap}"
        lap_folder.mkdir(parents=True, exist_ok=True)
        lap_path = lap_folder / "fused.csv"
        _write_fused_csv(lap_path, lap_rows)
        count = sum(row["status"] == "measured" for row in lap_rows)
        print(f"lap {lap}{_lap_label(lap, final_lap)}: {count} measured rows, saved to {lap_path}")

    measured = [row for row in fused if row["status"] == "measured"]
    spreads = [row["spread_m"] for row in measured if row["spread_m"] is not None]
    spread_summary = f"median spread {median(spreads):.3f} m" if spreads else "no multi-camera spread values"
    print(f"{len(fused)} grid points, {len(measured)} measured, {spread_summary}")
    print(f"laps: {final_lap}")
    print(f"Saved to {folder / 'fused.csv'}")


if __name__ == "__main__":
    main()
