# Strike Force - Lot 24: the pieces of Varnovo, a small town of Eastern Europe at the end of winter, modelled in Blender
# (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot24_town.py -- <output folder> [name ...]
#
# Without names every piece is built. Helpers of blender_lot19_kit.py to blender_lot22_kit.py (same folder). Units: meters.
# Each part carries a Blender material named after the R4 material instance it takes in Unreal (MI_R4_<name>): the
# importer (import_lot24_town.py) assigns the instances by slot name. SF_KIT_PREVIEW=<folder>: a picture of each piece.
#
# Street pieces (origin: the middle of the footprint, on the ground; length along X):
#   SM_Town_Car           a saloon of the 1980s, 4.1 x 1.62 x 1.42 m: lofted body with round wheel arches (first slot, its
#                         paint changed by the builder), translucent glass house leaning in (slot Glass_Car) over the
#                         seats, the dashboard and the wheel, pillars and roof, bumpers, round lamps in chrome rings,
#                         grille of slats, plates, rubbing strips, wheels set into their tyres, rust along the sills
#   SM_Town_CarWreck      the same car burnt out: no glass, rusted and blackened, sitting on its rims
#   SM_Town_Kiosk         a news kiosk, 2.4 x 1.8 x 2.55 m: panels, glazing with its bars, sign band, roof
#   SM_Town_BusShelter    a bus shelter, 4.0 x 1.6 x 2.6 m: steel posts, back and side panes, sloping roof, bench
#   SM_Town_Monument      a monument of the square: two steps, a pedestal and its plaque, a soldier in a greatcoat in bronze
#   SM_Town_Bench         a park bench, 1.8 m: cast legs, three seat slats, two back slats
#   SM_Town_BareTree_A/B  winter trees without leaves, 7 and 9 m: trunk and three orders of branches
#   SM_Town_SnowPile_A/B/C  heaps of dirty snow pushed against walls and kerbs, 1.6 to 3.2 m long
#   SM_Town_Playground    climbing frame and swing set of a courtyard
#   SM_Town_Dumpster      steel refuse container on wheels, 1.9 x 1.1 x 1.3 m
#   SM_Town_LowFence      a 2 m section of the low railing of a courtyard
#   SM_Town_StreetSign    a street name plate on its pole
# Facade pieces (the wall is the plane y = 0 and the piece stands on its outer side, +y; X along the wall, Z up):
#   SM_Town_GarageDoors   the double steel doors of a garage, 2.6 x 2.2 m in their frame, ribbed leaves
#   SM_Town_GarageDoorsOpen  the same, one leaf swung open
#   SM_Town_Balcony       the balcony of a panel block: slab, precast front, side walls, rail
# Interiors (origin on the floor, the back of the piece against the wall at y = 0, standing toward -y):
#   SM_Town_Sofa, SM_Town_Bed, SM_Town_Wardrobe, SM_Town_KitchenUnit, SM_Town_WoodTable, SM_Town_WoodChair, SM_Town_TV,
#   SM_Town_Radiator, SM_Town_Fridge

import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import blender_lot22_kit as k22  # noqa: E402
import bpy  # noqa: E402

k21 = k22.k21
k20 = k22.k20
kit = k20.kit
box, prism, bevel, shade, join, mesh_object = kit.box, kit.prism, kit.bevel, kit.shade, kit.join, kit.mesh_object
paint, cylinder, tube, finish, lathe = k20.paint, k20.cylinder, k20.tube, k20.finish, k20.lathe
moved, collision = k21.moved, k21.collision
flat, two_sided = k22.flat, k22.two_sided
k20.COLORS.update({"CarPaint_Red": (0.45, 0.06, 0.04), "Bronze": (0.25, 0.2, 0.12), "Snow_Dirty": (0.78, 0.78, 0.8), "Wood_Varnish": (0.35, 0.18, 0.08),
                   "Fabric_Brown": (0.3, 0.2, 0.13), "Fabric_Blue": (0.18, 0.24, 0.4), "Paint_Green": (0.1, 0.3, 0.15), "Glass_Dirty": (0.3, 0.35, 0.38),
                   "DeadWood": (0.25, 0.2, 0.15), "Concrete_Precast": (0.6, 0.6, 0.58), "Wall_Dark": (0.15, 0.15, 0.15),
                   "Glass_Car": (0.1, 0.12, 0.14), "Paint_Yellow": (0.85, 0.6, 0.05)})


def side_extrude(name, profile, y0, y1):
    """Extrusion along Y of a closed profile [(x, z)] counter clockwise seen from -Y (a side view)"""
    n = len(profile)
    v = [(x, y0, z) for x, z in profile] + [(x, y1, z) for x, z in profile]
    f = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        f.append((j, i, n + i, n + j))
    return mesh_object(name, v, f)


def wheel_y(x, y, z, radius, width, rim_only=False):
    """A wheel whose axle runs along Y: tyre and hub (or the bare rim of a burnt car)"""
    parts = []
    side = 1.0 if y > 0 else -1.0
    if not rim_only:
        # Lot 24, cycle 17: the grey disc standing out of the tyre (18 sides) read as a toy wheel in the films. A rounder
        # tyre, a dark painted steel wheel set back into it, a small bright cap and its ring of nuts
        # the tyre is a ring (a lathe around its axle, turned from Z onto Y) so that the wheel can sit inside it
        h, ri = width / 2, radius * 0.58
        profile = [(ri, -h), (radius - 0.035, -h), (radius - 0.008, -h + 0.02), (radius, -h + 0.05), (radius, h - 0.05),
                   (radius - 0.008, h - 0.02), (radius - 0.035, h), (ri, h), (ri, -h)]
        tyre = moved(lathe("tyre", profile, sides=30, cap=False), (x, y, z), (math.radians(-90.0), 0.0, 0.0))
        parts.append(paint(tyre, "Rubber_Black"))
        face = y + side * (h - 0.03)
        steel = cylinder("steel", radius * 0.6, (x, y - side * (h - 0.02), z), (x, face, z), sides=24)
        parts.append(paint(steel, "Metal_Frame"))
        cap = cylinder("cap", radius * 0.24, (x, face, z), (x, face + side * 0.02, z), radius1=radius * 0.2, sides=16)
        parts.append(paint(cap, "Metal_Galvanized"))
        for k in range(4):
            a = math.radians(45.0 + 90.0 * k)
            nx, nz = x + math.cos(a) * radius * 0.33, z + math.sin(a) * radius * 0.33
            parts.append(paint(cylinder("nut", 0.012, (nx, face, nz), (nx, face + side * 0.012, nz), sides=6), "Metal_Galvanized"))
        return parts
    hub_r = radius * 0.66
    hub = cylinder("hub", hub_r, (x, y + side * width * 0.3, z), (x, y + side * (width / 2 + 0.01), z), sides=16)
    parts.append(paint(hub, "Steel_Rusted"))
    rim = cylinder("rim", hub_r, (x, y - width * 0.3, z), (x, y + width * 0.3, z), sides=16)
    parts.append(paint(rim, "Wall_Dark"))
    return parts


# =====================================================================================================================
# Street
# =====================================================================================================================

CAR_WHEEL_X, CAR_WHEEL_R, CAR_ARCH_R = 1.27, 0.31, 0.37


def car_body_top(x):
    """Height of the body below the belt along the car (side view): the bonnet falls to the nose, the boot stays level"""
    pts = [(-2.06, 0.74), (-2.0, 0.83), (-1.9, 0.86), (-1.12, 0.865), (0.86, 0.85), (1.9, 0.80), (2.0, 0.76), (2.06, 0.70)]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0)
            return z0 + (z1 - z0) * max(0.0, min(1.0, t))
    return pts[-1][1]


