"""
This opens and plays a video of the ChArUco board and it shows which corners it found
This is a test/check we do before calibrating
This is run from the repo root with:
    uv run python scripts/calibration/detect_baord.py

    to quit press q and to pause press space
"""

import cv2

from penalty_system.calibration.board import load_board, max_corners, find_corners

# This is the video it will check
VIDEO_PATH = "data/incoming/cam1_board.mp4"

# 