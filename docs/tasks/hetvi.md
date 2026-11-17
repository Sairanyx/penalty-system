# Penalties per lap

A session now gives one score and one `track_events.png` for the whole run. Add a score and a picture for every lap, plus one picture with all laps side by side. The whole run files stay as they are.

## The pictures

```
track_events.png           track_events_laps.png
┌───────────┐              ┌─────┬─────┬─────┐
│ all laps  │              │lap 1│lap 2│lap 3│
│ on top of │              ├─────┼─────┼─────┤
│ each other│              │lap 4│lap 5│     │
└───────────┘              └─────┴─────┴─────┘
```

- `penalties/track_events.png`: one big map, the whole run, as now.
- `laps/lapN/track_events.png`: one big map, one lap alone.
- `penalties/track_events_laps.png`: small maps side by side, one per lap.

## Folders, the same as the fusion task

```
data/processed/<session>/
  penalties/penalty.csv, events.csv, score.txt, track_events.png   the whole run, as now
  penalties/track_events_laps.png     NEW: all laps side by side
  laps/
    lap1/fused.csv, fused_check.png   fusion task
    lap1/penalty.csv                  NEW
    lap1/score.txt                    NEW
    lap1/track_events.png             NEW
```

## Steps

1. Copy the `lap` column from `fused.csv` into every row of `penalty.csv`, same rows, same order. No `lap` column in `fused.csv`: use 0.
2. Group the rows by `lap`. For each lap write `laps/lapN/penalty.csv` (same columns), `laps/lapN/score.txt` and `laps/lapN/track_events.png` (only that lap, lap number in the title).
3. Per lap score: the same numbers as the session `score.txt`. An event counts in the lap where it starts.
4. Add a table to the session `score.txt`, one line per lap:

   ```
   lap  mean_penalty  events  worst_level   time_on_tape_s
   1    12.3          2       near_on_tape  1.4
   2    18.0          3       off_track     2.2
   ```

5. Make `penalties/track_events_laps.png` with matplotlib `subplots`, one small map per lap, title with lap and mean penalty, same colours as now.
6. Draw the start line from `configs/laps.yaml` on every picture, as a thick black line.
7. Lap 0 is before the start, the last lap is usually not finished. Write them, mark them `(before start)` and `(not finished)`.

You can start right away, `fused.csv` already has the `lap` column.

## Tests

In `tests/test_penalty.py`, small made-up data:

- a `fused.csv` with laps 0, 1, 2 gives a `penalty.csv` with the same `lap` values
- the mean penalty of a made-up lap is right
- a whole run on a tiny session makes the session files and the `laps/lapN/` files. Extend `test_session_script_writes_all_outputs_for_synthetic_input` with a `lap` column.

## Try it

On `2026-10-13_s03_track2_touch`, 5 laps: run `score_session.py`. The lap scores should roughly add up to the session score.

## Docs

Fill in `docs/penalties/README.md`: levels, drift, events, per lap, outputs and columns.

## Done when

- `penalty.csv` has a `lap` column
- `laps/lapN/` has `penalty.csv`, `score.txt`, `track_events.png` for every lap
- per lap table in the session `score.txt`
- `track_events_laps.png`
- tests pass
- README filled in