def car_body_bottom(x):
    """Bottom of the body: the sill at 30 cm, raised over each wheel into a round arch"""
    z = 0.30
    for xc in (-CAR_WHEEL_X, CAR_WHEEL_X):
        d = abs(x - xc)
        if d < CAR_ARCH_R:
            z = max(z, CAR_WHEEL_R + math.sqrt(CAR_ARCH_R * CAR_ARCH_R - d * d))
    return z


def car_body(name, half_width, sink):
    """Lofted body below the belt (Lot 24, loop): one cross section every 3 cm along X, sides with a rounded shoulder and a
    sill tucked under, corners rounded in plan, the bottom edge cut around each wheel into a round arch. It replaces a
    side extrusion whose wheel wells were dark rectangles: the cars of Varnovo read as toys in the films"""
    xs = []
    x = -2.06
    while x < 2.06 - 1e-6:
        xs.append(x)
        x += 0.03
    xs.append(2.06)
    # stations exactly on the start and the end of each arch (a clean arch edge)
    for xc in (-CAR_WHEEL_X, CAR_WHEEL_X):
        xs += [xc - CAR_ARCH_R + 0.001, xc + CAR_ARCH_R - 0.001]
    xs = sorted(set(round(v, 4) for v in xs))
    corner = 0.07
    verts, faces, n = [], [], 10
    for x in xs:
        dx = 2.06 - abs(x)
        w = half_width - (corner - math.sqrt(max(0.0, corner * corner - (corner - dx) ** 2)) if dx < corner else 0.0)
        zt, zb = car_body_top(x) - sink, car_body_bottom(x) - sink
        zs = zt - 0.07
        lower = zb + min(0.07, (zs - zb) * 0.45)
        ring = [(-w + 0.035, zb), (-w, lower), (-w, zs), (-w + 0.022, zt - 0.018), (-w + 0.07, zt),
                (w - 0.07, zt), (w - 0.022, zt - 0.018), (w, zs), (w, lower), (w - 0.035, zb)]
        verts += [(x, y, z) for y, z in ring]
    for i in range(len(xs) - 1):
        a, b = i * n, (i + 1) * n
        for k in range(n):
            j = (k + 1) % n
            faces.append((a + k, a + j, b + j, b + k))
    faces.append(tuple(range(n)))
    last = (len(xs) - 1) * n
    faces.append(tuple(range(last, last + n)))
    return k20.fix_normals(mesh_object(name, verts, faces))


def car_interior():
    """What the glass of a parked car lets through (Lot 24, cycle 17): two front seats with their headrests, the back
    bench, the parcel shelf, the dashboard and the steering wheel of the left hand drive (+Y in Blender)"""
    parts = []
    for yc in (-0.33, 0.33):
        parts.append(paint(box("seat", -0.04, 0.4, yc - 0.24, yc + 0.24, 0.86, 0.93), "Fabric_Brown"))
        back = box("seat_back", -0.15, -0.04, yc - 0.24, yc + 0.24, 0.86, 1.2)
        bevel(back, 0.03, 2, 40.0)
        parts.append(paint(back, "Fabric_Brown"))
        parts.append(paint(box("headrest", -0.14, -0.06, yc - 0.13, yc + 0.13, 1.21, 1.31), "Fabric_Brown"))
    # everything stays inside the glass: the back light leans from x -1.12 (belt) to -0.74 (roof), the windscreen from
    # 0.86 to 0.36
    bench = box("bench_back", -0.86, -0.74, -0.62, 0.62, 0.86, 1.15)
    bevel(bench, 0.03, 2, 40.0)
    parts.append(paint(bench, "Fabric_Brown"))
    parts.append(paint(box("bench", -0.74, -0.36, -0.62, 0.62, 0.86, 0.92), "Fabric_Brown"))
    parts.append(paint(box("shelf", -1.0, -0.86, -0.66, 0.66, 0.95, 0.97), "Plastic_Black"))
    dash = box("dashboard", 0.5, 0.72, -0.67, 0.67, 0.86, 0.99)
    bevel(dash, 0.03, 2, 40.0)
    parts.append(paint(dash, "Plastic_Black"))
    # the wheel leans back toward the driver: a ring of 20 points in a plane tilted 30 degrees from the vertical
    centre, r, tilt = (0.36, 0.33, 1.06), 0.19, math.radians(30.0)
    ring = []
    for k in range(21):
        a = 2.0 * math.pi * k / 20
        u, w = math.cos(a) * r, math.sin(a) * r
        ring.append((centre[0] - w * math.sin(tilt), centre[1] + u, centre[2] + w * math.cos(tilt)))
    parts.append(paint(tube("wheel", ring, 0.016, sides=6), "Plastic_Black"))
    parts.append(paint(cylinder("column", 0.025, (0.52, 0.33, 0.95), centre, sides=6), "Plastic_Black"))
    return parts


def car_face():
    """The nose and the tail of the saloon (Lot 24, cycle 17): white boxes for headlamps and a flat black grille read as
    a toy. Two round lamps a side in their chrome rings over a black panel, a grille of bright slats in its surround,
    amber indicators in the bumpers, tail lamps red and amber in a black bezel, plates with dark characters"""
    parts = []
    for s in (-1.0, 1.0):
        def span(lo, hi):
            """a band of the right side (lo..hi) or its mirror on the left side"""
            return (lo, hi) if s > 0 else (-hi, -lo)
        parts.append(paint(box("lamp_panel", 2.045, 2.07, *span(0.39, 0.75), 0.525, 0.695), "Plastic_Black"))
        for yc in (0.48, 0.66):
            parts.append(paint(cylinder("lamp_ring", 0.072, (2.06, s * yc, 0.61), (2.084, s * yc, 0.61), sides=20), "Metal_Galvanized"))
            parts.append(paint(cylinder("lamp_reflector", 0.058, (2.07, s * yc, 0.61), (2.086, s * yc, 0.61), sides=20), "Metal_White"))
            parts.append(paint(cylinder("lamp_lens", 0.06, (2.086, s * yc, 0.61), (2.094, s * yc, 0.61), radius1=0.05, sides=20), "Glass_Car"))
        parts.append(paint(box("indicator", 2.128, 2.138, *span(0.475, 0.625), 0.42, 0.47), "Paint_Yellow"))
        # tail: a black bezel, the red lamp outboard, the amber indicator inboard
        parts.append(paint(box("tail_bezel", -2.075, -2.045, *span(0.40, 0.74), 0.57, 0.73), "Plastic_Black"))
        parts.append(paint(box("taillamp", -2.085, -2.07, *span(0.50, 0.73), 0.585, 0.715), "Paint_Red"))
        parts.append(paint(box("tail_amber", -2.085, -2.07, *span(0.41, 0.49), 0.585, 0.715), "Paint_Yellow"))
    # grille: a black panel, its bright surround and four slats
    parts.append(paint(box("grille", 2.05, 2.072, -0.35, 0.35, 0.535, 0.675), "Plastic_Black"))
    for (y0, y1, z0, z1) in ((-0.37, 0.37, 0.52, 0.535), (-0.37, 0.37, 0.675, 0.69), (-0.37, -0.35, 0.535, 0.675), (0.35, 0.37, 0.535, 0.675)):
        parts.append(paint(box("grille_frame", 2.05, 2.08, y0, y1, z0, z1), "Metal_Galvanized"))
    for k in range(4):
        z = 0.56 + 0.03 * k
        parts.append(paint(box("slat", 2.05, 2.077, -0.35, 0.35, z, z + 0.008), "Metal_Galvanized"))
    # plates, front and back, six dark characters each
    for x0, x1, xc0, xc1 in ((2.13, 2.135, 2.135, 2.138), (-2.135, -2.13, -2.138, -2.135)):
        parts.append(paint(box("plate", x0, x1, -0.26, 0.26, 0.385, 0.485), "Metal_White"))
        for k in range(6):
            y = -0.2 + k * 0.08 + (0.02 if k >= 3 else 0.0)
            parts.append(paint(box("plate_char", xc0, xc1, y - 0.022, y + 0.022, 0.405, 0.465), "Wall_Dark"))
    return parts


