# Strike Force - Lot 22: wall relief, roofs, glazing and furniture of Quarry Outpost R4, modelled in Blender (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot22_kit.py -- <output folder> [name ...]
#
# Without names every piece is built. Helpers of blender_lot19_kit.py, blender_lot20_kit.py and blender_lot21_kit.py (same
# folder). Units: meters. Each part carries a Blender material named after the R4 material instance it takes in Unreal
# (MI_R4_<name>): the importer (import_lot22_assets.py) assigns the instances by slot name.
# SF_KIT_PREVIEW=<folder>: a picture of each piece as it is exported.
#
# Facade pieces: the wall is the plane y = 0 and the piece stands on its outer side (+y). X runs along the wall, Z is up.
#   SM_R4_PlasterBreak_A/B/C  a place where the render fell off the wall: a swollen lip of render (slot Wall_Render: the
#                             builder gives it the material of the wall it stands on) around courses of concrete blocks
#                             with their joints. A: 1.7 x 1.3 m, B: tall, 1.1 x 2.0 m (foot of a corner), C: wide and low,
#                             2.6 x 0.9 m (foot of a wall)
#   SM_R4_BlockedWindow_<w>   a window of w cm (100, 160, 220) by 110 closed with blocks, in its concrete surround
#   SM_R4_Impacts_A/B         bursts of bullet strikes in the render: chipped rings around dark holes, 1.3 x 0.8 m
#   SM_R4_Crack_A/B           a crack running up a wall (2.4 m) with its branches and flakes
#   SM_R4_Panes_<w>           the panes of the window of w cm (80 to 240 by 20) of Lot 21, whole and dirty (slot Glass_Pane)
#   SM_R4_PanesBroken_<w>     the same panes once shot: what stays in the frame around the holes
# Roofs (origin: the middle of the footprint, on the roof slab):
#   SM_R4_RoofShed_<l>        single slope sheet roof on steel posts over a flat roof, l cm long (600, 900, 1200), 5 m deep
#                             (scaled by the builder to the depth of the roof): posts, beams, rafters, corrugated sheets with
#                             one missing and one lifted
#   SM_R4_RoofHatch           access hatch, lid open, with its ladder hoops
#   SM_R4_RoofVent            turbine ventilator and two bent vent pipes
#   SM_R4_SolarPanels         two panels on a tilted frame, 2.1 x 2.0 m
#   SM_R4_RoofTarp            tarpaulin stretched over four poles, 3 x 3 m, sagging in the middle
# Interiors (origin: on the floor, the back of the piece against the wall at y = 0, standing toward -y):
#   SM_R4_CampBed             folding camp bed with a rolled sleeping bag and a folded blanket, 1.9 x 0.7 m
#   SM_R4_SteelDesk           steel desk with three drawers, 1.4 x 0.7 m
#   SM_R4_Locker              double steel locker, one door ajar, 0.6 x 0.5 x 1.8 m
#   SM_R4_Shelving            steel shelving with boxes and cans, 1.2 x 0.45 x 1.9 m
#   SM_R4_FoldingTable        folding table, 1.8 x 0.75 m
#   SM_R4_FoldingChair        folding chair
#   SM_R4_Footlocker          soldier's trunk, 0.8 x 0.4 x 0.35 m
#   SM_R4_MapBoard            board on the wall with a map, its grid, routes, pins and photographs, 1.7 x 1.15 m
#   SM_R4_Whiteboard          white board on the wall with notes and its tray, 1.5 x 1.0 m
#   SM_R4_RadioSet            what stands on a table of the command post: radio with its handset and whip, open laptop
#   SM_R4_Monitors            two screens on their stands and a keyboard
#   SM_R4_CableRun            three cables lying on the floor over 3 m, with a junction box
#   SM_R4_Extinguisher        fire extinguisher on its wall bracket

import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import blender_lot21_kit as k21  # noqa: E402
import bpy  # noqa: E402

k20 = k21.k20
kit = k20.kit
box, prism, bevel, shade, join, mesh_object = kit.box, kit.prism, kit.bevel, kit.shade, kit.join, kit.mesh_object
paint, cylinder, tube, finish, lathe = k20.paint, k20.cylinder, k20.tube, k20.finish, k20.lathe
moved, collision, surround = k21.moved, k21.collision, k21.surround
k20.COLORS.update({"Wall_Render": (0.7, 0.68, 0.62), "Blockwork": (0.5, 0.49, 0.46), "Mortar_Dark": (0.16, 0.15, 0.14), "Glass_Pane": (0.35, 0.45, 0.5),
                   "Canvas_Olive": (0.27, 0.29, 0.17), "Fabric_Sand": (0.62, 0.55, 0.4), "Paper_White": (0.85, 0.83, 0.76), "Paint_Red": (0.6, 0.08, 0.05),
                   "Paint_Blue": (0.1, 0.22, 0.5), "Solar_Cell": (0.05, 0.08, 0.2), "Screen_Glow": (0.3, 0.8, 0.7), "Laminate_Grey": (0.42, 0.43, 0.44)})


def two_sided(ob):
    """The same faces again, turned the other way (thin sheets seen from both sides)"""
    me = ob.data
    verts = [tuple(v.co) for v in me.vertices]
    faces = [tuple(p.vertices) for p in me.polygons]
    slots = [p.material_index for p in me.polygons]
    name = ob.name
    mats = list(me.materials)
    bpy.data.objects.remove(ob, do_unlink=True)
    out = mesh_object(name, verts, faces + [tuple(reversed(f)) for f in faces])
    for m in mats:
        out.data.materials.append(m)
    for p, slot in zip(out.data.polygons, slots + slots):
        p.material_index = slot
    return out


def flat(name, material, verts, faces):
    """A painted mesh whose faces are kept as given (no winding fix: used for flat pieces whose normal is known)"""
    ob = mesh_object(name, verts, faces)
    ob.data.materials.append(k20.material(material))
    return ob


def slab(name, x0, x1, y0, y1, z_of, thickness):
    """A box whose top follows z_of(y) (a plane sloping along y)"""
    v = [(x0, y0, z_of(y0) - thickness), (x1, y0, z_of(y0) - thickness), (x1, y1, z_of(y1) - thickness), (x0, y1, z_of(y1) - thickness),
         (x0, y0, z_of(y0)), (x1, y0, z_of(y0)), (x1, y1, z_of(y1)), (x0, y1, z_of(y1))]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh_object(name, v, f)


# =====================================================================================================================
# Wall relief
# =====================================================================================================================

def outline(rng, rx, rz, count, jag):
    """Closed outline around the origin in the plane of the wall: an ellipse broken into uneven steps"""
    points = []
    for k in range(count):
        a = 2.0 * math.pi * (k + rng.uniform(-0.3, 0.3)) / count
        r = 1.0 + rng.uniform(-jag, jag) + 0.12 * math.sin(3.0 * a + rng.uniform(0.0, 0.5))
        points.append((math.cos(a) * rx * r, math.sin(a) * rz * r))
    return points


def span_at(points, z):
    """Widest stretch of the outline crossed by the horizontal line at height z: (x0, x1), None when it misses"""
    xs = []
    n = len(points)
    for i in range(n):
        (xa, za), (xb, zb) = points[i], points[(i + 1) % n]
        if (za <= z < zb) or (zb <= z < za):
            xs.append(xa + (xb - xa) * (z - za) / (zb - za))
    return (min(xs), max(xs)) if len(xs) >= 2 else None


