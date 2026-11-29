"""tile_at gives the right tile for known points, including the cut tiles."""

import unittest

from penalty_system.tiles import tile_at


class TileTests(unittest.TestCase):
    def test_known_points(self):
        checks = [
            ((0.0, 0.0), "E3"),          # p1, the world origin
            ((1.5, 2.2), "A1"),          # the top right tile
            ((0.8, -2.0), "H1"),         # H1 sits under G2
            ((-1.8, -2.9), "I5"),        # the bottom left tile
            ((2.0, 2.5), "outside"),     # past the top right corner
            ((1.3, -2.0), "outside"),    # right of H1, no tile there
        ]
        for (x, y), tile in checks:
            self.assertEqual(tile_at(x, y), tile, f"point ({x}, {y})")

    def test_cut_tiles(self):
        self.assertEqual(tile_at(-1.0, 1.3), "B5")          # bottom half of B5 is there
        self.assertEqual(tile_at(-1.0, 1.7), "outside")     # its top half is cut away
        self.assertEqual(tile_at(1.2, -1.3), "G1")          # top-left half of G1 is there
        self.assertEqual(tile_at(1.6, -1.7), "outside")     # its bottom-right half is cut away


if __name__ == "__main__":
    unittest.main()
