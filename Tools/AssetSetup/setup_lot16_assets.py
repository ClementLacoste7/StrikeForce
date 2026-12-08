"""
Lot 16: assets of the gameplay overhaul. Commandlet:

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/setup_lot16_assets.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi

SF_LOT16_STEP=inspect : imports the 9 mm FBX as separate parts (/Game/Weapons/Shared/Projectile/Parts) and prints their bounds.
SF_LOT16_STEP=all (default):
- the bullet model: Tools/AssetSetup/data/projectile/9mm Luger.fbx (reference copy of C:/Dev/StrikeForce/Docs/ArtDirection/9mm Luger.fbx,
  the source is never modified) -> SM_SF_Bullet_9mm (the bullet part) and SM_SF_Cartridge_9mm (the whole cartridge), with a
  material made of its textures (downscaled to 512 px: a bullet is a few pixels on screen);
- the light streak of the tracer: M_SF_Tracer (unlit, additive) and MI_SF_Tracer;
- the headshot sound: SW_SF_UI_Headshot (copy of the Sonniss metal ping already in the project, UI sound class);
- the balance data asset DA_SF_Balance (UShooterBalanceData, the values of the lot);
- the bullet settings of the projectile Blueprints (model scale and rotation, tracer).
"""
import json
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "projectile")
FBX = os.path.join(DATA, "9mm Luger.fbx")
DEST = "/Game/Weapons/Shared/Projectile"
STEP = os.environ.get("SF_LOT16_STEP", "all")
REPORT = os.environ.get("SF_LOT16_REPORT", os.path.join(HERE, "setup_lot16_report.json"))
tools = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
report = {}


def log(text):
    unreal.log_warning("[setup_lot16] " + str(text))


def import_fbx(folder, combine, name=None):
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    task = unreal.AssetImportTask()
    task.filename = FBX
    task.destination_path = folder
    if name:
        task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = False
    ui.import_materials = False
    ui.import_textures = False
    ui.import_animations = False
    ui.static_mesh_import_data.combine_meshes = combine
    ui.static_mesh_import_data.generate_lightmap_u_vs = False
    ui.static_mesh_import_data.auto_generate_collision = False
    ui.static_mesh_import_data.import_uniform_scale = 1.0
    task.options = ui
    tools.import_asset_tasks([task])
    return [p for p in task.get_editor_property("imported_object_paths")]


def mesh_info(path):
    mesh = EAL.load_asset(path)
    b = mesh.get_bounding_box()
    return {"min": [round(b.min.x, 3), round(b.min.y, 3), round(b.min.z, 3)], "max": [round(b.max.x, 3), round(b.max.y, 3), round(b.max.z, 3)],
            "materials": [str(m.material_slot_name) for m in mesh.static_materials], "lods": mesh.get_num_lods()}


def inspect():
    paths = import_fbx(DEST + "/Parts", False)
    report["parts"] = {p: mesh_info(p) for p in paths}
    log(json.dumps(report["parts"], indent=1))


def import_texture(name, srgb, compression):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(DATA, name + ".png")
    task.destination_path = DEST + "/Textures"
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = EAL.load_asset(DEST + "/Textures/" + name)
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    if compression == unreal.TextureCompressionSettings.TC_NORMALMAP:
        tex.set_editor_property("flip_green_channel", os.environ.get("SF_BULLET_FLIP_GREEN", "0") == "1")
    EAL.save_loaded_asset(tex)
    return tex


def get_or_create(name, folder, cls, factory):
    path = folder + "/" + name
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    return tools.create_asset(name, folder, cls, factory)