def block_courses(rng, points, z0, z1, parts, over=0.012, face=0.010, course=0.2, length=0.4, joint=0.011):
    """Courses of blocks filling an outline between z0 and z1, in running bond; each course a little past the outline (the
    lip of the render covers their ends)"""
    row = 0
    z = z0
    while z < z1 - 0.03:
        top = min(z + course - joint, z1)
        # the stretch the outline leaves free over the whole height of the course: a block never passes the broken edge
        spans = [span_at(points, z + (top - z) * share) for share in (0.04, 0.5, 0.96)]
        if all(spans):
            xa, xb = max(sp[0] for sp in spans) - over, min(sp[1] for sp in spans) + over
            x = math.floor(xa / length) * length + (length * 0.5 if row % 2 else 0.0) - length
            while x < xb:
                a, b = max(x, xa), min(x + length - joint, xb)
                if b - a > 0.05:
                    block = box("block", a, b, 0.0, face + rng.uniform(-0.0012, 0.0018), z, top)
                    bevel(block, 0.0035, 1, 50.0)
                    parts.append(paint(block, "Blockwork"))
                x += length
        z += course
        row += 1


def plaster_break(name, rx, rz, seed, foot):
    """foot: the break reaches the ground (its outline is cut flat at the bottom, the origin is on the ground)"""
    kit.reset()
    rng = random.Random(seed)
    count = 26
    inner = outline(rng, rx, rz, count, 0.13)
    lift = rz * (0.82 if foot else 1.3)
    if foot:
        inner = [(x, max(z, -lift + 0.02)) for x, z in inner]
    parts = []
    # back of the break: the bed of the joints, just proud of the wall
    back = flat(name + "_back", "Mortar_Dark", [(x, 0.003, z + lift) for x, z in inner], [tuple(reversed(range(count)))])
    parts.append(back)
    block_courses(rng, [(x, z + lift) for x, z in inner], min(z for _, z in inner) + lift, max(z for _, z in inner) + lift, parts)
    # the lip of the render: from flush with the wall, up to its thickness where it broke, then the broken edge
    rim = 0.020
    verts, faces = [], []
    for (x, z) in inner:
        d = math.hypot(x, z) or 1.0
        ux, uz = x / d, z / d
        spread = rng.uniform(0.10, 0.22)
        crest = rng.uniform(0.02, 0.045)
        zc = z + lift
        low = foot and z <= -lift + 0.021
        # outer edge (flush), crest, broken edge (top), broken edge (bottom, at the blocks)
        verts.append((x + ux * (crest + spread), 0.0012, zc + (0.0 if low else uz * (crest + spread))))
        verts.append((x + ux * crest, rim * rng.uniform(0.75, 1.0), zc + (0.0 if low else uz * crest)))
        verts.append((x, rim * rng.uniform(0.8, 1.05), zc))
        verts.append((x - ux * 0.004, 0.006, zc + (0.0 if low else -uz * 0.004)))
    # windings given by hand, toward +y: these open shells have no inside for Blender to find
    for i in range(count):
        j = (i + 1) % count
        for k in range(3):
            faces.append((i * 4 + k + 1, j * 4 + k + 1, j * 4 + k, i * 4 + k))
    parts.append(flat(name + "_lip", "Wall_Render", verts, faces))
    # flakes of render still hanging on the blocks
    for _ in range(4):
        fx, fz = rng.uniform(-rx * 0.5, rx * 0.5), rng.uniform(-rz * 0.5, rz * 0.5) + lift
        flake = outline(rng, rng.uniform(0.05, 0.11), rng.uniform(0.04, 0.09), 7, 0.25)
        fv = [(fx + x, 0.017, fz + z) for x, z in flake] + [(fx + x * 1.15, 0.011, fz + z * 1.15) for x, z in flake]
        ff = [tuple(reversed(range(7)))] + [(i, (i + 1) % 7, 7 + (i + 1) % 7, 7 + i) for i in range(7)]
        parts.append(flat(name + "_flake", "Wall_Render", fv, ff))
    finish(name, parts, smooth=30.0)


def blocked_window(name, width):
    kit.reset()
    rng = random.Random(int(width * 100))
    height = 1.10
    parts = [surround(width, height, 0.09, 0.035, True)]
    sill = prism("sill", [(-0.02, -0.01), (0.075, -0.035), (0.075, -0.075), (0.06, -0.075), (0.045, -0.06), (-0.02, -0.06)], -width / 2 - 0.06, width / 2 + 0.06)
    parts.append(paint(sill, "Concrete_Precast"))
    parts.append(flat(name + "_back", "Mortar_Dark", [(-width / 2, 0.004, 0.0), (width / 2, 0.004, 0.0), (width / 2, 0.004, height), (-width / 2, 0.004, height)], [(3, 2, 1, 0)]))
    frame = [(-width / 2, 0.0), (width / 2, 0.0), (width / 2, height), (-width / 2, height)]
    block_courses(rng, frame, 0.0, height, parts, over=0.0, face=0.02)
    finish(name, parts, smooth=35.0)


def impacts(name, seed):
    kit.reset()
    rng = random.Random(seed)
    parts = []
    # a burst walks along a line: strikes closer together at its start
    x, z = -0.5, rng.uniform(0.2, 0.5)
    angle = rng.uniform(-0.25, 0.25)
    for k in range(rng.randint(9, 13)):
        r = rng.uniform(0.011, 0.024)
        chip = outline(rng, r * rng.uniform(2.2, 3.4), r * rng.uniform(2.0, 3.2), 9, 0.3)
        hole = outline(rng, r, r, 7, 0.15)
        # chipped ring: the render gone around the hole, sloping down to it
        cv = [(x + cx, 0.0025, z + cz) for cx, cz in chip] + [(x + cx * 0.55, 0.0062, z + cz * 0.55) for cx, cz in chip]
        cf = [(9 + i, 9 + (i + 1) % 9, (i + 1) % 9, i) for i in range(9)] + [tuple(reversed(range(9, 18)))]
        parts.append(flat("chip", "Blockwork", cv, cf))
        hv = [(x + hx, 0.0068, z + hz) for hx, hz in hole]
        parts.append(flat("hole", "Mortar_Dark", hv, [tuple(reversed(range(7)))]))
        step = rng.uniform(0.07, 0.19)
        x += math.cos(angle) * step + rng.uniform(-0.03, 0.03)
        z += math.sin(angle) * step + rng.uniform(-0.07, 0.07)
    finish(name, parts, smooth=20.0)


def crack(name, seed):
    kit.reset()
    rng = random.Random(seed)
    strips = []

    def run(x, z, heading, length, width, depth):
        """A broken line of short quads, thinner toward its end; may branch"""
        steps = int(length / 0.09)
        for k in range(steps):
            t = k / float(max(steps, 1))
            w0, w1 = width * (1.0 - t * 0.8), width * (1.0 - (k + 1) / float(max(steps, 1)) * 0.8)
            heading += rng.uniform(-0.55, 0.55)
            heading = max(min(heading, math.pi / 2 + 0.9), math.pi / 2 - 0.9)
            nx, nz = x + math.cos(heading) * 0.09, z + math.sin(heading) * 0.09
            px, pz = -math.sin(heading), math.cos(heading)
            strips.append([(x - px * w0, 0.003, z - pz * w0), (x + px * w0, 0.003, z + pz * w0), (nx + px * w1, 0.003, nz + pz * w1), (nx - px * w1, 0.003, nz - pz * w1)])
            x, z = nx, nz
            if depth < 2 and rng.random() < 0.09:
                run(x, z, heading + rng.choice((-0.9, 0.9)), length * (1.0 - t) * 0.45, w1 * 0.7, depth + 1)

    run(rng.uniform(-0.1, 0.1), 0.02, math.pi / 2, 2.4, 0.007, 0)
    verts, faces = [], []
    for quad in strips:
        base = len(verts)
        verts.extend(quad)
        faces.append((base, base + 1, base + 2, base + 3))
    parts = [flat(name + "_line", "Mortar_Dark", verts, faces)]
    # where the render lifts along the crack
    for _ in range(3):
        quad = rng.choice(strips)
        fx, fz = quad[0][0] + rng.uniform(-0.03, 0.03), quad[0][2]
        flake = outline(rng, rng.uniform(0.018, 0.04), rng.uniform(0.025, 0.05), 7, 0.25)
        fv = [(fx + x * 1.3, 0.0025, fz + z * 1.3) for x, z in flake] + [(fx + x, 0.0075, fz + z) for x, z in flake]
        ff = [(7 + i, 7 + (i + 1) % 7, (i + 1) % 7, i) for i in range(7)] + [tuple(reversed(range(7, 14)))]
        parts.append(flat(name + "_flake", "Blockwork", fv, ff))
    finish(name, parts, smooth=20.0)


