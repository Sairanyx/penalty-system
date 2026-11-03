# Penalties to final result

What penalties does with `fused.csv`, how, and which files it makes.

- **Penalties:** read `fusion_penalties.md` first. It explains `fused.csv`, your input, and where to find it. This doc is your task.

```
fused.csv + configs/track.yaml + configs/penalties.yaml  ->  penalties  ->  penalty.csv + events.csv + score.txt + track_events.png
```

## Where to find everything

| What | Where |
|---|---|
| The car track, driven on the white line | `data/processed/2026-10-13_s01_track2_centre/fused.csv` on OneDrive, see `fusion_penalties.md` |
| The car track, touching and crossing the tape | `data/processed/2026-10-13_s03_track2_touch/fused.csv` on OneDrive |
| Both tracks drawn on the map | `fused_check.png` in each of the two session folders on OneDrive |
| The track map | `configs/track.yaml` in the repo |
| Picture of the track map | `docs/calibration/images/track_map_check.png` in the repo |
| The penalty values and the car size | `configs/penalties.yaml` in the repo |
| Your branch | `feat/penalties` |
| Your reusable code | `src/penalty_system/penalty/` |
| Your script | `scripts/penalties/score_session.py` |
| Your output | `data/processed/<session>/penalties/` |

Run it like the other scripts:

```
uv run python scripts/penalties/score_session.py --session 2026-10-13_s01_track2_centre
```

Look at `scripts/fusion/detections_to_world.py` for the style: short functions, `argparse` for `--session`, folders from `config`, files read with `csv.DictReader`.

## The track map

`configs/track.yaml` is in the same metres as `fused.csv`. Load it with `config.load_config("track")`. Each line is a list of `[x, y]` points that goes all the way round.

| Key | What |
|---|---|
| `centre_line` | the white line |
| `outer_boundary.track_edge` | the outer orange tape, the edge on the track side |
| `outer_boundary.outside_edge` | the outer orange tape, the far edge |
| `inner_boundary.track_edge` | the inner orange tape, the edge on the track side |
| `inner_boundary.infield_edge` | the inner orange tape, the far edge |

## The idea

The penalty is the reward signal for training the autonomous car from recorded runs. So every row of `fused.csv`, one every 40 ms, gets its own penalty from 0 to 100. Higher is worse. The car learns at every moment how far it is from driving well, and touching the tape for 2 seconds costs more than for 0.2 seconds.

| Where the car is | Level | Penalty |
|---|---|---|
| on the white line | `drift` | 0 |
| drifting, no wheel on the tape yet | `drift` | 0 to 40, grows faster near the tape |
| the wheel nearest the tape is on the tape | `near_on_tape` | 50 |
| that wheel is past the far edge of the tape | `near_past_tape` | 65 |
| the other wheel is on the tape too | `far_on_tape` | 75 |
| both wheels past the tape, the whole car is off | `off_track` | 100 |

The numbers come from `configs/penalties.yaml` (`drift` and `levels`), so the team can change them without touching your code.

## The numbers you work with

Measured from `track.yaml`:

- White line to the tape's track edge: about 0.37 m (0.31 to 0.46 m, it changes along the track)
- Tape width: about 0.085 to 0.09 m
- Car: wheels 0.18 m apart (`car.contact_width_metres` in `penalties.yaml`), so each wheel is `h = 0.09` m from the centre

We only know the car centre, not which way the car points. So the wheels are taken as 0.09 m left and right of the centre, across the track. On straights this is right. In turns a front corner can touch a bit earlier than we see. Finding the direction from the path comes later.

## What to do

For every `measured` row of `fused.csv`:

### Step 1. Three distances

- `centre_m`: shortest distance from the car centre to `centre_line`.
- `edge_m`: distance from the car centre to the nearest `track_edge`, positive on the track side, negative past it. Do this for both tapes (outer and inner) and keep the one with the smaller value.
- `far_m`: the same for that tape's far edge (`outside_edge` for the outer tape, `infield_edge` for the inner tape).

The shortest distance from a point to a line made of points is the smallest distance to any of its short pieces. For the sign, check if the point is inside the line's shape with `matplotlib.path.Path(points).contains_point((x, y))`. For the outer tape the track side is inside the shape. For the inner tape the track side is outside it.

### Step 2. The level

```
 white line                       tape
     |                        |▓▓▓▓▓▓▓▓▓|
     0  ---- drift 0 to 40 ---|  50  65 |  75  100
                         track edge   far edge
```

With `h = 0.09`, check from the worst down and take the first that fits:

| Level | When | Penalty |
|---|---|---|
| `off_track` | `far_m <= -h`, the far wheel is past the far edge | 100 |
| `far_on_tape` | `edge_m <= -h`, the far wheel reaches the tape | 75 |
| `near_past_tape` | `far_m <= h`, the near wheel is past the far edge | 65 |
| `near_on_tape` | `edge_m <= h`, the near wheel reaches the tape | 50 |
| `drift` | none of the above | 0 to 40, see step 3 |

