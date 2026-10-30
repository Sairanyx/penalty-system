"""Fuse world-coordinate positions from multiple cameras.

This first practical version assumes camera positions are already expressed in
metres and that the project has four cameras. It rejects extreme outliers
before averaging so a single bad detection does not dominate the fused
position.
"""

from itertools import combinations
from math import hypot, isfinite
from typing import Literal, TypedDict


class CameraObservation(TypedDict):
    """One camera's measured car position at a shared timestamp.

    Contract from detection -> fusion:
    - camera: unique camera identifier, e.g. 'cam1'
    - time_s: timestamp in seconds
    - x_m: x-position in metres in the world frame
    - y_m: y-position in metres in the world frame
    """

    camera: str
    time_s: float
    x_m: float
    y_m: float


class FusedPosition(TypedDict):
    """Combined position for one timestamp.

    Contract from fusion -> penalty:
    - time_s: timestamp in seconds
    - x_m: fused x-position, or None if no valid result
    - y_m: fused y-position, or None if no valid result
    - n_cams: number of camera detections used
    - spread_m: pairwise spread of accepted detections, or None when not enough data
    - confidence: normalized confidence in [0.0, 1.0], or None if unknown
    - status: 'measured' when valid, else 'unknown'
    """

    time_s: float
    x_m: float | None
    y_m: float | None
    n_cams: int
    spread_m: float | None
    confidence: float | None
    status: Literal["measured", "unknown"]


def fuse_positions(
    times: list[float],
    observations: list[CameraObservation],
    *,
    outlier_threshold_m: float = 0.05,
    expected_cameras: int = 4,
) -> list[FusedPosition]:
    """Fuse camera positions at matching times using majority consensus.

    Detection -> fusion contract:
      - input: list of CameraObservation entries from all cameras at a shared time
      - output: one FusedPosition per timestamp in `times`

    Positions must already be in metres and timestamps must match exactly.
    Outlier rejection only removes samples when one unique majority cluster
    fits within ``outlier_threshold_m``. Ambiguous readings are retained.
    """
    if not isfinite(outlier_threshold_m) or outlier_threshold_m < 0:
        raise ValueError("outlier_threshold_m must be a finite, non-negative value")
    if expected_cameras <= 0:
        raise ValueError("expected_cameras must be greater than zero")

    seen_times: set[float] = set()
    for time_s in times:
        if not isfinite(time_s):
            raise ValueError("time values must be finite numbers")
        if time_s in seen_times:
            raise ValueError(f"duplicate timestamp in times: {time_s!r}")
        seen_times.add(time_s)

    observations_by_time: dict[float, list[CameraObservation]] = {
        time_s: [] for time_s in times
    }

    for observation in observations:
        time_s = observation["time_s"]
        if time_s in observations_by_time:
            observations_by_time[time_s].append(observation)

    trajectory: list[FusedPosition] = []
    for time_s in times:
        samples = observations_by_time[time_s]
        if not samples:
            trajectory.append(
                {
                    "time_s": time_s,
                    "x_m": None,
                    "y_m": None,
                    "n_cams": 0,
                    "spread_m": None,
                    "confidence": None,
                    "status": "unknown",
                }
            )
            continue

        cameras = [sample["camera"] for sample in samples]
        if len(cameras) != len(set(cameras)):
            duplicate = next(camera for camera in cameras if cameras.count(camera) > 1)
            raise ValueError(
                f"duplicate observation from camera {duplicate!r} at time {time_s}"
            )

        samples = _majority_consensus(samples, outlier_threshold_m)

        if not samples:
            trajectory.append(
                {
                    "time_s": time_s,
                    "x_m": None,
                    "y_m": None,
                    "n_cams": 0,
                    "spread_m": None,
                    "confidence": None,
                    "status": "unknown",
                }
            )
            continue

        x_m = sum(sample["x_m"] for sample in samples) / len(samples)
        y_m = sum(sample["y_m"] for sample in samples) / len(samples)
        spread_m = None
        if len(samples) > 1:
            spread_m = max(
                hypot(first["x_m"] - second["x_m"], first["y_m"] - second["y_m"])
                for first, second in combinations(samples, 2)
            )

        confidence = min(len(samples) / expected_cameras, 1.0)

        trajectory.append(
            {
                "time_s": time_s,
                "x_m": x_m,
                "y_m": y_m,
                "n_cams": len(samples),
                "spread_m": spread_m,
                "confidence": confidence,
                "status": "measured",
            }
        )

    return trajectory


def _majority_consensus(
    samples: list[CameraObservation], threshold_m: float
) -> list[CameraObservation]:
    """Reject outliers only when one unique majority cluster is supported."""
    count = len(samples)
    if count < 3:
        return samples

    for cluster_size in range(count, count // 2, -1):
        candidates: list[tuple[int, ...]] = []
        for indices in combinations(range(count), cluster_size):
            cluster = [samples[index] for index in indices]
            diameter = max(
                hypot(first["x_m"] - second["x_m"], first["y_m"] - second["y_m"])
                for first, second in combinations(cluster, 2)
            )
            if diameter <= threshold_m:
                candidates.append(indices)

        if candidates:
            if len(candidates) == 1:
                return [samples[index] for index in candidates[0]]
            # Multiple equally large majority clusters mean the outlier choice
            # is not clear, so keep every observation and expose the spread.
            return samples

    return samples
