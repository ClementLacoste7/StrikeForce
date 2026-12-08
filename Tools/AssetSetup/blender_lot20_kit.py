# Strike Force - Lot 20: additions to the procedural kit of Quarry Outpost R4, modelled in Blender (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot20_kit.py -- <output folder> [name ...]
#
# Without names every piece is built. The helpers come from blender_lot19_kit.py (same folder). Units: meters. Each part
# of a piece carries a Blender material named after the R4 material instance it takes in Unreal (MI_R4_<name>, see
# import_lot20_assets.py): the importer assigns the instances by slot name.
#
# Cover pieces (measured in game: a crouched player is 120 cm tall, a standing player's eye is at 160 cm; a cover that
# hides the first and lets the second shoot over it must be 125 to 145 cm high once sunk in the ground):
#   SM_R4_SandbagsWall        sandbag wall 2 m long, 1.37 m high (10 rows)
#   SM_R4_SandbagsWallCorner  the same in L (1.4 + 1.4 m)
#   SM_R4_BarrierTall         tall concrete barrier (54 in median barrier): 3 m long, 1.37 m high
#   SM_R4_Hesco / Hesco3      earth filled wire and fabric bastion, 1.06 x 1.06 x 1.37 m; a row of three
#   SM_R4_Generator           diesel generator on a skid, 2.1 x 0.95 x 1.4 m
#   SM_R4_AmmoCrate           ammunition crate, 0.82 x 0.42 x 0.32 m (stacked by the map builder)
#   SM_R4_CableReel           wooden cable drum, 1.25 m across, 0.72 m wide, standing on its flanges
# Facades and roofs (no collision: out of reach or flat against a wall):
#   SM_R4_Shutter             steel shutter leaf 0.8 x 1.14 m, pivot on its hinge edge (the builder opens it)
#   SM_R4_Awning              corrugated sheet canopy over a door, 2 x 0.95 m, on two brackets
#   SM_R4_ACUnit              outdoor air conditioning unit on wall brackets, 0.85 x 0.32 x 0.6 m
#   SM_R4_WaterTank           ribbed roof water tank on a steel stand, 2 m high
#   SM_R4_AntennaMast         lattice radio mast, 6.5 m, two dipoles and a whip
#   SM_R4_SatDish             1.2 m dish on a short pole
#   SM_R4_RoofUnit            roof ventilation unit, 1.6 x 1 x 0.8 m, with its duct elbow
# Site:
#   SM_R4_LampPost            7 m steel pole with two floodlights
#   SM_R4_FencePanel          chain-link panel 3 x 2.4 m between two posts, three barbed strands on angled arms
#   SM_R4_WallTopWire         concertina coil on brackets, 3 m, laid on top of two T-walls
#   SM_R4_Concertina          concertina coil on the ground, 3 m long, 0.9 m across
#   SM_R4_CamoNet             camouflage net 5 x 5 m on five poles (2.6 to 3.3 m)

import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import blender_lot19_kit as kit  # noqa: E402
import bpy  # noqa: E402

box, prism, bevel, shade, join, mesh_object = kit.box, kit.prism, kit.bevel, kit.shade, kit.join, kit.mesh_object
PREVIEW = os.environ.get("SF_KIT_PREVIEW", "")   # folder: a picture of each piece as it is exported (review of the shapes)
COLORS = {"Geotextile": (0.55, 0.5, 0.42), "Metal_Galvanized": (0.6, 0.62, 0.64), "Ground_MudGravel": (0.36, 0.27, 0.18), "Metal_Frame": (0.1, 0.1, 0.1),
          "Metal_Olive": (0.2, 0.24, 0.13), "Metal_Sand": (0.6, 0.5, 0.35), "Steel_Rusted": (0.35, 0.18, 0.1), "Wood_Plank": (0.45, 0.3, 0.16),
          "Rubber_Black": (0.03, 0.03, 0.03), "Metal_Corrugated": (0.5, 0.46, 0.42), "Metal_White": (0.8, 0.8, 0.76), "Plastic_Black": (0.05, 0.05, 0.06),
          "Beacon_Red": (0.9, 0.1, 0.05), "Lamp_Glass": (1.0, 0.9, 0.6), "ChainLink": (0.5, 0.55, 0.6), "CamoNet": (0.25, 0.28, 0.14)}


def export(name, objects):
    kit.export(name, objects)
    if not PREVIEW:
        return
    os.makedirs(PREVIEW, exist_ok=True)
    visible = [o for o in objects if not o.name.startswith("UCX_")]
    for o in objects:
        o.hide_render = o.name.startswith("UCX_")
    for m in bpy.data.materials:
        m.diffuse_color = COLORS.get(m.name, (0.6, 0.6, 0.6)) + (1.0,)
    lo = [min((o.matrix_world @ v.co)[i] for o in visible for v in o.data.vertices) for i in range(3)]
    hi = [max((o.matrix_world @ v.co)[i] for o in visible for v in o.data.vertices) for i in range(3)]
    center = [(lo[i] + hi[i]) * 0.5 for i in range(3)]
    radius = max(hi[i] - lo[i] for i in range(3)) * 0.75 + 0.2
    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    direction = (0.62, -0.68, 0.38)
    dist = radius / math.tan(math.radians(20.0)) * 0.72
    cam.location = (center[0] + direction[0] * dist, center[1] + direction[1] * dist, center[2] + direction[2] * dist)
    import mathutils
    look = mathutils.Vector(center) - cam.location
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.show_shadows = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    scene.render.film_transparent = False
    scene.render.filepath = os.path.join(PREVIEW, name + ".png")
    bpy.ops.render.render(write_still=True)


