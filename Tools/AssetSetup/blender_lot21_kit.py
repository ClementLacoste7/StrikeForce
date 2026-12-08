# Strike Force - Lot 21: architecture and site pieces of Quarry Outpost R4, modelled in Blender (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot21_kit.py -- <output folder> [name ...]
#
# Without names every piece is built. Helpers of blender_lot19_kit.py and blender_lot20_kit.py (same folder). Units: meters.
# Each part carries a Blender material named after the R4 material instance it takes in Unreal (MI_R4_<name>): the importer
# (import_lot21_assets.py) assigns the instances by slot name.
#
# Facade pieces: the wall is the plane y = 0 and the piece stands on its outer side (+y). X runs along the wall, Z is up.
# They give the generated buildings what a box lacks: chamfered edges, shadow lines, reveals, glass.
#   SM_R4_Cornice             cap of a roof parapet, 1 m (the builder scales it along the wall): overhang with a drip
#   SM_R4_CornerTrim          chamfered corner band wrapping an outer corner of a building, 1 m high (scaled in height)
#   SM_R4_Pilaster            chamfered rib on a blind stretch of wall, 1 m high (scaled in height)
#   SM_R4_Window_<w>          window of w cm (80 to 240 by 20) by 110: concrete surround, sloped sill, steel frame with
#                             glazing bars set back in the reveal, small shards of the panes (no collision)
#   SM_R4_DoorFrame_<w>       door of w cm (100 to 240 by 20) by 220: concrete surround, steel frame, threshold
#   SM_R4_Downpipe_<n>        rain hopper, pipe with its brackets and shoe, for a building of n storeys (1 or 2)
# Interiors:
#   SM_R4_CeilingBeam         concrete beam under a slab, 1 m (scaled along its length), chamfered
#   SM_R4_PipeRun             2 m of two pipes hung under a slab
# Site:
#   SM_R4_UtilityPole         8 m timber pole with a crossarm and three insulators; SM_R4_UtilityPoleTransformer with a transformer
#   SM_R4_CableSpan           three wires sagging over 10 m (scaled by the builder to the distance between two poles)
#   SM_R4_CableSingle         one wire sagging over 10 m (from a pole to a building)
#   SM_R4_DryGrass_A/B/C      clumps of dry grass (blades as geometry, no alpha)
#   SM_R4_DeadBush            leafless bush, 1.1 m
#   SM_R4_RubblePile          heap of broken concrete with bars and planks, 2.2 x 1.6 x 0.5 m
#   SM_R4_TrashHeap           bin bags, boxes and cans against a wall, 1.6 x 1.1 x 0.7 m
#   SM_R4_Scaffold            scaffold of two bays and two decks, 4.2 x 1.2 x 4.3 m

import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import blender_lot20_kit as k20  # noqa: E402
import bpy  # noqa: E402

kit = k20.kit
box, prism, bevel, shade, join, mesh_object = kit.box, kit.prism, kit.bevel, kit.shade, kit.join, kit.mesh_object
paint, cylinder, tube, finish, lathe = k20.paint, k20.cylinder, k20.tube, k20.finish, k20.lathe
k20.COLORS.update({"Concrete_Precast": (0.62, 0.6, 0.56), "Wall_Dark": (0.3, 0.3, 0.29), "Glass_Dirty": (0.08, 0.1, 0.12), "DryGrass": (0.72, 0.62, 0.36),
                   "DeadWood": (0.42, 0.36, 0.3), "Cardboard": (0.55, 0.42, 0.26), "Trash_Bag": (0.05, 0.05, 0.06)})


def moved(ob, location=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0)):
    ob.location = location
    ob.rotation_euler = rotation
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.select_set(False)
    return ob


def collision(name, index, x0, x1, y0, y1, z0, z1):
    return box("UCX_%s_%02d" % (name, index), x0, x1, y0, y1, z0, z1)


# =====================================================================================================================
# Facades
# =====================================================================================================================