def bullet_material():
    bc = import_texture("T_SF_Bullet_9mm_BC", True, unreal.TextureCompressionSettings.TC_DEFAULT)
    nm = import_texture("T_SF_Bullet_9mm_N", False, unreal.TextureCompressionSettings.TC_NORMALMAP)
    ro = import_texture("T_SF_Bullet_9mm_R", False, unreal.TextureCompressionSettings.TC_MASKS)
    me = import_texture("T_SF_Bullet_9mm_M", False, unreal.TextureCompressionSettings.TC_MASKS)
    mat = get_or_create("M_SF_Bullet_9mm", DEST, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)

    def sample(tex, x, y, sampler):
        node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
        node.set_editor_property("texture", tex)
        node.set_editor_property("sampler_type", sampler)
        return node

    n_bc = sample(bc, -500, -200, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    n_nm = sample(nm, -500, 400, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    n_ro = sample(ro, -500, 200, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    n_me = sample(me, -500, 0, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    mel.connect_material_property(n_bc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(n_me, "R", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(n_ro, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(n_nm, "", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def tracer_material():
    mat = get_or_create("M_SF_Tracer", DEST, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("two_sided", True)
    color = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -600, 0)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", unreal.LinearColor(1.0, 0.62, 0.3, 1.0))
    intensity = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -600, 200)
    intensity.set_editor_property("parameter_name", "Intensity")
    intensity.set_editor_property("default_value", 4.0)
    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, 100)
    mel.connect_material_expressions(color, "", mul, "A")
    mel.connect_material_expressions(intensity, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    mi = get_or_create("MI_SF_Tracer", DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", mat)
    mel.set_material_instance_scalar_parameter_value(mi, "Intensity", 3.0)
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(1.0, 0.66, 0.34, 1.0))
    EAL.save_loaded_asset(mi)
    return mi


def headshot_sound():
    """A copy of the Sonniss metal ping of the impacts (already in the project), in the UI sound class: the impacts keep theirs"""
    path = "/Game/Audio/UI/Waves/SW_SF_UI_Headshot"
    if not EAL.does_asset_exist(path):
        EAL.duplicate_asset("/Game/Audio/Impacts/Waves/SW_SON_MetalPing", path)
    wave = EAL.load_asset(path)
    wave.set_editor_property("sound_class_object", EAL.load_asset("/Game/Audio/Mixes/SC_SF_UI"))
    wave.set_editor_property("volume", 0.55)
    wave.set_editor_property("pitch", 1.15)
    EAL.save_loaded_asset(wave)
    report["headshot_sound"] = {"wave": path, "source": "/Game/Audio/Impacts/Waves/SW_SON_MetalPing", "duration": wave.get_editor_property("duration")}
    return wave


def balance_asset():
    path = "/Game/Variant_Shooter/Data/DA_SF_Balance"
    if EAL.does_asset_exist(path):
        asset = EAL.load_asset(path)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.ShooterBalanceData)
        asset = tools.create_asset("DA_SF_Balance", "/Game/Variant_Shooter/Data", unreal.ShooterBalanceData, factory)
    EAL.save_loaded_asset(asset)
    report["balance"] = {"hp": asset.get_editor_property("combatant_max_hp"), "weapons": len(asset.get_editor_property("weapons")),
                         "classes": [str(c.id) for c in asset.get_editor_property("classes")]}
    return asset


def configure_projectiles(scale, rotation):
    for name, s, tracer in (("BP_ShooterProjectile_Bullet", 1.0, 60.0), ("BP_ShooterProjectile_SniperBullet", 1.35, 110.0)):
        path = "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/" + name
        bp = EAL.load_asset(path)
        cls = unreal.load_class(None, path + "." + name + "_C")
        cdo = unreal.get_default_object(cls)
        cdo.set_editor_property("bullet_mesh_scale", unreal.Vector(scale * s, scale * s, scale * s))
        cdo.set_editor_property("bullet_mesh_rotation", rotation)
        cdo.set_editor_property("tracer_length", tracer)
        cdo.set_editor_property("tracer_width", 0.45 if s == 1.0 else 0.6)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        EAL.save_loaded_asset(bp)
        report.setdefault("projectiles", {})[name] = {"scale": scale * s, "rotation": str(rotation), "tracer": tracer}


def build_meshes():
    """The FBX as imported (source), then two clean meshes made with Geometry Script: the whole cartridge and the bullet
    (the part in front of the case mouth, 10.5 mm of a 9 mm Luger), centered on their pivot, tip toward +X"""
    src_paths = import_fbx(DEST + "/Source", True, "SM_SF_9mmLuger_Source")
    source = EAL.load_asset(DEST + "/Source/SM_SF_9mmLuger_Source")
    report["source"] = mesh_info(DEST + "/Source/SM_SF_9mmLuger_Source")
    b = source.get_bounding_box()
    cx, cz = (b.min.x + b.max.x) * 0.5, (b.min.z + b.max.z) * 0.5
    tip_y, base_y = b.min.y, b.max.y      # measured: the tip (smallest radius) is at the -Y end
    case_mouth_y = tip_y + 1.05
    gs = unreal.GeometryScript_AssetUtils

    def make(name, cut):
        dm = unreal.DynamicMesh()
        gs.copy_mesh_from_static_mesh(source, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        if cut:
            options = unreal.GeometryScriptMeshPlaneCutOptions()
            options.set_editor_property("fill_holes", True)
            options.set_editor_property("flip_cut_side", os.environ.get("SF_BULLET_FLIP_CUT", "0") == "1")
            frame = unreal.Transform(unreal.Vector(cx, case_mouth_y, cz), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0), unreal.Vector(1, 1, 1))
            # the plane of the cut is the XZ plane of the frame: its normal is +Y once rotated (Z axis of the frame turned to Y)
            frame = unreal.Transform(unreal.Vector(cx, case_mouth_y, cz), unreal.Rotator(roll=-90.0, pitch=0.0, yaw=0.0), unreal.Vector(1, 1, 1))
            unreal.GeometryScript_MeshBooleans.apply_mesh_plane_cut(dm, frame, options)
        length_end = case_mouth_y if cut else base_y
        center = unreal.Vector(cx, (tip_y + length_end) * 0.5, cz)
        unreal.GeometryScript_MeshTransforms.translate_mesh(dm, unreal.Vector(-center.x, -center.y, -center.z))
        # tip (-Y) toward +X
        unreal.GeometryScript_MeshTransforms.transform_mesh(dm, unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0), unreal.Vector(1, 1, 1)))
        path = DEST + "/" + name
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        EAL.duplicate_asset(DEST + "/Source/SM_SF_9mmLuger_Source", path)
        target = EAL.load_asset(path)
        copy_options = unreal.GeometryScriptCopyMeshToAssetOptions()
        copy_options.set_editor_property("enable_recompute_normals", False)
        copy_options.set_editor_property("enable_recompute_tangents", True)
        gs.copy_mesh_to_static_mesh(dm, target, copy_options, unreal.GeometryScriptMeshWriteLOD())
        EAL.save_asset(path)
        report.setdefault("meshes", {})[path] = mesh_info(path)

    make("SM_SF_Cartridge_9mm", False)
    make("SM_SF_Bullet_9mm", True)


def main():
    if STEP == "inspect":
        inspect()
    else:
        cfg = json.loads(os.environ.get("SF_BULLET_CONFIG", "{}"))
        # the inspection import is not kept
        if EAL.does_directory_exist(DEST + "/Parts"):
            EAL.delete_directory(DEST + "/Parts")
        build_meshes()
        mat = bullet_material()
        for p in (DEST + "/SM_SF_Bullet_9mm", DEST + "/SM_SF_Cartridge_9mm"):
            mesh = EAL.load_asset(p)
            for i in range(len(mesh.static_materials)):
                mesh.set_material(i, mat)
            mesh.set_editor_property("light_map_resolution", 4)
            EAL.save_loaded_asset(mesh)
            report.setdefault("meshes", {})[p] = mesh_info(p)
        tracer_material()
        headshot_sound()
        balance_asset()
        rot = cfg.get("rotation", [0, 0, 0])
        configure_projectiles(cfg.get("scale", 1.0), unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
    with open(REPORT, "w") as f:
        json.dump(report, f, indent=1, default=str)
    log("DONE " + STEP)


main()
