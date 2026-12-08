"""
Lot 23: finds the orange warnings the engine writes over the screen (editor and Development builds), at the top left of
a screenshot, such as "Multiple directional lights are competing to be the single one used for forward shading".

    python Tools/Tests/screen_warning.py <screenshot.png> [<screenshot.png> ...]

Prints, for each screenshot, the number of orange text pixels in the band where those messages are written (x 0 to
1300, y 100 to 400 of a 1080p frame, scaled for other sizes) and WARNING when there are more than 200.
"""
import sys

import numpy as np
from PIL import Image


def orange_pixels(path):
    img = Image.open(path).convert("RGB")
    w, h = img.size
    sx, sy = w / 1920.0, h / 1080.0
    a = np.asarray(img.crop((0, int(100 * sy), int(1300 * sx), int(400 * sy))), dtype=np.int32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return int(((r > 200) & (g > 120) & (g < 200) & (b < 80)).sum())


def main():
    for path in sys.argv[1:]:
        n = orange_pixels(path)
        print("%s %s orange pixels %d" % ("WARNING" if n > 200 else "clean", path, n))


if __name__ == "__main__":
    main()