def cornice(name):
    kit.reset()
    # profile (y, z), counter clockwise: over the parapet (30 cm thick, toward -y), overhang of 9 cm with a chamfer and a drip
    profile = [(-0.335, 0.0), (0.035, 0.0), (0.035, -0.07), (0.06, -0.07), (0.06, -0.01), (0.075, -0.01), (0.075, 0.0), (0.095, 0.0),
               (0.095, 0.09), (0.07, 0.125), (-0.31, 0.125), (-0.335, 0.1)]
    ob = prism(name, profile, -0.5, 0.5)
    paint(ob, "Concrete_Precast")
    finish(name, [ob], smooth=28.0)


def corner_trim(name):
    kit.reset()
    # the corner of the building is the origin; its two outer faces are y = 0 (toward -x) and x = 0 (toward -y)
    t, w, c = 0.035, 0.24, 0.028
    outline = [(-w, 0.0), (-w, t - 0.012), (-w + 0.012, t), (t - c, t), (t, t - c), (t, -w + 0.012), (t - 0.012, -w), (0.0, -w), (0.0, 0.0)]
    verts = [(x, y, 0.0) for x, y in outline] + [(x, y, 1.0) for x, y in outline]
    n = len(outline)
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    ob = mesh_object(name, verts, faces)
    paint(ob, "Concrete_Precast")
    finish(name, [ob], smooth=40.0)


def pilaster(name):
    kit.reset()
    w, d, c = 0.30, 0.07, 0.022
    outline = [(-w / 2, 0.0), (w / 2, 0.0), (w / 2, d - c), (w / 2 - c, d), (-w / 2 + c, d), (-w / 2, d - c)]
    verts = [(x, y, 0.0) for x, y in outline] + [(x, y, 1.0) for x, y in outline]
    n = len(outline)
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    ob = mesh_object(name, verts, faces)
    paint(ob, "Concrete_Precast")
    finish(name, [ob], smooth=40.0)


def surround(width, height, band, proud, bottom):
    """Concrete surround of an opening: jambs and head (and bottom band when asked), chamfered, proud of the wall"""
    parts = []
    for x in (-width / 2 - band, width / 2):
        parts.append(box("jamb", x, x + band, 0.0, proud, 0.0, height))
    parts.append(box("head", -width / 2 - band, width / 2 + band, 0.0, proud, height, height + band * 1.2))
    if bottom:
        parts.append(box("apron", -width / 2 - band, width / 2 + band, 0.0, proud * 0.7, -band * 0.9, 0.0))
    ob = join(parts, "surround")
    bevel(ob, 0.012, 2, 50.0)
    return paint(ob, "Concrete_Precast")