def material(name):
    m = bpy.data.materials.get(name)
    return m if m else bpy.data.materials.new(name)


def paint(ob, name, normals=True):
    ob.data.materials.clear()
    ob.data.materials.append(material(name))
    if normals:
        fix_normals(ob)
    return ob


def cylinder(name, radius, p0, p1, sides=12, radius1=None, cap=True):
    """Prism of n sides from p0 to p1 (any direction), radius at p0, radius1 at p1"""
    radius1 = radius if radius1 is None else radius1
    ax = [p1[i] - p0[i] for i in range(3)]
    length = math.sqrt(sum(c * c for c in ax))
    ax = [c / length for c in ax]
    ref = (0.0, 0.0, 1.0) if abs(ax[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = [ax[1] * ref[2] - ax[2] * ref[1], ax[2] * ref[0] - ax[0] * ref[2], ax[0] * ref[1] - ax[1] * ref[0]]
    lu = math.sqrt(sum(c * c for c in u))
    u = [c / lu for c in u]
    v = [ax[1] * u[2] - ax[2] * u[1], ax[2] * u[0] - ax[0] * u[2], ax[0] * u[1] - ax[1] * u[0]]
    verts, faces = [], []
    for (p, r) in ((p0, radius), (p1, radius1)):
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            verts.append(tuple(p[i] + (u[i] * math.cos(a) + v[i] * math.sin(a)) * r for i in range(3)))
    for k in range(sides):
        j = (k + 1) % sides
        faces.append((k, j, sides + j, sides + k))
    if cap:
        faces.append(tuple(reversed(range(sides))))
        faces.append(tuple(range(sides, 2 * sides)))
    return mesh_object(name, verts, faces)


def lathe(name, profile, sides=24, cap=True):
    """Surface of revolution around Z of a profile [(radius, z)] from bottom to top (open ends are capped when r > 0,
    unless cap is False: a ring, given as a closed profile)"""
    verts, faces = [], []
    n = len(profile)
    for (r, z) in profile:
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(n - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
    if cap and profile[0][0] > 1e-4:
        faces.append(tuple(reversed(range(sides))))
    if cap and profile[-1][0] > 1e-4:
        faces.append(tuple(range((n - 1) * sides, n * sides)))
    return mesh_object(name, verts, faces)


def ring(name, r0, r1, z0, z1, sides=24):
    """Flat ring between two radii and two heights"""
    return lathe(name, [(r0, z0), (r1, z0), (r1, z1), (r0, z1), (r0, z0)], sides, cap=False)


def fix_normals(ob):
    """Faces turned outward (the helpers above don't care about winding)"""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.select_set(False)
    return ob


def tube(name, points, radius, sides=4):
    """Thin tube along a list of points (wires, coils)"""
    verts, faces = [], []
    n = len(points)
    for i, p in enumerate(points):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, n - 1)]
        d = [b[k] - a[k] for k in range(3)]
        ld = math.sqrt(sum(c * c for c in d)) or 1.0
        d = [c / ld for c in d]
        ref = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)
        u = [d[1] * ref[2] - d[2] * ref[1], d[2] * ref[0] - d[0] * ref[2], d[0] * ref[1] - d[1] * ref[0]]
        lu = math.sqrt(sum(c * c for c in u)) or 1.0
        u = [c / lu for c in u]
        v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
        for k in range(sides):
            ang = 2.0 * math.pi * k / sides
            verts.append(tuple(p[c] + (u[c] * math.cos(ang) + v[c] * math.sin(ang)) * radius for c in range(3)))
    for i in range(n - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
    return mesh_object(name, verts, faces)


def finish(name, parts, collisions=(), smooth=35.0, uv=1.0):
    """Joins the painted parts (material slots kept), shades, projects box UVs, exports with the collision pieces"""
    ob = join(list(parts), name)
    shade(ob, smooth)
    kit.uv_box(ob, uv)
    export(name, [ob] + list(collisions))


# =====================================================================================================================
# Covers
# =====================================================================================================================

def barrier_tall(name):
    kit.reset()
    L = 3.0
    prof = [(-0.34, 0.0), (0.34, 0.0), (0.34, 0.075), (0.19, 0.33), (0.10, 1.37), (-0.10, 1.37), (-0.19, 0.33), (-0.34, 0.075)]
    body = prism(name, prof, -L / 2 + 0.01, L / 2 - 0.01)
    bevel(body, 0.015, 2, 30.0)
    loops = [box(name + "_loop", x - 0.06, x + 0.06, -0.015, 0.015, 1.36, 1.43) for x in (-0.9, 0.9)]
    ob = join([body] + loops, name)
    shade(ob)
    kit.uv_box(ob, 1.0)
    col = prism("UCX_%s_00" % name, [(-0.34, 0.0), (0.34, 0.0), (0.34, 0.075), (0.10, 1.37), (-0.10, 1.37), (-0.34, 0.075)], -L / 2, L / 2)
    export(name, [ob, col])


def hesco_cell(x0, rng):
    """One bastion cell from x0 to x0 + 1.06: bulging fabric, welded wire panels, earth fill"""
    w, h = 1.06, 1.37
    parts = []
    # fabric liner: a box bulging between the wires (subdivided faces pushed outward in their middle)
    seg = 6
    verts, faces = [], []
    ring = []
    for (ax, ay, bx, by) in ((0, 0, 1, 0), (1, 0, 1, 1), (1, 1, 0, 1), (0, 1, 0, 0)):
        for k in range(seg):
            t = k / seg
            ring.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    rows = 8
    for r in range(rows + 1):
        z = h * r / rows
        for (u, v) in ring:
            bulge = 0.035 * math.sin(math.pi * r / rows) * (1.0 + 0.5 * rng.uniform(-1, 1))
            # outward normal of the face the point belongs to (corners stay in place)
            cx, cy = u - 0.5, v - 0.5
            edge = max(abs(cx), abs(cy))
            along = min(abs(cx), abs(cy)) / 0.5
            push = bulge * (1.0 - along ** 2)
            nx, ny = (math.copysign(1.0, cx), 0.0) if abs(cx) >= abs(cy) else (0.0, math.copysign(1.0, cy))
            verts.append((x0 + u * w + nx * push, -w / 2 + v * w + ny * push, z))
    n = len(ring)
    for r in range(rows):
        for k in range(n):
            j = (k + 1) % n
            faces.append((r * n + k, r * n + j, (r + 1) * n + j, (r + 1) * n + k))
    parts.append(paint(mesh_object("fabric", verts, faces), "Geotextile"))
    # welded wire panels: verticals and horizontals 15 cm apart, just proud of the fabric
    wire = 0.006
    wires = []
    for side in range(4):
        for k in range(8):
            t = k / 7.0
            if side == 0:
                p0, p1 = (x0 + t * w, -w / 2 - 0.012, 0.0), (x0 + t * w, -w / 2 - 0.012, h + 0.03)
            elif side == 1:
                p0, p1 = (x0 + w + 0.012, -w / 2 + t * w, 0.0), (x0 + w + 0.012, -w / 2 + t * w, h + 0.03)
            elif side == 2:
                p0, p1 = (x0 + t * w, w / 2 + 0.012, 0.0), (x0 + t * w, w / 2 + 0.012, h + 0.03)
            else:
                p0, p1 = (x0 - 0.012, -w / 2 + t * w, 0.0), (x0 - 0.012, -w / 2 + t * w, h + 0.03)
            wires.append(cylinder("wire", wire, p0, p1, 4, cap=False))
        for k in range(10):
            z = 0.02 + (h + 0.0) * k / 9.0
            if side == 0:
                p0, p1 = (x0 - 0.012, -w / 2 - 0.012, z), (x0 + w + 0.012, -w / 2 - 0.012, z)
            elif side == 1:
                p0, p1 = (x0 + w + 0.012, -w / 2 - 0.012, z), (x0 + w + 0.012, w / 2 + 0.012, z)
            elif side == 2:
                p0, p1 = (x0 - 0.012, w / 2 + 0.012, z), (x0 + w + 0.012, w / 2 + 0.012, z)
            else:
                p0, p1 = (x0 - 0.012, -w / 2 - 0.012, z), (x0 - 0.012, w / 2 + 0.012, z)
            wires.append(cylinder("wire", wire, p0, p1, 4, cap=False))
    parts.append(paint(join(wires, "wires"), "Metal_Galvanized"))
    # earth fill: a low mound above the rim
    seg = 10
    verts, faces = [], []
    for j in range(seg + 1):
        for i in range(seg + 1):
            u, v = i / seg, j / seg
            edge = min(u, 1 - u, v, 1 - v)
            z = h - 0.05 + 0.10 * min(1.0, edge * 5.0) + rng.uniform(-0.018, 0.018)
            verts.append((x0 + 0.02 + u * (w - 0.04), -w / 2 + 0.02 + v * (w - 0.04), z))
    for j in range(seg):
        for i in range(seg):
            a = j * (seg + 1) + i
            faces.append((a, a + 1, a + seg + 2, a + seg + 1))
    parts.append(paint(mesh_object("fill", verts, faces), "Ground_MudGravel"))
    return parts


def hesco(name, cells):
    kit.reset()
    rng = random.Random(137 + cells)
    parts = []
    for c in range(cells):
        parts += hesco_cell(-cells * 1.06 / 2 + c * 1.06, rng)
    col = box("UCX_%s_00" % name, -cells * 0.53, cells * 0.53, -0.53, 0.53, 0.0, 1.40)
    finish(name, parts, [col], 50.0, 0.8)


def generator(name):
    kit.reset()
    parts = []
    skid = [box("skid", -1.05, 1.05, y - 0.06, y + 0.06, 0.0, 0.12) for y in (-0.36, 0.36)] + [box("cross", x - 0.05, x + 0.05, -0.42, 0.42, 0.03, 0.10) for x in (-0.8, 0.0, 0.8)]
    parts.append(paint(join(skid, "skid"), "Metal_Frame"))
    tank = box("tank", -1.0, 1.0, -0.44, 0.44, 0.12, 0.34)
    bevel(tank, 0.02, 2)
    parts.append(paint(tank, "Metal_Frame"))
    body = box("body", -0.98, 0.98, -0.45, 0.45, 0.34, 1.36)
    bevel(body, 0.035, 3)
    parts.append(paint(body, "Metal_Olive"))
    # louvers on both long sides and one end, door seams, control panel recess, exhaust, lifting eye
    extra = []
    for sy in (-1.0, 1.0):
        for k in range(9):
            z = 0.52 + k * 0.075
            extra.append(box("louver", 0.15, 0.85, sy * 0.455 - 0.012, sy * 0.455 + 0.012, z, z + 0.035))
        extra.append(box("door", -0.86, -0.02, sy * 0.452 - 0.008, sy * 0.452 + 0.008, 0.42, 1.28))
        extra.append(box("handle", -0.12, -0.07, sy * 0.47 - 0.012, sy * 0.47 + 0.012, 0.80, 0.92))
    for k in range(8):
        z = 0.5 + k * 0.09
        extra.append(box("louver_end", 0.975, 0.995, -0.34, 0.34, z, z + 0.04))
    parts.append(paint(join(extra, "trim"), "Metal_Frame"))
    panel = box("panel", -0.995, -0.975, -0.3, 0.3, 0.75, 1.2)
    parts.append(paint(panel, "Metal_Sand"))
    pipe = join([cylinder("exhaust", 0.045, (0.55, 0.0, 1.34), (0.55, 0.0, 1.62), 10), cylinder("cap", 0.06, (0.55, 0.0, 1.62), (0.63, 0.0, 1.70), 10),
                 box("eye", -0.04, 0.04, -0.012, 0.012, 1.36, 1.46)], "pipe")
    parts.append(paint(pipe, "Steel_Rusted"))
    col = box("UCX_%s_00" % name, -1.05, 1.05, -0.46, 0.46, 0.0, 1.38)
    finish(name, parts, [col])


def ammo_crate(name):
    kit.reset()
    parts = []
    body = box("body", -0.41, 0.41, -0.21, 0.21, 0.0, 0.30)
    bevel(body, 0.008, 1)
    parts.append(paint(body, "Metal_Olive"))
    trim = [box("lid", -0.415, 0.415, -0.215, 0.215, 0.255, 0.275)]
    for x in (-0.28, 0.28):
        trim.append(box("batten", x - 0.03, x + 0.03, -0.218, 0.218, 0.0, 0.32))
        trim.append(box("latch", x - 0.025, x + 0.025, -0.228, -0.212, 0.19, 0.27))
    for sx in (-1.0, 1.0):
        trim.append(box("handle_block", sx * 0.412, sx * 0.43, -0.07, 0.07, 0.15, 0.20))
    parts.append(paint(join(trim, "trim"), "Metal_Frame"))
    col = box("UCX_%s_00" % name, -0.42, 0.42, -0.22, 0.22, 0.0, 0.32)
    finish(name, parts, [col])


def cable_reel(name):
    kit.reset()
    parts = []
    R, half = 0.625, 0.36
    planks = []
    for sy in (-1.0, 1.0):
        flange = cylinder("flange", R, (0.0, sy * half, R), (0.0, sy * (half - 0.05), R), 28)
        planks.append(flange)
        for k in range(4):
            a = k * math.pi / 4
            planks.append(cylinder("bolt", 0.02, (0.33 * math.cos(a * 2), sy * (half + 0.012), R + 0.33 * math.sin(a * 2)), (0.33 * math.cos(a * 2), sy * (half - 0.01), R + 0.33 * math.sin(a * 2)), 6))
    core = cylinder("core", 0.30, (0.0, -half + 0.05, R), (0.0, half - 0.05, R), 20)
    planks.append(core)
    parts.append(paint(join(planks, "wood"), "Wood_Plank"))
    cable = cylinder("cable", 0.46, (0.0, -half + 0.07, R), (0.0, half - 0.07, R), 24)
    parts.append(paint(cable, "Rubber_Black"))
    hub = cylinder("hub", 0.06, (0.0, -half - 0.02, R), (0.0, half + 0.02, R), 10)
    parts.append(paint(hub, "Steel_Rusted"))
    col = box("UCX_%s_00" % name, -0.6, 0.6, -half, half, 0.0, 1.25)
    finish(name, parts, [col], 40.0)


# =====================================================================================================================
# Facades and roofs
# =====================================================================================================================

def shutter(name):
    kit.reset()
    w, h, t = 0.80, 1.14, 0.03
    leaf = box("leaf", 0.02, w, -t / 2, t / 2, 0.0, h)
    parts = [paint(leaf, "Metal_Olive")]
    trim = []
    for z in (0.10, 0.39, 0.68, 0.97):
        trim.append(box("rib", 0.05, w - 0.03, -t / 2 - 0.012, t / 2 + 0.012, z, z + 0.06))
    for x in (0.02, w - 0.035):
        trim.append(box("stile", x, x + 0.035, -t / 2 - 0.008, t / 2 + 0.008, 0.0, h))
    trim.append(box("bolt", w - 0.12, w - 0.02, t / 2 + 0.008, t / 2 + 0.03, 0.52, 0.56))
    parts.append(paint(join(trim, "trim"), "Metal_Olive"))
    hinges = [cylinder("hinge", 0.016, (0.0, 0.0, z), (0.0, 0.0, z + 0.12), 8) for z in (0.12, 0.90)]
    parts.append(paint(join(hinges, "hinges"), "Metal_Frame"))
    finish(name, parts)


def awning(name):
    kit.reset()
    w, d, drop = 2.0, 0.95, 0.20
    # corrugated sheet: sine profile along X (pitch 7.6 cm), sloping away from the wall (-Y is the wall side)
    nx = int(w / 0.019)
    verts, faces = [], []
    for j, (y, z) in enumerate(((0.0, 0.0), (d, -drop))):
        for i in range(nx + 1):
            x = -w / 2 + w * i / nx
            verts.append((x, y, z + 0.009 * math.sin(2.0 * math.pi * x / 0.076)))
    for i in range(nx):
        faces.append((i, i + 1, nx + 1 + i + 1, nx + 1 + i))
    top = mesh_object("sheet", verts, faces)
    sol = top.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.004
    bpy.context.view_layer.objects.active = top
    bpy.ops.object.modifier_apply(modifier="solid")
    parts = [paint(top, "Metal_Corrugated")]
    brackets = []
    for x in (-w / 2 + 0.15, w / 2 - 0.15):
        brackets.append(box("arm", x - 0.02, x + 0.02, 0.0, d - 0.05, -0.05, -0.02))
        brackets.append(tube("strut", [(x, 0.0, -0.45), (x, d - 0.12, -0.05 - drop * 0.85)], 0.014, 4))
        brackets.append(box("plate", x - 0.035, x + 0.035, -0.006, 0.006, -0.5, 0.0))
    for y in (0.08, d - 0.08):
        brackets.append(box("purlin", -w / 2 + 0.03, w / 2 - 0.03, y - 0.015, y + 0.015, -0.03 - drop * y / d, -0.012 - drop * y / d))
    parts.append(paint(join(brackets, "brackets"), "Metal_Frame"))
    finish(name, parts, smooth=60.0)


def ac_unit(name):
    kit.reset()
    w, d, h = 0.85, 0.32, 0.60
    body = box("body", -w / 2, w / 2, 0.06, 0.06 + d, 0.0, h)
    bevel(body, 0.018, 2)
    parts = [paint(body, "Metal_White")]
    front = 0.06 + d
    grille = [ring("fan_ring", 0.215, 0.23, 0.0, 0.02)]
    for k in range(6):
        a = k * math.pi / 6
        grille.append(box("bar", -0.225, 0.225, -0.006, 0.006, 0.006, 0.016))
        grille[-1].rotation_euler = (0.0, 0.0, a)
    grille.append(lathe("hub", [(0.0, 0.0), (0.05, 0.0), (0.05, 0.03), (0.0, 0.03)], 12))
    for ring_r in (0.08, 0.14):
        grille.append(ring("ring", ring_r, ring_r + 0.008, 0.006, 0.018))
    fan = join(grille, "grille")
    fan.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    fan.location = (-0.14, front, h / 2)
    bpy.ops.object.select_all(action="DESELECT")
    fan.select_set(True)
    bpy.context.view_layer.objects.active = fan
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    side = [fan]
    for k in range(7):
        z = 0.1 + k * 0.06
        side.append(box("louver", 0.16, 0.39, front - 0.004, front + 0.008, z, z + 0.022))
    parts.append(paint(join(side, "front"), "Metal_Frame"))
    recess = lathe("recess", [(0.0, 0.0), (0.212, 0.0)], 24)
    recess.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    recess.location = (-0.14, front + 0.003, h / 2)
    parts.append(paint(recess, "Rubber_Black"))
    brackets = []
    for x in (-0.3, 0.3):
        brackets.append(box("arm", x - 0.02, x + 0.02, 0.0, 0.40, -0.04, 0.0))
        brackets.append(box("back", x - 0.02, x + 0.02, 0.0, 0.012, -0.30, 0.0))
        brackets.append(tube("strut", [(x, 0.006, -0.28), (x, 0.36, -0.03)], 0.012, 4))
    brackets.append(tube("pipe", [(0.36, 0.2, 0.3), (0.46, 0.2, 0.3), (0.46, 0.02, 0.2), (0.46, 0.02, -0.5)], 0.014, 6))
    parts.append(paint(join(brackets, "brackets"), "Metal_Frame"))
    finish(name, parts)


def water_tank(name):
    kit.reset()
    parts = []
    legs = []
    for (x, y) in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
        legs.append(box("leg", x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.0, 0.62))
    for (x0, y0, x1, y1) in ((-0.5, -0.5, 0.5, -0.5), (0.5, -0.5, 0.5, 0.5), (0.5, 0.5, -0.5, 0.5), (-0.5, 0.5, -0.5, -0.5)):
        legs.append(box("rail", min(x0, x1) - 0.025, max(x0, x1) + 0.025, min(y0, y1) - 0.025, max(y0, y1) + 0.025, 0.56, 0.62))
        legs.append(tube("brace", [(x0, y0, 0.05), (x1, y1, 0.56)], 0.012, 4))
    for y in (-0.25, 0.25):
        legs.append(box("joist", -0.52, 0.52, y - 0.025, y + 0.025, 0.60, 0.65))
    parts.append(paint(join(legs, "stand"), "Steel_Rusted"))
    prof = [(0.0, 0.65), (0.56, 0.65), (0.58, 0.69)]
    z = 0.69
    for k in range(5):
        prof += [(0.58, z + 0.16), (0.60, z + 0.18), (0.60, z + 0.22), (0.58, z + 0.24)]
        z += 0.24
    prof += [(0.58, z + 0.06), (0.50, z + 0.16), (0.22, z + 0.22), (0.22, z + 0.27), (0.0, z + 0.27)]
    tank = lathe("tank", prof, 28)
    parts.append(paint(tank, "Plastic_Black"))
    pipes = [tube("outlet", [(0.56, 0.0, 0.78), (0.72, 0.0, 0.78), (0.72, 0.0, 0.0)], 0.022, 8), cylinder("lid", 0.24, (0.0, 0.0, z + 0.27), (0.0, 0.0, z + 0.30), 16)]
    parts.append(paint(join(pipes, "pipes"), "Metal_Frame"))
    finish(name, parts, smooth=50.0)


def antenna_mast(name):
    kit.reset()
    H, r = 6.5, 0.16
    legs, braces = [], []
    corners = [(r * math.cos(a), r * math.sin(a)) for a in (math.radians(90), math.radians(210), math.radians(330))]
    for (x, y) in corners:
        legs.append(cylinder("leg", 0.016, (x, y, 0.0), (x * 0.5, y * 0.5, H), 6, 0.012))
    n = 16
    for k in range(n):
        z0, z1 = H * k / n, H * (k + 1) / n
        s0, s1 = 1.0 - 0.5 * k / n, 1.0 - 0.5 * (k + 1) / n
        for i in range(3):
            a, b = corners[i], corners[(i + 1) % 3]
            if k % 2 == 0:
                braces.append(tube("brace", [(a[0] * s0, a[1] * s0, z0), (b[0] * s1, b[1] * s1, z1)], 0.006, 3))
            else:
                braces.append(tube("brace", [(b[0] * s0, b[1] * s0, z0), (a[0] * s1, a[1] * s1, z1)], 0.006, 3))
            braces.append(tube("ring", [(a[0] * s1, a[1] * s1, z1), (b[0] * s1, b[1] * s1, z1)], 0.006, 3))
    base = box("base", -0.25, 0.25, -0.25, 0.25, 0.0, 0.03)
    whip = cylinder("whip", 0.008, (0.0, 0.0, H), (0.0, 0.0, H + 1.6), 5, 0.003)
    dipoles = []
    for (z, yaw) in ((H - 0.9, 0.0), (H - 2.1, 2.0)):
        dx, dy = math.cos(yaw), math.sin(yaw)
        dipoles.append(tube("arm", [(0.0, 0.0, z), (dx * 0.55, dy * 0.55, z)], 0.012, 5))
        dipoles.append(cylinder("element", 0.009, (dx * 0.55, dy * 0.55, z - 0.45), (dx * 0.55, dy * 0.55, z + 0.45), 6))
    parts = [paint(join(legs + braces + [base], "mast"), "Metal_Galvanized"), paint(join([whip] + dipoles, "aerials"), "Metal_Frame")]
    beacon = lathe("beacon", [(0.0, H + 0.02), (0.05, H + 0.02), (0.05, H + 0.12), (0.03, H + 0.16), (0.0, H + 0.16)], 10)
    beacon.location = (0.09, 0.0, 0.0)
    parts.append(paint(beacon, "Beacon_Red"))
    finish(name, parts)


def sat_dish(name):
    kit.reset()
    prof = [(0.0, 0.0)]
    for k in range(1, 9):
        r = 0.6 * k / 8
        prof.append((r, r * r / (4.0 * 0.42)))
    dish = lathe("dish", prof, 28)
    sol = dish.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.012
    bpy.context.view_layer.objects.active = dish
    bpy.ops.object.modifier_apply(modifier="solid")
    feed = [tube("arm", [(0.5 * math.cos(a), 0.5 * math.sin(a), 0.15), (0.0, 0.0, 0.46)], 0.008, 4) for a in (0.0, 2.094, 4.189)]
    feed.append(cylinder("lnb", 0.035, (0.0, 0.0, 0.42), (0.0, 0.0, 0.52), 10))
    head = join([dish] + feed, "head")
    head.rotation_euler = (math.radians(52.0), 0.0, 0.0)
    head.location = (0.0, -0.05, 1.05)
    bpy.ops.object.select_all(action="DESELECT")
    head.select_set(True)
    bpy.context.view_layer.objects.active = head
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    mount = join([cylinder("pole", 0.035, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 10), box("foot", -0.2, 0.2, -0.2, 0.2, 0.0, 0.02),
                  tube("stay", [(0.0, 0.15, 0.02), (0.0, 0.0, 0.6)], 0.012, 4), box("clamp", -0.06, 0.06, -0.12, 0.02, 0.92, 1.06)], "mount")
    finish(name, [paint(head, "Metal_White"), paint(mount, "Metal_Galvanized")], smooth=50.0)


def roof_unit(name):
    kit.reset()
    body = box("body", -0.8, 0.8, -0.5, 0.5, 0.12, 0.82)
    bevel(body, 0.02, 2)
    parts = [paint(body, "Metal_Galvanized")]
    trim = [box("curb", -0.84, 0.84, -0.54, 0.54, 0.0, 0.12)]
    for sy in (-1.0, 1.0):
        for k in range(8):
            z = 0.22 + k * 0.065
            trim.append(box("louver", -0.7, 0.2, sy * 0.502 - 0.01, sy * 0.502 + 0.01, z, z + 0.03))
    trim.append(ring("fan", 0.26, 0.30, 0.82, 0.90, 20))
    for k in range(4):
        b = box("guard", -0.29, 0.29, -0.008, 0.008, 0.885, 0.9)
        b.rotation_euler = (0.0, 0.0, k * math.pi / 4)
        trim.append(b)
    parts.append(paint(join(trim, "trim"), "Metal_Frame"))
    duct = join([box("duct", 0.8, 1.25, -0.22, 0.22, 0.3, 0.7), box("down", 1.0, 1.25, -0.22, 0.22, 0.0, 0.3)], "duct")
    parts.append(paint(duct, "Metal_Galvanized"))
    finish(name, parts)


# =====================================================================================================================
# Site
# =====================================================================================================================

def lamp_post(name):
    kit.reset()
    H = 7.0
    pole = cylinder("pole", 0.085, (0.0, 0.0, 0.0), (0.0, 0.0, H), 8, 0.05)
    base = join([box("plate", -0.2, 0.2, -0.2, 0.2, 0.0, 0.025), box("hatch", -0.05, 0.05, 0.078, 0.092, 0.6, 0.85)], "base")
    arm = join([box("cross", -0.55, 0.55, -0.025, 0.025, H - 0.05, H), box("riser", -0.025, 0.025, -0.025, 0.025, H - 0.3, H)], "arm")
    parts = [paint(join([pole, base, arm], "pole"), "Metal_Galvanized")]
    heads, lenses = [], []
    for sx in (-1.0, 1.0):
        h = box("head", sx * 0.42 - 0.17, sx * 0.42 + 0.17, -0.07, 0.20, H - 0.02, H + 0.22)
        bevel(h, 0.012, 1)
        heads.append(h)
        heads.append(box("fins", sx * 0.42 - 0.15, sx * 0.42 + 0.15, -0.12, -0.07, H + 0.0, H + 0.2))
        lenses.append(box("lens", sx * 0.42 - 0.15, sx * 0.42 + 0.15, 0.2, 0.206, H + 0.0, H + 0.2))
    head = join(heads, "heads")
    lens = join(lenses, "lens")
    # tilted down 35 degrees toward +Y, around the cross arm (the X axis through z = H)
    for ob in (head, lens):
        for v in ob.data.vertices:
            y, z = v.co.y, v.co.z - H
            c, s_ = math.cos(math.radians(-35.0)), math.sin(math.radians(-35.0))
            v.co.y, v.co.z = y * c - z * s_, y * s_ + z * c + H
    parts.append(paint(head, "Metal_Frame"))
    parts.append(paint(lens, "Lamp_Glass"))
    col = box("UCX_%s_00" % name, -0.1, 0.1, -0.1, 0.1, 0.0, 3.0)
    finish(name, parts, [col])


def barbed_strand(p0, p1, sag=0.03, segments=10):
    pts = []
    for k in range(segments + 1):
        t = k / segments
        pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, p0[2] + (p1[2] - p0[2]) * t - sag * 4.0 * t * (1.0 - t)))
    return tube("strand", pts, 0.004, 3)


