# Strike Force - Lot 22: imports the wall relief, the roofs, the glazing and the furniture of Quarry Outpost R4 (full editor)
#
#   Tools/Automation/run_editor.ps1 -Script .../Tools/AssetSetup/import_lot22_assets.py
# Prerequisite (outside Unreal):
#   blender -b --factory-startup -P Tools/AssetSetup/blender_lot22_kit.py -- <SF_KIT22_FBX>
# Environment: SF_REPORT (report file), SF_QUIT_EDITOR=1, SF_KIT22_FBX (default D:\StrikeForce_Storage\Work\Lot22\kit_fbx),
# SF_REIMPORT (comma separated mesh names imported again over the existing asset, or "all"), SF_REBUILD_MATERIALS=1 (the
# glass master is rebuilt in place).
#
# Uses the helpers of import_lot19_assets.py (same folder). Existing assets are left as they are unless named in SF_REIMPORT.

import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "import_lot22_assets.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
open(REPORT, "w", encoding="utf-8").close()
os.environ["SF_IMPORT_LIBRARY"] = "1"
os.environ["SF_REPORT"] = REPORT
import import_lot19_assets as L19  # noqa: E402

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
KIT_ROOT = L19.KIT_ROOT
MAT_DIR = KIT_ROOT + "/Materials"
KIT_FBX = os.environ.get("SF_KIT22_FBX", r"D:\StrikeForce_Storage\Work\Lot22\kit_fbx")
REIMPORT = [n for n in os.environ.get("SF_REIMPORT", "").split(",") if n]
REBUILD_MATERIALS = os.environ.get("SF_REBUILD_MATERIALS", "0") == "1"
log = L19.log

KIT = ["SM_R4_PlasterBreak_A", "SM_R4_PlasterBreak_B", "SM_R4_PlasterBreak_C", "SM_R4_Impacts_A", "SM_R4_Impacts_B", "SM_R4_Crack_A", "SM_R4_Crack_B",
       "SM_R4_RoofHatch", "SM_R4_RoofVent", "SM_R4_SolarPanels", "SM_R4_RoofTarp", "SM_R4_CampBed", "SM_R4_SteelDesk", "SM_R4_Locker", "SM_R4_Shelving",
       "SM_R4_FoldingTable", "SM_R4_FoldingChair", "SM_R4_Footlocker", "SM_R4_MapBoard", "SM_R4_Whiteboard", "SM_R4_RadioSet", "SM_R4_Monitors", "SM_R4_CableRun",
       "SM_R4_Extinguisher"] + ["SM_R4_BlockedWindow_%d" % w for w in (100, 160, 220)] + ["SM_R4_RoofShed_%d" % l for l in (600, 900, 1200)] \
    + ["SM_R4_Panes_%d" % w for w in range(80, 241, 20)] + ["SM_R4_PanesBroken_%d" % w for w in range(80, 241, 20)]
# translucent panes, and flat or thin geometry Nanite turns into noise: drawn as ordinary meshes
NOT_NANITE = ("SM_R4_Panes", "SM_R4_Crack", "SM_R4_Impacts", "SM_R4_RoofTarp", "SM_R4_CableRun", "SM_R4_MapBoard", "SM_R4_Whiteboard", "SM_R4_RadioSet", "SM_R4_Monitors",
              "SM_R4_CampBed", "SM_R4_RoofShed")

# new surfaces: instances of the Warehouse world aligned master (name, texture set, tile cm, scalars, vectors, physical material)
SURFACES = [
    # concrete blocks behind the render, and the bed of their joints
    # Lot 24: less paint, darker and greyer (Tools/AssetSetup/lot24_blockwork.py): the blocks read as a drawing before
    ("Blockwork", "WH:Concrete", 130, {"PaintAmount": 0.3, "DetailStrength": 1.0, "RoughnessAdd": 0.12, "MacroStrength": 0.9}, {"PaintColor": (0.10, 0.097, 0.092)}, L19.CON),
    ("Mortar_Dark", "WH:Concrete", 90, {"PaintAmount": 1.0, "DetailStrength": 0.5, "RoughnessAdd": 0.25, "MacroStrength": 0.2}, {"PaintColor": (0.035, 0.033, 0.03)}, L19.CON),
    ("Canvas_Olive", "WH:Concrete", 45, {"PaintAmount": 1.0, "DetailStrength": 0.75, "RoughnessAdd": 0.3, "MacroStrength": 0.35, "NormalStrength": 0.6}, {"PaintColor": (0.10, 0.115, 0.06)}, L19.WOOD),
    ("Fabric_Sand", "WH:Concrete", 40, {"PaintAmount": 1.0, "DetailStrength": 0.7, "RoughnessAdd": 0.3, "MacroStrength": 0.3, "NormalStrength": 0.5}, {"PaintColor": (0.36, 0.30, 0.19)}, L19.WOOD),
    ("Paper_White", "WH:Concrete", 70, {"PaintAmount": 1.0, "DetailStrength": 0.25, "RoughnessAdd": 0.2, "MacroStrength": 0.25, "NormalStrength": 0.1}, {"PaintColor": (0.52, 0.50, 0.43)}, L19.WOOD),
    ("Paint_Red", "WH:MetalPanels", 200, {"PaintAmount": 1.0, "DetailStrength": 0.4, "RoughnessAdd": -0.1, "MetallicScale": 0.0, "MacroStrength": 0.15}, {"PaintColor": (0.36, 0.022, 0.014)}, L19.MET),
    ("Paint_Blue", "WH:MetalPanels", 200, {"PaintAmount": 1.0, "DetailStrength": 0.4, "RoughnessAdd": -0.1, "MetallicScale": 0.0, "MacroStrength": 0.15}, {"PaintColor": (0.02, 0.06, 0.22)}, L19.MET),
    ("Solar_Cell", "WH:MetalPanels", 300, {"PaintAmount": 1.0, "DetailStrength": 0.15, "RoughnessAdd": -0.4, "MetallicScale": 0.0, "MacroStrength": 0.1, "NormalStrength": 0.1}, {"PaintColor": (0.012, 0.018, 0.05)}, L19.MET),
    ("Laminate_Grey", "WH:MetalPanels", 220, {"PaintAmount": 1.0, "DetailStrength": 0.35, "RoughnessAdd": 0.0, "MetallicScale": 0.0, "MacroStrength": 0.2, "NormalStrength": 0.2}, {"PaintColor": (0.20, 0.205, 0.21)}, L19.WOOD),
]
# the render of the relief pieces when the builder gives them no wall: the grey wall of the kit
WALL_RENDER = ("Wall_Render", {"StreakLength": 190.0, "DetailStrength": 0.6, "DamageThreshold": 0.74}, {"PaintColor": (0.21, 0.21, 0.20)}, {})


