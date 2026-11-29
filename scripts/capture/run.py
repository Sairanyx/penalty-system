"""
Whole pipeline in one command:
    record -> find flash -> (manual fix if unsure) -> verify -> save -> cut frames

Result: data/raw/<run>/cam1..4.mp4 + session.yaml, data/processed/<run>/training/all/<cam>/*.jpg + frames.csv (only with --extract)

    python scripts/capture/run.py --notes "5 laps" --duration 300       # with cameras
    python scripts/capture/run.py --folder test_3 --notes "..."         # record into data/raw/test_3
    python scripts/capture/run.py --import /path/to/vids                # NO cameras: videos -> new run
    python scripts/capture/run.py --session 2026-10-12_s01               # run already in data/raw
    python scripts/capture/run.py --session 2026-10-12_s01 --manual      # pick flash frames by hand
    python scripts/capture/run.py --session 2026-10-12_s01 --from verify # re-check saved flash frames
    python scripts/capture/run.py --session 2026-10-12_s01 --from extract  # only cut frames
    add --yes       to skip verification when all flashes were found confidently
    add --extract   to also cut jpg frames (only needed for annotation, detect_car.py reads the videos)

If the auto-detector is unsure about a camera you get a prompt in the terminal
(pick a candidate / manual / skip). Manual opens a window where every camera
has its own frame position.
"""

import argparse
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from penalty_system import config
from penalty_system.capture import manual, pipeline, session

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="  %(message)s")      # short and indented, like the steps in run_all.py
log = logging.getLogger("run")


def ask_unsure(cam: str, cands: list[dict]):
    """Terminal prompt for one unsure camera -> ("pick", frame) | ("manual", None) | ("skip", None)."""
    print(f"\n  {cam}: " + ("UNSURE" if cands else "nothing found"))
    for i, x in enumerate(cands, 1):
        print(f"    [{i}] frame {x['frame']} ({x['ms'] / 1000:.2f}s, score {x['score'] * 100:.2f})")
    hint = f"[1-{len(cands)}] pick  [Enter] = 1  " if cands else ""
    hint += "[m] manual  [s] skip camera  [q] abort"
    while True:
        a = input(f"    {hint}: ").strip().lower()
        if a == "" and cands:
            return "pick", cands[0]["frame"]
        if a.isdigit() and 1 <= int(a) <= len(cands):
            return "pick", cands[int(a) - 1]["frame"]
        if a == "m":
            return "manual", None
        if a == "s":
            return "skip", None
        if a == "q":
            raise SystemExit(1)


def run_editor(sdir, cams, start, preset, cand_frames, active=None):
    """Open the editor; on cancel ask whether to retry. Returns frames or None (= abort)."""
    while True:
        res = manual.edit_flash(sdir, cams, start=start, preset=preset,
                                candidates=cand_frames, active=active)
        if res is not None:
            return res
        if not sys.stdin.isatty():             # started from the app: closing the window means abort
            return None
        if input("Editor cancelled. [r] retry / [q] abort: ").strip().lower() != "r":
            return None


def collect_frames(cfg, sdir, cams, args):
    """Auto-detect + terminal prompts + manual editor. Returns (frames, interactive) or (None, _)."""
    saved = {c: f for c, f in (session.read_session(sdir).get("flash_frames") or {}).items() if c in cams}
    cands, picked, manual_cams = {}, {}, []
    interactive = False

    if args.manual:
        manual_cams, interactive, preset = list(cams), True, dict(saved)
    else:
        print(f"  Searching the flash in {len(cams)} videos...")
        search_start = time.time()
        sure, cands = pipeline.detect_flash(cfg, sdir, args.window, args.mode)
        print()
        print(f"  Flash search took {time.time() - search_start:.1f} s\n")
        picked.update(sure)
        for c in cams:
            if c in sure:
                print(f"  {c}: flash at frame {sure[c]}")
        for c in cams:
            if c in sure:
                continue
            frame = pipeline.pick_by_time(sdir, sure, cands, c)
            if frame is not None:
                picked[c] = frame
                print(f"  {c}: flash at frame {frame} (was unsure, picked by time: it matches the other cameras)")
                continue
            interactive = True
            if not sys.stdin.isatty():         # started from the app: no terminal to type in, so open the window
                print(f"  {c}: flash unsure, opening the window to pick it")
                manual_cams.append(c)
                continue
            kind, fr = ask_unsure(c, cands.get(c, []))
            if kind == "pick":
                picked[c] = fr
            elif kind == "manual":
                manual_cams.append(c)
        preset = dict(picked)

    cand_frames = {c: [x["frame"] for x in v] for c, v in cands.items()}
    if manual_cams:
        in_editor = sorted(set(picked) | set(manual_cams))
        start = {c: preset[c] if c in preset else (cand_frames[c][0] if cand_frames.get(c) else 0)
                 for c in in_editor}
        res = run_editor(sdir, in_editor, start, preset, cand_frames, active=manual_cams[0])
        if res is None:
            return None, interactive
        picked = res
    return picked, interactive


def print_sync(sync):
    """How close together the cameras saw the flash, measured with the laptop clock."""
    if sync is None:
        print("\n  Sync check: not available for imported videos")
        return
    print(f"\n  Sync check: the cameras saw the flash within {sync['spread_ms']:.0f} ms of each other")
    for cam in sorted(sync["offsets_ms"]):
        print(f"    {cam}  {sync['offsets_ms'][cam]:+.0f} ms")
    if sync["ok"]:
        print("  OK")
    else:
        print("  WARNING: one camera is far off, its flash frame is probably wrong")


