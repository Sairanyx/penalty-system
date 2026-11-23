"""Score one fused session and write penalty outputs."""

import argparse
import csv

from penalty_system import config
from penalty_system.penalty.plot import plot_penalties
from penalty_system.penalty.scoring import find_events, score_positions, summarize
from tqdm import tqdm

PENALTY_FIELDS = (
    "time_ms",
    "x_m",
    "y_m",
    "centre_m",
    "edge_m",
    "level",
    "penalty",
)
EVENT_FIELDS = (
    "start_ms",
    "end_ms",
    "worst_level",
    "worst_penalty",
    "x_m",
    "y_m",
)


def _csv_value(value):
    return "" if value is None else round(value, 4) if isinstance(value, float) else value


def _write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(
            {field: _csv_value(row.get(field)) for field in fields} for row in rows
        )


def _write_summary(path, summary):
    mean_penalty = (
        "n/a"
        if summary["mean_penalty"] is None
        else f"{summary['mean_penalty']:.1f}"
    )
    path.write_text(
        "\n".join(
            (
                f"rows: {summary['rows']} ({summary['measured']} measured, {summary['unknown']} unknown)",
                f"mean_penalty: {mean_penalty}",
                f"events: {summary['events']}",
                f"worst_level: {summary['worst_level']}",
                f"time_on_tape_s: {summary['time_on_tape_s']:.1f}",
            )
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> None:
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
    scored_rows = score_positions(tqdm(fused_rows, desc="  Penalties", unit="row", ncols=70), track, penalties)
    events = find_events(scored_rows, penalties)
    summary = summarize(scored_rows, events)

    output_dir = session_dir / "penalties"
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(output_dir / "penalty.csv", scored_rows, PENALTY_FIELDS)
    _write_csv(output_dir / "events.csv", events, EVENT_FIELDS)
    _write_summary(output_dir / "score.txt", summary)
    plot_penalties(track, scored_rows, events, output_dir / "track_events.png", session)
    print(f"Scored {summary['rows']} rows ({summary['measured']} measured, {summary['unknown']} unknown)")
    print(f"Saved penalty outputs to {output_dir}")


if __name__ == "__main__":
    main()