def fence_panel(name):
    kit.reset()
    W, Hm = 3.0, 2.4
    posts = []
    for x in (-W / 2, W / 2):
        posts.append(cylinder("post", 0.03, (x, 0.0, 0.0), (x, 0.0, Hm + 0.05), 8))
        posts.append(tube("arm", [(x, 0.0, Hm), (x, 0.3, Hm + 0.36)], 0.018, 5))
    posts.append(cylinder("rail", 0.02, (-W / 2, 0.0, Hm), (W / 2, 0.0, Hm), 6))
    posts.append(tube("tension", [(-W / 2, 0.0, 0.06), (W / 2, 0.0, 0.06)], 0.004, 3))
    for k in range(3):
        f = (k + 1) / 3.0
        posts.append(barbed_strand((-W / 2, 0.3 * f, Hm + 0.36 * f), (W / 2, 0.3 * f, Hm + 0.36 * f)))
    parts = [paint(join(posts, "posts"), "Metal_Galvanized")]
    mesh = mesh_object("mesh", [(-W / 2, 0.0, 0.03), (W / 2, 0.0, 0.03), (W / 2, 0.0, Hm), (-W / 2, 0.0, Hm)], [(0, 1, 2, 3)])
    uv = mesh.data.uv_layers.new(name="UVMap")
    for loop, (u, v) in zip(mesh.data.loops, ((0.0, 0.0), (W / 0.5, 0.0), (W / 0.5, Hm / 0.5), (0.0, Hm / 0.5))):
        uv.data[loop.index].uv = (u, v)
    paint(mesh, "ChainLink", normals=False)
    # the mesh keeps its own UVs: joined after the box projection of the posts
    posts_ob = parts[0]
    shade(posts_ob)
    kit.uv_box(posts_ob, 1.0)
    ob = join([posts_ob, mesh], name)
    col = box("UCX_%s_00" % name, -W / 2, W / 2, -0.03, 0.03, 0.0, Hm)
    export(name, [ob, col])


