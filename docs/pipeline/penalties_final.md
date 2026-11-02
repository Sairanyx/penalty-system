# Penalties to final result

What penalties gives at the end of demo 1 and why.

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

## score.txt

The total for the session.

```
deviation: -0.35
events: -150
total: -150.35
```

- `deviation`: average distance to the centre line times `penalty_per_metre`. Average, because the rows are not evenly spaced in time.
- `events`: the sum of the `penalty` column in `events.csv`.
- `total`: both added up.

This is the one number a driver gets.

## track_events.png

The track map with the car path and every event as a dot. Orange for touch, red for cross.

This lets anyone check the result by eye. If a dot is on a place where the car clearly stayed on the track, something is wrong.
