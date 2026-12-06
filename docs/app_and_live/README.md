# App and live map

## What it does

The **app** puts the whole system behind buttons: record a run, process it, look at the results and download them, without typing commands.

The **live map** shows the car's path and penalties while it drives, one map per lap, a few seconds behind the car. When the run ends, the full pipeline runs on the same recording for the exact results.

## How to run it

```bash
uv run python scripts/app/app.py
```

Then open http://127.0.0.1:7860. Stop the app with Ctrl+C in the terminal.

Live also works without the app, in its own window (q to stop):

```bash
uv run python scripts/live/live.py --session <recorded session>     # play a recording at real speed
uv run python scripts/live/live.py --follow <session being recorded>
```

## The app

| Tab | What you do there |
|---|---|
| **Run** | Record a new session (name, notes, Start, Stop) and process it, or process a recorded one, from any step. Old results are kept as `<session>_old_<date>_<time>` unless you tick Overwrite. |
| **Results** | Pick a session. You see the car path, the penalties, the score, the numbered tape touches with their tile and the car drawn to scale, then the same for one lap, and the live maps. Download single files or everything as one zip. Old results are listed under their session. |
| **Live** | Record a new session with the live map, or play a recording as if live. Stop saves the live maps and runs the full pipeline, the map gets smaller and the progress box bigger. |
| **Cameras** | A small view of all 4 cameras, to check them before recording. It uses the cameras' low quality stream, so it is not smooth. |

If a camera's flash is unsure after recording, a window pops up to pick the right frame.

## How live works

1. **Read:** ffmpeg follows the video files while they are being recorded and gives every 2nd frame, made smaller (960 x 540), 15 frames per second per camera.
2. **Flash:** each camera finds the sync flash itself, from the jump in brightness. Time is counted in frames from the flash.
3. **Every frame:** YOLO finds the car, the pixels become metres, the cameras are fused, scored and the laps counted. These are the same functions as the full pipeline.
4. **Draw:** the lap maps are redrawn once a second. A new map starts when the car crosses the start line.

## Output

In `data/processed/<session>/live/`:

| File | What |
|---|---|
| `positions_live.csv` | Every live position: `time_ms, x_m, y_m, cameras, level, penalty, lap` |
| `laps.png` | All laps side by side |
| `all_laps.png` | All laps on one map |
| `laps/lap_N.png` | One picture per lap |

## Live compared with the full pipeline

| | Live | Full pipeline |
|---|---|---|
| Frames | every 2nd, made smaller | every frame, full size |
| Flash | found automatically | checked, with a window when unsure |
| Time | frames since the flash | the real time of every frame |
| Results | a few seconds behind the car | about 30 s after a 1 min run |

On a lab test both found the same laps, and the mean penalty was 15.7 live against 15.9 in the full pipeline.

## Limitations

- The live results are a preview. The full pipeline gives the exact ones.
- Start the car about 30 cm before the start line, otherwise lap 0 is a whole loop.
- The Cameras tab is for checking the view, not for watching. For full quality, use `scripts/capture/playback.py` on a recording.