def car_trim(half_width):
    """Rubbing strips along the doors (between the arches), drip rails over the side windows, the rubber of the
    windscreen and of the back light, two wipers and the exhaust (Lot 24, cycle 17)"""
    parts = []
    for s in (-1.0, 1.0):
        y = s * (half_width + 0.006)
        for x0, x1 in ((-1.97, -1.6), (-0.94, 0.94), (1.6, 1.97)):
            parts.append(paint(box("strip", x0, x1, y - 0.008, y + 0.008, 0.52, 0.56), "Plastic_Black"))
        parts.append(paint(cylinder("drip", 0.012, (0.37, s * 0.632, 1.362), (-0.75, s * 0.632, 1.362), sides=6), "Plastic_Black"))
    for x in (0.865, -1.125):
        parts.append(paint(cylinder("rubber", 0.013, (x, -0.7, 0.875), (x, 0.7, 0.875), sides=6), "Plastic_Black"))
    for y0, y1 in ((-0.55, -0.05), (0.0, 0.5)):
        parts.append(paint(cylinder("wiper", 0.008, (0.80, y0, 0.932), (0.78, y1, 0.953), sides=5), "Plastic_Black"))
    parts.append(paint(cylinder("exhaust", 0.028, (-1.95, -0.45, 0.25), (-2.17, -0.45, 0.25), sides=10), "Steel_Rusted"))
    return parts


def car(name, wreck=False):
    kit.reset()
    rng = random.Random(24 + (7 if wreck else 0))
    parts = []
    L, W = 4.1, 1.62
    sink = 0.12 if wreck else 0.0
    body_paint = "Steel_Rusted" if wreck else "CarPaint_Red"
    # body below the belt: boot, doors, bonnet, the nose a little lower, round wheel arches
    parts.append(paint(car_body("body", W / 2, sink), body_paint))
    # the glass house: narrower than the body and narrower again at the roof (tumblehome), sloped windscreen and back light
    yb, yt = 0.70, 0.60
    if not wreck:
        # Lot 24, cycle 17: the glass is its own slot (Glass_Car, the dirty translucent pane of the kit, darker): an opaque
        # grey glass house read as a toy in the films. Four panes only (the floor and the top of the box were under the
        # belt and the roof), and behind them the seats, the dashboard and the steering wheel
        v = [(-1.12, -yb, 0.86 - sink), (0.86, -yb, 0.86 - sink), (0.86, yb, 0.86 - sink), (-1.12, yb, 0.86 - sink),
             (-0.74, -yt, 1.37 - sink), (0.36, -yt, 1.37 - sink), (0.36, yt, 1.37 - sink), (-0.74, yt, 1.37 - sink)]
        f = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        parts.append(paint(mesh_object("glass", v, f), "Glass_Car", normals=False))
        parts += car_interior()
    roof = box("roof", -0.79, 0.41, -yt - 0.02, yt + 0.02, 1.36 - sink, 1.415 - sink)
    bevel(roof, 0.025, 2, 40.0)
    parts.append(paint(roof, "Wall_Dark" if wreck else body_paint))
    # pillars: A along the windscreen, B in the middle, C along the back light, all leaning in with the glass
    frame = "Wall_Dark" if wreck else body_paint
    for s in (-1.0, 1.0):
        parts.append(paint(cylinder("pillar_a", 0.03, (0.85, s * (yb + 0.005), 0.87 - sink), (0.37, s * (yt + 0.005), 1.37 - sink), sides=6), frame))
        parts.append(paint(cylinder("pillar_c", 0.045, (-1.10, s * (yb + 0.005), 0.87 - sink), (-0.73, s * (yt + 0.005), 1.37 - sink), sides=6), frame))
        parts.append(paint(cylinder("pillar_b", 0.035, (-0.18, s * (yb + 0.008), 0.86 - sink), (-0.18, s * (yt + 0.008), 1.37 - sink), sides=4), "Plastic_Black"))
        # window frame along the belt
        parts.append(paint(box("belt", -1.12, 0.86, s * yb - 0.02, s * yb + 0.02, 0.85 - sink, 0.88 - sink), "Plastic_Black"))
    # bumpers, lamps, grille, plate
    for x0, x1 in ((2.04, 2.13), (-2.13, -2.04)):
        bumper = box("bumper", x0, x1, -0.79, 0.79, 0.36 - sink, 0.50 - sink)
        bevel(bumper, 0.025, 2, 40.0)
        parts.append(paint(bumper, "Steel_Rusted" if wreck else "Metal_Frame"))
    if not wreck:
        parts += car_face()
        parts += car_trim(W / 2)
    # the wheel houses: a dark block across the car inside each pair of arches (no light through from one side to the
    # other), then the wheels
    for x in (-CAR_WHEEL_X, CAR_WHEEL_X):
        parts.append(paint(box("wheelhouse", x - CAR_ARCH_R + 0.01, x + CAR_ARCH_R - 0.01, -W / 2 + 0.2, W / 2 - 0.2, 0.22 - sink, 0.70 - sink), "Wall_Dark"))
        for y in (-0.70, 0.70):
            side = 1.0 if y > 0 else -1.0
            parts += wheel_y(x, y + side * 0.01, CAR_WHEEL_R - sink * 0.9, CAR_WHEEL_R, 0.19, rim_only=wreck)
    # rust along the sills and the bottom of the doors, door seams, handles, mirrors
    for y in (-W / 2 - 0.004, W / 2 + 0.004):
        side = 1.0 if y > 0 else -1.0
        for k in range(3 if not wreck else 6):
            x = rng.uniform(-1.6, 1.6)
            w = rng.uniform(0.15, 0.45)
            # on the sill between the arches only, above its tucked under edge
            x = max(-0.86 + w / 2, min(0.86 - w / 2, x * 0.5))
            parts.append(paint(box("rust", x - w / 2, x + w / 2, y - 0.004, y + 0.004, 0.37 - sink, 0.37 + rng.uniform(0.05, 0.13) - sink), "Steel_Rusted" if not wreck else "Wall_Dark"))
        for x in (0.85, -0.18, -1.12):
            parts.append(paint(box("seam", x - 0.006, x + 0.006, y - 0.003 * side - 0.002, y + 0.002, car_body_bottom(x) + 0.07 - sink, 0.78 - sink), "Wall_Dark"))
        for x in (0.62, -0.38):
            parts.append(paint(box("handle", x - 0.07, x + 0.07, y, y + side * 0.015, 0.74 - sink, 0.765 - sink), "Metal_Frame"))
        if not wreck:
            parts.append(paint(box("mirror", 0.72, 0.84, y, y + side * 0.13, 0.88, 0.97), "Plastic_Black"))
    if wreck:
        # soot over the bonnet and the roof, the bonnet left ajar
        parts.append(paint(box("soot", 0.9, 1.5, -0.68, 0.68, 0.84 - sink, 0.852 - sink), "Wall_Dark"))
        lid = box("bonnet", 0.88, 1.98, -0.76, 0.76, 0.0, 0.03)
        lid = moved(lid, (0.0, 0.0, 0.0), (0.0, math.radians(-9.0), 0.0))
        # hinged at the back on the body (its back edge at x 0.88 rises 0.88 sin 9 degrees with the tilt), the front up
        lid.location = (0.0, 0.0, 0.855 - 0.88 * math.sin(math.radians(9.0)) - sink)
        bpy.ops.object.select_all(action="DESELECT")
        lid.select_set(True)
        bpy.context.view_layer.objects.active = lid
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        parts.append(paint(lid, "Steel_Rusted"))
    cols = [collision(name, 0, -2.12, 2.12, -0.82, 0.82, 0.12 - sink, 0.86 - sink), collision(name, 1, -1.1, 0.84, -0.7, 0.7, 0.86 - sink, 1.42 - sink)]
    finish(name, parts, cols, smooth=40.0)


