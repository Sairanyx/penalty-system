"""
Live map: the car path and its penalties, drawn while the car drives.

    uv run python scripts/live/live.py                                   the 4 cameras
    uv run python scripts/live/live.py --session 2026-11-17_s01_demo     a recording, played as if live

Press q in the map window to stop. The exact results still come from run_all.py afterwards:
live uses the laptop clock instead of the flash, so it is a good view, not the final numbers.
"""

import argparse
import os
import sys
import threading
import time

import cv2
import matplotlib

matplotlib.use("Agg")                      # draw into a picture, not a window
import matplotlib.pyplot as plt
import numpy as np
from ultralytics import YOLO

from penalty_system import config, style
from penalty_system.calibration.geometry import Camera
from penalty_system.fusion.fuse import fuse_positions
from penalty_system.penalty.plot import PENALTY_CMAP
from penalty_system.penalty.scoring import score_positions

sys.path.insert(0, str(config.PROJECT_ROOT))    # so the scripts folder can be imported
from scripts.fusion.fuse_session import add_laps

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]

MIN_CONFIDENCE = 0.6                       # the car is about 0.9, a shoe next to the track got 0.54

latest = {}                                # camera -> newest frame
ended = set()                              # cameras whose recording has finished


def read_camera(cam, source, is_file):
    """Keep reading one camera and keep only its newest frame."""
    cap = cv2.VideoCapture(source)
    while True:
        ok, frame = cap.read()
        if not ok:
            if is_file:
                ended.add(cam)             # the recording is over
                return
            cap.release()                  # camera lost: try again
            time.sleep(1)
            cap = cv2.VideoCapture(source)
            continue
        latest[cam] = frame
        if is_file:
            time.sleep(1 / 30)             # play a recording at about real speed


def start_readers(session):
    """One reader thread per camera, from the cameras or from a recorded session."""
    latest.clear()
    ended.clear()
    cfg = config.load_config()
    for cam in CAMERAS:
        if session:
            source = str(config.raw_dir() / session / f"{cam}.mp4")
        else:
            user = cfg["camera"]["user"]
            password = os.getenv(cfg["camera"]["password_env"])
            ip = cfg["cameras"][cam]["ip"]
            source = f"rtsp://{user}:{password}@{ip}:554/h264Preview_01_main"
        threading.Thread(target=read_camera, args=(cam, source, bool(session)), daemon=True).start()


def find_cars(model):
    """YOLO on the newest frame of every camera. Returns {camera: (x, y, confidence)} in pixels."""
    names = []
    frames = []
    for cam in CAMERAS:
        if cam in latest:
            names.append(cam)
            frames.append(latest[cam])

    found = {}
    if len(frames) == 0:
        return found

    results = model(frames, imgsz=512, verbose=False, quantize=16)
    for cam, r in zip(names, results):
        best_box = None
        best_conf = MIN_CONFIDENCE
        for box in r.boxes:
            conf = float(box.conf[0])
            if conf > best_conf:
                best_conf = conf
                best_box = box
        if best_box is not None:
            x, y = best_box.xywh[0].tolist()[:2]
            found[cam] = (x, y, best_conf)
    return found


def to_metres(found, cameras, height, time_ms):
    """The car position of every camera that saw it, from pixels to metres on the floor."""
    observations = []
    for cam in found:
        x, y, conf = found[cam]
        world = cameras[cam].pixel_to_world(np.array([[x, y]]), height=height)
        observations.append({"camera": cam, "time_ms": time_ms,
                             "x_m": float(world[0][0]), "y_m": float(world[0][1]), "confidence": conf})
    return observations


def fuse_and_score(observations, time_ms, track, penalties):
    """One position from all cameras, and its penalty, with the same code as the offline pipeline."""
    row = fuse_positions([time_ms], observations)[0]
    scored = score_positions([row], track, penalties)[0]
    row["level"] = scored["level"]
    row["penalty"] = scored["penalty"]
    row["lap"] = 0                          # counted when the map is drawn
    return row


