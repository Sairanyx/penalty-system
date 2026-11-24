"""
The whole pipeline in one command. Run it from the repo folder.

    uv run python scripts/run_all.py --name demo --notes "3 laps"
    uv run python scripts/run_all.py --session 2026-11-17_s01_demo     skip recording if already done
    uv run python scripts/run_all.py --session 2026-11-17_s01_demo --from 4     only redo steps 4 to 6

Old results are never overwritten: they are renamed to <session>_old_<date>_<time>. Use --overwrite to replace them.
    
    """

import argparse
import subprocess
import sys
import time

from penalty_system import config
from penalty_system.capture import session

PAUSE_SECONDS = 3        # a short wait after each step so people watching can read it
LINE = "-" * 60
# tape orange and bold for the step titles, only in a real terminal (the app shows plain text)
ORANGE = ""
RESET = ""
if sys.stdout.isatty():
    ORANGE = "\033[1;38;2;243;140;92m"     # bold, colour #F38C5C
    RESET = "\033[0m"
processing_times = []    # seconds of the steps that are only processing, no waiting for you

def run(number, title, command, output, show_text=False, show_time=True):
    """Run one step: its title, its progress bars, how long it took and where the results are."""
    if number < args.start_step:
        return                                  # skipped, see --from
    print(f"\n\n{ORANGE}Step {number} of 6: {title}{RESET}", flush=True)
    start = time.time()
    if show_text:
        subprocess.run(command, check=True)
    else:
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)   # hide the script's text, the bars still show
    seconds = time.time() - start
    if show_time:
        print(f"Done in {seconds:.2f} s")
        processing_times.append(seconds)
    else:
        print("Done (the recording and flash search times are above, your waiting time is not counted)")
    print(f"Output: {output}")
    print(LINE, flush=True)
    time.sleep(PAUSE_SECONDS)


parser = argparse.ArgumentParser()
parser.add_argument("--name", default="", help="added to the session name, e.g. demo")
parser.add_argument("--notes", default="", help="what is recorded")
parser.add_argument("--session", help="an existing session, no recording")
parser.add_argument("--from", dest="start_step", type=int, default=1, help="start at this step, e.g. 4 to redo fusion, pictures and penalties")
parser.add_argument("--overwrite", action="store_true", help="replace the old results instead of keeping them")
args = parser.parse_args()

if args.session:
    name = args.session
else:
    name = session.next_session_name(config.raw_dir(), args.name)
results = config.processed_dir() / name

print("=" * 60)
print(f"{ORANGE}  Session: {name}{RESET}")
print(f"  Results: {results}")
print("=" * 60)

# keeps the old results: rename their folder, so this run starts in an empty one
if results.exists() and args.start_step <= 2 and not args.overwrite:
    old = results.parent / f"{name}_old_{time.strftime('%Y-%m-%d_%H%M')}"
    results.rename(old)
    if (old / "live").exists():                     # the live maps belong to this recording, keep them with it
        results.mkdir(parents=True)
        (old / "live").rename(results / "live")
    if len(list(old.iterdir())) == 0:               # only live was there, nothing old to keep
        old.rmdir()
    else:
        print(f"  Old results kept in: {old}")

if not args.session:
    run(1, "Recording the 4 cameras and finding the flash",
        ["uv", "run", "python", "scripts/capture/run.py", "--folder", name, "--notes", args.notes, "--yes"],
        f"{config.raw_dir() / name}/cam1..4.mp4, session.yaml", show_text=True, show_time=False)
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

print(f"\n\nAll done. Processing took {sum(processing_times):.1f} s. Score:")
print(open(results / "penalties" / "score.txt").read())