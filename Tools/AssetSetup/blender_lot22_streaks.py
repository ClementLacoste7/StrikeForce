# Strike Force - Lot 22: what the kill streaks show in the sky, modelled in Blender (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot22_streaks.py -- <output folder>
#
# Seen from the ground, 70 to 120 m away, for a few seconds: what counts is the outline and the shadow.
#   SM_SF_StrikeAircraft   ground attack aircraft of the air strike: 14.6 m long, 12.4 m of wingspan, straight wings with
#                          their loads, two engines on the rear fuselage, twin fins
#   SM_SF_Bomb             what it drops: 1.9 m
#   SM_SF_Drone            observation drone of the first streak: 8.4 m long, 16 m of wingspan, slender wings, V tail,
#                          sensor ball under the nose, pusher propeller
# Units: meters. X is the direction of flight, Z is up, the origin is the middle of the aircraft.
# Materials (slots): Aircraft_Grey, Aircraft_Dark, Aircraft_Canopy. SF_KIT_PREVIEW=<folder>: pictures of each piece.

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import blender_lot20_kit as k20  # noqa: E402
import bpy  # noqa: E402
import mathutils  # noqa: E402

kit = k20.kit
box, bevel, shade, join, mesh_object = kit.box, kit.bevel, kit.shade, kit.join, kit.mesh_object
paint, cylinder, lathe = k20.paint, k20.cylinder, k20.lathe
k20.COLORS.update({"Aircraft_Grey": (0.36, 0.38, 0.4), "Aircraft_Dark": (0.1, 0.1, 0.11), "Aircraft_Canopy": (0.05, 0.07, 0.09)})
PREVIEW = os.environ.get("SF_KIT_PREVIEW", "")