def window(name, width):
    kit.reset()
    rng = random.Random(int(width * 1000))
    height, wall, back = 1.10, 0.30, -0.17
    parts = [surround(width, height, 0.09, 0.035, True)]
    # sill: sloped stone under the opening, with a nose over the apron
    sill = prism("sill", [(-0.12, -0.01), (0.075, -0.035), (0.075, -0.075), (0.06, -0.075), (0.045, -0.06), (-0.12, -0.06)], -width / 2 - 0.06, width / 2 + 0.06)
    parts.append(paint(sill, "Concrete_Precast"))
    # steel frame in the reveal, glazing bars
    f, steel = 0.045, []
    for x in (-width / 2, width / 2 - f):
        steel.append(box("stile", x, x + f, back - 0.02, back + 0.02, 0.0, height))
    for z in (0.0, height - f):
        steel.append(box("rail", -width / 2, width / 2, back - 0.02, back + 0.02, z, z + f))
    columns = max(2, int(round(width / 0.55)))
    for i in range(1, columns):
        x = -width / 2 + width * i / columns
        steel.append(box("bar", x - 0.012, x + 0.012, back - 0.014, back + 0.014, f, height - f))
    steel.append(box("bar", -width / 2 + f, width / 2 - f, back - 0.014, back + 0.014, height * 0.56 - 0.012, height * 0.56 + 0.012))
    frame = join(steel, "frame")
    parts.append(paint(frame, "Metal_Frame"))
    # what is left of the glass: shards along the bars
    verts, faces = [], []

    def tri(a, b, c):
        base = len(verts)
        verts.extend([(a[0], back, a[1]), (b[0], back, b[1]), (c[0], back, c[1])])
        faces.append((base, base + 1, base + 2))
        faces.append((base + 2, base + 1, base))

    for i in range(columns):
        xa = -width / 2 + width * i / columns + (f if i == 0 else 0.012)
        xb = -width / 2 + width * (i + 1) / columns - (f if i == columns - 1 else 0.012)
        for (za, zb, upper) in ((f, height * 0.56 - 0.012, False), (height * 0.56 + 0.012, height - f, True)):
            # shards: small triangles standing on the edges of the pane. No whole pane and nothing large: the glass has
            # no collision, what the player cannot see through must not hide who can shoot through it
            for _ in range(rng.randint(0, 2)):
                edge = rng.choice("blrt")
                size = rng.uniform(0.04, 0.11)
                if edge == "b":
                    x = rng.uniform(xa, xb - size)
                    tri((x, za), (x + size, za), (x + size * rng.uniform(0.2, 0.8), za + size * rng.uniform(0.6, 1.4)))
                elif edge == "t":
                    x = rng.uniform(xa, xb - size)
                    tri((x, zb), (x + size * rng.uniform(0.2, 0.8), zb - size * rng.uniform(0.6, 1.4)), (x + size, zb))
                elif edge == "l":
                    z = rng.uniform(za, zb - size)
                    tri((xa, z), (xa + size * rng.uniform(0.5, 1.2), z + size * rng.uniform(0.2, 0.8)), (xa, z + size))
                else:
                    z = rng.uniform(za, zb - size)
                    tri((xb, z), (xb, z + size), (xb - size * rng.uniform(0.5, 1.2), z + size * rng.uniform(0.2, 0.8)))
    glass = mesh_object("glass", verts, faces)
    glass.data.materials.append(k20.material("Glass_Dirty"))
    parts.append(glass)
    finish(name, parts, smooth=40.0)


def door_frame(name, width):
    kit.reset()
    height, back = 2.20, -0.10
    parts = [surround(width, height, 0.11, 0.04, False)]
    f, steel = 0.06, []
    for x in (-width / 2, width / 2 - f):
        steel.append(box("post", x, x + f, back - 0.07, back + 0.07, 0.0, height))
    steel.append(box("head", -width / 2, width / 2, back - 0.07, back + 0.07, height - f, height))
    frame = join(steel, "frame")
    bevel(frame, 0.006, 1, 50.0)
    parts.append(paint(frame, "Metal_Frame"))
    sill = box("threshold", -width / 2, width / 2, -0.26, 0.05, -0.012, 0.012)
    bevel(sill, 0.005, 1, 50.0)
    parts.append(paint(sill, "Metal_Galvanized"))
    finish(name, parts, smooth=40.0)


def downpipe(name, storeys):
    kit.reset()
    top = storeys * 3.40 + 0.55
    pipe = [cylinder("pipe", 0.045, (0.0, 0.085, 0.22), (0.0, 0.085, top - 0.2), 10)]
    # hopper under the scupper of the parapet
    hopper = box("hopper", -0.14, 0.14, 0.02, 0.2, top - 0.22, top)
    bevel(hopper, 0.012, 1, 50.0)
    pipe.append(hopper)
    pipe.append(cylinder("spout", 0.03, (0.0, -0.05, top - 0.05), (0.0, 0.06, top - 0.07), 8))
    # shoe turned away from the wall
    pipe.append(tube("shoe", [(0.0, 0.085, 0.24), (0.0, 0.09, 0.14), (0.0, 0.14, 0.07), (0.0, 0.22, 0.05)], 0.045, 10))
    z = 0.7
    while z < top - 0.4:
        pipe.append(box("clip", -0.06, 0.06, 0.0, 0.135, z - 0.012, z + 0.012))
        z += 1.25
    ob = join(pipe, "pipe")
    paint(ob, "Metal_Galvanized")
    finish(name, [ob], smooth=50.0)


