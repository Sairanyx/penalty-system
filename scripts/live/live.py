"""
Live map: the car path and its penalties, one map per lap, drawn while the car drives.

    uv run python scripts/live/live.py --session 2026-11-23_s01_labtest     play a recording at real speed
    uv run python scripts/live/live.py --follow 2026-11-24_s01_demo         follow a recording that is still being made

Live reads the same video files as the normal pipeline, every 2nd frame, made smaller.
It finds the flash in every camera itself, then counts time from the flash, like the normal pipeline.
When the car crosses the start line, the finished lap stays and a new map starts beside it.
Saved in data/processed/<session>/live/: positions_live.csv (every position), laps.png (the laps side by side),
all_laps.png (every lap on one map) and laps/lap_N.png (one picture per lap).
Press q in the window to stop. The exact results still come from run_all.py afterwards.
"""

import argparse
import csv
import subprocess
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
from penalty_system.tiles import draw_tiles
from penalty_system.calibration.geometry import Camera
from penalty_system.fusion.fuse import fuse_positions
from penalty_system.penalty.plot import PENALTY_CMAP
from penalty_system.penalty.scoring import score_positions

sys.path.insert(0, str(config.PROJECT_ROOT))    # so the scripts folder can be imported
from scripts.fusion.fuse_session import add_laps

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
W, H = 960, 540                            # live works on smaller frames
FULL_W, FULL_H = 2880, 1616                # the real camera picture, the calibration uses this size
STEP_MS = 2000 / 30                        # every 2nd frame of 30 fps = one frame every 66.7 ms
FLASH_RISE = 8                             # the flash makes the picture about 25 brighter, normal noise is under 1
FLASH_WAIT = 45                            # wait 45 frames (3 s) after a jump, in case a bigger one comes
MIN_CONFIDENCE = 0.6                       # the car is about 0.9, a shoe next to the track got 0.54

frames = {}                                # camera -> {frame number since the flash: picture}
flash_index = {}                           # camera -> the frame number of its flash
ended = set()                              # cameras whose video has no more frames


