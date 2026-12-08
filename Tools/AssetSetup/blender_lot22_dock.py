# Strike Force - Lot 22: pieces of the Dockside map, modelled in Blender (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot22_dock.py -- <output folder>
#
#   SM_Dock_RainShell   the surface the rain is drawn on: an open cylinder of 1 m of radius and 10 m of height around its
#                       origin, mapped once around and once along its height (AShooterWeather scales three of them)
#   SM_Dock_Bollard     mooring bollard of a quay, 0.55 m
#   SM_Dock_LightMast   lighting mast of a container yard, 16 m, six floodlights on a ring
#   SM_Dock_Crane       ship to shore gantry crane, 36 m: four legs 14 m apart across the quay and 10 m along it, machinery
#                       house, boom over the water with its stays, trolley, spreader hanging from its cables
# Units: meters. The crane and the mast stand on z = 0; the boom of the crane points to -X, its rails run along Y.
# Materials (slots, MI_R4_<slot> in the game): Dock_Rain, Metal_Frame, Metal_Galvanized, Lamp_Glass, Paint_Blue, Metal_White,
# Glass_Dirty, Beacon_Red, Paint_Yellow. SF_KIT_PREVIEW=<folder>: a picture of each piece.

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import blender_lot21_kit as k21  # noqa: E402
import bpy  # noqa: E402

k20 = k21.k20
kit = k20.kit
box, bevel, join, mesh_object = kit.box, kit.bevel, kit.join, kit.mesh_object
paint, cylinder, lathe, finish = k20.paint, k20.cylinder, k20.lathe, k20.finish
moved, collision = k21.moved, k21.collision
k20.COLORS.update({"Dock_Rain": (0.7, 0.75, 0.8), "Paint_Blue": (0.08, 0.2, 0.55), "Paint_Yellow": (0.85, 0.6, 0.05), "Glass_Dirty": (0.08, 0.1, 0.12)})


def rain_shell(name):
    kit.reset()
    sides = 32
    verts, faces = [], []
    for z in (-5.0, 5.0):
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            verts.append((math.cos(a), math.sin(a), z))
    for k in range(sides):
        j = (k + 1) % sides
        # seen from the axis
        faces.append((k, sides + k, sides + j, j))
    ob = mesh_object(name, verts, faces)
    layer = ob.data.uv_layers.new(name="UVMap")
    for poly in ob.data.polygons:
        k = poly.index
        for loop, (u, v) in zip(poly.loop_indices, ((k, 0.0), (k, 1.0), (k + 1, 1.0), (k + 1, 0.0))):
            layer.data[loop].uv = (u / sides, v)
    paint(ob, "Dock_Rain", normals=False)
    kit.shade(ob, 80.0)
    k20.export(name, [ob])


def bollard(name):
    kit.reset()
    body = lathe("body", [(0.25, 0.0), (0.25, 0.035), (0.14, 0.07), (0.12, 0.33), (0.2, 0.4), (0.22, 0.46), (0.18, 0.52), (0.0, 0.55)], 16)
    horn = cylinder("horn", 0.05, (-0.3, 0.0, 0.3), (0.3, 0.0, 0.3), 8)
    ob = paint(join([body, horn], "bollard"), "Metal_Frame")
    finish(name, [ob], [collision(name, 0, -0.22, 0.22, -0.22, 0.22, 0.0, 0.55)], smooth=50.0)


