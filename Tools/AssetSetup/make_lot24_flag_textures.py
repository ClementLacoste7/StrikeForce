"""
Strike Force - Lot 24, cycle 41: the textures of the cloth of the Domination flags, generated (nothing downloaded).

    python Tools/AssetSetup/make_lot24_flag_textures.py <output folder>

The banner was one flat color over 170 x 105 cm, folds of light only: from the field it read as a red or blue board on a
pole, a placeholder (review rev47, Dockside and Varnovo Domination). The cloth now has what a sewn flag has.

  T_SF_FlagMarks_A to _E   512 x 256, linear masks, one per letter of the zones (the material takes the letter of its flag)
      R  the letter of the zone, Roboto Black (shipped with the engine, Apache License 2.0), a little worn
      G  a square frame around it, the shape of the zone chips of the HUD
      B  the shade of the cloth: 1 for the clean cloth, darker on the sleeve of the pole, on the folded hems and their
         seams, grime toward the foot and fading patches
  T_SF_FlagCloth_N         512 x 256, normal map (DirectX, green down): the creases of a flag that flies from its pole, the
                           ridges of the hems and of the sleeve, the dents of the seams, the grain of the canvas

The flag is 170 x 105 cm and the textures are 512 x 256 (a power of two, with mips): everything is drawn at the
proportions of the flag (1024 x 632) and then squeezed, so that it is right again once laid on the cloth. U runs from the
pole (left) to the free edge (right), V from the top (row 0) to the foot.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = r"C:\Program Files\Epic Games\UE_5.6\Engine\Content\Slate\Fonts\Roboto-Black.ttf"
LETTERS = ("A", "B", "C", "D", "E")
# drawing size, at the proportions of the cloth (170 x 105 cm), and the size of the textures
DW, DH = 1024, 632
TW, TH = 512, 256
CM = DW / 170.0


def noise(h, w, power, seed, stretch=(1.0, 1.0)):
    """Smooth noise of an h x w image, spectrum falling as 1 / f^power, stretched along x and y, normalised to 0..1"""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h)[:, None] * stretch[1]
    fx = np.fft.fftfreq(w)[None, :] * stretch[0]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    spectrum = (rng.normal(size=(h, w)) + 1j * rng.normal(size=(h, w))) / f ** power
    spectrum[0, 0] = 0.0
    n = np.real(np.fft.ifft2(spectrum))
    return (n - n.min()) / (n.max() - n.min())


def band_masks():
    """Masks of the sewn parts at the drawing size: sleeve at the pole, hems at the top, the foot and the free edge, and
    the seams (lines of stitches) along their inner edges"""
    y, x = np.mgrid[0:DH, 0:DW].astype(np.float32)
    sleeve_w, hem_w, edge_w = 7.0 * CM, 2.5 * CM, 3.0 * CM
    sleeve = (x < sleeve_w).astype(np.float32)
    hem = ((y < hem_w) | (y > DH - 1 - hem_w) | (x > DW - 1 - edge_w)).astype(np.float32) * (1.0 - sleeve)
    seam = np.zeros((DH, DW), np.float32)
    # stitches: dashes 6 mm long every 9 mm, 1.5 mm wide, 1.2 cm inside the edge of each sewn part
    dash = ((np.mod(x, 0.9 * CM) < 0.6 * CM) | False)
    dash_v = (np.mod(y, 0.9 * CM) < 0.6 * CM)
    width = 0.15 * CM
    for line in (hem_w - 1.2 * CM, DH - 1 - hem_w + 1.2 * CM):
        seam = np.maximum(seam, ((np.abs(y - line) < width) & dash & (x > sleeve_w) & (x < DW - edge_w)).astype(np.float32))
    seam = np.maximum(seam, ((np.abs(x - (DW - 1 - edge_w + 1.2 * CM)) < width) & dash_v & (y > hem_w * 0.5) & (y < DH - hem_w * 0.5)).astype(np.float32))
    seam = np.maximum(seam, ((np.abs(x - (sleeve_w - 0.8 * CM)) < width) & dash_v).astype(np.float32))
    # the edges of the folds, where the cloth doubles: soft steps for the normal map
    fold = np.clip(1.0 - np.minimum.reduce([np.abs(y - hem_w), np.abs(y - (DH - 1 - hem_w)), np.abs(x - (DW - 1 - edge_w)), np.abs(x - sleeve_w)]) / (0.5 * CM), 0.0, 1.0)
    return sleeve, hem, seam, fold


def letter_layers(letter):
    """Letter and frame masks at the drawing size, centred a little toward the free edge (the sleeve takes 7 cm)"""
    cx, cy = DW * 0.53, DH * 0.5
    side = DH * 0.70
    thick = DH * 0.045
    frame = Image.new("L", (DW, DH), 0)
    d = ImageDraw.Draw(frame)
    box = (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2)
    d.rounded_rectangle(box, radius=side * 0.06, fill=255)
    inner = (box[0] + thick, box[1] + thick, box[2] - thick, box[3] - thick)
    d.rounded_rectangle(inner, radius=max(side * 0.06 - thick, 1), fill=0)
    text = Image.new("L", (DW, DH), 0)
    d = ImageDraw.Draw(text)
    font = ImageFont.truetype(FONT, int(DH * 0.52))
    left, top, right, bottom = d.textbbox((0, 0), letter, font=font)
    d.text((cx - (left + right) / 2, cy - (top + bottom) / 2), letter, font=font, fill=255)
    return np.asarray(text, np.float32) / 255.0, np.asarray(frame, np.float32) / 255.0


def squeeze(a):
    """Drawing size to texture size (area filter)"""
    return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 65535.0).astype(np.uint16)).resize((TW, TH), Image.Resampling.BOX), np.float32) / 65535.0


def shade_layer(sleeve, hem, seam):
    """Shade of the cloth: 1 clean, darker on the double cloth, the seams, grime toward the foot and fading patches"""
    y = np.mgrid[0:DH, 0:DW][0].astype(np.float32) / DH
    patches = noise(DH, DW, 1.8, 11, (1.0, 1.6))
    grime = noise(DH, DW, 1.2, 12)
    shade = 1.0 - 0.10 * (patches - 0.5) * 2.0
    shade *= 1.0 - 0.14 * np.clip((y - 0.55) / 0.45, 0.0, 1.0) * (0.6 + 0.4 * grime)
    shade *= 1.0 - 0.18 * sleeve - 0.08 * hem
    shade *= 1.0 - 0.35 * seam
    return np.clip(shade, 0.0, 1.0)


def normal_map(height, strength):
    """DirectX normal map of a height field (green down, as Unreal reads them), edges clamped"""
    p = np.pad(height, 1, mode="edge")
    dx = (p[1:-1, 2:] - p[1:-1, :-2]) * 0.5 * strength
    dy = (p[2:, 1:-1] - p[:-2, 1:-1]) * 0.5 * strength
    n = np.stack([-dx, dy, np.ones_like(height)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255.0 + 0.5).clip(0, 255).astype(np.uint8)


def cloth_height(sleeve, hem, seam, fold):
    """Creases running from the pole toward the free edge and the foot (a flag pulled from its sleeve), the double cloth
    raised a little, the seams sunk, the grain of the canvas"""
    h, w = DH, DW
    # long creases: noise stretched along a direction 20 degrees below the length of the flag
    creases = noise(h, w, 2.2, 21, (0.25, 1.0))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    shift = (xx * 0.35).astype(np.int32)
    creases = creases[(yy.astype(np.int32) - shift) % h, xx.astype(np.int32)]
    # fewer creases near the sleeve, where the pole holds the cloth
    creases *= 0.4 + 0.6 * np.clip(xx / (w * 0.3), 0.0, 1.0)
    grain = noise(h, w, 0.6, 22)
    height = creases * 6.0 + (sleeve + hem) * 0.8 + fold * 0.6 - seam * 0.5 + grain * 0.25
    return height


def main(out):
    os.makedirs(out, exist_ok=True)
    sleeve, hem, seam, fold = band_masks()
    shade = shade_layer(sleeve, hem, seam)
    wear = noise(DH, DW, 0.9, 31)
    for letter in LETTERS:
        text, frame = letter_layers(letter)
        # the print worn a little: thin spots where the noise is low, never holes
        text *= 0.82 + 0.18 * np.clip((wear - 0.25) / 0.5, 0.0, 1.0)
        frame *= 0.82 + 0.18 * np.clip((wear - 0.25) / 0.5, 0.0, 1.0)
        rgb = np.stack([squeeze(text), squeeze(frame), squeeze(shade)], axis=-1)
        path = os.path.join(out, "T_SF_FlagMarks_%s.png" % letter)
        Image.fromarray((rgb * 255.0 + 0.5).clip(0, 255).astype(np.uint8)).save(path)
        print("wrote %s (letter cover %.3f, frame cover %.3f, mean shade %.3f)" % (path, float(np.mean(rgb[..., 0])), float(np.mean(rgb[..., 1])), float(np.mean(rgb[..., 2]))))
    height = squeeze(cloth_height(sleeve, hem, seam, fold) / 8.0) * 8.0
    nm = normal_map(height, 3.0)
    path = os.path.join(out, "T_SF_FlagCloth_N.png")
    Image.fromarray(nm).save(path)
    print("wrote %s (mean z %.3f)" % (path, float(np.mean(nm[..., 2])) / 255.0))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else r"D:\StrikeForce_Storage\Work\Lot24\flag_tex")