def coil(length, radius, turns, z, start=0.0, tube_r=0.0035, y=0.0, squash=1.0):
    pts = []
    steps = turns * 14
    for k in range(steps + 1):
        a = 2.0 * math.pi * k / 14.0 + start
        pts.append((-length / 2 + length * k / steps, y + radius * math.cos(a), z + radius * squash * math.sin(a)))
    return tube("coil", pts, tube_r, 3)


def concertina(name, on_wall):
    kit.reset()
    L = 3.0
    wires = [coil(L, 0.30 if on_wall else 0.45, 13, 0.34 if on_wall else 0.45), coil(L, 0.30 if on_wall else 0.45, 13, 0.34 if on_wall else 0.45, math.pi)]
    if on_wall:
        wires += [barbed_strand((-L / 2, y, 0.06), (L / 2, y, 0.06), 0.0) for y in (-0.2, 0.2)]
    parts = [paint(join(wires, "wire"), "Metal_Galvanized")]
    if on_wall:
        brackets = []
        for x in (-0.75, 0.75):
            brackets.append(tube("v", [(x, -0.34, 0.5), (x, 0.0, 0.02), (x, 0.34, 0.5)], 0.014, 4))
            brackets.append(box("shoe", x - 0.05, x + 0.05, -0.1, 0.1, 0.0, 0.02))
        parts.append(paint(join(brackets, "brackets"), "Steel_Rusted"))
        finish(name, parts)
    else:
        stakes = [cylinder("stake", 0.012, (x, 0.0, 0.0), (x, 0.0, 1.0), 5) for x in (-1.4, 0.0, 1.4)]
        parts.append(paint(join(stakes, "stakes"), "Steel_Rusted"))
        col = box("UCX_%s_00" % name, -L / 2, L / 2, -0.4, 0.4, 0.0, 0.9)
        finish(name, parts, [col])


