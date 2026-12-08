# Strike Force - Lot 22: imports the weapon attachments modelled in Blender and makes their materials (full editor,
# Tools/Automation/run_editor.ps1).
#
#   /Game/Weapons/Shared/Attachments             SM_SF_Att_Suppressor, SM_SF_Att_Grip, SM_SF_Att_RedDot
#   /Game/Weapons/Shared/Attachments/Source      the same pieces as the FBX gives them (<name>_Source)
#   /Game/Weapons/Shared/Attachments/Materials   M_SF_Att_Metal (dark parkerized steel), M_SF_Att_Steel (bare steel of the
#                                                screws), M_SF_Att_Polymer, M_SF_Att_Glass (lens of the sight, tinted and
#                                                nearly clear), M_SF_Att_Dot (the dot of the sight, unlit)
# Each mesh carries slots named after its materials: Att_Metal takes M_SF_Att_Metal, and so on.
# Prerequisite (outside Unreal):
#   blender -b --factory-startup -P Tools/AssetSetup/blender_lot22_weapons.py -- <SF_WEAPONS22_FBX>
# Environment: SF_REPORT (report file), SF_WEAPONS22_FBX (default D:\StrikeForce_Storage\Work\Lot22\weapons_fbx),
# SF_REIMPORT (mesh names imported again over the existing asset, or "all")
import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "import_lot22_weapons.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
os.environ["SF_IMPORT_LIBRARY"] = "1"
from setup_weapon_feel_assets import Graph, lc  # noqa: E402

FBX = os.environ.get("SF_WEAPONS22_FBX", r"D:\StrikeForce_Storage\Work\Lot22\weapons_fbx")
PISTOL_FBX = os.environ.get("SF_PISTOL22_FBX", r"D:\StrikeForce_Storage\Work\Lot22\pistol_fbx")
REIMPORT = [n for n in os.environ.get("SF_REIMPORT", "").split(",") if n]
ROOT = "/Game/Weapons/Shared/Attachments"
MATERIALS = ROOT + "/Materials"
MESHES = ["SM_SF_Att_Suppressor", "SM_SF_Att_Grip", "SM_SF_Att_RedDot"]
# the sidearm modelled in three pieces (Tools/AssetSetup/blender_lot22_pistol.py), beside the mesh it replaces
PISTOL_ROOT = "/Game/Weapons/Pistol/Meshes"
PISTOL_MESHES = ["SM_SF_Pistol_Frame", "SM_SF_Pistol_Slide", "SM_SF_Pistol_Mag"]
# what the kill streaks show in the sky (Tools/AssetSetup/blender_lot22_streaks.py)
STREAK_FBX = os.environ.get("SF_STREAKS22_FBX", r"D:\StrikeForce_Storage\Work\Lot22\streaks_fbx")
STREAK_ROOT = "/Game/Weapons/Shared/Streaks"
STREAK_MESHES = ["SM_SF_StrikeAircraft", "SM_SF_Bomb", "SM_SF_Drone"]
tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot22Weapons] " + str(text))


def fresh(name, folder=None):
    folder = folder or MATERIALS
    path = folder + "/" + name
    mat = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    # one call leaves nodes behind in a large graph: until none is left
    for _ in range(8):
        if mel.get_num_material_expressions(mat) == 0:
            break
        mel.delete_all_material_expressions(mat)
    return mat


def kept(name, folder=None):
    """The material as it is when it exists already (SF_REBUILD_MATERIALS=1 builds every material again)"""
    path = (folder or MATERIALS) + "/" + name
    if os.environ.get("SF_REBUILD_MATERIALS", "0") != "1" and eal.does_asset_exist(path):
        return eal.load_asset(path)
    return None