def read_camera(cam, video, follow, stop):
    """Read every 2nd frame of one camera, find its flash, then keep the frames counted from the flash."""
    command = ["ffmpeg", "-v", "quiet"]
    if follow:
        command += ["-follow", "1"]        # the file is still being recorded: wait for new frames
    else:
        command += ["-re"]                 # a finished recording: play it at real speed
    command += ["-i", str(video), "-vf", f"select=not(mod(n\\,2)),scale={W}:{H}",
                "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    ff = subprocess.Popen(command, stdout=subprocess.PIPE)

    frames[cam] = {}
    brightness = []
    best_jump = 0
    best_index = None
    n = 0
    while not stop.is_set():
        raw = ff.stdout.read(W * H * 3)
        if len(raw) < W * H * 3:
            break
        picture = np.frombuffer(raw, np.uint8).reshape(H, W, 3)

        if cam not in flash_index:
            # look for the flash: the biggest jump in brightness, compared with 2 frames back
            brightness.append(picture[::8, ::8].mean())
            if n >= 2:
                jump = brightness[n] - brightness[n - 2]
                if jump > FLASH_RISE and jump > best_jump:
                    best_jump = jump
                    best_index = n
            frames[cam][n] = picture
            if best_index is not None and n - best_index > FLASH_WAIT:
                flash_index[cam] = best_index          # no bigger jump came: this is the flash
                count_from_flash(cam)
            else:
                forget_old_frames(cam, n)
        else:
            frames[cam][n - flash_index[cam]] = picture
        n += 1

    ff.kill()
    ended.add(cam)


def count_from_flash(cam):
    """Renumber the kept frames so 0 is the flash, and drop the ones before it."""
    renumbered = {}
    for n in frames[cam]:
        if n >= flash_index[cam]:
            renumbered[n - flash_index[cam]] = frames[cam][n]
    frames[cam] = renumbered


def forget_old_frames(cam, n):
    """Before the flash, keep only the last few seconds, so the memory does not fill up."""
    for old in list(frames[cam]):
        if old < n - FLASH_WAIT - 5:
            del frames[cam][old]


def find_cars(model, pictures):
    """YOLO on one frame per camera. Returns {camera: (x, y, confidence)} in full size pixels."""
    names = []
    batch = []
    for cam in pictures:
        names.append(cam)
        batch.append(pictures[cam])

    found = {}
    if len(batch) == 0:
        return found

    results = model(batch, imgsz=512, verbose=False, quantize=16)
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
            found[cam] = (x * FULL_W / W, y * FULL_H / H, best_conf)    # back to the full picture size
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
    """One position from all cameras, and its penalty, with the same code as the normal pipeline."""
    row = fuse_positions([time_ms], observations)[0]
    scored = score_positions([row], track, penalties)[0]
    row["level"] = scored["level"]
    row["penalty"] = scored["penalty"]
    row["lap"] = 0
    return row


def rounded(value):
    """4 decimals like fused.csv, empty when there is no value."""
    if value is None:
        return ""
    return round(value, 4)


def all_cameras_done(k):
    """True when every camera has stopped and has no frame k left."""
    if len(ended) < len(CAMERAS):
        return False
    for cam in CAMERAS:
        if k in frames.get(cam, {}):
            return False
    return True


def wait_for_frame(k, stop):
    """Wait until every camera has frame k, or is over, or never saw the flash."""
    while not stop.is_set():
        waiting = False
        for cam in CAMERAS:
            if cam in frames and k in frames[cam]:
                continue                      # this camera is ready
            if cam in ended:
                continue                      # this camera is over
            if cam not in flash_index and len(flash_index) > 0 and k > 150:
                continue                      # 10 s after the others and still no flash: go on without it
            waiting = True
        if not waiting:
            return
        time.sleep(0.01)


def run_live(session, follow, rows, stop):
    """Read, detect, fuse and score until stop is set. Every new position is added to rows."""
    frames.clear()
    flash_index.clear()
    ended.clear()
    folder = config.raw_dir() / session
    ending = ".mkv" if follow else ".mp4"     # while recording the file is .mkv
    if follow:
        # the recorder makes the files when the cameras answer, wait until they have some video
        for cam in CAMERAS:
            video = folder / (cam + ending)
            while not stop.is_set() and (not video.exists() or video.stat().st_size < 1_000_000):
                time.sleep(0.5)
    for cam in CAMERAS:
        threading.Thread(target=read_camera, args=(cam, folder / (cam + ending), follow, stop), daemon=True).start()

    model = YOLO(str(config.PROJECT_ROOT / "models" / "weights.pt"))
    cameras = {}
    for cam in CAMERAS:
        cameras[cam] = Camera(cam)
    height = config.load_config("penalties")["car"]["height_metres"] / 2
    track = config.load_config("track")
    penalties = config.load_config("penalties")
    start_line = config.load_config("laps")["start_line"]

    out_folder = config.processed_dir() / session / "live"
    out_folder.mkdir(parents=True, exist_ok=True)
    out = open(out_folder / "positions_live.csv", "w", newline="")
    writer = csv.writer(out)
    writer.writerow(["time_ms", "x_m", "y_m", "cameras", "level", "penalty", "lap"])

    k = 0                                     # frame number since the flash
    while not stop.is_set():
        wait_for_frame(k, stop)
        if all_cameras_done(k):
            save_pictures(rows, session)      # the recording is over, keep the maps
            break
        pictures = {}
        for cam in CAMERAS:
            if cam in frames and k in frames[cam]:
                pictures[cam] = frames[cam].pop(k)

        time_ms = k * STEP_MS
        found = find_cars(model, pictures)
        row = fuse_and_score(to_metres(found, cameras, height, time_ms), time_ms, track, penalties)
        rows.append(row)
        add_laps(rows, start_line)            # count the laps so far
        writer.writerow([round(time_ms), rounded(row["x_m"]), rounded(row["y_m"]), row["cameras"],
                         row["level"], rounded(row["penalty"]), row["lap"]])
        k += 1

    out.close()
    stop.set()


def summary(rows):
    """One line: time, lap and mean penalty so far."""
    if len(rows) == 0:
        return "Waiting for the flash ..."
    total = 0.0
    count = 0
    for row in rows:
        if row["penalty"] is not None:
            total = total + row["penalty"]
            count = count + 1
    mean = 0.0
    if count > 0:
        mean = total / count
    return f"{rows[-1]['time_ms'] / 1000:.0f} s after the flash   lap {rows[-1]['lap']}   mean penalty {mean:.1f}"


def draw_track(axis, track, start_line):
    """The tape, the white line and the start line."""
    for part in ["outer_boundary", "inner_boundary"]:
        for edge in track[part]:
            xs = []
            ys = []
            for point in track[part][edge] + [track[part][edge][0]]:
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
    axis.set_aspect("equal")


def rows_per_lap(rows):
    """The rows with a position, grouped by lap. Lap 0 is before the car first crosses the start line."""
    laps = {}
    for row in rows:
        if row["penalty"] is not None:
            if row["lap"] not in laps:
                laps[row["lap"]] = []
            laps[row["lap"]].append(row)
    return laps


def mean_penalty(rows):
    """The mean penalty of some rows that all have a position."""
    total = 0.0
    for row in rows:
        total = total + row["penalty"]
    return total / len(rows)


def lap_title(lap, lap_rows):
    """The title above one lap map."""
    if len(lap_rows) == 0:
        return "Waiting for the flash"
    if lap == 0:
        return f"Lap 0 (before start), mean {mean_penalty(lap_rows):.1f}"
    return f"Lap {lap}, mean {mean_penalty(lap_rows):.1f}"


def draw_panels(panels, title, car=None):
    """Track maps side by side. panels is a list of (title, rows), one map each.
    car is the newest row, drawn as a ring on the last map. Returns an RGB picture."""
    style.use_tape_font()
    track = config.load_config("track")
    start_line = config.load_config("laps")["start_line"]

    figure, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 5.4), squeeze=False,
                                sharex=True, sharey=True)          # every map the same scale
    for i in range(len(panels)):
        panel_title, panel_rows = panels[i]
        axis = axes[0][i]
        draw_tiles(axis)                   # the floor tiles, light grey in the background
        draw_track(axis, track, start_line)
        xs = []
        ys = []
        colours = []
        for row in panel_rows:
            xs.append(row["x_m"])
            ys.append(row["y_m"])
            colours.append(row["penalty"])
        axis.scatter(xs, ys, c=colours, cmap=PENALTY_CMAP, vmin=0, vmax=100, s=7, linewidths=0)
        axis.set_title(panel_title)
        axis.tick_params(labelleft=True)                   # numbers on every map, also with the shared scale
    if car is not None:
        axes[0][-1].scatter([car["x_m"]], [car["y_m"]], s=150, facecolors="none",
                            edgecolors=style.DARK, linewidths=2)           # the car now

    figure.subplots_adjust(top=0.80)                       # room for a title of two lines
    figure.suptitle(title, fontsize=16, fontweight="bold", color=style.DARK,
                    y=0.87, va="bottom")                   # above the map titles, not on them
    figure.canvas.draw()
    picture = np.asarray(figure.canvas.buffer_rgba())[:, :, :3].copy()
    plt.close(figure)
    return picture


