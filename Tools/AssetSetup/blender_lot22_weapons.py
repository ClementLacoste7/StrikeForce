# Strike Force - Lot 22: weapon attachments modelled in Blender (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot22_weapons.py -- <output folder> [name ...]
#
# Without names every piece is built. Helpers of blender_lot19_kit.py and blender_lot20_kit.py (same folder). Units: meters.
# X is the axis of the barrel (toward the muzzle), Z is up. Each part carries a Blender material named after the material
# it takes in Unreal (M_SF_<name>): the importer (import_lot22_weapons.py) assigns them by slot name.
# SF_KIT_PREVIEW=<folder>: a close render of each piece, to look at it without opening Unreal.
#
#   SM_SF_Att_Suppressor   sound suppressor, 17.5 cm long, 3.7 cm across. Origin: the middle of its rear face, where it
#                          meets the muzzle. Ringed body, knurled collar, recessed bore
#   SM_SF_Att_Grip         vertical foregrip, 10 cm. Origin: the middle of its top, against the underside of the handguard.
#                          Rail clamp with its screw, handle with finger swells, flared foot
#   SM_SF_Att_RedDot       open reflex sight. Origin: the middle of its base, on the top of the weapon. Clamp with two cross
#                          bolts, one body rising from the rear to the window with anti glare ridges (Lot 24, cycle 25: it
#                          stays under the line of sight), hooded window, lens (Att_Glass) and its dot (Att_Dot),
#                          brightness buttons. The middle of the window is LENS_HEIGHT above the origin: the weapon aims
#                          through it (AShooterWeapon reads the same value)
# SF_KIT_EYE=<distance>[,<field of view>]: the preview of the sight also seen from the eye when aiming (Lot 24, cycle 25)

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
box, prism, bevel, shade, join, mesh_object = kit.box, kit.prism, kit.bevel, kit.shade, kit.join, kit.mesh_object
paint, cylinder, lathe = k20.paint, k20.cylinder, k20.lathe
k20.COLORS.update({"Att_Metal": (0.07, 0.07, 0.075), "Att_Polymer": (0.045, 0.045, 0.045), "Att_Glass": (0.25, 0.42, 0.5), "Att_Dot": (1.0, 0.08, 0.03),
                   "Att_Steel": (0.3, 0.3, 0.31)})
PREVIEW = os.environ.get("SF_KIT_PREVIEW", "")

# height of the middle of the sight window above the base of the sight (m)
LENS_HEIGHT = 0.0285


