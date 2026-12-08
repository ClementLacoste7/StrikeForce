"""
Strike Force - Lot 21: procedural textures, written as PNG files then imported by the setup scripts of the lot.

    python make_lot21_textures.py <output folder>

  T_SF_Fabric_N.png    tiling normal map of a plain weave (sleeves and gloves of the first person arms)
"""
import os
import sys

import numpy as np
from PIL import Image


def normal_from_height(height, strength):
    """Tangent space normal map (DirectX, green down) of a tiling height field"""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    n = np.dstack([-dx * strength, dy * strength, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255.0 + 0.5).astype(np.uint8)


def fabric(size=256, threads=32):
    """Plain weave: warp and weft threads passing over and under each other, with a little irregularity"""
    rng = np.random.default_rng(21)
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    u = x / size * threads
    v = y / size * threads
    # round profile of each thread across its width
    warp = np.abs(np.sin(np.pi * u))
    weft = np.abs(np.sin(np.pi * v))
    # over and under: a checker of half periods decides which thread is on top
    over = (np.floor(u) + np.floor(v)) % 2
    lift_warp = 0.5 + 0.5 * np.cos(np.pi * (v - np.floor(v) - 0.5) * 2.0)
    lift_weft = 0.5 + 0.5 * np.cos(np.pi * (u - np.floor(u) - 0.5) * 2.0)
    height = np.where(over > 0.5, warp * (0.55 + 0.45 * lift_warp), weft * (0.55 + 0.45 * lift_weft))
    # tiling low frequency irregularity: threads are never perfectly even
    noise = np.zeros((size, size))
    for octave, amplitude in ((2, 0.10), (5, 0.06), (11, 0.04)):
        phase_x, phase_y = rng.uniform(0, 2 * np.pi, 2)
        noise += amplitude * np.sin(2 * np.pi * octave * x / size + phase_x) * np.sin(2 * np.pi * octave * y / size + phase_y)
    return height + noise


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    Image.fromarray(normal_from_height(fabric(), 2.2), "RGB").save(os.path.join(out, "T_SF_Fabric_N.png"))
    print("written to", out)


if __name__ == "__main__":
    main()
