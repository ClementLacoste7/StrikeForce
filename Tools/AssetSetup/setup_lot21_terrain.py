# Strike Force - Lot 21: layered ground of Quarry Outpost R4. Run in the full editor (Tools/Automation/run_editor.ps1).
#
#   T_R4_Ground_A/B/C  masks of the layers over the playable area (Tools/MapBuilders/make_r4_ground_masks.py)
#   M_R4_Terrain       the ground of the Quarry pack (boulder, stone ground and soil blended by the map of the pack), then
#                      real layers blended on top by the masks, each one breaking up along its own relief: packed dirt,
#                      gravel, concrete, asphalt, sand; wheel ruts, damp earth and a large scale variation of the brightness
#   MI_R4_Terrain      instance given to the terrain by the map builder (values of the ground of the pack, bounds of the masks)
#
# The terrain of the pack and its material are not modified: the older maps keep them.
# Environment: SF_REPORT (report file), SF_LOT21_TEXTURES (folder of the PNG files), SF_BOUNDS (x0,x1,y0,y1 of the masks)
import os
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["SF_IMPORT_LIBRARY"] = "1"
from setup_weapon_feel_assets import Graph, lc, load_or_create

REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "Lot21", "terrain_setup.txt"))
TEX_SRC = os.environ.get("SF_LOT21_TEXTURES", "D:/StrikeForce_Storage/Work/Lot21/textures")
BOUNDS = [float(v) for v in os.environ.get("SF_BOUNDS", "-7000,3400,-4400,4400").split(",")]

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
SAMPLER = unreal.MaterialSamplerType
KIT = "/Game/Environment/R4Kit"
QUARRY = "/Game/Environment/Quarry"
MS_TEX = "/Game/Environment/MegaScan/Textures"
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot21Terrain] " + str(text))


def find_texture(name):
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    for data in registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "Texture2D"), True):
        if str(data.asset_name) == name:
            return unreal.load_asset(str(data.package_name))
    log("ERROR texture %s not found" % name)
    return None


# layer: textures (color, normal, packed maps with the roughness in green and a relief in red), size of a tile in cm,
# contrast of the break up along the relief
LAYERS = [
    ("Packed", ("T_MS_PackedDirt_D", "T_MS_PackedDirt_N", "T_MS_PackedDirt_ORM"), 350.0),
    ("Gravel", ("T_MS_MudGravel_D", "T_MS_MudGravel_N", "T_MS_MudGravel_ORM"), 300.0),
    ("Concrete", ("T_WH_Concrete_D", "T_WH_Concrete_N", "T_WH_Concrete_ORM"), 420.0),
    ("Asphalt", ("T_Asphalt_Quarry_BC", "T_Asphalt_Quarry_N", "T_Asphalt_Quarry_DRO"), 500.0),
    ("Sand", ("T_MS_CompactedSand_D", "T_MS_CompactedSand_N", "T_MS_CompactedSand_ORM"), 350.0),
]
# mask texture and channel of each layer
MASK_OF = {"Gravel": ("A", "r"), "Packed": ("A", "g"), "Sand": ("A", "b"), "Asphalt": ("B", "r"), "Concrete": ("B", "g")}


def import_masks():
    out = {}
    for letter in ("A", "B", "C"):
        name = "T_R4_Ground_" + letter
        source = os.path.join(TEX_SRC, name + ".png")
        if not os.path.exists(source):
            log("ERROR missing %s (run Tools/MapBuilders/make_r4_ground_masks.py)" % source)
            return None
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", source)
        task.set_editor_property("destination_path", KIT + "/Textures")
        task.set_editor_property("destination_name", name)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", False)
        tools.import_asset_tasks([task])
        tex = eal.load_asset(KIT + "/Textures/" + name)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
        tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        eal.save_loaded_asset(tex, False)
        out[letter] = tex
    log("masks imported: %s" % sorted(out))
    return out


def clear_material(mat):
    """Empties the graph of a material. One call of the editing library leaves part of a large graph behind (nodes that
    then fail the compilation): repeated until nothing is left"""
    for _ in range(12):
        count = mel.get_num_material_expressions(mat)
        if count == 0:
            return
        mel.delete_all_material_expressions(mat)
        if mel.get_num_material_expressions(mat) == count:
            break
    log("WARNING %d expressions could not be removed from %s" % (mel.get_num_material_expressions(mat), mat.get_name()))


def sat(g, a):
    return g.single(unreal.MaterialExpressionSaturate, a)


def lerp(g, a, b, alpha):
    node = g.node(unreal.MaterialExpressionLinearInterpolate)
    g.link(a, node, "A")
    g.link(b, node, "B")
    g.link(alpha, node, "Alpha")
    return node


def lerp_c(g, a, b, alpha):
    node = g.node(unreal.MaterialExpressionLinearInterpolate, const_a=a, const_b=b)
    g.link(alpha, node, "Alpha")
    return node