def car_wreck(name):
    car(name, wreck=True)


def kiosk(name):
    kit.reset()
    parts = []
    X, Y = 1.2, 0.9
    base = box("base", -X, X, -Y, Y, 0.0, 0.92)
    bevel(base, 0.02, 2, 40.0)
    parts.append(paint(base, "Paint_Blue"))
    parts.append(paint(box("plinth", -X - 0.02, X + 0.02, -Y - 0.02, Y + 0.02, 0.0, 0.12), "Wall_Dark"))
    # glazing on three sides and the door on the fourth, with frames and bars
    # the dirty translucent pane of the kit: what is behind the glass is seen
    parts.append(paint(box("glass", -X + 0.04, X - 0.04, -Y + 0.04, Y - 0.04, 0.92, 2.08), "Glass_Pane"))
    frame = []
    for x in (-X, -X / 3, X / 3, X):
        for y in (-Y, Y):
            frame.append(box("post", x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.92, 2.1))
    for y in (-Y / 2, 0.0, Y / 2):
        for x in (-X, X):
            frame.append(box("post", x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.92, 2.1))
    for z in (0.92, 2.08):
        frame.append(box("rail", -X - 0.03, X + 0.03, -Y - 0.03, -Y + 0.03, z - 0.03, z + 0.03))
        frame.append(box("rail", -X - 0.03, X + 0.03, Y - 0.03, Y + 0.03, z - 0.03, z + 0.03))
        frame.append(box("rail", -X - 0.03, -X + 0.03, -Y, Y, z - 0.03, z + 0.03))
        frame.append(box("rail", X - 0.03, X + 0.03, -Y, Y, z - 0.03, z + 0.03))
    # the serving hatch on the front and its shelf
    frame.append(box("shelf", -0.45, 0.45, -Y - 0.22, -Y, 0.9, 0.95))
    parts.append(paint(join(frame, "frame"), "Metal_Frame"))
    band = box("band", -X - 0.05, X + 0.05, -Y - 0.05, Y + 0.05, 2.1, 2.42)
    parts.append(paint(band, "Paint_Red"))
    roof = box("roof", -X - 0.25, X + 0.25, -Y - 0.25, Y + 0.25, 2.42, 2.52)
    bevel(roof, 0.02, 2, 40.0)
    parts.append(paint(roof, "Metal_Galvanized"))
    # papers and magazines behind the glass
    rng = random.Random(5)
    for k in range(10):
        x = rng.uniform(-X + 0.15, X - 0.15)
        parts.append(paint(box("paper", x - 0.1, x + 0.1, -Y + 0.06, -Y + 0.08, 1.2 + rng.uniform(0, 0.6), 1.45 + rng.uniform(0, 0.6)), "Paper_White"))
    finish(name, parts, [collision(name, 0, -X - 0.05, X + 0.05, -Y - 0.05, Y + 0.05, 0.0, 2.52)], smooth=30.0)


