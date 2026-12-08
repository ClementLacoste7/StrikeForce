"""Lot 13: UI art drawn for Strike Force (emblem, icons, gradients). Original shapes, white icons tinted in UMG. Usage: make_ui_art.py <out_dir>"""
import math, os, sys
from PIL import Image, ImageDraw, ImageFilter

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
SS = 4


def canvas(w, h):
    img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def save(img, name, w, h):
    img.resize((w, h), Image.LANCZOS).save(os.path.join(out, name + ".png"))


def P(points, s=SS):
    return [(x * s, y * s) for x, y in points]


W = (255, 255, 255, 255)

# ---------------------------------------------------------------- emblem: chevron shield, steel wings and orange core
def emblem():
    n = 512
    img, d = canvas(n, n)
    steel_hi, steel_lo = (214, 220, 226, 255), (120, 128, 136, 255)
    orange, orange_dk = (242, 140, 24, 255), (196, 98, 10, 255)
    # outer wings (left and right), angled like a chevron pointing down
    left = [(40, 70), (200, 70), (256, 300), (256, 470), (150, 300)]
    right = [(472, 70), (312, 70), (256, 300), (256, 470), (362, 300)]
    d.polygon(P(left), fill=steel_hi)
    d.polygon(P(right), fill=steel_lo)
    # inner cut of the wings
    d.polygon(P([(110, 110), (180, 110), (256, 290), (256, 360), (175, 230)]), fill=(0, 0, 0, 0))
    d.polygon(P([(402, 110), (332, 110), (256, 290), (256, 360), (337, 230)]), fill=(0, 0, 0, 0))
    # orange core: arrow head pointing down
    d.polygon(P([(196, 150), (256, 150), (256, 330)]), fill=orange)
    d.polygon(P([(316, 150), (256, 150), (256, 330)]), fill=orange_dk)
    # crown: three orange teeth on top
    for i, (x0, x1) in enumerate(((176, 226), (231, 281), (286, 336))):
        top = 18 if i == 1 else 34
        d.polygon(P([(x0, 62), (x1, 62), ((x0 + x1) / 2, top)]), fill=orange if i != 2 else orange_dk)
    save(img, "T_UI_Emblem", 256, 256)


# ---------------------------------------------------------------- icons, 128 px, white
def icon(name, draw_fn, size=128):
    img, d = canvas(size, size)
    draw_fn(d, size)
    save(img, "T_UI_Icon_" + name, size, size)


def i_health(d, n):
    t = 30
    d.rectangle(P([(64 - t / 2 - 2, 18), (64 + t / 2 + 2, 110)]), fill=W)
    d.rectangle(P([(18, 64 - t / 2 - 2), (110, 64 + t / 2 + 2)]), fill=W)


def i_soldier(d, n):
    d.ellipse(P([(50, 8), (78, 36)]), fill=W)                        # head
    d.polygon(P([(42, 40), (86, 40), (92, 74), (80, 76), (78, 120), (66, 120), (64, 84), (62, 120), (50, 120), (48, 76), (36, 74)]), fill=W)
    d.polygon(P([(84, 44), (110, 58), (106, 64), (82, 54)]), fill=W)  # rifle arm


def i_ammo(d, n):
    for x in (30, 58, 86):
        d.rectangle(P([(x, 46), (x + 16, 112)]), fill=W)
        d.pieslice(P([(x, 26), (x + 16, 66)]), 180, 360, fill=W)
        d.rectangle(P([(x - 1, 100), (x + 17, 106)]), fill=(0, 0, 0, 0))


def i_skull(d, n):
    d.ellipse(P([(24, 14), (104, 86)]), fill=W)
    d.rectangle(P([(40, 70), (88, 108)]), fill=W)
    d.ellipse(P([(38, 42), (60, 64)]), fill=(0, 0, 0, 0))
    d.ellipse(P([(68, 42), (90, 64)]), fill=(0, 0, 0, 0))
    d.polygon(P([(64, 66), (58, 80), (70, 80)]), fill=(0, 0, 0, 0))
    for x in (50, 62, 74):
        d.rectangle(P([(x, 94), (x + 4, 108)]), fill=(0, 0, 0, 0))


def i_warning(d, n):
    d.polygon(P([(64, 10), (120, 112), (8, 112)]), fill=W)
    d.rectangle(P([(58, 42), (70, 82)]), fill=(0, 0, 0, 0))
    d.rectangle(P([(58, 90), (70, 102)]), fill=(0, 0, 0, 0))


def i_info(d, n):
    d.ellipse(P([(8, 8), (120, 120)]), fill=W)
    d.rectangle(P([(57, 52), (71, 100)]), fill=(0, 0, 0, 0))
    d.ellipse(P([(56, 26), (72, 42)]), fill=(0, 0, 0, 0))


def i_check(d, n):
    d.ellipse(P([(8, 8), (120, 120)]), fill=W)
    d.line(P([(34, 66), (56, 88), (96, 42)]), fill=(0, 0, 0, 0), width=14 * SS, joint="curve")


def i_target(d, n):
    for r, w in ((54, 9), (30, 9)):
        d.ellipse(P([(64 - r, 64 - r), (64 + r, 64 + r)]), outline=W, width=w * SS)
    d.ellipse(P([(56, 56), (72, 72)]), fill=W)


def i_crosshair(d, n):
    d.ellipse(P([(22, 22), (106, 106)]), outline=W, width=7 * SS)
    for a, b in (((64, 4), (64, 40)), ((64, 88), (64, 124)), ((4, 64), (40, 64)), ((88, 64), (124, 64))):
        d.line(P([a, b]), fill=W, width=7 * SS)


