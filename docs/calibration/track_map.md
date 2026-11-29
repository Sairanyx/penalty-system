# Track map (step H)

The white centre line and both edges of the inner and outer orange tape, in metres. Needs the camera positions (step F).

```bash
uv run python scripts/track/make_track_map.py --session <empty track session>
```

Every camera picture is turned into a top view in metres, colour masks find the orange and white tape, the 4 cameras are merged and the lines smoothed.

Output: `configs/track.yaml` and the check picture below.

![Track map check](images/track_map_check.png)

![Top view from the calibrated cameras](images/top_view_calibrated.png)

The tape comes out 8.5 to 9 cm wide, like the real tape.

Redo when the track is rebuilt or moved. The cameras do not need calibrating again for that.

## Floor tiles

The mats under the track are named A1 to I5. Their layout is in `configs/tiles.yaml`, and `tile_at(x, y)` in `src/penalty_system/tiles.py` gives the tile of a position. The tile map pages are drawn from the same file:

```bash
uv run python scripts/track/make_tile_map.py
```

Output: `docs/calibration/tile_map.pdf`, `tile_map_boards.pdf` and `tile_map_track.pdf`.
