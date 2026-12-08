# Strike Force - Lot 24: the camouflage nets of Quarry Outpost R4 let the sun through (runs in the full editor)
#
#   Tools/Automation/run_editor.ps1 -Script C:/Dev/Projects/StrikeForce/Tools/AssetSetup/setup_lot24_camonet.py -Env "SF_QUIT_EDITOR=1"
#
# Seen from under it, the net of flag C was almost black in the films of the demo: a two sided material lit as an opaque
# surface gets only the sky on its shadowed face. M_R4_Masked (chain-link fences and camouflage nets) takes the shading
# model Two Sided Foliage, its subsurface color is its base color times the parameter Transmission: 0 by default, so the
# chain-link does not change, SF_NET_TRANSMISSION on MI_R4_CamoNet (1.5 by default: 0.6 lifted the shadowed face by 1 to
# 5 levels only, the base color of the net is dark). The same change is in
# build_r4_masked of import_lot20_assets.py, for a rebuild from scratch.

import os
import traceback

import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
ROOT = "/Game/Environment/R4Kit/Materials"
# at load time: __file__ is gone when the tick callback runs
HERE = os.path.dirname(os.path.abspath(__file__))
TRANSMISSION = float(os.environ.get("SF_NET_TRANSMISSION", "1.5"))
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "setup_lot24_camonet.txt"))
lines = []


def log(text):
    lines.append(text)
    unreal.log("[camonet] " + text)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def reimport_textures():
    """Lot 24, cycle 18 (SF_NET_TEXTURES=1): the texture of the net made again by make_lot20_textures.py camo_net (the slits
    of an incised garnish), imported over T_R4_CamoNet_D and _N with the settings of import_lot20_assets.py"""
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    TC, TG = unreal.TextureCompressionSettings, unreal.TextureGroup
    for name, srgb, compression, group in (("T_R4_CamoNet_D", True, TC.TC_DEFAULT, TG.TEXTUREGROUP_WORLD),
                                           ("T_R4_CamoNet_N", False, TC.TC_NORMALMAP, TG.TEXTUREGROUP_WORLD_NORMAL_MAP)):
        source = os.path.join(HERE, "data", "r4", name + ".png")
        if not os.path.exists(source):
            log("ERROR missing %s" % source)
            continue
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", source)
        task.set_editor_property("destination_path", "/Game/Environment/R4Kit/Textures")
        task.set_editor_property("destination_name", name)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", False)
        tools.import_asset_tasks([task])
        texture = eal.load_asset("/Game/Environment/R4Kit/Textures/" + name)
        if texture is None:
            log("ERROR %s not imported" % name)
            continue
        texture.set_editor_property("srgb", srgb)
        texture.set_editor_property("compression_settings", compression)
        texture.set_editor_property("lod_group", group)
        eal.save_loaded_asset(texture, only_if_is_dirty=False)
        log("%s imported again from %s" % (name, os.path.basename(source)))


def run():
    if os.environ.get("SF_NET_TEXTURES", "0") == "1":
        reimport_textures()
    mat = eal.load_asset(ROOT + "/M_R4_Masked")
    if mat is None:
        log("ERROR M_R4_Masked missing")
        return
    MP = unreal.MaterialProperty
    if mel.get_material_property_input_node(mat, MP.MP_SUBSURFACE_COLOR) is None:
        base = mel.get_material_property_input_node(mat, MP.MP_BASE_COLOR)
        if base is None:
            log("ERROR no base color input")
            return
        param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -700, 500)
        param.set_editor_property("parameter_name", "Transmission")
        param.set_editor_property("default_value", 0.0)
        param.set_editor_property("group", "Surface")
        mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -400, 500)
        ok = mel.connect_material_expressions(base, "", mul, "A") and mel.connect_material_expressions(param, "", mul, "B")
        ok = ok and mel.connect_material_property(mul, "", MP.MP_SUBSURFACE_COLOR)
        log("subsurface color connected: %s" % ok)
    else:
        log("subsurface color already connected")
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, only_if_is_dirty=False)
    log("M_R4_Masked: shading model %s" % mat.get_editor_property("shading_model"))
    mi = eal.load_asset(ROOT + "/MI_R4_CamoNet")
    if mi is None:
        log("ERROR MI_R4_CamoNet missing")
        return
    mel.set_material_instance_scalar_parameter_value(mi, "Transmission", TRANSMISSION)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi, only_if_is_dirty=False)
    log("MI_R4_CamoNet: Transmission %.2f (read back %.2f)" % (TRANSMISSION, mel.get_material_instance_scalar_parameter_value(mi, "Transmission")))
    chain = eal.load_asset(ROOT + "/MI_R4_ChainLink")
    if chain is not None:
        log("MI_R4_ChainLink: Transmission %.2f (default kept)" % mel.get_material_instance_scalar_parameter_value(chain, "Transmission"))


runner = {"tick": 0, "handle": None, "done": False}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["done"] or runner["tick"] < 60:
        return
    runner["done"] = True
    try:
        run()
    except Exception:
        log("EXCEPTION " + traceback.format_exc())
    log("Done")
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
