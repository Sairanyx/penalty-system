"""
Just an initial test to check how the aruco qr code gets generated
and to see how the library works etc.
"""

import cv2

aruco = cv2.aruco
dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50) # 4x4 cells

marker = aruco.generateImageMarker(dictionary, 0, 600) # ID 0, 600x600 pixels so 100 pixels per cell
marker = cv2.copyMakeBorder(marker, 100, 100, 100, 100, cv2.BORDER_CONSTANT, value=255) # so white margin = 1 cell

cv2.imwrite("docs/markers/car_marker_id0.png", marker)
cv2.imshow("marker", marker)
cv2.waitKey(0)

cv2.destroyAllWindows()
