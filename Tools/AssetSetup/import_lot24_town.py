# Strike Force - Lot 24: imports the pieces, the surfaces and the signs of Varnovo (full editor)
#
#   Tools/Automation/run_editor.ps1 -Script .../Tools/AssetSetup/import_lot24_town.py
# Prerequisites (outside Unreal):
#   blender -b --factory-startup -P Tools/AssetSetup/blender_lot24_town.py -- <SF_TOWN_FBX>
#   python Tools/AssetSetup/make_lot24_town_textures.py <SF_TOWN_TEX>
# Environment: SF_REPORT, SF_QUIT_EDITOR=1, SF_TOWN_FBX (default D:\StrikeForce_Storage\Work\Lot24\town_fbx),
# SF_TOWN_TEX (default D:\StrikeForce_Storage\Work\Lot24\town_tex), SF_REIMPORT (mesh or texture names imported again, or
# "all").
#
#   /Game/Environment/Town/Meshes     SM_Town_* (blender_lot24_town.py), material slots named after MI_R4_<name>
#   /Game/Environment/Town/Textures   T_Town_Snow, _Slush, _Cobble, _Facade (_D, _N, _ORM), generated
#   /Game/Environment/R4Kit/Materials MI_R4_Snow_Dirty, _Slush, _Mud_Town, _Cobble, _Facade_Block (the generated textures on the
#                                     world aligned surface master of the Warehouse pack), MI_R4_CarPaint_* (five
#                                     colours), _Paint_Green, _Bronze, _Wood_Varnish, _Fabric_Brown, _Fabric_Blue
#   /Game/Environment/R4Kit/Textures  T_R4_Sign_Produkty, _Apteka, _Bar, _Hleb, _Street and their decals
#                                     MI_R4_Decal_Sign_* (the builder of R4 lays the signs by that name)

import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "import_lot24_town.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
open(REPORT, "w", encoding="utf-8").close()
os.environ["SF_IMPORT_LIBRARY"] = "1"
os.environ["SF_REPORT"] = REPORT
import import_lot19_assets as L19  # noqa: E402

eal = unreal.EditorAssetLibrary
log = L19.log
KIT_ROOT = L19.KIT_ROOT
MAT_DIR = KIT_ROOT + "/Materials"
TOWN = "/Game/Environment/Town"
TOWN_FBX = os.environ.get("SF_TOWN_FBX", r"D:\StrikeForce_Storage\Work\Lot24\town_fbx")
TOWN_TEX = os.environ.get("SF_TOWN_TEX", r"D:\StrikeForce_Storage\Work\Lot24\town_tex")
REIMPORT = [n for n in os.environ.get("SF_REIMPORT", "").split(",") if n]

MESHES = ["SM_Town_Car", "SM_Town_CarWreck", "SM_Town_Kiosk", "SM_Town_BusShelter", "SM_Town_Monument", "SM_Town_Bench", "SM_Town_BareTree_A",
          "SM_Town_BareTree_B", "SM_Town_SnowPile_A", "SM_Town_SnowPile_B", "SM_Town_SnowPile_C", "SM_Town_Playground", "SM_Town_Dumpster",
          "SM_Town_LowFence", "SM_Town_StreetSign", "SM_Town_GarageDoors", "SM_Town_GarageDoorsOpen", "SM_Town_Balcony", "SM_Town_Sofa", "SM_Town_Bed",
          "SM_Town_Wardrobe", "SM_Town_KitchenUnit", "SM_Town_WoodTable", "SM_Town_WoodChair", "SM_Town_TV", "SM_Town_Radiator", "SM_Town_Fridge"]
# thin or open geometry Nanite turns into noise: ordinary meshes
# Lot 24, cycle 17: the saloon has translucent glass (Nanite takes only opaque and masked materials); the wreck shares
# the prefix and goes with it, a few thousand triangles
NOT_NANITE = ("SM_Town_BareTree", "SM_Town_LowFence", "SM_Town_StreetSign", "SM_Town_Playground", "SM_Town_BusShelter", "SM_Town_Kiosk", "SM_Town_Radiator",
              "SM_Town_Car")
