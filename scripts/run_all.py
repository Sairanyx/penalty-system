"""
The whole pipeline in one command. Run it from the repo folder.

    uv run python scripts/run_all.py --name demo --notes "3 laps"
    uv run python scripts/run_all.py --session 2026-11-17_s01_demo     skip recording if already done
"""

import argparse
import subprocess
import time

from penalty_system import config
from penalty_system.capture import session

PAUSE_SECONDS = 3        # a short wait after each step so people watching can read it
LINE = "-" * 60


def run(number, title, command, output, show_text=False):
    """Run one step: its title, its progress bars, how long it took and where the results are."""
    print(f"\n\nStep {number} of 6: {title}", flush=True)
    start = time.time()
    if show_text:
        subprocess.run(command, check=True)
    else:
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)   # hide the script's text, the bars still show
    seconds = time.time() - start
    print(f"Done in {seconds:.2f} s")
    print(f"Output: {output}")
    print(LINE, flush=True)
    time.sleep(PAUSE_SECONDS)


parser = argparse.ArgumentParser()
parser.add_argument("--name", default="", help="added to the session name, e.g. demo")
parser.add_argument("--notes", default="", help="what is recorded")
parser.add_argument("--session", help="an existing session, no recording")
args = parser.parse_args()

if args.session:
    name = args.session
else:
    name = session.next_session_name(config.raw_dir(), args.name)
results = config.processed_dir() / name

print("=" * 60)
print(f"  Session: {name}")
print(f"  Results: {results}")
print("=" * 60)
start_all = time.time()

if not args.session:
    run(1, "Recording the 4 cameras and finding the flash",
        ["uv", "run", "python", "scripts/capture/run.py", "--folder", name, "--notes", args.notes, "--yes"],
        f"{config.raw_dir() / name}/cam1..4.mp4, session.yaml", show_text=True)
run(2, "Finding the car in every frame (YOLO)",
    ["uv", "run", "python", "scripts/detection/detect_car.py", "--session", name],
    "detections/cam1..4.csv")
run(3, "Converting pixels to metres",
    ["uv", "run", "python", "scripts/fusion/detections_to_world.py", "--session", name],
    "world/cam1..4.csv")
run(4, "Fusing the 4 cameras into one path",
    ["uv", "run", "python", "scripts/fusion/fuse_session.py", "--session", name],
    "fused.csv, laps/lapN/fused.csv")
run(5, "Drawing the track maps",
    ["uv", "run", "python", "scripts/fusion/plot_fused.py", "--session", name],
    "fused_check.png, fused_laps.png, laps/lapN/fused_check.png")
run(6, "Calculating the penalties",
    ["uv", "run", "python", "scripts/penalties/score_session.py", "--session", name],
    "penalties/penalty.csv, events.csv, score.txt, track_events.png")

print(f"\n\nAll done in {time.time() - start_all:.1f} s. Score:")
print(open(results / "penalties" / "score.txt").read())