def moved(ob, location=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
    ob.location = location
    ob.rotation_euler = rotation
    ob.scale = scale
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.select_set(False)
    return ob


def along_x(ob):
    """A shape turned around Z by the lathe, laid along X (its bottom at x = 0)"""
    return moved(ob, rotation=(0.0, math.pi / 2.0, 0.0))


def render(name, objects):
    if not PREVIEW:
        return
    os.makedirs(PREVIEW, exist_ok=True)
    for m in bpy.data.materials:
        m.diffuse_color = k20.COLORS.get(m.name, (0.6, 0.6, 0.6)) + (1.0,)
        m.metallic = 0.6 if m.name in ("Att_Metal", "Att_Steel") else 0.0
        m.roughness = 0.45
    lo = [min((o.matrix_world @ v.co)[i] for o in objects for v in o.data.vertices) for i in range(3)]
    hi = [max((o.matrix_world @ v.co)[i] for o in objects for v in o.data.vertices) for i in range(3)]
    center = mathutils.Vector([(lo[i] + hi[i]) * 0.5 for i in range(3)])
    radius = max(hi[i] - lo[i] for i in range(3)) * 0.62
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_specular_highlight = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    # Lot 24, cycle 25: SF_KIT_EYE=<distance in m>[,<horizontal field of view>]: the sight also seen from the eye when aiming,
    # that far behind the rear of its hood, on the line of sight (the frames of the films put the eye 16.5 to 17.3 cm
    # behind it at 55.9 degrees)
    eye = os.environ.get("SF_KIT_EYE", "")
    if eye and name == "SM_SF_Att_RedDot":
        values = [float(v) for v in eye.split(",")]
        scene.render.resolution_x, scene.render.resolution_y = 1280, 720
        data = bpy.data.cameras.new("eye")
        data.sensor_fit = "HORIZONTAL"
        data.angle = math.radians(values[1] if len(values) > 1 else 55.9)
        data.clip_start = 0.01
        cam = bpy.data.objects.new("eye", data)
        scene.collection.objects.link(cam)
        cam.location = (0.011 - values[0], 0.0, LENS_HEIGHT)
        cam.rotation_euler = mathutils.Vector((1.0, 0.0, 0.0)).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        scene.render.filepath = os.path.join(PREVIEW, "%s_eye.png" % name)
        bpy.ops.render.render(write_still=True)
        scene.render.resolution_x, scene.render.resolution_y = 960, 640
    for index, direction in enumerate(((-0.55, -0.72, 0.42), (0.7, 0.6, 0.38))):
        data = bpy.data.cameras.new("cam")
        data.lens = 85.0
        data.clip_start = 0.005
        cam = bpy.data.objects.new("cam", data)
        scene.collection.objects.link(cam)
        offset = mathutils.Vector(direction).normalized() * (radius / math.tan(math.radians(8.0)))
        cam.location = center + offset
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        scene.render.filepath = os.path.join(PREVIEW, "%s_%d.png" % (name, index))
        bpy.ops.render.render(write_still=True)


def finish(name, parts, smooth=38.0):
    ob = join(list(parts), name)
    shade(ob, smooth)
    kit.uv_box(ob, 0.1)
    kit.export(name, [ob])
    render(name, [ob])


# =====================================================================================================================
# Suppressor
# =====================================================================================================================

def suppressor(name):
    kit.reset()
    r, length = 0.0185, 0.175
    # (radius, distance from the rear face): rear collar, body with five shallow rings, chamfered front cap
    profile = [(0.0, 0.0), (0.0135, 0.0), (0.0145, 0.001), (0.0145, 0.016), (0.0170, 0.018), (r, 0.020)]
    z = 0.032
    for _ in range(5):
        profile += [(r, z), (r - 0.0011, z + 0.0012), (r - 0.0011, z + 0.0048), (r, z + 0.006)]
        z += 0.024
    profile += [(r, length - 0.012), (r - 0.0008, length - 0.011), (r - 0.0008, length - 0.004), (r - 0.003, length), (0.0072, length),
                (0.0072, length - 0.012), (0.0, length - 0.012)]
    body = along_x(lathe(name, profile, sides=28, cap=False))
    paint(body, "Att_Metal")
    parts = [body]
    # knurling of the collar: short flats around it
    for k in range(14):
        a = 2.0 * math.pi * k / 14
        flat = box(name + "_k", 0.003, 0.014, -0.0011, 0.0011, 0.0142, 0.0152)
        moved(flat, rotation=(a, 0.0, 0.0))
        paint(flat, "Att_Metal")
        parts.append(flat)
    finish(name, parts, smooth=50.0)


# =====================================================================================================================
# Vertical grip
# =====================================================================================================================

def grip(name):
    kit.reset()
    parts = []
    # clamp on the rail: a block, two jaws, the screw with its knob
    block = box(name + "_block", -0.021, 0.021, -0.0135, 0.0135, -0.017, 0.0)
    bevel(block, 0.0022, 2, 40.0)
    paint(block, "Att_Metal")
    parts.append(block)
    for side in (-1.0, 1.0):
        jaw = box(name + "_jaw", -0.019, 0.019, side * 0.0135, side * 0.0165, -0.011, 0.0045)
        bevel(jaw, 0.0012, 1, 40.0)
        paint(jaw, "Att_Metal")
        parts.append(jaw)
    knob = cylinder(name + "_knob", 0.0065, (0.0, 0.0165, -0.006), (0.0, 0.0245, -0.006), sides=10)
    paint(knob, "Att_Steel")
    parts.append(knob)
    # handle: oval, three finger swells, flared foot with a rounded end
    profile = [(0.0, -0.104), (0.0105, -0.104), (0.0165, -0.100), (0.0178, -0.094), (0.0162, -0.086)]
    for z in (-0.074, -0.054, -0.034):
        profile += [(0.0150, z - 0.004), (0.0162, z + 0.004), (0.0150, z + 0.012)]
    profile += [(0.0158, -0.019), (0.0158, -0.016)]
    handle = lathe(name + "_handle", profile, sides=22, cap=True)
    moved(handle, scale=(1.0, 0.86, 1.0))
    moved(handle, rotation=(0.0, math.radians(5.0), 0.0))
    paint(handle, "Att_Polymer")
    parts.append(handle)
    finish(name, parts, smooth=55.0)


# =====================================================================================================================
# Reflex sight
# =====================================================================================================================

def red_dot(name):
    """Lot 24, cycle 25: seen from the eye the emitter housing of the Lot 22 (2.15 cm high, at the rear) stood above the
    bottom of the window and hid it, and with the deck and the clamp it made three black blocks stacked under the window
    in every aimed frame of the films. One body now, low at the rear and rising to the window under the line of sight
    (its top 1.45 cm, the bottom of the window 1.46 cm), anti glare ridges on its slope, a thinner hood, a smaller dot"""
    kit.reset()
    parts = []
    # clamp: base on the rail, two jaws, two cross bolts. Its rear stops where the slope of the body comes down to it, so
    # that the eye sees one surface from the rail to the window and not a block on a block
    base = box(name + "_base", -0.0175, 0.024, -0.0145, 0.0145, 0.0, 0.0085)
    bevel(base, 0.0016, 2, 40.0)
    paint(base, "Att_Metal")
    parts.append(base)
    for side in (-1.0, 1.0):
        jaw = box(name + "_jaw", -0.0175, 0.021, side * 0.0145, side * 0.0172, -0.004, 0.007)
        bevel(jaw, 0.001, 1, 40.0)
        paint(jaw, "Att_Metal")
        parts.append(jaw)
    for x in (-0.011, 0.012):
        bolt = cylinder(name + "_bolt", 0.0034, (x, 0.0172, 0.0025), (x, 0.0205, 0.0025), sides=6)
        paint(bolt, "Att_Steel")
        parts.append(bolt)
    # body: one piece seen from the side, low at the rear (the emitter and the battery inside), a slope of 22 degrees from
    # the rail up to the deck the window stands on. Seen from the eye nothing of it rises above the bottom of the window
    profile = [(-0.0265, 0.0015), (0.0215, 0.0015), (0.0215, 0.0145), (-0.003, 0.0145), (-0.0265, 0.005)]
    half = 0.0128
    verts = [(x, -half, z) for x, z in profile] + [(x, half, z) for x, z in profile]
    n = len(profile)
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
    body = k20.fix_normals(mesh_object(name + "_body", verts, faces))
    bevel(body, 0.0011, 2, 30.0)
    paint(body, "Att_Metal")
    parts.append(body)
    # anti glare ridges across the slope
    for xc in (-0.022, -0.0175, -0.013, -0.0085):
        zc = 0.005 + (xc + 0.0265) * (0.0145 - 0.005) / (0.0265 - 0.003)
        ridge = box(name + "_ridge", xc - 0.0005, xc + 0.0005, -0.0105, 0.0105, zc - 0.0004, zc + 0.00035)
        paint(ridge, "Att_Metal")
        parts.append(ridge)
    # hood around the window, at the front: two pillars 2.4 mm thick and a top bar 3.2 mm high
    w, top, x0, x1 = 0.0122, LENS_HEIGHT + 0.0122, 0.0115, 0.0205
    for side in (-1.0, 1.0):
        pillar = box(name + "_pillar", x0, x1, side * (w + 0.0004), side * (w + 0.0028), 0.0145, top)
        bevel(pillar, 0.0007, 1, 40.0)
        paint(pillar, "Att_Metal")
        parts.append(pillar)
    bar = prism(name + "_bar", [(-(w + 0.0028), top - 0.0006), (w + 0.0028, top - 0.0006), (w + 0.0028, top + 0.0012), (w + 0.0010, top + 0.0026), (-(w + 0.0010), top + 0.0026),
                                (-(w + 0.0028), top + 0.0012)], x0, x1)
    paint(bar, "Att_Metal")
    parts.append(bar)
    # window: the lens, thin, and its dot seen from the eye side, 1.1 mm across (1.7 mm before: 30 pixels with the bloom)
    lens = box(name + "_lens", 0.0150, 0.0160, -w - 0.0004, w + 0.0004, 0.0146, top - 0.0006)
    paint(lens, "Att_Glass")
    parts.append(lens)
    dot = cylinder(name + "_dot", 0.00055, (0.01485, 0.0, LENS_HEIGHT), (0.0149, 0.0, LENS_HEIGHT), sides=10)
    paint(dot, "Att_Dot")
    parts.append(dot)
    # brightness buttons on the left side, battery cap on the right
    for x in (-0.004, 0.006):
        button = box(name + "_button", x - 0.0035, x + 0.0035, -0.0141, -0.0126, 0.0096, 0.0130)
        paint(button, "Att_Polymer")
        parts.append(button)
    cap = cylinder(name + "_cap", 0.0032, (-0.013, 0.0126, 0.0075), (-0.013, 0.0140, 0.0075), sides=12)
    paint(cap, "Att_Steel")
    parts.append(cap)
    finish(name, parts, smooth=40.0)


PIECES = {"SM_SF_Att_Suppressor": suppressor, "SM_SF_Att_Grip": grip, "SM_SF_Att_RedDot": red_dot}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        print("usage: blender -b -P blender_lot22_weapons.py -- <output folder> [name ...]")
        return
    kit.OUT = args[0]
    os.makedirs(kit.OUT, exist_ok=True)
    for name in (args[1:] or list(PIECES)):
        PIECES[name](name)
        print("built", name)


if __name__ == "__main__":
    main()
