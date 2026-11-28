"""Score fused car positions against the track boundaries."""

from dataclasses import dataclass
from math import isfinite

from shapely.geometry import LineString, Point, Polygon


@dataclass(frozen=True)
class _Boundary:
    """One edge of the tape, as a line and as the area it closes in."""

    line: LineString
    polygon: Polygon
    track_inside: bool

    def distance(self, point: Point) -> float:
        """Distance from the point to this edge: plus on the track side, minus past it."""
        distance = self.line.distance(point)
        in_track = self.polygon.contains(point) == self.track_inside
        return distance if in_track else -distance


@dataclass(frozen=True)
class _Track:
    """The centre line and both tapes, each tape as (track edge, far edge)."""

    centre_line: LineString
    boundaries: tuple[tuple[_Boundary, _Boundary], ...]


def _coordinates(points, name: str, *, closed: bool = False) -> list[tuple[float, float]]:
    """Points from track.yaml as (x, y) numbers, checked that there are enough of them."""
    coordinates = [(float(point[0]), float(point[1])) for point in points]
    minimum = 3 if closed else 2
    if len(coordinates) < minimum:
        raise ValueError(f"{name} must contain at least {minimum} points")
    if not all(isfinite(value) for point in coordinates for value in point):
        raise ValueError(f"{name} coordinates must be finite")
    return coordinates


def _make_boundary(points, name: str, *, track_inside: bool) -> _Boundary:
    """One closed tape edge. track_inside says if the track is inside or outside this loop."""
    coordinates = _coordinates(points, name, closed=True)
    if coordinates[0] != coordinates[-1]:
        coordinates.append(coordinates[0])
    return _Boundary(
        line=LineString(coordinates),
        polygon=Polygon(coordinates),
        track_inside=track_inside,
    )


def _make_track(track_config: dict) -> _Track:
    """The track from track.yaml: the centre line, the outer tape and the inner tape."""
    centre_points = _coordinates(track_config["centre_line"], "centre_line")
    if centre_points[0] != centre_points[-1]:
        centre_points.append(centre_points[0])
    outer = track_config["outer_boundary"]
    inner = track_config["inner_boundary"]
    return _Track(
        centre_line=LineString(centre_points),
        boundaries=(
            (
                _make_boundary(
                    outer["track_edge"], "outer track_edge", track_inside=True
                ),
                _make_boundary(
                    outer["outside_edge"], "outer outside_edge", track_inside=True
                ),
            ),
            (
                _make_boundary(
                    inner["track_edge"], "inner track_edge", track_inside=False
                ),
                _make_boundary(
                    inner["infield_edge"], "inner infield_edge", track_inside=False
                ),
            ),
        ),
    )


