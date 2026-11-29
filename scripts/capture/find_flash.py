"""
Find the sync flash in every camera and save it to session.yaml.
Replaces the old find_flash.py (same idea: most pixels getting brighter).

    python scripts/capture/find_flash.py --session 2026-10-12_s01

If one camera is unsure, look at the frames with view_frames.py and set by hand:
    python scripts/capture/find_flash.py --session ... --set cam1=120 cam2=131 cam3=118 cam4=125
"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from penalty_system import config
from penalty_system.capture import session
from penalty_system.capture.flash import find_flash, frame_time_ms

def main() -> int:
    """Detect the sync flash in every cam*.mp4 of a session and save the frames to session.yaml.

    With --set, skip detection and store the given CAM=FRAME values instead.
    Returns 0 if all cameras were saved, 1 if any were unsure or no videos were found.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--window", type=float, help="seconds from the start to search (default from config)")
    ap.add_argument("--mode", choices=["torch", "lights"], help="default from config")
    ap.add_argument("--set", nargs="+", metavar="CAM=FRAME", help="set flash frames by hand")
    args = ap.parse_args()

    cfg = config.load_config()
    sdir = config.raw_dir(cfg) / args.session
    videos = sorted(sdir.glob("cam*.mp4"))
    if not videos:
        print(f"No cam*.mp4 in {sdir}")
        return 1

    if args.set:
        frames = {}
        for item in args.set:
            cam, _, fr = item.partition("=")
            frames[cam] = int(fr)
        meta = session.read_session(sdir)
        ff = dict(meta.get("flash_frames") or {})
        fm = dict(meta.get("flash_ms") or {})
        for cam, fr in frames.items():
            ff[cam] = fr
            fm[cam] = frame_time_ms(sdir / f"{cam}.mp4", fr)
        session.update_session(sdir, flash_frames=ff, flash_ms=fm)
        print("Saved:", ff)
        return 0

    fc = cfg["flash"]
    window = args.window or fc["search_window_s"]
    mode = args.mode or fc["mode"]
    print(f"Searching the first {window:.0f}s of {len(videos)} videos (mode: {mode})...")
    with ThreadPoolExecutor(len(videos)) as ex:
        results = list(ex.map(lambda v: find_flash(v, window, mode, fc["rise_threshold"], fc["bright_level"]),
                              videos))

    meta = session.read_session(sdir)
    ff, fm = dict(meta.get("flash_frames") or {}), dict(meta.get("flash_ms") or {})
    unsure = []
    for v, r in zip(videos, results):
        cam, c = v.stem, r["candidates"]
        listing = ", ".join(f"frame {x['frame']} ({x['ms'] / 1000:.2f}s, score {x['score'] * 100:.2f})" for x in c)
        if not c:
            print(f"{cam}: nothing found")
            unsure.append(cam)
        elif len(c) > 1 and c[0]["score"] < fc["min_ratio"] * c[1]["score"]:
            print(f"{cam}: UNSURE -> {listing}")      
            unsure.append(cam)
        else:
            ff[cam], fm[cam] = c[0]["frame"], c[0]["ms"]
            print(f"{cam}: frame {c[0]['frame']} ({c[0]['ms'] / 1000:.2f}s)" + (f"   [others: {listing}]" if len(c) > 1 else ""))
    session.update_session(sdir, flash_frames=ff or None, flash_ms=fm or None)
    print("Saved to", sdir / "session.yaml")
    if unsure:
        print("\nNOT SAVED for:", ", ".join(unsure),
              "\nLook at the candidates with view_frames.py, then set by hand:"
              f"\n  python scripts/capture/view_frames.py --session {args.session} --frame <N>"
              f"\n  python scripts/capture/find_flash.py --session {args.session} --set cam1=<frame> ...")
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