def bus_shelter(name):
    kit.reset()
    parts, steel = [], []
    X, Yb, Yf = 2.0, 0.65, -0.75
    for x in (-X, 0.0, X):
        steel.append(box("post", x - 0.04, x + 0.04, Yb - 0.04, Yb + 0.04, 0.0, 2.45))
    for x in (-X, X):
        steel.append(box("post_f", x - 0.04, x + 0.04, Yf - 0.04, Yf + 0.04, 0.0, 2.55))
        steel.append(box("side_rail", x - 0.03, x + 0.03, Yf, Yb, 1.1, 1.14))
    steel.append(box("back_rail", -X, X, Yb - 0.03, Yb + 0.03, 1.1, 1.14))
    parts.append(paint(join(steel, "steel"), "Metal_Frame"))
    # back and sides: a steel panel low, panes above (one broken out)
    parts.append(paint(box("back_low", -X, X, Yb - 0.015, Yb + 0.015, 0.1, 1.1), "Metal_Galvanized"))
    parts.append(paint(box("back_pane_l", -X + 0.05, -0.05, Yb - 0.01, Yb + 0.01, 1.14, 2.4), "Glass_Pane"))
    for x in (-X, X):
        parts.append(paint(box("side_pane", x - 0.01, x + 0.01, Yf + 0.05, Yb - 0.05, 1.14, 2.4), "Glass_Pane"))
        parts.append(paint(box("side_low", x - 0.015, x + 0.015, Yf + 0.05, Yb - 0.05, 0.1, 1.1), "Metal_Galvanized"))
    # the roof sloping to the back, with its gutter
    v = [(-X - 0.15, Yf - 0.25, 2.62), (X + 0.15, Yf - 0.25, 2.62), (X + 0.15, Yb + 0.2, 2.45), (-X - 0.15, Yb + 0.2, 2.45)]
    v += [(p[0], p[1], p[2] + 0.08) for p in v]
    roof = mesh_object("roof", v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    parts.append(paint(roof, "Metal_Galvanized"))
    # bench
    for y in (0.25, 0.4, 0.55):
        slat = box("slat", -1.6, 1.6, y - 0.06, y + 0.06, 0.45, 0.48)
        bevel(slat, 0.01, 1, 40.0)
        parts.append(paint(slat, "Wood_Plank"))
    for x in (-1.4, 1.4):
        parts.append(paint(box("bench_leg", x - 0.04, x + 0.04, 0.2, 0.6, 0.0, 0.45), "Metal_Frame"))
    cols = [collision(name, 0, -X - 0.05, X + 0.05, Yb - 0.05, Yb + 0.05, 0.0, 2.5), collision(name, 1, -X - 0.05, -X + 0.05, Yf, Yb, 0.0, 2.5),
            collision(name, 2, X - 0.05, X + 0.05, Yf, Yb, 0.0, 2.5), collision(name, 3, -X - 0.15, X + 0.15, Yf - 0.25, Yb + 0.2, 2.45, 2.7),
            collision(name, 4, -1.6, 1.6, 0.2, 0.6, 0.0, 0.48)]
    finish(name, parts, cols, smooth=30.0)


def figure_part(name, x0, x1, y0, y1, z0, z1, taper=1.0):
    """A tapered block of the statue (the top is taper times the bottom), bevelled"""
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    hx, hy = (x1 - x0) * 0.5, (y1 - y0) * 0.5
    v = [(cx - hx, cy - hy, z0), (cx + hx, cy - hy, z0), (cx + hx, cy + hy, z0), (cx - hx, cy + hy, z0)]
    v += [(cx - hx * taper, cy - hy * taper, z1), (cx + hx * taper, cy - hy * taper, z1), (cx + hx * taper, cy + hy * taper, z1), (cx - hx * taper, cy + hy * taper, z1)]
    ob = mesh_object(name, v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    bevel(ob, min(hx, hy) * 0.25, 2, 30.0)
    return ob


def monument(name):
    kit.reset()
    parts = []
    for k, (half, z0, z1) in enumerate(((2.0, 0.0, 0.3), (1.6, 0.3, 0.6))):
        step = box("step", -half, half, -half, half, z0, z1)
        bevel(step, 0.02, 2, 40.0)
        parts.append(paint(step, "Concrete_Precast"))
    pedestal = box("pedestal", -0.8, 0.8, -0.8, 0.8, 0.6, 2.8)
    bevel(pedestal, 0.03, 2, 40.0)
    parts.append(paint(pedestal, "Wall_Gray"))
    parts.append(paint(box("cap", -0.9, 0.9, -0.9, 0.9, 2.8, 2.95), "Concrete_Precast"))
    parts.append(paint(box("plaque", -0.45, 0.45, -0.81, -0.8, 1.5, 2.1), "Bronze"))
    # a soldier in a greatcoat, a rifle slung, looking over the square (1.9 m figure scaled to 2.6 m)
    s, z = 1.35, 2.95
    statue = [figure_part("boot_l", -0.17, -0.03, -0.12, 0.12, z, z + 0.12 * s),
              figure_part("boot_r", 0.03, 0.17, -0.12, 0.12, z, z + 0.12 * s),
              figure_part("coat", -0.25, 0.25, -0.17, 0.17, z + 0.1 * s, z + 1.05 * s, taper=0.82),
              figure_part("chest", -0.22, 0.22, -0.13, 0.13, z + 1.0 * s, z + 1.45 * s, taper=1.05),
              figure_part("collar", -0.09, 0.09, -0.09, 0.09, z + 1.43 * s, z + 1.53 * s),
              figure_part("head", -0.1, 0.1, -0.11, 0.11, z + 1.52 * s, z + 1.78 * s, taper=0.85),
              figure_part("cap", -0.12, 0.12, -0.13, 0.13, z + 1.72 * s, z + 1.82 * s, taper=0.9)]
    statue.append(cylinder("arm_l", 0.055 * s, (-0.24, 0.0, z + 1.42 * s), (-0.3, -0.05, z + 0.95 * s), sides=10))
    statue.append(cylinder("arm_r", 0.055 * s, (0.24, 0.0, z + 1.42 * s), (0.35, -0.25, z + 1.2 * s), sides=10))
    statue.append(cylinder("rifle", 0.025 * s, (0.4, -0.3, z + 1.25 * s), (-0.15, 0.2, z + 1.85 * s), sides=8))
    statue.append(cylinder("sling", 0.012 * s, (0.2, 0.14, z + 1.4 * s), (-0.2, 0.14, z + 0.9 * s), sides=6))
    parts.append(paint(join(statue, "statue"), "Bronze"))
    cols = [collision(name, 0, -2.0, 2.0, -2.0, 2.0, 0.0, 0.6), collision(name, 1, -0.9, 0.9, -0.9, 0.9, 0.6, 2.95),
            collision(name, 2, -0.35, 0.45, -0.3, 0.3, 2.95, z + 1.85 * s)]
    finish(name, parts, cols, smooth=30.0)


def bench(name):
    kit.reset()
    parts = []
    for x in (-0.75, 0.75):
        leg = [box("leg_f", x - 0.03, x + 0.03, -0.25, -0.2, 0.0, 0.45), box("leg_b", x - 0.03, x + 0.03, 0.15, 0.2, 0.0, 0.85),
               box("seat_bar", x - 0.03, x + 0.03, -0.27, 0.2, 0.40, 0.45), box("arm", x - 0.03, x + 0.03, -0.22, 0.18, 0.62, 0.66)]
        parts.append(paint(join(leg, "leg"), "Metal_Frame"))
    for y in (-0.22, -0.08, 0.06):
        slat = box("seat", -0.9, 0.9, y - 0.055, y + 0.055, 0.45, 0.49)
        bevel(slat, 0.01, 1, 40.0)
        parts.append(paint(slat, "Wood_Plank"))
    for z in (0.58, 0.74):
        slat = box("back", -0.9, 0.9, 0.17, 0.21, z - 0.055, z + 0.055)
        bevel(slat, 0.01, 1, 40.0)
        parts.append(paint(slat, "Wood_Plank"))
    finish(name, parts, [collision(name, 0, -0.9, 0.9, -0.28, 0.22, 0.0, 0.86)], smooth=30.0)


def branch_points(p0, direction, length, segments, rng, droop):
    pts = [p0]
    d = list(direction)
    for i in range(segments):
        d = [d[0] + rng.uniform(-0.25, 0.25), d[1] + rng.uniform(-0.25, 0.25), d[2] + rng.uniform(-0.12, 0.12) - droop]
        n = math.sqrt(sum(c * c for c in d))
        d = [c / n for c in d]
        p = pts[-1]
        pts.append((p[0] + d[0] * length / segments, p[1] + d[1] * length / segments, p[2] + d[2] * length / segments))
    return pts


def tapered_tube(name, points, r0, r1, sides=6):
    """A tube along points whose radius goes from r0 to r1"""
    parts = []
    n = len(points)
    for i in range(n - 1):
        ra = r0 + (r1 - r0) * i / (n - 1)
        rb = r0 + (r1 - r0) * (i + 1) / (n - 1)
        parts.append(cylinder(name, ra, points[i], points[i + 1], sides=sides, radius1=rb, cap=(i == n - 2)))
    return parts


def bare_tree(name, seed, height):
    kit.reset()
    rng = random.Random(seed)
    wood = []
    trunk = branch_points((0.0, 0.0, -0.2), (0.0, 0.0, 1.0), height * 0.55, 5, rng, 0.0)
    wood += tapered_tube("trunk", trunk, height * 0.028, height * 0.014, sides=8)
    for k in range(5):
        start = trunk[2 + k % 3]
        a = rng.uniform(0, 2 * math.pi)
        d = (math.cos(a) * 0.7, math.sin(a) * 0.7, 0.7)
        limb = branch_points(start, d, height * rng.uniform(0.35, 0.5), 4, rng, 0.03)
        wood += tapered_tube("limb", limb, height * 0.012, height * 0.004, sides=6)
        for j in range(3):
            s = limb[1 + j]
            b = rng.uniform(0, 2 * math.pi)
            twig = branch_points(s, (math.cos(b) * 0.6, math.sin(b) * 0.6, 0.8), height * rng.uniform(0.12, 0.22), 3, rng, 0.05)
            wood += tapered_tube("twig", twig, height * 0.004, height * 0.0015, sides=4)
            for m in range(2):
                c = rng.uniform(0, 2 * math.pi)
                tip = branch_points(twig[-1 if m else 1], (math.cos(c) * 0.5, math.sin(c) * 0.5, 0.85), height * rng.uniform(0.05, 0.09), 2, rng, 0.06)
                wood += tapered_tube("tip", tip, height * 0.0016, height * 0.0007, sides=3)
    ob = paint(join(wood, name + "_wood"), "DeadWood", normals=False)
    r = height * 0.03
    finish(name, [ob], [collision(name, 0, -r, r, -r, r, 0.0, height * 0.45)], smooth=50.0)


def snow_pile(name, seed, length, width, height):
    """A heap pushed by a plough. Lot 24, cycle 9: the first one, a dome of 7 rings of 20 with four gentle waves, read as a
    smooth white cushion in the films. Now 14 rings of 40, waves of two sizes that turn with the height, a crust of small
    hollows and bumps on every vertex, and lumps of packed snow broken off by the blade on the heap and at its foot"""
    kit.reset()
    rng = random.Random(seed)
    rings, sides = 14, 40
    verts, faces = [], []
    waves = ([(rng.uniform(0, 2 * math.pi), rng.uniform(0.05, 0.13), rng.randint(2, 4)) for _ in range(3)]
             + [(rng.uniform(0, 2 * math.pi), rng.uniform(0.02, 0.045), rng.randint(6, 11)) for _ in range(4)])
    crust = [[rng.uniform(-1.0, 1.0) for _ in range(sides)] for _ in range(rings + 1)]

    def surface(t, a, i=None, k=None):
        wave = sum(amp * math.sin(freq * a + ph + 1.3 * t * freq) for ph, amp, freq in waves)
        grain = 0.035 * crust[i][k] if i is not None else 0.0
        noise = 1.0 + (wave + grain) * math.sin(math.pi * min(1.0, t * 1.15))
        r = math.cos(t * math.pi * 0.5) * noise
        # the waves of the height die out toward the top: every vertex of the top ring stands at the same point
        lift = 0.15 * math.sin(3 * a + waves[0][0]) + (0.06 * crust[i][(k + 7) % sides] if i is not None else 0.0)
        z = height * math.sin(t * math.pi * 0.5) ** 0.8 * (1.0 + lift * (1.0 - t))
        return r * length / 2 * math.cos(a), r * width / 2 * math.sin(a), max(z, 0.0) - 0.05

    for i in range(rings + 1):
        for k in range(sides):
            verts.append(surface(i / rings, 2 * math.pi * k / sides, i, k))
    for i in range(rings):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
    parts = [mesh_object(name + "_snow", verts, faces)]
    # lumps: half of them sunk into the slope of the heap, the others fallen at its foot
    for n in range(int(length * 4.0)):
        s = rng.uniform(0.07, 0.17) * (1.0 + 0.25 * height)
        a = rng.uniform(0.0, 2 * math.pi)
        if n % 2:
            x, y, z = surface(rng.uniform(0.15, 0.65), a)
            z -= s * 0.35
        else:
            x, y, _ = surface(0.0, a)
            x, y, z = x * rng.uniform(0.98, 1.12), y * rng.uniform(0.98, 1.12), -s * 0.3
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0)
        lump = bpy.context.view_layer.objects.active
        sx, sy, sz = s * rng.uniform(0.8, 1.3), s * rng.uniform(0.7, 1.1), s * rng.uniform(0.45, 0.75)
        for v in lump.data.vertices:
            v.co.x, v.co.y, v.co.z = v.co.x * sx * rng.uniform(0.85, 1.15), v.co.y * sy * rng.uniform(0.85, 1.15), v.co.z * sz * rng.uniform(0.85, 1.15)
        moved(lump, (x, y, z), (rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0.0, 3.1)))
        parts.append(lump)
    ob = join(parts, name + "_heap")
    paint(ob, "Snow_Dirty")
    finish(name, [ob], [], smooth=80.0)


