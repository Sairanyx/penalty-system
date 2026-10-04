""" This is for the ChArUco board that is used for the lens calibration 
and is built from the configs/markers.yaml mainly"""

import cv2

from penalty_system.config import load_config


def load_board(name="charuco_board"):
    """This returns the (board, detector) for the board called
    name in the markers.yaml"""
    cfg = load_config("markers")[name]
    aruco = cv2.aruco
    dictionary = aruco.getPredefinedDictionary(getattr(aruco, cfg["dictionary"]))
    board = aruco.CharucoBoard(tuple(cfg["squares"]), cfg["square_size_m"], cfg["marker_size_m"], dictionary)

    # this could be useful if the markers are found but no corners:
    # board.setLegacyPattern(True)

    detector = aruco.CharucoDetector(board)
    return board, detector


def max_corners(board):
    """Here we set the number of inner chessboard corners for the board
    It would be (9-1) x (12-1) = 88 """
    cols, rows = board.getChessboardSize()
    return (cols - 1) * (rows - 1)


def find_corners(detector, frame):
    """This finds the board in each frame. It returns (corners, ids) or 
    (None, None) if not found."""
    corners, ids, _, _ = detector.detectBoard(frame)
    if ids is None:
        return None, None
    return corners, ids