# Strike Force - Lot 20: imports the additions to the kit of Quarry Outpost R4 (runs in the full editor)
#
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nosplash
#                    -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/AssetSetup/import_lot20_assets.py"
# Prerequisite (outside Unreal):
#   blender -b --factory-startup -P Tools/AssetSetup/blender_lot20_kit.py -- <SF_KIT20_FBX>
# Environment: SF_REPORT (report file), SF_QUIT_EDITOR=1, SF_KIT20_FBX (default D:\StrikeForce_Storage\Work\Lot20\kit_fbx),
# SF_REIMPORT (comma separated mesh names imported again over the existing asset).
#
# Uses the helpers of import_lot19_assets.py (same folder). Existing assets are left as they are unless named in SF_REIMPORT.

import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot20", "import_lot20_assets.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
open(REPORT, "w", encoding="utf-8").close()
os.environ["SF_IMPORT_LIBRARY"] = "1"
os.environ["SF_REPORT"] = REPORT
import import_lot19_assets as L19  # noqa: E402

eal = unreal.EditorAssetLibrary
KIT_ROOT = L19.KIT_ROOT
KIT_FBX = os.environ.get("SF_KIT20_FBX", r"D:\StrikeForce_Storage\Work\Lot20\kit_fbx")
REIMPORT = [n for n in os.environ.get("SF_REIMPORT", "").split(",") if n]
log = L19.log

# (mesh, material instance of /Game/Environment/R4Kit/Materials or full path, collision). Material None: the mesh has
# several slots, each named after its instance (MI_R4_<slot name>) by blender_lot20_kit.py
KIT = [
    ("SM_R4_SandbagsWall", "Canvas_Sand", "custom"),
    ("SM_R4_SandbagsWallCorner", "Canvas_Sand", "custom"),
    ("SM_R4_BarrierTall", "Wall_Precast_137", "custom"),
] + [(name, None, "custom") for name in (
    "SM_R4_Hesco", "SM_R4_Hesco3", "SM_R4_Generator", "SM_R4_AmmoCrate", "SM_R4_CableReel", "SM_R4_Shutter", "SM_R4_Awning", "SM_R4_ACUnit", "SM_R4_WaterTank",
    "SM_R4_AntennaMast", "SM_R4_SatDish", "SM_R4_RoofUnit", "SM_R4_LampPost", "SM_R4_FencePanel", "SM_R4_WallTopWire", "SM_R4_Concertina", "SM_R4_CamoNet")]

# surfaces of the kit: instances of the Warehouse world aligned master (name, texture set, tile cm, scalars, vectors, physical material)
SURFACES = [
    ("Geotextile", "WH:Concrete", 60, {"PaintAmount": 1.0, "DetailStrength": 1.2, "RoughnessAdd": 0.2, "MacroStrength": 0.2, "NormalStrength": 1.0}, {"PaintColor": (0.15, 0.132, 0.1)}, L19.WOOD),
    ("Metal_Galvanized", "WH:MetalPanels", 150, {"PaintAmount": 1.0, "DetailStrength": 0.8, "MetallicAdd": 0.55, "RoughnessAdd": -0.08, "MacroStrength": 0.2}, {"PaintColor": (0.30, 0.31, 0.32)}, L19.MET),
    ("Metal_Olive", "WH:MetalPanels", 160, {"PaintAmount": 1.0, "DetailStrength": 0.85, "MetallicAdd": 0.08, "MacroStrength": 0.25}, {"PaintColor": (0.085, 0.10, 0.055)}, L19.MET),
    ("Metal_Sand", "WH:MetalPanels", 160, {"PaintAmount": 1.0, "DetailStrength": 0.85, "MetallicAdd": 0.08, "MacroStrength": 0.25}, {"PaintColor": (0.31, 0.25, 0.165)}, L19.MET),
    ("Metal_White", "WH:MetalPanels", 140, {"PaintAmount": 1.0, "DetailStrength": 0.9, "MetallicAdd": 0.05, "MacroStrength": 0.3}, {"PaintColor": (0.42, 0.42, 0.39)}, L19.MET),
    ("Metal_Corrugated", "WH:RustedMetal", 190, {"MacroStrength": 0.25, "PaintAmount": 0.45, "DetailStrength": 1.0}, {"PaintColor": (0.30, 0.29, 0.27)}, L19.MET),
    ("Wood_Plank", "Q:WoodPlank_1", 180, {"MacroStrength": 0.2, "MetallicScale": 0.0}, {"Tint": (0.85, 0.8, 0.75)}, L19.WOOD),
    ("Rubber_Black", "WH:Concrete", 90, {"PaintAmount": 1.0, "DetailStrength": 0.5, "RoughnessAdd": 0.1}, {"PaintColor": (0.018, 0.018, 0.018)}, L19.WOOD),
    ("Plastic_Black", "WH:MetalPanels", 200, {"PaintAmount": 1.0, "DetailStrength": 0.4, "RoughnessAdd": -0.15, "MetallicScale": 0.0}, {"PaintColor": (0.028, 0.028, 0.032)}, L19.WOOD),
]
# lights that are seen: (name, color, strength)
EMISSIVES = [("Beacon_Red", (1.0, 0.04, 0.02), 14.0), ("Lamp_Glass", (1.0, 0.86, 0.62), 9.0)]


