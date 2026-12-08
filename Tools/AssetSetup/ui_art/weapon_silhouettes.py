"""Side silhouettes of the weapon meshes (white on transparent), from weapon_meshes.json. Usage: silhouettes.py <out_dir> [name:flipU:flipV ...]"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "weapon_meshes.json")))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
flips = {}
for arg in sys.argv[2:]:
    name, fu, fv = arg.split(":")
    flips[name] = (fu == "1", fv == "1")
W, H, SS = 512, 192, 4
for name, entry in data.items():
    verts = entry.get("vertices")
    if not verts:
        continue
    ext = [max(v[i] for v in verts) - min(v[i] for v in verts) for i in range(3)]
    if False:
        m = entry["muzzle"][:3]
        barrel = max(range(3), key=lambda i: abs(m[i] - (max(v[i] for v in verts) + min(v[i] for v in verts)) / 2))
        sign = 1 if m[barrel] > (max(v[barrel] for v in verts) + min(v[barrel] for v in verts)) / 2 else -1
    else:
        barrel = max(range(3), key=lambda i: ext[i])
        sign = 1
    others = [i for i in range(3) if i != barrel]
    up = max(others, key=lambda i: ext[i])
    fu, fv = flips.get(name, (False, False))
    su = sign * (-1 if fu else 1)
    sv = -1 if fv else 1
    pts = [(v[barrel] * su, v[up] * sv) for v in verts]
    u0, u1 = min(p[0] for p in pts), max(p[0] for p in pts)
    v0, v1 = min(p[1] for p in pts), max(p[1] for p in pts)
    margin = 10
    scale = min((W - 2 * margin) / (u1 - u0), (H - 2 * margin) / (v1 - v0))
    ox = (W - (u1 - u0) * scale) / 2
    oy = (H - (v1 - v0) * scale) / 2
    img = Image.new("L", (W * SS, H * SS), 0)
    d = ImageDraw.Draw(img)
    for t in entry["triangles"]:
        poly = [((pts[i][0] - u0) * scale * SS + ox * SS, (H - ((pts[i][1] - v0) * scale + oy)) * SS) for i in t]
        d.polygon(poly, fill=255)
    alpha = img.resize((W, H), Image.LANCZOS)
    rgba = Image.new("RGBA", (W, H), (255, 255, 255, 0))
    rgba.putalpha(alpha)
    rgba.save(os.path.join(out, "T_UI_Weapon_%s.png" % name))
    print(name, "barrel axis", "xyz"[barrel], "up", "xyz"[up], "extent", [round(e, 1) for e in ext])
