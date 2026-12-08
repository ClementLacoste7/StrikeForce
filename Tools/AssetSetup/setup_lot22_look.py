# Strike Force - Lot 22: small corrections of the look, on material instances that already exist (full editor,
# Tools/Automation/run_editor.ps1). Nothing is rebuilt: a value of an instance is changed and the instance is saved.
#   MI_R4_Geotextile   the fabric of the sand baskets (SM_R4_Hesco, SM_R4_Hesco3). At 0.27 0.25 0.21 it read as a cube of
#                      white tiles under the sun and under the lamps, its wire mesh drawn over a fabric nearly as pale
#                      as the wire: darker and browner, the earth that soaks it (the same value is in the table of
#                      Tools/AssetSetup/import_lot20_assets.py, which creates the instance)
#   M_SF_PackedPBR_Masked  the parent of the eyelashes of the SWAT operator did not compile: the default of its packed map
#                      (occlusion, roughness, metallic) was the white square of the engine, a color texture, behind a
#                      sampler of the masks type. The editor and the cook both gave up ("Default Material will be used in
#                      game"). The default becomes T_SF_White_Masks, the same white as a masks texture: same values, and
#                      the material compiles
#   M_SF_Aircraft_Dark  the debris of the air strike are instances of one mesh (AShooterAirstrike::Debris) and their
#                      material did not say it is used on instanced meshes. The editor adds the missing shaders by
#                      itself, the packaged game cannot: "Default Material will be used in game" in its log
# Environment: SF_REPORT, SF_QUIT_EDITOR=1
import os
import struct
import traceback
import zlib

import unreal

REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "setup_lot22_look.txt"))
KIT = "/Game/Environment/R4Kit/Materials/"
VECTORS = [("MI_R4_Geotextile", "PaintColor", (0.15, 0.132, 0.1))]
USAGES = [("/Game/Weapons/Shared/Streaks/M_SF_Aircraft_Dark", "used_with_instanced_static_meshes")]
SHARED = "/Game/Characters/Operators/Shared"
WHITE_MASKS = "T_SF_White_Masks"
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
lines = []


def write_png(path, width, height, rgb):
    row = b"\x00" + bytes(rgb) * width

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                  + chunk(b"IDAT", zlib.compress(row * height)) + chunk(b"IEND", b""))


def white_masks_texture():
    path = SHARED + "/Textures/" + WHITE_MASKS
    if not eal.does_asset_exist(path):
        folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "tmp")
        os.makedirs(folder, exist_ok=True)
        source = os.path.join(folder, WHITE_MASKS + ".png")
        write_png(source, 4, 4, (255, 255, 255))
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", source)
        task.set_editor_property("destination_path", SHARED + "/Textures")
        task.set_editor_property("destination_name", WHITE_MASKS)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", False)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = eal.load_asset(path)
    if texture:
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        texture.set_editor_property("never_stream", True)
        eal.save_loaded_asset(texture, False)
    return texture


def fix_masked_parent():
    texture = white_masks_texture()
    material = eal.load_asset(SHARED + "/M_SF_PackedPBR_Masked")
    if not texture or not material:
        lines.append("WARNING masked parent: texture %s material %s" % (bool(texture), bool(material)))
        return
    # the packed map is the node wired to the metallic input (its blue channel)
    node = mel.get_material_property_input_node(material, unreal.MaterialProperty.MP_METALLIC)
    if not isinstance(node, unreal.MaterialExpressionTextureSampleParameter2D) or str(node.get_editor_property("parameter_name")) != "ORMMap":
        lines.append("WARNING masked parent: the node on the metallic input is %s" % (node.get_class().get_name() if node else None))
        return
    before = node.get_editor_property("texture")
    if before != texture:
        node.set_editor_property("texture", texture)
        node.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        mel.recompile_material(material)
        eal.save_loaded_asset(material, False)
    # read on the node itself: get_material_default_texture_parameter_value still answers the old texture
    after = node.get_editor_property("texture")
    lines.append("M_SF_PackedPBR_Masked ORMMap: %s -> %s (sampler %s)" % (before.get_name() if before else None, after.get_name() if after else None,
                                                                      node.get_editor_property("sampler_type")))


def main():
    for name, parameter, value in VECTORS:
        instance = eal.load_asset(KIT + name)
        if not instance:
            lines.append("WARNING missing instance " + name)
            continue
        before = mel.get_material_instance_vector_parameter_value(instance, parameter)
        mel.set_material_instance_vector_parameter_value(instance, parameter, unreal.LinearColor(value[0], value[1], value[2], 1.0))
        mel.update_material_instance(instance)
        eal.save_loaded_asset(instance, False)
        after = mel.get_material_instance_vector_parameter_value(instance, parameter)
        lines.append("%s %s: %.3f %.3f %.3f -> %.3f %.3f %.3f" % (name, parameter, before.r, before.g, before.b, after.r, after.g, after.b))
    fix_masked_parent()
    for path, flag in USAGES:
        material = eal.load_asset(path)
        if not material:
            lines.append("WARNING missing material " + path)
            continue
        before = bool(material.get_editor_property(flag))
        if not before:
            material.set_editor_property(flag, True)
            mel.recompile_material(material)
            eal.save_loaded_asset(material, False)
        lines.append("%s %s: %s -> %s" % (path.rsplit("/", 1)[-1], flag, before, bool(material.get_editor_property(flag))))


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    try:
        main()
    except Exception:
        lines.append("EXCEPTION\n" + traceback.format_exc())
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as report:
        report.write("\n".join(lines))
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
