"""
Position and angle (pose) of every camera, from the board lying on the floor.
Uses the lens calibration (configs/calibration/<cam>_lens.yaml) and the tape
measurements (configs/floor_points.yaml).

    uv run python scripts/calibration/calibrate_pose.py

Result: configs/calibration/<cam>_pose.yaml
"""

from datetime import date

import cv2
import numpy as np
import yaml

from penalty_system import config
from penalty_system.calibration.board import find_corners, load_board
from penalty_system.calibration.floor import board_to_world, placements

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
STEP = 10          # look at every 10th frame, the board does not move
MIN_CORNERS = 6    # a placement is only used if the camera sees at least this many corners
MAX_OFF_CM = 6.0   # a placement that lands further than this from its tape position is dropped (as long as 3 are left).
                   # Only for real measuring slips: dropping 3 to 5 cm ones made the cameras agree less (tested 2026-10-26)


def load_lens(cam):
    """The camera matrix and lens distortion of one camera, from its lens calibration file."""
    with open(config.PROJECT_ROOT / "configs" / "calibration" / f"{cam}_lens.yaml") as f:
        lens = yaml.safe_load(f)
    return np.array(lens["camera_matrix"]), np.array(lens["distortion"])


def best_view(video, board, detector):
    """The frame with the most board corners. Returns (board points, image points) or None."""
    best = None
    best_count = 0
    cap = cv2.VideoCapture(str(video))
    index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        index += 1
        if index % STEP != 0:
            continue
        corners, ids = find_corners(detector, frame)
        if ids is not None and len(ids) > best_count:
            best_count = len(ids)
            best = board.matchImagePoints(corners, ids)
    cap.release()
    if best_count < MIN_CORNERS:
        return None
    return best


def solve(world_points, image_points, camera_matrix, distortion):
    """Camera pose from all placements. Returns rvec, tvec, overall error and error per placement (px)."""
    world = np.vstack(world_points).astype(np.float64)
    image = np.vstack(image_points).astype(np.float64)

    # Where the camera has to be to see these floor points at these pixels
    ok, rvec, tvec = cv2.solvePnP(world, image, camera_matrix, distortion, flags=cv2.SOLVEPNP_SQPNP)
    rvec, tvec = cv2.solvePnPRefineLM(world, image, camera_matrix, distortion, rvec, tvec)

    def rms(w, i):
        """How many pixels the measured points are off from where the pose puts them, on average."""
        projected, _ = cv2.projectPoints(w.astype(np.float64), rvec, tvec, camera_matrix, distortion)
        return float(np.sqrt(np.mean(np.sum((projected.reshape(-1, 2) - i) ** 2, axis=1))))

    per_placement = [rms(w, i) for w, i in zip(world_points, image_points)]
    return rvec, tvec, rms(world, image), per_placement


def off_cm(world_points, image_points, camera_matrix, distortion):
    """For every placement: solve the pose WITHOUT it, then see where its corners land on the floor.
    Returns how far (cm) that is from where the tape measure put them.
    Done in cm and not px, because a board close to the camera has many px per cm."""
    result = []
    for k in range(len(world_points)):
        others_w = world_points[:k] + world_points[k + 1:]
        others_i = image_points[:k] + image_points[k + 1:]
        rvec, tvec, _, _ = solve(others_w, others_i, camera_matrix, distortion)
        rotation, _ = cv2.Rodrigues(rvec)
        position = (-rotation.T @ tvec).flatten()
        normalised = cv2.undistortPoints(image_points[k].reshape(-1, 1, 2), camera_matrix, distortion).reshape(-1, 2)
        rays = np.column_stack([normalised, np.ones(len(normalised))]) @ rotation
        on_floor = position + (-position[2] / rays[:, 2])[:, None] * rays
        result.append(float(np.hypot(*(on_floor[:, :2] - world_points[k][:, :2]).mean(axis=0))) * 100)
    return result


def main():
    """Work out where each camera hangs from the board on the floor points, and save its pose."""
    board, detector = load_board()
    floor = config.load_config("floor_points")
    places = placements(floor)
    raw = config.raw_dir(config.load_config())

    for cam in CAMERAS:
        camera_matrix, distortion = load_lens(cam)
        world_points, image_points, used = [], [], []

        for p, (corner, u, n) in places.items():
            videos = sorted(raw.glob(f"*_floor_board_{p}/{cam}.mp4"))
            if not videos:
                continue
            view = best_view(videos[0], board, detector)
            if view is None:
                continue
            on_board, in_image = view
            world_points.append(board_to_world(on_board.reshape(-1, 3), corner, u, n))
            image_points.append(in_image.reshape(-1, 2))
            used.append(f"{p} ({len(on_board)})")

        # while one placement disagrees with the others by more than MAX_OFF_CM, drop it (a tape measuring slip)
        dropped = []
        while len(used) > 3:
            off = off_cm(world_points, image_points, camera_matrix, distortion)
            worst = int(np.argmax(off))
            if off[worst] <= MAX_OFF_CM:
                break
            dropped.append(f"{used[worst]} {off[worst]:.1f}cm")
            del world_points[worst], image_points[worst], used[worst]
        rvec, tvec, error, _ = solve(world_points, image_points, camera_matrix, distortion)
        world = np.vstack(world_points)
        rotation, _ = cv2.Rodrigues(rvec)
        position = (-rotation.T @ tvec).flatten()     # camera position in the world

        print(f"{cam}: placements {', '.join(used)} | dropped {', '.join(dropped) or 'none'} | "
              f"error {error:.2f} px | camera at x {position[0]:.2f} y {position[1]:.2f} height {position[2]:.2f} m")

        result = {
            "camera": cam,
            "date": date.today().isoformat(),
            "placements_used": used,
            "placements_dropped": dropped,
            "points_used": len(world),
            "reprojection_error_px": round(float(error), 3),
            "rvec": rvec.flatten().tolist(),
            "tvec": tvec.flatten().tolist(),
            "camera_position_m": position.round(4).tolist(),
        }
        with open(config.PROJECT_ROOT / "configs" / "calibration" / f"{cam}_pose.yaml", "w") as f:
            yaml.safe_dump(result, f, sort_keys=False)


if __name__ == "__main__":
    main()