def i_gear(d, n):
    c = 64
    for k in range(8):
        a = k * math.pi / 4
        pts = []
        for da, r in ((-0.22, 40), (-0.16, 58), (0.16, 58), (0.22, 40)):
            pts.append((c + r * math.cos(a + da), c + r * math.sin(a + da)))
        d.polygon(P(pts), fill=W)
    d.ellipse(P([(c - 44, c - 44), (c + 44, c + 44)]), fill=W)
    d.ellipse(P([(c - 18, c - 18), (c + 18, c + 18)]), fill=(0, 0, 0, 0))


def i_headset(d, n):
    d.arc(P([(18, 14), (110, 104)]), 180, 360, fill=W, width=12 * SS)
    d.rounded_rectangle(P([(12, 60), (40, 110)]), radius=8 * SS, fill=W)
    d.rounded_rectangle(P([(88, 60), (116, 110)]), radius=8 * SS, fill=W)


def i_monitor(d, n):
    d.rectangle(P([(10, 18), (118, 90)]), outline=W, width=10 * SS)
    d.rectangle(P([(56, 90), (72, 106)]), fill=W)
    d.rectangle(P([(34, 104), (94, 114)]), fill=W)


def i_gamepad(d, n):
    d.rounded_rectangle(P([(8, 34), (120, 96)]), radius=26 * SS, fill=W)
    d.rectangle(P([(30, 58), (50, 66)]), fill=(0, 0, 0, 0))
    d.rectangle(P([(36, 52), (44, 72)]), fill=(0, 0, 0, 0))
    d.ellipse(P([(80, 50), (92, 62)]), fill=(0, 0, 0, 0))
    d.ellipse(P([(92, 62), (104, 74)]), fill=(0, 0, 0, 0))


def i_keyboard(d, n):
    d.rounded_rectangle(P([(6, 30), (122, 100)]), radius=8 * SS, outline=W, width=8 * SS)
    for row, y in enumerate((44, 60)):
        for k in range(6):
            x = 18 + k * 16 + (4 if row else 0)
            d.rectangle(P([(x, y), (x + 9, y + 9)]), fill=W)
    d.rectangle(P([(32, 78), (96, 87)]), fill=W)


def i_sliders(d, n):
    for y, x in ((30, 82), (64, 40), (98, 70)):
        d.rectangle(P([(12, y - 4), (116, y + 4)]), fill=W)
        d.rectangle(P([(x - 8, y - 14), (x + 8, y + 14)]), fill=W)


def i_chevron(d, n):
    d.polygon(P([(38, 14), (96, 64), (38, 114), (38, 86), (64, 64), (38, 42)]), fill=W)


def i_clock(d, n):
    d.ellipse(P([(10, 10), (118, 118)]), outline=W, width=10 * SS)
    d.line(P([(64, 64), (64, 32)]), fill=W, width=9 * SS)
    d.line(P([(64, 64), (88, 76)]), fill=W, width=9 * SS)


def i_trophy(d, n):
    d.polygon(P([(30, 14), (98, 14), (92, 58), (64, 76), (36, 58)]), fill=W)
    d.rectangle(P([(58, 74), (70, 96)]), fill=W)
    d.rectangle(P([(38, 96), (90, 110)]), fill=W)
    d.arc(P([(8, 18), (44, 58)]), 90, 270, fill=W, width=8 * SS)
    d.arc(P([(84, 18), (120, 58)]), 270, 90, fill=W, width=8 * SS)


def i_shield(d, n):
    d.polygon(P([(64, 6), (114, 24), (110, 72), (64, 122), (18, 72), (14, 24)]), fill=W)


for name, fn in (("Health", i_health), ("Soldier", i_soldier), ("Ammo", i_ammo), ("Skull", i_skull), ("Warning", i_warning), ("Info", i_info),
                 ("Check", i_check), ("Target", i_target), ("Crosshair", i_crosshair), ("Gear", i_gear), ("Headset", i_headset),
                 ("Monitor", i_monitor), ("Gamepad", i_gamepad), ("Keyboard", i_keyboard), ("Sliders", i_sliders), ("Chevron", i_chevron),
                 ("Clock", i_clock), ("Trophy", i_trophy), ("Shield", i_shield)):
    icon(name, fn)
emblem()

# ---------------------------------------------------------------- gradients (white, alpha ramps, tinted in UMG)
def smooth(t):
    return t * t * (3 - 2 * t)


g = Image.new("RGBA", (512, 4))
for x in range(512):
    a = int(255 * smooth(1 - x / 511))
    for y in range(4):
        g.putpixel((x, y), (255, 255, 255, a))
g.save(os.path.join(out, "T_UI_GradientH.png"))
g = Image.new("RGBA", (4, 256))
for y in range(256):
    a = int(255 * smooth(y / 255))
    for x in range(4):
        g.putpixel((x, y), (255, 255, 255, a))
g.save(os.path.join(out, "T_UI_GradientV.png"))
v = Image.new("RGBA", (256, 256))
for y in range(256):
    for x in range(256):
        dx, dy = (x - 127.5) / 127.5, (y - 127.5) / 127.5
        r = math.sqrt(dx * dx * 0.8 + dy * dy)
        a = int(255 * smooth(min(1.0, max(0.0, (r - 0.55) / 0.6))))
        v.putpixel((x, y), (255, 255, 255, a))
v.save(os.path.join(out, "T_UI_Vignette.png"))
# angled panel tab (parallelogram end, used by the score bar)
img, d = canvas(64, 64)
d.polygon(P([(0, 0), (64, 0), (40, 64), (0, 64)]), fill=W)
save(img, "T_UI_SlantRight", 64, 64)
img, d = canvas(64, 64)
d.polygon(P([(0, 0), (64, 0), (64, 64), (24, 64)]), fill=W)
save(img, "T_UI_SlantLeft", 64, 64)
print("done", len(os.listdir(out)))
