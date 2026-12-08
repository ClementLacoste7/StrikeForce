"""Lot 22: the HUD silhouette of the sidearm, drawn from the dump of the three pieces of the remodelled pistol
(Tools/AssetSetup/setup_lot22_pistol_icon.py, stage dump): same drawing as weapon_silhouettes.py, muzzle to the right,
grip down. The barrel is the longest side of the weapon, its height the second longest; the magazine tells where the grip
is, so which way is down and which end is the back.
Usage: python pistol_silhouette.py <pistol_mesh.json> <output png>
Then the stage icon of setup_lot22_pistol_icon.py imports it."""
import json
import sys

from PIL import Image, ImageDraw

data = json.load(open(sys.argv[1], encoding="utf-8"))
pieces = data["pieces"]
every = [v for piece in pieces.values() for v in piece["vertices"]]
extent = [max(v[i] for v in every) - min(v[i] for v in every) for i in range(3)]
barrel = max(range(3), key=lambda i: extent[i])
up = max((i for i in range(3) if i != barrel), key=lambda i: extent[i])


def middle(name, axis):
    values = [v[axis] for v in pieces[name]["vertices"]]
    return (min(values) + max(values)) / 2.0


mag = next(n for n in pieces if n.endswith("_Mag"))
slide = next(n for n in pieces if n.endswith("_Slide"))
# the magazine is under the slide and behind its middle
su = -1.0 if middle(mag, barrel) > middle(slide, barrel) else 1.0
sv = -1.0 if middle(mag, up) > middle(slide, up) else 1.0
W, H, SS = 512, 192, 4
margin = 10
pts = {name: [(v[barrel] * su, v[up] * sv) for v in piece["vertices"]] for name, piece in pieces.items()}
flat = [p for group in pts.values() for p in group]
u0, u1 = min(p[0] for p in flat), max(p[0] for p in flat)
v0, v1 = min(p[1] for p in flat), max(p[1] for p in flat)
scale = min((W - 2 * margin) / (u1 - u0), (H - 2 * margin) / (v1 - v0))
ox = (W - (u1 - u0) * scale) / 2
oy = (H - (v1 - v0) * scale) / 2
img = Image.new("L", (W * SS, H * SS), 0)
draw = ImageDraw.Draw(img)
for name, piece in pieces.items():
    group = pts[name]
    for t in piece["triangles"]:
        draw.polygon([((group[i][0] - u0) * scale * SS + ox * SS, (H - ((group[i][1] - v0) * scale + oy)) * SS) for i in t], fill=255)
rgba = Image.new("RGBA", (W, H), (255, 255, 255, 0))
rgba.putalpha(img.resize((W, H), Image.LANCZOS))
rgba.save(sys.argv[2])
print("written", sys.argv[2], "barrel axis", "xyz"[barrel], "up axis", "xyz"[up], "extent", [round(e, 1) for e in extent], "flips", su, sv)