def light_mast(name):
    kit.reset()
    H = 16.0
    pole = cylinder("pole", 0.24, (0.0, 0.0, 0.0), (0.0, 0.0, H), 12, 0.13)
    base = lathe("base", [(0.45, 0.0), (0.45, 0.06), (0.3, 0.1), (0.26, 0.5)], 12)
    ring = k20.ring("ring", 0.95, 1.05, H - 0.5, H - 0.42, 12)
    spokes = [cylinder("spoke", 0.03, (0.0, 0.0, H - 0.46), (math.cos(a), math.sin(a), H - 0.46), 6) for a in (0.0, math.pi * 2 / 3, math.pi * 4 / 3)]
    parts = [paint(join([pole, base, ring] + spokes, "pole"), "Metal_Galvanized")]
    heads, lenses = [], []
    for k in range(6):
        a = math.radians(60.0 * k)
        head = box("head", -0.26, 0.26, 0.0, 0.3, -0.2, 0.2)
        bevel(head, 0.015, 1)
        lens = box("lens", -0.23, 0.23, 0.3, 0.308, -0.17, 0.17)
        for ob in (head, lens):
            # tilted 40 degrees down toward +Y, pushed out to the ring, turned around the mast
            moved(ob, rotation=(math.radians(-40.0), 0.0, 0.0))
            moved(ob, location=(0.0, 1.0, H - 0.35))
            moved(ob, rotation=(0.0, 0.0, a))
        heads.append(head)
        lenses.append(lens)
    parts.append(paint(join(heads, "heads"), "Metal_Frame"))
    parts.append(paint(join(lenses, "lenses"), "Lamp_Glass"))
    finish(name, parts, [collision(name, 0, -0.3, 0.3, -0.3, 0.3, 0.0, 4.0)], smooth=40.0)


def beam(name, p0, p1, width, height):
    """A box girder from p0 to p1 (in the XZ plane or along Y): width across, height in section"""
    (x0, y0, z0), (x1, y1, z1) = p0, p1
    length = math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2)
    ob = box(name, 0.0, length, -width * 0.5, width * 0.5, -height * 0.5, height * 0.5)
    yaw = math.atan2(y1 - y0, x1 - x0)
    pitch = -math.atan2(z1 - z0, math.hypot(x1 - x0, y1 - y0))
    moved(ob, rotation=(0.0, pitch, 0.0))
    moved(ob, rotation=(0.0, 0.0, yaw))
    return moved(ob, location=(x0, y0, z0))


