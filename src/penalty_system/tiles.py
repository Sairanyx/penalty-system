"""Which floor tile a position is on, like "G2". The tiles are set in configs/tiles.yaml."""

import math

from penalty_system import config


def tile_at(x, y):
    """The name of the tile under the point (x, y) in metres, like "G2", or "outside"."""
    tiles = config.load_config("tiles")
    size = tiles["tile_size"]

    # count the tiles down from the top of row A, and left from the right edge of column 1
    row_index = math.floor((tiles["top_y"] - y) / size)
    column = math.floor((tiles["right_x"] - x) / size) + 1

    letters = list(tiles["rows"])                 # A, B, C ... I, in the order of the file
    if row_index < 0 or row_index >= len(letters):
        return "outside"                          # above row A or below row I
    letter = letters[row_index]
    row = tiles["rows"][letter]

    number = column - row["first_column"] + 1     # rows H and I start one column in
    if number < 1 or number > row["tiles"]:
        return "outside"                          # past the end of the row
    name = letter + str(number)

    # where the point is inside its tile, from 0 to 1
    tile_left = tiles["right_x"] - column * size
    tile_bottom = tiles["top_y"] - (row_index + 1) * size
    from_left = (x - tile_left) / size
    from_bottom = (y - tile_bottom) / size

    # the two cut tiles
    if name in tiles["bottom_half"] and from_bottom > 0.5:
        return "outside"                          # the top half is cut away
    if name in tiles["top_left_half"] and from_bottom < from_left:
        return "outside"                          # the bottom-right triangle is cut away
    return name