"""The TAPE look for the saved pictures: the track's own colours and the Rajdhani font."""

import matplotlib.pyplot as plt
from matplotlib import font_manager

from penalty_system import config

TAPE_ORANGE = "#F38C5C"      # the orange tape, measured from a camera picture
DARK = "#2B2C2C"             # the dark mats, for the start line and titles
GREY = "#9A9A9A"             # the white centre line, drawn grey so it shows on a white picture


def use_tape_font():
    """Use Rajdhani from assets/fonts for every picture, bold titles."""
    for font_file in (config.PROJECT_ROOT / "assets" / "fonts").glob("Rajdhani-*.ttf"):
        font_manager.fontManager.addfont(str(font_file))
    plt.rcParams["font.family"] = "Rajdhani"
    plt.rcParams["axes.titleweight"] = "bold"
    plt.rcParams["axes.titlesize"] = 15
    plt.rcParams["axes.titlecolor"] = DARK