TEXTURE_SETS = ["T_Town_Snow", "T_Town_Slush", "T_Town_Mud", "T_Town_Cobble", "T_Town_Facade"]
# Lot 24, cycle 17: material slots renamed in Blender. A reimport over an existing mesh keeps the old slot names, and the
# new material takes the slot of the one that left (the glass of the saloon, Glass_Car, came in as Glass_Dirty and took
# the opaque glass): the slot is renamed here (its imported name is read only from Python and stays Glass_Dirty)
RENAMED_SLOTS = {"SM_Town_Car": {"Glass_Dirty": "Glass_Car"}}
SIGNS = {"Produkty": "T_Town_Sign_Produkty", "Apteka": "T_Town_Sign_Apteka", "Bar": "T_Town_Sign_Bar", "Hleb": "T_Town_Sign_Hleb", "Street": "T_Town_Sign_Street"}

# instances of the world aligned surface master: (name, texture set, tile cm, scalars, vectors, physical material)
GENERATED = [
    # the snow of the end of winter is grey, not white: the texture is darkened by its tint (seen in game at 0.73, it
    # burned white under the overcast sky)
    ("Snow_Dirty", "T_Town_Snow", 260, {"MeanLuminance": 0.73, "MacroStrength": 0.2, "NormalStrength": 1.0}, {"Tint": (0.66, 0.67, 0.7)}, L19.CON),
    # the heaps pushed by the ploughs: darker, coarser grain, stronger relief (with the snow of the ground they read
    # as white cushions under the flat light of the overcast)
    # Lot 24, cycle 9: still white in the first person views at 0.52 (a heap of the end of winter is grey with grit)
    ("Snow_Pile", "T_Town_Snow", 140, {"MeanLuminance": 0.73, "MacroStrength": 0.55, "NormalStrength": 2.0, "DetailStrength": 1.0, "RoughnessAdd": 0.05},
     {"Tint": (0.37, 0.365, 0.36)}, L19.CON),
    ("Mud_Town", "T_Town_Mud", 380, {"MeanLuminance": 0.13, "MacroStrength": 0.2, "NormalStrength": 0.9}, {}, L19.CON),
    ("Slush", "T_Town_Slush", 420, {"MeanLuminance": 0.18, "MacroStrength": 0.15, "NormalStrength": 0.8}, {}, L19.CON),
    ("Cobble", "T_Town_Cobble", 220, {"MeanLuminance": 0.27, "MacroStrength": 0.15, "NormalStrength": 1.0}, {}, L19.CON),
    ("Facade_Block", "T_Town_Facade", 280, {"MeanLuminance": 0.45, "MacroStrength": 0.1, "NormalStrength": 0.7, "TileAspect": 360.0 / 280.0}, {}, L19.CON),
]
PAINT = {"PaintAmount": 1.0, "DetailStrength": 0.4, "RoughnessAdd": -0.12, "MetallicScale": 0.0, "MacroStrength": 0.2}
# Lot 24, cycle 9: the cars of the town are old and parked through the winter. Glossy and saturated (red 0.30, blue 0.17)
# they read as toys in the films and the first person views (review of the cycle 6): faded colours, matt, the wear of the
# panels stronger. The kiosk and some garage doors take the same paints
PAINT_CAR = {"PaintAmount": 1.0, "DetailStrength": 0.75, "RoughnessAdd": 0.08, "MetallicScale": 0.0, "MacroStrength": 0.4}
PAINTED = [
    ("CarPaint_Red", "WH:MetalPanels", 200, PAINT_CAR, {"PaintColor": (0.17, 0.045, 0.03)}, L19.MET),
    ("CarPaint_Blue", "WH:MetalPanels", 200, PAINT_CAR, {"PaintColor": (0.04, 0.06, 0.09)}, L19.MET),
    ("CarPaint_Beige", "WH:MetalPanels", 200, PAINT_CAR, {"PaintColor": (0.27, 0.24, 0.17)}, L19.MET),
    ("CarPaint_Green", "WH:MetalPanels", 200, PAINT_CAR, {"PaintColor": (0.05, 0.085, 0.06)}, L19.MET),
    ("CarPaint_White", "WH:MetalPanels", 200, PAINT_CAR, {"PaintColor": (0.38, 0.38, 0.36)}, L19.MET),
    ("Paint_Green", "WH:MetalPanels", 200, PAINT, {"PaintColor": (0.03, 0.11, 0.05)}, L19.MET),
    ("Bronze", "WH:MetalPanels", 160, {"PaintAmount": 1.0, "DetailStrength": 0.7, "RoughnessAdd": -0.05, "MetallicScale": 0.0, "MetallicAdd": 0.75,
                                       "MacroStrength": 0.3}, {"PaintColor": (0.16, 0.115, 0.06)}, L19.MET),
    ("Wood_Varnish", "WH:MetalPanels", 120, {"PaintAmount": 1.0, "DetailStrength": 0.55, "RoughnessAdd": 0.0, "MetallicScale": 0.0, "MacroStrength": 0.25},
     {"PaintColor": (0.13, 0.06, 0.025)}, L19.WOOD),
    ("Fabric_Brown", "WH:Concrete", 40, {"PaintAmount": 1.0, "DetailStrength": 0.7, "RoughnessAdd": 0.3, "MacroStrength": 0.3, "NormalStrength": 0.5},
     {"PaintColor": (0.12, 0.075, 0.045)}, L19.WOOD),
    ("Fabric_Blue", "WH:Concrete", 40, {"PaintAmount": 1.0, "DetailStrength": 0.7, "RoughnessAdd": 0.3, "MacroStrength": 0.3, "NormalStrength": 0.5},
     {"PaintColor": (0.05, 0.08, 0.16)}, L19.WOOD),
]