# =====================================================================================================================
# Interiors
# =====================================================================================================================

def ceiling_beam(name):
    kit.reset()
    w, d, c = 0.25, 0.28, 0.025
    profile = [(-w / 2, 0.0), (-w / 2, -d + c), (-w / 2 + c, -d), (w / 2 - c, -d), (w / 2, -d + c), (w / 2, 0.0)]
    ob = prism(name, profile, -0.5, 0.5)
    paint(ob, "Concrete_Precast")
    finish(name, [ob], smooth=40.0)


def pipe_run(name):
    kit.reset()
    parts = [cylinder("main", 0.035, (-1.0, 0.0, -0.3), (1.0, 0.0, -0.3), 10), cylinder("small", 0.016, (-1.0, 0.12, -0.27), (1.0, 0.12, -0.27), 8)]
    for x in (-0.7, 0.7):
        parts.append(cylinder("rod", 0.006, (x, -0.06, 0.0), (x, -0.06, -0.36), 5))
        parts.append(cylinder("rod", 0.006, (x, 0.17, 0.0), (x, 0.17, -0.36), 5))
        parts.append(box("rail", x - 0.015, x + 0.015, -0.08, 0.19, -0.365, -0.35))
        parts.append(box("collar", x - 0.02, x + 0.02, -0.045, 0.045, -0.345, -0.255))
    for x in (-0.25, 0.4):
        parts.append(cylinder("joint", 0.043, (x - 0.03, 0.0, -0.3), (x + 0.03, 0.0, -0.3), 10))
    ob = join(parts, "pipes")
    paint(ob, "Metal_Galvanized")
    finish(name, [ob], smooth=50.0)


# =====================================================================================================================
# Site
# =====================================================================================================================

WIRE_Y = (-0.85, 0.0, 0.85)
WIRE_Z = 7.42


def utility_pole(name, transformer):
    kit.reset()
    pole = lathe("pole", [(0.0, 0.0), (0.13, 0.0), (0.125, 2.0), (0.105, 6.0), (0.09, 8.0), (0.0, 8.0)], 12)
    arm = [box("crossarm", -0.05, 0.05, -1.0, 1.0, 7.18, 7.30)]
    arm.append(tube("brace", [(0.07, -0.6, 7.2), (0.1, 0.0, 6.7)], 0.012, 4))
    arm.append(tube("brace", [(0.07, 0.6, 7.2), (0.1, 0.0, 6.7)], 0.012, 4))
    timber = join([pole] + arm, "timber")
    paint(timber, "Wood_Plank")
    parts = [timber]
    fittings = []
    for y in WIRE_Y:
        fittings.append(lathe("insulator", [(0.0, 0.0), (0.02, 0.0), (0.02, 0.03), (0.045, 0.04), (0.045, 0.055), (0.03, 0.065), (0.045, 0.075), (0.045, 0.09), (0.02, 0.1), (0.0, 0.1)], 10))
        moved(fittings[-1], (0.0, y, 7.30))
    for z in (1.6, 2.1, 2.6, 3.1):
        fittings.append(cylinder("step", 0.008, (0.0, 0.12, z), (0.0, 0.26, z), 5))
    fittings.append(box("band", -0.14, 0.14, -0.14, 0.14, 6.6, 6.64))
    if transformer:
        can = lathe("can", [(0.0, 0.0), (0.27, 0.0), (0.27, 0.72), (0.2, 0.8), (0.0, 0.8)], 14)
        moved(can, (0.42, 0.0, 5.7))
        fittings.append(can)
        fittings.append(box("bracket", 0.1, 0.42, -0.04, 0.04, 5.9, 5.96))
        fittings.append(box("bracket", 0.1, 0.42, -0.04, 0.04, 6.3, 6.36))
        for y in (-0.12, 0.12):
            fittings.append(cylinder("bushing", 0.025, (0.42, y, 6.5), (0.42, y, 6.72), 8))
            fittings.append(tube("lead", [(0.42, y, 6.72), (0.25, y * 2.0, 7.0), (0.0, y * 4.0, 7.38)], 0.006, 4))
    metal = join(fittings, "fittings")
    paint(metal, "Metal_Galvanized")
    parts.append(metal)
    finish(name, parts, [collision(name, 0, -0.14, 0.14, -0.14, 0.14, 0.0, 8.0)], smooth=50.0)


