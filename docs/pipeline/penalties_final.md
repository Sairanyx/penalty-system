# Penalties to final result

What penalties gives at the end of demo 1 and why.

- **Penalties (Hetvi):** read `fusion_penalties.md` first for your input. This doc is what you give.

All files go in `data/processed/<session>/penalties/`.

## events.csv

One row per touch or cross.

```
start_ms,end_ms,type,x_m,y_m,penalty
12400,13100,touch,1.05,-0.62,-50
30200,31800,cross,-0.80,0.40,-100
```

| Column | What | Why |
|---|---|---|
| `start_ms`, `end_ms` | when it started and ended, 0 is the flash | to find the moment again in the videos |
| `type` | `touch` or `cross` | they have a different penalty |
| `x_m`, `y_m` | where on the track it started | to draw it on the map |
| `penalty` | from `configs/penalties.yaml` | to add up the score |

## deviation.csv

The graded penalty for every moment, the "graded penalty stream" from the team plan. One row per `measured` row of `fused.csv`, so one every 40 ms. `unknown` rows are left out.

```
time_ms,x_m,y_m,distance_m,penalty
0,1.148,0.821,0.012,-0.12
40,1.151,0.823,0.015,-0.15
```

| Column | What | Why |
|---|---|---|
| `time_ms` | same time as in `fused.csv`, 0 is the flash | to match it with the fused row and the videos |
| `x_m`, `y_m` | car position, copied from `fused.csv` | to draw the path coloured by distance |
| `distance_m` | shortest distance from the car centre to `centre_line` | the raw measure, before any rule |
| `penalty` | `distance_m` times `penalty_per_metre` from `configs/penalties.yaml` | the graded penalty for that moment |

This shows where the driver was off centre, not only how much in total.

## score.txt

The total for the session.

```
deviation: -0.35
events: -150
total: -150.35
```

- `deviation`: the average of the `penalty` column in `deviation.csv`. Average and not sum, so a run with more measured rows does not get more penalty.
- `events`: the sum of the `penalty` column in `events.csv`.
- `total`: both added up.

This is the one number a driver gets.

## track_events.png

The track map with the car path and every event as a dot. Orange for touch, red for cross.

This lets anyone check the result by eye. If a dot is on a place where the car clearly stayed on the track, something is wrong.
