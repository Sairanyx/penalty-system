import unittest

from penalty_system.fusion.fuse_example_working import CameraObservation, fuse_positions


class FusePositionsTests(unittest.TestCase):
    def test_averages_cameras_and_marks_missing_positions(self) -> None:
        times = [0, 40, 80]
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam2", "time_ms": 0, "x_m": 0.2, "y_m": 0.0, "confidence": 0.7},
            # At 40 ms, only cam1 sees the car.
            {"camera": "cam1", "time_ms": 40, "x_m": 0.4, "y_m": 0.1, "confidence": 0.8},
            # At 80 ms neither camera sees it, so there is no row.
        ]

        trajectory = fuse_positions(times, observations, outlier_threshold_m=0.05)

        self.assertEqual(len(trajectory), 3)
        self.assertAlmostEqual(trajectory[0]["x_m"], 0.1)
        self.assertAlmostEqual(trajectory[0]["y_m"], 0.0)
        self.assertEqual(trajectory[0]["cameras"], 2)
        self.assertAlmostEqual(trajectory[0]["spread_m"], 0.2)
        self.assertAlmostEqual(trajectory[0]["confidence"], 0.8)
        self.assertEqual(trajectory[0]["status"], "measured")

        self.assertAlmostEqual(trajectory[1]["x_m"], 0.4)
        self.assertEqual(trajectory[1]["cameras"], 1)
        self.assertIsNone(trajectory[1]["spread_m"])
        self.assertAlmostEqual(trajectory[1]["confidence"], 0.8)

        self.assertIsNone(trajectory[2]["x_m"])
        self.assertIsNone(trajectory[2]["y_m"])
        self.assertEqual(trajectory[2]["cameras"], 0)
        self.assertIsNone(trajectory[2]["confidence"])
        self.assertEqual(trajectory[2]["status"], "unknown")

    def test_ignores_a_far_outlier_for_four_camera_fusion(self) -> None:
        times = [0]
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam2", "time_ms": 0, "x_m": 0.01, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam3", "time_ms": 0, "x_m": 0.02, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam4", "time_ms": 0, "x_m": 10.0, "y_m": 10.0, "confidence": 0.3},
        ]

        trajectory = fuse_positions(times, observations)

        self.assertEqual(trajectory[0]["cameras"], 3)
        self.assertAlmostEqual(trajectory[0]["x_m"], 0.01)
        self.assertAlmostEqual(trajectory[0]["y_m"], 0.0)
        self.assertEqual(trajectory[0]["status"], "measured")

    def test_outlier_confidence_is_left_out(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam2", "time_ms": 0, "x_m": 0.01, "y_m": 0.0, "confidence": 0.8},
            {"camera": "cam3", "time_ms": 0, "x_m": 0.02, "y_m": 0.0, "confidence": 0.7},
            {"camera": "cam4", "time_ms": 0, "x_m": 10.0, "y_m": 10.0, "confidence": 0.1},
        ]

        result = fuse_positions([0], observations)[0]

        self.assertAlmostEqual(result["confidence"], 0.8)

    def test_two_cameras_are_averaged(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0, "x_m": 4.0, "y_m": 2.0, "confidence": 0.9},
            {"camera": "cam2", "time_ms": 0, "x_m": 4.2, "y_m": 2.2, "confidence": 0.7},
        ]

        result = fuse_positions([0], observations)[0]

        self.assertEqual(result["cameras"], 2)
        self.assertAlmostEqual(result["x_m"], 4.1)
        self.assertAlmostEqual(result["y_m"], 2.1)
        self.assertAlmostEqual(result["confidence"], 0.8)
        self.assertEqual(result["status"], "measured")

    def test_does_not_guess_which_of_two_cameras_is_wrong(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam2", "time_ms": 0, "x_m": 10.0, "y_m": 0.0, "confidence": 0.9},
        ]

        result = fuse_positions([0], observations)[0]

        self.assertEqual(result["cameras"], 2)
        self.assertAlmostEqual(result["x_m"], 5.0)
        self.assertAlmostEqual(result["spread_m"], 10.0)

    def test_keeps_readings_when_multiple_majority_clusters_are_possible(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0, "x_m": 0.00, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam2", "time_ms": 0, "x_m": 0.04, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam3", "time_ms": 0, "x_m": 0.08, "y_m": 0.0, "confidence": 0.9},
        ]

        # 5 cm limit: cam1+cam2 and cam2+cam3 both fit, so it is not clear which one is wrong
        result = fuse_positions([0], observations, outlier_threshold_m=0.05)[0]

        self.assertEqual(result["cameras"], 3)
        self.assertAlmostEqual(result["x_m"], 0.04)
        self.assertAlmostEqual(result["spread_m"], 0.08)

    def test_rejects_duplicate_camera_observations_at_one_timestamp(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.9},
            {"camera": "cam1", "time_ms": 0, "x_m": 0.1, "y_m": 0.0, "confidence": 0.9},
        ]

        with self.assertRaisesRegex(ValueError, "duplicate observation"):
            fuse_positions([0], observations)

    def test_rejects_duplicate_timestamps_in_the_output_grid(self) -> None:
        observations: list[CameraObservation] = [
            {"camera": "cam1", "time_ms": 0, "x_m": 0.0, "y_m": 0.0, "confidence": 0.9},
        ]

        with self.assertRaisesRegex(ValueError, "duplicate timestamp"):
            fuse_positions([0, 0], observations)


if __name__ == "__main__":
    unittest.main()
