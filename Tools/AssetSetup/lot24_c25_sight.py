# Strike Force - Lot 24, improvement loop, cycle 25: the red dot sight and the polymer of the two new weapons as they are
# seen when aiming (full editor, Tools/Automation/run_editor.ps1).
#
# In every aimed frame of the films the sight of the PA-12, the MLR-46, both Kalashnikovs and the MP7 showed three black
# blocks stacked under its window (its emitter housing rose above the bottom of the window seen from the eye), a dot blurred
# to 30 pixels by the bloom, and noisy reflections on its dark metal; the handguard of the machine gun under it looked
# rippled (the stipple of its polymer, 15 pixels a bump that close).
#   sight       SM_SF_Att_RedDot from its new model (Tools/AssetSetup/blender_lot22_weapons.py): the FBX imported as
#               Source/SM_SF_Att_RedDot_Source_C25, then its geometry copied into the mesh the game loads, its slots by name
#   materials   M_SF_Att_Metal anodised (a dark grey that shows its shape, less metal, rougher: fewer noisy reflections,
#               SF_C25_METAL), M_SF_Att_Dot less bright and redder (the dot keeps its size and its color, SF_C25_DOT)
#   textures    T_SF_LMG_N and T_SF_Shotgun_N from make_lot24_weapon_textures.py with a quarter of the stipple
# Environment: SF_STAGES (sight,materials,textures), SF_C25_FBX (folder of SM_SF_Att_RedDot.fbx), SF_C25_TEX (folder of
# the normal maps), SF_REPORT
import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:/Dev/Projects/StrikeForce/Tools/AssetSetup"
sys.path.insert(0, HERE)
os.environ["SF_IMPORT_LIBRARY"] = "1"
from setup_weapon_feel_assets import Graph, lc  # noqa: E402

REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "c25_sight.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
STAGES = [s for s in os.environ.get("SF_STAGES", "sight,materials,textures").split(",") if s]
FBX = os.environ.get("SF_C25_FBX", r"D:\StrikeForce_Storage\Work\Lot24\attach_fbx")
TEX = os.environ.get("SF_C25_TEX", r"D:\StrikeForce_Storage\Work\Lot24\weapons_tex_c25")
ROOT = "/Game/Weapons/Shared/Attachments"
MATERIALS = ROOT + "/Materials"
tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[C25Sight] " + str(text))


def fbx_options():
    """The options of import_lot22_weapons.py: one static mesh, its normals, meters to centimeters"""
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
    data.set_editor_property("import_uniform_scale", 100.0)
    return ui


def slot_names(mesh):
    return [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]


