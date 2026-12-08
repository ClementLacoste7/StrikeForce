"""
Lot 17: silhouettes of the AK47 and the AKS for the class screen, in the style of the other weapons (white on transparent,
512 x 192, muzzle to the right). Rendered from the prepared weapon meshes (blender_prepare_lot17.py), then framed with PIL:

    blender.exe -b --factory-startup --python Tools/AssetSetup/blender_lot17_weapon_icons.py -- <prepared folder> <ui data folder>
"""
import bpy, sys, os, math

argv = sys.argv[sys.argv.index("--") + 1:]
PREP, OUT = argv[0], argv[1]

for name, icon in (("SM_SF_AK47", "T_UI_Weapon_AK47"), ("SM_SF_AKS", "T_UI_Weapon_AKS")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(PREP, name + ".fbx"))
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "SINGLE"
    sc.display.shading.single_color = (1.0, 1.0, 1.0)
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 1536, 576
    sc.view_settings.view_transform = "Standard"
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.1
    # side view: from +X toward -X, the weapon lies along Y
    cam.location = (3.0, -0.18, 0.0)
    cam.rotation_euler = (math.radians(90), 0.0, math.radians(90))
    sc.camera = cam
    sc.render.filepath = os.path.join(OUT, "_" + icon + "_raw.png")
    bpy.ops.render.render(write_still=True)
print("LOT17 ICONS RENDERED")
