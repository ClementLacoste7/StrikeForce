# Strike Force - Lot 19: procedural kit of Quarry Outpost R4, modelled in Blender (background) and exported as FBX
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot19_kit.py -- <output folder>
#
# What the Quarry, Warehouse and Megascans packs lack for a modern military outpost:
#   SM_R4_TWall          concrete T-wall (Bremer): 1.5 m long, 3.6 m high, T foot 1.2 m deep -> full cover, enclosures
#   SM_R4_TWallLow       the same at 2.4 m (rear walls of the spawn areas, seen from above it stays a T-wall)
#   SM_R4_Jersey         Jersey barrier: 3 m long, 0.81 m high (crouch cover, road edges)
#   SM_R4_SandbagsChest  sandbag wall 2 m long, 1.15 m high (standing cover, shoot over it)
#   SM_R4_SandbagsLow    sandbag wall 2 m long, 0.75 m high (crouch cover)
#   SM_R4_SandbagsCorner sandbag wall in L (1.4 + 1.4 m), 1.15 m high
#   SM_R4_Stair340       concrete staircase, rise 340 cm (one storey), run 504 cm, width 130 cm, 19 steps
#   SM_R4_Stair170       concrete staircase, rise 170 cm, run 252 cm, width 130 cm (raised floors, half storeys)
# Units: meters in Blender, exported with the FBX unit conversion (1 m = 100 cm in Unreal). Pivot at the bottom center
# (stairs: the middle of the first step edge, climbing along +X). Simple collisions are UCX_ convex pieces (the FBX
# importer uses them as the simple collision): the stairs get a ramp, the walls a box per part.

import math
import os
import random
import sys

import bmesh
import bpy

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(os.path.expanduser("~"), "lot19_kit")
os.makedirs(OUT, exist_ok=True)
random.seed(19)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh_object(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(name, x0, x1, y0, y1, z0, z1):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh_object(name, v, f)


def prism(name, profile, x0, x1):
    """Extrusion of a closed profile (y, z) counter clockwise along X from x0 to x1"""
    n = len(profile)
    v = [(x0, y, z) for y, z in profile] + [(x1, y, z) for y, z in profile]
    f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        f.append((i, j, n + j, n + i))
    return mesh_object(name, v, f)


def bevel(ob, width, segments=2, angle=40.0):
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    m.harden_normals = True
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier="bevel")
    ob.select_set(False)


def shade(ob, angle=35.0):
    for p in ob.data.polygons:
        p.use_smooth = True
    try:
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
        ob.select_set(False)
    except Exception:
        pass


def uv_box(ob, size=1.0):
    """Cube projection UVs (the materials of the map are world aligned; the UVs only serve the lightmap-free build)"""
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=size)
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.select_set(False)


def join(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


def export(name, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    path = os.path.join(OUT, name + ".fbx")
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                             object_types={"MESH"}, mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_space_transform=False)
    lo = [min(v.co[i] for o in objects if not o.name.startswith("UCX_") for v in o.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for o in objects if not o.name.startswith("UCX_") for v in o.data.vertices) for i in range(3)]
    tris = sum(len(p.vertices) - 2 for o in objects if not o.name.startswith("UCX_") for p in o.data.polygons)
    print("KIT %-22s size %.2f x %.2f x %.2f m, %d triangles, %d collision pieces" % (
        name, hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], tris, sum(1 for o in objects if o.name.startswith("UCX_"))))


# =====================================================================================================================

def t_wall(name, height):
    reset()
    L, foot_d, foot_h = 1.5, 1.2, 0.5
    # cross section (y, z): T foot, then the stem tapering from 0.30 to 0.22 m, chamfered top
    prof = [(-foot_d / 2, 0.0), (foot_d / 2, 0.0), (foot_d / 2, foot_h - 0.08), (0.15 + 0.12, foot_h), (0.15, foot_h + 0.12),
            (0.11, height - 0.05), (0.08, height), (-0.08, height), (-0.11, height - 0.05), (-0.15, foot_h + 0.12),
            (-0.15 - 0.12, foot_h), (-foot_d / 2, foot_h - 0.08)]
    body = prism(name, prof, -L / 2 + 0.01, L / 2 - 0.01)
    bevel(body, 0.012, 1, 30.0)
    # two lifting loops on top (steel bar bent: two small boxes)
    loops = []
    for x in (-0.45, 0.45):
        loops.append(box(name + "_loop", x - 0.06, x + 0.06, -0.015, 0.015, height - 0.01, height + 0.07))
    ob = join([body] + loops, name)
    shade(ob)
    uv_box(ob, 1.0)
    c1 = box("UCX_%s_00" % name, -L / 2, L / 2, -foot_d / 2, foot_d / 2, 0.0, foot_h)
    c2 = box("UCX_%s_01" % name, -L / 2, L / 2, -0.15, 0.15, foot_h - 0.02, height)
    export(name, [ob, c1, c2])


