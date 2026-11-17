# Capture guide

Record all 4 cameras, sync them on the room lights, extract frames for annotation.
Camera setup and settings: [camera_settings.md](camera_settings.md).

## Pipeline

```
record.py      -> data/raw/<session>/cam1..4.mp4 + session.yaml
find_flash.py  -> writes the lights moment per camera into session.yaml
playback.py    -> check by eye that all 4 are in sync
vid_to_photos.py -> data/processed/<session>/cam1..4/*.jpg + frames_index.csv
```

Raw videos are never edited. Everything else can be made again from them.

## Setup (once per laptop)

1. `uv sync`
2. Copy `.env.example` to `.env` and fill in:
   - `CAMERA_PASSWORD` (ask Eduard)
   - `DATA_DIR` if data goes to an external drive, e.g. `/run/media/<user>/<drive>`
3. Plug in the USB Ethernet adapter, check the cameras:

```bash
for i in 101 102 103 104
do
  ping -c 1 -W 1 192.168.1.$i >/dev/null && echo "$i OK" || echo "$i NO"
done
```

## Record a session

```bash
uv run python scripts/capture/record.py --name track2_centre --notes "5 laps centred on the white line"
```

- Wait for `RECORDING 4 cameras`
- Wait 3 s, lights **off**, wait 3 s, lights **on**
- Drive, then press **Enter** in the terminal (or use `--duration 180` to stop by itself)
- Wait for `Saved to ...` before unplugging anything

Folder name: `<date>_s<NN>_<name>`, e.g. `2026-10-13_s01_track2_centre`.

## Find the lights

```bash
uv run python scripts/capture/find_flash.py --session 2026-10-13_s01_track2_centre
```

- Takes 1 to 2 minutes and prints nothing while working. Red `h264` lines are harmless.
- Good: one frame number per camera, no `UNSURE`.
- `UNSURE`: do not continue, ask in the team chat.

## Check by eye (optional)

```bash
uv run python scripts/capture/playback.py --session 2026-10-13_s01_track2_centre
```

Starts at the lights moment (t = 0). Keys: `a`/`d` = 1 frame, `s`/`w` = 10 frames, space = play, `x` = quit.
At t = 0 the lights come on in all 4 views on the same step.

## Extract frames

```bash
uv run python scripts/data_preparation/vid_to_photos.py --session 2026-10-13_s01_track2_centre
```

- Starts 2 s after the lights, 10 frames per second per camera, JPG quality 95 (set in `configs/capture.yaml`)
- Options: `--fps 5`, `--format png`, `--overwrite`, `--no-align`
- Output: `cam1..4/` images, `frames_index.csv`, a copy of `session.yaml`, `extraction.yaml`

Check that the cameras are aligned. The 4th column should be about 2000 for all 4:

```bash
for c in cam1 cam2 cam3 cam4
do
  grep -m1 "^$c," <data folder>/processed/2026-10-13_s01_track2_centre/frames_index.csv
done
```

`<data folder>` is `DATA_DIR/data` from `.env`, or `data` in the repo if `DATA_DIR` is empty.

## Rules

- Never edit `data/raw`. Derived data goes to `data/processed`.
- Keep sessions short (a few minutes).
- Problems while recording: check `camN_ffmpeg.log` in the session folder.
- Test without cameras: `record.py --dry-run` prints the ffmpeg commands.
- Back up raw sessions (external drive and OneDrive).

## Known issues

- `view_frames.py` and `find_flash.py --set` jump to frames, which is not frame-exact in these files. Do not rely on them yet.
- Some recordings drop a few frames (cam3 most). Fine for annotation.
- `find_flash.py` shows no progress while it works.
