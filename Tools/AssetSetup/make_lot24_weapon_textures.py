"""
Strike Force - Lot 24: the textures of the pump shotgun and of the light machine gun, made from the passes Blender bakes
(Tools/AssetSetup/blender_lot24_weapons.py): the colour of each material, its identifier (metallic, roughness, kind of
wear), the ambient occlusion, the edge mask and the normals of the rounded edges.

    python Tools/AssetSetup/make_lot24_weapon_textures.py <folder of the bakes> <output folder> [shotgun] [lmg]

What it adds to the plain materials, all of it periodic noise drawn in the space of the atlas:
    wear on the edges: the finish chipped down to the metal (anodised aluminium, dark steel), polymer scuffed lighter,
        brass polished, the red plastic of the shells faded, the paint of the box rubbed; a chip needs an edge (the
        bevel mask) and noise together, so it is never a clean line
    grime in the hollows (the occlusion): darker, a little brown, rougher
    a slow variation of tone and roughness over each piece, a fine stipple in the relief of the polymer
Writes T_SF_<Name>_D.png (sRGB), T_SF_<Name>_N.png (DirectX green, as Unreal reads it) and T_SF_<Name>_ORM.png
(occlusion, roughness, metallic), 2048 x 2048.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

NAMES = {"shotgun": "Shotgun", "lmg": "LMG"}
# kind: worn colour (None: the colour lightened), its metallic, its roughness, how much the edges wear
WEAR = {
    0: ((0.34, 0.34, 0.355), 1.0, 0.32, 0.8),
    1: ((0.26, 0.26, 0.27), 1.0, 0.30, 0.65),
    2: (None, 0.0, 0.74, 0.4),
    3: (None, None, None, 0.0),
    4: ((0.72, 0.52, 0.22), 1.0, 0.22, 0.3),
    5: (None, 0.0, 0.55, 0.35),
    6: (None, 0.0, 0.80, 0.4),
}
GRIME = np.array((0.035, 0.028, 0.020), np.float32)


def noise(size, feature, seed):
    """Periodic noise in [0, 1] with features of about `feature` pixels (white noise filtered in frequency)"""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((size, size)).astype(np.float32)
    f = np.fft.fftfreq(size)
    fx, fy = np.meshgrid(f, f)
    radius = np.sqrt(fx * fx + fy * fy)
    sigma = 1.0 / max(feature, 1.0)
    spectrum = np.fft.fft2(white) * np.exp(-(radius / sigma) ** 2)
    out = np.real(np.fft.ifft2(spectrum))
    out = (out - out.mean()) / (out.std() + 1e-6)
    return np.clip(out * 0.18 + 0.5, 0.0, 1.0)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


def save(array, path):
    Image.fromarray(np.clip(array * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(path)
    print("wrote", path)


def compose(bake_dir, out_dir, name, seed):
    load = lambda n: np.load(os.path.join(bake_dir, n + ".npy")).astype(np.float32)
    color, ident, edge, ao, normal = load("color"), load("id"), load("edge")[..., 0], load("ao")[..., 0], load("normal")
    size = color.shape[0]
    metal, rough = ident[..., 0].copy(), ident[..., 1].copy()
    kind = np.rint(ident[..., 2] * 8.0).astype(np.int32)
    big, mid, fine, grain = noise(size, 160, seed), noise(size, 34, seed + 1), noise(size, 7, seed + 2), noise(size, 2.2, seed + 3)
    # wear: an edge and the noise together. Only the true corners count (the mask goes grey where another piece sits on
    # a face: the first textures chipped those faces all over)
    edge = smoothstep(0.6, 0.95, edge)
    wear_raw = edge * 0.85 + (mid - 0.5) * 1.0 + (fine - 0.5) * 0.55 - 0.5
    base = color.copy()
    for k, (worn, w_metal, w_rough, amount) in WEAR.items():
        sel = kind == k
        if amount <= 0.0 or not sel.any():
            continue
        chip = smoothstep(0.18, 0.34, wear_raw) * amount
        chip = np.where(sel, chip, 0.0)
        target = (base * 1.9 + 0.02) if worn is None else np.broadcast_to(np.array(worn, np.float32), base.shape)
        base = base + (target - base) * chip[..., None]
        if w_metal is not None:
            metal = metal + (w_metal - metal) * chip
        if w_rough is not None:
            rough = rough + (w_rough - rough) * chip
    # grime in the hollows, slow variation, fine roughness
    cavity = smoothstep(0.35, 0.9, 1.0 - ao)
    base = base * (1.0 - 0.5 * cavity[..., None]) + GRIME * (0.25 * cavity[..., None])
    base = base * (0.88 + 0.24 * big[..., None])
    rough = np.clip(rough + 0.14 * cavity + (mid - 0.5) * 0.10 + (grain - 0.5) * 0.06, 0.05, 1.0)
    metal = np.clip(metal, 0.0, 1.0)
    occlusion = 1.0 - 0.7 * smoothstep(0.1, 0.95, 1.0 - ao)
    # normals: the baked rounded edges (OpenGL), a stipple on the polymer and the box, a softer one on the metals. Lot 24,
    # cycle 25: the stipple at 1.0 read as ripples on the handguard of the machine gun under the sight when aiming (a
    # texel there is about 7 pixels of the screen, a stipple of 2 texels a bump of 15 pixels): a quarter of it
    n = normal * 2.0 - 1.0
    stipple = float(os.environ.get("SF_STIPPLE", "0.25"))
    height = np.where(np.isin(kind, (2, 6)), grain * stipple, np.where(np.isin(kind, (0, 1)), fine * 0.35, 0.0))
    gy, gx = np.gradient(height)
    n[..., 0] -= gx * 2.2
    n[..., 1] += gy * 2.2
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6
    n[..., 1] = -n[..., 1]          # DirectX green for Unreal
    os.makedirs(out_dir, exist_ok=True)
    save(to_srgb(base), os.path.join(out_dir, "T_SF_%s_D.png" % name))
    save(n * 0.5 + 0.5, os.path.join(out_dir, "T_SF_%s_N.png" % name))
    save(np.stack([occlusion, rough, metal], axis=-1), os.path.join(out_dir, "T_SF_%s_ORM.png" % name))
    covered = (ident.sum(axis=-1) > 0.0).mean()
    print("%s: %.0f %% of the atlas covered, edges worn on %.1f %% of it" % (name, covered * 100.0, (smoothstep(0.18, 0.34, wear_raw) > 0.5).mean() * 100.0))


def icon(bakes, key, ui_dir):
    """The icon of the HUD: the side of the weapon in white on transparent, 512 x 192, the muzzle to the right and the
    grip down like the other icons (Tools/AssetSetup/data/ui/T_UI_Weapon_*.png), drawn from the triangles Blender writes"""
    from PIL import ImageDraw
    path = os.path.join(bakes, key + "_silhouette.json")
    if not os.path.exists(path):
        print("no silhouette for", key)
        return
    tris = json.load(open(path))
    pts = np.array([p for t in tris for p in t])
    (y0, z0), (y1, z1) = pts.min(axis=0), pts.max(axis=0)
    w, h, margin, ss = 512, 192, 10, 4
    scale = min((w - 2 * margin) / (y1 - y0), (h - 2 * margin) / (z1 - z0))
    ox = (w - (y1 - y0) * scale) * 0.5
    oy = (h - (z1 - z0) * scale) * 0.5
    big = Image.new("L", (w * ss, h * ss), 0)
    draw = ImageDraw.Draw(big)
    for t in tris:
        draw.polygon([((ox + (y - y0) * scale) * ss, (oy + (z1 - z) * scale) * ss) for y, z in t], fill=255)
    alpha = big.resize((w, h), Image.LANCZOS)
    out = Image.merge("RGBA", (Image.new("L", (w, h), 255),) * 3 + (alpha,))
    os.makedirs(ui_dir, exist_ok=True)
    target = os.path.join(ui_dir, "T_UI_Weapon_%s.png" % NAMES[key])
    out.save(target)
    print("wrote", target)


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    bakes, out = sys.argv[1], sys.argv[2]
    ui_dir = os.environ.get("SF_UI_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ui"))
    for i, key in enumerate(sys.argv[3:] or list(NAMES)):
        compose(os.path.join(bakes, key + "_bake"), out, NAMES[key], 240 + 17 * i)
        icon(bakes, key, ui_dir)


if __name__ == "__main__":
    main()
