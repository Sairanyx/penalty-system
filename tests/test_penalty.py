import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from penalty_system import config
from penalty_system.penalty.scoring import find_events, score_positions, summarize
from scripts.penalties import score_session


def _rectangle(x_min, x_max, y_min, y_max):
    return [
        [x_min, y_min],
        [x_max, y_min],
        [x_max, y_max],
        [x_min, y_max],
    ]


TRACK = {
    "centre_line": [[-1.5, 0.0], [1.5, 0.0]],
    "outer_boundary": {
        "track_edge": _rectangle(-2.0, 2.0, -5.0, 1.0),
        "outside_edge": _rectangle(-2.1, 2.1, -5.1, 1.1),
    },
    "inner_boundary": {
        "track_edge": _rectangle(-0.5, 0.5, -4.0, -3.0),
        "infield_edge": _rectangle(-0.6, 0.6, -4.1, -3.1),
    },
}

PENALTIES = {
    "drift": {"drift_max": 40, "drift_power": 2},
    "levels": {
        "near_on_tape": 50,
        "near_past_tape": 65,
        "far_on_tape": 75,
        "off_track": 100,
    },
    "events": {"exit_margin_metres": 0.02, "min_clear_seconds": 0.5},
    "car": {"contact_width_metres": 0.18},
}


def _row(time_ms, y_m, status="measured"):
    return {
        "time_ms": str(time_ms),
        "x_m": "0",
        "y_m": str(y_m) if status == "measured" else "",
        "status": status,
    }


class PenaltyScoringTests(unittest.TestCase):
    def test_session_script_writes_all_outputs_for_synthetic_input(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            session_directory = root / "sample-session"
            session_directory.mkdir()
            track = config.load_config("track")
            centre_x, centre_y = track["centre_line"][0]
            with (session_directory / "fused.csv").open(
                "w", newline="", encoding="utf-8-sig"
            ) as stream:
                writer = csv.DictWriter(
                    stream, fieldnames=("time_ms", "x_m", "y_m", "status", "lap")
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "time_ms": 0,
                        "x_m": centre_x,
                        "y_m": centre_y,
                        "status": "measured",
                        "lap": 0,
                    }
                )
                writer.writerow(
                    {"time_ms": 40, "x_m": "", "y_m": "", "status": "unknown", "lap": 1}
                )

            with (
                patch.object(config, "processed_dir", return_value=root),
                patch.object(sys, "argv", ["score_session.py", "--session", "sample-session"]),
            ):
                score_session.main()

            output_directory = session_directory / "penalties"
            self.assertEqual(
                {path.name for path in output_directory.iterdir()},
                {
                    "penalty.csv",
                    "events.csv",
                    "score.txt",
                    "track_events.png",
                    "track_events_laps.png",
                    "track_cars.png",
                },
            )
            self.assertGreater((output_directory / "track_events.png").stat().st_size, 0)
            with (output_directory / "penalty.csv").open(
                newline="", encoding="utf-8"
            ) as stream:
                output_rows = list(csv.DictReader(stream))
            self.assertEqual(len(output_rows), 2)
            self.assertEqual(output_rows[0]["level"], "drift")
            self.assertEqual(output_rows[0]["penalty"], "0.0")
            self.assertEqual(output_rows[1]["level"], "unknown")
            self.assertEqual(output_rows[1]["penalty"], "")
            self.assertEqual(output_rows[0]["lap"], "0")
            self.assertEqual(output_rows[1]["lap"], "1")
            self.assertTrue((session_directory / "laps" / "lap0" / "penalty.csv").exists())
            self.assertTrue((session_directory / "laps" / "lap1" / "penalty.csv").exists())
            self.assertTrue((output_directory / "track_events_laps.png").stat().st_size > 0)

    def test_mean_penalty_of_one_lap_is_correct(self):
        rows = [_row(0, 0.455), _row(40, 0.455), _row(80, 0.455)]
        scored = score_positions(rows, TRACK, PENALTIES)
        summary = summarize(scored, [])
        self.assertAlmostEqual(summary["mean_penalty"], 10.0)

    def test_drift_and_tape_levels_follow_configured_thresholds(self):
        rows = [
            _row(0, 0.455),
            _row(40, 0.91),
            _row(80, 1.01),
            _row(120, 1.09),
            _row(160, 1.19),
        ]

        scored = score_positions(rows, TRACK, PENALTIES)

        self.assertEqual([row["level"] for row in scored], [
            "drift", "near_on_tape", "near_past_tape", "far_on_tape", "off_track"
        ])
        self.assertAlmostEqual(scored[0]["penalty"], 10.0)
        self.assertEqual([row["penalty"] for row in scored[1:]], [50, 65, 75, 100])

    def test_unknown_rows_are_kept_without_a_score(self):
        scored = score_positions([_row(0, 0, "unknown")], TRACK, PENALTIES)

        self.assertEqual(len(scored), 1)
        self.assertEqual(scored[0]["level"], "unknown")
        self.assertIsNone(scored[0]["penalty"])
        self.assertIsNone(scored[0]["x_m"])

    def test_inner_tape_uses_the_opposite_track_side_sign(self):
        rows = [
            _row(0, -2.91),
            _row(40, -3.01),
            _row(80, -3.11),
            _row(120, -3.20),
        ]

        scored = score_positions(rows, TRACK, PENALTIES)

        self.assertEqual(
            [row["level"] for row in scored],
            ["near_on_tape", "near_past_tape", "far_on_tape", "off_track"],
        )

    def test_event_stays_open_until_clear_for_the_configured_duration(self):
        rows = [_row(0, 1.09), _row(40, 1.09), _row(80, 0.88)]
        rows.extend(_row(time_ms, 0.88) for time_ms in range(120, 641, 40))
        scored = score_positions(rows, TRACK, PENALTIES)

        events = find_events(scored, PENALTIES)
        summary = summarize(scored, events)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start_ms"], 0.0)
        self.assertEqual(events[0]["end_ms"], 40.0)
        self.assertEqual(events[0]["worst_level"], "far_on_tape")
        self.assertEqual(summary["events"], 1)
        self.assertEqual(summary["time_on_tape_s"], 0.08)


if __name__ == "__main__":
    unittest.main()