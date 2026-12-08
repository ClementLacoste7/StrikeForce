"""
Strike Force - Lot 24: the textures of Varnovo, generated (no texture of a pack, nothing downloaded).

    python Tools/AssetSetup/make_lot24_town_textures.py <output folder>

Each surface is a set of three PNG, tiling without seam: _D (base color, sRGB), _N (normal, DirectX: green down) and
_ORM (ambient occlusion, roughness, metallic). The noises are periodic, made by an inverse FFT of a random spectrum,
so that a texture repeats over the ground without a line.
  T_Town_Snow          dirty snow of the end of winter: grey white, crust and soft lumps, grit and soot specks
  T_Town_Slush         asphalt under melting snow: dark aggregate, grey slush in patches, wet dark puddles that shine
  T_Town_Cobble        setts of the square in rows, rounded, grey and brown, dark joints with mud and old snow
  T_Town_Facade        a storey of a panel block, 3.6 m wide: two panels with their joints, a window and its sill,
                       glass that reflects the sky (used on the blocks of the background, one tile per flat and storey)
Signs (1024 x 256, sRGB): T_Town_Sign_Produkty, T_Town_Sign_Apteka, T_Town_Sign_Bar, T_Town_Sign_Hleb, T_Town_Sign_Street
The letters are drawn with Roboto Bold, shipped with the engine (Apache License 2.0).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = r"C:\Program Files\Epic Games\UE_5.6\Engine\Content\Slate\Fonts\Roboto-Bold.ttf"


def noise(size, power, seed):
    """Periodic noise of a size x size image, spectrum falling as 1 / f^power, normalised to 0..1"""
    rng = np.random.default_rng(seed)
    fx = np.fft.fftfreq(size)[:, None]
    fy = np.fft.fftfreq(size)[None, :]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    spectrum = (rng.normal(size=(size, size)) + 1j * rng.normal(size=(size, size))) / f ** power
    spectrum[0, 0] = 0.0
    n = np.real(np.fft.ifft2(spectrum))
    return (n - n.min()) / (n.max() - n.min())


def normal_map(height, strength):
    """DirectX normal map of a periodic height field (green down, as Unreal reads them)"""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    n = np.stack([-dx, dy, np.ones_like(height)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255.0 + 0.5).clip(0, 255).astype(np.uint8)


def save_set(folder, name, color, normal, ao, rough, metal=None):
    os.makedirs(folder, exist_ok=True)
    Image.fromarray((np.clip(color, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(folder, name + "_D.png"))
    Image.fromarray(normal).save(os.path.join(folder, name + "_N.png"))
    metal = np.zeros_like(ao) if metal is None else metal
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray((np.clip(orm, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(folder, name + "_ORM.png"))
    print("wrote %s (mean color %.3f, mean roughness %.2f)" % (name, float(np.mean(color)), float(np.mean(rough))))


def snow(folder, size=1024):
    lumps = noise(size, 1.6, 1)
    crust = noise(size, 1.1, 2)
    grit = noise(size, 0.4, 3)
    dirt = noise(size, 1.8, 4)
    height = lumps * 0.7 + crust * 0.25 + grit * 0.05
    soot = np.clip((dirt - 0.55) * 3.0, 0, 1)
    specks = (grit > 0.82).astype(np.float32) * 0.5
    base = 0.82 - 0.22 * soot - 0.25 * specks - 0.06 * (1.0 - lumps)
    color = np.stack([base * 0.97, base * 0.98, base * 1.02], axis=-1)
    color[..., 0] += soot * 0.03
    ao = 0.75 + 0.25 * np.clip(lumps * 1.3, 0, 1)
    rough = 0.62 + 0.25 * crust - 0.15 * soot
    save_set(folder, "T_Town_Snow", color, normal_map(height, 6.0), ao, rough)


def slush(folder, size=1024):
    aggregate = noise(size, 0.25, 11)
    patches = noise(size, 1.9, 12)
    puddles = noise(size, 2.0, 13)
    lumps = noise(size, 1.2, 14)
    slush_mask = np.clip((patches - 0.58) * 5.0, 0, 1)
    puddle_mask = np.clip((puddles - 0.66) * 6.0, 0, 1) * (1.0 - slush_mask)
    asphalt = 0.085 + 0.05 * (aggregate - 0.5) + 0.03 * (lumps - 0.5)
    grey = 0.5 + 0.12 * (lumps - 0.5)
    base = asphalt * (1 - slush_mask) + grey * slush_mask
    base = base * (1.0 - 0.45 * puddle_mask)
    color = np.stack([base, base * 1.01, base * 1.04], axis=-1)
    height = aggregate * 0.15 + slush_mask * (0.6 + 0.3 * lumps) - puddle_mask * 0.1
    ao = 0.8 + 0.2 * (1.0 - puddle_mask)
    rough = 0.72 - 0.62 * puddle_mask - 0.2 * slush_mask + 0.05 * aggregate
    save_set(folder, "T_Town_Slush", color, normal_map(height, 5.0), ao, rough)


def mud(folder, size=1024):
    """Mud of the driveways of the garages: dark earth, gravel, ruts of standing water, crusts of old snow"""
    grit = noise(size, 0.35, 51)
    clods = noise(size, 1.3, 52)
    water = noise(size, 2.1, 53)
    old_snow = noise(size, 1.9, 54)
    puddle = np.clip((water - 0.68) * 7.0, 0, 1)
    crust = np.clip((old_snow - 0.7) * 5.0, 0, 1) * (1.0 - puddle)
    stones = (grit > 0.8).astype(np.float32)
    base = 0.11 + 0.05 * (clods - 0.5) + 0.08 * stones
    base = base * (1.0 - 0.4 * puddle) + 0.42 * crust
    color = np.stack([base * 1.08, base * 1.0, base * 0.9], axis=-1)
    color[..., 2] += crust * 0.03
    height = clods * 0.6 + grit * 0.2 + stones * 0.2 - puddle * 0.25 + crust * 0.15
    ao = 0.7 + 0.3 * clods
    rough = 0.8 - 0.7 * puddle - 0.15 * crust
    save_set(folder, "T_Town_Mud", color, normal_map(height, 6.0), ao, rough)


def cobble(folder, size=1024, rows=8, per_row=6):
    """Setts in rows, each row offset by half a stone: rounded tops, dark joints"""
    rng = np.random.default_rng(21)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    row_h = size / rows
    stone_w = size / per_row
    row = np.floor(y / row_h)
    shift = (row % 2) * stone_w * 0.5
    col = np.floor(((x + shift) % size) / stone_w)
    u = (((x + shift) % size) - col * stone_w) / stone_w
    v = (y - row * row_h) / row_h
    edge = np.minimum(np.minimum(u, 1 - u) * stone_w, np.minimum(v, 1 - v) * row_h)
    dome = np.clip(edge / (row_h * 0.22), 0, 1) ** 0.6
    ident = ((row * 131 + col * 71) % 97) / 97.0
    tone = 0.18 + 0.12 * ident + 0.05 * noise(size, 1.0, 22)
    warm = 0.04 * (((row * 17 + col * 13) % 11) / 11.0)
    joint = dome < 0.15
    mud = noise(size, 1.5, 23)
    snowy = np.clip((noise(size, 1.8, 24) - 0.62) * 4.0, 0, 1)
    base = np.where(joint, 0.06 + 0.04 * mud, tone)
    base = base * (1 - snowy * joint) + 0.55 * snowy * joint
    color = np.stack([base + warm, base + warm * 0.6, base], axis=-1)
    height = dome * 0.9 + 0.1 * noise(size, 0.8, 25)
    ao = 0.55 + 0.45 * dome
    rough = np.where(joint, 0.85, 0.55 + 0.2 * noise(size, 1.2, 26))
    save_set(folder, "T_Town_Cobble", color, normal_map(height, 8.0), ao, rough)


def facade(folder, size=1024):
    """One flat of a storey: the tile spans 3.6 m x 2.8 m of wall (the texture is stretched to that by the material)"""
    h = size
    w = size
    img = np.zeros((h, w), np.float32)
    panel = noise(size, 1.3, 31)
    stains = noise(size, 2.0, 32)
    img[:] = 0.46 + 0.06 * (panel - 0.5) - 0.12 * np.clip((stains - 0.6) * 3, 0, 1)
    height = np.full((h, w), 0.5, np.float32)
    rough = np.full((h, w), 0.85, np.float32)
    metal = np.zeros((h, w), np.float32)
    # joints of the panels: one horizontal at the slab, one vertical in the middle
    for x0 in (0, w // 2):
        img[:, max(0, x0 - 3):x0 + 3] = 0.22
        height[:, max(0, x0 - 3):x0 + 3] = 0.2
    img[h - 8:h, :] = 0.22
    height[h - 8:h, :] = 0.2
    # the window: frame, glass, sill
    wx0, wx1, wy0, wy1 = int(w * 0.24), int(w * 0.76), int(h * 0.25), int(h * 0.72)
    img[wy0 - 10:wy1 + 10, wx0 - 10:wx1 + 10] = 0.75
    height[wy0 - 10:wy1 + 10, wx0 - 10:wx1 + 10] = 0.45
    sky = np.linspace(0.52, 0.30, wy1 - wy0)[:, None]
    glass = sky + 0.04 * (noise(size, 1.5, 33)[wy0:wy1, wx0:wx1] - 0.5)
    img[wy0:wy1, wx0:wx1] = glass
    height[wy0:wy1, wx0:wx1] = 0.3
    rough[wy0:wy1, wx0:wx1] = 0.08
    # the mullion and the transom of the frame
    mx = (wx0 + wx1) // 2
    img[wy0:wy1, mx - 6:mx + 6] = 0.75
    ty = wy0 + (wy1 - wy0) // 3
    img[ty - 5:ty + 5, wx0:wx1] = 0.75
    # curtains in some flats
    rng = np.random.default_rng(34)
    img[wy0:wy1, wx0:wx0 + int((wx1 - wx0) * 0.18)] = 0.62 + 0.05 * rng.random()
    # sill and the stain running under it
    img[wy1 + 10:wy1 + 26, wx0 - 20:wx1 + 20] = 0.68
    height[wy1 + 10:wy1 + 26, wx0 - 20:wx1 + 20] = 0.7
    run = np.clip((stains[wy1 + 26:h - 8, wx0:wx1] - 0.45) * 2, 0, 1)
    img[wy1 + 26:h - 8, wx0:wx1] -= 0.08 * run
    color = np.stack([img * 0.98, img * 0.98, img * 1.0], axis=-1)
    hb = np.array(Image.fromarray((height * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), dtype=np.float32) / 255.0
    ao = 0.7 + 0.3 * hb
    save_set(folder, "T_Town_Facade", color, normal_map(hb, 10.0), ao, rough, metal)


def sign(folder, name, text, background, ink, size=(1024, 256), seed=0):
    rng = np.random.default_rng(seed)
    img = Image.new("RGB", size, background)
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, int(size[1] * 0.52))
    box = draw.textbbox((0, 0), text, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    draw.text(((size[0] - tw) / 2 - box[0], (size[1] - th) / 2 - box[1]), text, font=font, fill=ink)
    draw.rectangle((10, 10, size[0] - 10, size[1] - 10), outline=ink, width=8)
    # wear: grime from the top, rust spots, faded patches
    a = np.asarray(img, dtype=np.float32) / 255.0
    grime = noise(256, 1.5, seed)[:, :, None]
    grime = np.array(Image.fromarray((grime[..., 0] * 255).astype(np.uint8)).resize(size), dtype=np.float32)[..., None] / 255.0
    a = a * (1.0 - 0.35 * np.clip((grime - 0.5) * 2, 0, 1))
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(folder, name + ".png"))
    print("wrote", name)


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(folder, exist_ok=True)
    snow(folder)
    slush(folder)
    mud(folder)
    cobble(folder)
    facade(folder)
    white, navy, green, red = (232, 228, 214), (28, 44, 78), (24, 84, 52), (150, 28, 22)
    sign(folder, "T_Town_Sign_Produkty", "PRODUKTY", green, white, seed=41)
    sign(folder, "T_Town_Sign_Apteka", "APTEKA", white, (30, 120, 60), seed=42)
    sign(folder, "T_Town_Sign_Bar", "BAR ZORKA", red, white, seed=43)
    sign(folder, "T_Town_Sign_Hleb", "HLEB", navy, white, seed=44)
    sign(folder, "T_Town_Sign_Street", "UL. MIRA", navy, white, seed=45)


if __name__ == "__main__":
    main()