def cable(name, wires, sag):
    kit.reset()
    parts = []
    for y in wires:
        points = [(10.0 * i / 16.0, y, -sag * 4.0 * (i / 16.0) * (1.0 - i / 16.0)) for i in range(17)]
        parts.append(tube("wire", points, 0.012, 3))
    ob = join(parts, "wires")
    paint(ob, "Rubber_Black")
    finish(name, [ob], smooth=80.0)


def dry_grass(name, seed, radius, blades, low, high):
    kit.reset()
    rng = random.Random(seed)
    verts, faces = [], []
    for _ in range(blades):
        a, r = rng.uniform(0.0, 2.0 * math.pi), radius * math.sqrt(rng.random())
        bx, by = r * math.cos(a), r * math.sin(a)
        height = rng.uniform(low, high) * (1.0 - 0.45 * r / radius)
        lean_a = a + rng.uniform(-0.9, 0.9)
        lean = rng.uniform(0.15, 0.55) * height
        width = rng.uniform(0.006, 0.012)
        ux, uy = math.cos(lean_a + math.pi / 2), math.sin(lean_a + math.pi / 2)
        base = len(verts)
        rings = 4
        for i in range(rings + 1):
            t = i / rings
            cx, cy, cz = bx + math.cos(lean_a) * lean * t * t, by + math.sin(lean_a) * lean * t * t, height * t
            w = width * (1.0 - t * 0.92)
            # triangular section: a blade seen from every side
            for q in range(3):
                ang = q * 2.0 * math.pi / 3.0
                verts.append((cx + (ux * math.cos(ang) + math.cos(lean_a) * math.sin(ang)) * w, cy + (uy * math.cos(ang) + math.sin(lean_a) * math.sin(ang)) * w, cz))
        for i in range(rings):
            for q in range(3):
                j = (q + 1) % 3
                faces.append((base + i * 3 + q, base + i * 3 + j, base + (i + 1) * 3 + j, base + (i + 1) * 3 + q))
    ob = mesh_object(name, verts, faces)
    paint(ob, "DryGrass")
    finish(name, [ob], smooth=80.0)


def dead_bush(name):
    kit.reset()
    rng = random.Random(77)
    parts = []

    def branch(p, direction, length, radius, depth):
        end = tuple(p[i] + direction[i] * length for i in range(3))
        mid = tuple((p[i] + end[i]) * 0.5 + rng.uniform(-0.04, 0.04) * length for i in range(3))
        parts.append(tube("twig", [p, mid, end], radius, 4))
        if depth == 0:
            return
        for _ in range(rng.randint(2, 3)):
            d = [direction[i] + rng.uniform(-0.75, 0.75) for i in range(3)]
            d[2] = abs(d[2]) * 0.6 + 0.25
            norm = math.sqrt(sum(c * c for c in d))
            start = tuple(p[i] + direction[i] * length * rng.uniform(0.45, 1.0) for i in range(3))
            branch(start, [c / norm for c in d], length * rng.uniform(0.55, 0.75), radius * 0.62, depth - 1)

    for k in range(6):
        a = k * math.pi / 3 + rng.uniform(-0.3, 0.3)
        d = [math.cos(a) * 0.55, math.sin(a) * 0.55, 0.85]
        norm = math.sqrt(sum(c * c for c in d))
        branch((math.cos(a) * 0.04, math.sin(a) * 0.04, 0.0), [c / norm for c in d], rng.uniform(0.38, 0.55), 0.014, 3)
    ob = join(parts, "twigs")
    paint(ob, "DeadWood")
    finish(name, [ob], smooth=80.0)