def play(name):
    """Open playback.py for a session in a subprocess and wait until it is closed."""
    subprocess.run([sys.executable, str(Path(__file__).with_name("playback.py")), "--session", name])


def do_extract(cfg, sdir, args) -> int:
    """Cut jpg/png frames for a session and print where they went. Returns 0 on success, 1 on failure."""
    res = pipeline.extract_session(cfg, sdir, fps=args.fps, fmt=args.fmt,
                                   skip_after_s=args.skip_after, overwrite=args.overwrite)
    if res is None:
        return 1
    print(f"\n  Frames: {config.processed_dir(cfg) / sdir.name / 'training' / 'all'}  "
          + ", ".join(f"{c}: {len(r)}" for c, r in res.items()))
    return 0


def main() -> int:
    """Run the pipeline: record/import/open a run, find and verify flash frames, save, optionally cut frames.

    Returns 0 on success, 1 on error or abort.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", help="process a run already in data/raw (skips recording)")
    ap.add_argument("--import", dest="import_files", nargs="+", metavar="PATH",
                    help="no cameras: create a NEW run from these video files / folder (-> cam1..camN)")
    ap.add_argument("--from", dest="start", choices=["flash", "verify", "extract"], default="flash",
                    help="with --session: start at flash search (default), at verification of saved "
                         "flash frames, or only cut frames")
    ap.add_argument("--manual", action="store_true", help="skip auto-detect, pick all frames by hand")
    ap.add_argument("--yes", action="store_true",
                    help="no verification if all flashes were found confidently and the sync check passes")
    ap.add_argument("--extract", action="store_true",
                    help="also cut jpg frames, only needed for annotation (detect_car.py reads the videos)")
    ap.add_argument("--fps", type=float, help="frames per second to cut (default: config frames.fps or 5)")
    ap.add_argument("--fmt", choices=["jpg", "png"], help="image format (default: config or jpg)")
    ap.add_argument("--skip-after", type=float, help="seconds after the flash to start cutting (default 0)")
    ap.add_argument("--overwrite", action="store_true", help="re-write existing images")
    ap.add_argument("--folder", default="", help="exact name of the new run folder, e.g. test_3 "
                                                 "(record / import; default <date>_sNN)")
    ap.add_argument("--name", default="", help="suffix added to the default folder name (<date>_sNN_<name>)")
    ap.add_argument("--notes", default="", help="what is recorded")
    ap.add_argument("--duration", type=float, help="stop recording after N seconds")
    ap.add_argument("--cams", nargs="+", help="only these cameras, e.g. cam1 cam2")
    ap.add_argument("--window", type=float, help="seconds from the start to search for the flash")
    ap.add_argument("--mode", choices=["torch", "lights"], help="flash mode (default from config)")
    args = ap.parse_args()

    cfg = config.load_config()

    # 1. record / import / existing run
    if args.import_files:
        sdir = pipeline.import_session(cfg, args.import_files, args.name, args.notes, args.folder)
        if sdir is None:
            return 1
    elif args.session:
        sdir = config.raw_dir(cfg) / args.session
        if not sdir.is_dir():
            log.error("No such session: %s", sdir)
            return 1
    else:
        sdir, ok = pipeline.record_session(cfg, args.name, args.notes, args.duration, args.cams, args.folder)
        if sdir is None:
            return 1
        if not ok:
            log.error("Recording finished with errors. Check the files, then continue with:\n"
                      "  python scripts/capture/run.py --session %s", sdir.name)
            return 1
    name = sdir.name
    cams = [v.stem for v in sorted(sdir.glob("cam*.mp4"))]
    if not cams:
        log.error("No cam*.mp4 in %s", sdir)
        return 1

    if args.session and args.start == "extract":
        return do_extract(cfg, sdir, args)

    # 2. flash frames
    if args.session and args.start == "verify":
        frames = {c: f for c, f in (session.read_session(sdir).get("flash_frames") or {}).items() if c in cams}
        if not frames:
            log.error("No flash_frames in session.yaml - run without --from verify first")
            return 1
        interactive = True
    else:
        frames, interactive = collect_frames(cfg, sdir, cams, args)
        if not frames:
            log.error("No flash frames chosen, nothing saved")
            return 1

    # 3. sanity check + verify
    last_checked = None
    while True:
        if frames != last_checked:                 # only check again when the flash frames changed
            sync = pipeline.check_sync(sdir, frames)
            print_sync(sync)
            last_checked = dict(frames)
        if args.yes and not interactive and (sync is None or sync["ok"]):
            break
        decision = manual.verify_flash(sdir, frames)
        if decision == "ok":
            break
        if decision == "quit":
            log.warning("Aborted, nothing saved")
            return 1
        if decision == "playback":
            pipeline.save_flash(sdir, frames)
            play(name)
            continue
        active = decision.split(":", 1)[1] if decision.startswith("edit:") else None
        res = run_editor(sdir, sorted(frames), dict(frames), dict(frames), {}, active=active)
        if res is None:
            log.warning("Aborted, nothing saved")
            return 1
        frames = res

    # 4. save
    ff = pipeline.save_flash(sdir, frames)
    print(f"\n  Saved to {sdir / 'session.yaml'}: {ff}")

    # 5. cut frames, only when asked for
    if not args.extract:
        return 0
    return do_extract(cfg, sdir, args)


if __name__ == "__main__":
    sys.exit(main())