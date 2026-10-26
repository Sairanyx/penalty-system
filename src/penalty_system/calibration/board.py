""" This is for the ChArUco board that is used for the lens calibration 
and is built from the configs/markers.yaml mainly where the board's dimensions
are specified.
"""

import cv2

from penalty_system.config import load_config


def load_board(name="charuco_board"):
    """This returns the (board, detector) for the board called
    name in the markers.yaml"""
    cfg = load_config("markers")[name]
    aruco = cv2.aruco
    dictionary = aruco.getPredefinedDictionary(getattr(aruco, cfg["dictionary"]))
    board = aruco.CharucoBoard(tuple(cfg["squares"]), cfg["square_size_m"], cfg["marker_size_m"], dictionary)

    # allow small markers (board far away or flat on the floor), default ignores
    # markers smaller than 3% of the image
    params = aruco.DetectorParameters()
    params.minMarkerPerimeterRate = 0.005
    params.cornerRefinementMethod = aruco.CORNER_REFINE_SUBPIX

    detector = aruco.CharucoDetector(board, aruco.CharucoParameters(), params)
    return board, detector


def max_corners(board):
    """Here we set the number of inner chessboard corners for the board
    It would be (12-1) x (9-1) = 88 """
    cols, rows = board.getChessboardSize()
    return (cols - 1) * (rows - 1)


def find_corners(detector, frame, scale=2):
    """This finds the board in each frame. It returns (corners, ids) or
    (None, None) if not found.
    The frame is enlarged `scale` times first, which helps with small markers."""
    big = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    corners, ids, _, _ = detector.detectBoard(big)
    if ids is None:
        return None, None
    # back to the original pixel size, and OpenCV 5 gives (N, 2) but drawing and calibration expect (N, 1, 2)
    return corners.reshape(-1, 1, 2) / scale, ids