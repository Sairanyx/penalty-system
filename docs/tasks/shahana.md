# Fusion per lap

A session now gives one `fused.csv` and one `fused_check.png` for the whole run. Add the same for every lap, plus one picture with all laps side by side. The whole run files stay as they are.

## The pictures

```
fused_check.png            fused_laps.png
┌───────────┐              ┌─────┬─────┬─────┐
│ all laps  │              │lap 1│lap 2│lap 3│
│ on top of │              ├─────┼─────┼─────┤
│ each other│              │lap 4│lap 5│     │
└───────────┘              └─────┴─────┴─────┘
```

- `fused_check.png`: one big map, the whole run, as now.
- `laps/lapN/fused_check.png`: one big map, one lap alone.
- `fused_laps.png`: small maps side by side, one per lap.

## Folders, the same as the penalties task

```
data/processed/<session>/
  fused.csv, fused_check.png          the whole run, as now
  fused_laps.png                      NEW: all laps side by side
  laps/
    lap1/fused.csv                    NEW
    lap1/fused_check.png              NEW
    lap1/penalty.csv, score.txt, track_events.png   penalties task
```

## Steps

1. The `lap` column in `fused.csv` is 0 before the first crossing of the start line, then 1, 2, 3. Made by `add_laps()` in `scripts/fusion/fuse_session.py` with the line in `configs/laps.yaml`.
2. After `fused.csv` is written, group the rows by `lap` and write each to `laps/lapN/fused.csv`, same columns.
3. In `scripts/fusion/plot_fused.py`, draw each lap like now and save it as `laps/lapN/fused_check.png`, lap number in the title.
4. Draw the start line from `configs/laps.yaml` on every picture, as a thick black line.
5. Make `fused_laps.png` with matplotlib `subplots`, one small map per lap.
6. Lap 0 is before the start, the last lap is usually not finished. Write them, mark them `(before start)` and `(not finished)` in titles and printouts.

## Tests

In `tests/test_fusion.py`, small made-up rows, no real data. Import with `from scripts.fusion.fuse_session import add_laps, snap_to_grid`.

- forwards over the line 3 times: laps 0, 1, 2, 3
- forwards then backwards: laps 0, 1, 0
- back and forth on the line: no extra laps
- unknown rows keep the current lap
- 40 ms grid: 38, 41, 79 ms land on 40, 40, 80, the closest wins

## Try it

On `2026-10-13_s03_track2_touch`, 5 laps: run `fuse_session.py` and `plot_fused.py`. Every lap must be one loop of the track.

## Docs

Fill in `docs/fusion/README.md`: the 40 ms grid, the vote, unknown rows, laps, outputs and columns.

## Done when

- `laps/lapN/fused.csv` and `fused_check.png` for every lap
- `fused_laps.png`
- start line on every picture
- tests pass
- README filled in
