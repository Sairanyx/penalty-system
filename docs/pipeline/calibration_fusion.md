# Calibration to fusion

What fusion gets from calibration, what it needs to do and why.

Here's just a short pipeline idea, these are directories from the one drive folder. in data/processed/2026-10-13_s01_track2_centre/world are the cvs, the ones you can work with for now. So those csvs are the output from a processed video from calibration to fusion.

```
detections/camN.csv  ->  detections_to_world.py  ->  world/camN.csv + session.yaml  ->  fusion  ->  fused.csv
```

## What you get

The data is on the shared drive, same folder names as here. There are real files already for `2026-10-13_s01_track2_centre`.

```
data/processed/<session>/world/cam1.csv ... cam4.csv   (car positions in metres)
data/raw/<session>/session.yaml                        (flash time per camera)
```

```
frame,time_ms,x_m,y_m,confidence
0,0.0,1.148,0.8214,0.919
1,18.0,1.1478,0.8213,0.919
```

| Column | What |
|---|---|
| `frame` | frame number in that camera's video |
| `time_ms` | time in that camera's video, its own clock |
| `x_m`, `y_m` | car position on the floor in metres, the same frame for all cameras |
| `confidence` | model confidence 0 to 1 |

No row means that camera did not see the car in that frame.

`session.yaml` has the flash time per camera, for example:

```
flash_ms:
  cam1: 11716
  cam2: 12408
  cam3: 12182
  cam4: 12364
```

## Some info

- **The cameras started recording at different times.** The flash is at 11.7 s in cam1 and 12.4 s in cam2. So the same moment has a different `time_ms` in each camera.
- **The cameras skip frames.** Usually a frame every 39 ms, but sometimes a gap up to 1.9 s. So frame numbers can not be used for time, only `time_ms`.
- **The times never line up exactly.** cam1 can have a frame at 2000 ms and cam2 at 2013 ms.
- **The cameras agree well.** After syncing, two cameras put the car 3 to 5 cm apart (median). Part of this is the car moving between the two frames.

## What fusion does

1. **Sync.** `synced_ms = time_ms - flash_ms[camN]` for every row. Now 0 is the flash for all cameras.
2. **Match.** Make a time grid, for example every 40 ms. For each grid time take the closest row of each camera, if it is within 20 ms. Exact matching does not work because the times never line up.
3. **Combine.** One position per grid time, for example the average. If one camera is far from the others, leave it out.
4. **Keep only after the flash.** Rows with `synced_ms < 0` are before the start.

## What you give to the Penalty part

One file: `data/processed/<session>/fused.csv`

```
time_ms,x_m,y_m,cameras
0,1.148,0.821,3
40,1.151,0.823,3
```

| Column | What | Why penalties needs it |
|---|---|---|
| `time_ms` | synced time, 0 is the flash | to say when a penalty happened |
| `x_m`, `y_m` | one combined position in metres | compared with the track map `configs/track.yaml`, same metres |
| `cameras` | how many cameras were combined | a row from only 1 camera is less trustworthy |

Claudia will use ms and if possible would be consistent if you also use ms and not seconds, so all files use the same unit.