# =====================================================================================================================
# Glazing: the cells of the window frames of Lot 21 (blender_lot21_kit.window)
# =====================================================================================================================

def window_cells(width):
    height, f = 1.10, 0.045
    columns = max(2, int(round(width / 0.55)))
    cells = []
    for i in range(columns):
        xa = -width / 2 + width * i / columns + (f if i == 0 else 0.012)
        xb = -width / 2 + width * (i + 1) / columns - (f if i == columns - 1 else 0.012)
        for (za, zb) in ((f, height * 0.56 - 0.012), (height * 0.56 + 0.012, height - f)):
            cells.append((xa, xb, za, zb))
    return cells


def panes(name, width, broken):
    kit.reset()
    rng = random.Random(int(width * 1000) + (7 if broken else 0))
    back = -0.168
    verts, faces = [], []
    for (xa, xb, za, zb) in window_cells(width):
        if not broken:
            base = len(verts)
            verts.extend([(xa, back, za), (xb, back, za), (xb, back, zb), (xa, back, zb)])
            faces.append((base, base + 1, base + 2, base + 3))
            continue
        kind = rng.random()
        if kind < 0.3:
            continue  # nothing left in this cell
        # what stays around a hole: the edge of the cell joined to a jagged outline, by wedges
        cx, cz = (xa + xb) * 0.5 + rng.uniform(-0.2, 0.2) * (xb - xa), (za + zb) * 0.5 + rng.uniform(-0.2, 0.2) * (zb - za)
        steps = 14
        ring_out, ring_in = [], []
        for k in range(steps):
            a = 2.0 * math.pi * k / steps
            dx, dz = math.cos(a), math.sin(a)
            # where the ray from the middle of the hole leaves the cell
            tx = ((xb if dx > 0 else xa) - cx) / dx if abs(dx) > 1e-6 else 1e9
            tz = ((zb if dz > 0 else za) - cz) / dz if abs(dz) > 1e-6 else 1e9
            reach = min(tx, tz)
            hole = reach * rng.uniform(0.45, 0.92) if kind < 0.8 else reach * rng.uniform(0.2, 0.5)
            ring_out.append((cx + dx * reach, cz + dz * reach))
            ring_in.append((cx + dx * hole, cz + dz * hole))
        # the corners of the cell, each joined to the two rays around it
        base = len(verts)
        verts.extend([(x, back, z) for x, z in ring_out] + [(x, back, z) for x, z in ring_in])
        for k in range(steps):
            j = (k + 1) % steps
            faces.append((base + k, base + j, base + steps + j, base + steps + k))
            # the wedge between two rays that leave by different sides: closed with the corner
            (x0, z0), (x1, z1) = ring_out[k], ring_out[j]
            if abs(x0 - x1) > 1e-5 and abs(z0 - z1) > 1e-5:
                corner = (x0 if (abs(x0 - xa) < 1e-5 or abs(x0 - xb) < 1e-5) else x1, z0 if (abs(z0 - za) < 1e-5 or abs(z0 - zb) < 1e-5) else z1)
                verts.append((corner[0], back, corner[1]))
                faces.append((base + k, len(verts) - 1, base + j))
    if not faces:
        verts = [(-0.01, back, 0.05), (0.01, back, 0.05), (0.0, back, 0.07)]
        faces = [(0, 1, 2)]
    ob = flat(name, "Glass_Pane", verts, faces)
    finish(name, [ob], smooth=10.0)


# =====================================================================================================================
# Roofs
# =====================================================================================================================

def roof_shed(name, length):
    kit.reset()
    rng = random.Random(int(length * 10))
    depth, low, high = 5.0, 2.15, 2.95
    hx, hy = length / 2, depth / 2

    def top(y):
        return low + (high - low) * (y + hy) / depth

    parts, steel, wood = [], [], []
    bays = int(round(length / 3.0))
    xs = [-hx + 0.35 + (length - 0.7) * i / bays for i in range(bays + 1)]
    for x in xs:
        for y in (-hy + 0.3, hy - 0.3):
            steel.append(box("post", x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0.0, top(y) - 0.22))
            steel.append(box("foot", x - 0.11, x + 0.11, y - 0.11, y + 0.11, 0.0, 0.012))
        # rafter along the slope, on the two posts
        steel.append(slab("rafter", x - 0.035, x + 0.035, -hy - 0.15, hy + 0.15, lambda y: top(y) - 0.075, 0.14))
    # purlins across the rafters
    for k in range(5):
        y = -hy + 0.05 + (depth - 0.1) * k / 4.0
        wood.append(box("purlin", -hx - 0.25, hx + 0.25, y - 0.03, y + 0.03, top(y) - 0.075, top(y) - 0.015))
    # braces at the end bays
    for x in (xs[0], xs[-1]):
        steel.append(cylinder("brace", 0.018, (x, -hy + 0.3, 0.9), (x, -hy + 1.5, top(-hy + 1.5) - 0.2), sides=6))
    frame = join(steel, name + "_steel")
    parts.append(paint(frame, "Steel_Rusted"))
    parts.append(paint(join(wood, name + "_wood"), "Wood_Plank"))
    # corrugated sheets: 1.05 m wide, three along the slope, overlapping; one missing, one lifted at a corner
    pitch, amp = 0.15, 0.019
    sheet_w = 1.05
    columns = int(math.ceil((length + 0.5) / sheet_w))
    rows = 3
    missing = (rng.randint(1, columns - 2), rng.randint(0, rows - 1))
    lifted = ((missing[0] + 2) % columns, rows - 1)
    verts, faces = [], []
    for c in range(columns):
        x0 = -hx - 0.25 + c * sheet_w
        x1 = min(x0 + sheet_w + 0.04, hx + 0.25)
        for r in range(rows):
            if (c, r) == missing:
                continue
            y0 = -hy - 0.28 + r * (depth + 0.56) / rows - 0.05
            y1 = -hy - 0.28 + (r + 1) * (depth + 0.56) / rows + 0.05
            n = max(int(round((x1 - x0) / (pitch / 4.0))), 2)
            skew = rng.uniform(-0.012, 0.012)
            base = len(verts)
            for (y, end) in ((y0, 0), (y1, 1)):
                for i in range(n + 1):
                    x = x0 + (x1 - x0) * i / n
                    z = top(y) + amp * math.sin(2.0 * math.pi * x / pitch) + 0.004 + r * 0.007 + (c % 2) * 0.003
                    if (c, r) == lifted and end == 1:
                        z += 0.22 * (i / float(n)) ** 2
                    verts.append((x + skew * end, y, z))
            for i in range(n):
                faces.append((base + i, base + i + 1, base + n + 1 + i + 1, base + n + 1 + i))
    sheets = flat(name + "_sheets", "Metal_Corrugated", verts, faces)
    parts.append(two_sided(sheets))
    colls = [collision(name, 0, -hx - 0.25, hx + 0.25, -hy - 0.28, hy + 0.28, low - 0.1, high + 0.02)]
    for i, x in enumerate(xs):
        for j, y in enumerate((-hy + 0.3, hy - 0.3)):
            colls.append(collision(name, 1 + i * 2 + j, x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0.0, low - 0.1))
    # the roof itself: a thin sloped box, not the block above (replaced here)
    bpy.data.objects.remove(colls[0], do_unlink=True)
    colls[0] = slab("UCX_%s_00" % name, -hx - 0.25, hx + 0.25, -hy - 0.28, hy + 0.28, lambda y: top(y) + 0.03, 0.12)
    finish(name, parts, colls, smooth=40.0)


