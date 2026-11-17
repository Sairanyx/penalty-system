# penalty-system

Scores how well an RC car drives on a track, filmed by 4 ceiling cameras. Every 40 ms the car gets a penalty from 0 (on the white line) to 100 (off the track), meant as a reward signal for training an autonomous car. Runs offline: record first, then process.

## Pipeline

Record 4 cameras → flash sync → detect the car (YOLO) → pixels to metres (calibration) → fuse the cameras → penalties

Diagram and commands: [docs/pipeline/run_the_pipeline_new.md](docs/pipeline/run_the_pipeline_new.md). Each step explained: [docs/pipeline/pipeline_explained.md](docs/pipeline/pipeline_explained.md).

## Setup

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. In the repo: `uv sync`
3. Copy `.env.example` to `.env`, set `CAMERA_PASSWORD`, and `DATA_DIR` if the data is not in `data/`.

Run any script with `uv run python scripts/...`. Tests: `uv run python -m unittest discover tests`.

## Folders

| Folder | What |
|---|---|
| `scripts/` | The commands, one folder per step |
| `src/penalty_system/` | The code the scripts use |
| `configs/` | Settings, calibration, track map, penalty rules |
| `data/` | `raw/` recordings, `processed/` results (not in git) |
| `models/` | The YOLO model |
| `docs/` | One folder per part, plus `next_steps.md` |
| `tests/` | Tests |
| `history/` | Old and unsure files, kept for the report |

## Git

`main` ← `development` ← one branch per task. Start a new branch from `development`, open a pull request back into it.
