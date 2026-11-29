"""Plot the scored trajectory and penalty events on the track map."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize

from penalty_system import style
from penalty_system.tiles import draw_tiles


PENALTY_CMAP = LinearSegmentedColormap.from_list(
    "penalty",
    ((0.0, "#2ca25f"), (0.4, "#fdae61"), (0.5, "#d7191c"), (1.0, "#7f0000")),
)


def _track_lines(track: dict) -> list[tuple[list, str]]:
    """The tape edges in orange and the centre line in grey, as (points, colour)."""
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
    start_line: list[list[float]] | None = None,
) -> None:
    """Save a track map with positions coloured by penalty and event starts."""
    style.use_tape_font()
    figure, axis = plt.subplots(figsize=(7, 9))
    draw_tiles(axis)                       # the floor tiles, light grey in the background
    for points, color in _track_lines(track):
        xs = [point[0] for point in points] + [points[0][0]]
        ys = [point[1] for point in points] + [points[0][1]]
        axis.plot(xs, ys, color=color, linewidth=1.5)
    if start_line:
        axis.plot(
            [start_line[0][0], start_line[1][0]],
            [start_line[0][1], start_line[1][1]],
            color=style.DARK,
            linewidth=3,
            zorder=5,
        )

    measured = [row for row in scored_rows if row["penalty"] is not None]
    positions = axis.scatter(
        [row["x_m"] for row in measured],
        [row["y_m"] for row in measured],
        c=[row["penalty"] for row in measured],
        cmap=PENALTY_CMAP,
        norm=Normalize(vmin=0, vmax=100),
        s=7,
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
    axis.set_title(f"Penalties\n{session}")             # session: which part and the session, like "Lap 1, <session>"
    figure.savefig(output_path, dpi=110, bbox_inches="tight")
    plt.close(figure)


def plot_lap_penalties(
    track: dict,
    laps: list[int],
    lap_rows: dict[int, list[dict]],
    lap_events: dict[int, list[dict]],
    lap_summaries: dict[int, dict],
    start_line: list[list[float]],
    output_path,
    session: str = "",
) -> None:
    """Save a side-by-side track map for every lap in a session."""
    style.use_tape_font()
    columns = 3
    rows = max(1, (len(laps) + columns - 1) // columns)
    figure, axes = plt.subplots(rows, columns, figsize=(12, 4 * rows), squeeze=False,
                                sharex=True, sharey=True)          # every lap map the same scale

    for index, lap in enumerate(laps):
        axis = axes[index // columns][index % columns]
        draw_tiles(axis)
        for points, color in _track_lines(track):
            xs = [point[0] for point in points] + [points[0][0]]
            ys = [point[1] for point in points] + [points[0][1]]
            axis.plot(xs, ys, color=color, linewidth=1)
        axis.plot(
            [start_line[0][0], start_line[1][0]],
            [start_line[0][1], start_line[1][1]],
            color=style.DARK,
            linewidth=3,
            zorder=5,
        )

        measured = [row for row in lap_rows[lap] if row["penalty"] is not None]
        if measured:
            axis.scatter(
                [row["x_m"] for row in measured],
                [row["y_m"] for row in measured],
                c=[row["penalty"] for row in measured],
                cmap=PENALTY_CMAP,
                norm=Normalize(vmin=0, vmax=100),
                s=6,
                linewidths=0,
            )

        starts = [event for event in lap_events[lap] if event["x_m"] is not None]
        if starts:
            axis.scatter(
                [event["x_m"] for event in starts],
                [event["y_m"] for event in starts],
                marker="*",
                s=55,
                facecolors="white",
                edgecolors="black",
                linewidths=0.6,
            )

        mean_penalty = lap_summaries[lap]["mean_penalty"]
        mean_text = "n/a" if mean_penalty is None else f"{mean_penalty:.1f}"
        if lap == 0:
            suffix = " (before start)"
        elif lap == max(laps):
            suffix = " (not finished)"
        else:
            suffix = ""
        axis.set_title(f"Lap {lap}{suffix}, mean {mean_text}")
        axis.set_aspect("equal")
        axis.tick_params(labelbottom=True, labelleft=True)    # numbers on every map, also with the shared scale

    for index in range(len(laps), rows * columns):
        axes[index // columns][index % columns].axis("off")

    figure.suptitle(f"Penalties\nAll laps, {session}", fontsize=16, fontweight="bold",
                    color=style.DARK, y=0.96, va="bottom")       # above the lap titles, not on them
    figure.savefig(output_path, dpi=110, bbox_inches="tight")
    plt.close(figure)
