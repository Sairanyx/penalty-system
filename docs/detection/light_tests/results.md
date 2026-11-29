# Lighting Robustness Stress Test

Evaluation of the YOLO car detection model (trained exclusively on bright-lighting frames) across six progressively darker lighting conditions (`light1` to `light6`).

The tables are made with `uv run python scripts/detection/summarize_light_tests.py`, from the detections of the six sessions.

## Overall Summary (All Cameras Combined)

| Session | Condition | Detections | Mean Conf | Median Conf | Below 0.6 Threshold |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `2026-11-20_s01_light1` | Light 1 (Brightest / couple bulbs on) | 3748 | 0.908 | 0.916 | 0.8% |
| `2026-11-20_s01_light2` | Light 2 | 3887 | 0.906 | 0.916 | 1.0% |
| `2026-11-20_s02_light3` | Light 3 | 3188 | 0.905 | 0.915 | 1.1% |
| `2026-11-20_s04_light4real` | Light 4 | 3538 | 0.906 | 0.917 | 1.2% |
| `2026-11-20_s05_light5` | Light 5 (Dim) | 3292 | 0.901 | 0.914 | 1.4% |
| `2026-11-20_s06_light6` | Light 6 (Total darkness / all bulbs off) | 4628 | 0.888 | 0.904 | 1.5% |

## Key Findings

- **High generalization to low light:** Despite being trained only on bright frames, mean confidence remained above **0.90** from `light1` through `light5`, and only dipped to **0.888** (median **0.904**) in complete darkness (`light6`).
- **Edge-of-frame dips:** Over **98.5%** of detections across all lighting conditions exceeded the `0.6` confidence threshold. The remaining `0.8%–1.5%` low-confidence detections occurred almost exclusively when the car was partially entering or exiting a camera's field of view.
- **Threshold recommendation:** Filtering detections at `confidence >= 0.6` reliably removes partial edge detections without losing valid car tracks even in total darkness.


## Per-Camera Breakdown

| Session | Camera | Detections | Mean Conf | Median Conf | Below 0.6 (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `2026-11-20_s01_light1` | `cam1` | 900 | 0.905 | 0.916 | 1.3% |
| `2026-11-20_s01_light1` | `cam2` | 932 | 0.910 | 0.921 | 1.1% |
| `2026-11-20_s01_light1` | `cam3` | 972 | 0.911 | 0.916 | 0.0% |
| `2026-11-20_s01_light1` | `cam4` | 944 | 0.906 | 0.913 | 0.7% |
| `2026-11-20_s01_light2` | `cam1` | 941 | 0.904 | 0.919 | 1.3% |
| `2026-11-20_s01_light2` | `cam2` | 982 | 0.906 | 0.919 | 1.5% |
| `2026-11-20_s01_light2` | `cam3` | 1018 | 0.910 | 0.915 | 0.0% |
| `2026-11-20_s01_light2` | `cam4` | 946 | 0.905 | 0.917 | 1.4% |
| `2026-11-20_s02_light3` | `cam1` | 796 | 0.905 | 0.917 | 1.0% |
| `2026-11-20_s02_light3` | `cam2` | 812 | 0.908 | 0.917 | 0.6% |
| `2026-11-20_s02_light3` | `cam3` | 822 | 0.910 | 0.912 | 0.0% |
| `2026-11-20_s02_light3` | `cam4` | 758 | 0.896 | 0.917 | 2.8% |
| `2026-11-20_s04_light4real` | `cam1` | 869 | 0.904 | 0.918 | 1.4% |
| `2026-11-20_s04_light4real` | `cam2` | 913 | 0.902 | 0.919 | 2.4% |
| `2026-11-20_s04_light4real` | `cam3` | 911 | 0.911 | 0.915 | 0.0% |
| `2026-11-20_s04_light4real` | `cam4` | 845 | 0.908 | 0.918 | 0.9% |
| `2026-11-20_s05_light5` | `cam1` | 806 | 0.899 | 0.917 | 1.5% |
| `2026-11-20_s05_light5` | `cam2` | 799 | 0.902 | 0.916 | 1.4% |
| `2026-11-20_s05_light5` | `cam3` | 881 | 0.907 | 0.911 | 0.0% |
| `2026-11-20_s05_light5` | `cam4` | 806 | 0.896 | 0.917 | 2.9% |
| `2026-11-20_s06_light6` | `cam1` | 1170 | 0.886 | 0.904 | 1.6% |
| `2026-11-20_s06_light6` | `cam2` | 1213 | 0.888 | 0.898 | 1.5% |
| `2026-11-20_s06_light6` | `cam3` | 1281 | 0.893 | 0.908 | 0.8% |
| `2026-11-20_s06_light6` | `cam4` | 964 | 0.882 | 0.907 | 2.5% |



## Visual Samples

### Bright vs. Pitch-Dark Comparison (`light1` vs. `light6`)
Side-by-side comparison of frame 300 on `cam1` under the brightest lighting (`light1`, left) and complete room darkness (`light6`, right), showing consistent bounding-box localization despite extreme illumination loss:

![Light 1 vs Light 6 Comparison](light1_vs_light6.jpg)
*Left: `2026-11-20_s01_light1` (bright). Right: `2026-11-20_s06_light6` (all room lights off).*

### Pitch-Darkness Detection (`light6`)
Full-resolution inference sample in total darkness (`light6`), demonstrating >0.90 confidence even though the model was trained exclusively on bright-lighting frames:

![Darkness Detection Sample](light6_detection.jpg)
*Frame 300 from `2026-11-20_s06_light6` (`cam1`) with YOLO bounding box and confidence overlay.*

### Edge-of-Frame Confidence Dip (`y ≈ 1587`)
Nearly all detections falling below the `0.60` threshold occur when the car is partially entering or exiting the bottom boundary of a camera's field of view rather than from low-light noise:

![Edge-of-Frame Dip Sample](edge_dip_example.jpg)
*Frame 516 from `2026-11-20_s06_light6` (`cam1`), where the car is half-cropped at the bottom edge (`y = 1587.8`, `confidence = 0.51`).*

### Confidence Distribution Across Lighting Levels
Distribution of frame-by-frame confidence scores across all six sessions relative to the `0.60` downstream filter threshold:

![Confidence Distribution Across Lighting Levels](confidence_distribution.png)
*Median confidence stays above `0.90` across all lighting conditions (`light1`–`light6`).*