def _number(value, name: str) -> float:
    """The value as a number, with an error if it is not a real number."""
    result = float(value)
    if not isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def score_positions(
    fused_rows: list[dict], track_config: dict, penalty_config: dict
) -> list[dict]:
    """Return one penalty row for every input row, keeping unknowns unknown.

    The lap value is copied unchanged from fusion when present. Missing lap
    columns are treated as lap 0 for compatibility with older fused.csv files.
    """
    track = _make_track(track_config)
    car = penalty_config["car"]
    half_width = _number(car["contact_width_metres"], "contact_width_metres") / 2
    tolerance_m = 1e-9
    drift_max = _number(penalty_config["drift"]["drift_max"], "drift_max")
    drift_power = _number(penalty_config["drift"]["drift_power"], "drift_power")
    levels = penalty_config["levels"]

    scored = []
    for row in fused_rows:
        time_ms = _number(row["time_ms"], "time_ms")
        lap = int(row.get("lap") or 0)
        if row.get("status") != "measured":
            scored.append(
                {
                    "time_ms": time_ms,
                    "x_m": None,
                    "y_m": None,
                    "centre_m": None,
                    "edge_m": None,
                    "level": "unknown",
                    "penalty": None,
                    "lap": lap,
                }
            )
            continue

        x_m = _number(row["x_m"], "x_m")
        y_m = _number(row["y_m"], "y_m")
        point = Point(x_m, y_m)
        centre_m = track.centre_line.distance(point)
        choices = []
        for track_edge, far_edge in track.boundaries:
            edge_m = track_edge.distance(point)
            far_m = far_edge.distance(point)
            choices.append((edge_m, far_m))
        # use the tape the car is closest to, the outer or the inner one
        edge_m, far_m = min(choices, key=lambda distance_pair: distance_pair[0])

        # the near wheel is the one closest to the tape, the far wheel the other one

        if far_m <= -half_width + tolerance_m:              # far wheel past the tape: the whole car is off
            level, penalty = "off_track", levels["off_track"]
        elif edge_m <= -half_width + tolerance_m:           # far wheel on the tape
            level, penalty = "far_on_tape", levels["far_on_tape"]
        elif far_m <= half_width + tolerance_m:             # near wheel past the tape
            level, penalty = "near_past_tape", levels["near_past_tape"]
        elif edge_m <= half_width + tolerance_m:            # near wheel on the tape
            level, penalty = "near_on_tape", levels["near_on_tape"]
        else:
            # clear of the tape: the penalty grows from 0 on the centre line to drift_max at the tape
            free_room = centre_m + edge_m - half_width      # room between the centre line and the near wheel touching the tape
            fraction = 0.0 if free_room <= 0 else min(1.0, max(0.0, centre_m / free_room))
            level = "drift"
            penalty = drift_max * fraction**drift_power

        scored.append(
            {
                "time_ms": time_ms,
                "x_m": x_m,
                "y_m": y_m,
                "centre_m": centre_m,
                "edge_m": edge_m,
                "level": level,
                "penalty": float(penalty),
                "lap": lap,
            }
        )
    return scored


def find_events(scored_rows: list[dict], penalty_config: dict) -> list[dict]:
    """Group tape penalties, closing only after a sustained clear period."""
    settings = penalty_config["events"]
    half_width = _number(penalty_config["car"]["contact_width_metres"], "contact_width_metres") / 2
    exit_margin = _number(settings["exit_margin_metres"], "exit_margin_metres")
    min_clear_ms = _number(settings["min_clear_seconds"], "min_clear_seconds") * 1000
    events = []
    active = None
    clear_start_ms = None

    def close_event():
        """Save the open event, if there is one, and start fresh."""
        nonlocal active, clear_start_ms
        if active is not None:
            events.append(active)
        active = None
        clear_start_ms = None

    for row in scored_rows:
        touching = row["penalty"] is not None and row["penalty"] >= 50   # 50 is the lowest tape level
        if touching:
            if active is None:
                active = {
                    "start_ms": row["time_ms"],
                    "end_ms": row["time_ms"],
                    "worst_level": row["level"],
                    "worst_penalty": row["penalty"],
                    "x_m": row["x_m"],
                    "y_m": row["y_m"],
                    "lap": row["lap"],
                }
            else:
                active["end_ms"] = row["time_ms"]
                if row["penalty"] > active["worst_penalty"]:
                    active["worst_level"] = row["level"]
                    active["worst_penalty"] = row["penalty"]
            clear_start_ms = None
            continue

        # close an event only when the car stays clear of the tape for a while,
        # so a car wobbling on the tape gives one event and not many
        if active is None:
            continue
        clear = (
            row["edge_m"] is not None
            and row["edge_m"] - half_width >= exit_margin
        )
        if not clear:
            clear_start_ms = None
            continue
        if clear_start_ms is None:
            clear_start_ms = row["time_ms"]
        elif row["time_ms"] - clear_start_ms >= min_clear_ms:
            close_event()

    close_event()
    return events


def summarize(scored_rows: list[dict], events: list[dict], *, step_ms: float = 40) -> dict:
    """Calculate the human-readable session summary."""
    measured = [row for row in scored_rows if row["penalty"] is not None]
    on_tape = [row for row in measured if row["penalty"] >= 50]
    worst = max(measured, key=lambda row: row["penalty"], default=None)
    return {
        "rows": len(scored_rows),
        "measured": len(measured),
        "unknown": len(scored_rows) - len(measured),
        "mean_penalty": (
            sum(row["penalty"] for row in measured) / len(measured)
            if measured
            else None
        ),
        "events": len(events),
        "worst_level": worst["level"] if worst else "unknown",
        "time_on_tape_s": len(on_tape) * step_ms / 1000,
    }