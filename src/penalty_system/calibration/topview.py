"""Top view of the floor made from the calibrated cameras, in metres.

Every top view pixel is one floor spot. It gets its colour from the camera
that sees that spot closest to the middle of its image (the best view)."""

import numpy as np
import cv2

RES = 0.005                    # metres per top view pixel (5 mm)
X_RANGE = (-2.6, 2.6)          # floor area shown, metres
Y_RANGE = (-3.9, 2.4)


def grid():
    """x and y (metres) of every top view pixel. Row 0 is the +y end (cam1/cam2)."""
    xs = np.arange(X_RANGE[0], X_RANGE[1], RES)
    ys = np.arange(Y_RANGE[1], Y_RANGE[0], -RES)
    return np.meshgrid(xs, ys)


def pixel_to_metres(cols, rows):
    """Top view pixel positions -> floor x, y in metres."""
    return X_RANGE[0] + np.asarray(cols) * RES, Y_RANGE[1] - np.asarray(rows) * RES


def metres_to_pixel(x, y):
    """Floor x, y in metres -> top view pixel positions, the opposite of pixel_to_metres."""
    return (np.asarray(x) - X_RANGE[0]) / RES, (Y_RANGE[1] - np.asarray(y)) / RES


def make_top_view(frames, cameras):
    """frames: {cam: image}, cameras: {cam: Camera}. Returns the top view image."""
    X, Y = grid()
    floor = np.column_stack([X.ravel(), Y.ravel(), np.zeros(X.size)])
    out = np.zeros(X.shape + (3,), np.uint8)
    best = np.full(X.shape, np.inf)

    for name, cam in cameras.items():
        frame = frames[name]
        h, w = frame.shape[:2]
        pix = cam.world_to_pixel(floor).reshape(X.shape + (2,)).astype(np.float32)
        image = cv2.remap(frame, pix[..., 0], pix[..., 1], cv2.INTER_LINEAR)

        # the floor spot must be in front of the camera
        in_front = (((floor - cam.position) @ cam.rotation.T)[:, 2] > 0).reshape(X.shape)
        # 0 = image centre, 1 = image edge
        off_centre = np.maximum(np.abs(pix[..., 0] - w / 2) / (w / 2), np.abs(pix[..., 1] - h / 2) / (h / 2))

        use = in_front & (off_centre < 0.95) & (off_centre < best)
        out[use] = image[use]
        best[use] = off_centre[use]
    return out


def merge_masks(masks, cameras, blur=4, threshold=0.25):
    """masks: {cam: 0/255 mask in camera pixels}. Returns a 0/255 top view mask where every
    camera that sees a spot gets a vote, not just the best one. Cameras count more near
    their image centre, so where two cameras meet the result blends from one to the other
    instead of jumping. The blur lets two slightly shifted lines average into one in between."""
    X, Y = grid()
    floor = np.column_stack([X.ravel(), Y.ravel(), np.zeros(X.size)])
    votes = np.zeros(X.shape)
    weights = np.zeros(X.shape)

    for name, cam in cameras.items():
        mask = masks[name]
        h, w = mask.shape[:2]
        pix = cam.world_to_pixel(floor).reshape(X.shape + (2,)).astype(np.float32)
        seen = cv2.remap(mask, pix[..., 0], pix[..., 1], cv2.INTER_LINEAR).astype(np.float64) / 255
        seen = cv2.GaussianBlur(seen, (0, 0), blur)

        in_front = (((floor - cam.position) @ cam.rotation.T)[:, 2] > 0).reshape(X.shape)
        off_centre = np.maximum(np.abs(pix[..., 0] - w / 2) / (w / 2), np.abs(pix[..., 1] - h / 2) / (h / 2))
        # 0 at the image edge. To the power 4 so a camera far from its centre (blurry, small) barely counts
        weight = np.where(in_front & (off_centre < 0.95), 0.95 - off_centre, 0) ** 4

        votes += weight * seen
        weights += weight
    share = votes / np.maximum(weights, 1e-9)
    return ((share > threshold) & (weights > 0)).astype(np.uint8) * 255
