import unittest

from penalty_system.fusion.fuse import CameraObservation, fuse_positions
from scripts.fusion.fuse_session import add_laps, snap_to_grid


def _position(x: float | None, y: float | None, status: str = "measured") -> dict:
    return {
        "time_ms": 0.0,
        "x_m": x,
        "y_m": y,
        "confidence": 0.8 if status == "measured" else None,
        "cameras": 1 if status == "measured" else 0,
        "spread_m": None,
        "status": status,
    }


class LapAndGridTests(unittest.TestCase):
    line = ((0.0, -1.0), (0.0, 1.0))

    def test_three_forward_crossings_make_laps_one_two_and_three(self) -> None:
        points = [
            (-1, 0), (1, 0), (1, 2), (-1, 2), (-1, 0),
            (1, 0), (1, 2), (-1, 2), (-1, 0), (1, 0),
        ]
        rows = [_position(x, y) for x, y in points]

        add_laps(rows, self.line)  # type: ignore[arg-type]

        self.assertEqual([row["lap"] for row in rows], [0, 1, 1, 1, 1, 2, 2, 2, 2, 3])

    def test_forward_then_backward_crossing_returns_to_previous_lap(self) -> None:
        rows = [_position(-1, 0), _position(1, 0), _position(-1, 0)]

        add_laps(rows, self.line)  # type: ignore[arg-type]

        self.assertEqual([row["lap"] for row in rows], [0, 1, 0])

    def test_jittering_to_and_from_the_line_does_not_count_extra_laps(self) -> None:
        points = [(-1, 0), (0, 0), (-1, 0), (0, 0), (-1, 0)]
        rows = [_position(x, y) for x, y in points]

        add_laps(rows, self.line)  # type: ignore[arg-type]

        self.assertEqual([row["lap"] for row in rows], [0, 0, 0, 0, 0])

    def test_unknown_rows_keep_the_current_lap(self) -> None:
        rows = [_position(-1, 0), _position(1, 0), _position(None, None, "unknown"), _position(1, 0)]

        add_laps(rows, self.line)  # type: ignore[arg-type]

        self.assertEqual([row["lap"] for row in rows], [0, 1, 1, 1])

    def test_snap_to_grid_keeps_the_closest_row_when_points_collide(self) -> None:
        rows = [
            {"time_ms": 38.0, "x_m": 38.0},
            {"time_ms": 41.0, "x_m": 41.0},
            {"time_ms": 79.0, "x_m": 79.0},
        ]

        grid = snap_to_grid(rows)

        self.assertEqual(set(grid), {40, 80})
        self.assertEqual(grid[40]["time_ms"], 41.0)
        self.assertEqual(grid[80]["time_ms"], 79.0)


class FusePositionsTests(unittest.TestCase):
    def test_averages_cameras_and_marks_missing_positions(self) -> None:
        times = [0.0, 40.0, 80.0]
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0.0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.8},
            {"camera": "cam2", "time_ms": 0.0, "x_m": 0.2, "y_m": 0.0, "confidence": 0.6},
            {"camera": "cam1", "time_ms": 40.0, "x_m": 0.4, "y_m": 0.1, "confidence": 0.7},
        ]

        trajectory = fuse_positions(times, observations)

        self.assertEqual(len(trajectory), 3)
        self.assertAlmostEqual(trajectory[0]["x_m"], 0.1)
        self.assertAlmostEqual(trajectory[0]["y_m"], 0.0)
        self.assertEqual(trajectory[0]["cameras"], 2)
        self.assertAlmostEqual(trajectory[0]["spread_m"], 0.2)
        self.assertAlmostEqual(trajectory[0]["confidence"], 0.7)
        self.assertEqual(trajectory[0]["time_ms"], 0.0)
        self.assertEqual(trajectory[0]["status"], "measured")

        self.assertAlmostEqual(trajectory[1]["x_m"], 0.4)
        self.assertEqual(trajectory[1]["cameras"], 1)
        self.assertIsNone(trajectory[1]["spread_m"])
        self.assertAlmostEqual(trajectory[1]["confidence"], 0.7)

        self.assertIsNone(trajectory[2]["x_m"])
        self.assertIsNone(trajectory[2]["y_m"])
        self.assertEqual(trajectory[2]["cameras"], 0)
        self.assertIsNone(trajectory[2]["confidence"])
        self.assertEqual(trajectory[2]["status"], "unknown")

    def test_ignores_a_far_outlier_and_its_confidence(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0.0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.8},
            {"camera": "cam2", "time_ms": 0.0, "x_m": 0.01, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam3", "time_ms": 0.0, "x_m": 0.02, "y_m": 0.0, "confidence": 1.0},
            {"camera": "cam4", "time_ms": 0.0, "x_m": 10.0, "y_m": 10.0, "confidence": 0.0},
        ]

        result = fuse_positions([0.0], observations)[0]

        self.assertEqual(result["cameras"], 3)
        self.assertAlmostEqual(result["x_m"], 0.01)
        self.assertAlmostEqual(result["y_m"], 0.0)
        self.assertAlmostEqual(result["confidence"], 0.9)
        self.assertEqual(result["status"], "measured")

    def test_confidence_is_mean_of_the_available_camera_confidences(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0.0, "x_m": 4.0, "y_m": 2.0, "confidence": 0.4},
            {"camera": "cam2", "time_ms": 0.0, "x_m": 4.2, "y_m": 2.2, "confidence": 0.8},
        ]

        result = fuse_positions([0.0], observations)[0]

        self.assertEqual(result["cameras"], 2)
        self.assertAlmostEqual(result["x_m"], 4.1)
        self.assertAlmostEqual(result["y_m"], 2.1)
        self.assertAlmostEqual(result["confidence"], 0.6)
        self.assertEqual(result["status"], "measured")

    def test_does_not_guess_which_of_two_cameras_is_wrong(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0.0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.8},
            {"camera": "cam2", "time_ms": 0.0, "x_m": 10.0, "y_m": 0.0, "confidence": 0.6},
        ]

        result = fuse_positions([0.0], observations)[0]

        self.assertEqual(result["cameras"], 2)
        self.assertAlmostEqual(result["x_m"], 5.0)
        self.assertAlmostEqual(result["spread_m"], 10.0)

    def test_keeps_readings_when_multiple_majority_clusters_are_possible(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0.0, "x_m": 0.00, "y_m": 0.0, "confidence": 0.8},
            {"camera": "cam2", "time_ms": 0.0, "x_m": 0.04, "y_m": 0.0, "confidence": 0.8},
            {"camera": "cam3", "time_ms": 0.0, "x_m": 0.08, "y_m": 0.0, "confidence": 0.8},
        ]

        result = fuse_positions([0.0], observations)[0]

        self.assertEqual(result["cameras"], 3)
        self.assertAlmostEqual(result["x_m"], 0.04)
        self.assertAlmostEqual(result["spread_m"], 0.08)

    def test_rejects_duplicate_camera_observations_at_one_timestamp(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0.0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.8},
            {"camera": "cam1", "time_ms": 0.0, "x_m": 0.1, "y_m": 0.0, "confidence": 0.8},
        ]

        with self.assertRaisesRegex(ValueError, "duplicate observation"):
            fuse_positions([0.0], observations)

    def test_rejects_duplicate_timestamps_in_the_output_grid(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0.0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.8},
        ]

        with self.assertRaisesRegex(ValueError, "duplicate timestamp"):
            fuse_positions([0.0, 0.0], observations)


if __name__ == "__main__":
    unittest.main()