def solid(name, color, metallic, roughness, specular=0.5, folder=None, instanced=False):
    """Plain surface: a color, how metallic and how rough. instanced: also drawn on instanced meshes (the packaged game
    cannot add that use by itself)"""
    mat = kept(name, folder)
    if mat:
        return mat
    mat = fresh(name, folder)
    g = Graph(mat)
    mel.connect_material_property(g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(*color)), "", MP.MP_BASE_COLOR)
    mel.connect_material_property(g.const(metallic), "", MP.MP_METALLIC)
    mel.connect_material_property(g.const(roughness), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(g.const(specular), "", MP.MP_SPECULAR)
    if instanced:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material %s: color %s, metallic %.2f, roughness %.2f" % (name, color, metallic, roughness))
    return mat


def build_materials():
    out = {"Att_Metal": solid("M_SF_Att_Metal", (0.030, 0.031, 0.034), 0.85, 0.40),
           "Att_Steel": solid("M_SF_Att_Steel", (0.20, 0.20, 0.21), 1.0, 0.32),
           "Att_Polymer": solid("M_SF_Att_Polymer", (0.018, 0.018, 0.019), 0.0, 0.62, 0.35)}
    # lens: nearly clear, a cold tint, a sharp reflection
    glass = kept("M_SF_Att_Glass")
    if not glass:
        glass = fresh("M_SF_Att_Glass")
        glass.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        glass.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        glass.set_editor_property("two_sided", True)
        g = Graph(glass)
        mel.connect_material_property(g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(0.03, 0.07, 0.09)), "", MP.MP_BASE_COLOR)
        mel.connect_material_property(g.const(0.12), "", MP.MP_OPACITY)
        mel.connect_material_property(g.const(0.06), "", MP.MP_ROUGHNESS)
        mel.connect_material_property(g.const(0.0), "", MP.MP_METALLIC)
        mel.recompile_material(glass)
        eal.save_loaded_asset(glass, False)
    out["Att_Glass"] = glass
    # dot: its own light, whatever the light of the place
    dot = kept("M_SF_Att_Dot")
    if not dot:
        dot = fresh("M_SF_Att_Dot")
        dot.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        g = Graph(dot)
        mel.connect_material_property(g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(40.0, 1.6, 0.6)), "", MP.MP_EMISSIVE_COLOR)
        mel.recompile_material(dot)
        eal.save_loaded_asset(dot, False)
    out["Att_Dot"] = dot
    log("materials M_SF_Att_Glass (translucent) and M_SF_Att_Dot (unlit)")
    # the sidearm
    folder = "/Game/Weapons/Pistol/Materials"
    out["Pistol_Slide"] = solid("M_SF_Pistol_Slide", (0.034, 0.036, 0.04), 0.9, 0.36, folder=folder)
    out["Pistol_Frame"] = solid("M_SF_Pistol_Frame", (0.02, 0.02, 0.021), 0.0, 0.58, 0.35, folder=folder)
    out["Pistol_Grip"] = solid("M_SF_Pistol_Grip", (0.011, 0.011, 0.012), 0.0, 0.86, 0.25, folder=folder)
    out["Pistol_Steel"] = solid("M_SF_Pistol_Steel", (0.13, 0.13, 0.14), 1.0, 0.3, folder=folder)
    # the aircraft of the streaks: matt grey paint, dark parts, a canopy that shines
    folder = "/Game/Weapons/Shared/Streaks"
    out["Aircraft_Grey"] = solid("M_SF_Aircraft_Grey", (0.16, 0.17, 0.18), 0.3, 0.55, folder=folder)
    out["Aircraft_Dark"] = solid("M_SF_Aircraft_Dark", (0.03, 0.03, 0.032), 0.2, 0.6, folder=folder, instanced=True)
    out["Aircraft_Canopy"] = solid("M_SF_Aircraft_Canopy", (0.012, 0.016, 0.02), 0.0, 0.12, folder=folder)
    # what draws nothing: the mesh of a weapon remodelled as parts (AShooterWeapon::bHideWeaponMesh)
    if kept("M_SF_Hidden", "/Game/Weapons/Shared/Materials"):
        return out
    hidden = fresh("M_SF_Hidden", "/Game/Weapons/Shared/Materials")
    hidden.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    usage_ok = mel.set_material_usage(hidden, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    g = Graph(hidden)
    mel.connect_material_property(g.const(0.0), "", MP.MP_OPACITY_MASK)
    mel.connect_material_property(g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(0.0, 0.0, 0.0)), "", MP.MP_BASE_COLOR)
    mel.recompile_material(hidden)
    eal.save_loaded_asset(hidden, False)
    log("material M_SF_Hidden (masked, nothing drawn), skeletal usage %s" % (usage_ok,))
    return out