def rubble_pile(name):
    kit.reset()
    rng = random.Random(5)
    chunks = []
    for _ in range(95):
        a, r = rng.uniform(0.0, 2.0 * math.pi), math.sqrt(rng.random())
        x, y = r * 1.05 * math.cos(a), r * 0.75 * math.sin(a)
        peak = 0.42 * (1.0 - r) ** 1.3
        # slabs of a broken wall, blocks and small bits
        kind = rng.random()
        if kind < 0.3:
            size = [rng.uniform(0.25, 0.55), rng.uniform(0.18, 0.4), rng.uniform(0.06, 0.11)]
        elif kind < 0.6:
            size = [rng.uniform(0.14, 0.3) for _ in range(3)]
        else:
            size = [rng.uniform(0.04, 0.11) for _ in range(3)]
        size = [c * (1.15 - 0.5 * r) for c in size]
        chunk = box("chunk", -size[0] / 2, size[0] / 2, -size[1] / 2, size[1] / 2, -size[2] / 2, size[2] / 2)
        moved(chunk, (x, y, max(size) * 0.25 + peak * rng.uniform(0.3, 1.0)), (rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(0.0, 3.1)))
        chunks.append(chunk)
    concrete = join(chunks, "chunks")
    bevel(concrete, 0.012, 1, 50.0)
    parts = [paint(concrete, "Concrete_Precast")]
    bars = []
    for _ in range(7):
        a = rng.uniform(0.0, 2.0 * math.pi)
        p0 = (rng.uniform(-0.5, 0.5), rng.uniform(-0.35, 0.35), rng.uniform(0.1, 0.3))
        p1 = (p0[0] + math.cos(a) * rng.uniform(0.4, 0.8), p0[1] + math.sin(a) * rng.uniform(0.4, 0.8), p0[2] + rng.uniform(0.05, 0.4))
        mid = ((p0[0] + p1[0]) / 2 + rng.uniform(-0.1, 0.1), (p0[1] + p1[1]) / 2 + rng.uniform(-0.1, 0.1), (p0[2] + p1[2]) / 2 + rng.uniform(0.0, 0.12))
        bars.append(tube("bar", [p0, mid, p1], 0.007, 4))
    parts.append(paint(join(bars, "bars"), "Steel_Rusted"))
    planks = []
    for (x, y, yaw, tilt) in ((-0.6, 0.3, 0.4, 0.25), (0.5, -0.35, 2.2, 0.18)):
        plank = box("plank", -0.55, 0.55, -0.06, 0.06, -0.012, 0.012)
        moved(plank, (x, y, 0.2), (tilt, 0.1, yaw))
        planks.append(plank)
    parts.append(paint(join(planks, "planks"), "Wood_Plank"))
    finish(name, parts, [collision(name, 0, -0.85, 0.85, -0.6, 0.6, 0.0, 0.34)], smooth=40.0)