def function_call(g, path, inputs=()):
    node = g.node(unreal.MaterialExpressionMaterialFunctionCall)
    function = unreal.load_asset(path)
    if function is None:
        raise RuntimeError("material function %s not found" % path)
    node.set_material_function(function)
    for name, source, output in inputs:
        if not mel.connect_material_expressions(source, output, node, name):
            log("WARNING input %s of %s not connected" % (name, path))
    return node


def build_material(masks):
    mat, created = load_or_create(KIT + "/Materials", "M_R4_Terrain", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        clear_material(mat)
    g = Graph(mat)
    shared_wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    shared_clamp = unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS

    # ---- the ground of the pack, as its own master material builds it
    functions = QUARRY + "/Materials/MaterialFunctions/"
    boulder, stone, soil = (function_call(g, functions + name) for name in ("MF_Boulder", "MF_StoneGround", "MF_Soil"))
    pack_map = g.node(unreal.MaterialExpressionTextureSample, texture=unreal.load_asset(QUARRY + "/Textures/MaskTextures/T_Base_RGB"), sampler_type=SAMPLER.SAMPLERTYPE_COLOR)

    def blend(a, b, channel):
        node = g.node(unreal.MaterialExpressionBlendMaterialAttributes)
        mel.connect_material_expressions(a, "", node, "A")
        mel.connect_material_expressions(b, "", node, "B")
        mel.connect_material_expressions(pack_map, channel, node, "Alpha")
        return node

    native = g.node(unreal.MaterialExpressionBreakMaterialAttributes)
    if not mel.connect_material_expressions(blend(blend(boulder, stone, "R"), soil, "B"), "", native, ""):
        mel.connect_material_expressions(blend(blend(boulder, stone, "R"), soil, "B"), "", native, "Attr")

    def native_out(name):
        node = g.node(unreal.MaterialExpressionReroute)
        if not mel.connect_material_expressions(native, name, node, ""):
            log("WARNING output %s of the ground of the pack not connected" % name)
        return node

    roads = g.node(unreal.MaterialExpressionTextureSample, texture=unreal.load_asset(QUARRY + "/Textures/MaskTextures/T_Base_N"), sampler_type=SAMPLER.SAMPLERTYPE_NORMAL)
    flat_roads = function_call(g, "/Engine/Functions/Engine_MaterialFunctions01/Texturing/FlattenNormal", (("Normal", roads, "RGB"), ("Flatness", g.scalar("NormalInt_Roads", 0.5), "")))
    combined = function_call(g, "/Engine/Functions/Engine_MaterialFunctions02/Utility/BlendAngleCorrectedNormals",
                             (("BaseNormal", native_out("Normal"), ""), ("AdditionalNormal", flat_roads, "")))
    normal = function_call(g, "/Engine/Functions/Engine_MaterialFunctions01/Texturing/FlattenNormal", (("Normal", combined, ""), ("Flatness", g.scalar("NormalInt", 0.0), "")))
    color = native_out("BaseColor")
    rough = sat(g, g.mul(native_out("Roughness"), g.scalar("Roughness", 1.0)))
    occlusion = native_out("AmbientOcclusion")

    # ---- masks over the playable area, faded where the ground is steep (rock faces keep the ground of the pack)
    position = g.single(unreal.MaterialExpressionComponentMask, g.node(unreal.MaterialExpressionWorldPosition), r=True, g=True, b=False, a=False)
    origin = g.single(unreal.MaterialExpressionComponentMask, g.vector("MaskOrigin", lc(BOUNDS[0], BOUNDS[2], 0.0)), r=True, g=True, b=False, a=False)
    size = g.single(unreal.MaterialExpressionComponentMask, g.vector("MaskSize", lc(BOUNDS[1] - BOUNDS[0], BOUNDS[3] - BOUNDS[2], 1.0)), r=True, g=True, b=False, a=False)
    mask_uv = g.op(unreal.MaterialExpressionDivide, g.sub(position, origin), size)
    samples = {}
    for letter, tex in masks.items():
        node = g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="Mask" + letter, texture=tex, sampler_type=SAMPLER.SAMPLERTYPE_MASKS, sampler_source=shared_clamp)
        g.link(mask_uv, node, "UVs")
        samples[letter] = node
    up = g.mask(g.node(unreal.MaterialExpressionVertexNormalWS), "b")
    level = sat(g, g.mul_c(g.sub_c(up, 0.72), 6.0))
    # inside the area of the masks only (the textures clamp at their edges, where every layer is already faded out)

    # ---- layers
    contrast = g.scalar("BreakUpContrast", 0.6)
    softness = g.scalar("BreakUpSoftness", 0.25)
    flat = g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(0.0, 0.0, 1.0))
    for name, (color_name, normal_name, packed_name), tile in LAYERS:
        uv = g.op(unreal.MaterialExpressionDivide, position, g.scalar(name + "Tile", tile))
        maps = []
        for parameter, texture_name, sampler in (("Color", color_name, SAMPLER.SAMPLERTYPE_COLOR), ("Normal", normal_name, SAMPLER.SAMPLERTYPE_NORMAL),
                                                 ("Packed", packed_name, SAMPLER.SAMPLERTYPE_MASKS)):
            node = g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name=name + parameter, texture=find_texture(texture_name), sampler_type=sampler,
                          sampler_source=shared_wrap)
            g.link(uv, node, "UVs")
            maps.append(node)
        layer_color, layer_normal, layer_packed = maps
        letter, channel = MASK_OF[name]
        amount = g.mul(g.mask(samples[letter], channel), level)
        # break up: the high parts of the layer (red of its packed map) come through first
        relief = g.mask(layer_packed, "r")
        alpha = sat(g, g.add_c(g.op(unreal.MaterialExpressionDivide, g.add(g.sub_c(amount, 0.5), g.mul(g.sub_c(relief, 0.5), contrast)), softness), 0.5))
        alpha = g.mul(alpha, g.scalar(name + "Amount", 1.0))
        color = lerp(g, color, g.mul(layer_color, g.vector(name + "Tint", lc(1.0, 1.0, 1.0))), alpha)
        rough = lerp(g, rough, sat(g, g.mul(g.mask(layer_packed, "g"), g.scalar(name + "Roughness", 1.0))), alpha)
        occlusion = lerp(g, occlusion, relief if name != "Asphalt" else g.const(1.0), alpha)
        normal = lerp(g, normal, lerp(g, flat, layer_normal, g.scalar(name + "Relief", 1.0)), alpha)

    # ---- wheel ruts, damp earth, large scale variation
    ruts = g.mul(g.mask(samples["C"], "r"), level)
    damp = g.mul(g.mask(samples["B"], "b"), level)
    macro = g.mask(samples["C"], "g")
    color = g.mul(color, lerp_c(g, 1.0, 0.58, g.mul(ruts, g.scalar("RutStrength", 1.0))))
    color = g.mul(color, lerp_c(g, 1.0, 0.70, g.mul(damp, g.scalar("DampStrength", 1.0))))
    variation = g.add_c(macro, 0.5)
    color = g.mul(color, lerp(g, g.const(1.0), variation, g.scalar("MacroStrength", 0.55)))
    color = g.mul(color, g.vector("GroundTint", lc(1.0, 1.0, 1.0)))
    rough = sat(g, g.sub(rough, g.mul_c(damp, 0.12)))
    normal = lerp(g, normal, flat, g.mul_c(ruts, 0.6))

    g.output(color, MP.MP_BASE_COLOR)
    g.output(rough, MP.MP_ROUGHNESS)
    g.output(g.const(0.3), MP.MP_SPECULAR)
    g.output(occlusion, MP.MP_AMBIENT_OCCLUSION)
    g.output(g.single(unreal.MaterialExpressionNormalize, normal), MP.MP_NORMAL)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material M_R4_Terrain built (%d expressions)" % mel.get_num_material_expressions(mat))
    return mat


