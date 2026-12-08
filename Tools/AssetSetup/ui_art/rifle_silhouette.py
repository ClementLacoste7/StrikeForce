"""Lot 22: the HUD silhouette of the rifle of the Assault class, drawn from the dump of the pack rifle
(Tools/AssetSetup/setup_lot22_rifle.py, stage dump): same drawing as weapon_silhouettes.py, muzzle to the right.
Usage: python rifle_silhouette.py <rifle_mesh.json> <output png>
Then the stage icon of setup_lot22_rifle.py imports it."""
import json
import sys

from PIL import Image, ImageDraw

data = json.load(open(sys.argv[1], encoding="utf-8"))
verts, tris = data["vertices"], data["triangles"]
W, H, SS = 512, 192, 4
# the barrel of the pack rifle runs along +Y, its up is Z
pts = [(v[1], v[2]) for v in verts]
u0, u1 = min(p[0] for p in pts), max(p[0] for p in pts)
v0, v1 = min(p[1] for p in pts), max(p[1] for p in pts)
margin = 10
scale = min((W - 2 * margin) / (u1 - u0), (H - 2 * margin) / (v1 - v0))
ox = (W - (u1 - u0) * scale) / 2
oy = (H - (v1 - v0) * scale) / 2
img = Image.new("L", (W * SS, H * SS), 0)
draw = ImageDraw.Draw(img)
for t in tris:
    draw.polygon([((pts[i][0] - u0) * scale * SS + ox * SS, (H - ((pts[i][1] - v0) * scale + oy)) * SS) for i in t], fill=255)
rgba = Image.new("RGBA", (W, H), (255, 255, 255, 0))
rgba.putalpha(img.resize((W, H), Image.LANCZOS))
rgba.save(sys.argv[2])
print("written", sys.argv[2])
