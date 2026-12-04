# Penalty System: Capture Pipeline

One-command workflow from camera recording to synchronized, ready-to-use image frames.

## Summary

The capture pipeline turns a 4-camera recording into a clean, time-aligned image dataset. It runs with a single command and falls back to guided manual correction only when the automatic step is unsure.

**Pipeline:**

Record (4 cameras) → Detect sync flash → Manual fix if unsure → Verify → Save → (Extract frames, with `--extract`)

**What you get:**

- One command for the whole process, no hand-chaining of scripts.
- All cameras aligned to the same moment (the sync flash), so frames from different cameras are directly comparable.
- A human check before anything is saved, and a built-in way to correct mistakes.
- Works without cameras: existing videos can be imported and processed the same way.

## Setup

- Run `uv sync` once to install everything (Python 3.12 or newer).
- `ffmpeg` and `ffprobe` available (paths set in config under `recording.ffmpeg` / `recording.ffprobe`). Only needed for recording and for reading video info.
- Camera password in `.env` (project root): `CAMERA_PASSWORD=...`. The variable name can be changed with `camera.password_env`.
- Run all commands from the project root.

### Config keys used

| Section | Keys |
|---|---|
| `camera` | `user`, `stream`, `port` (default 554), `password_env` |
| `cameras` | one entry per camera: `cam1: {ip: ...}` ... |
| `recording` | `ffmpeg`, `ffprobe`, `rtsp_transport`, `start_timeout_s` (default 30), `keep_mkv` (default false) |
| `flash` | `search_window_s`, `mode` (`torch`/`lights`), `rise_threshold`, `bright_level`, `min_ratio` |
| `frames` | `fps`, `format`, `jpeg_quality`, `png_compression`, `skip_after_flash_s` |

## How It Works

1. **Record.** All cameras are recorded at once over RTSP, without re-encoding (`-c copy`). While recording, each camera writes a `.mkv` (it survives a crash or pulled cable). After a clean stop it is remuxed to `.mp4`. Do the sync flash right after the start; press **Enter** (or Ctrl+C) to stop, or use `--duration`.
2. **Detect the flash.** The first `search_window_s` seconds of every video are scanned in parallel. Two modes:
   - `torch`: a phone torch / lamp switched on in view. Looks for a compact blob of new, very bright pixels (people walking around do not trigger it).
   - `lights`: the whole room gets brighter. Looks at the rise in mean brightness between frames.
3. **Handle uncertainty.** A camera is "sure" if its best candidate clearly beats the second one (`min_ratio`). For an unsure camera, the system first tries to pick the candidate that happened at the same real time as the flash in the sure cameras (recording start time + time in video, within 1 s). Only if that is not decisive, the operator is asked: pick a candidate, go manual, or skip the camera. When started without a terminal, the manual window opens instead of a prompt.
4. **Verify.** A grid shows the frames before, at, and after the flash for every camera. A cross-camera sync check compares the flash moment of all cameras on the laptop clock and warns if the spread is over 1.5 s (probably a wrong frame). The operator accepts, redoes one camera, edits all, or opens playback.
5. **Save.** Flash frames and their times are stored in `session.yaml`.
6. **Extract frames (only with `--extract`).** Images are cut at the original resolution from every camera at the same real moments: `flash + skip_after + k/fps`. Needed for annotation / YOLO training. `detect_car.py` reads the videos directly and does not need it.

## Output Layout

| Location | Contents |
|---|---|
| `data/raw/<run>/` | `cam1.mp4` ... `cam4.mp4`, `session.yaml`, `<cam>_ffmpeg.log` (recorded runs; `.mkv` only if `keep_mkv`) |
| `data/processed/<run>/training/all/<cam>/` | Extracted images, e.g. `cam1_f000076_t00002533ms.jpg` (`f` = frame index, `t` = video time in ms) |
| `data/processed/<run>/training/all/frames.csv` | Index of every image: `cam, frame_idx, video_ms, flash_rel_ms, filename` |

Run folders are named `<date>_sNN` by default (e.g. `2026-10-12_s01`), optionally with a suffix (`--name`) or an exact name (`--folder`).

### `session.yaml`

| Field | Meaning |
|---|---|
| `date`, `notes` | Day of the run, free-text notes |
| `cameras`, `stream` | Camera IPs and stream used (recorded runs) |
| `ffmpeg_start`, `ffmpeg_stop` | Wall-clock start/stop per camera (used for the sync check) |
| `video` | Codec, size, fps, frames, duration per camera |
| `flash_frames` | Flash frame index per camera |
| `flash_ms` | Flash time in the video, in ms, per camera |
| `extract` | Settings of the last frame extraction |
| `imported_from` | Source files (imported runs only) |

