# Fusion to penalties

What fusion gives to penalties, what penalties does with it and why.

- **Fusion (Shahana):** the `fused.csv` part below is what your script must write.
- **Penalties (Hetvi):** this is your input. Read `penalties_final.md` next for what you give at the end.

```
fused.csv + configs/track.yaml + configs/penalties.yaml  ->  penalties  ->  deviation.csv + events.csv + score.txt + track_events.png
```

## Where to find the data

Use the centre session `2026-10-13_s01_track2_centre`, 5 laps driven on the white line. It is on OneDrive, from the link I emailed last week.

Download these two files and keep the same folders:

```
data/processed/2026-10-13_s01_track2_centre/fused.csv          your input, the car track
data/processed/2026-10-13_s01_track2_centre/fused_check.png    fused.csv drawn on the track map
```

Put them in `data/` in the repo, or put the path of the folder that holds `data/` in your `.env` as `DATA_DIR`. Your script then finds them through `config`.

Open `fused_check.png` first. It shows the 5 laps on the white line, so you know what your input looks like. The colour is `spread_m`. You can draw it again with `uv run python scripts/fusion/plot_fused.py --session 2026-10-13_s01_track2_centre`.

`configs/track.yaml` and `configs/penalties.yaml` are in the repo, no need to download them.

## What penalties gets

**1. The car track from fusion:** `data/processed/<session>/fused.csv`, written by `scripts/fusion/fuse_session.py`

```
time_ms,x_m,y_m,confidence,cameras,spread_m,status
0,1.1456,0.8217,0.9153,4,0.0547,measured
40,1.1456,0.8217,0.9155,4,0.0547,measured
80,1.1456,0.8217,0.9155,4,0.0547,measured
```

These are the first rows of the file. The car is still standing at the start, so the numbers do not change yet. A row no camera saw would look like `80,,,,0,,unknown`. This session has none, but your script should still skip them.

One row every 40 ms, from the flash to the end of the recording.

| Column | What | Why penalties needs it |
|---|---|---|
| `time_ms` | time since the flash, the same for all cameras | to say when a penalty happened |
| `x_m`, `y_m` | centre of the car on the floor in metres, empty when unknown | compared with `configs/track.yaml`, same metres |
| `confidence` | average YOLO confidence of the cameras, 0 to 1 | a low value can mean a wrong detection |
| `cameras` | how many cameras saw it | 1 camera is less trustworthy |
| `spread_m` | largest distance between the cameras used | shows how much the cameras agreed |
| `status` | `measured` or `unknown` | tells penalties which rows to use |

The names follow the rest of the pipeline: `time_ms` is always ms, `_m` means metres, `confidence` is always how sure YOLO was.

**Skip every `unknown` row.** No camera saw the car then. Do not count it as a touch and do not reuse the last position.

**2. The track map:** `configs/track.yaml`, in the same metres as `fused.csv`. Each line is a list of `[x, y]` points that goes all the way round.

| Key | What |
|---|---|
| `centre_line` | the white line |
| `outer_boundary.track_edge` | inner side of the outer orange tape, the side the car drives on |
| `inner_boundary.track_edge` | outer side of the inner orange tape, the side the car drives on |

`outside_edge` and `infield_edge` are the other side of the tape. We don't need them for demo 1.

The picture `docs/calibration/images/track_map_check.png` shows all lines on the track.

**3. The rules:** `configs/penalties.yaml`, penalty values and the car size. The values are placeholders, change them freely.

## What penalties does

For every row of `fused.csv`:

1. **Distance to the centre line.** The shortest distance from the car point to the `centre_line`. This is for the graded penalty.
2. **Touch or cross.** We only know the car centre, not which way it points. So treat the car as `contact_width_metres / 2` = 0.09 m on each side.
   - Car edge reaches a `track_edge`: **touch**, distance to the edge is less than 0.09 m.
   - Car centre is past the `track_edge` by more than 0.09 m: **cross**, the whole car is out.
3. **One event, not many.** A car touching for 1 second is about 25 rows. Rows touching one after another are one event.

## Why like this

- Same metres everywhere, so no conversion is needed. A point and a line can be compared directly.
- Times are from the flash, so an event time like 12400 ms can be found again in every video.
- Counting per event and not per row is fair. A 2 second touch is one mistake, not 50.

## Tip

Tip: First draw the track lines from `track.yaml` and the car positions from `fused.csv` in one plot (matplotlib). The car dots should follow the track. If they do not, the problem is in an earlier step, so tell us before you start on penalties.