def playground(name):
    kit.reset()
    parts, red, blue, yellow = [], [], [], []
    # climbing frame: an arch of rungs
    for k in range(7):
        a = math.pi * k / 6
        x = -1.8 + 1.4 * math.cos(a)
        z = 1.5 * math.sin(a)
        nxt = (-1.8 + 1.4 * math.cos(math.pi * (k + 1) / 6), 1.5 * math.sin(math.pi * (k + 1) / 6))
        for y in (-0.6, 0.6):
            if k < 6:
                red.append(cylinder("arch", 0.03, (x, y, z), (nxt[0], y, nxt[1]), sides=8))
        blue.append(cylinder("rung", 0.022, (x, -0.6, z), (x, 0.6, z), sides=8))
    # swing set: two A frames, a beam, two seats on chains
    for x in (0.6, 2.6):
        for y in (-0.7, 0.7):
            yellow.append(cylinder("a_leg", 0.04, (x, y, 0.0), (x, 0.0, 2.2), sides=8))
    yellow.append(cylinder("beam", 0.045, (0.6, 0.0, 2.2), (2.6, 0.0, 2.2), sides=10))
    for x in (1.1, 2.1):
        for dx in (-0.2, 0.2):
            parts.append(paint(cylinder("chain", 0.008, (x + dx, 0.0, 2.18), (x + dx, 0.0, 0.48), sides=4), "Metal_Galvanized"))
        parts.append(paint(box("seat", x - 0.24, x + 0.24, -0.09, 0.09, 0.44, 0.48), "Rubber_Black"))
    parts.append(paint(join(red, "red"), "Paint_Red"))
    parts.append(paint(join(blue, "blue"), "Paint_Blue"))
    parts.append(paint(join(yellow, "yellow"), "Paint_Yellow"))
    cols = [collision(name, 0, -3.25, -0.35, -0.65, 0.65, 0.0, 1.55), collision(name, 1, 0.5, 0.7, -0.75, 0.75, 0.0, 2.25),
            collision(name, 2, 2.5, 2.7, -0.75, 0.75, 0.0, 2.25)]
    finish(name, parts, cols, smooth=40.0)