def draw_map(rows, title=None):
    """One map per lap side by side, the newest one still growing. Returns an RGB picture.
    Without a title it shows the time, lap and mean penalty so far, for the screen."""
    laps = rows_per_lap(rows)
    panels = []
    for lap in sorted(laps):
        panels.append((lap_title(lap, laps[lap]), laps[lap]))
    if len(panels) == 0:
        panels.append(("Waiting for the flash", []))      # nothing seen yet: show an empty track
    car = None
    if len(rows) > 0 and rows[-1]["penalty"] is not None:
        car = rows[-1]
    if title is None:
        title = summary(rows)
    return draw_panels(panels, title, car)


def save_pictures(rows, session):
    """Save the live maps in data/processed/<session>/live/:
        laps.png          every lap side by side, like on the screen
        all_laps.png      every lap on one map
        laps/lap_N.png    one picture per lap
    Returns the live folder."""
    folder = config.processed_dir() / session / "live"
    lap_folder = folder / "laps"
    lap_folder.mkdir(parents=True, exist_ok=True)
    for old in lap_folder.glob("lap_*.png"):              # pictures from an earlier live run of this session
        old.unlink()

    plt.imsave(folder / "laps.png", draw_map(rows, f"Live\nAll laps, {session}"))

    laps = rows_per_lap(rows)
    every_row = []
    for lap in sorted(laps):
        every_row = every_row + laps[lap]
        name = f"Lap {lap}"
        if lap == 0:
            name = "Lap 0 (before start)"
        mean_text = f"mean {mean_penalty(laps[lap]):.1f}"
        picture = draw_panels([(mean_text, laps[lap])], f"Live\n{name}, {session}")
        plt.imsave(lap_folder / f"lap_{lap}.png", picture)

    all_title = "Waiting for the flash"
    if len(every_row) > 0:
        all_title = f"mean {mean_penalty(every_row):.1f}"
    plt.imsave(folder / "all_laps.png", draw_panels([(all_title, every_row)], f"Live\nAll laps on one map, {session}"))
    return folder


def main():
    """Run live from the terminal and show the lap maps in a window until q is pressed."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", help="play a finished recording at real speed")
    parser.add_argument("--follow", help="follow a recording that is still being made (its .mkv files)")
    args = parser.parse_args()
    session = args.follow or args.session
    if not session:
        print("Give --session or --follow")
        return

    rows = []
    stop = threading.Event()
    threading.Thread(target=run_live, args=(session, bool(args.follow), rows, stop), daemon=True).start()

    print("Live map started. Flash the lights. Press q in the map window to stop.")
    last_draw = 0
    while not stop.is_set():
        if time.time() - last_draw > 1:                 # redraw about once per second
            picture = draw_map(list(rows))
            cv2.imshow("TAPE live", cv2.cvtColor(picture, cv2.COLOR_RGB2BGR))
            print("  " + summary(rows), flush=True)
            last_draw = time.time()
        if cv2.waitKey(50) & 0xFF == ord("q"):          # check often, so the window stays awake
            stop.set()

    time.sleep(0.5)
    folder = save_pictures(list(rows), session)
    cv2.destroyAllWindows()
    print("Stopped. " + summary(rows))
    print(f"Saved positions_live.csv, laps.png, all_laps.png and laps/ in {folder}")


if __name__ == "__main__":
    main()