def camo_net(name):
    kit.reset()
    S, n = 5.0, 14
    poles_at = [(-2.2, -2.2, 2.6), (2.2, -2.2, 2.7), (2.2, 2.2, 2.6), (-2.2, 2.2, 2.8), (0.0, 0.0, 3.3)]
    rng = random.Random(55)

    def height(x, y):
        # the net hangs between the poles: each pole lifts it, less with the distance; the edges droop
        z = 0.0
        for (px, py, pz) in poles_at:
            d = math.hypot(x - px, y - py)
            z = max(z, pz - 0.42 * d ** 1.25)
        edge = max(abs(x), abs(y)) / (S / 2)
        return max(0.9, z) - 0.9 * max(0.0, edge - 0.82) / 0.18 + rng.uniform(-0.02, 0.02)

    verts, faces = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = -S / 2 + S * i / n, -S / 2 + S * j / n
            verts.append((x, y, height(x, y)))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    net = mesh_object("net", verts, faces)
    uv = net.data.uv_layers.new(name="UVMap")
    for poly in net.data.polygons:
        for li in poly.loop_indices:
            v = net.data.vertices[net.data.loops[li].vertex_index].co
            uv.data[li].uv = ((v.x + S / 2) / 2.0, (v.y + S / 2) / 2.0)
    for p in net.data.polygons:
        p.use_smooth = True
    paint(net, "CamoNet", normals=False)
    poles = [cylinder("pole", 0.022, (px, py, 0.0), (px, py, pz + 0.03), 6) for (px, py, pz) in poles_at]
    for (px, py, pz) in poles_at[:4]:
        poles.append(tube("guy", [(px, py, pz), (px * 1.25, py * 1.25, 0.0)], 0.004, 3))
    poles_ob = paint(join(poles, "poles"), "Metal_Olive")
    shade(poles_ob)
    kit.uv_box(poles_ob, 1.0)
    ob = join([poles_ob, net], name)
    export(name, [ob])


