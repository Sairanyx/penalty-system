"""Score one fused session and write penalty outputs."""

import argparse
import csv

from penalty_system import config
from penalty_system.penalty.car_plot import plot_car_footprints
from penalty_system.penalty.plot import plot_lap_penalties, plot_penalties
from penalty_system.penalty.scoring import find_events, score_positions, summarize
from penalty_system.tiles import tile_at
from tqdm import tqdm

PENALTY_FIELDS = (
    "time_ms",
    "x_m",
    "y_m",
    "centre_m",
    "edge_m",
    "level",
    "penalty",
    "lap",
)
EVENT_FIELDS = (
    "event",
    "start_ms",
    "end_ms",
    "worst_level",
    "worst_penalty",
    "x_m",
    "y_m",
    "lap",
    "tile",
)


def _csv_value(value):
    """Format a penalty value for CSV: blank for missing, four decimals for floats."""
    return "" if value is None else round(value, 4) if isinstance(value, float) else value


def _write_csv(path, rows, fields):
    """Write one header and one row per penalty result to *path*."""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(
            {field: _csv_value(row.get(field)) for field in fields} for row in rows
        )


def _lap_label(lap: int, laps: list[int]) -> str:
    """Name lap 0 and the final lap clearly in the session table."""
    if lap == 0:
        return "0 (before start)"
    if lap == max(laps):
        return f"{lap} (not finished)"
    return str(lap)


def _write_summary(path, summary, lap_summaries=None, laps=None):
    """Write session totals and, for a whole-run file, a per-lap table."""
    mean_penalty = (
        "n/a"
        if summary["mean_penalty"] is None
        else f"{summary['mean_penalty']:.1f}"
    )
    lines = [
        f"rows: {summary['rows']} ({summary['measured']} measured, {summary['unknown']} unknown)",
        f"mean_penalty: {mean_penalty}",
        f"events: {summary['events']}",
        f"worst_level: {summary['worst_level']}",
        f"time_on_tape_s: {summary['time_on_tape_s']:.1f}",
    ]
    if lap_summaries is not None and laps is not None:
        # the same column widths for the header and the rows, so the table lines up
        lines.extend(("", f"{'lap':<18} {'mean_penalty':<13} {'events':<7} {'worst_level':<15} time_on_tape_s"))
        for lap in laps:
            lap_summary = lap_summaries[lap]
            lap_mean = lap_summary["mean_penalty"]
            lap_mean_text = "n/a" if lap_mean is None else f"{lap_mean:.1f}"
            lines.append(
                f"{_lap_label(lap, laps):<18} {lap_mean_text:<13} "
                f"{lap_summary['events']:<7} {lap_summary['worst_level']:<15} "
                f"{lap_summary['time_on_tape_s']:.1f}"
            )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    """Score one fused session and write whole-run and per-lap outputs."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="session folder name")
    session = parser.parse_args().session

    session_dir = config.processed_dir() / session
    fused_path = session_dir / "fused.csv"
    if not fused_path.exists():
        raise FileNotFoundError(f"fused.csv not found: {fused_path}")
    with fused_path.open(newline="", encoding="utf-8-sig") as stream:
        fused_rows = list(csv.DictReader(stream))

    penalties = config.load_config("penalties")
    track = config.load_config("track")
    laps_config = config.load_config("laps")
    start_line = laps_config["start_line"]
    scored_rows = score_positions(tqdm(fused_rows, desc="  Penalties", unit="row", ncols=70), track, penalties)
    events = find_events(scored_rows, penalties)
    number = 1
    for event in events:
        event["event"] = number                               # the number on the pictures
        event["tile"] = tile_at(event["x_m"], event["y_m"])   # where the touch started, like "G2"
        number = number + 1
    summary = summarize(scored_rows, events)

    output_dir = session_dir / "penalties"
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(output_dir / "penalty.csv", scored_rows, PENALTY_FIELDS)
    _write_csv(output_dir / "events.csv", events, EVENT_FIELDS)
    lap_numbers = sorted({row["lap"] for row in scored_rows})
    lap_rows: dict[int, list[dict]] = {
        lap: [row for row in scored_rows if row["lap"] == lap]
        for lap in lap_numbers
    }
    lap_events: dict[int, list[dict]] = {
        lap: [event for event in events if event.get("lap") == lap]
        for lap in lap_numbers
    }
    lap_summaries: dict[int, dict] = {
        lap: summarize(lap_rows[lap], lap_events[lap])
        for lap in lap_numbers
    }

    laps_output_dir = session_dir / "laps"
    laps_output_dir.mkdir(parents=True, exist_ok=True)
    for lap in lap_numbers:
        lap_dir = laps_output_dir / f"lap{lap}"
        lap_dir.mkdir(parents=True, exist_ok=True)
        _write_csv(lap_dir / "penalty.csv", lap_rows[lap], PENALTY_FIELDS)
        _write_summary(lap_dir / "score.txt", lap_summaries[lap])
        suffix = " (before start)" if lap == 0 else " (not finished)" if lap == max(lap_numbers) else ""
        plot_penalties(
            track,
            lap_rows[lap],
            lap_events[lap],
            lap_dir / "track_events.png",
            f"Lap {lap}{suffix}, {session}",
            start_line,
        )
        plot_car_footprints(track, lap_rows[lap], lap_events[lap], penalties["car"],
                            lap_dir / "track_cars.png", f"Lap {lap}{suffix}, {session}", start_line)

    plot_lap_penalties(
        track,
        lap_numbers,
        lap_rows,
        lap_events,
        lap_summaries,
        start_line,
        output_dir / "track_events_laps.png",
        session,
    )
    _write_summary(output_dir / "score.txt", summary, lap_summaries, lap_numbers)
    plot_penalties(track, scored_rows, events, output_dir / "track_events.png", f"Whole run, {session}", start_line)
    plot_car_footprints(track, scored_rows, events, penalties["car"], output_dir / "track_cars.png",
                        f"Whole run, {session}", start_line)
    print(f"Scored {summary['rows']} rows ({summary['measured']} measured, {summary['unknown']} unknown)")
    print(f"Saved penalty outputs to {output_dir}")


if __name__ == "__main__":
    main()