def apply(ob, location=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
    ob.location = location
    ob.rotation_euler = rotation
    ob.scale = scale
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.select_set(False)
    return ob


def body(name, profile, sides=14, squash=1.0):
    """A body of revolution along X: profile [(x, radius)] from tail to nose, flattened in height by squash"""
    ob = lathe(name, [(r, x) for x, r in profile], sides=sides)
    apply(ob, rotation=(0.0, math.pi / 2.0, 0.0))
    return apply(ob, scale=(1.0, 1.0, squash))


def wing(name, root, tip, thickness):
    """A flat wing from its root to its tip: each given as (leading x, trailing x, y, z). Thicker at the root"""
    (lx0, tx0, y0, z0), (lx1, tx1, y1, z1) = root, tip
    t0, t1 = thickness, thickness * 0.45
    verts = [(lx0, y0, z0), (tx0, y0, z0), (tx1, y1, z1), (lx1, y1, z1),
             ((lx0 * 0.65 + tx0 * 0.35), y0, z0 + t0), ((lx0 * 0.65 + tx0 * 0.35), y0, z0 - t0), ((lx1 * 0.65 + tx1 * 0.35), y1, z1 + t1), ((lx1 * 0.65 + tx1 * 0.35), y1, z1 - t1)]
    faces = [(0, 4, 6, 3), (4, 1, 2, 6), (0, 3, 7, 5), (5, 7, 2, 1), (0, 5, 1, 4), (3, 6, 2, 7)]
    return mesh_object(name, verts, faces)


def aircraft(name):
    parts = []
    grey = [body("fuselage", [(-7.0, 0.0), (-6.6, 0.32), (-4.5, 0.62), (-1.0, 0.78), (2.5, 0.74), (5.2, 0.52), (6.9, 0.2), (7.6, 0.0)], squash=0.92)]
    # straight wings, low on the fuselage, with a little dihedral toward the tips
    for side in (-1.0, 1.0):
        grey.append(wing("wing", (1.6, -1.5, side * 0.6, -0.25), (0.5, -1.1, side * 6.2, 0.05), 0.16))
        grey.append(wing("tailplane", (-5.2, -6.7, side * 0.3, 0.25), (-5.6, -6.6, side * 2.7, 0.25), 0.07))
        # fins at the ends of the tailplane, vertical
        fin = wing("fin", (-5.3, -6.8, 0.0, 0.0), (-5.9, -6.9, 1.5, 0.0), 0.06)
        apply(fin, rotation=(math.pi / 2.0, 0.0, 0.0))
        grey.append(apply(fin, location=(0.0, side * 2.7, 0.25)))
        # engines on the rear fuselage
        nacelle = body("nacelle", [(-1.6, 0.0), (-1.5, 0.42), (-0.2, 0.52), (1.2, 0.5), (1.5, 0.44), (1.5, 0.0)], sides=12)
        grey.append(apply(nacelle, location=(-3.2, side * 1.25, 0.75)))
    parts.append(paint(join(grey, name + "_grey"), "Aircraft_Grey"))
    dark = []
    for side in (-1.0, 1.0):
        dark.append(apply(cylinder("intake", 0.4, (0.0, 0.0, 0.0), (0.06, 0.0, 0.0), sides=12), location=(-1.72, side * 1.25, 0.75)))
        dark.append(apply(cylinder("exhaust", 0.36, (0.0, 0.0, 0.0), (0.06, 0.0, 0.0), sides=12), location=(-4.82, side * 1.25, 0.75)))
        # loads under the wings: two pylons a side, a store on each
        for y in (2.2, 3.9):
            dark.append(box("pylon", 0.1, 0.9, side * y - 0.05, side * y + 0.05, -0.55, -0.22))
            store = body("store", [(-1.1, 0.0), (-0.9, 0.16), (0.7, 0.18), (1.2, 0.0)], sides=8)
            dark.append(apply(store, location=(0.45, side * y, -0.72)))
    # the gun under the nose
    dark.append(cylinder("gun", 0.09, (6.2, 0.0, -0.3), (7.5, 0.0, -0.34), sides=8))
    parts.append(paint(join(dark, name + "_dark"), "Aircraft_Dark"))
    canopy = body("canopy", [(-1.3, 0.0), (-0.9, 0.34), (0.2, 0.46), (0.9, 0.3), (1.25, 0.0)], sides=10, squash=0.9)
    parts.append(paint(apply(canopy, location=(4.0, 0.0, 0.52)), "Aircraft_Canopy"))
    return join(parts, name)


def bomb(name):
    parts = [paint(body("bomb", [(-0.95, 0.0), (-0.85, 0.11), (-0.3, 0.17), (0.5, 0.17), (0.85, 0.08), (0.95, 0.0)], sides=10), "Aircraft_Dark")]
    fins = []
    for k in range(4):
        fin = box("fin", -0.95, -0.6, -0.01, 0.01, 0.0, 0.26)
        fins.append(apply(fin, rotation=(math.pi / 2.0 * k + math.pi / 4.0, 0.0, 0.0)))
    parts.append(paint(join(fins, "fins"), "Aircraft_Grey"))
    return join(parts, name)


def drone(name):
    parts = []
    grey = [body("fuselage", [(-4.1, 0.0), (-3.9, 0.3), (-2.0, 0.46), (1.5, 0.5), (3.0, 0.42), (3.9, 0.36), (4.3, 0.0)], squash=0.85)]
    # bulge of the antenna over the nose
    grey.append(apply(body("bulge", [(-1.2, 0.0), (-0.8, 0.34), (0.4, 0.44), (1.0, 0.3), (1.3, 0.0)], sides=10, squash=0.8), location=(2.9, 0.0, 0.3)))
    for side in (-1.0, 1.0):
        grey.append(wing("wing", (0.5, -0.55, side * 0.4, 0.0), (0.05, -0.35, side * 8.0, 0.22), 0.07))
        # V tail
        tail = wing("tail", (-3.0, -3.9, 0.0, 0.0), (-3.5, -4.0, 2.2, 0.0), 0.05)
        # raised 42 degrees, then mirrored for the left one
        apply(tail, rotation=(math.radians(42.0), 0.0, 0.0))
        grey.append(apply(tail, location=(0.0, 0.0, 0.1), scale=(1.0, side, 1.0)))
    parts.append(paint(join(grey, name + "_grey"), "Aircraft_Grey"))
    dark = [apply(lathe("ball", [(0.0, -0.3), (0.2, -0.24), (0.3, 0.0), (0.2, 0.24), (0.0, 0.3)], sides=12), location=(2.6, 0.0, -0.55))]
    # pusher propeller: a disc seen edge on, and its two blades
    dark.append(cylinder("hub", 0.09, (-4.1, 0.0, 0.0), (-4.45, 0.0, 0.0), sides=8))
    for angle in (0.0, math.pi / 2.0):
        blade = box("blade", -4.36, -4.32, -0.06, 0.06, -0.9, 0.9)
        dark.append(apply(blade, rotation=(angle + 0.3, 0.0, 0.0)))
    # landing gear folded: two fairings under the wings root
    for side in (-1.0, 1.0):
        dark.append(box("fairing", -0.6, 0.6, side * 0.55 - 0.08, side * 0.55 + 0.08, -0.5, -0.38))
    parts.append(paint(join(dark, name + "_dark"), "Aircraft_Dark"))
    return join(parts, name)


def render(name, ob):
    if not PREVIEW:
        return
    os.makedirs(PREVIEW, exist_ok=True)
    for m in bpy.data.materials:
        m.diffuse_color = k20.COLORS.get(m.name, (0.6, 0.6, 0.6)) + (1.0,)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.show_shadows = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 560
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.55, 0.6, 0.68)
    lo = [min((ob.matrix_world @ v.co)[i] for v in ob.data.vertices) for i in range(3)]
    hi = [max((ob.matrix_world @ v.co)[i] for v in ob.data.vertices) for i in range(3)]
    center = mathutils.Vector([(lo[i] + hi[i]) * 0.5 for i in range(3)])
    radius = max(hi[i] - lo[i] for i in range(3)) * 0.6
    for o in bpy.data.objects:
        o.hide_render = o is not ob
    for index, direction in enumerate(((0.55, -0.7, 0.45), (0.2, -0.3, -0.93))):
        data = bpy.data.cameras.new("cam")
        data.lens = 70.0
        cam = bpy.data.objects.new("cam", data)
        scene.collection.objects.link(cam)
        cam.location = center + mathutils.Vector(direction).normalized() * (radius / math.tan(math.radians(11.0)))
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        scene.render.filepath = os.path.join(PREVIEW, "%s_%d.png" % (name, index))
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        print("usage: blender -b -P blender_lot22_streaks.py -- <output folder>")
        return
    kit.OUT = args[0]
    os.makedirs(kit.OUT, exist_ok=True)
    for name, build in (("SM_SF_StrikeAircraft", aircraft), ("SM_SF_Bomb", bomb), ("SM_SF_Drone", drone)):
        kit.reset()
        ob = build(name)
        shade(ob, 50.0)
        kit.uv_box(ob, 1.0)
        render(name, ob)
        kit.export(name, [ob])
        print("built", name)


if __name__ == "__main__":
    main()
