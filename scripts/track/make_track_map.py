"""
Track map: the orange and white tape as lines in metres, from the calibrated cameras.

    uv run python scripts/track/make_track_map.py --session 2026-10-26_s01_empty_track

Best with a recording of the empty track. With a driving session the median of frames
spread over the session removes the car.
Result: configs/track.yaml and docs/calibration/images/track_map_check.png
"""

import argparse

import cv2
import numpy as np
import yaml

from penalty_system import config
from penalty_system.calibration.geometry import Camera
from penalty_system.calibration.topview import RES, make_top_view, merge_masks, metres_to_pixel, pixel_to_metres

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
ORANGE_HUE = 25        # hue 0 to 25 counts as orange (OpenCV hue goes to 180)
ORANGE_RISE = 35       # the tape must be this much more saturated than the floor around it
WHITE = ((0, 0, 190), (180, 45, 255))     # HSV range of the white tape
GROW = 10              # px (5 cm): lines are thickened by this to close gaps where cameras join
SMOOTH = 61            # px (30 cm): the white line is averaged over this length to remove the camera seam steps
SMOOTH_ORANGE = 21     # px (10 cm): less for the orange edges, more would cut the tight corners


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


def orange_mask(frame):
    """Orange tape in one camera image: clearly more orange than the floor right around it.
    Done per camera because every camera sees the colours a little differently."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    orangeness = np.where(hsv[..., 0] <= ORANGE_HUE, hsv[..., 1], 0).astype(np.uint8)
    around = cv2.medianBlur(orangeness, 101)                 # how orange the area around each pixel is
    mask = ((orangeness.astype(np.int16) - around) > ORANGE_RISE).astype(np.uint8) * 255
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))   # remove specks and thin streaks


def remove_small(mask, min_area=400):
    """Drop blobs smaller than min_area pixels (100 cm2), e.g. beige specks on the mat edges.
    Without this the thickening glues them onto the tape."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    keep = np.zeros(count, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= min_area
    return keep[labels].astype(np.uint8) * 255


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


def disc(radius):
    """A round brush of this radius in pixels, to grow or shrink masks evenly."""
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))


def ring_edges(mask):
    """A ring of tape that was thickened by GROW -> (outer edge, inner edge) of the real tape.
    Both edges are moved back by GROW, so they sit where the tape edges really are."""
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    outer = max(contours, key=cv2.contourArea)
    holes = [c for c, h in zip(contours, hierarchy[0]) if h[3] != -1]     # contours inside another one
    inner = max(holes, key=cv2.contourArea)

    outside = np.zeros_like(mask)
    cv2.drawContours(outside, [outer], -1, 255, -1)
    hole = np.zeros_like(mask)
    cv2.drawContours(hole, [inner], -1, 255, -1)
    outside = cv2.erode(outside, disc(GROW))      # outer edge back inwards
    hole = cv2.dilate(hole, disc(GROW))           # inner edge back outwards

    outer = max(cv2.findContours(outside, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    inner = max(cv2.findContours(hole, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    return outer.reshape(-1, 2), inner.reshape(-1, 2)


def smooth(contour, window=SMOOTH):
    """Average every point with its neighbours along the closed line.
    Turns the 2 to 5 cm steps where two cameras meet into gentle curves."""
    points = contour.astype(np.float64)
    half = window // 2
    padded = np.concatenate([points[-half:], points, points[:half]])   # the line is a loop, so wrap around
    kernel = np.ones(window) / window
    x = np.convolve(padded[:, 0], kernel, mode="valid")
    y = np.convolve(padded[:, 1], kernel, mode="valid")
    return np.column_stack([x, y])[:len(points)]


def to_metres(contour):
    """Pixel contour -> list of [x, y] in metres, about one point per cm."""
    simple = cv2.approxPolyDP(contour.reshape(-1, 1, 2).astype(np.float32), 1.0, True).reshape(-1, 2)
    x, y = pixel_to_metres(simple[:, 0], simple[:, 1])
    return [[round(float(a), 4), round(float(b), 4)] for a, b in zip(x, y)]


def main():
    """Find the tape and the centre line in an empty track recording and save them in configs/track.yaml."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="best an empty track recording, e.g. 2026-10-26_s01_empty_track")
    args = parser.parse_args()

    raw = config.raw_dir(config.load_config())
    cameras = {cam: Camera(cam) for cam in CAMERAS}
    frames = {cam: empty_frame(raw / args.session / f"{cam}.mp4") for cam in CAMERAS}
    top = make_top_view(frames, cameras)

    # orange: found in every camera image first, then the masks are put together in the top view
    # (Claudia's plan: every camera that sees a spot is used, not just the best one)
    orange = merge_masks({cam: orange_mask(frame) for cam, frame in frames.items()}, cameras)
    orange = cv2.dilate(remove_small(orange), disc(GROW))                # close the gaps where cameras join
    rings = rings_around_origin(orange)[:2]                  # the bigger one is the outer boundary
    outer_out, outer_track = ring_edges(rings[0])            # outside edge, track side edge
    inner_track, inner_in = ring_edges(rings[1])             # track side edge, infield edge

    # white: only on the mats, inside the outside edge of the outer orange tape (the room floor is white too)
    mats = np.zeros(top.shape[:2], np.uint8)
    cv2.drawContours(mats, [outer_out.reshape(-1, 1, 2)], -1, 255, -1)
    white = {cam: cv2.inRange(cv2.cvtColor(frame, cv2.COLOR_BGR2HSV), *WHITE) for cam, frame in frames.items()}
    white = merge_masks(white, cameras) & mats
    white = remove_small(cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)))
    white = cv2.dilate(white, disc(GROW))
    white_out, white_in = ring_edges(rings_around_origin(white)[0])
    # centre line: half way between the two edges of the white tape
    nearest = [white_in[np.argmin(np.sum((white_in - p) ** 2, axis=1))] for p in white_out]
    centre = (white_out + np.array(nearest)) / 2

    track = {
        "units": "metres",
        "source": f"{args.session}, calibrated top view, {RES * 1000:.0f} mm per pixel, smoothed over {SMOOTH * RES * 100:.0f} cm",
        "outer_boundary": {"outside_edge": to_metres(smooth(outer_out, SMOOTH_ORANGE)),
                           "track_edge": to_metres(smooth(outer_track, SMOOTH_ORANGE))},
        "inner_boundary": {"track_edge": to_metres(smooth(inner_track, SMOOTH_ORANGE)),
                           "infield_edge": to_metres(smooth(inner_in, SMOOTH_ORANGE))},
        "centre_line": to_metres(smooth(centre)),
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
