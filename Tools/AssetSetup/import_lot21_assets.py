# Strike Force - Lot 21: imports the architecture and site pieces of Quarry Outpost R4 (runs in the full editor)
#
#   Tools/Automation/run_editor.ps1 -Script .../Tools/AssetSetup/import_lot21_assets.py
# Prerequisite (outside Unreal):
#   blender -b --factory-startup -P Tools/AssetSetup/blender_lot21_kit.py -- <SF_KIT21_FBX>
# Environment: SF_REPORT (report file), SF_QUIT_EDITOR=1, SF_KIT21_FBX (default D:\StrikeForce_Storage\Work\Lot21\kit_fbx),
# SF_REIMPORT (comma separated mesh names imported again over the existing asset, or "all").
#
# Uses the helpers of import_lot19_assets.py (same folder). Existing assets are left as they are unless named in SF_REIMPORT.

import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot21", "import_lot21_assets.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
open(REPORT, "w", encoding="utf-8").close()
os.environ["SF_IMPORT_LIBRARY"] = "1"
os.environ["SF_REPORT"] = REPORT
import import_lot19_assets as L19  # noqa: E402

eal = unreal.EditorAssetLibrary
KIT_ROOT = L19.KIT_ROOT
MAT_DIR = KIT_ROOT + "/Materials"
KIT_FBX = os.environ.get("SF_KIT21_FBX", r"D:\StrikeForce_Storage\Work\Lot21\kit_fbx")
REIMPORT = [n for n in os.environ.get("SF_REIMPORT", "").split(",") if n]
log = L19.log

# every piece carries slots named after its instances (MI_R4_<slot name>). Collision: the UCX pieces of the file when it
# has some, none otherwise (facade pieces flat against a wall, cables, plants)
KIT = ["SM_R4_Cornice", "SM_R4_CornerTrim", "SM_R4_Pilaster", "SM_R4_Downpipe_1", "SM_R4_Downpipe_2", "SM_R4_CeilingBeam", "SM_R4_PipeRun", "SM_R4_UtilityPole",
       "SM_R4_UtilityPoleTransformer", "SM_R4_CableSpan", "SM_R4_CableSingle", "SM_R4_DryGrass_A", "SM_R4_DryGrass_B", "SM_R4_DryGrass_C", "SM_R4_DeadBush",
       "SM_R4_RubblePile", "SM_R4_TrashHeap", "SM_R4_Scaffold"] + ["SM_R4_Window_%d" % w for w in range(80, 241, 20)] + ["SM_R4_DoorFrame_%d" % w for w in range(100, 241, 20)]
# thin geometry (blades, twigs, wires): drawn as ordinary meshes, Nanite turns it into noise
NOT_NANITE = ("SM_R4_DryGrass", "SM_R4_DeadBush", "SM_R4_CableSpan", "SM_R4_CableSingle")

# new surfaces: instances of the Warehouse world aligned master (name, texture set, tile cm, scalars, vectors, physical material)
SURFACES = [
    # what is left of a window pane: dark, smooth, it reflects the sky
    ("Glass_Dirty", "WH:MetalPanels", 400, {"PaintAmount": 1.0, "DetailStrength": 0.25, "RoughnessAdd": -0.42, "MetallicScale": 0.0, "MacroStrength": 0.1, "NormalStrength": 0.1},
     {"PaintColor": (0.016, 0.02, 0.024)}, None),
    ("DryGrass", "WH:Concrete", 40, {"PaintAmount": 1.0, "DetailStrength": 0.5, "RoughnessAdd": 0.25, "MacroStrength": 0.35, "NormalStrength": 0.2}, {"PaintColor": (0.34, 0.27, 0.13)}, None),
    ("DeadWood", "Q:WoodPlank_1", 60, {"MacroStrength": 0.2, "MetallicScale": 0.0, "RoughnessAdd": 0.15}, {"Tint": (0.6, 0.56, 0.52)}, L19.WOOD),
    ("Cardboard", "WH:Concrete", 90, {"PaintAmount": 1.0, "DetailStrength": 0.6, "RoughnessAdd": 0.2, "MacroStrength": 0.2}, {"PaintColor": (0.26, 0.19, 0.11)}, L19.WOOD),
    ("Trash_Bag", "WH:MetalPanels", 300, {"PaintAmount": 1.0, "DetailStrength": 0.2, "RoughnessAdd": -0.28, "MetallicScale": 0.0, "NormalStrength": 0.15}, {"PaintColor": (0.012, 0.012, 0.014)}, None),
]


def build_surfaces():
    surface_master = eal.load_asset("/Game/Environment/Warehouse/Materials/M_WH_Surface")
    for (name, key, tile, scalars, vectors, pm) in SURFACES:
        tex = L19.surface_textures(key, {})
        values = {"TileSize": tile, "MeanLuminance": 0.105 if key == "WH:Concrete" else 0.1}
        values.update(scalars)
        L19.make_instance(MAT_DIR, "MI_R4_" + name, surface_master, {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}, values, vectors, pm=pm)
    eal.save_directory(MAT_DIR, only_if_is_dirty=True, recursive=True)


def steps():
    L19.sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    log("Surfaces (Lot 21)")
    build_surfaces()
    yield
    log("Kit meshes (Lot 21)")
    for name in KIT:
        fbx = os.path.join(KIT_FBX, name + ".fbx")
        folder = KIT_ROOT + "/Meshes"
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
            log("ERROR kit mesh %s not imported" % name)
            continue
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
        log("  %-30s %s, %d UCX convex pieces, slots %s" % (name, summary, n_convex, slots))
        eal.save_loaded_asset(mesh, only_if_is_dirty=False)
        yield
    eal.save_directory(KIT_ROOT, only_if_is_dirty=True, recursive=True)
    log("Summary: %s" % L19.counts)


runner = {"tick": 0, "handle": None, "steps": None, "busy": False}


def finish():
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    log("Done")
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["busy"] or runner["tick"] < 30 or runner["tick"] % 20:
        return
    runner["busy"] = True
    try:
        if runner["steps"] is None:
            # the legacy FBX importer honors the import options (combine, Nanite, scale)
            unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
            runner["steps"] = steps()
        next(runner["steps"])
    except StopIteration:
        finish()
    except Exception:
        log("EXCEPTION " + traceback.format_exc())
        finish()
    finally:
        runner["busy"] = False


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