def stage_sight():
    name = "SM_SF_Att_RedDot"
    fbx = os.path.join(FBX, name + ".fbx")
    source_path = ROOT + "/Source/" + name + "_Source_C25"
    target_path = ROOT + "/" + name
    if not os.path.exists(fbx):
        log("ERROR missing file %s" % fbx)
        return
    if not eal.does_asset_exist(source_path):
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", fbx)
        task.set_editor_property("destination_path", ROOT + "/Source")
        task.set_editor_property("destination_name", name + "_Source_C25")
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", False)
        task.set_editor_property("save", False)
        task.set_editor_property("options", fbx_options())
        tools.import_asset_tasks([task])
    source = eal.load_asset(source_path)
    target = eal.load_asset(target_path)
    if source is None or target is None:
        log("ERROR source %s or target %s missing" % (source, target))
        return
    bounds = source.get_bounds()
    size = [bounds.box_extent.x * 2.0, bounds.box_extent.y * 2.0, bounds.box_extent.z * 2.0]
    log("source %s: slots %s, size %.2f x %.2f x %.2f cm" % (source_path, slot_names(source), size[0], size[1], size[2]))
    if not 3.0 < max(size) < 10.0:
        log("ERROR the source is not the size of a sight")
        return
    old_slots = slot_names(target)
    # the materials the target gives each slot name, kept for the same names in the order of the source
    by_name = {s: target.get_material(i) for i, s in enumerate(old_slots)}
    new_slots = slot_names(source)
    materials = [by_name.get(s) for s in new_slots]
    missing = [s for s, m in zip(new_slots, materials) if m is None]
    if missing:
        log("ERROR no material on the target for the slots %s" % missing)
        return
    gs = unreal.GeometryScript_AssetUtils
    dm = unreal.DynamicMesh()
    gs.copy_mesh_from_static_mesh(source, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
    options = unreal.GeometryScriptCopyMeshToAssetOptions()
    options.set_editor_property("enable_recompute_normals", False)
    options.set_editor_property("enable_recompute_tangents", True)
    options.set_editor_property("replace_materials", True)
    options.set_editor_property("new_materials", materials)
    options.set_editor_property("new_material_slot_names", [unreal.Name(s) for s in new_slots])
    gs.copy_mesh_to_static_mesh(dm, target, options, unreal.GeometryScriptMeshWriteLOD())
    target = eal.load_asset(target_path)
    for i, s in enumerate(slot_names(target)):
        if s in by_name:
            target.set_material(i, by_name[s])
    bounds = target.get_bounds()
    log("target %s: slots %s (before %s), materials %s, size %.2f x %.2f x %.2f cm, %d triangles" % (
        target_path, slot_names(target), old_slots, [target.get_material(i).get_name() for i in range(len(slot_names(target)))],
        bounds.box_extent.x * 2, bounds.box_extent.y * 2, bounds.box_extent.z * 2, target.get_num_triangles(0)))
    eal.save_loaded_asset(source, False)
    eal.save_loaded_asset(target, False)


def rebuild(name, build):
    path = MATERIALS + "/" + name
    mat = eal.load_asset(path)
    if mat is None:
        log("ERROR missing material %s" % path)
        return
    for _ in range(8):
        if mel.get_num_material_expressions(mat) == 0:
            break
        mel.delete_all_material_expressions(mat)
    build(mat, Graph(mat))
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material %s rebuilt, %d expressions" % (name, mel.get_num_material_expressions(mat)))


def stage_materials():
    # anodised aluminium: less metal (0.85 before) and rougher (0.40 before: the reflections of the dark metal at a
    # grazing angle were noisy on the faces of the blocks). SF_C25_METAL "color,metallic,roughness,specular": at 0.052,
    # 0.35, 0.52, 0.5 the slope of the new body read as light grey plastic in the sun of R4
    def metal(mat, g):
        c, m, r, sp = [float(v) for v in os.environ.get("SF_C25_METAL", "0.03,0.3,0.6,0.35").split(",")]
        mel.connect_material_property(g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(c, c * 1.03, c * 1.1)), "", MP.MP_BASE_COLOR)
        mel.connect_material_property(g.const(m), "", MP.MP_METALLIC)
        mel.connect_material_property(g.const(r), "", MP.MP_ROUGHNESS)
        mel.connect_material_property(g.const(sp), "", MP.MP_SPECULAR)
        log("metal: color %.3f, metallic %.2f, roughness %.2f, specular %.2f" % (c, m, r, sp))

    # the dot: unlit, less bright (40 before) so that the bloom does not spread it. SF_C25_DOT "r,g,b": at 14, 0.7, 0.25
    # the tone mapper still turned it pinkish white in the sun of R4
    def dot(mat, g):
        r, gr, b = [float(v) for v in os.environ.get("SF_C25_DOT", "6.0,0.12,0.05").split(",")]
        mel.connect_material_property(g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(r, gr, b)), "", MP.MP_EMISSIVE_COLOR)
        log("dot: emissive %.2f, %.2f, %.2f" % (r, gr, b))

    rebuild("M_SF_Att_Metal", metal)
    rebuild("M_SF_Att_Dot", dot)


def stage_textures():
    for weapon in ("LMG", "Shotgun"):
        name = "T_SF_%s_N" % weapon
        folder = "/Game/Weapons/%s/Textures" % weapon
        source = os.path.join(TEX, name + ".png")
        if not os.path.exists(source):
            log("ERROR missing file %s" % source)
            continue
        task = unreal.AssetImportTask()
        task.filename = source
        task.destination_path = folder
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        tools.import_asset_tasks([task])
        texture = eal.load_asset(folder + "/" + name)
        if texture is None:
            log("ERROR texture %s not imported" % name)
            continue
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        try:
            texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WEAPON)
        except Exception:
            texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
        eal.save_loaded_asset(texture, False)
        log("texture %s imported again from %s, %d x %d" % (name, source, texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))


def main():
    try:
        for stage, run in (("sight", stage_sight), ("materials", stage_materials), ("textures", stage_textures)):
            if stage in STAGES:
                log("stage %s" % stage)
                run()
    except Exception:
        log("ERROR " + traceback.format_exc())
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


runner = {"tick": 0}


def on_tick(delta):
    runner["tick"] += 1
    if runner["tick"] == 30:
        # the legacy FBX importer honors the import options; asked a few frames before the import
        unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    if runner["tick"] != 60:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
