"""Collect extracted camera frames for YOLO annotation.

Run from the repository root with the shared OneDrive data folder mounted
at the path below. The script samples up to 25 JPEGs per camera in each
selected session and copies them into data/raw_annotation_pool.
"""

import os
import glob
import shutil

onedrive_root = "/mnt/c/Users/Claudia/OneDrive - Turun ammattikorkeakoulu/Rednic Eduard's files - data"
processed_dir = os.path.join(onedrive_root, "processed")

if not os.path.exists(processed_dir):
    print(f"Error: Could not locate 'processed' folder inside {onedrive_root}")
    exit(1)

print(f"Reading frames from: {processed_dir}")

out_dir = "data/raw_annotation_pool"
os.makedirs(out_dir, exist_ok=True)

# Include normal driving, drifting, boundary contact, and off-track footage.
sessions = [
    "s01_track2_centre",
    "s02_track2_drift",
    "s03_track2_touch",
    "s04_track2_offtrack",
]

cams = ["cam1", "cam2", "cam3", "cam4"]
SAMPLES_PER_CAM = 25
total_copied = 0

for session in sessions:
    matches = glob.glob(os.path.join(processed_dir, f"*{session}*"))
    if not matches:
        print(f"Warning: Session matching '*{session}*' not found, skipping.")
        continue
    
    session_dir = matches[0]
    session_name = os.path.basename(session_dir)
    print(f"\nProcessing: {session_name}")

    for cam in cams:
        cam_dir = os.path.join(session_dir, cam)
        if not os.path.exists(cam_dir):
            continue

        images = sorted(glob.glob(os.path.join(cam_dir, "*.jpg")))
        if not images:
            continue

        # Space samples through the sorted frames. Short sequences use every frame.
        step = max(1, len(images) // SAMPLES_PER_CAM)
        selected = images[::step][:SAMPLES_PER_CAM]

        # Keep the source session and camera in each name when pooling the files.
        for img_path in selected:
            dest_name = f"{session_name}_{cam}_{os.path.basename(img_path)}"
            shutil.copy2(img_path, os.path.join(out_dir, dest_name))
            total_copied += 1

        print(f"  [{cam}] Sampled {len(selected)} frames (from {len(images)} total)")

print(f"\nFinished! Collected {total_copied} frames into '{out_dir}'.")