def build_instance(master):
    source = unreal.load_asset(QUARRY + "/Materials/Base/MI_Base")
    mi, _ = load_or_create(KIT + "/Materials", "MI_R4_Terrain", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, master)
    # the values the pack gives to its ground
    copied = {}
    for name in mel.get_scalar_parameter_names(source):
        value = mel.get_material_instance_scalar_parameter_value(source, name)
        # the return value of the setter is not reliable: the value is read back
        mel.set_material_instance_scalar_parameter_value(mi, name, value)
        copied[str(name)] = round(mel.get_material_instance_scalar_parameter_value(mi, name), 3)
    mel.set_material_instance_vector_parameter_value(mi, "MaskOrigin", lc(BOUNDS[0], BOUNDS[2], 0.0))
    mel.set_material_instance_vector_parameter_value(mi, "MaskSize", lc(BOUNDS[1] - BOUNDS[0], BOUNDS[3] - BOUNDS[2], 1.0))
    # bullets, steps and impacts read the surface from the material: the ground of the quarry is dirt
    physical = source.get_physical_material()
    if physical:
        mi.set_editor_property("phys_material", physical)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
    log("instance MI_R4_Terrain: pack values %s, physical material %s" % (copied, physical.get_name() if physical else None))


def main():
    try:
        masks = import_masks()
        if masks:
            build_instance(build_material(masks))
        for path in (KIT + "/Materials/M_R4_Terrain", KIT + "/Materials/MI_R4_Terrain", KIT + "/Textures/T_R4_Ground_A"):
            log("CHECK %s exists=%s" % (path, eal.does_asset_exist(path)))
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