def trash_heap(name):
    kit.reset()
    rng = random.Random(11)
    bags = []
    for (x, y, s) in ((-0.45, 0.2, 0.34), (-0.05, 0.28, 0.4), (0.38, 0.22, 0.33), (-0.25, 0.55, 0.3), (0.2, 0.62, 0.36), (0.05, 0.42, 0.32)):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0)
        bag = bpy.context.view_layer.objects.active
        for v in bag.data.vertices:
            v.co.x *= s * rng.uniform(0.85, 1.15) * (1.0 + 0.12 * math.sin(v.co.z * 7.0))
            v.co.y *= s * rng.uniform(0.85, 1.15)
            v.co.z = max(v.co.z * s * 0.8, -s * 0.5)
        moved(bag, (x, y, s * 0.5 + (0.3 if (x, y) == (0.05, 0.42) else 0.0)), (0.0, 0.0, rng.uniform(0.0, 3.0)))
        bags.append(bag)
        knot = cylinder("knot", 0.035, (x, y, s * 0.82 + (0.3 if (x, y) == (0.05, 0.42) else 0.0)), (x + 0.03, y, s * 0.98 + (0.3 if (x, y) == (0.05, 0.42) else 0.0)), 6, radius1=0.06)
        bags.append(knot)
    parts = [paint(join(bags, "bags"), "Trash_Bag")]
    boxes = []
    for (x, y, sx, sy, sz, yaw, tilt) in ((0.62, 0.55, 0.42, 0.3, 0.3, 0.3, 0.0), (-0.68, 0.5, 0.36, 0.36, 0.22, -0.2, 0.0), (0.66, 0.5, 0.34, 0.26, 0.2, 0.9, 0.12)):
        carton = box("carton", -sx / 2, sx / 2, -sy / 2, sy / 2, 0.0, sz)
        moved(carton, (x, y, 0.0 if tilt == 0.0 else 0.3), (tilt, 0.0, yaw))
        boxes.append(carton)
    flap = box("flap", -0.21, 0.21, -0.14, 0.0, 0.0, 0.006)
    moved(flap, (0.62, 0.42, 0.3), (0.9, 0.0, 0.3))
    boxes.append(flap)
    parts.append(paint(join(boxes, "boxes"), "Cardboard"))
    cans = []
    for _ in range(9):
        x, y = rng.uniform(-0.75, 0.75), rng.uniform(-0.05, 0.25)
        can = cylinder("can", 0.033, (0.0, 0.0, 0.0), (0.11, 0.0, 0.0), 8)
        moved(can, (x, y, 0.034), (0.0, 0.0, rng.uniform(0.0, 3.1)))
        cans.append(can)
    parts.append(paint(join(cans, "cans"), "Steel_Rusted"))
    finish(name, parts, smooth=60.0)


def scaffold(name):
    kit.reset()
    bay, depth, lift, lifts = 2.07, 1.2, 2.0, 2
    tubes, decks, colliders = [], [], []
    xs = (-bay, 0.0, bay)
    top = lift * lifts + 0.3
    for x in xs:
        for y in (0.08, depth):
            tubes.append(cylinder("standard", 0.024, (x, y, 0.0), (x, y, top), 8))
            tubes.append(box("plate", x - 0.075, x + 0.075, y - 0.075, y + 0.075, 0.0, 0.012))
            colliders.append(collision(name, len(colliders), x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0.0, top))
        for level in range(lifts + 1):
            z = 0.25 if level == 0 else lift * level
            tubes.append(cylinder("transom", 0.024, (x, 0.02, z), (x, depth + 0.06, z), 8))
    for level in range(lifts + 1):
        z = 0.25 if level == 0 else lift * level
        for y in (0.08, depth):
            tubes.append(cylinder("ledger", 0.024, (-bay - 0.06, y, z), (bay + 0.06, y, z), 8))
        if level > 0:
            # guard rails on the outer side and at the ends
            for dz in (0.5, 1.0):
                tubes.append(cylinder("guard", 0.02, (-bay, depth, z + dz), (bay, depth, z + dz), 6))
            for board in range(5):
                y0 = 0.1 + board * 0.225
                for (x0, x1) in ((-bay + 0.02, -0.02), (0.02, bay - 0.02)):
                    decks.append(box("board", x0, x1, y0, y0 + 0.215, z + 0.03, z + 0.068))
            colliders.append(collision(name, len(colliders), -bay, bay, 0.08, depth, z + 0.02, z + 0.075))
    # braces of the outer face, one per bay and lift, and a ladder at one end
    for level in range(lifts):
        z0 = 0.25 if level == 0 else lift * level
        for i, (xa, xb) in enumerate(((-bay, 0.0), (0.0, bay))):
            a, b = (xa, xb) if (i + level) % 2 == 0 else (xb, xa)
            tubes.append(cylinder("brace", 0.02, (a, depth + 0.03, z0 + 0.1), (b, depth + 0.03, lift * (level + 1) - 0.1), 6))
    for y in (0.35, 0.75):
        tubes.append(cylinder("stile", 0.016, (bay + 0.09, y, 0.0), (bay + 0.09, y, lift * lifts + 0.9), 6))
    for i in range(int((lift * lifts + 0.7) / 0.28)):
        tubes.append(cylinder("rung", 0.012, (bay + 0.09, 0.35, 0.28 + i * 0.28), (bay + 0.09, 0.75, 0.28 + i * 0.28), 5))
    steel = join(tubes, "tubes")
    parts = [paint(steel, "Metal_Galvanized")]
    wood = join(decks, "decks")
    bevel(wood, 0.004, 1, 50.0)
    parts.append(paint(wood, "Wood_Plank"))
    finish(name, parts, colliders, smooth=50.0)


