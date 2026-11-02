# Fusion to penalties

What penalties gets from fusion, what it needs to do and why.

```
fused.csv + configs/track.yaml + configs/penalties.yaml  ->  penalties  ->  events.csv + score.txt + track_events.png
```

## What you get

The data is on the shared drive, same folder names as here.

**1. The car track from fusion:** `data/processed/<session>/fused.csv`

```
time_ms,x_m,y_m,cameras
0,1.148,0.821,3
40,1.151,0.823,3
```

| Column | What |
|---|---|
| `time_ms` | time since the flash, the same for all cameras |
| `x_m`, `y_m` | centre of the car on the floor in metres |
| `cameras` | how many cameras saw it, 1 is less trustworthy |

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
- Counting per event and not per row is fair, because a row is not a fixed time step.

## Tip

Tip: First draw the track lines from `track.yaml` and the car positions from `fused.csv` in one plot (matplotlib). The car dots should follow the track. If they do not, the problem is in an earlier step, so tell us before you start on penalties.