def dumpster(name):
    kit.reset()
    parts = []
    v = [(-0.95, -0.5, 0.18), (0.95, -0.5, 0.18), (0.95, 0.5, 0.18), (-0.95, 0.5, 0.18),
         (-1.0, -0.58, 1.2), (1.0, -0.58, 1.2), (1.0, 0.58, 1.2), (-1.0, 0.58, 1.2)]
    shell = mesh_object("shell", v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    bevel(shell, 0.03, 2, 40.0)
    parts.append(paint(shell, "Paint_Green"))
    for x in (-1.0, 0.0):
        lid = box("lid", x + 0.02, x + 0.98, -0.6, 0.6, 1.2, 1.26)
        bevel(lid, 0.015, 1, 40.0)
        parts.append(paint(lid, "Metal_Frame"))
    parts.append(paint(box("rim", -1.03, 1.03, -0.61, 0.61, 1.12, 1.2), "Steel_Rusted"))
    for x in (-0.75, 0.75):
        for y in (-0.38, 0.38):
            parts += [paint(cylinder("castor", 0.08, (x, y - 0.03, 0.08), (x, y + 0.03, 0.08), sides=10), "Rubber_Black")]
    finish(name, parts, [collision(name, 0, -1.03, 1.03, -0.61, 0.61, 0.0, 1.27)], smooth=30.0)


def low_fence(name):
    kit.reset()
    steel = []
    for x in (-1.0, 1.0):
        steel.append(box("post", x - 0.03, x + 0.03, -0.03, 0.03, 0.0, 0.95))
    for z in (0.15, 0.9):
        steel.append(cylinder("rail", 0.022, (-1.0, 0.0, z), (1.0, 0.0, z), sides=8))
    for k in range(1, 12):
        x = -1.0 + 2.0 * k / 12
        steel.append(box("bar", x - 0.008, x + 0.008, -0.008, 0.008, 0.15, 0.9))
    ob = paint(join(steel, "fence"), "Paint_Blue")
    finish(name, [ob], [collision(name, 0, -1.0, 1.0, -0.04, 0.04, 0.0, 0.95)], smooth=30.0)


def street_sign(name):
    kit.reset()
    parts = [paint(cylinder("pole", 0.035, (0.0, 0.0, 0.0), (0.0, 0.0, 2.6), sides=10), "Metal_Galvanized"),
             paint(box("plate", -0.45, 0.45, -0.045, -0.035, 2.25, 2.55), "Paint_Blue"),
             paint(box("frame", -0.47, 0.47, -0.035, -0.025, 2.23, 2.57), "Metal_White")]
    finish(name, parts, [collision(name, 0, -0.05, 0.05, -0.05, 0.05, 0.0, 2.6)], smooth=30.0)


# =====================================================================================================================
# Facades
# =====================================================================================================================

def garage_leaf(x0, x1, rng, ribs=True):
    """One ribbed steel leaf of a garage door, its outer face at y = 0.04"""
    parts = [box("leaf", x0, x1, 0.0, 0.035, 0.03, 2.2)]
    if ribs:
        n = int((x1 - x0) / 0.14)
        for k in range(n):
            x = x0 + 0.07 + k * (x1 - x0 - 0.1) / max(n - 1, 1)
            parts.append(box("rib", x - 0.018, x + 0.018, 0.035, 0.05, 0.08, 2.15))
    return parts


def garage_doors(name, open_leaf=False):
    kit.reset()
    rng = random.Random(3)
    parts = []
    frame = [box("jamb", -1.38, -1.3, 0.0, 0.07, 0.0, 2.3), box("jamb", 1.3, 1.38, 0.0, 0.07, 0.0, 2.3), box("head", -1.38, 1.38, 0.0, 0.07, 2.22, 2.3)]
    parts.append(paint(join(frame, "frame"), "Metal_Frame"))
    left = join(garage_leaf(-1.3, -0.01, rng), "leaf_l")
    right = join(garage_leaf(0.01, 1.3, rng), "leaf_r")
    if open_leaf:
        # the right leaf swung out by 105 degrees on its hinge at x = 1.3
        right.location = (0.0, 0.0, 0.0)
        bpy.ops.object.select_all(action="DESELECT")
        right.select_set(True)
        bpy.context.view_layer.objects.active = right
        bpy.context.scene.cursor.location = (1.3, 0.0, 0.0)
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        right.rotation_euler = (0.0, 0.0, math.radians(105.0))
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        right.select_set(False)
    parts.append(paint(left, "Metal_Olive"))
    parts.append(paint(right, "Metal_Olive"))
    hardware = [box("hasp", -0.06, 0.06, 0.05, 0.08, 1.0, 1.18), box("hinge", -1.31, -1.25, 0.04, 0.07, 0.3, 0.4), box("hinge", -1.31, -1.25, 0.04, 0.07, 1.8, 1.9)]
    parts.append(paint(join(hardware, "hardware"), "Steel_Rusted"))
    # rust running down from the bottom of the leaves
    for k in range(4):
        x = rng.uniform(-1.2, 1.2) if not open_leaf else rng.uniform(-1.2, -0.1)
        parts.append(paint(box("rust", x - 0.12, x + 0.12, 0.051, 0.053, 0.03, 0.03 + rng.uniform(0.2, 0.5)), "Steel_Rusted"))
    cols = [collision(name, 0, -1.3, -0.01, 0.0, 0.05, 0.0, 2.2)]
    if not open_leaf:
        cols.append(collision(name, 1, 0.01, 1.3, 0.0, 0.05, 0.0, 2.2))
    else:
        cols.append(collision(name, 1, 1.25, 1.65, 0.0, 1.3, 0.0, 2.2))
    finish(name, parts, cols, smooth=30.0)


def garage_doors_open(name):
    garage_doors(name, open_leaf=True)


def balcony(name):
    kit.reset()
    parts = []
    slab = box("slab", -1.6, 1.6, 0.0, 1.25, -0.16, 0.0)
    bevel(slab, 0.015, 1, 40.0)
    parts.append(paint(slab, "Concrete_Precast"))
    front = box("front", -1.6, 1.6, 1.15, 1.25, -0.16, 0.95)
    bevel(front, 0.012, 1, 40.0)
    parts.append(paint(front, "Wall_Precast_137"))
    for x in (-1.6, 1.5):
        parts.append(paint(box("side", x, x + 0.1, 0.0, 1.15, 0.0, 0.95), "Wall_Precast_137"))
    parts.append(paint(cylinder("rail", 0.025, (-1.6, 1.2, 1.02), (1.6, 1.2, 1.02), sides=8), "Metal_Frame"))
    for x in (-1.2, 0.0, 1.2):
        parts.append(paint(cylinder("stud", 0.012, (x, 1.2, 0.95), (x, 1.2, 1.0), sides=6), "Metal_Frame"))
    # what people keep on a balcony: a box, skis, jars
    rng = random.Random(11)
    parts.append(paint(box("box", -1.4, -0.9, 0.1, 0.6, 0.0, 0.45), "Cardboard"))
    parts.append(paint(box("crate", 0.6, 1.3, 0.15, 0.55, 0.0, 0.35), "Wood_Plank"))
    cols = [collision(name, 0, -1.6, 1.6, 0.0, 1.25, -0.16, 0.0), collision(name, 1, -1.6, 1.6, 1.15, 1.25, 0.0, 1.05),
            collision(name, 2, -1.6, -1.5, 0.0, 1.15, 0.0, 1.0), collision(name, 3, 1.5, 1.6, 0.0, 1.15, 0.0, 1.0)]
    finish(name, parts, cols, smooth=30.0)


# =====================================================================================================================
# Interiors of the flats
# =====================================================================================================================

def sofa(name):
    kit.reset()
    parts = []
    base = box("base", -1.0, 1.0, -0.9, 0.0, 0.12, 0.42)
    bevel(base, 0.05, 3, 40.0)
    parts.append(paint(base, "Fabric_Brown"))
    back = box("back", -1.0, 1.0, -0.22, 0.0, 0.42, 0.88)
    bevel(back, 0.06, 3, 40.0)
    parts.append(paint(back, "Fabric_Brown"))
    for x in (-1.0, 0.82):
        arm = box("arm", x, x + 0.18, -0.9, 0.0, 0.42, 0.62)
        bevel(arm, 0.05, 3, 40.0)
        parts.append(paint(arm, "Fabric_Brown"))
    for x in (-0.48, 0.0, 0.48):
        cushion = box("cushion", x - 0.23, x + 0.23, -0.86, -0.22, 0.42, 0.52)
        bevel(cushion, 0.04, 3, 40.0)
        parts.append(paint(cushion, "Fabric_Brown"))
    for x in (-0.92, 0.92):
        for y in (-0.82, -0.08):
            parts.append(paint(box("foot", x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.0, 0.12), "Wood_Varnish"))
    finish(name, parts, [collision(name, 0, -1.0, 1.0, -0.9, 0.0, 0.0, 0.88)], smooth=45.0)


def bed(name):
    kit.reset()
    parts = []
    frame = box("frame", -0.8, 0.8, -2.05, 0.0, 0.15, 0.4)
    bevel(frame, 0.02, 2, 40.0)
    parts.append(paint(frame, "Wood_Varnish"))
    head = box("head", -0.82, 0.82, -0.06, 0.0, 0.0, 1.0)
    bevel(head, 0.02, 2, 40.0)
    parts.append(paint(head, "Wood_Varnish"))
    mattress = box("mattress", -0.76, 0.76, -2.0, -0.06, 0.4, 0.56)
    bevel(mattress, 0.04, 3, 40.0)
    parts.append(paint(mattress, "Paper_White"))
    duvet = box("duvet", -0.78, 0.78, -1.95, -0.55, 0.5, 0.62)
    bevel(duvet, 0.05, 3, 40.0)
    parts.append(paint(duvet, "Fabric_Blue"))
    for x in (-0.38, 0.38):
        pillow = box("pillow", x - 0.3, x + 0.3, -0.48, -0.12, 0.56, 0.68)
        bevel(pillow, 0.05, 3, 40.0)
        parts.append(paint(pillow, "Paper_White"))
    finish(name, parts, [collision(name, 0, -0.82, 0.82, -2.05, 0.0, 0.0, 0.68)], smooth=45.0)


def wardrobe(name):
    kit.reset()
    parts = []
    body = box("body", -0.6, 0.6, -0.6, 0.0, 0.08, 2.0)
    bevel(body, 0.015, 2, 40.0)
    parts.append(paint(body, "Wood_Varnish"))
    parts.append(paint(box("plinth", -0.58, 0.58, -0.58, -0.02, 0.0, 0.08), "Wall_Dark"))
    for x in (-0.002, 0.002):
        parts.append(paint(box("seam", x - 0.002, x + 0.002, -0.605, -0.6, 0.12, 1.95), "Wall_Dark"))
    for x in (-0.06, 0.06):
        parts.append(paint(box("handle", x - 0.01, x + 0.01, -0.63, -0.6, 0.95, 1.15), "Metal_Galvanized"))
    parts.append(paint(box("suitcase", -0.4, 0.25, -0.5, -0.1, 2.0, 2.2), "Fabric_Brown"))
    finish(name, parts, [collision(name, 0, -0.6, 0.6, -0.6, 0.0, 0.0, 2.2)], smooth=30.0)


def kitchen_unit(name):
    kit.reset()
    parts = []
    parts.append(paint(box("base", -1.2, 1.2, -0.58, 0.0, 0.1, 0.86), "Metal_White"))
    parts.append(paint(box("kick", -1.2, 1.2, -0.52, -0.02, 0.0, 0.1), "Wall_Dark"))
    top = box("top", -1.22, 1.22, -0.62, 0.0, 0.86, 0.9)
    bevel(top, 0.01, 1, 40.0)
    parts.append(paint(top, "Laminate_Grey"))
    for x in (-0.6, 0.0, 0.6):
        parts.append(paint(box("door_seam", x - 0.003, x + 0.003, -0.585, -0.58, 0.14, 0.82), "Wall_Dark"))
        parts.append(paint(box("knob", x + 0.2, x + 0.24, -0.6, -0.58, 0.7, 0.74), "Metal_Galvanized"))
    # sink and its tap, a stove with four rings
    parts.append(paint(box("sink", 0.25, 0.85, -0.5, -0.1, 0.78, 0.905), "Metal_Galvanized"))
    parts.append(paint(cylinder("tap", 0.015, (0.55, -0.06, 0.9), (0.55, -0.16, 1.1), sides=8), "Metal_Galvanized"))
    parts.append(paint(box("stove", -1.15, -0.55, -0.56, -0.05, 0.9, 0.93), "Metal_Frame"))
    for x in (-1.0, -0.7):
        for y in (-0.42, -0.18):
            parts.append(paint(cylinder("ring", 0.07, (x, y, 0.93), (x, y, 0.945), sides=12), "Wall_Dark"))
    upper = box("upper", -1.2, 1.2, -0.34, 0.0, 1.5, 2.2)
    bevel(upper, 0.01, 1, 40.0)
    parts.append(paint(upper, "Metal_White"))
    for x in (-0.6, 0.0, 0.6):
        parts.append(paint(box("upper_seam", x - 0.003, x + 0.003, -0.345, -0.34, 1.52, 2.18), "Wall_Dark"))
    parts.append(paint(box("tiles", -1.2, 1.2, -0.012, 0.0, 0.9, 1.5), "Metal_White"))
    finish(name, parts, [collision(name, 0, -1.22, 1.22, -0.62, 0.0, 0.0, 0.95), collision(name, 1, -1.2, 1.2, -0.34, 0.0, 1.5, 2.2)], smooth=30.0)


def wood_table(name):
    kit.reset()
    parts = []
    top = box("top", -0.6, 0.6, -0.8, 0.0, 0.72, 0.76)
    bevel(top, 0.01, 2, 40.0)
    parts.append(paint(top, "Wood_Varnish"))
    for x in (-0.54, 0.54):
        for y in (-0.74, -0.06):
            parts.append(paint(box("leg", x - 0.025, x + 0.025, y - 0.025, y + 0.025, 0.0, 0.72), "Wood_Varnish"))
    parts.append(paint(box("cloth", -0.35, 0.35, -0.6, -0.2, 0.76, 0.765), "Paper_White"))
    finish(name, parts, [collision(name, 0, -0.6, 0.6, -0.8, 0.0, 0.0, 0.76)], smooth=30.0)


def wood_chair(name):
    kit.reset()
    parts = []
    seat = box("seat", -0.21, 0.21, -0.44, -0.02, 0.43, 0.47)
    bevel(seat, 0.008, 1, 40.0)
    parts.append(paint(seat, "Wood_Varnish"))
    for x in (-0.18, 0.18):
        for y in (-0.41, -0.05):
            top = 0.9 if y > -0.1 else 0.43
            parts.append(paint(box("leg", x - 0.018, x + 0.018, y - 0.018, y + 0.018, 0.0, top), "Wood_Varnish"))
    for z in (0.62, 0.82):
        parts.append(paint(box("back", -0.2, 0.2, -0.065, -0.035, z - 0.04, z + 0.04), "Wood_Varnish"))
    finish(name, parts, [collision(name, 0, -0.21, 0.21, -0.44, -0.02, 0.0, 0.9)], smooth=30.0)


def tv(name):
    kit.reset()
    parts = []
    stand = box("stand", -0.45, 0.45, -0.45, 0.0, 0.0, 0.55)
    bevel(stand, 0.01, 1, 40.0)
    parts.append(paint(stand, "Wood_Varnish"))
    case = box("case", -0.3, 0.3, -0.42, -0.02, 0.55, 1.0)
    bevel(case, 0.03, 2, 40.0)
    parts.append(paint(case, "Plastic_Black"))
    back = box("back", -0.2, 0.2, -0.02, 0.0, 0.62, 0.92)
    parts.append(paint(back, "Plastic_Black"))
    parts.append(paint(box("screen", -0.23, 0.17, -0.425, -0.42, 0.62, 0.94), "Glass_Dirty"))
    for z in (0.7, 0.8):
        parts.append(paint(cylinder("knob", 0.018, (0.24, -0.42, z), (0.24, -0.44, z), sides=8), "Metal_Galvanized"))
    finish(name, parts, [collision(name, 0, -0.45, 0.45, -0.45, 0.0, 0.0, 1.0)], smooth=30.0)


def radiator(name):
    kit.reset()
    ribs = []
    for k in range(10):
        x = -0.45 + k * 0.1
        rib = box("rib", x - 0.035, x + 0.035, -0.1, -0.02, 0.15, 0.75)
        bevel(rib, 0.012, 2, 40.0)
        ribs.append(rib)
    ob = paint(join(ribs, "ribs"), "Metal_White")
    pipe = paint(cylinder("pipe", 0.012, (-0.55, -0.06, 0.2), (0.55, -0.06, 0.2), sides=8), "Metal_White")
    finish(name, [ob, pipe], [collision(name, 0, -0.5, 0.5, -0.1, 0.0, 0.15, 0.75)], smooth=40.0)


def fridge(name):
    kit.reset()
    parts = []
    body = box("body", -0.3, 0.3, -0.62, 0.0, 0.0, 1.6)
    bevel(body, 0.04, 3, 40.0)
    parts.append(paint(body, "Metal_White"))
    parts.append(paint(box("seam", -0.29, 0.29, -0.625, -0.62, 1.12, 1.13), "Wall_Dark"))
    parts.append(paint(box("handle", 0.2, 0.23, -0.66, -0.62, 1.2, 1.45), "Metal_Galvanized"))
    parts.append(paint(box("handle", 0.2, 0.23, -0.66, -0.62, 0.75, 1.05), "Metal_Galvanized"))
    finish(name, parts, [collision(name, 0, -0.3, 0.3, -0.62, 0.0, 0.0, 1.6)], smooth=40.0)


PIECES = {
    "SM_Town_Sofa": sofa, "SM_Town_Bed": bed, "SM_Town_Wardrobe": wardrobe, "SM_Town_KitchenUnit": kitchen_unit, "SM_Town_WoodTable": wood_table,
    "SM_Town_WoodChair": wood_chair, "SM_Town_TV": tv, "SM_Town_Radiator": radiator, "SM_Town_Fridge": fridge,
    "SM_Town_Car": car, "SM_Town_CarWreck": car_wreck, "SM_Town_Kiosk": kiosk, "SM_Town_BusShelter": bus_shelter, "SM_Town_Monument": monument,
    "SM_Town_Bench": bench,
    "SM_Town_BareTree_A": lambda n: bare_tree(n, 41, 7.0), "SM_Town_BareTree_B": lambda n: bare_tree(n, 77, 9.0),
    "SM_Town_SnowPile_A": lambda n: snow_pile(n, 3, 1.6, 0.9, 0.45), "SM_Town_SnowPile_B": lambda n: snow_pile(n, 9, 2.4, 1.2, 0.7),
    "SM_Town_SnowPile_C": lambda n: snow_pile(n, 17, 3.2, 1.5, 0.9),
    "SM_Town_Playground": playground, "SM_Town_Dumpster": dumpster, "SM_Town_LowFence": low_fence, "SM_Town_StreetSign": street_sign,
    "SM_Town_GarageDoors": garage_doors, "SM_Town_GarageDoorsOpen": garage_doors_open, "SM_Town_Balcony": balcony,
}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        print("usage: blender -b -P blender_lot24_town.py -- <output folder> [name ...]")
        return
    kit.OUT = args[0]
    os.makedirs(kit.OUT, exist_ok=True)
    for name in (args[1:] or list(PIECES)):
        PIECES[name](name)
        print("built", name)


if __name__ == "__main__":
    main()