PIECES = {
    "SM_R4_Cornice": lambda: cornice("SM_R4_Cornice"),
    "SM_R4_CornerTrim": lambda: corner_trim("SM_R4_CornerTrim"),
    "SM_R4_Pilaster": lambda: pilaster("SM_R4_Pilaster"),
    "SM_R4_Downpipe_1": lambda: downpipe("SM_R4_Downpipe_1", 1),
    "SM_R4_Downpipe_2": lambda: downpipe("SM_R4_Downpipe_2", 2),
    "SM_R4_CeilingBeam": lambda: ceiling_beam("SM_R4_CeilingBeam"),
    "SM_R4_PipeRun": lambda: pipe_run("SM_R4_PipeRun"),
    "SM_R4_UtilityPole": lambda: utility_pole("SM_R4_UtilityPole", False),
    "SM_R4_UtilityPoleTransformer": lambda: utility_pole("SM_R4_UtilityPoleTransformer", True),
    "SM_R4_CableSpan": lambda: cable("SM_R4_CableSpan", WIRE_Y, 0.55),
    "SM_R4_CableSingle": lambda: cable("SM_R4_CableSingle", (0.0,), 0.7),
    "SM_R4_DryGrass_A": lambda: dry_grass("SM_R4_DryGrass_A", 1, 0.32, 46, 0.3, 0.62),
    "SM_R4_DryGrass_B": lambda: dry_grass("SM_R4_DryGrass_B", 2, 0.5, 70, 0.22, 0.48),
    "SM_R4_DryGrass_C": lambda: dry_grass("SM_R4_DryGrass_C", 3, 0.22, 30, 0.4, 0.85),
    "SM_R4_DeadBush": lambda: dead_bush("SM_R4_DeadBush"),
    "SM_R4_RubblePile": lambda: rubble_pile("SM_R4_RubblePile"),
    "SM_R4_TrashHeap": lambda: trash_heap("SM_R4_TrashHeap"),
    "SM_R4_Scaffold": lambda: scaffold("SM_R4_Scaffold"),
}
for _w in range(80, 241, 20):
    PIECES["SM_R4_Window_%d" % _w] = (lambda w=_w: window("SM_R4_Window_%d" % w, w / 100.0))
for _w in range(100, 241, 20):
    PIECES["SM_R4_DoorFrame_%d" % _w] = (lambda w=_w: door_frame("SM_R4_DoorFrame_%d" % w, w / 100.0))

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    wanted = args[1:] or list(PIECES)
    failed = []
    for piece in wanted:
        try:
            PIECES[piece]()
        except Exception:
            import traceback
            failed.append(piece)
            print("KIT FAILED", piece, traceback.format_exc())
    print("KIT DONE", kit.OUT, len(wanted) - len(failed), "pieces", "FAILED " + ",".join(failed) if failed else "")
