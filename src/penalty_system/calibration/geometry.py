"""Pixel -> world (metres on the floor) for a calibrated camera.
Uses configs/calibration/<cam>_lens.yaml and <cam>_pose.yaml."""

import cv2
import numpy as np
import yaml

from penalty_system.config import PROJECT_ROOT


class Camera:
    """One calibrated camera: its lens and where it hangs, to turn its pixels into floor positions."""
    def __init__(self, cam):
        """Load the lens and pose files of this camera, for example cam1."""
        folder = PROJECT_ROOT / "configs" / "calibration"
        with open(folder / f"{cam}_lens.yaml") as f:
            lens = yaml.safe_load(f)
        with open(folder / f"{cam}_pose.yaml") as f:
            pose = yaml.safe_load(f)
        self.name = cam
        self.camera_matrix = np.array(lens["camera_matrix"])
        self.distortion = np.array(lens["distortion"])
        self.rvec = np.array(pose["rvec"])
        self.tvec = np.array(pose["tvec"])
        self.rotation, _ = cv2.Rodrigues(self.rvec)
        self.position = (-self.rotation.T @ self.tvec).flatten()

    def pixel_to_world(self, pixels, height=0.0):
        """Pixels (N x 2) -> world points (N x 3) on the flat plane at `height` metres above the floor."""
        pixels = np.asarray(pixels, dtype=np.float64).reshape(-1, 1, 2)
        # remove the lens bending: pixel -> direction in front of the camera
        normalised = cv2.undistortPoints(pixels, self.camera_matrix, self.distortion).reshape(-1, 2)
        rays = np.column_stack([normalised, np.ones(len(normalised))]) @ self.rotation   # into world directions
        # follow each ray from the camera until it reaches the height
        steps = (height - self.position[2]) / rays[:, 2]
        return self.position + steps[:, None] * rays

    def world_to_pixel(self, points):
        """World points (N x 3) -> pixels (N x 2). Useful to draw things on the image."""
        pixels, _ = cv2.projectPoints(np.asarray(points, dtype=np.float64), self.rvec, self.tvec,
                                      self.camera_matrix, self.distortion)
        return pixels.reshape(-1, 2)