def roof_hatch(name):
    kit.reset()
    parts = []
    curb = []
    for (x0, x1, y0, y1) in ((-0.5, 0.5, -0.5, -0.44), (-0.5, 0.5, 0.44, 0.5), (-0.5, -0.44, -0.44, 0.44), (0.44, 0.5, -0.44, 0.44)):
        curb.append(box("curb", x0, x1, y0, y1, 0.0, 0.28))
    c = join(curb, name + "_curb")
    bevel(c, 0.008, 1, 50.0)
    parts.append(paint(c, "Metal_Galvanized"))
    lid = box("lid", -0.52, 0.52, -0.52, 0.52, 0.0, 0.045)
    bevel(lid, 0.01, 1, 50.0)
    moved(lid, rotation=(math.radians(-72.0), 0.0, 0.0))
    moved(lid, location=(0.0, 0.52, 0.29))
    parts.append(paint(lid, "Metal_Galvanized"))
    stay = cylinder("stay", 0.009, (0.46, 0.2, 0.28), (0.46, 0.47, 0.82), sides=6)
    parts.append(paint(stay, "Metal_Frame"))
    # ladder hoops over the curb, where one climbs out
    for x in (-0.3, 0.3):
        parts.append(paint(tube("hoop", [(x, -0.47, 0.0), (x, -0.47, 1.1), (x, -0.3, 1.18), (x, -0.1, 1.1)], 0.017, sides=6), "Metal_Frame"))
    dark = flat(name + "_well", "Mortar_Dark", [(-0.44, -0.44, 0.02), (0.44, -0.44, 0.02), (0.44, 0.44, 0.02), (-0.44, 0.44, 0.02)], [(0, 1, 2, 3)])
    parts.append(dark)
    finish(name, parts, [collision(name, 0, -0.5, 0.5, -0.5, 0.5, 0.0, 0.28)], smooth=40.0)


def roof_vent(name):
    kit.reset()
    parts = []
    base = lathe("base", [(0.19, 0.0), (0.19, 0.03), (0.13, 0.06), (0.13, 0.42), (0.15, 0.44)], sides=16, cap=False)
    parts.append(paint(base, "Metal_Galvanized"))
    # turbine: a ball of curved vanes
    vanes = []
    for k in range(16):
        a = 2.0 * math.pi * k / 16
        points = []
        for s in range(7):
            t = s / 6.0
            r = 0.15 + 0.11 * math.sin(math.pi * t)
            b = a + t * 0.7
            points.append((math.cos(b) * r, math.sin(b) * r, 0.44 + 0.3 * t))
        vanes.append(tube("vane", points, 0.012, sides=4))
    parts.append(paint(join(vanes, "vanes"), "Metal_Galvanized"))
    cap = lathe("cap", [(0.0, 0.76), (0.1, 0.75), (0.16, 0.73), (0.0, 0.73)], sides=16, cap=False)
    parts.append(paint(cap, "Metal_Galvanized"))
    for (x, h) in ((0.55, 0.5), (0.8, 0.36)):
        pipe = tube("pipe", [(x, 0.0, 0.0), (x, 0.0, h), (x, 0.06, h + 0.09), (x, 0.17, h + 0.11), (x, 0.26, h + 0.04)], 0.045, sides=8)
        parts.append(paint(pipe, "Steel_Rusted"))
    finish(name, parts, [collision(name, 0, -0.2, 0.2, -0.2, 0.2, 0.0, 0.75)], smooth=50.0)


def solar_panels(name):
    kit.reset()
    parts, frame = [], []
    tilt = math.radians(24.0)

    def top(y):
        return 0.35 + (y + 1.0) * math.tan(tilt)

    for x in (-0.95, 0.0, 0.95):
        frame.append(box("leg", x - 0.02, x + 0.02, -0.92, -0.88, 0.0, top(-0.9) - 0.05))
        frame.append(box("leg", x - 0.02, x + 0.02, 0.88, 0.92, 0.0, top(0.9) - 0.05))
        frame.append(slab("rail", x - 0.02, x + 0.02, -1.0, 1.0, lambda y: top(y) - 0.03, 0.04))
    for y in (-0.9, 0.9):
        frame.append(box("tie", -0.95, 0.95, y - 0.015, y + 0.015, 0.1, 0.13))
    parts.append(paint(join(frame, name + "_frame"), "Metal_Galvanized"))
    for (x0, x1) in ((-1.03, -0.02), (0.02, 1.03)):
        parts.append(paint(slab("edge", x0, x1, -1.0, 1.0, lambda y: top(y) + 0.012, 0.04), "Metal_Galvanized"))
        cells = slab("cells", x0 + 0.025, x1 - 0.025, -0.975, 0.975, lambda y: top(y) + 0.015, 0.006)
        parts.append(paint(cells, "Solar_Cell"))
        # the lines between the cells
        lines = []
        for k in range(1, 6):
            x = x0 + (x1 - x0) * k / 6.0
            lines.append(slab("line", x - 0.003, x + 0.003, -0.975, 0.975, lambda y: top(y) + 0.0165, 0.002))
        for k in range(1, 10):
            y = -0.975 + 1.95 * k / 10.0
            lines.append(slab("line", x0 + 0.025, x1 - 0.025, y - 0.003, y + 0.003, lambda yy: top(yy) + 0.0165, 0.002))
        parts.append(paint(join(lines, "lines"), "Metal_Galvanized"))
    finish(name, parts, [slab("UCX_%s_00" % name, -1.03, 1.03, -1.0, 1.0, lambda y: top(y) + 0.02, 0.3)], smooth=30.0)


def roof_tarp(name):
    kit.reset()
    rng = random.Random(22)
    parts, poles = [], []
    corners = {(-1.5, -1.5): 2.05, (1.5, -1.5): 2.0, (1.5, 1.5): 2.35, (-1.5, 1.5): 2.4}
    for (x, y), h in corners.items():
        poles.append(cylinder("pole", 0.022, (x, y, 0.0), (x, y, h + 0.06), sides=8))
        # guy line to the roof
        gx, gy = x * 1.35, y * 1.35
        poles.append(cylinder("guy", 0.004, (x, y, h), (gx, gy, 0.02), sides=4))
        poles.append(box("peg", gx - 0.03, gx + 0.03, gy - 0.03, gy + 0.03, 0.0, 0.05))
    parts.append(paint(join(poles, name + "_poles"), "Metal_Frame"))
    n = 14
    verts, faces = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = i / float(n), j / float(n)
            x, y = -1.5 + 3.0 * u, -1.5 + 3.0 * v
            edge = (2.05 * (1 - u) + 2.0 * u) * (1 - v) + (2.4 * (1 - u) + 2.35 * u) * v
            # sag between the poles, deeper in the middle, and scalloped edges
            sag = 0.33 * math.sin(math.pi * u) * math.sin(math.pi * v) + 0.07 * (math.sin(math.pi * u) * (1 - abs(2 * v - 1)) + math.sin(math.pi * v) * (1 - abs(2 * u - 1)))
            verts.append((x, y, edge - sag + rng.uniform(-0.006, 0.006)))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    tarp = flat(name + "_tarp", "Canvas_Olive", verts, faces)
    parts.append(two_sided(tarp))
    finish(name, parts, smooth=60.0)