def crane(name):
    kit.reset()
    LX, LY = 7.0, 5.0       # half distance between the legs, across and along the quay
    HP = 21.0               # top of the portal
    blue, white, dark, glass, red, yellow = [], [], [], [], [], []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            leg = box("leg", sx * LX - 0.5, sx * LX + 0.5, sy * LY - 0.45, sy * LY + 0.45, 0.6, HP)
            bevel(leg, 0.03, 1)
            blue.append(leg)
            # bogies on the rail
            dark.append(box("bogie", sx * LX - 0.6, sx * LX + 0.6, sy * LY - 1.5, sy * LY + 1.5, 0.0, 0.6))
            yellow.append(box("bumper", sx * LX - 0.3, sx * LX + 0.3, sy * (LY + 1.5), sy * (LY + 1.75), 0.15, 0.5))
        # sill beam over the heads, portal beam at the top, braces between them
        blue.append(box("sill", sx * LX - 0.4, sx * LX + 0.4, -LY, LY, 4.0, 5.0))
        blue.append(box("top", sx * LX - 0.45, sx * LX + 0.45, -LY, LY, HP - 1.2, HP))
        blue.append(beam("brace", (sx * LX, -LY, 5.0), (sx * LX, 0.0, 12.5), 0.35, 0.35))
        blue.append(beam("brace", (sx * LX, LY, 5.0), (sx * LX, 0.0, 12.5), 0.35, 0.35))
        blue.append(beam("brace", (sx * LX, 0.0, 12.5), (sx * LX, -LY, HP - 1.2), 0.3, 0.3))
        blue.append(beam("brace", (sx * LX, 0.0, 12.5), (sx * LX, LY, HP - 1.2), 0.3, 0.3))
    for sy in (-1.0, 1.0):
        blue.append(box("cross", -LX, LX, sy * LY - 0.4, sy * LY + 0.4, HP - 1.2, HP))
        # the boom over the water (-X) and the back reach, two girders with the trolley between them
        blue.append(box("boom", -31.0, 15.0, sy * 2.2 - 0.35, sy * 2.2 + 0.35, HP + 1.0, HP + 2.2))
        # stays from the apex of the A frame to the boom, and back
        for x in (-28.0, -16.0):
            dark.append(beam("stay", (-3.0, sy * 2.2, HP + 13.0), (x, sy * 2.2, HP + 2.2), 0.14, 0.14))
        dark.append(beam("backstay", (-3.0, sy * 2.2, HP + 13.0), (13.0, sy * 2.2, HP + 2.2), 0.14, 0.14))
        blue.append(beam("frame", (-7.0, sy * 2.2, HP), (-3.0, sy * 2.2, HP + 13.0), 0.5, 0.5))
        blue.append(beam("frame", (2.0, sy * 2.2, HP), (-3.0, sy * 2.2, HP + 13.0), 0.5, 0.5))
    for x in (-31.0, -20.0, -9.0, 15.0):
        blue.append(box("tie", x - 0.2, x + 0.2, -2.2, 2.2, HP + 1.2, HP + 2.0))
    blue.append(box("apex", -3.3, -2.7, -2.4, 2.4, HP + 12.7, HP + 13.2))
    # machinery house behind the legs, its roof walkway
    house = box("house", 1.0, 13.0, -3.6, 3.6, HP + 2.2, HP + 6.0)
    bevel(house, 0.05, 1)
    white.append(house)
    dark.append(box("vents", 12.95, 13.05, -2.5, 2.5, HP + 3.0, HP + 5.0))
    # operator cabin under the boom, the trolley and the spreader on its cables
    cabin = box("cabin", -12.5, -10.0, -1.1, 1.1, HP - 1.6, HP + 0.9)
    bevel(cabin, 0.04, 1)
    white.append(cabin)
    glass.append(box("pane", -12.56, -12.5, -0.95, 0.95, HP - 1.4, HP + 0.3))
    glass.append(box("floor pane", -12.4, -11.0, -0.9, 0.9, HP - 1.66, HP - 1.6))
    dark.append(box("trolley", -17.5, -13.5, -2.6, 2.6, HP + 0.5, HP + 1.0))
    for x in (-17.0, -14.0):
        for y in (-1.0, 1.0):
            dark.append(cylinder("cable", 0.03, (x, y, HP + 0.5), (x, y, 12.2), 5))
    yellow.append(box("spreader", -18.55, -12.45, -1.25, 1.25, 11.8, 12.2))
    dark.append(box("head block", -16.5, -14.5, -0.8, 0.8, 12.2, 12.6))
    # stairs tower on a leg: landings
    for z in (5.0, 9.0, 13.0, 17.0):
        dark.append(box("landing", LX + 0.5, LX + 1.7, LY - 2.4, LY - 0.5, z, z + 0.08))
        dark.append(beam("flight", (LX + 1.1, LY - 0.6, z), (LX + 1.1, LY - 2.3, min(z + 4.0, HP)), 0.7, 0.08))
    for (x, y, z) in ((-3.0, 0.0, HP + 13.3), (-31.0, 2.2, HP + 2.3), (-31.0, -2.2, HP + 2.3), (15.0, 0.0, HP + 2.3)):
        red.append(box("beacon", x - 0.12, x + 0.12, y - 0.12, y + 0.12, z, z + 0.25))
    # Lot 23: what a crane of a port shows from the quay, and that the boxes of Lot 22 did not have
    # walkways along the outside of the two girders of the boom, their grating, posts and two rails
    for sy in (-1.0, 1.0):
        y_in, y_out = sy * 2.55, sy * 3.35
        dark.append(box("walkway", -30.5, 14.5, min(y_in, y_out), max(y_in, y_out), HP + 0.95, HP + 1.02))
        x = -30.5
        while x <= 14.6:
            white.append(box("post", x - 0.03, x + 0.03, y_out - 0.03, y_out + 0.03, HP + 1.02, HP + 2.1))
            x += 1.5
        for z in (HP + 1.55, HP + 2.08):
            white.append(box("rail", -30.5, 14.5, y_out - 0.025, y_out + 0.025, z, z + 0.05))
    # the portal braced along the quay as across it, a cross beam at mid height and its diagonals
    for sy in (-1.0, 1.0):
        blue.append(box("mid beam", -LX, LX, sy * LY - 0.3, sy * LY + 0.3, 12.2, 12.8))
        blue.append(beam("diagonal", (-LX, sy * LY, 5.0), (LX, sy * LY, 12.2), 0.28, 0.28))
        blue.append(beam("diagonal", (LX, sy * LY, 12.8), (-LX, sy * LY, HP - 1.2), 0.28, 0.28))
    # yellow and black bands at the foot of the legs, where trucks pass
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for k in range(3):
                z = 0.7 + k * 0.7
                yellow.append(box("band", sx * LX - 0.53, sx * LX + 0.53, sy * LY - 0.48, sy * LY + 0.48, z, z + 0.35))
    # the stairs of the leg get their handrails, the landings their guard
    for z in (5.0, 9.0, 13.0, 17.0):
        white.append(beam("handrail", (LX + 1.45, LY - 0.6, z + 1.0), (LX + 1.45, LY - 2.3, min(z + 4.0, HP) + 1.0), 0.05, 0.05))
        white.append(box("guard", LX + 1.65, LX + 1.72, LY - 2.4, LY - 0.5, z + 1.0, z + 1.05))
    # the machinery house: a door, a row of windows, a rail around its roof, a lamp over the door
    dark.append(box("door", 12.98, 13.04, 1.0, 2.0, HP + 2.2, HP + 4.3))
    glass.append(box("windows", 2.0, 11.0, -3.62, -3.58, HP + 4.2, HP + 5.0))
    glass.append(box("windows", 2.0, 11.0, 3.58, 3.62, HP + 4.2, HP + 5.0))
    for (x0, x1, y0, y1) in ((1.0, 13.0, -3.6, -3.55), (1.0, 13.0, 3.55, 3.6), (1.0, 1.05, -3.6, 3.6), (12.95, 13.0, -3.6, 3.6)):
        white.append(box("roof rail", x0, x1, y0, y1, HP + 6.9, HP + 6.95))
    for x in (1.0, 4.0, 7.0, 10.0, 13.0):
        for y in (-3.6, 3.6):
            white.append(box("roof post", x - 0.03, x + 0.03, y - 0.03, y + 0.03, HP + 6.0, HP + 6.95))
    glass.append(box("door lamp", 13.0, 13.2, 1.3, 1.7, HP + 4.5, HP + 4.65))
    # the cable of the trolley hangs in loops along the boom on its runners
    for x in (-10.0, -6.5, -3.0, 0.5):
        dark.append(cylinder("festoon", 0.04, (x, 2.0, HP + 0.95), (x + 1.75, 2.0, HP + 0.35), 5))
        dark.append(cylinder("festoon", 0.04, (x + 1.75, 2.0, HP + 0.35), (x + 3.5, 2.0, HP + 0.95), 5))
    parts = [paint(join(blue, "structure"), "Paint_Blue"), paint(join(white, "house"), "Metal_White"), paint(join(dark, "dark"), "Metal_Frame"),
             paint(join(glass, "glass"), "Glass_Dirty"), paint(join(red, "beacons"), "Beacon_Red"), paint(join(yellow, "yellow"), "Paint_Yellow")]
    cols = []
    k = 0
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cols.append(collision(name, k, sx * LX - 0.6, sx * LX + 0.6, sy * LY - 1.5, sy * LY + 1.5, 0.0, 0.6))
            cols.append(collision(name, k + 1, sx * LX - 0.5, sx * LX + 0.5, sy * LY - 0.45, sy * LY + 0.45, 0.6, 12.0))
            k += 2
    finish(name, parts, cols, smooth=30.0, uv=4.0)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        print("usage: blender -b -P blender_lot22_dock.py -- <output folder>")
        return
    kit.OUT = args[0]
    os.makedirs(kit.OUT, exist_ok=True)
    for name, build in (("SM_Dock_RainShell", rain_shell), ("SM_Dock_Bollard", bollard), ("SM_Dock_LightMast", light_mast), ("SM_Dock_Crane", crane)):
        build(name)
        print("built", name)


if __name__ == "__main__":
    main()
