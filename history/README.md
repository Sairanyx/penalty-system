# History

Old and unsure files, moved here out of the way on 2026-11-17. Not part of the pipeline. Look here when writing the report, delete what is not needed after.

| Folder | What | Why moved |
|---|---|---|
| `scripts/aruco_experiments/` | First tests of an ArUco marker on the car, and `gather_dataset_frames.py` for collecting training frames | ArUco on the car was dropped for YOLO. Frames are now cut with `run.py --extract` |
| `scripts/old_versions/` | `detect_car_original.py` | Old version of `scripts/detection/detect_car.py` |
| `car_marker/` | Script, picture and PDF of the car marker | The marker was too small for the cameras. The ChArUco board is still in `configs/markers.yaml` |
| `configs/` | `cameras.yaml` | No code reads it, and its resolution is wrong. Cameras are in `configs/capture.yaml` |
| `docs/complicated_team_plan/` | The first detailed plan, one part per team member | Outdated, history for the report |
| `docs/team_plan/` | The main team plan | History for the report |
| `docs/pipeline_handoffs/` | Handoff docs between the parts (detection, calibration, fusion, penalties) | The handoffs are done. `fusion_penalties.md` still describes the `fused.csv` columns |
| `docs/capture_and_preparation/` | The old capture guide | Replaced by the new `docs/capture_and_preparation/README.md` |
| `docs/Semen.md` | An old task note | Done |
| `placeholders/` | One line `.md` files from `scripts/`, `src/`, `tests/`, `notebooks/` | Empty placeholders |
| `src/detection/`, `src/telemetry/` | Empty Python packages | Not used yet. `telemetry` is planned for steering and throttle logging |