# =====================================================================================================================
# Interiors (against the wall y = 0, standing toward -y, on the floor z = 0)
# =====================================================================================================================

def camp_bed(name):
    kit.reset()
    parts, frame = [], []
    for y in (-0.03, -0.67):
        frame.append(cylinder("rail", 0.014, (-0.95, y, 0.4), (0.95, y, 0.4), sides=8))
    for x in (-0.8, 0.0, 0.8):
        # crossed legs
        frame.append(cylinder("leg", 0.012, (x, -0.03, 0.4), (x, -0.62, 0.0), sides=6))
        frame.append(cylinder("leg", 0.012, (x, -0.67, 0.4), (x, -0.08, 0.0), sides=6))
        frame.append(cylinder("tie", 0.008, (x, -0.08, 0.02), (x, -0.62, 0.02), sides=6))
    for x in (-0.95, 0.95):
        frame.append(cylinder("end", 0.012, (x, -0.03, 0.4), (x, -0.67, 0.4), sides=6))
    parts.append(paint(join(frame, name + "_frame"), "Metal_Galvanized"))
    # canvas deck, sagging a little between the rails
    n = 8
    verts, faces = [], []
    for j in range(n + 1):
        for i in range(2):
            y = -0.03 - 0.64 * j / n
            verts.append((-0.94 + 1.88 * i, y, 0.412 - 0.035 * math.sin(math.pi * j / n)))
    for j in range(n):
        faces.append((j * 2, j * 2 + 1, j * 2 + 3, j * 2 + 2))
    parts.append(two_sided(flat(name + "_deck", "Canvas_Olive", verts, faces)))
    roll = cylinder("roll", 0.11, (0.72, -0.1, 0.5), (0.72, -0.6, 0.5), sides=14)
    parts.append(paint(roll, "Fabric_Sand"))
    for y in (-0.22, -0.48):
        parts.append(paint(lathe_ring_y(0.72, y, 0.5, 0.113, 0.012), "Rubber_Black"))
    blanket = box("blanket", -0.75, -0.25, -0.58, -0.12, 0.385, 0.47)
    bevel(blanket, 0.02, 2, 60.0)
    parts.append(paint(blanket, "Canvas_Olive"))
    finish(name, parts, [collision(name, 0, -0.95, 0.95, -0.7, 0.0, 0.0, 0.45)], smooth=45.0)


def lathe_ring_y(x, y, z, radius, half):
    """A short band around an axis along y (a strap around a roll)"""
    return cylinder("strap", radius, (x, y - half, z), (x, y + half, z), sides=14)


def steel_desk(name):
    kit.reset()
    parts = []
    top = box("top", -0.7, 0.7, -0.7, 0.0, 0.73, 0.76)
    bevel(top, 0.006, 1, 50.0)
    parts.append(paint(top, "Laminate_Grey"))
    body = [box("pedestal", 0.22, 0.68, -0.66, -0.04, 0.08, 0.73), box("side", -0.68, -0.65, -0.66, -0.04, 0.0, 0.73), box("modesty", -0.65, 0.22, -0.08, -0.05, 0.3, 0.73)]
    for (x, y) in ((0.24, -0.64), (0.66, -0.64), (0.24, -0.06), (0.66, -0.06)):
        body.append(box("foot", x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0.0, 0.08))
    b = join(body, name + "_body")
    bevel(b, 0.004, 1, 50.0)
    parts.append(paint(b, "Metal_Olive"))
    fronts = []
    for (z0, z1, pull) in ((0.54, 0.71, 0.0), (0.36, 0.52, 0.0), (0.1, 0.34, 0.11)):
        fronts.append(box("front", 0.24, 0.66, -0.675 - pull, -0.66 - pull, z0, z1))
        fronts.append(box("handle", 0.38, 0.52, -0.69 - pull, -0.675 - pull, (z0 + z1) / 2 - 0.008, (z0 + z1) / 2 + 0.008))
        if pull:
            fronts.append(box("drawer", 0.25, 0.65, -0.66 - pull, -0.66, z0 + 0.01, z1 - 0.06))
    f = join(fronts, name + "_fronts")
    bevel(f, 0.003, 1, 50.0)
    parts.append(paint(f, "Metal_Sand"))
    # what lies on it: a stack of papers, a mug
    papers = box("papers", -0.45, -0.15, -0.5, -0.28, 0.76, 0.785)
    moved(papers, rotation=(0.0, 0.0, math.radians(8.0)))
    parts.append(paint(papers, "Paper_White"))
    mug = lathe("mug", [(0.035, 0.76), (0.04, 0.85), (0.033, 0.85), (0.03, 0.775)], sides=12)
    moved(mug, location=(0.05, -0.2, 0.0))
    parts.append(paint(mug, "Metal_White"))
    finish(name, parts, [collision(name, 0, -0.7, 0.7, -0.7, 0.0, 0.0, 0.76)], smooth=40.0)


def locker(name):
    kit.reset()
    parts = []
    shell = [box("back", -0.3, 0.3, -0.02, 0.0, 0.08, 1.8), box("top", -0.3, 0.3, -0.5, 0.0, 1.78, 1.8), box("bottom", -0.3, 0.3, -0.5, 0.0, 0.08, 0.1),
             box("left", -0.3, -0.285, -0.5, 0.0, 0.08, 1.8), box("right", 0.285, 0.3, -0.5, 0.0, 0.08, 1.8), box("middle", -0.008, 0.008, -0.5, 0.0, 0.08, 1.8),
             box("shelf", -0.29, 0.29, -0.48, -0.02, 1.45, 1.465)]
    for x in (-0.28, 0.24):
        for y in (-0.48, -0.06):
            shell.append(box("foot", x, x + 0.04, y, y + 0.04, 0.0, 0.08))
    s = join(shell, name + "_shell")
    parts.append(paint(s, "Metal_Olive"))

    def door(x0, x1, open_angle):
        pieces = [box("door", 0.0, x1 - x0, -0.012, 0.0, 0.0, 1.66)]
        for k in range(5):
            z = 1.36 + k * 0.045
            pieces.append(box("louvre", 0.05, x1 - x0 - 0.05, -0.018, -0.012, z, z + 0.018))
        pieces.append(box("handle", x1 - x0 - 0.06, x1 - x0 - 0.035, -0.035, -0.012, 0.8, 0.92))
        pieces.append(box("plate", 0.08, x1 - x0 - 0.08, -0.015, -0.012, 1.18, 1.24))
        d = join(pieces, "door")
        bevel(d, 0.002, 1, 50.0)
        moved(d, rotation=(0.0, 0.0, math.radians(-open_angle)))
        moved(d, location=(x0, -0.5, 0.11))
        return d

    parts.append(paint(door(-0.292, -0.01, 0.0), "Metal_Olive"))
    parts.append(paint(door(0.01, 0.292, 38.0), "Metal_Olive"))
    # in the open half: a jacket on its hook, a helmet on the shelf
    jacket = box("jacket", 0.05, 0.25, -0.3, -0.1, 0.55, 1.35)
    bevel(jacket, 0.03, 2, 60.0)
    parts.append(paint(jacket, "Canvas_Olive"))
    helmet = lathe("helmet", [(0.105, 1.465), (0.11, 1.52), (0.09, 1.58), (0.05, 1.615), (0.0, 1.625)], sides=14)
    moved(helmet, location=(0.15, -0.25, 0.0))
    parts.append(paint(helmet, "Metal_Olive"))
    finish(name, parts, [collision(name, 0, -0.3, 0.3, -0.5, 0.0, 0.0, 1.8)], smooth=40.0)