def build_glass():
    """Dirty window pane: translucent, lit, seen from both sides. Dust in clouds and specks from two noises of the world
    position: clear enough in its clean places to see who stands behind it, never a blind sheet"""
    mat, created = L19.load_or_create(MAT_DIR, "M_R4_GlassPane", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        if not REBUILD_MATERIALS:
            return mat
        mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    mat.set_editor_property("two_sided", True)
    g = L19.Graph(mat)
    clouds = g.node(unreal.MaterialExpressionNoise, scale=0.02, levels=3, noise_function=unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_TEX, turbulence=False, output_min=0.0, output_max=1.0)
    specks = g.node(unreal.MaterialExpressionNoise, scale=0.35, levels=2, noise_function=unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_TEX, turbulence=True, output_min=0.0, output_max=1.0)
    dirt = g.saturate(g.add(g.mul(g.sub(clouds, g.scalar("DirtStart", 0.38, "Dirt")), g.scalar("DirtSharpness", 2.4, "Dirt")), g.mul(specks, g.scalar("SpeckStrength", 0.22, "Dirt"))))
    g.output(g.mul(g.vector("DustColor", L19.lc(0.16, 0.145, 0.115)), g.add(g.const(0.35), dirt)), MP.MP_BASE_COLOR)
    g.output(g.add(g.scalar("ClearOpacity", 0.1, "Dirt"), g.mul(dirt, g.scalar("DirtOpacity", 0.42, "Dirt"))), MP.MP_OPACITY)
    g.output(g.add(g.const(0.07), g.mul(dirt, g.const(0.6))), MP.MP_ROUGHNESS)
    g.output(g.const(0.0), MP.MP_METALLIC)
    g.output(g.const(0.5), MP.MP_SPECULAR)
    mel.recompile_material(mat)
    L19.counts["materials"] += 1
    log("%s M_R4_GlassPane" % ("created" if created else "rebuilt"))
    return mat


def build_surfaces():
    surface_master = eal.load_asset("/Game/Environment/Warehouse/Materials/M_WH_Surface")
    for (name, key, tile, scalars, vectors, pm) in SURFACES:
        tex = L19.surface_textures(key, {})
        values = {"TileSize": tile, "MeanLuminance": 0.105 if key == "WH:Concrete" else 0.1}
        values.update(scalars)
        L19.make_instance(MAT_DIR, "MI_R4_" + name, surface_master, {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}, values, vectors, pm=pm)
    wall = eal.load_asset(MAT_DIR + "/M_R4_Wall")
    name, scalars, vectors, switches = WALL_RENDER
    L19.make_instance(MAT_DIR, "MI_R4_" + name, wall, {}, scalars, vectors, switches, L19.CON)
    emissive = eal.load_asset(MAT_DIR + "/M_R4_Emissive")
    # a screen in a room: seen, without lighting the room
    L19.make_instance(MAT_DIR, "MI_R4_Screen_Glow", emissive, {}, {"Strength": 2.2}, {"Color": (0.16, 0.55, 0.5)}, pm=None)
    glass = build_glass()
    L19.make_instance(MAT_DIR, "MI_R4_Glass_Pane", glass, {}, {"ClearOpacity": 0.13, "DirtOpacity": 0.55, "DirtStart": 0.33}, {}, pm=None)
    eal.save_directory(MAT_DIR, only_if_is_dirty=True, recursive=True)


def steps():
    L19.sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    log("Surfaces (Lot 22)")
    build_surfaces()
    yield
    log("Kit meshes (Lot 22)")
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
