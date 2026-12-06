# Penalties

## What it does

The penalty stage converts each measured row in `fused.csv` into a 0–100 reward penalty. It also groups tape contacts into events and produces results for the complete session and for every lap.

## How to run it

```powershell
uv sync
uv run python -m unittest discover -s tests
uv run python scripts/penalties/score_session.py --session 2026-10-13_s03_track2_touch
```

The session folder must contain `fused.csv` and be under `data/processed/` or the `DATA_DIR` configured in `.env`.

## Input and output

Inputs:

- `fused.csv`: car positions in metres, timestamp, measured/unknown status, and lap number.
- `configs/track.yaml`: centre line and outer/inner tape boundaries.
- `configs/penalties.yaml`: drift, level, event, and car-width settings.
- `configs/laps.yaml`: start-line points.

Whole-run outputs in `data/processed/<session>/penalties/`:

- `penalty.csv`: `time_ms,x_m,y_m,centre_m,edge_m,level,penalty,lap`.
- `events.csv`: `event,start_ms,end_ms,worst_level,worst_penalty,x_m,y_m,lap,tile`. `event` is the number in the white circle on the pictures. `tile` is the floor tile where the touch started, like `G2` (see `docs/calibration/tile_map.pdf`).
- `score.txt`: session totals and a one-line summary for every lap.
- `track_events.png`: whole-run map coloured by penalty.
- `track_events_laps.png`: side-by-side lap maps.
- `track_cars.png`: the car drawn to scale every 60 cm, in the direction of travel, coloured by penalty.

Per-lap outputs in `data/processed/<session>/laps/lapN/`:

- `penalty.csv`: rows for lap `N` with the same columns as the whole-run file.
- `score.txt`: score values for that lap only.
- `track_events.png`: one large map for lap `N` only.
- `track_cars.png`: the car drawn to scale for lap `N` only.

Lap 0 is before the start line. The last lap is marked `(not finished)` because it may end before the car completes the next crossing.

## How it works

For each measured row, the scorer finds the shortest distance to the centre line and the signed distances to both tape boundaries. It keeps the boundary closest to the car. The car is assumed to have two wheels 0.09 m left and right of its centre.

| Level | Condition | Penalty |
|---|---|---:|
| `drift` | Car is clear of tape | 0–40 |
| `near_on_tape` | Near wheel reaches the track edge | 50 |
| `near_past_tape` | Near wheel passes the far edge | 65 |
| `far_on_tape` | Far wheel reaches the track edge | 75 |
| `off_track` | Far wheel passes the far edge | 100 |

Drift uses:

$$f = \frac{centre\_m}{centre\_m + edge\_m - 0.09}$$

$$penalty = drift\_max \times f^{drift\_power}$$

Unknown rows keep their timestamp and lap but have blank position, level `unknown`, and blank penalty. They are not counted as perfect positions or tape contacts.

Rows at 50 or more are grouped into events. Events ending only after the car remains clear of the tape for the configured time, so repeated wobble does not create a separate event on every row. Event counts belong to the lap where the event starts.

## Limitations

The scorer assumes the car width is perpendicular to the current track direction and does not use heading. It also uses a lap value copied from fusion. A lap file can be missing a lap column from older data; in that case it is treated as lap 0.