def shelving(name):
    kit.reset()
    rng = random.Random(5)
    parts, steel = [], []
    for x in (-0.6, 0.57):
        for y in (-0.45, -0.03):
            steel.append(box("upright", x, x + 0.03, y, y + 0.03, 0.0, 1.9))
    levels = [0.12, 0.55, 0.98, 1.41, 1.84]
    for z in levels:
        steel.append(box("shelf", -0.6, 0.6, -0.45, 0.0, z, z + 0.025))
    for (z0, z1) in ((0.2, 0.9), (1.0, 1.75)):
        steel.append(cylinder("brace", 0.006, (-0.58, -0.005, z0), (0.58, -0.005, z1), sides=4))
        steel.append(cylinder("brace", 0.006, (0.58, -0.005, z0), (-0.58, -0.005, z1), sides=4))
    parts.append(paint(join(steel, name + "_steel"), "Metal_Galvanized"))
    # what the shelves carry: cartons, steel cans, a crate, each a little askew
    for li, z in enumerate(levels[:-1]):
        x = -0.55
        while x < 0.42:
            w = rng.uniform(0.2, 0.38)
            if x + w > 0.56:
                break
            h, d = rng.uniform(0.16, 0.34), rng.uniform(0.26, 0.38)
            kind = rng.choice(("Cardboard", "Cardboard", "Metal_Olive", "Wood_Plank", "Metal_Sand"))
            item = box("item", -w / 2, w / 2, -d / 2, d / 2, 0.0, h)
            bevel(item, 0.006, 1, 50.0)
            moved(item, rotation=(0.0, 0.0, math.radians(rng.uniform(-7.0, 7.0))))
            moved(item, location=(x + w / 2, -0.23, z + 0.025))
            parts.append(paint(item, kind))
            if kind == "Cardboard":
                tape = box("tape", -w / 2 - 0.001, w / 2 + 0.001, -0.025, 0.025, h - 0.002, h + 0.001)
                moved(tape, location=(x + w / 2, -0.23, z + 0.025))
                parts.append(paint(tape, "Fabric_Sand"))
            x += w + rng.uniform(0.02, 0.12)
            if rng.random() < 0.25:
                x += 0.2
    finish(name, parts, [collision(name, 0, -0.6, 0.6, -0.45, 0.0, 0.0, 1.9)], smooth=40.0)


def folding_table(name):
    kit.reset()
    parts = []
    top = box("top", -0.9, 0.9, -0.75, 0.0, 0.7, 0.74)
    bevel(top, 0.012, 2, 50.0)
    parts.append(paint(top, "Laminate_Grey"))
    legs = []
    for x in (-0.72, 0.72):
        legs.append(tube("leg", [(x, -0.08, 0.7), (x, -0.08, 0.02), (x, -0.67, 0.02), (x, -0.67, 0.7)], 0.014, sides=6))
        legs.append(cylinder("stay", 0.008, (x, -0.375, 0.69), (x * 0.45, -0.375, 0.3), sides=5))
        legs.append(cylinder("bar", 0.01, (x, -0.08, 0.3), (x, -0.67, 0.3), sides=5))
    parts.append(paint(join(legs, name + "_legs"), "Metal_Frame"))
    finish(name, parts, [collision(name, 0, -0.9, 0.9, -0.75, 0.0, 0.0, 0.74)], smooth=45.0)


def folding_chair(name):
    kit.reset()
    parts, frame = [], []
    for x in (-0.2, 0.2):
        frame.append(cylinder("front", 0.011, (x, -0.46, 0.0), (x, -0.06, 0.86), sides=6))
        frame.append(cylinder("rear", 0.011, (x, -0.04, 0.0), (x, -0.42, 0.45), sides=6))
    frame.append(cylinder("bar", 0.009, (-0.2, -0.46, 0.02), (0.2, -0.46, 0.02), sides=5))
    frame.append(cylinder("bar", 0.009, (-0.2, -0.04, 0.02), (0.2, -0.04, 0.02), sides=5))
    parts.append(paint(join(frame, name + "_frame"), "Metal_Frame"))
    seat = box("seat", -0.21, 0.21, -0.45, -0.08, 0.44, 0.465)
    bevel(seat, 0.01, 2, 50.0)
    parts.append(paint(seat, "Metal_Sand"))
    back = box("back", -0.21, 0.21, -0.015, 0.0, 0.0, 0.2)
    bevel(back, 0.006, 1, 50.0)
    moved(back, rotation=(math.radians(-12.0), 0.0, 0.0))
    moved(back, location=(0.0, -0.1, 0.64))
    parts.append(paint(back, "Metal_Sand"))
    finish(name, parts, [collision(name, 0, -0.22, 0.22, -0.46, -0.04, 0.0, 0.46)], smooth=45.0)


def footlocker(name):
    kit.reset()
    parts = []
    body = box("body", -0.4, 0.4, -0.4, 0.0, 0.0, 0.26)
    bevel(body, 0.008, 1, 50.0)
    parts.append(paint(body, "Metal_Olive"))
    lid = box("lid", -0.405, 0.405, -0.405, 0.005, 0.26, 0.35)
    bevel(lid, 0.012, 2, 50.0)
    parts.append(paint(lid, "Metal_Olive"))
    metal = []
    for x in (-0.25, 0.25):
        metal.append(box("latch", x - 0.025, x + 0.025, -0.412, -0.4, 0.2, 0.3))
    for x in (-0.408, 0.4):
        metal.append(box("handle", x, x + 0.008, -0.28, -0.12, 0.15, 0.19))
    for x in (-0.4, 0.37):
        for y in (-0.4, -0.03):
            metal.append(box("corner", x - 0.003, x + 0.033, y - 0.003, y + 0.033, -0.001, 0.03))
    parts.append(paint(join(metal, name + "_metal"), "Metal_Galvanized"))
    finish(name, parts, [collision(name, 0, -0.4, 0.4, -0.4, 0.0, 0.0, 0.35)], smooth=40.0)