PIECES = {
    "SM_R4_SandbagsWall": lambda: kit.sandbag_wall("SM_R4_SandbagsWall", 2.0, 10),
    "SM_R4_SandbagsWallCorner": lambda: kit.sandbag_wall("SM_R4_SandbagsWallCorner", 1.4, 10, corner=True),
    "SM_R4_BarrierTall": lambda: barrier_tall("SM_R4_BarrierTall"),
    "SM_R4_Hesco": lambda: hesco("SM_R4_Hesco", 1),
    "SM_R4_Hesco3": lambda: hesco("SM_R4_Hesco3", 3),
    "SM_R4_Generator": lambda: generator("SM_R4_Generator"),
    "SM_R4_AmmoCrate": lambda: ammo_crate("SM_R4_AmmoCrate"),
    "SM_R4_CableReel": lambda: cable_reel("SM_R4_CableReel"),
    "SM_R4_Shutter": lambda: shutter("SM_R4_Shutter"),
    "SM_R4_Awning": lambda: awning("SM_R4_Awning"),
    "SM_R4_ACUnit": lambda: ac_unit("SM_R4_ACUnit"),
    "SM_R4_WaterTank": lambda: water_tank("SM_R4_WaterTank"),
    "SM_R4_AntennaMast": lambda: antenna_mast("SM_R4_AntennaMast"),
    "SM_R4_SatDish": lambda: sat_dish("SM_R4_SatDish"),
    "SM_R4_RoofUnit": lambda: roof_unit("SM_R4_RoofUnit"),
    "SM_R4_LampPost": lambda: lamp_post("SM_R4_LampPost"),
    "SM_R4_FencePanel": lambda: fence_panel("SM_R4_FencePanel"),
    "SM_R4_WallTopWire": lambda: concertina("SM_R4_WallTopWire", True),
    "SM_R4_Concertina": lambda: concertina("SM_R4_Concertina", False),
    "SM_R4_CamoNet": lambda: camo_net("SM_R4_CamoNet"),
}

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