def build_r4_emissive():
    mat, created = L19.load_or_create(MAT_DIR, "M_R4_Emissive", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        if not REBUILD_MATERIALS:
            return mat
        mel.delete_all_material_expressions(mat)
    g = Graph(mat)
    color = g.vector("Color", L19.lc(1.0, 0.9, 0.7))
    g.output(g.mul(color, g.const(0.4)), MP.MP_BASE_COLOR)
    g.output(g.mul(color, g.scalar("Strength", 8.0)), MP.MP_EMISSIVE_COLOR)
    g.output(g.const(0.4), MP.MP_ROUGHNESS)
    mat.set_editor_property("used_with_nanite", True)
    mel.recompile_material(mat)
    L19.counts["materials"] += 1
    log("%s M_R4_Emissive" % ("created" if created else "rebuilt"))
    return mat


def build_surfaces():
    surface_master = eal.load_asset("/Game/Environment/Warehouse/Materials/M_WH_Surface")
    for (name, key, tile, scalars, vectors, pm) in SURFACES:
        tex = L19.surface_textures(key, {})
        values = {"TileSize": tile, "MeanLuminance": 0.105 if key == "WH:Concrete" else 0.1}
        values.update(scalars)
        L19.make_instance(MAT_DIR, "MI_R4_" + name, surface_master, {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}, values, vectors, pm=pm)
    emissive = build_r4_emissive()
    for (name, color, strength) in EMISSIVES:
        L19.make_instance(MAT_DIR, "MI_R4_" + name, emissive, {}, {"Strength": strength}, {"Color": color}, pm=None)



mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
ST = unreal.MaterialSamplerType
MAT_DIR = KIT_ROOT + "/Materials"
DECAL_DIR = MAT_DIR + "/Decals"
DECAL_SOURCES = ["/Game/Environment/Warehouse/MaterialInstances/Decals", "/Game/Environment/MegaScan/MaterialInstances/Decals"]
REBUILD_MATERIALS = os.environ.get("SF_REBUILD_MATERIALS", "0") == "1"


def build_r4_decal():
    """Decal master of R4: the Warehouse decal (color and opacity of one texture, optional normal map) with a fade by
    the angle between the receiving surface and the projection axis. A decal laid on the ground no longer smears up the
    walls and props it crosses, a wall decal no longer wraps around the corner or into a window reveal. The surface
    normal is rebuilt from the screen derivatives of the world position (a DBuffer decal only reads the scene depth);
    ObjectOrientation is the projection axis of the decal."""
    mat, created = L19.load_or_create(MAT_DIR, "M_R4_Decal", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        if not REBUILD_MATERIALS:
            return mat
        mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    g = L19.Graph(mat)
    color = g.texture("DecalMap", eal.load_asset("/Engine/EngineResources/WhiteSquareTexture"), ST.SAMPLERTYPE_COLOR)
    g.output(g.mul(color, g.vector("Tint", L19.lc(1.0, 1.0, 1.0))), MP.MP_BASE_COLOR)
    wp = g.node(unreal.MaterialExpressionWorldPosition)
    surface = g.single(unreal.MaterialExpressionNormalize, g.op(unreal.MaterialExpressionCrossProduct, g.single(unreal.MaterialExpressionDDX, wp), g.single(unreal.MaterialExpressionDDY, wp)))
    facing = g.single(unreal.MaterialExpressionAbs, g.dot(surface, g.node(unreal.MaterialExpressionObjectOrientation)))
    fade = g.saturate(g.mul(g.sub(facing, g.scalar("FadeStart", 0.5, "Projection")), g.scalar("FadeSharpness", 5.0, "Projection")))
    g.output(g.mul(g.saturate(g.mul(color, g.scalar("OpacityScale", 1.0), "A")), fade), MP.MP_OPACITY)
    g.output(g.scalar("Roughness", 0.85), MP.MP_ROUGHNESS)
    g.output(g.const(0.0), MP.MP_METALLIC)
    normal = g.texture("NormalMap", eal.load_asset("/Engine/EngineMaterials/DefaultNormal"), ST.SAMPLERTYPE_NORMAL)
    switch = g.node(unreal.MaterialExpressionStaticSwitchParameter, parameter_name="UseNormalMap", default_value=False, group="Textures")
    g.link(normal, switch, "True")
    g.link(g.const3(0.0, 0.0, 1.0), switch, "False")
    g.output(switch, MP.MP_NORMAL)
    mel.recompile_material(mat)
    L19.counts["materials"] += 1
    log("%s M_R4_Decal" % ("created" if created else "rebuilt"))
    return mat


def decal_twins(master):
    """MI_R4_Decal_<Name>: one instance of the R4 decal master per Warehouse and Megascans decal (same textures and values)"""
    made = 0
    for folder in DECAL_SOURCES:
        for path in eal.list_assets(folder, recursive=False, include_folder=False):
            src = eal.load_asset(path)
            if not isinstance(src, unreal.MaterialInstanceConstant):
                continue
            name = src.get_name().replace("MI_WH_Decal_", "").replace("MI_MS_Decal_", "")
            textures = {k: mel.get_material_instance_texture_parameter_value(src, k) for k in ("DecalMap", "NormalMap")}
            scalars = {k: mel.get_material_instance_scalar_parameter_value(src, k) for k in ("OpacityScale", "Roughness")}
            tint = mel.get_material_instance_vector_parameter_value(src, "Tint")
            use_normal = mel.get_material_instance_static_switch_parameter_value(src, "UseNormalMap")
            L19.make_instance(DECAL_DIR, "MI_R4_Decal_" + name, master, textures, scalars, {"Tint": (tint.r, tint.g, tint.b, tint.a)}, {"UseNormalMap": use_normal})
            made += 1
    eal.save_directory(MAT_DIR, only_if_is_dirty=True, recursive=True)
    log("Decal instances: %d in %s" % (made, DECAL_DIR))


TEX_DIR = KIT_ROOT + "/Textures"
TEX_SRC = os.path.join(HERE, "data", "r4")
TC = unreal.TextureCompressionSettings
TG = unreal.TextureGroup
# (file, sRGB, compression, group): written by make_lot20_textures.py
TEXTURES = [("T_R4_Masks", False, TC.TC_MASKS, TG.TEXTUREGROUP_WORLD_SPECULAR), ("T_R4_ChainLink_D", True, TC.TC_DEFAULT, TG.TEXTUREGROUP_WORLD),
            ("T_R4_ChainLink_N", False, TC.TC_NORMALMAP, TG.TEXTUREGROUP_WORLD_NORMAL_MAP), ("T_R4_CamoNet_D", True, TC.TC_DEFAULT, TG.TEXTUREGROUP_WORLD),
            ("T_R4_CamoNet_N", False, TC.TC_NORMALMAP, TG.TEXTUREGROUP_WORLD_NORMAL_MAP)]
SIGNS = ["MotorPool", "CommandPost", "Barracks", "Crusher", "Tower", "Restricted", "Danger", "Speed", "Fuel", "Checkpoint"]


def import_textures():
    out = {}
    for name, srgb, compression, group in TEXTURES + [("T_R4_Sign_" + n, True, TC.TC_DEFAULT, TG.TEXTUREGROUP_WORLD) for n in SIGNS]:
        source = os.path.join(TEX_SRC, name + ".png")
        path = TEX_DIR + "/" + name
        if not os.path.exists(source):
            log("ERROR missing texture file %s" % source)
            continue
        if not eal.does_asset_exist(path) or name in REIMPORT or "textures" in REIMPORT:
            L19.import_task(source, TEX_DIR, name)
            L19.counts["textures"] += 1
        texture = eal.load_asset(path)
        if texture is None:
            log("ERROR texture %s not imported" % name)
            continue
        texture.set_editor_property("srgb", srgb)
        texture.set_editor_property("compression_settings", compression)
        texture.set_editor_property("lod_group", group)
        eal.save_loaded_asset(texture, only_if_is_dirty=True)
        out[name] = texture
    log("Textures: %d" % len(out))
    return out


class Graph(L19.Graph):
    def max(self, a, b):
        return self.op(unreal.MaterialExpressionMax, a, b)

    def append(self, a, b):
        return self.op(unreal.MaterialExpressionAppendVector, a, b)

    def one_minus(self, a):
        return self.single(unreal.MaterialExpressionOneMinus, a)

    def ge(self, a, b):
        """1 when a >= b, else 0"""
        expr = self.node(unreal.MaterialExpressionIf)
        one, zero = self.const(1.0), self.const(0.0)
        self.link(a, expr, "A")
        self.link(b, expr, "B")
        self.link(one, expr, "A > B")
        self.link(one, expr, "A == B")
        self.link(zero, expr, "A < B")
        return expr

    def cpd(self, name, index, default, group="Per object"):
        """Scalar read from the custom primitive data of the mesh component (one value per object, no extra instance)"""
        expr = self.scalar(name, default, group)
        expr.set_editor_property("use_custom_primitive_data", True)
        expr.set_editor_property("primitive_data_index", index)
        return expr

    def switch(self, name, when_true, when_false, default=False, group="Mapping"):
        expr = self.node(unreal.MaterialExpressionStaticSwitchParameter, parameter_name=name, default_value=default, group=group)
        self.link(when_true, expr, "True")
        self.link(when_false, expr, "False")
        return expr


def build_r4_wall(masks):
    """Wall master of R4: the world aligned painted surface of M_WH_Surface, aged. Over the paint: patches where the
    plaster fell off (bare concrete, a dark rim), cloudy soiling, pits, dust thrown up from the ground at the foot of the
    wall, rain streaks under the top of the wall. The heights come from the object: custom primitive data 0 and 1 hold
    the ground and the roof levels of the building (set by the map builder on each wall piece), or, with HeightFromPivot,
    the pivot of the mesh is its foot and ObjectHeight its height (T-walls, barriers). The masks are the four channels of
    T_R4_Masks, sampled with the same world aligned mapping at three scales."""
    mat, created = L19.load_or_create(MAT_DIR, "M_R4_Wall", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        if not REBUILD_MATERIALS:
            return mat
        mel.delete_all_material_expressions(mat)
    defaults = {s_: eal.load_asset(L19.WH_TEX + "T_WH_Concrete_%s" % s_) for s_ in ("D", "N", "ORM")}
    g = Graph(mat)
    wp = g.node(unreal.MaterialExpressionWorldPosition)
    a = g.single(unreal.MaterialExpressionAbs, g.node(unreal.MaterialExpressionVertexNormalWS))
    ax, ay, az = g.mask(a, "r"), g.mask(a, "g"), g.mask(a, "b")
    x_over_y = g.ge(ax, ay)
    z_dominant = g.ge(az, g.max(ax, ay))
    wpf = g.mul(wp, g.const3(1.0, 1.0, -1.0))
    uv_cm = g.lerp(g.lerp(g.mask(wpf, "rb"), g.mask(wpf, "gb"), x_over_y), g.mask(wpf, "rg"), z_dominant)
    uv = g.div(uv_cm, g.scalar("TileSize", 320.0, "Mapping"))
    color = g.texture("BaseColorMap", defaults["D"], ST.SAMPLERTYPE_COLOR, uv)
    normal = g.texture("NormalMap", defaults["N"], ST.SAMPLERTYPE_NORMAL, uv)
    orm = g.texture("ORMMap", defaults["ORM"], ST.SAMPLERTYPE_MASKS, uv)
    m_large = g.texture("MasksMap", masks, ST.SAMPLERTYPE_MASKS, g.div(uv_cm, g.scalar("MaskTileLarge", 760.0, "Mapping")))
    m_small = g.node(unreal.MaterialExpressionTextureSample, texture=masks, sampler_type=ST.SAMPLERTYPE_MASKS)
    g.link(g.div(uv_cm, g.scalar("MaskTileSmall", 210.0, "Mapping")), m_small, "UVs")
    m_streak = g.node(unreal.MaterialExpressionTextureSample, texture=masks, sampler_type=ST.SAMPLERTYPE_MASKS)
    g.link(g.div(uv_cm, g.append(g.scalar("StreakTileU", 330.0, "Mapping"), g.scalar("StreakTileV", 1100.0, "Mapping"))), m_streak, "UVs")

    rgb = g.mask(color, "rgb")
    gray = g.node(unreal.MaterialExpressionDesaturation)
    g.link(rgb, gray, "")
    g.link(g.const(1.0), gray, "Fraction")
    detail = g.lerp(g.const(1.0), g.div(gray, g.scalar("MeanLuminance", 0.105, "Paint")), g.scalar("DetailStrength", 0.6, "Paint"))
    paint = g.mul(g.vector("PaintColor", L19.lc(0.3, 0.26, 0.2), "Paint"), detail)
    bare = g.mul(rgb, g.vector("BareTint", L19.lc(1.25, 1.2, 1.1), "Damage"))
    vertical = g.one_minus(az)

    # heights above the ground and under the top of the wall
    actor_z = g.mask(g.node(unreal.MaterialExpressionActorPositionWS), "b")
    ground_z = g.switch("HeightFromPivot", actor_z, g.cpd("GroundZ", 0, -100000.0))
    roof_z = g.switch("HeightFromPivot", g.add(actor_z, g.scalar("ObjectHeight", 360.0, "Mapping")), g.cpd("RoofZ", 1, 100000.0))
    wz = g.mask(wp, "b")
    h = g.sub(wz, ground_z)
    t = g.sub(roof_z, wz)

    # plaster fallen off: the large blobs, broken by the fine grunge, more of it near the ground
    base_boost = g.mul(g.saturate(g.one_minus(g.div(h, g.scalar("DamageBaseHeight", 140.0, "Damage")))), g.scalar("DamageBaseBoost", 0.22, "Damage"))
    dm = g.add(g.add(g.mask(m_large, "r"), g.mul(g.sub(g.mask(m_small, "g"), g.const(0.5)), g.const(0.3))), base_boost)
    damage = g.mul(g.mul(g.saturate(g.mul(g.sub(dm, g.scalar("DamageThreshold", 0.74, "Damage")), g.scalar("DamageSharpness", 16.0, "Damage"))),
                         g.scalar("DamageAmount", 1.0, "Damage")), vertical)
    rim = g.mul(g.mul(damage, g.one_minus(damage)), g.const(4.0))
    base = g.lerp(paint, bare, damage)
    base = g.mul(base, g.one_minus(g.mul(rim, g.scalar("DamageRim", 0.5, "Damage"))))
    # soiling and pits
    strength = g.scalar("GrungeStrength", 0.22, "Soiling")
    base = g.mul(base, g.lerp(g.one_minus(strength), g.add(g.const(1.0), g.mul(strength, g.const(0.6))), g.mask(m_large, "g")))
    base = g.mul(base, g.one_minus(g.mul(g.mask(m_small, "r", "A"), g.scalar("SpeckStrength", 0.3, "Soiling"))))
    # dust at the foot of the wall
    foot = g.saturate(g.one_minus(g.div(h, g.scalar("DirtHeight", 95.0, "Soiling"))))
    foot_mask = g.mul(g.saturate(g.mul(g.mul(g.mul(foot, foot), g.add(g.const(0.45), g.mul(g.mask(m_small, "g"), g.const(1.3)))), g.scalar("DirtStrength", 0.9, "Soiling"))), vertical)
    base = g.lerp(base, g.mul(g.vector("DirtColor", L19.lc(0.21, 0.155, 0.105), "Soiling"), g.lerp(g.const(0.85), detail, g.const(0.5))), foot_mask)
    # rain streaks under the top of the wall
    top = g.saturate(g.one_minus(g.div(t, g.scalar("StreakLength", 280.0, "Soiling"))))
    streak_mask = g.mul(g.saturate(g.mul(g.mul(g.mask(m_streak, "b"), top), g.scalar("StreakStrength", 0.85, "Soiling"))), vertical)
    base = g.lerp(base, g.mul(base, g.vector("StreakColor", L19.lc(0.40, 0.36, 0.31), "Soiling")), streak_mask)
    rough = g.add(g.add(g.mul(orm, g.scalar("RoughnessScale", 1.0), "G"), g.scalar("RoughnessAdd", 0.0)), g.add(g.mul(damage, g.const(0.08)), g.mul(foot_mask, g.const(0.12))))
    rough = g.saturate(rough)
    # Lot 24, cycle 41: the walls in the rain. Under the night rain of Dockside the T-walls kept the dry beige of the
    # quarry and read as smooth clay boards under the sodium lamps (review rev47_4, film_dock_v). The Wetness of the wind
    # collection (AShooterWeather, the amount of the rain of the map, 0 without rain and in the editor) darkens the
    # concrete and makes it shine, more on the tops and the streaks under them, where the water runs
    wind_mpc = eal.load_asset("/Game/Environment/Shared/MPC_SF_Wind") if eal.does_asset_exist("/Game/Environment/Shared/MPC_SF_Wind") else None
    if wind_mpc is not None and "Wetness" in [str(q.get_editor_property("parameter_name")) for q in wind_mpc.get_editor_property("scalar_parameters")]:
        wetness = g.node(unreal.MaterialExpressionCollectionParameter, collection=wind_mpc, parameter_name="Wetness")
        exposure = g.lerp(g.scalar("WetSide", 0.7, "Weather"), g.const(1.0), g.saturate(g.add(az, streak_mask)))
        wet = g.mul(wetness, exposure)
        base = g.mul(base, g.one_minus(g.mul(wet, g.scalar("WetDarken", 0.42, "Weather"))))
        rough = g.lerp(rough, g.scalar("WetRoughness", 0.28, "Weather"), g.mul(wet, g.const(0.85)))
    g.output(base, MP.MP_BASE_COLOR)
    g.output(rough, MP.MP_ROUGHNESS)
    g.output(g.const(0.0), MP.MP_METALLIC)
    g.output(orm, MP.MP_AMBIENT_OCCLUSION, "R")
    g.output(g.lerp(g.const3(0.0, 0.0, 1.0), g.mask(normal, "rgb"), g.add(g.scalar("NormalStrength", 0.8), g.mul(damage, g.const(0.5)))), MP.MP_NORMAL)
    mat.set_editor_property("used_with_nanite", True)
    mel.recompile_material(mat)
    L19.counts["materials"] += 1
    log("%s M_R4_Wall" % ("created" if created else "rebuilt"))
    return mat


def build_r4_masked(default_color, default_normal):
    """Masked, two sided, UV mapped: chain-link mesh, camouflage net (color with the opacity in alpha, normal map)"""
    mat, created = L19.load_or_create(MAT_DIR, "M_R4_Masked", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        if not REBUILD_MATERIALS:
            return mat
        mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.4)
    # Lot 24: the camouflage nets let the sun through (setup_lot24_camonet.py): Two Sided Foliage, subsurface color =
    # base color x Transmission, 0 by default (chain-link), 1.5 on MI_R4_CamoNet
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    g = Graph(mat)
    tc = g.node(unreal.MaterialExpressionTextureCoordinate)
    uv = g.mul(tc, g.scalar("UVScale", 1.0, "Mapping"))
    color = g.texture("DiffuseMap", default_color, ST.SAMPLERTYPE_COLOR, uv)
    normal = g.texture("NormalMap", default_normal, ST.SAMPLERTYPE_NORMAL, uv)
    base = g.mul(g.mask(color, "rgb"), g.vector("Tint", L19.lc(1.0, 1.0, 1.0)))
    g.output(base, MP.MP_BASE_COLOR)
    g.output(g.mul(base, g.scalar("Transmission", 0.0)), MP.MP_SUBSURFACE_COLOR)
    g.output(color, MP.MP_OPACITY_MASK, "A")
    g.output(g.scalar("Roughness", 0.7), MP.MP_ROUGHNESS)
    g.output(g.scalar("Metallic", 0.0), MP.MP_METALLIC)
    g.output(normal, MP.MP_NORMAL)
    mat.set_editor_property("used_with_nanite", True)
    mel.recompile_material(mat)
    L19.counts["materials"] += 1
    log("%s M_R4_Masked" % ("created" if created else "rebuilt"))
    return mat


CON = L19.CON
MET = L19.MET
# (name, scalars, vectors, switches): instances of M_R4_Wall on the Warehouse concrete textures
WALLS = [
    ("Wall_Sand", {"StreakLength": 190.0, "DetailStrength": 0.55, "DamageThreshold": 0.72}, {"PaintColor": (0.33, 0.27, 0.19), "BareTint": (0.82, 0.8, 0.78)}, {}),
    ("Wall_Gray", {"StreakLength": 190.0, "DetailStrength": 0.6, "DamageThreshold": 0.74}, {"PaintColor": (0.21, 0.21, 0.20)}, {}),
    ("Wall_Olive", {"StreakLength": 190.0, "DetailStrength": 0.6, "DamageThreshold": 0.73}, {"PaintColor": (0.16, 0.16, 0.11), "BareTint": (1.6, 1.5, 1.35)}, {}),
    ("Wall_Interior", {"DetailStrength": 0.45, "DamageThreshold": 0.82, "DirtHeight": 45.0, "DirtStrength": 0.6, "StreakStrength": 0.0, "GrungeStrength": 0.16},
     {"PaintColor": (0.19, 0.185, 0.17)}, {}),
    ("Wall_Concrete", {"StreakLength": 190.0, "DetailStrength": 1.0, "DamageThreshold": 0.80, "TileSize": 280.0}, {"PaintColor": (0.27, 0.255, 0.23), "BareTint": (0.8, 0.78, 0.74)}, {}),
    ("Wall_Dark", {"StreakLength": 190.0, "DetailStrength": 0.8, "DamageThreshold": 0.78, "DirtHeight": 70.0}, {"PaintColor": (0.085, 0.085, 0.08), "BareTint": (1.6, 1.55, 1.45)}, {}),
    # precast concrete of the T-walls and barriers: bare concrete (the paint is the concrete color), little broken, soiled and streaked
    ("Wall_Precast_367", {"DetailStrength": 1.0, "DamageThreshold": 0.86, "DamageBaseBoost": 0.1, "DirtHeight": 80.0, "StreakLength": 240.0, "ObjectHeight": 367.0, "TileSize": 260.0},
     {"PaintColor": (0.26, 0.245, 0.22), "BareTint": (0.85, 0.82, 0.78)}, {"HeightFromPivot": True}),
    ("Wall_Precast_247", {"DetailStrength": 1.0, "DamageThreshold": 0.86, "DamageBaseBoost": 0.1, "DirtHeight": 80.0, "StreakLength": 190.0, "ObjectHeight": 247.0, "TileSize": 260.0},
     {"PaintColor": (0.26, 0.245, 0.22), "BareTint": (0.85, 0.82, 0.78)}, {"HeightFromPivot": True}),
    ("Wall_Precast_137", {"DetailStrength": 1.0, "DamageThreshold": 0.86, "DamageBaseBoost": 0.12, "DirtHeight": 60.0, "StreakLength": 90.0, "ObjectHeight": 137.0, "TileSize": 260.0},
     {"PaintColor": (0.26, 0.245, 0.22), "BareTint": (0.85, 0.82, 0.78)}, {"HeightFromPivot": True}),
    ("Wall_Precast_81", {"DetailStrength": 1.0, "DamageThreshold": 0.86, "DamageBaseBoost": 0.12, "DirtHeight": 45.0, "StreakLength": 55.0, "ObjectHeight": 81.0, "TileSize": 260.0},
     {"PaintColor": (0.26, 0.245, 0.22), "BareTint": (0.85, 0.82, 0.78)}, {"HeightFromPivot": True}),
]
# kit meshes that take the precast instances as their own material
PRECAST = {"SM_R4_TWall": "Wall_Precast_367", "SM_R4_TWallLow": "Wall_Precast_247", "SM_R4_BarrierTall": "Wall_Precast_137", "SM_R4_Jersey": "Wall_Precast_81"}


def steps():
    L19.sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    log("Textures (Lot 20)")
    tex = import_textures()
    yield
    log("Materials (Lot 20)")
    decal_master = build_r4_decal()
    decal_twins(decal_master)
    for name in SIGNS:
        L19.make_instance(DECAL_DIR, "MI_R4_Decal_Sign_" + name, decal_master, {"DecalMap": tex.get("T_R4_Sign_" + name)}, {"Roughness": 0.55, "FadeStart": 0.6}, {}, {"UseNormalMap": False})
    yield
    wall = build_r4_wall(tex["T_R4_Masks"])
    for name, scalars, vectors, switches in WALLS:
        L19.make_instance(MAT_DIR, "MI_R4_" + name, wall, {}, scalars, vectors, switches, CON)
    build_surfaces()
    masked = build_r4_masked(tex["T_R4_ChainLink_D"], tex["T_R4_ChainLink_N"])
    L19.make_instance(MAT_DIR, "MI_R4_ChainLink", masked, {"DiffuseMap": tex["T_R4_ChainLink_D"], "NormalMap": tex["T_R4_ChainLink_N"]}, {"Metallic": 0.7, "Roughness": 0.5}, {}, {}, MET)
    L19.make_instance(MAT_DIR, "MI_R4_CamoNet", masked, {"DiffuseMap": tex["T_R4_CamoNet_D"], "NormalMap": tex["T_R4_CamoNet_N"]}, {"Roughness": 0.9, "Transmission": 1.5}, {}, {}, None)
    eal.save_directory(MAT_DIR, only_if_is_dirty=True, recursive=True)
    for mesh_name, mi_name in PRECAST.items():
        mesh = eal.load_asset(KIT_ROOT + "/Meshes/" + mesh_name)
        mi = eal.load_asset(MAT_DIR + "/MI_R4_" + mi_name)
        if mesh and mi:
            mesh.set_material(0, mi)
            eal.save_loaded_asset(mesh, only_if_is_dirty=False)
    yield
    log("Kit meshes (Lot 20)")
    for (name, material, collision) in KIT:
        fbx = os.path.join(KIT_FBX, name + ".fbx")
        folder = KIT_ROOT + "/Meshes"
        path = folder + "/" + name
        if not os.path.exists(fbx):
            log("ERROR missing file %s" % fbx)
            continue
        if not eal.does_asset_exist(path) or name in REIMPORT:
            # Blender writes meters with a unit scale the legacy importer ignores: x100 (UCX collisions follow)
            L19.import_task(fbx, folder, name, L19.fbx_options(True, 100.0))
            L19.counts["meshes"] += 1
        mesh = eal.load_asset(path)
        if mesh is None:
            log("ERROR kit mesh %s not imported" % name)
            continue
        if material is None:
            # one instance per slot, by slot name; the first one goes through setup_mesh
            slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
            mis = [eal.load_asset(KIT_ROOT + "/Materials/MI_R4_" + slot) for slot in slots]
            missing = [slot for slot, m in zip(slots, mis) if m is None]
            if missing:
                log("ERROR %s: no instance MI_R4_ for the slots %s" % (name, missing))
                continue
            for index, m in enumerate(mis):
                mesh.set_material(index, m)
            mi = mis[0]
        else:
            mi = eal.load_asset(material if material.startswith("/Game") else KIT_ROOT + "/Materials/MI_R4_" + material)
        if mi is None:
            log("ERROR material %s missing for %s" % (material, name))
            continue
        body = mesh.get_editor_property("body_setup")
        agg = body.get_editor_property("agg_geom") if body else None
        n_convex = len(agg.get_editor_property("convex_elems")) if agg else -1
        log("  %-28s %s, %d UCX convex pieces, %d material slots" % (name, L19.setup_mesh(mesh, "simple", mi, keep_custom=True), n_convex,
                                                                    len(mesh.get_editor_property("static_materials"))))
        eal.save_loaded_asset(mesh, only_if_is_dirty=True)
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


# Lot 24, cycle 41: used as a library (setup_lot24_wet_walls.py builds M_R4_Wall again), nothing runs
if os.environ.get("SF_LOT20_LIBRARY", "0") != "1":
    runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
