# Strike Force - Lot 18 asset setup (commandlet or full editor).
#
#   UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script=<abs>/setup_lot18_assets.py
#       -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
#
# 1. AK47 / AKS: their skeletal meshes had lost their material slots at the Lot 17 reimport (scale fix): the engine drew
#    them with its default grey checker material. The Lot 17 instances (MI_SF_AK47_Ak, MI_SF_AKS_Aks, MI_SF_AKS_Magazine,
#    textures of the source packs) are assigned again to the slots of the same name.
# 2. Rifle (template mesh SKM_Rifle): its only textures are a light grey base color and a normal map, its material M_Rifle
#    has no roughness nor metal (white plastic look). A finish material M_SF_WeaponFinish uses the SAME textures: the base
#    color gives the detail and the mask (dark parts metal, light plates polymer), darkened by a tint. M_Rifle is kept.
# 3. Quarry materials get the physical materials of the project (wood, metal, concrete), so impacts sound and look right.
# Every change is logged; nothing is deleted.

import os

import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
LOG = os.environ.get("SF_LOT18_LOG", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot18", "setup_lot18.log"))
os.makedirs(os.path.dirname(LOG), exist_ok=True)
open(LOG, "w").close()


def log(text):
    unreal.log("[Lot18Setup] " + text)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(text + "\n")


# ---------------------------------------------------------------------------------------------------------------------
# 1. AK47 / AKS material slots
# ---------------------------------------------------------------------------------------------------------------------

def assign_slots(mesh_path, by_slot):
    mesh = eal.load_asset(mesh_path)
    materials = list(mesh.get_editor_property("materials"))
    changed = False
    for i, sm in enumerate(materials):
        slot = str(sm.get_editor_property("material_slot_name"))
        mi_path = by_slot.get(slot)
        if not mi_path:
            log("  %s slot %s: no instance for it" % (mesh_path, slot))
            continue
        mi = eal.load_asset(mi_path)
        current = sm.get_editor_property("material_interface")
        if current != mi:
            sm.set_editor_property("material_interface", mi)
            materials[i] = sm
            changed = True
            log("  %s slot %s <- %s (was %s)" % (mesh_path, slot, mi_path, current.get_path_name() if current else None))
    if changed:
        mesh.set_editor_property("materials", materials)
        eal.save_loaded_asset(mesh)
    for sm in mesh.get_editor_property("materials"):
        mi = sm.get_editor_property("material_interface")
        log("  CHECK %s slot %s = %s" % (mesh_path, sm.get_editor_property("material_slot_name"), mi.get_path_name() if mi else None))


log("1. AK47 / AKS material slots")
assign_slots("/Game/Weapons/AK47/SKM_SF_AK47", {"AK": "/Game/Weapons/AK47/Materials/MI_SF_AK47_Ak"})
assign_slots("/Game/Weapons/AKS/SKM_SF_AKS", {"AKS": "/Game/Weapons/AKS/Materials/MI_SF_AKS_Aks", "magazine": "/Game/Weapons/AKS/Materials/MI_SF_AKS_Magazine"})


# ---------------------------------------------------------------------------------------------------------------------
# 2. Rifle finish
# ---------------------------------------------------------------------------------------------------------------------

def connect(a, out_name, b, in_name):
    ok = mel.connect_material_expressions(a, out_name, b, in_name)
    if not ok:
        log("  WARNING could not connect %s.%s -> %s.%s" % (a.get_name(), out_name, b.get_name(), in_name))
    return ok


def expr(mat, cls, x, y, **props):
    e = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def build_finish_master():
    path = "/Game/Weapons/Shared/Materials/M_SF_WeaponFinish"
    if eal.does_asset_exist(path):
        mat = eal.load_asset(path)
        mel.delete_all_material_expressions(mat)
        log("  rebuilding %s" % path)
    else:
        mat = tools.create_asset("M_SF_WeaponFinish", "/Game/Weapons/Shared/Materials", unreal.Material, unreal.MaterialFactoryNew())
        log("  created %s" % path)
    bc_tex = eal.load_asset("/Game/Weapons/Rifle/Textures/T_Rifle_BC")
    n_tex = eal.load_asset("/Game/Weapons/Rifle/Textures/T_Rifle_N")
    bc = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1200, -200, parameter_name="BaseColorMap", texture=bc_tex)
    nm = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1200, 400, parameter_name="NormalMap", texture=n_tex,
              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    tint = expr(mat, unreal.MaterialExpressionVectorParameter, -900, -380, parameter_name="Tint", default_value=unreal.LinearColor(0.12, 0.118, 0.112, 1.0))
    mul = expr(mat, unreal.MaterialExpressionMultiply, -600, -260)
    connect(bc, "", mul, "A")
    connect(tint, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    # luminance of the original texture -> mask: dark parts (rails, bolt, grip) metal, light plates polymer
    weights = expr(mat, unreal.MaterialExpressionConstant3Vector, -1200, 120, constant=unreal.LinearColor(0.3, 0.59, 0.11, 1.0))
    dot = expr(mat, unreal.MaterialExpressionDotProduct, -900, 60)
    connect(bc, "", dot, "A")
    connect(weights, "", dot, "B")
    pivot = expr(mat, unreal.MaterialExpressionScalarParameter, -900, 180, parameter_name="MaskPivot", default_value=0.28)
    sub = expr(mat, unreal.MaterialExpressionSubtract, -700, 80)
    connect(dot, "", sub, "A")
    connect(pivot, "", sub, "B")
    contrast = expr(mat, unreal.MaterialExpressionScalarParameter, -700, 200, parameter_name="MaskContrast", default_value=3.0)
    mul2 = expr(mat, unreal.MaterialExpressionMultiply, -520, 100)
    connect(sub, "", mul2, "A")
    connect(contrast, "", mul2, "B")
    mask = expr(mat, unreal.MaterialExpressionClamp, -360, 100)
    if not connect(mul2, "", mask, ""):
        connect(mul2, "", mask, "Input")
    metal_dark = expr(mat, unreal.MaterialExpressionScalarParameter, -360, 220, parameter_name="MetalOnDark", default_value=0.7)
    metal_light = expr(mat, unreal.MaterialExpressionScalarParameter, -360, 300, parameter_name="MetalOnLight", default_value=0.0)
    lerp_m = expr(mat, unreal.MaterialExpressionLinearInterpolate, -150, 180)
    connect(metal_dark, "", lerp_m, "A")
    connect(metal_light, "", lerp_m, "B")
    connect(mask, "", lerp_m, "Alpha")
    mel.connect_material_property(lerp_m, "", unreal.MaterialProperty.MP_METALLIC)
    rough_dark = expr(mat, unreal.MaterialExpressionScalarParameter, -360, 400, parameter_name="RoughOnDark", default_value=0.36)
    rough_light = expr(mat, unreal.MaterialExpressionScalarParameter, -360, 480, parameter_name="RoughOnLight", default_value=0.62)
    lerp_r = expr(mat, unreal.MaterialExpressionLinearInterpolate, -150, 400)
    connect(rough_dark, "", lerp_r, "A")
    connect(rough_light, "", lerp_r, "B")
    connect(mask, "", lerp_r, "Alpha")
    mel.connect_material_property(lerp_r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(nm, "", unreal.MaterialProperty.MP_NORMAL)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def build_rifle_instance(master):
    path = "/Game/Weapons/Rifle/Materials/MI_SF_Rifle_Finish"
    if eal.does_asset_exist(path):
        mi = eal.load_asset(path)
    else:
        factory = unreal.MaterialInstanceConstantFactoryNew()
        mi = tools.create_asset("MI_SF_Rifle_Finish", "/Game/Weapons/Rifle/Materials", unreal.MaterialInstanceConstant, factory)
        log("  created %s" % path)
    mel.set_material_instance_parent(mi, master)
    mel.set_material_instance_texture_parameter_value(mi, "BaseColorMap", eal.load_asset("/Game/Weapons/Rifle/Textures/T_Rifle_BC"))
    mel.set_material_instance_texture_parameter_value(mi, "NormalMap", eal.load_asset("/Game/Weapons/Rifle/Textures/T_Rifle_N"))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


log("2. Rifle finish")
master = build_finish_master()
rifle_mi = build_rifle_instance(master)
for mesh_path in ("/Game/Weapons/Rifle/Meshes/SKM_Rifle",):
    mesh = eal.load_asset(mesh_path)
    materials = list(mesh.get_editor_property("materials"))
    for i, sm in enumerate(materials):
        old = sm.get_editor_property("material_interface")
        sm.set_editor_property("material_interface", rifle_mi)
        materials[i] = sm
        log("  %s slot %d <- MI_SF_Rifle_Finish (was %s)" % (mesh_path, i, old.get_path_name() if old else None))
    mesh.set_editor_property("materials", materials)
    eal.save_loaded_asset(mesh)
sm_rifle = eal.load_asset("/Game/Weapons/Rifle/Meshes/SM_Rifle")
if sm_rifle:
    for i in range(len(sm_rifle.get_editor_property("static_materials"))):
        sm_rifle.set_material(i, rifle_mi)
    eal.save_loaded_asset(sm_rifle)
    log("  SM_Rifle (pickup mesh) <- MI_SF_Rifle_Finish")


# ---------------------------------------------------------------------------------------------------------------------
# 3. Physical materials of the Quarry materials
# ---------------------------------------------------------------------------------------------------------------------

log("3. Quarry physical materials")
PM = {k: eal.load_asset("/Game/Weapons/Shared/Physics/PM_SF_" + k) for k in ("Concrete", "Metal", "Wood")}


def surface_of(name):
    n = name.lower()
    if any(k in n for k in ("glass", "plant", "stones", "peak", "mi_base")):
        return None
    if any(k in n for k in ("wood", "plank")):
        return "Wood"
    if any(k in n for k in ("metal", "sheet", "roof", "corrugated", "crane", "silo", "truck")):
        return "Metal"
    if any(k in n for k in ("concrete", "asphalt")):
        return "Concrete"
    return None


counts = {"Concrete": 0, "Metal": 0, "Wood": 0, "none": 0}
for path in eal.list_assets("/Game/Environment/Quarry/Materials", recursive=True, include_folder=False):
    asset = eal.load_asset(path)
    if not isinstance(asset, unreal.MaterialInstanceConstant):
        continue
    name = path.split("/")[-1].split(".")[0]
    surface = surface_of(name)
    if surface is None:
        counts["none"] += 1
        continue
    if asset.get_editor_property("phys_material") != PM[surface]:
        asset.set_editor_property("phys_material", PM[surface])
        eal.save_loaded_asset(asset)
    counts[surface] += 1
    log("  %-28s -> %s" % (name, surface))
log("  counts %s" % counts)
log("DONE")
