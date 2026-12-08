"""
Lot 20: procedural textures of Quarry Outpost R4 (numpy + Pillow, outside Unreal). Every texture tiles.

    python -P Tools/AssetSetup/make_lot20_textures.py [name ...]

Output: Tools/AssetSetup/data/r4/ (imported by import_lot20_assets.py).

  T_R4_Masks.png      1024, linear, four tiling masks packed in one texture, sampled world aligned by M_R4_Wall:
                        R  large soft blobs (where the plaster fell off the wall)
                        G  fine cloudy grunge (soiling, uneven paint)
                        B  vertical streaks (rain marks under a parapet, a sill)
                        A  sparse specks and pits
  T_R4_ChainLink_D/N  512, chain-link mesh: color with the opacity in alpha, normal map (one diamond of 6.25 cm tiled 8 x 8)
  T_R4_CamoNet_D/N    1024, camouflage net: cut shapes in three colors over a square net, opacity in alpha
  T_R4_Sign_*.png     painted sign plates (text and pictograms), opacity in alpha
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "r4")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(20)


def spectral(n, beta, stretch=(1.0, 1.0), seed=None):
    """Tiling noise by spectral synthesis: random phases, amplitude 1 / f^beta. stretch > 1 on an axis lengthens the
    features along it. Returned in 0..1 (stretched to the 1st and 99th percentiles)."""
    r = np.random.default_rng(seed) if seed is not None else rng
    fy = np.fft.fftfreq(n)[:, None] * stretch[1]
    fx = np.fft.fftfreq(n)[None, :] * stretch[0]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    amp = 1.0 / np.power(f, beta)
    amp[0, 0] = 0.0
    phase = r.uniform(0.0, 2.0 * np.pi, (n, n))
    field = np.fft.ifft2(amp * np.exp(1j * phase)).real
    lo, hi = np.percentile(field, 1.0), np.percentile(field, 99.0)
    return np.clip((field - lo) / (hi - lo), 0.0, 1.0)


def blur_wrap(a, sigma):
    """Gaussian blur that wraps around (keeps the tiling)"""
    n = a.shape[0]
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    kernel = np.exp(-2.0 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))
    return np.fft.ifft2(np.fft.fft2(a) * kernel).real


def save(name, array, mode):
    path = os.path.join(OUT, name + ".png")
    Image.fromarray(np.clip(array * 255.0 + 0.5, 0, 255).astype(np.uint8), mode).save(path, optimize=True)
    print("%-22s %s %d kB" % (name, array.shape, os.path.getsize(path) // 1024))


def normal_from_height(height, strength):
    """Tangent space normal map (DirectX: green down) from a tiling height field"""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nz = np.ones_like(height)
    length = np.sqrt(dx * dx + dy * dy + nz * nz)
    return np.dstack([(-dx / length) * 0.5 + 0.5, (dy / length) * 0.5 + 0.5, (nz / length) * 0.5 + 0.5])


def masks():
    n = 1024
    blobs = spectral(n, 2.6, seed=201)
    blobs = np.clip((blobs - 0.35) / 0.4, 0.0, 1.0) * 0.75 + spectral(n, 1.6, seed=202) * 0.25
    grunge = spectral(n, 1.35, seed=203) * 0.7 + spectral(n, 0.7, seed=204) * 0.3
    # streaks: long along V (down the wall), narrow along U; a second, thinner family; faded by a cloudy mask
    # (white noise per column, smoothed at two widths, thresholded: runs of every width; a cloudy field stretched down
    # the wall breaks them along their length)
    def columns(sigma, threshold, seed):
        col = np.random.default_rng(seed).random(n)
        freq = np.fft.fftfreq(n)
        col = np.fft.ifft(np.fft.fft(col) * np.exp(-2.0 * (np.pi * sigma) ** 2 * freq * freq)).real
        col = (col - col.min()) / (col.max() - col.min())
        return np.clip((col - threshold) / 0.18, 0.0, 1.0)[None, :]

    streaks = np.maximum(columns(3.0, 0.60, 205) * 0.8, columns(11.0, 0.58, 206))
    streaks = streaks * np.clip(spectral(n, 1.6, stretch=(1.0, 6.0), seed=207) * 1.5 - 0.15, 0.0, 1.0)
    specks = spectral(n, 0.35, seed=208)
    specks = np.clip((specks - 0.80) / 0.12, 0.0, 1.0)
    specks = np.clip(blur_wrap(specks, 1.3) * 2.2, 0.0, 1.0)
    save("T_R4_Masks", np.dstack([blobs, grunge, streaks, specks]), "RGBA")


def chain_link():
    """One tile = 8 x 8 diamonds. The wires run as two families of zigzag lines; drawn 4 x supersampled then reduced."""
    n, cells, ss = 512, 8, 4
    big = n * ss
    im = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(im)
    step = big / cells
    wire = max(2, int(round(step * 0.085)))
    for k in range(-cells, cells * 2 + 1):
        d.line([(k * step, 0), (k * step + big, big)], fill=255, width=wire)
        d.line([(k * step, 0), (k * step - big, big)], fill=255, width=wire)
    alpha = np.asarray(im.resize((n, n), Image.LANCZOS), dtype=np.float64) / 255.0
    height = blur_wrap(alpha, 1.2)
    color = np.ones((n, n, 3)) * np.array([0.43, 0.45, 0.46]) * (0.75 + 0.5 * spectral(n, 1.2, seed=211)[..., None])
    rust = np.clip((spectral(n, 1.8, seed=212) - 0.6) / 0.25, 0.0, 1.0)[..., None]
    color = color * (1.0 - rust * 0.7) + np.array([0.30, 0.16, 0.08]) * rust * 0.7
    save("T_R4_ChainLink_D", np.dstack([color, np.clip(alpha * 1.6, 0.0, 1.0)]), "RGBA")
    save("T_R4_ChainLink_N", normal_from_height(height, 6.0), "RGB")


def incisions(n, seed, pitch_x=40, pitch_y=30, length=26, width=4.5, open_share=0.4):
    """Lot 24: the cuts of an incised garnish, rows of short lens shaped slits (5 cm by 1 to 2 cm, one tile is 2 m), each
    row offset by half a pitch, turned and moved at random, some opened wider where the flap hangs. Drawn at 4x and
    reduced, wrapped around the tile. Returns where the fabric is cut (0..1)"""
    r = np.random.default_rng(seed)
    k = 4
    im = Image.new("L", (n * k, n * k), 0)
    d = ImageDraw.Draw(im)
    for j in range(n // pitch_y):
        for i in range(n // pitch_x):
            cx = (i + (0.5 if j % 2 else 0.0)) * pitch_x + r.uniform(-9, 9)
            cy = j * pitch_y + r.uniform(-7, 7)
            ang = np.radians(r.uniform(-40, 40) + (90.0 if r.random() < 0.2 else 0.0))
            half = length * r.uniform(0.55, 1.25) / 2
            w = width * (r.uniform(1.2, 2.4) if r.random() < open_share else r.uniform(0.35, 0.8))
            # a lens: a deep arc on one side, a shallow one on the other
            pts = [(t * half, w * (1 - t * t)) for t in np.linspace(-1, 1, 13)] + [(t * half, -w * (1 - t * t) * 0.35) for t in np.linspace(1, -1, 13)]
            ca, sa = np.cos(ang), np.sin(ang)
            for ox in (-n, 0, n):
                for oy in (-n, 0, n):
                    d.polygon([((cx + ox + x * ca - y * sa) * k, (cy + oy + x * sa + y * ca) * k) for x, y in pts], fill=255)
    return np.asarray(im.resize((n, n), Image.LANCZOS), dtype=np.float64) / 255.0


def camo_net():
    """Camouflage net: a square net (5 cm) carrying cut shapes in three colors; holes between the shapes"""
    n = 1024
    shapes = spectral(n, 1.9, seed=221)
    detail = spectral(n, 1.0, seed=222)
    # Lot 24: the edges of the shapes more ragged (a finer noise in them). Seen from under it in the films the net read as
    # dark paper cut outs: the leaf cuts of Lot 20 (lines of 1 to 3 pixels) are gone at the second mip, the fabric is
    # solid from 2 m away. The slits of an incised garnish (incisions) stay open to the third mip
    fine = spectral(n, 0.6, seed=225)
    cover = np.clip((shapes * 0.7 + detail * 0.18 + fine * 0.12 - 0.33) / 0.035, 0.0, 1.0)          # where there is fabric
    # the leaf cuts: thin lines removed from the fabric
    cuts = np.abs(spectral(n, 1.1, seed=223) - 0.5)
    cover *= np.clip((cuts - 0.012) / 0.02, 0.0, 1.0)
    cover *= 1.0 - incisions(n, 226)
    tone = spectral(n, 2.3, seed=224)
    palette = np.array([[0.10, 0.115, 0.055], [0.20, 0.17, 0.10], [0.055, 0.065, 0.04]])
    index = np.digitize(tone, [0.38, 0.68])
    color = palette[index] * (0.8 + 0.4 * detail[..., None])
    # the net under it
    yy, xx = np.mgrid[0:n, 0:n]
    cell = n / 40.0
    net = np.minimum(np.abs((xx % cell) - cell / 2), np.abs((yy % cell) - cell / 2))
    net = np.clip(1.0 - (cell / 2 - net) / 1.6, 0.0, 1.0)
    net_alpha = 1.0 - np.clip(net, 0.0, 1.0)
    net_alpha = np.clip(1.0 - np.minimum((xx % cell), cell - (xx % cell)) / 1.3, 0.0, 1.0) + np.clip(1.0 - np.minimum((yy % cell), cell - (yy % cell)) / 1.3, 0.0, 1.0)
    net_alpha = np.clip(net_alpha, 0.0, 1.0)
    alpha = np.maximum(cover, net_alpha * 0.9)
    color = color * cover[..., None] + np.array([0.05, 0.055, 0.04]) * (1.0 - cover[..., None])
    save("T_R4_CamoNet_D", np.dstack([color, alpha]), "RGBA")
    save("T_R4_CamoNet_N", normal_from_height(blur_wrap(cover * (0.6 + 0.4 * detail), 1.0), 4.0), "RGB")


def font(size, bold=True):
    for name in ("arialbd.ttf" if bold else "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(os.path.join("C:/Windows/Fonts", name), size)
        except Exception:
            pass
    return ImageFont.load_default()


def sign(name, size, background, lines, border=None, stripes=None, wear=0.35, seed=0):
    """A painted metal plate: background color, optional border and hazard stripes, centered lines of text
    [(text, height px, color)]. Worn by a cloudy mask (the paint chips, the plate shows through)."""
    w, h = size
    im = Image.new("RGB", (w, h), background)
    d = ImageDraw.Draw(im)
    if stripes:
        band, c1, c2 = stripes
        for x in range(-h, w + h, band * 2):
            d.polygon([(x, h), (x + band, h), (x + band + h // 6, h - h // 6), (x + h // 6, h - h // 6)], fill=c1)
            d.polygon([(x, 0), (x + band, 0), (x + band + h // 6, h // 6), (x + h // 6, h // 6)], fill=c1)
    if border:
        d.rectangle([6, 6, w - 7, h - 7], outline=border, width=max(4, h // 40))
    total = sum(hh for _, hh, _ in lines) + (len(lines) - 1) * h // 20
    y = (h - total) // 2
    for text, hh, color in lines:
        f = font(hh)
        box = d.textbbox((0, 0), text, font=f)
        d.text(((w - (box[2] - box[0])) // 2 - box[0], y - box[1]), text, fill=color, font=f)
        y += hh + h // 20
    rgb = np.asarray(im, dtype=np.float64) / 255.0
    m = max(w, h)
    cloud = spectral(1 << int(np.ceil(np.log2(m))), 1.5, seed=230 + seed)[:h, :w]
    fine = spectral(1 << int(np.ceil(np.log2(m))), 0.6, seed=260 + seed)[:h, :w]
    chipped = np.clip((cloud * 0.7 + fine * 0.3 - (1.0 - wear * 0.55)) / 0.06, 0.0, 1.0)[..., None]
    metal = np.array([0.22, 0.20, 0.18]) * (0.7 + 0.6 * fine[..., None])
    rgb = rgb * (0.82 + 0.3 * cloud[..., None]) * (1.0 - chipped) + metal * chipped
    alpha = np.ones((h, w))
    save(name, np.dstack([rgb, alpha]), "RGBA")


def signs():
    white, black, yellow, red, olive, sand = (236, 232, 220), (22, 22, 22), (214, 168, 30), (150, 28, 22), (62, 70, 44), (176, 150, 104)
    sign("T_R4_Sign_MotorPool", (1024, 256), olive, [("MOTOR POOL", 120, white)], border=white, seed=1)
    sign("T_R4_Sign_CommandPost", (1024, 256), olive, [("COMMAND POST", 110, white)], border=white, seed=2)
    sign("T_R4_Sign_Barracks", (1024, 256), olive, [("BARRACKS", 120, white)], border=white, seed=3)
    sign("T_R4_Sign_Crusher", (1024, 256), yellow, [("CRUSHER HOUSE", 104, black)], border=black, seed=4)
    sign("T_R4_Sign_Tower", (1024, 256), yellow, [("CONTROL TOWER", 104, black)], border=black, seed=5)
    sign("T_R4_Sign_Restricted", (512, 512), white, [("RESTRICTED", 70, red), ("AREA", 70, red), ("AUTHORIZED", 34, black), ("PERSONNEL ONLY", 34, black)], border=red, seed=6)
    sign("T_R4_Sign_Danger", (512, 512), yellow, [("DANGER", 96, black), ("BLASTING", 60, black), ("AREA", 60, black)], border=black, stripes=(48, black, yellow), seed=7)
    sign("T_R4_Sign_Speed", (512, 512), white, [("SLOW", 110, black), ("10 KM/H", 80, black)], border=black, seed=8)
    sign("T_R4_Sign_Fuel", (512, 512), red, [("FUEL", 120, white), ("NO SMOKING", 56, white)], border=white, seed=9)
    sign("T_R4_Sign_Checkpoint", (1024, 256), red, [("STOP  CHECKPOINT", 100, white)], border=white, seed=10)


ALL = {"masks": masks, "chain_link": chain_link, "camo_net": camo_net, "signs": signs}

if __name__ == "__main__":
    for key in (sys.argv[1:] or list(ALL)):
        ALL[key]()