def map_board(name):
    kit.reset()
    rng = random.Random(11)
    parts = []
    y = -0.02
    board = box("board", -0.85, 0.85, y, 0.0, 1.0, 2.15)
    bevel(board, 0.004, 1, 50.0)
    parts.append(paint(board, "Wood_Plank"))
    rails = [box("rail", -0.87, 0.87, y - 0.006, 0.0, 0.985, 1.005), box("rail", -0.87, 0.87, y - 0.006, 0.0, 2.145, 2.165),
             box("rail", -0.87, -0.85, y - 0.006, 0.0, 1.0, 2.15), box("rail", 0.85, 0.87, y - 0.006, 0.0, 1.0, 2.15)]
    parts.append(paint(join(rails, "rails"), "Metal_Galvanized"))

    def sheet(material, x0, x1, z0, z1, lift, turn=0.0):
        """A sheet lying on the board, its face lift off it, turned around its middle (a closed, very thin box)"""
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        ob = box("sheet", x0 - cx, x1 - cx, -lift, -lift + 0.0006, z0 - cz, z1 - cz)
        moved(ob, rotation=(0.0, turn, 0.0))
        moved(ob, location=(cx, y, cz))
        return paint(ob, material)

    # the map, its grid, the contour of the quarry, two routes, the photographs around it
    parts.append(sheet("Paper_White", -0.78, 0.32, 1.08, 2.07, 0.002))
    ink = []
    for k in range(1, 8):
        x = -0.78 + 1.1 * k / 8.0
        ink.append(sheet("Mortar_Dark", x - 0.0012, x + 0.0012, 1.08, 2.07, 0.003))
    for k in range(1, 7):
        z = 1.08 + 0.99 * k / 7.0
        ink.append(sheet("Mortar_Dark", -0.78, 0.32, z - 0.0012, z + 0.0012, 0.003))
    for ring in range(4):
        cx, cz, r = -0.3 + ring * 0.03, 1.55 + ring * 0.02, 0.36 - ring * 0.075
        points = []
        for k in range(25):
            a = 2.0 * math.pi * k / 24
            rr = r * (1.0 + 0.14 * math.sin(3 * a + ring) + 0.08 * math.sin(5 * a))
            points.append((cx + math.cos(a) * rr * 1.25, y - 0.0035, cz + math.sin(a) * rr))
        ink.append(tube("contour", points, 0.0016, sides=3))
    parts.append(paint(join(ink, "ink"), "Mortar_Dark"))
    red = [tube("route", [(-0.7, y - 0.004, 1.2), (-0.5, y - 0.004, 1.42), (-0.28, y - 0.004, 1.5), (-0.05, y - 0.004, 1.78), (0.2, y - 0.004, 1.92)], 0.004, sides=4)]
    blue = [tube("route", [(-0.66, y - 0.004, 1.95), (-0.42, y - 0.004, 1.74), (-0.3, y - 0.004, 1.52), (0.02, y - 0.004, 1.3), (0.24, y - 0.004, 1.22)], 0.004, sides=4)]
    for (x, z, group) in ((-0.5, 1.42, red), (-0.05, 1.78, red), (0.2, 1.92, red), (-0.42, 1.74, blue), (0.02, 1.3, blue), (-0.3, 1.52, red)):
        group.append(cylinder("pin", 0.009, (x, y - 0.003, z), (x, y - 0.022, z), sides=8))
    parts.append(paint(join(red, "red"), "Paint_Red"))
    parts.append(paint(join(blue, "blue"), "Paint_Blue"))
    for k in range(5):
        x0, z0 = 0.4 + (k % 2) * 0.21, 1.1 + (k // 2) * 0.33
        w, h = rng.uniform(0.15, 0.19), rng.uniform(0.11, 0.14)
        turn = math.radians(rng.uniform(-6.0, 6.0))
        parts.append(sheet("Paper_White", x0 - 0.008, x0 + w + 0.008, z0 - 0.008, z0 + h + 0.03, 0.002 + k * 0.0003, turn))
        parts.append(sheet("Laminate_Grey", x0, x0 + w, z0 + 0.02, z0 + h + 0.02, 0.003 + k * 0.0003, turn))
    finish(name, parts, smooth=30.0)


def whiteboard(name):
    kit.reset()
    rng = random.Random(3)
    parts = []
    y = -0.02
    board = box("board", -0.75, 0.75, y, 0.0, 1.05, 2.05)
    parts.append(paint(board, "Metal_White"))
    rails = [box("rail", -0.77, 0.77, y - 0.008, 0.0, 1.03, 1.05), box("rail", -0.77, 0.77, y - 0.008, 0.0, 2.05, 2.07), box("rail", -0.77, -0.75, y - 0.008, 0.0, 1.05, 2.05),
             box("rail", 0.75, 0.77, y - 0.008, 0.0, 1.05, 2.05), box("tray", -0.5, 0.5, y - 0.07, y, 1.015, 1.03)]
    parts.append(paint(join(rails, "rails"), "Metal_Galvanized"))
    # notes: lines of handwriting as short strokes, a box with arrows, in two colors
    dark, red = [], []
    for row in range(7):
        z = 1.92 - row * 0.085
        x = -0.68
        while x < (0.1 if row < 5 else -0.2):
            w = rng.uniform(0.03, 0.12)
            dark.append(box("stroke", x, x + w, y - 0.0015, y, z, z + 0.012))
            x += w + rng.uniform(0.015, 0.04)
    for (x0, x1, z0, z1) in ((0.2, 0.66, 1.9, 1.908), (0.2, 0.66, 1.5, 1.508), (0.2, 0.208, 1.5, 1.908), (0.652, 0.66, 1.5, 1.908)):
        red.append(box("frame", x0, x1, y - 0.0015, y, z0, z1))
    red.append(cylinder("arrow", 0.004, (0.1, y - 0.002, 1.3), (0.4, y - 0.002, 1.5), sides=4))
    red.append(cylinder("arrow", 0.004, (0.4, y - 0.002, 1.5), (0.33, y - 0.002, 1.49), sides=4))
    red.append(cylinder("arrow", 0.004, (0.4, y - 0.002, 1.5), (0.38, y - 0.002, 1.43), sides=4))
    parts.append(paint(join(dark, "dark"), "Paint_Blue"))
    parts.append(paint(join(red, "red"), "Paint_Red"))
    for (x, material) in ((-0.3, "Paint_Red"), (-0.18, "Paint_Blue"), (0.1, "Plastic_Black")):
        parts.append(paint(cylinder("pen", 0.008, (x, y - 0.035, 1.038), (x + 0.11, y - 0.035, 1.038), sides=6), material))
    finish(name, parts, smooth=30.0)


def screen(parts, x, y, z, w, h, tilt, turn, rng):
    """A lit screen facing -y before its turn: the glow, and what it shows as darker and brighter blocks"""
    def place(ob):
        moved(ob, rotation=(tilt, 0.0, 0.0))
        moved(ob, rotation=(0.0, 0.0, turn))
        moved(ob, location=(x, y, z))
        return ob

    parts.append(place(flat("glow", "Screen_Glow", [(-w / 2, 0.0, 0.0), (w / 2, 0.0, 0.0), (w / 2, 0.0, h), (-w / 2, 0.0, h)], [(0, 1, 2, 3)])))
    shapes = []
    shapes.append(box("bar", -w / 2, w / 2, -0.0008, 0.0, h * 0.9, h))
    for k in range(4):
        z0 = h * (0.12 + 0.19 * k)
        shapes.append(box("line", -w * 0.44, -w * 0.44 + w * rng.uniform(0.2, 0.4), -0.0008, 0.0, z0, z0 + h * 0.05))
    shapes.append(box("pane", w * 0.05, w * 0.45, -0.0008, 0.0, h * 0.12, h * 0.8))
    parts.append(place(paint(join(shapes, "shapes"), "Plastic_Black")))


def radio_set(name):
    kit.reset()
    rng = random.Random(8)
    parts = []
    radio = box("radio", -0.55, -0.13, -0.32, -0.04, 0.0, 0.17)
    bevel(radio, 0.006, 1, 50.0)
    parts.append(paint(radio, "Metal_Olive"))
    black = [box("panel", -0.53, -0.15, -0.325, -0.32, 0.02, 0.15)]
    for k in range(4):
        x = -0.48 + k * 0.085
        black.append(cylinder("knob", 0.016, (x, -0.325, 0.11), (x, -0.345, 0.11), sides=10))
        black.append(cylinder("plug", 0.009, (x, -0.325, 0.05), (x, -0.337, 0.05), sides=8))
    handset = box("handset", -0.1, -0.05, -0.3, -0.1, 0.0, 0.035)
    bevel(handset, 0.01, 2, 60.0)
    black.append(handset)
    cord = []
    for k in range(40):
        t = k / 39.0
        a = t * math.pi * 14
        cord.append((-0.13 + 0.05 * t + 0.012 * math.cos(a), -0.3 + 0.1 * math.sin(t * math.pi) * 0.3 + 0.012 * math.sin(a) * 0.0, 0.05 - 0.03 * t + 0.012 * math.sin(a)))
    black.append(tube("cord", cord, 0.003, sides=4))
    black.append(cylinder("whip", 0.004, (-0.52, -0.08, 0.17), (-0.5, -0.06, 1.25), sides=5))
    parts.append(paint(join(black, name + "_black"), "Plastic_Black"))
    # laptop, open
    base = box("base", 0.1, 0.46, -0.34, -0.1, 0.0, 0.02)
    bevel(base, 0.004, 1, 50.0)
    parts.append(paint(base, "Plastic_Black"))
    keys = box("keys", 0.12, 0.44, -0.31, -0.16, 0.02, 0.0225)
    parts.append(paint(keys, "Laminate_Grey"))
    lid = box("lid", -0.18, 0.18, 0.0, 0.012, 0.0, 0.25)
    moved(lid, rotation=(math.radians(-14.0), 0.0, 0.0))
    moved(lid, location=(0.28, -0.1, 0.02))
    parts.append(paint(lid, "Plastic_Black"))
    screen(parts, 0.28, -0.1015, 0.035, 0.33, 0.21, math.radians(-14.0), 0.0, rng)
    finish(name, parts, smooth=45.0)


def monitors(name):
    kit.reset()
    rng = random.Random(9)
    parts, black = [], []
    for (x, turn) in ((-0.3, math.radians(-10.0)), (0.3, math.radians(10.0))):
        stand = box("stand", -0.11, 0.11, -0.09, 0.09, 0.0, 0.012)
        neck = box("neck", -0.02, 0.02, -0.005, 0.02, 0.0, 0.2)
        body = box("body", -0.27, 0.27, 0.0, 0.03, 0.12, 0.46)
        bevel(body, 0.006, 1, 50.0)
        group = join([stand, neck, body], "monitor")
        moved(group, rotation=(0.0, 0.0, turn))
        moved(group, location=(x, -0.14, 0.0))
        black.append(group)
        screen(parts, x + math.sin(turn) * 0.0005, -0.14 - 0.0006, 0.14, 0.5, 0.3, 0.0, turn, rng)
    keyboard = box("keyboard", -0.22, 0.22, -0.48, -0.33, 0.0, 0.018)
    bevel(keyboard, 0.004, 1, 50.0)
    black.append(keyboard)
    parts.append(paint(join(black, name + "_black"), "Plastic_Black"))
    finish(name, parts, smooth=45.0)


def cable_run(name):
    kit.reset()
    rng = random.Random(4)
    parts, cables = [], []
    for k in range(3):
        points = []
        phase = rng.uniform(0.0, 6.0)
        for i in range(31):
            t = i / 30.0
            points.append((-1.5 + 3.0 * t, -0.2 - 0.07 * k + 0.07 * math.sin(t * 7.0 + phase) + 0.03 * math.sin(t * 19.0 + k), 0.012 + 0.004 * k))
        cables.append(tube("cable", points, 0.011 - 0.002 * k, sides=5))
    parts.append(paint(join(cables, name + "_cables"), "Rubber_Black"))
    junction = box("junction", 1.35, 1.6, -0.36, -0.14, 0.0, 0.07)
    bevel(junction, 0.008, 1, 50.0)
    parts.append(paint(junction, "Metal_Sand"))
    finish(name, parts, smooth=50.0)


def extinguisher(name):
    kit.reset()
    parts = []
    body = lathe("body", [(0.0, 0.3), (0.06, 0.3), (0.068, 0.315), (0.068, 0.72), (0.05, 0.77), (0.025, 0.79), (0.025, 0.82), (0.0, 0.82)], sides=14)
    moved(body, location=(0.0, -0.085, 0.0))
    parts.append(paint(body, "Paint_Red"))
    black = [box("valve", -0.02, 0.02, -0.105, -0.065, 0.82, 0.86), box("lever", -0.012, 0.012, -0.2, -0.07, 0.86, 0.875),
             tube("hose", [(0.02, -0.085, 0.84), (0.07, -0.085, 0.8), (0.085, -0.085, 0.6), (0.08, -0.085, 0.45)], 0.01, sides=6)]
    parts.append(paint(join(black, name + "_black"), "Plastic_Black"))
    bracket = [box("plate", -0.05, 0.05, -0.012, 0.0, 0.4, 0.75), box("strap", -0.075, 0.075, -0.16, -0.012, 0.56, 0.585)]
    parts.append(paint(join(bracket, name + "_bracket"), "Metal_Galvanized"))
    finish(name, parts, smooth=50.0)


PIECES = {"SM_R4_PlasterBreak_A": lambda n: plaster_break(n, 0.85, 0.65, 1, False), "SM_R4_PlasterBreak_B": lambda n: plaster_break(n, 0.55, 1.2, 2, True),
          "SM_R4_PlasterBreak_C": lambda n: plaster_break(n, 1.3, 0.55, 3, True),
          "SM_R4_Impacts_A": lambda n: impacts(n, 4), "SM_R4_Impacts_B": lambda n: impacts(n, 5), "SM_R4_Crack_A": lambda n: crack(n, 6), "SM_R4_Crack_B": lambda n: crack(n, 7),
          "SM_R4_RoofHatch": roof_hatch, "SM_R4_RoofVent": roof_vent, "SM_R4_SolarPanels": solar_panels, "SM_R4_RoofTarp": roof_tarp,
          "SM_R4_CampBed": camp_bed, "SM_R4_SteelDesk": steel_desk, "SM_R4_Locker": locker, "SM_R4_Shelving": shelving, "SM_R4_FoldingTable": folding_table,
          "SM_R4_FoldingChair": folding_chair, "SM_R4_Footlocker": footlocker, "SM_R4_MapBoard": map_board, "SM_R4_Whiteboard": whiteboard, "SM_R4_RadioSet": radio_set,
          "SM_R4_Monitors": monitors, "SM_R4_CableRun": cable_run, "SM_R4_Extinguisher": extinguisher}
for _w in (100, 160, 220):
    PIECES["SM_R4_BlockedWindow_%d" % _w] = (lambda n, w=_w: blocked_window(n, w / 100.0))
for _l in (600, 900, 1200):
    PIECES["SM_R4_RoofShed_%d" % _l] = (lambda n, l=_l: roof_shed(n, l / 100.0))
for _w in range(80, 241, 20):
    PIECES["SM_R4_Panes_%d" % _w] = (lambda n, w=_w: panes(n, w / 100.0, False))
    PIECES["SM_R4_PanesBroken_%d" % _w] = (lambda n, w=_w: panes(n, w / 100.0, True))


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        print("usage: blender -b -P blender_lot22_kit.py -- <output folder> [name ...]")
        return
    kit.OUT = args[0]
    os.makedirs(kit.OUT, exist_ok=True)
    for name in (args[1:] or list(PIECES)):
        PIECES[name](name)
        print("built", name)


if __name__ == "__main__":
    main()
