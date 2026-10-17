# Capture guide

Record 4 cameras, sync them with a flash, extract frames for annotation.

## Check the connection (on site)

```bash
ping 192.168.1.101
uv run python scripts/capture/record.py --cams cam1 --duration 20 --name test
```

Open the resulting `cam1.mp4` in the `_test` session folder, then delete the folder.

## Record

```bash
uv run python scripts/capture/record.py --notes "5 clean laps"
```

- Wait for `RECORDING`. If a camera is unreachable the script aborts after 30 s.
- Right after it appears: **one** clear flash visible to the cameras (phone torch on for 1-2 s). No test blinking.
- Drive. Press **Enter** to stop.
- Output: `data/raw/<date>_sNN/cam1..4.mp4` + `session.yaml`. The script prints the session name; or `ls data/raw`.

## Sync

```bash
uv run python scripts/capture/find_flash.py --session <session>
uv run python scripts/capture/playback.py --session <session> 
```

- Playback: `a`/`d` = ±1 frame, `s`/`w` = ±10, space = play, `x` = quit. At t = 0 the torch must switch on in every camera that sees it.
- If `find_flash` says **UNSURE** (nothing saved for that camera):
  ```bash
  uv run python scripts/capture/view_frames.py --session <session> --frame 76
  uv run python scripts/capture/find_flash.py --session <session> --set cam1=76 cam2=60 cam3=71 cam4=70
  ```

## Frames

```bash
uv run python scripts/data_preparation/vid_to_photos.py --session <session>
```

- Output: `data/processed/<session>/<cam>/*.jpg` + `frames_index.csv`
- Options: `--fps 5`, `--format png`, `--no-align`, `--overwrite` (defaults in `capture.yaml`)
- Original resolution, JPEG quality 95, all cameras sampled at the same real moments.

## Upload (optional)

```bash
rclone copy data/raw/<session> onedrive:penalty-system/raw/<session> --progress
rclone check data/raw/<session> onedrive:penalty-system/raw/<session>
```

## Rules

- Never edit `data/raw`. Derived data goes to `data/processed`.
- Keep recordings short (5-10 min): camera clocks drift.
- Problems while recording: check `camN_ffmpeg.log` in the session folder.
- Test without cameras: `record.py --dry-run` prints the ffmpeg commands.