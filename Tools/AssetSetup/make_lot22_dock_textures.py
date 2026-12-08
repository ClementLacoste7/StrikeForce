# Strike Force - Lot 22: textures of the Dockside map, made here (no download).
#   T_Dock_RainStreaks.png   512 x 1024, gray: streaks of falling rain, bright at their head and fading upward, tiling in
#                            both directions (the material pans it down the shells of AShooterWeather)
#   T_R4_Sign_PortOffice.png, T_R4_Sign_Workshop.png, T_R4_Sign_GateHouse.png
#                            the plates of the buildings of the terminal, navy with white letters, drawn by the sign
#                            function of make_lot20_textures.py (same wear, same proportions as the plates of the quarry)
# Usage: python make_lot22_dock_textures.py <output folder>
import os
import random
import sys

from PIL import Image, ImageFilter


def rain_streaks(width=512, height=1024, count=150, seed=22):
    rng = random.Random(seed)
    px = [[0.0] * width for _ in range(height)]
    for _ in range(count):
        x = rng.randrange(width)
        y0 = rng.randrange(height)
        length = rng.randint(70, 240)
        level = rng.uniform(0.25, 1.0) ** 1.6
        wide = rng.random() < 0.18
        for k in range(length):
            # the head of the streak is at its bottom (larger y): it falls first
            share = k / float(length)
            value = level * (share ** 1.4)
            y = (y0 + k) % height
            px[y][x] = max(px[y][x], value)
            if wide:
                px[y][(x + 1) % width] = max(px[y][(x + 1) % width], value * 0.6)
    image = Image.new("L", (width, height))
    image.putdata([int(max(0.0, min(1.0, v)) * 255) for row in px for v in row])
    # a hint of softness across the streak, none along it
    soft = image.filter(ImageFilter.GaussianBlur(0.6))
    return Image.blend(image, soft, 0.5)


def signs(folder):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import make_lot20_textures as m20
    # the plates are written by the save function of that module: into the folder of the dock for these three
    m20.OUT = folder
    navy, white = (26, 40, 66), (236, 232, 220)
    m20.sign("T_R4_Sign_PortOffice", (1024, 256), navy, [("PORT OFFICE", 118, white)], border=white, seed=21)
    m20.sign("T_R4_Sign_Workshop", (1024, 256), navy, [("WORKSHOP", 122, white)], border=white, seed=22)
    m20.sign("T_R4_Sign_GateHouse", (1024, 256), navy, [("GATE HOUSE", 118, white)], border=white, seed=23)


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "T_Dock_RainStreaks.png")
    rain_streaks().save(path)
    print("wrote", path)
    signs(folder)


if __name__ == "__main__":
    main()
