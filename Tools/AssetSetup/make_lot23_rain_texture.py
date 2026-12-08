# Strike Force - Lot 23: the streaks of the rain of Dockside, made here (no download).
#   T_Dock_RainDrops.png   512 x 1024, gray, tiling in both directions: drops seen during a frame, a short streak each,
#                          bright at its head (its bottom: it falls head first) and fading upward
# The streaks of Lot 22 were 70 to 240 pixels long in a 1024 tall texture laid along 6 m of the nearest shell: a drop 2 m
# from the eye drew a line of up to 1.4 m, a rod across the screen. Here they are 40 to 110 pixels long and the shells lay
# the texture along about 3 m (AShooterWeather), so that a drop near the eye draws 12 to 35 cm, about what it falls while
# a frame is shown.
#   T_Dock_WaterWaves.png  1024 x 1024 normal map, tiling: the waves of the harbor, a sum of swells whose wave vectors
#                          are whole numbers of cycles across the tile (so it tiles), most of them along X (the crests
#                          stand across X, the wind of Dockside blows along it), the short ones weaker
# Usage: python make_lot23_rain_texture.py <output folder>
import os
import random
import sys

from PIL import Image, ImageFilter


def rain_drops(width=512, height=1024, count=110, seed=23):
    rng = random.Random(seed)
    px = [[0.0] * width for _ in range(height)]
    for _ in range(count):
        x = rng.randrange(width)
        y0 = rng.randrange(height)
        length = rng.randint(40, 110)
        level = rng.uniform(0.3, 1.0) ** 1.5
        # a few drops are a little thicker (nearer in the layer)
        wide = rng.random() < 0.08
        for k in range(length):
            share = k / float(length)
            # the tail fades, the head is a bright point at the bottom of the streak
            value = level * (0.15 + 0.85 * share ** 1.6)
            if k >= length - 3:
                value = level
            y = (y0 + k) % height
            px[y][x] = max(px[y][x], value)
            if wide:
                px[y][(x + 1) % width] = max(px[y][(x + 1) % width], value * 0.5)
    image = Image.new("L", (width, height))
    image.putdata([int(max(0.0, min(1.0, v)) * 255) for row in px for v in row])
    soft = image.filter(ImageFilter.GaussianBlur(0.6))
    return Image.blend(image, soft, 0.5)


def water_waves(size=1024, count=48, seed=31, strength=2.2):
    import numpy as np
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size].astype(np.float64) / size
    dhx = np.zeros((size, size))
    dhy = np.zeros((size, size))
    for _ in range(count):
        # a whole number of cycles along each axis: the pattern tiles. Mostly along X, up to 55 degrees off
        cycles = rng.uniform(3.0, 26.0)
        angle = rng.normal(0.0, 0.45)
        kx = int(round(cycles * np.cos(angle)))
        ky = int(round(cycles * np.sin(angle)))
        if kx == 0 and ky == 0:
            continue
        k = np.hypot(kx, ky)
        amp = k ** -1.5
        phase = rng.uniform(0.0, 2.0 * np.pi)
        arg = 2.0 * np.pi * (kx * x + ky * y) + phase
        # slope of a * sin(arg): a * cos(arg) * 2 pi k (per tile)
        c = amp * np.cos(arg) * 2.0 * np.pi
        dhx += c * kx
        dhy += c * ky
    scale = strength / max(1e-6, float(np.sqrt((dhx ** 2 + dhy ** 2).mean())))
    nx, ny = -dhx * scale * 0.25, -dhy * scale * 0.25
    nz = np.ones_like(nx)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([nx / n, ny / n, nz / n], axis=-1) * 0.5 + 0.5
    return Image.fromarray((np.clip(rgb, 0.0, 1.0) * 255.0 + 0.5).astype("uint8"), "RGB")


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "T_Dock_RainDrops.png")
    rain_drops().save(path)
    print("wrote", path)
    path = os.path.join(folder, "T_Dock_WaterWaves.png")
    water_waves().save(path)
    print("wrote", path)


if __name__ == "__main__":
    main()