Each step is about 9 cm, because a wheel is 9 cm from the centre and the tape is about 9 cm wide.

### Step 3. The drift penalty, 0 to 40

How much of the free room the car uses:

```
f = centre_m / (centre_m + edge_m - h)
penalty = 40 * f ** 2
```

- On the white line `f = 0`. When the near wheel reaches the tape `f = 1`.
- It uses the real room at that spot, so it works where the track is wider or narrower.
- Squared, so a small drift costs little and it grows fast near the tape: `f = 0.5` gives 10, `f = 0.75` gives 22.5.

Example: the car centre is 0.15 m from the white line and `edge_m` is 0.15 m, so the near wheel still has 0.06 m to the tape. Then `f = 0.15 / (0.15 + 0.15 - 0.09) = 0.71` and the penalty is 20.4.

### Step 4. Unknown rows

For `unknown` rows write the row with an empty penalty, not 0. A 0 would tell the learning car "perfect" when we simply do not know.

### Step 5. Events

Rows with a level of 50 or more one after another are one event. An event ends only when the car is `exit_margin_metres` (0.02 m) back from the tape for `min_clear_seconds` (0.5 s), so a car wobbling on the tape is one event. Events are for people and for the map. They do not change the penalty per row.

## The files you make

All in `data/processed/<session>/penalties/`. Put them on OneDrive in the same folder when they are done.

### penalty.csv

The main output, the reward stream. One row for every row of `fused.csv`, with the same `time_ms`.

```
time_ms,x_m,y_m,centre_m,edge_m,level,penalty
2000,1.151,0.823,0.150,0.150,drift,20.4
2040,1.155,0.900,0.270,0.070,near_on_tape,50
2080,,,,,unknown,
```

| Column | What | Why |
|---|---|---|
| `time_ms` | same time as in `fused.csv`, 0 is the flash | to line it up with the run and the videos |
| `x_m`, `y_m` | car centre, copied from `fused.csv` | to draw the path coloured by penalty |
| `centre_m` | distance from the car centre to the white line | the raw measure behind the drift penalty |
| `edge_m` | distance to the nearest tape's track edge, negative past it | the raw measure behind the levels |
| `level` | one of the levels above, or `unknown` | easy to read and to count |
| `penalty` | 0 to 100, empty when unknown | the reward, higher is worse |

Keep the `unknown` rows, so the file has the same timeline as `fused.csv`.

### events.csv

For people, not for training. One row for each event from step 5.

```
start_ms,end_ms,worst_level,worst_penalty,x_m,y_m
12400,13100,near_on_tape,50,1.05,-0.62
30200,31800,off_track,100,-0.80,0.40
```

| Column | What | Why |
|---|---|---|
| `start_ms`, `end_ms` | when it started and ended, 0 is the flash | to find the moment in the videos |
| `worst_level`, `worst_penalty` | the worst level during the event | to see how bad it got |
| `x_m`, `y_m` | where it started | to draw it on the map |

### score.txt

A short summary to compare runs and drivers. Not used for training.

```
rows: 1707 (1707 measured, 0 unknown)
mean_penalty: 6.4
events: 3
worst_level: off_track
time_on_tape_s: 2.4
```

- `mean_penalty`: average of the `penalty` column over the measured rows. Average and not sum, so a longer run is not worse just because it is longer.
- `time_on_tape_s`: the number of measured rows with a level of 50 or more, times 0.04 s.

### track_events.png


This is you can skip for now I think might be hard we can help you with this.
The track map with the car path. Each dot is coloured by its penalty: green near 0, orange up to 40, red from 50. Every event start gets a marker. `scripts/fusion/plot_fused_example_working.py` shows how to draw the track lines and the dots.

## How to start

1. Open `fused_check.png` and `track_map_check.png`, so you know what the input and the track look like.
2. Do steps 1 to 3 on a short made-up path first, in the same columns as `fused.csv`. For example a car that drives straight, drifts to the tape, touches it and comes back. You know what every row should give, so you can check your numbers.
3. Then run it on the centre session. It should give almost only `drift`.
4. Then run it on the touch session. It should give every level, from `near_on_tape` up to `off_track`.

## How to check it

- The centre session was driven on the white line, so most rows should be a low `drift` and `track_events.png` should be mostly green.
- The touch session goes onto both tapes and sometimes past them. Look at its `fused_check.png`: wherever the dots are on or past the orange lines, your `level` should be 50 or more, and `track_events.png` should be red there. On the right side the car goes past the outer tape, and in the middle it goes fully into the infield, so you should also see `off_track` there.
- If the path is red where the car clearly stayed in the middle, something is wrong in the distances or the signs.