def run_live(session, rows, stop):
    """Read, detect, fuse and score until stop is set. Every new position is added to rows."""
    start_readers(session)
    model = YOLO(str(config.PROJECT_ROOT / "models" / "weights.pt"))
    cameras = {}
    for cam in CAMERAS:
        cameras[cam] = Camera(cam)
    height = config.load_config("penalties")["car"]["height_metres"] / 2
    track = config.load_config("track")
    penalties = config.load_config("penalties")

    start = time.time()
    while not stop.is_set():
        if session and len(ended) == len(CAMERAS):
            break                                       # the recording is over
        step_start = time.time()
        time_ms = (step_start - start) * 1000           # the laptop clock, no flash needed live
        found = find_cars(model)
        observations = to_metres(found, cameras, height, time_ms)
        rows.append(fuse_and_score(observations, time_ms, track, penalties))

        took = time.time() - step_start
        if took < 0.04:
            time.sleep(0.04 - took)                     # one position every 40 ms, like the offline pipeline
    stop.set()


def summary(rows):
    """One line: time, lap and mean penalty so far."""
    if len(rows) == 0:
        return "Starting ..."
    total = 0.0
    count = 0
    for row in rows:
        if row["penalty"] is not None:
            total = total + row["penalty"]
            count = count + 1
    mean = 0.0
    if count > 0:
        mean = total / count
    seconds = rows[-1]["time_ms"] / 1000
    return f"{seconds:.0f} s   lap {rows[-1]['lap']}   mean penalty {mean:.1f}   seen {count} of {len(rows)}"


def draw_map(rows):
    """The track with every position so far, green to red by penalty. Returns an RGB picture."""
    track = config.load_config("track")
    start_line = config.load_config("laps")["start_line"]
    add_laps(rows, start_line)                          # count the laps so far

    style.use_tape_font()
    figure, axis = plt.subplots(figsize=(6, 7.5))
    for part in ["outer_boundary", "inner_boundary"]:
        for edge in track[part]:
            points = track[part][edge] + [track[part][edge][0]]
            xs = []
            ys = []
            for point in points:
                xs.append(point[0])
                ys.append(point[1])
            axis.plot(xs, ys, color=style.TAPE_ORANGE, linewidth=1.5)
    xs = []
    ys = []
    for point in track["centre_line"] + [track["centre_line"][0]]:
        xs.append(point[0])
        ys.append(point[1])
    axis.plot(xs, ys, color=style.GREY, linewidth=1.5)
    axis.plot([start_line[0][0], start_line[1][0]], [start_line[0][1], start_line[1][1]], color=style.DARK, linewidth=3)

    xs = []
    ys = []
    colours = []
    for row in rows:
        if row["penalty"] is not None:
            xs.append(row["x_m"])
            ys.append(row["y_m"])
            colours.append(row["penalty"])
    axis.scatter(xs, ys, c=colours, cmap=PENALTY_CMAP, vmin=0, vmax=100, s=16)
    if len(xs) > 0:
        axis.scatter([xs[-1]], [ys[-1]], s=150, facecolors="none", edgecolors=style.DARK, linewidths=2)   # the car now

    axis.set_aspect("equal")
    axis.set_title(summary(rows))
    figure.canvas.draw()
    picture = np.asarray(figure.canvas.buffer_rgba())[:, :, :3].copy()
    plt.close(figure)
    return picture


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", help="play a recorded session as if live, instead of the cameras")
    args = parser.parse_args()

    rows = []
    stop = threading.Event()
    threading.Thread(target=run_live, args=(args.session, rows, stop), daemon=True).start()

    print("Live map started. Press q in the map window to stop.")
    last_draw = 0
    while not stop.is_set():
        if time.time() - last_draw > 1:                 # redraw about once per second
            picture = draw_map(list(rows))
            cv2.imshow("Live map", cv2.cvtColor(picture, cv2.COLOR_RGB2BGR))
            print("  " + summary(rows), flush=True)
            last_draw = time.time()
        if cv2.waitKey(50) & 0xFF == ord("q"):          # check often, so the window stays awake
            stop.set()

    cv2.destroyAllWindows()
    print("Stopped. " + summary(rows))


if __name__ == "__main__":
    main()
