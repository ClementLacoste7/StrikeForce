"""
Strike Force - Lot 21: masks of the layered ground of Quarry Outpost R4.

    python make_r4_ground_masks.py <layout json of the map builder> <output folder>

Reads the plan written by build_quarry_outpost_r4.py (boxes of what stands on the ground, painted patches, paths of the
combatants along the navigation) and writes three textures covering the playable area, X along the width of the image and
Y along its height:

  T_R4_Ground_A.png   R gravel (at the foot of the walls and of the large objects, painted patches)
                      G packed dirt (painted patches, ground worn along the paths)
                      B sand (painted patches, drifts in the lee of the obstacles and in the corners)
  T_R4_Ground_B.png   R asphalt, G concrete (painted patches), B damp, darker earth (large irregular areas)
  T_R4_Ground_C.png   R wheel ruts (along the paths wide enough for a vehicle), G large scale variation of the brightness
                      (0.5 is neutral), B unused

A preview (ground_preview.jpg) shows the layers in false colors. The textures are imported by
Tools/AssetSetup/setup_lot21_terrain.py.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

SIZE = 2048
WIND = (1.0, 0.25)          # the wind blows toward +X, a little toward +Y: sand gathers behind the obstacles on that side
rng = np.random.default_rng(2104)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def noise(scale_px, octaves=3):
    """Smooth noise in 0..1: random grids enlarged with a cubic filter, a few octaves"""
    total = np.zeros((SIZE, SIZE))
    weight = 0.0
    for octave in range(octaves):
        cells = max(2, int(round(SIZE / (scale_px / (2 ** octave)))))
        grid = rng.random((cells + 3, cells + 3))
        big = ndimage.zoom(grid, SIZE / cells, order=3)[:SIZE, :SIZE]
        amplitude = 0.5 ** octave
        total += big * amplitude
        weight += amplitude
    total /= weight
    low, high = np.percentile(total, 1), np.percentile(total, 99)
    return np.clip((total - low) / (high - low), 0.0, 1.0)


def main():
    layout = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    x0, x1, y0, y1 = layout["bounds"]
    px_x, px_y = (x1 - x0) / SIZE, (y1 - y0) / SIZE      # cm per pixel along X and Y
    px = (px_x + px_y) * 0.5

    def to_px(x, y):
        return ((x - x0) / px_x, (y - y0) / px_y)

    # world coordinates of each pixel center
    wx = x0 + (np.arange(SIZE) + 0.5) * px_x
    wy = y0 + (np.arange(SIZE) + 0.5) * px_y
    gx, gy = np.meshgrid(wx, wy)

    # ---- obstacles: everything, and the large ones (walls, buildings, containers) apart
    def raster(obstacles):
        image = Image.new("L", (SIZE, SIZE), 0)
        draw = ImageDraw.Draw(image)
        for o in obstacles:
            c, s = math.cos(math.radians(o["yaw"])), math.sin(math.radians(o["yaw"]))
            corners = []
            for ux, uy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                lx, ly = ux * o["hx"], uy * o["hy"]
                corners.append(to_px(o["x"] + lx * c - ly * s, o["y"] + lx * s + ly * c))
            draw.polygon(corners, fill=255)
        return np.asarray(image, dtype=np.float64) / 255.0

    every = raster(layout["obstacles"])
    large = raster([o for o in layout["obstacles"] if max(o["hx"], o["hy"]) >= 140.0])
    dist_all = ndimage.distance_transform_edt(every < 0.5, sampling=(px_y, px_x))
    dist_large = ndimage.distance_transform_edt(large < 0.5, sampling=(px_y, px_x))
    free = 1.0 - every

    n_fine, n_mid, n_wide, n_huge = noise(60.0 / px), noise(220.0 / px), noise(700.0 / px), noise(2200.0 / px, 2)

    def patch(p, edge, wobble):
        """Painted patch: a rectangle whose edge wanders"""
        c, s = math.cos(math.radians(-p["yaw"])), math.sin(math.radians(-p["yaw"]))
        lx = (gx - p["x"]) * c - (gy - p["y"]) * s
        ly = (gx - p["x"]) * s + (gy - p["y"]) * c
        inside = np.minimum(p["w"] * 0.5 - np.abs(lx), p["h"] * 0.5 - np.abs(ly))
        return smoothstep(0.0, edge, inside + (n_mid - 0.5) * 2.0 * wobble + (n_fine - 0.5) * wobble * 0.5)

    def patches(kind, edge, wobble):
        total = np.zeros((SIZE, SIZE))
        for p in layout["patches"]:
            if p["kind"] == kind:
                total = np.maximum(total, patch(p, edge, wobble))
        return total

    # ---- hard surfaces
    asphalt = patches("Asphalt", 45.0, 70.0)
    concrete = patches("Concrete", 12.0, 14.0)
    hard = np.maximum(asphalt, concrete)

    # ---- gravel: at the foot of the large obstacles, in broken patches, and where it was painted
    foot = smoothstep(170.0, 20.0, dist_large)
    gravel = np.clip((foot * (0.55 + 0.6 * n_mid) - 0.38 * n_wide) * 1.9, 0.0, 1.0)
    gravel = np.maximum(gravel, patches("MudGravel", 160.0, 260.0) * (0.55 + 0.45 * n_mid))

    # ---- packed dirt: painted patches, and the ground worn along the paths of the combatants
    worn = np.zeros((SIZE, SIZE))
    for path in layout["paths"]:
        image = Image.new("L", (SIZE, SIZE), 0)
        ImageDraw.Draw(image).line([to_px(x, y) for x, y in path["points"]], fill=255, width=int(round(150.0 / px)), joint="curve")
        worn += ndimage.gaussian_filter(np.asarray(image, dtype=np.float64) / 255.0, 38.0 / px)
    worn = np.clip(worn * 0.42, 0.0, 1.0)
    packed = np.clip(worn * (0.55 + 0.75 * n_mid), 0.0, 1.0)
    packed = np.maximum(packed, patches("PackedDirt", 180.0, 280.0) * (0.6 + 0.4 * n_wide))

    # ---- sand: painted patches, drifts in the lee of the obstacles, dust in the corners
    length = int(round(320.0 / px))
    kernel = np.exp(-np.arange(length) / (length * 0.45))
    kernel /= kernel.sum()
    lee = ndimage.convolve1d(every, kernel, axis=1, origin=-(length // 2), mode="constant")
    shift = int(round(WIND[1] / WIND[0] * 60.0 / px))
    lee = np.maximum(lee, np.roll(lee, shift, axis=0) * 0.8)
    corners = smoothstep(0.30, 0.55, ndimage.gaussian_filter(every, 130.0 / px)) * smoothstep(160.0, 30.0, dist_all)
    sand = np.clip((np.maximum(lee * 1.5, corners) * (0.5 + 0.8 * n_mid) - 0.25) * 1.6, 0.0, 1.0)
    sand = np.maximum(sand, patches("Sand", 200.0, 320.0) * (0.6 + 0.4 * n_wide))
    # a film of dust on the edges of the hard surfaces
    sand = np.maximum(sand, hard * smoothstep(0.55, 0.9, n_mid) * 0.5)

    # ---- wheel ruts: two lines along the paths wide enough for a vehicle
    ruts = np.zeros((SIZE, SIZE))
    clear = smoothstep(170.0, 300.0, dist_all)
    for path in layout["paths"]:
        if not any(word in path["name"] for word in ("road", "garage", "lane B T", "lane A T")):
            continue
        pts = path["points"]
        image = Image.new("L", (SIZE, SIZE), 0)
        draw = ImageDraw.Draw(image)
        for side in (-88.0, 88.0):
            line = []
            for i, (x, y) in enumerate(pts):
                ax, ay = pts[max(i - 1, 0)]
                bx, by = pts[min(i + 1, len(pts) - 1)]
                d = math.hypot(bx - ax, by - ay) or 1.0
                line.append(to_px(x - (by - ay) / d * side, y + (bx - ax) / d * side))
            draw.line(line, fill=255, width=max(3, int(round(24.0 / px))), joint="curve")
        ruts = np.maximum(ruts, ndimage.gaussian_filter(np.asarray(image, dtype=np.float64) / 255.0, 7.0 / px))
    ruts = np.clip(ruts * 1.6, 0.0, 1.0) * clear * smoothstep(0.25, 0.6, n_wide * 0.6 + n_mid * 0.4)

    # ---- damp, darker earth, and the large scale variation of the brightness
    damp = smoothstep(0.62, 0.85, n_wide * 0.55 + n_huge * 0.45) * (1.0 - hard)
    macro = np.clip(0.5 + (n_huge - 0.5) * 0.55 + (n_wide - 0.5) * 0.25, 0.0, 1.0)

    # nothing is painted under the obstacles themselves (buildings have their own floors) nor on the hard surfaces
    gravel *= (1.0 - hard)
    packed *= (1.0 - hard)
    # fade at the limits of the area: the hills around keep the ground of the terrain
    border = smoothstep(0.0, 60.0, np.minimum(np.minimum(gx - x0, x1 - gx), np.minimum(gy - y0, y1 - gy)))

    def save(name, r, g, b):
        data = np.dstack([np.clip(c * border, 0.0, 1.0) if c is not macro else c for c in (r, g, b)])
        Image.fromarray((data * 255.0 + 0.5).astype(np.uint8), "RGB").save(os.path.join(out, name))

    zero = np.zeros((SIZE, SIZE))
    save("T_R4_Ground_A.png", gravel, packed, sand)
    save("T_R4_Ground_B.png", asphalt, concrete, damp)
    save("T_R4_Ground_C.png", ruts, macro, zero)

    # preview in false colors, as the layers stack in the material: base, packed dirt, gravel, sand, concrete, asphalt
    preview = np.zeros((SIZE, SIZE, 3)) + np.array([0.42, 0.33, 0.24]) * macro[..., None] * 2.0
    for layer, color in ((packed, (0.55, 0.47, 0.36)), (gravel, (0.50, 0.50, 0.48)), (sand, (0.80, 0.70, 0.52)), (concrete, (0.66, 0.66, 0.64)), (asphalt, (0.16, 0.16, 0.17))):
        preview = preview * (1.0 - layer[..., None]) + np.array(color) * layer[..., None]
    preview *= (1.0 - 0.35 * ruts[..., None]) * (1.0 - 0.25 * damp[..., None])
    preview = preview * (1.0 - every[..., None]) + np.array([0.9, 0.2, 0.2]) * every[..., None] * 0.6
    Image.fromarray((np.clip(preview, 0, 1) * 255).astype(np.uint8), "RGB").resize((1024, 1024), Image.LANCZOS).save(os.path.join(out, "ground_preview.jpg"), quality=88)
    for name, layer in (("gravel", gravel), ("packed", packed), ("sand", sand), ("asphalt", asphalt), ("concrete", concrete), ("ruts", ruts), ("damp", damp)):
        print("%-9s covers %4.1f %% of the area" % (name, 100.0 * float((layer * border * free).mean())))
    print("written to", out)


if __name__ == "__main__":
    main()
