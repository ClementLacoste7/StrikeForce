# Strike Force - Lot 20: M_SF_PackedPBR (operators) logged "Failed to compile Material ... Sampler type is Masks, should be
# Color for WhiteSquareTexture" at every start. The default texture of its packed map parameter was the engine white
# square, a color texture, on a sampler set to Masks: the instances all give their own packed map, so the operators were
# drawn right, but the master itself did not compile. The default becomes a masks texture.
# Run in the full editor (Tools/Automation/run_editor.ps1). Environment: SF_REPORT (report file).
import os

import unreal

MATERIAL = "/Game/Characters/Operators/Shared/M_SF_PackedPBR"
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot20", "packed_pbr_fix.txt"))
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[PackedPBR] " + str(text))


def is_masks(texture):
    return (texture is not None and texture.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_MASKS
            and not texture.get_editor_property("srgb"))


def graph_nodes(material):
    """Every expression reached from the outputs of the material"""
    seen, todo = [], []
    for prop in (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_METALLIC, unreal.MaterialProperty.MP_SPECULAR, unreal.MaterialProperty.MP_ROUGHNESS,
                 unreal.MaterialProperty.MP_EMISSIVE_COLOR, unreal.MaterialProperty.MP_NORMAL, unreal.MaterialProperty.MP_AMBIENT_OCCLUSION,
                 unreal.MaterialProperty.MP_OPACITY, unreal.MaterialProperty.MP_OPACITY_MASK):
        node = mel.get_material_property_input_node(material, prop)
        if node:
            todo.append(node)
    while todo:
        node = todo.pop()
        if node in seen:
            continue
        seen.append(node)
        todo.extend(n for n in mel.get_inputs_for_material_expression(material, node) if n)
    return seen


def main():
    material = unreal.load_asset(MATERIAL)
    if not material:
        log("material not found")
        return
    # a masks texture already in the project: the packed map of one of the instances of this material
    replacement = None
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    for data in registry.get_assets_by_path("/Game/Characters/Operators", recursive=True):
        if str(data.asset_class_path.asset_name) != "MaterialInstanceConstant":
            continue
        instance = data.get_asset()
        if instance.get_editor_property("parent") != material:
            continue
        for name in mel.get_texture_parameter_names(instance):
            texture = mel.get_material_instance_texture_parameter_value(instance, name)
            if is_masks(texture):
                replacement = texture
                break
        if replacement:
            break
    if not replacement:
        log("no masks texture found among the instances: nothing changed")
        return
    changed = 0
    for node in graph_nodes(material):
        if not isinstance(node, unreal.MaterialExpressionTextureSampleParameter2D):
            continue
        texture = node.get_editor_property("texture")
        sampler = node.get_editor_property("sampler_type")
        name = node.get_editor_property("parameter_name")
        log("parameter %s: sampler %s, default %s" % (name, sampler, texture.get_name() if texture else None))
        if sampler == unreal.MaterialSamplerType.SAMPLERTYPE_MASKS and not is_masks(texture):
            node.set_editor_property("texture", replacement)
            changed += 1
            log("  default of %s set to %s" % (name, replacement.get_name()))
    if changed:
        mel.recompile_material(material)
        eal.save_loaded_asset(material, False)
    log("%d default texture(s) changed" % changed)


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    try:
        main()
    except Exception as error:
        log("EXCEPTION %s" % error)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as report:
        report.write("\n".join(lines))
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
