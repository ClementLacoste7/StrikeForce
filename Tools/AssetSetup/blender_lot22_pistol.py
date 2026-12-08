# Strike Force - Lot 22: the sidearm, modelled in Blender (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot22_pistol.py -- <output folder>
#
# A full size striker fired pistol in three pieces, each attached to the skeleton of the pistol of the template (whose own
# mesh is hidden): the animations, the hands and the muzzle socket stay what they are.
#   SM_SF_Pistol_Frame   frame, grip with its panels, trigger guard, trigger, rail, controls
#   SM_SF_Pistol_Slide   slide with its serrations, ejection port, sights, the muzzle of the barrel and the guide rod
#   SM_SF_Pistol_Mag     magazine: its body in the grip and its base plate
# Units: meters. X runs along the barrel toward the muzzle, Z is up. The origin is the top of the rear sight. The piece is
# drawn around what the template gives: the muzzle 19.6 cm ahead of the rear sight and 2.47 cm under the sight line (the
# muzzle socket), the back strap and the front strap of the grip where the hand of the first person animations closes.
# Materials (slots): Pistol_Slide (blued steel), Pistol_Frame (polymer), Pistol_Grip (textured panels), Pistol_Steel
# (barrel, controls). SF_KIT_PREVIEW=<folder>: pictures of the assembled pistol.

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
paint, cylinder = k20.paint, k20.cylinder
k20.COLORS.update({"Pistol_Slide": (0.05, 0.052, 0.058), "Pistol_Frame": (0.035, 0.035, 0.037), "Pistol_Grip": (0.02, 0.02, 0.021), "Pistol_Steel": (0.16, 0.16, 0.17)})
PREVIEW = os.environ.get("SF_KIT_PREVIEW", "")
BORE = -0.0247      # height of the axis of the barrel under the sight line
MUZZLE = 0.196      # the face of the muzzle, ahead of the rear sight


def side(name, profile, y0, y1):
    """A profile (x, z) drawn on the side of the weapon, given its thickness from y0 to y1"""
    n = len(profile)
    verts = [(x, y0, z) for x, z in profile] + [(x, y1, z) for x, z in profile]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mesh_object(name, verts, faces)


def frame():
    parts = []
    outline = [(0.186, -0.040), (0.186, -0.056), (0.100, -0.058), (0.046, -0.060), (0.050, -0.084), (0.036, -0.120), (0.019, -0.167), (-0.041, -0.157), (-0.041, -0.150),
               (-0.003, -0.084), (-0.012, -0.060), (-0.028, -0.046), (-0.022, -0.040)]
    body = side("frame", outline, -0.0145, 0.0145)
    guard = [box("guard", 0.048, 0.100, -0.008, 0.008, -0.093, -0.087), box("guard", 0.094, 0.100, -0.008, 0.008, -0.093, -0.057)]
    main = join([body] + guard, "frame")
    bevel(main, 0.0026, 2, 35.0)
    parts.append(paint(main, "Pistol_Frame"))
    # grip panels, a little proud, and the rail under the dust cover
    panel = [(0.036, -0.094), (0.027, -0.120), (0.012, -0.158), (-0.034, -0.150), (-0.004, -0.094)]
    for (y0, y1) in ((-0.0151, -0.0143), (0.0143, 0.0151)):
        parts.append(paint(side("panel", panel, y0, y1), "Pistol_Grip"))
    rail = [box("rail", x, x + 0.010, -0.011, 0.011, -0.0605, -0.0565) for x in (0.118, 0.138, 0.158)]
    parts.append(paint(join(rail, "rail"), "Pistol_Frame"))
    # trigger, slide stop, takedown lever, magazine catch
    steel = []
    trigger = box("trigger", -0.003, 0.003, -0.004, 0.004, -0.024, 0.0)
    bevel(trigger, 0.0012, 1, 50.0)
    trigger.rotation_euler = (0.0, math.radians(-14.0), 0.0)
    trigger.location = (0.061, 0.0, -0.0605)
    steel.append(trigger)
    steel.append(box("stop", 0.018, 0.046, 0.0143, 0.0162, -0.0455, -0.0415))
    steel.append(box("takedown", 0.074, 0.084, -0.0158, 0.0158, -0.050, -0.0465))
    steel.append(cylinder("catch", 0.0042, (0.040, 0.0140, -0.072), (0.040, 0.0166, -0.072), sides=10))
    bpy.ops.object.select_all(action="DESELECT")
    trigger.select_set(True)
    bpy.context.view_layer.objects.active = trigger
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    trigger.select_set(False)
    parts.append(paint(join(steel, "controls"), "Pistol_Steel"))
    return join(parts, "SM_SF_Pistol_Frame")


