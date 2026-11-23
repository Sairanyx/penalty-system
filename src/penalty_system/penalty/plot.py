"""Plot the scored trajectory and penalty events on the track map."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize

from penalty_system import style


PENALTY_CMAP = LinearSegmentedColormap.from_list(
    "penalty",
    ((0.0, "#2ca25f"), (0.4, "#fdae61"), (0.5, "#d7191c"), (1.0, "#7f0000")),
)


def _track_lines(track: dict) -> list[tuple[list, str]]:
    lines: list[tuple[list, str]] = []
    for boundary_name in ("outer_boundary", "inner_boundary"):
        boundary = track.get(boundary_name) or {}
        for key in ("outside_edge", "track_edge", "infield_edge"):
            points = boundary.get(key)
            if points:
                lines.append((points, style.TAPE_ORANGE))
    centre = track.get("centre_line") or []
    if centre:
        lines.append((centre, style.GREY))
    return lines


def plot_penalties(
    track: dict,
    scored_rows: list[dict],
    events: list[dict],
    output_path,
    session: str,
) -> None:
    """Save a track map with positions coloured by penalty and event starts."""
    style.use_tape_font()
    figure, axis = plt.subplots(figsize=(7, 9))
    for points, color in _track_lines(track):
        xs = [point[0] for point in points] + [points[0][0]]
        ys = [point[1] for point in points] + [points[0][1]]
        axis.plot(xs, ys, color=color, linewidth=1.5)

    measured = [row for row in scored_rows if row["penalty"] is not None]
    positions = axis.scatter(
        [row["x_m"] for row in measured],
        [row["y_m"] for row in measured],
        c=[row["penalty"] for row in measured],
        cmap=PENALTY_CMAP,
        norm=Normalize(vmin=0, vmax=100),
        s=12,
        linewidths=0,
    )
    figure.colorbar(positions, ax=axis, label="penalty")

    event_starts = [event for event in events if event["x_m"] is not None]
    if event_starts:
        axis.scatter(
            [event["x_m"] for event in event_starts],
            [event["y_m"] for event in event_starts],
            marker="*",
            s=70,
            facecolors="white",
            edgecolors="black",
            linewidths=0.7,
            label="event start",
        )
        axis.legend(loc="best")

    axis.set_aspect("equal")
    axis.set_title(f"Penalty scores on track, {session}")
    figure.savefig(output_path, dpi=110, bbox_inches="tight")
    plt.close(figure)