def fbx_options():
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    data = ui.get_editor_property("static_mesh_import_data")
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("auto_generate_collision", False)
    data.set_editor_property("generate_lightmap_u_vs", False)
    data.set_editor_property("build_nanite", False)
    data.set_editor_property("remove_degenerates", True)
    data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    data.set_editor_property("convert_scene", True)
    # Blender writes meters with a unit scale the importer ignores
    data.set_editor_property("import_uniform_scale", 100.0)
    return ui


def assign(mesh, materials, name):
    slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
    for index, slot in enumerate(slots):
        if slot in materials:
            mesh.set_material(index, materials[slot])
        else:
            log("ERROR %s: no material for the slot %s" % (name, slot))
    return slots


def import_meshes(materials):
    for names, fbx_dir, root, largest in ((MESHES, FBX, ROOT, 300.0), (PISTOL_MESHES, PISTOL_FBX, PISTOL_ROOT, 300.0), (STREAK_MESHES, STREAK_FBX, STREAK_ROOT, 2500.0)):
        import_set(materials, names, fbx_dir, root, largest)


def import_set(materials, names, fbx_dir, root, size_limit=300.0):
    """Each piece is imported as <name>_Source in the Source folder (the FBX as it comes), then its geometry is copied into
    the mesh the game loads. An asset is never imported over itself: an import over an existing mesh keeps the settings
    of its first import, and the piece came in a hundred times too small with most of its triangles removed"""
    gs = unreal.GeometryScript_AssetUtils
    for name in names:
        fbx = os.path.join(fbx_dir, name + ".fbx")
        path = root + "/" + name
        source_path = root + "/Source/" + name + "_Source"
        if not os.path.exists(fbx):
            log("ERROR missing file %s" % fbx)
            continue
        fresh = not eal.does_asset_exist(source_path)
        if fresh:
            task = unreal.AssetImportTask()
            task.set_editor_property("filename", fbx)
            task.set_editor_property("destination_path", root + "/Source")
            task.set_editor_property("destination_name", name + "_Source")
            task.set_editor_property("automated", True)
            task.set_editor_property("replace_existing", False)
            task.set_editor_property("save", False)
            task.set_editor_property("options", fbx_options())
            tools.import_asset_tasks([task])
        source = eal.load_asset(source_path)
        if source is None:
            log("ERROR mesh %s not imported" % name)
            continue
        assign(source, materials, name)
        bounds = source.get_bounds()
        largest = max(bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z) * 2.0
        if not 3.0 < largest < size_limit:
            log("ERROR %s: the source is %.3f cm long, not the size expected (3 to %.0f cm)" % (name, largest, size_limit))
            continue
        eal.save_loaded_asset(source, False)
        if not eal.does_asset_exist(path):
            eal.duplicate_asset(source_path, path)
        elif fresh or name in REIMPORT or "all" in REIMPORT:
            target = eal.load_asset(path)
            dm = unreal.DynamicMesh()
            gs.copy_mesh_from_static_mesh(source, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
            copy_options = unreal.GeometryScriptCopyMeshToAssetOptions()
            copy_options.set_editor_property("enable_recompute_normals", False)
            copy_options.set_editor_property("enable_recompute_tangents", True)
            gs.copy_mesh_to_static_mesh(dm, target, copy_options, unreal.GeometryScriptMeshWriteLOD())
        mesh = eal.load_asset(path)
        slots = assign(mesh, materials, name)
        bounds = mesh.get_bounds()
        eal.save_loaded_asset(mesh, False)
        log("mesh %s: slots %s, size %.1f x %.1f x %.1f cm, origin at %.1f %.1f %.1f from its middle" % (
            name, slots, bounds.box_extent.x * 2, bounds.box_extent.y * 2, bounds.box_extent.z * 2, -bounds.origin.x, -bounds.origin.y, -bounds.origin.z))


def main():
    try:
        import_meshes(build_materials())
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] == 20:
        # the legacy FBX importer honors the import options (combine, scale); the other one applies the unit of the file
        # as well. Asked a few frames before the import: asked in the same frame, the import does not see it yet
        unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    if runner["tick"] != 60:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