def jersey(name):
    reset()
    L = 3.0
    prof = [(-0.305, 0.0), (0.305, 0.0), (0.305, 0.075), (0.16, 0.33), (0.075, 0.81), (-0.075, 0.81), (-0.16, 0.33), (-0.305, 0.075)]
    body = prism(name, prof, -L / 2 + 0.01, L / 2 - 0.01)
    bevel(body, 0.015, 2, 30.0)
    # forklift slots at the foot (two notches suggested by dark boxes would be fussy: two shallow grooves instead)
    ob = body
    shade(ob)
    uv_box(ob, 1.0)
    col = prism("UCX_%s_00" % name, [(-0.305, 0.0), (0.305, 0.0), (0.305, 0.075), (0.075, 0.81), (-0.075, 0.81), (-0.305, 0.075)], -L / 2, L / 2)
    export(name, [ob, col])


def sandbag(x, y, z, yaw, length=0.58, width=0.32, height=0.14):
    """One filled bag: a rounded block, a little flattened and swollen in the middle"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= length
        v.co.y *= width
        v.co.z *= height
    me = bpy.data.meshes.new("bag")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("bag", me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width = 0.055
    m.segments = 3
    sub = ob.modifiers.new("sub", "SUBSURF")
    sub.levels = 1
    cast = ob.modifiers.new("cast", "CAST")
    cast.factor = 0.25
    bpy.context.view_layer.objects.active = ob
    for mod in ("bevel", "sub", "cast"):
        bpy.ops.object.modifier_apply(modifier=mod)
    ob.location = (x, y, z + height / 2)
    ob.rotation_euler = (random.uniform(-0.03, 0.03), random.uniform(-0.03, 0.03), yaw)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def sandbag_wall(name, length, rows, corner=False):
    reset()
    bags = []
    bag_l, bag_h = 0.58, 0.14
    for r in range(rows):
        z = r * (bag_h * 0.93)
        # two bags deep at the bottom rows, one at the top: the wall narrows like a real one
        depth_rows = (-0.17, 0.17) if r < rows - 2 else (0.0,)
        offset = 0.0 if r % 2 == 0 else bag_l * 0.5
        segs = [(0.0, 0.0, 0.0, length)] if not corner else [(0.0, 0.0, 0.0, length), (0.0, 0.0, 90.0, length)]
        for (sx, sy, syaw, slen) in segs:
            n = int(slen / bag_l) + 1
            for k in range(n):
                u = -slen / 2 + offset + k * bag_l + bag_l / 2 if not corner else offset + k * bag_l + bag_l / 2
                if u > (slen / 2 if not corner else slen) - 0.15:
                    continue
                for dv in depth_rows:
                    jitter = (random.uniform(-0.02, 0.02), random.uniform(-0.015, 0.015), random.uniform(-0.06, 0.06))
                    if syaw == 0.0:
                        bags.append(sandbag(u + jitter[0], dv + jitter[1], z, jitter[2]))
                    else:
                        bags.append(sandbag(dv + jitter[1], u + jitter[0], z, math.radians(90.0) + jitter[2]))
    ob = join(bags, name)
    shade(ob, 60.0)
    uv_box(ob, 0.6)
    height = rows * bag_h * 0.93 + 0.01
    if not corner:
        cols = [box("UCX_%s_00" % name, -length / 2, length / 2, -0.32, 0.32, 0.0, height - 0.28),
                box("UCX_%s_01" % name, -length / 2, length / 2, -0.17, 0.17, height - 0.30, height)]
    else:
        cols = [box("UCX_%s_00" % name, 0.0, length, -0.32, 0.32, 0.0, height - 0.04),
                box("UCX_%s_01" % name, -0.32, 0.32, 0.0, length, 0.0, height - 0.04)]
    export(name, [ob] + cols)


def stair(name, rise, run, width):
    reset()
    n = int(round(rise / 0.18))
    step_h = rise / n
    tread = run / (n - 1)
    parts = []
    for k in range(n):
        # each step is a block from the ground (a solid concrete staircase), nosing 2 cm
        x0 = k * tread - 0.02
        x1 = run if k == n - 1 else (k + 1) * tread + 0.02
        parts.append(box("%s_step%d" % (name, k), x0, x1, -width / 2, width / 2, 0.0, (k + 1) * step_h))
    ob = join(parts, name)
    bevel(ob, 0.01, 1, 30.0)
    shade(ob)
    uv_box(ob, 1.0)
    # collision: a ramp from the nose of the first step to the top edge, and the block under it
    ramp = mesh_object("UCX_%s_00" % name,
                       [(0.0, -width / 2, 0.0), (run, -width / 2, 0.0), (run, -width / 2, rise), (0.0, width / 2, 0.0), (run, width / 2, 0.0), (run, width / 2, rise),
                        (-0.02, -width / 2, 0.0), (-0.02, width / 2, 0.0)],
                       [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (0, 2, 5, 3)])
    # (the first step edge sits at x = 0: the ramp starts there; the player steps on it from the floor)
    export(name, [ob, ramp])


if __name__ == "__main__":
    t_wall("SM_R4_TWall", 3.6)
    t_wall("SM_R4_TWallLow", 2.4)
    jersey("SM_R4_Jersey")
    sandbag_wall("SM_R4_SandbagsChest", 2.0, 8)
    sandbag_wall("SM_R4_SandbagsLow", 2.0, 5)
    sandbag_wall("SM_R4_SandbagsCorner", 1.4, 8, corner=True)
    stair("SM_R4_Stair340", 3.40, 5.04, 1.30)
    stair("SM_R4_Stair170", 1.70, 2.52, 1.30)
    print("KIT DONE", OUT)