def slide():
    parts = []
    outline = [(-0.022, -0.040), (0.196, -0.040), (0.196, -0.008), (0.190, -0.004), (-0.018, -0.004), (-0.022, -0.009)]
    body = side("slide", outline, -0.0135, 0.0135)
    bevel(body, 0.0022, 2, 35.0)
    parts.append(paint(body, "Pistol_Slide"))
    # serrations at the rear and at the front, on both sides
    ribs = []
    for x0 in [-0.016 + 0.0052 * k for k in range(6)] + [0.150 + 0.0052 * k for k in range(5)]:
        for (y0, y1) in ((-0.0141, -0.0133), (0.0133, 0.0141)):
            # drawn around its own middle: it leans on itself, not around the origin of the weapon
            rib = box("rib", -0.0013, 0.0013, y0, y1, -0.013, 0.013)
            rib.rotation_euler = (0.0, math.radians(8.0), 0.0)
            rib.location = (x0 + 0.0013, 0.0, -0.023)
            ribs.append(rib)
    serrations = join(ribs, "serrations")
    bpy.ops.object.select_all(action="DESELECT")
    serrations.select_set(True)
    bpy.context.view_layer.objects.active = serrations
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    serrations.select_set(False)
    parts.append(paint(serrations, "Pistol_Slide"))
    steel = []
    # ejection port: the hood of the barrel shows through, on the top and the right side
    steel.append(box("hood", 0.066, 0.112, -0.0137, 0.004, -0.019, -0.0036))
    steel.append(cylinder("barrel", 0.0076, (0.170, 0.0, BORE), (MUZZLE + 0.003, 0.0, BORE), sides=16))
    steel.append(cylinder("rod", 0.0042, (0.186, 0.0, -0.0345), (MUZZLE + 0.0015, 0.0, -0.0345), sides=10))
    parts.append(paint(join(steel, "barrel"), "Pistol_Steel"))
    dark = [cylinder("bore", 0.0046, (MUZZLE + 0.0029, 0.0, BORE), (MUZZLE + 0.0034, 0.0, BORE), sides=12)]
    # sights: a rear notch 4 mm wide and a front post, their tops on the sight line
    dark += [box("rear", -0.017, -0.006, y0, y1, -0.0045, 0.0) for (y0, y1) in ((-0.0105, -0.002), (0.002, 0.0105))]
    dark.append(box("rear_base", -0.017, -0.006, -0.0105, 0.0105, -0.0045, -0.0028))
    dark.append(box("front", 0.176, 0.185, -0.0018, 0.0018, -0.0045, -0.0002))
    parts.append(paint(join(dark, "sights"), "Pistol_Frame"))
    return join(parts, "SM_SF_Pistol_Slide")


def magazine():
    parts = []
    body = side("mag_body", [(-0.034, -0.154), (0.013, -0.163), (0.038, -0.066), (-0.006, -0.066)], -0.0105, 0.0105)
    parts.append(paint(body, "Pistol_Steel"))
    plate = side("mag_plate", [(-0.044, -0.156), (0.023, -0.1675), (0.023, -0.176), (-0.044, -0.1645)], -0.0152, 0.0152)
    bevel(plate, 0.0018, 1, 40.0)
    parts.append(paint(plate, "Pistol_Frame"))
    return join(parts, "SM_SF_Pistol_Mag")


def render(objects):
    if not PREVIEW:
        return
    os.makedirs(PREVIEW, exist_ok=True)
    for m in bpy.data.materials:
        m.diffuse_color = k20.COLORS.get(m.name, (0.6, 0.6, 0.6)) + (1.0,)
        m.metallic = 0.7 if m.name in ("Pistol_Slide", "Pistol_Steel") else 0.0
        m.roughness = 0.4
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.show_specular_highlight = True
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 760
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.5, 0.5, 0.5)
    center = mathutils.Vector((0.085, 0.0, -0.085))
    for index, direction in enumerate(((0.0, -1.0, 0.0), (0.55, -0.75, 0.3), (-0.6, 0.7, 0.35))):
        data = bpy.data.cameras.new("cam")
        data.lens = 85.0
        data.clip_start = 0.005
        cam = bpy.data.objects.new("cam", data)
        scene.collection.objects.link(cam)
        cam.location = center + mathutils.Vector(direction).normalized() * 0.95
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        scene.render.filepath = os.path.join(PREVIEW, "pistol_%d.png" % index)
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        print("usage: blender -b -P blender_lot22_pistol.py -- <output folder>")
        return
    kit.OUT = args[0]
    os.makedirs(kit.OUT, exist_ok=True)
    kit.reset()
    pieces = [frame(), slide(), magazine()]
    for ob in pieces:
        shade(ob, 38.0)
        kit.uv_box(ob, 0.1)
    render(pieces)
    for ob in pieces:
        kit.export(ob.name, [ob])
        print("built", ob.name)


if __name__ == "__main__":
    main()
