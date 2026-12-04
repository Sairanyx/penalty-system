# Track 2

The floor mats, how they lie, and how to build the track again in exactly the same place. If it moves even a few cm, the calibration and `configs/track.yaml` no longer fit.

Machine-readable: `configs/tiles.yaml` (the mats) and `configs/track.yaml` (the tape and centre line).

## Tiles

![Tile map](../../calibration/images/tile_map.png)

- 60 x 60 cm foam mats in 9 rows, A to I.
- Stand at the cam1 / cam2 end: row A is closest, numbers count from your left (the p7 side).
- 49 mats: 47 full, **B5** only its bottom half (60 x 30 cm), **G1** cut diagonally, only its top-left half.
- Rows H and I are one mat shorter, H1 and I1 lie under G2.

The PDF version: `docs/calibration/tile_map.pdf`. Drawn from `configs/tiles.yaml` with `uv run python scripts/track/make_tile_map.py`.

## Position on the floor

- The world origin is the chalk mark **O** (p1 A), in tile **E3**, 3 cm below its top edge.
- From O to the outer edge of the mats: **2.43 m** to the top of row A and **1.67 m** to the right edge of column 1 (measured). The other two edges follow from the 9 rows and 6 columns.
- The second chalk mark **R** lies 3.00 m from O, towards the cam3 / cam4 end.
- All floor marks are in `configs/floor_points.yaml`. Where the calibration boards lay: `docs/calibration/tile_map_boards.pdf`.

## Track on the tiles

![Track on the tiles](../../calibration/images/tile_map_track.png)

- Orange tape along both edges, white centre line, found by `scripts/track/make_track_map.py` from an empty track recording.
- Start line across **C1 and C2** on the right straight (`configs/laps.yaml`). Start the car about 30 cm before it.

## Assembly

1. Find the chalk marks O and R.
2. Lay **E3** so that O lies 3 cm below its top edge, as in the tile map.
3. Lay the rest row by row from the tile map, checking 2.43 m from O to the top of row A and 1.67 m to the right edge of column 1.
4. Check that the orange and white tape lines up across every joint.

To do at the next lab visit: a photo from above, the tape width, and a "start here" mark 30 cm before the start line.

## Checks after assembly

- [ ] O lies in E3, 2.43 m from row A and 1.67 m from column 1
- [ ] No mat moves when pushed by hand
- [ ] Tape clean, no lifted edges
- [ ] If anything moved: record an empty track and run `make_track_map.py` again

## Change log

| Date | Change | Map made again? |
|---|---|---|
| 2026-11-24 | Start line shortened to end at the inner tape | no, only `laps.yaml` |
