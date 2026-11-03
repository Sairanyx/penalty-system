"""Fuse world-coordinate positions from multiple cameras.

This first practical version assumes camera positions are already expressed in
metres. It rejects extreme outliers before averaging so a single bad detection
does not dominate the fused position.

Column names follow docs/pipeline: time_ms is milliseconds, _m is metres,
confidence is always the YOLO confidence.
"""

from itertools import combinations
from math import hypot, isfinite
from typing import Literal, TypedDict


class CameraObservation(TypedDict):
    """One camera's measured car position at a shared timestamp.

    Contract from calibration -> fusion:
    - camera: unique camera identifier, e.g. 'cam1'
    - time_ms: grid time in milliseconds, 0 is the flash
    - x_m: x-position in metres in the world frame
    - y_m: y-position in metres in the world frame
    - confidence: YOLO confidence of this detection, 0 to 1
    """

    camera: str
    time_ms: float
    x_m: float
    y_m: float
    confidence: float


class FusedPosition(TypedDict):
    """Combined position for one timestamp.

    Contract from fusion -> penalty (docs/pipeline/fusion_penalties.md):
    - time_ms: grid time in milliseconds, 0 is the flash
    - x_m: fused x-position, or None if no valid result
    - y_m: fused y-position, or None if no valid result
    - confidence: average YOLO confidence of the cameras used, or None if unknown
    - cameras: number of camera detections used
    - spread_m: pairwise spread of accepted detections, or None when not enough data
    - status: 'measured' when valid, else 'unknown'
    """

    time_ms: float
    x_m: float | None
    y_m: float | None
    confidence: float | None
    cameras: int
    spread_m: float | None
    status: Literal["measured", "unknown"]


def fuse_positions(
    times: list[float],
    observations: list[CameraObservation],
    *,
    outlier_threshold_m: float = 0.10,
) -> list[FusedPosition]:
    """Fuse camera positions at matching times using majority consensus.

    Detection -> fusion contract:
      - input: list of CameraObservation entries from all cameras at a shared time
      - output: one FusedPosition per timestamp in `times`

    Positions must already be in metres and timestamps must match exactly, so put
    the cameras on a shared time grid first (scripts/fusion/fuse_session_example_working.py).
    Outlier rejection only removes samples when one unique majority cluster
    fits within ``outlier_threshold_m``. Ambiguous readings are retained.
    """
    if not isfinite(outlier_threshold_m) or outlier_threshold_m < 0:
        raise ValueError("outlier_threshold_m must be a finite, non-negative value")

    seen_times: set[float] = set()
    for time_ms in times:
        if not isfinite(time_ms):
            raise ValueError("time values must be finite numbers")
        if time_ms in seen_times:
            raise ValueError(f"duplicate timestamp in times: {time_ms!r}")
        seen_times.add(time_ms)

    observations_by_time: dict[float, list[CameraObservation]] = {
        time_ms: [] for time_ms in times
    }

    for observation in observations:
        time_ms = observation["time_ms"]
        if time_ms in observations_by_time:
            observations_by_time[time_ms].append(observation)

    trajectory: list[FusedPosition] = []
    for time_ms in times:
        samples = observations_by_time[time_ms]
        if not samples:
            trajectory.append(_unknown(time_ms))
            continue

        cameras = [sample["camera"] for sample in samples]
        if len(cameras) != len(set(cameras)):
            duplicate = next(camera for camera in cameras if cameras.count(camera) > 1)
            raise ValueError(
                f"duplicate observation from camera {duplicate!r} at time {time_ms}"
            )

        samples = _majority_consensus(samples, outlier_threshold_m)

        if not samples:
            trajectory.append(_unknown(time_ms))
            continue

        x_m = sum(sample["x_m"] for sample in samples) / len(samples)
        y_m = sum(sample["y_m"] for sample in samples) / len(samples)
        confidence = sum(sample["confidence"] for sample in samples) / len(samples)
        spread_m = None
        if len(samples) > 1:
            spread_m = max(
                hypot(first["x_m"] - second["x_m"], first["y_m"] - second["y_m"])
                for first, second in combinations(samples, 2)
            )

        trajectory.append(
            {
                "time_ms": time_ms,
                "x_m": x_m,
                "y_m": y_m,
                "confidence": confidence,
                "cameras": len(samples),
                "spread_m": spread_m,
                "status": "measured",
            }
        )

    return trajectory


def _unknown(time_ms: float) -> FusedPosition:
    """A grid point where no camera gave a usable position."""
    return {
        "time_ms": time_ms,
        "x_m": None,
        "y_m": None,
        "confidence": None,
        "cameras": 0,
        "spread_m": None,
        "status": "unknown",
    }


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