## Quick Start

| Goal | Command |
|---|---|
| Record and process everything | `uv run python scripts/capture/run.py --notes "5 laps" --duration 300` |
| Record into an exact folder | `uv run python scripts/capture/run.py --folder test_3 --notes "..."` |
| Process a run already in `data/raw` | `uv run python scripts/capture/run.py --session test_2` |
| No cameras: import existing videos (1-4) | `uv run python scripts/capture/run.py --import D:/clips/run1` |
| Skip verification if everything was sure and sync is OK | add `--yes` |
| Pick all flash frames by hand | add `--manual` |
| Re-check saved flash frames | `uv run python scripts/capture/run.py --session test_2 --from verify` |
| Also cut frames (for annotation) | add `--extract` |
| Re-cut frames only | `uv run python scripts/capture/run.py --session test_2 --from extract --fps 10` |

## Main Options

| Option | Purpose |
|---|---|
| `--session <run>` | Use a run already in `data/raw` |
| `--import <files or folder>` | Create a new run from existing videos (become `cam1`..`camN`, in the order given) |
| `--folder <name>` / `--name <suffix>` | Exact folder name / suffix added to the default name |
| `--notes` | What is recorded (saved in `session.yaml`) |
| `--duration <s>`, `--cams cam1 cam2` | Recording length; record only some cameras |
| `--window <s>`, `--mode torch\|lights` | Search window for the flash; type of flash |
| `--fps`, `--fmt jpg\|png`, `--skip-after <s>` | Extraction rate, format, start delay after the flash |
| `--from flash\|verify\|extract` | Start at a later stage of an existing run |
| `--overwrite` | Replace existing images |

## Operator Controls

**Manual selection window** (each camera has its own frame position):

| Key | Action |
|---|---|
| `1`-`4` | Select camera |
| `a` / `d` | -1 / +1 frame |
| `s` / `w` | -10 / +10 frames |
| `n` / `p` | Next / previous automatic candidate |
| `f` | Mark current frame as the flash |
| `Enter` | Confirm (all cameras must be marked) |
| `x` / `Esc` | Cancel |

**Verification grid:**

| Key | Action |
|---|---|
| `y` / `Enter` | Accept and save |
| `1`-`4` | Redo that camera |
| `e` | Edit all cameras |
| `p` | Open synchronized playback |
| `x` / `Esc` | Quit without saving |

**Playback** (`playback.py`, t = 0 is the flash):

| Key | Action |
|---|---|
| `a` / `d` | -1 / +1 frame |
| `s` / `w` | -10 / +10 frames |
| `space` | Play / pause |
| `x` | Quit |

## Standalone Scripts

The pipeline steps also work on their own:

| Script | Purpose |
|---|---|
| `scripts/capture/record.py` | Record only |
| `scripts/capture/find_flash.py` | Detect the flash, or set it by hand: `--set cam1=120 cam2=131 ...` |
| `scripts/capture/view_frames.py` | Look at the same frame number in all cameras (no sync) |
| `scripts/capture/playback.py` | Synchronized playback of a saved run |
| `scripts/data_preparation/vid_to_photos.py` | Older frame extraction; writes `frames_index.csv` and `extraction.yaml` instead of `frames.csv` |

## Troubleshooting

| Problem | What to check |
|---|---|
| "no data from the camera" when recording | Camera IP, password in `.env`, cable, camera powered on. The last lines of `<cam>_ffmpeg.log` are printed. |
| "Camera password not set" | Add `CAMERA_PASSWORD=...` to `.env`. |
| "Folder already exists" | Choose another `--folder` name. |
| Sync check warns | One flash frame is probably wrong. Use `--from verify` and redo that camera. |
| Sync check not available | Normal for imported videos (no recording times). Rely on the visual verification. |
| A camera has no candidates | Try `--mode lights`, or a longer `--window`, or pick by hand with `--manual`. |
| Frame number and time do not match | Videos have a variable frame rate, so times are read by decoding from the start, not by seeking. |

## Status and Notes

- Flash detection, manual correction, verification, and frame extraction have been exercised on a real test session. Live camera recording reuses the existing recorder code.
- If extraction is re-run with different settings, delete `data/processed/<run>/training/all/` first so old and new images are not mixed.
- Frames are extracted one camera at a time on purpose: writing four streams at once to the drive is slower.