def import_texture(name, folder, kind):
    source = os.path.join(TOWN_TEX, name + ".png")
    path = folder + "/" + (kind[1] if isinstance(kind, tuple) else name)
    target = path.split("/")[-1]
    if not os.path.exists(source):
        log("ERROR missing file %s" % source)
        return None
    if not eal.does_asset_exist(path) or target in REIMPORT or name in REIMPORT or "all" in REIMPORT:
        L19.import_task(source, folder, target)
    texture = eal.load_asset(path)
    if texture is None:
        log("ERROR texture %s not imported" % target)
        return None
    mode = kind[0] if isinstance(kind, tuple) else kind
    if mode == "N":
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    elif mode == "ORM":
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    else:
        texture.set_editor_property("srgb", True)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    eal.save_loaded_asset(texture, only_if_is_dirty=False)
    return texture


def build_surfaces():
    master = eal.load_asset("/Game/Environment/Warehouse/Materials/M_WH_Surface")
    sets = {}
    for name in TEXTURE_SETS:
        sets[name] = {s: import_texture("%s_%s" % (name, s), TOWN + "/Textures", s) for s in ("D", "N", "ORM")}
    for (name, key, tile, scalars, vectors, pm) in GENERATED:
        tex = sets[key]
        values = {"TileSize": tile, "PaintAmount": 0.0}
        values.update(scalars)
        L19.make_instance(MAT_DIR, "MI_R4_" + name, master, {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}, values, vectors, pm=pm)
        log("surface MI_R4_%s (%s, tile %d cm)" % (name, key, tile))
    for (name, key, tile, scalars, vectors, pm) in PAINTED:
        tex = L19.surface_textures(key, {})
        values = {"TileSize": tile, "MeanLuminance": 0.105 if key == "WH:Concrete" else 0.1}
        values.update(scalars)
        L19.make_instance(MAT_DIR, "MI_R4_" + name, master, {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}, values, vectors, pm=pm)
        log("surface MI_R4_%s" % name)
    # Lot 24, cycle 17: the glass of the saloon, the dirty translucent pane of the kit (M_R4_GlassPane, Lot 22) darker
    # and less clear than a window: its seats show through, the sky still lies on it
    glass = eal.load_asset(MAT_DIR + "/M_R4_GlassPane")
    if glass:
        L19.make_instance(MAT_DIR, "MI_R4_Glass_Car", glass, {}, {"ClearOpacity": 0.34, "DirtOpacity": 0.4, "DirtStart": 0.45}, {"DustColor": (0.07, 0.07, 0.065)}, pm=None)
        log("glass MI_R4_Glass_Car")
    else:
        log("ERROR no master M_R4_GlassPane for MI_R4_Glass_Car")
    eal.save_directory(MAT_DIR, only_if_is_dirty=True, recursive=True)


