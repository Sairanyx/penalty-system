"""
Track map: the orange and white tape as lines in metres, from the calibrated cameras.

    uv run python scripts/track/make_track_map.py --session 2026-10-13_s01_track2_centre

Uses a driving session: the median of frames spread over the session removes the car.
Result: configs/track.yaml and docs/calibration/images/track_map_check.png
"""

import argparse

import cv2
import numpy as np
import yaml

from penalty_system import config
from penalty_system.calibration.geometry import Camera
from penalty_system.calibration.topview import RES, make_top_view, metres_to_pixel, pixel_to_metres

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
ORANGE = ((0, 50, 40), (25, 255, 255))      # HSV range of the orange tape (wide: the left side is darker)
WHITE = ((0, 0, 190), (180, 45, 255))       # HSV range of the white tape


def empty_frame(video, count=15):
    """Median of frames spread over the video: anything that moves (the car) disappears."""
    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames = []
    for index in np.linspace(0.1 * total, 0.9 * total, count).astype(int):   # skip the start and end
        cap.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = cap.read()
        if ok:
            frames.append(frame)
    cap.release()
    return np.median(np.array(frames), axis=0).astype(np.uint8)


def clean(mask, size):
    """Close small gaps and remove specks."""
    kernel = np.ones((size, size), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def rings_around_origin(mask):
    """Parts of the mask that go around the origin (the track does), biggest first, as separate masks."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    origin_col, origin_row = metres_to_pixel(0.0, 0.0)
    rings = []
    for i in range(1, count):
        left, top, width, height = stats[i, :4]
        if left < origin_col < left + width and top < origin_row < top + height:
            rings.append((width * height, (labels == i).astype(np.uint8) * 255))
    rings.sort(key=lambda r: r[0], reverse=True)
    return [mask for _, mask in rings]


def ring_edges(mask):
    """A ring of tape -> (outer edge, inner edge) as pixel contours."""
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    outer = max(contours, key=cv2.contourArea)
    holes = [c for c, h in zip(contours, hierarchy[0]) if h[3] != -1]     # contours inside another one
    inner = max(holes, key=cv2.contourArea)
    return outer.reshape(-1, 2), inner.reshape(-1, 2)


def to_metres(contour):
    """Pixel contour -> list of [x, y] in metres, about one point per cm."""
    simple = cv2.approxPolyDP(contour.reshape(-1, 1, 2).astype(np.int32), 1.0, True).reshape(-1, 2)
    x, y = pixel_to_metres(simple[:, 0], simple[:, 1])
    return [[round(float(a), 4), round(float(b), 4)] for a, b in zip(x, y)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="a driving session, e.g. 2026-10-13_s01_track2_centre")
    args = parser.parse_args()

    raw = config.raw_dir(config.load_config())
    cameras = {cam: Camera(cam) for cam in CAMERAS}
    frames = {cam: empty_frame(raw / args.session / f"{cam}.mp4") for cam in CAMERAS}
    top = make_top_view(frames, cameras)
    hsv = cv2.cvtColor(top, cv2.COLOR_BGR2HSV)

    # orange: two rings around the origin, the bigger one is the outer boundary
    orange = clean(cv2.inRange(hsv, *ORANGE), 41)   # 41 px = 20 cm, bridges the gaps where cameras join
    rings = rings_around_origin(orange)[:2]
    outer_out, outer_track = ring_edges(rings[0])        # outside edge, track side edge
    inner_track, inner_in = ring_edges(rings[1])         # track side edge, infield edge

    # white: only on the mats, inside the outside edge of the outer orange tape (the room floor is white too)
    mats = np.zeros_like(orange)
    cv2.drawContours(mats, [outer_out.reshape(-1, 1, 2)], -1, 255, -1)
    white = cv2.inRange(hsv, *WHITE) & mats
    white = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))   # remove specks
    # thicken the line by the same amount on both sides: closes small gaps where cameras join,
    # and the middle of the thick band is still the middle of the tape
    white = cv2.dilate(white, np.ones((61, 61), np.uint8))
    white_out, white_in = ring_edges(rings_around_origin(white)[0])
    # centre line: half way between the two edges of the white tape
    nearest = [white_in[np.argmin(np.sum((white_in - p) ** 2, axis=1))] for p in white_out]
    centre = ((white_out + np.array(nearest)) / 2).astype(np.int32)

    track = {
        "units": "metres",
        "source": f"{args.session}, calibrated top view, {RES * 1000:.0f} mm per pixel",
        "outer_boundary": {"outside_edge": to_metres(outer_out), "track_edge": to_metres(outer_track)},
        "inner_boundary": {"track_edge": to_metres(inner_track), "infield_edge": to_metres(inner_in)},
        "centre_line": to_metres(centre),
    }
    with open(config.PROJECT_ROOT / "configs" / "track.yaml", "w") as f:
        yaml.safe_dump(track, f, sort_keys=False, default_flow_style=None)

    # check image: the lines drawn back on the top view
    check = top.copy()
    for points, colour in [(track["outer_boundary"]["track_edge"], (0, 0, 255)),
                           (track["inner_boundary"]["track_edge"], (0, 0, 255)),
                           (track["outer_boundary"]["outside_edge"], (255, 0, 255)),
                           (track["inner_boundary"]["infield_edge"], (255, 0, 255)),
                           (track["centre_line"], (0, 255, 0))]:
        p = np.array(points)
        cols, rows = metres_to_pixel(p[:, 0], p[:, 1])
        cv2.polylines(check, [np.column_stack([cols, rows]).astype(np.int32)], True, colour, 2)
    cv2.imwrite(str(config.PROJECT_ROOT / "docs" / "calibration" / "images" / "track_map_check.png"), check)
    print("Saved configs/track.yaml and docs/calibration/images/track_map_check.png")
    for name in ["outer_boundary", "inner_boundary"]:
        for edge, points in track[name].items():
            print(f"  {name} {edge}: {len(points)} points")
    print(f"  centre_line: {len(track['centre_line'])} points")


if __name__ == "__main__":
    main()
