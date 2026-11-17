# Penalty System: Capture Pipeline

One-command workflow from camera recording to synchronized, ready-to-use image frames.

## Summary

The capture pipeline turns a 4-camera recording into a clean image dataset. Previously this took several separate scripts and manual steps. It now runs with a single command, and falls back to guided manual correction only when the automatic step is unsure.

**Pipeline:**

Record (4 cameras) → Detect sync flash → Manual fix if unsure → Confirm → Save → (Extract frames, with `--extract`)

**What the team gets:**

- One command for the whole process, with no hand-chaining of scripts.
- All four cameras aligned to the same moment (the sync flash), so frames from different cameras are directly comparable.
- A human check before anything is saved, and a built-in way to correct mistakes.
- Works without cameras connected: existing videos can be imported and processed the same way.

## How It Works

1. **Record.** All four cameras are recorded at once, without re-encoding. A sync flash (phone torch or room lights) is done right after the start.
2. **Detect the flash.** The system finds the flash frame in every camera automatically. This is the common time reference.
3. **Handle uncertainty.** If it is unsure about a camera, the operator picks a candidate, switches to manual mode, or skips that camera.
4. **Confirm.** A grid shows the frames just before, at, and after the flash for every camera. The operator accepts, redoes one camera, or opens playback. A cross-camera timing check warns if one frame looks wrong.
5. **Save.** Flash frames and timestamps are stored in the session metadata.
6. **Extract frames, only with `--extract`.** Images are cut from every camera at the same real moments, starting from the flash. Only needed to annotate and train YOLO, `detect_car.py` reads the videos directly.

## Output Layout

| Location | Contents |
|---|---|
| `data/raw/<run>/` | `cam1.mp4` to `cam4.mp4` and `session.yaml` (notes, flash frames, timings) |
| `data/processed/<run>/training/all/<camera>/` | Extracted images, only with `--extract`, e.g. `cam1_f000076_t00002533ms.jpg` |
| `data/processed/<run>/training/all/frames.csv` | Index of every image, including time relative to the flash |

Run folders are named `<date>_sNN` by default (e.g. `2026-10-12_s01`), or with a custom name.

## Quick Start

Run from the project root.

| Goal | Command |
|---|---|
| Record and process everything | `python scripts/capture/run.py --notes "5 laps" --duration 300` |
| Process a run already in `data/raw` | `python scripts/capture/run.py --session test_2` |
| No cameras: import existing videos | `python scripts/capture/run.py --import D:/clips/run1` |
| Custom run folder name | `python scripts/capture/run.py --folder test_3 --notes "..."` |
| Skip confirmation if all flashes found confidently | add `--yes` |
| Pick flash frames by hand | add `--manual` |
| Re-cut frames only | `python scripts/capture/run.py --session test_2 --from extract --fps 10` |
| Also cut jpg frames, only for annotation | add `--extract` |

## Operator Controls

When automatic detection is unsure, the operator is prompted in the terminal, and image windows open where needed.

**Manual selection window** (each camera has its own frame position):

| Key | Action |
|---|---|
| `1`-`4` | Select camera |
| `a` / `d` | Previous / next frame |
| `s` / `w` | Back / forward 10 frames |
| `n` / `p` | Jump between automatic candidates |
| `f` | Mark current frame as the flash |
| `Enter` | Confirm (all cameras must be marked) |
| `x` / `Esc` | Cancel |

**Confirmation grid:**

| Key | Action |
|---|---|
| `y` / `Enter` | Accept and save |
| `1`-`4` | Redo that camera |
| `e` | Edit all cameras |
| `p` | Open synchronized playback |
| `x` | Quit without saving |

## Main Options

| Option | Purpose |
|---|---|
| `--session <run>` | Use a run already in `data/raw` |
| `--import <files or folder>` | Create a new run from existing videos |
| `--folder <name>` / `--name <suffix>` | Exact folder name / suffix added to the default name |
| `--duration <s>`, `--cams cam1 cam2` | Recording length; record only some cameras |
| `--mode torch\|lights` | Type of sync flash to look for |
| `--fps`, `--fmt jpg\|png`, `--skip-after <s>` | Frame extraction rate, format, and start delay after the flash |
| `--from flash\|verify\|extract` | Resume from a later stage of an existing run |
| `--overwrite` | Replace existing images |

## Status and Notes

- Flash detection, manual correction, confirmation, and frame extraction have been exercised on a real test session. Live camera recording reuses the existing recorder code.
- The cross-camera timing check works for recorded sessions. Imported videos have no recording timestamps, so that check is skipped and the visual confirmation is the safeguard.
- If extraction is re-run with different settings, delete the run's `data/processed/<run>/training/all/` folder first, so old and new images are not mixed.
- Existing individual scripts (`record.py`, `find_flash.py`, `view_frames.py`, `playback.py`) still work on their own.