def build_signs():
    master = eal.load_asset(MAT_DIR + "/M_R4_Decal")
    if master is None:
        log("ERROR no decal master M_R4_Decal")
        return
    for name, source_name in SIGNS.items():
        texture = import_texture(source_name, KIT_ROOT + "/Textures", ("D", "T_R4_Sign_" + name))
        if texture is None:
            continue
        L19.make_instance(MAT_DIR + "/Decals", "MI_R4_Decal_Sign_" + name, master, {"DecalMap": texture}, {"Roughness": 0.55, "FadeStart": 0.6}, {}, {"UseNormalMap": False})
        log("sign MI_R4_Decal_Sign_%s" % name)
    eal.save_directory(MAT_DIR + "/Decals", only_if_is_dirty=True, recursive=True)


def steps():
    L19.sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    log("Surfaces (Lot 24)")
    build_surfaces()
    yield
    log("Signs (Lot 24)")
    build_signs()
    yield
    log("Town meshes (Lot 24)")
    for name in MESHES:
        fbx = os.path.join(TOWN_FBX, name + ".fbx")
        folder = TOWN + "/Meshes"
        path = folder + "/" + name
        if not os.path.exists(fbx):
            log("ERROR missing file %s" % fbx)
            continue
        if not eal.does_asset_exist(path) or name in REIMPORT or "all" in REIMPORT:
            # Blender writes meters with a unit scale the legacy importer ignores: x100 (UCX collisions follow)
            L19.import_task(fbx, folder, name, L19.fbx_options(True, 100.0))
            L19.counts["meshes"] += 1
        mesh = eal.load_asset(path)
        if mesh is None:
            log("ERROR town mesh %s not imported" % name)
            continue
        for old, new in RENAMED_SLOTS.get(name, {}).items():
            statics = mesh.get_editor_property("static_materials")
            names = [str(m.get_editor_property("material_slot_name")) for m in statics]
            if old in names and new not in names:
                index = names.index(old)
                slot = statics[index]
                slot.set_editor_property("material_slot_name", new)
                statics[index] = slot
                mesh.set_editor_property("static_materials", statics)
                log("  %s: slot %d renamed %s -> %s" % (name, index, old, new))
        slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
        mis = [eal.load_asset(MAT_DIR + "/MI_R4_" + slot) for slot in slots]
        missing = [slot for slot, m in zip(slots, mis) if m is None]
        if missing:
            log("ERROR %s: no instance MI_R4_ for the slots %s" % (name, missing))
            continue
        for index, m in enumerate(mis):
            mesh.set_material(index, m)
        body = mesh.get_editor_property("body_setup")
        agg = body.get_editor_property("agg_geom") if body else None
        n_convex = len(agg.get_editor_property("convex_elems")) if agg else -1
        summary = L19.setup_mesh(mesh, "simple", mis[0], keep_custom=True)
        if name.startswith(NOT_NANITE):
            nanite = L19.sme.get_nanite_settings(mesh)
            nanite.set_editor_property("enabled", False)
            L19.sme.set_nanite_settings(mesh, nanite, True)
        bounds = mesh.get_bounds()
        log("  %-26s %s, %d UCX convex pieces, slots %s, size %.0f x %.0f x %.0f cm" % (name, summary, n_convex, slots, bounds.box_extent.x * 2, bounds.box_extent.y * 2,
                                                                                     bounds.box_extent.z * 2))
        eal.save_loaded_asset(mesh, only_if_is_dirty=False)
        yield
    eal.save_directory(TOWN, only_if_is_dirty=True, recursive=True)
    log("Summary: %s" % L19.counts)


runner = {"tick": 0, "handle": None, "steps": None, "busy": False}


def finish():
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    log("Done")
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


def on_tick(delta_time):
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        runner["tick"] += 1
        if runner["tick"] < 30:
            return
        if runner["steps"] is None:
            runner["steps"] = steps()
        next(runner["steps"])
    except StopIteration:
        finish()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
        finish()
    finally:
        runner["busy"] = False


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
