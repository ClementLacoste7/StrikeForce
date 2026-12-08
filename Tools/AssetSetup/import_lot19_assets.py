# Strike Force - Lot 19: imports the assets of Quarry Outpost R4 (runs in the full editor)
#
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nosplash
#                    -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/AssetSetup/import_lot19_assets.py"
# Prerequisites (outside Unreal):
#   python Tools/AssetSetup/prepare_lot19_megascan.py              Megascans textures (2K/1K, DirectX normals, ORM)
#   blender -b --factory-startup -P Tools/AssetSetup/blender_lot19_kit.py -- <SF_KIT_FBX>   T-walls, barriers, sandbags, stairs
# Environment: SF_REPORT (report file), SF_QUIT_EDITOR=1, SF_KIT_FBX (default D:\StrikeForce_Storage\Work\Lot19\kit_fbx).
#
# Creates, without touching any existing asset (the Warehouse masters M_WH_Surface / M_WH_Decal are only used as parents):
#   /Game/Environment/MegaScan/Textures, Materials (M_MS_PropPaint, M_MS_GroundDecal), MaterialInstances, Meshes/<category>
#   /Game/Environment/R4Kit/Meshes (SM_R4_*), /Game/Environment/R4Kit/Materials (MI_R4_*: building and kit surfaces)
# Every mesh: Nanite, the collision of the catalog (box, complex as simple, none; the kit has its own UCX pieces).
# Steps spread over editor frames and saved as they go (the development PC has 16 GB of RAM).

import json
import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lot19_megascan_catalog as C  # noqa: E402

ROOT = C.CONTENT_ROOT
TEX_DIR = ROOT + "/Textures"
MESH_DIR = ROOT + "/Meshes"
MAT_DIR = ROOT + "/Materials"
MI_DIR = ROOT + "/MaterialInstances"
KIT_ROOT = "/Game/Environment/R4Kit"
KIT_FBX = os.environ.get("SF_KIT_FBX", r"D:\StrikeForce_Storage\Work\Lot19\kit_fbx")
WH_MI = "/Game/Environment/Warehouse/MaterialInstances/Surfaces/"
WH_TEX = "/Game/Environment/Warehouse/Textures/Surfaces/"
Q_TEX = "/Game/Environment/Quarry/Textures/MeshTextures/"
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot19", "import_lot19_assets.txt"))
# SF_IMPORT_LIBRARY=1: imported by a later lot for its helpers (no report reset, no run)
LIBRARY = os.environ.get("SF_IMPORT_LIBRARY", "0") == "1"
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
if not LIBRARY:
    open(REPORT, "w", encoding="utf-8").close()

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
sme = None
counts = {"textures": 0, "meshes": 0, "materials": 0, "instances": 0}


def log(text):
    unreal.log("[Lot19Import] " + str(text))
    with open(REPORT, "a", encoding="utf-8") as handle:
        handle.write(str(text) + "\n")


def lc(r, g, b, a=1.0):
    return unreal.LinearColor(r, g, b, a)


def load_or_create(folder, name, cls, factory):
    path = folder + "/" + name
    if eal.does_asset_exist(path):
        return eal.load_asset(path), False
    return tools.create_asset(name, folder, cls, factory), True


def import_task(filename, destination_path, destination_name, options=None):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", filename)
    task.set_editor_property("destination_path", destination_path)
    if destination_name:
        task.set_editor_property("destination_name", destination_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    if options is not None:
        task.set_editor_property("options", options)
    tools.import_asset_tasks([task])
    return [str(p) for p in task.get_editor_property("imported_object_paths")]


TEXTURE_SETTINGS = {
    "D": (True, unreal.TextureCompressionSettings.TC_DEFAULT, unreal.TextureGroup.TEXTUREGROUP_WORLD),
    "N": (False, unreal.TextureCompressionSettings.TC_NORMALMAP, unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP),
    "ORM": (False, unreal.TextureCompressionSettings.TC_MASKS, unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR),
}


def import_texture(entry, suffix, subfolder):
    name = "T_%s_%s_%s" % (C.PREFIX, entry["name"], suffix)
    folder = TEX_DIR + "/" + subfolder
    path = folder + "/" + name
    source = None
    for ext in (".jpg", ".png"):
        candidate = os.path.join(C.PREPARED_DIR, entry["name"], name + ext)
        if os.path.exists(candidate):
            source = candidate
    if source is None:
        return None
    if not eal.does_asset_exist(path):
        import_task(source, folder, name)
        counts["textures"] += 1
    texture = eal.load_asset(path)
    if texture is None:
        log("ERROR texture %s not imported" % name)
        return None
    srgb, compression, group = TEXTURE_SETTINGS[suffix]
    texture.set_editor_property("srgb", srgb)
    texture.set_editor_property("compression_settings", compression)
    texture.set_editor_property("lod_group", group)
    return texture


def texture_set(entry, subfolder, suffixes=("D", "N", "ORM")):
    return {s: import_texture(entry, s, subfolder) for s in suffixes}


class Graph:
    def __init__(self, material):
        self.m = material
        self.x = -2400

    def node(self, cls, **props):
        self.x += 30
        expr = mel.create_material_expression(self.m, cls, self.x, 0)
        for key, value in props.items():
            expr.set_editor_property(key, value)
        return expr

    def link(self, src, dst, dst_input="", src_output=""):
        if not mel.connect_material_expressions(src, src_output, dst, dst_input):
            log("ERROR could not connect %s.%s -> %s.%s" % (src.get_name(), src_output, dst.get_name(), dst_input))
        return dst

    def op(self, cls, a, b, a_out="", b_out=""):
        expr = self.node(cls)
        self.link(a, expr, "A", a_out)
        self.link(b, expr, "B", b_out)
        return expr

    def mul(self, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionMultiply, a, b, a_out, b_out)

    def add(self, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionAdd, a, b, a_out, b_out)

    def sub(self, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionSubtract, a, b, a_out, b_out)

    def div(self, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionDivide, a, b, a_out, b_out)

    def min(self, a, b):
        return self.op(unreal.MaterialExpressionMin, a, b)

    def dot(self, a, b):
        return self.op(unreal.MaterialExpressionDotProduct, a, b)

    def const(self, value):
        return self.node(unreal.MaterialExpressionConstant, r=value)

    def const3(self, r, g, b):
        return self.node(unreal.MaterialExpressionConstant3Vector, constant=lc(r, g, b))

    def scalar(self, name, value, group="Surface"):
        return self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=value, group=group)

    def vector(self, name, color, group="Surface"):
        return self.node(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=color, group=group)

    def single(self, cls, src, src_out="", **props):
        expr = self.node(cls, **props)
        self.link(src, expr, "", src_out)
        return expr

    def mask(self, a, channels, a_out=""):
        props = {c: (c in channels) for c in ("r", "g", "b", "a")}
        return self.single(unreal.MaterialExpressionComponentMask, a, a_out, **props)

    def lerp(self, a, b, alpha, alpha_out=""):
        expr = self.node(unreal.MaterialExpressionLinearInterpolate)
        self.link(a, expr, "A")
        self.link(b, expr, "B")
        self.link(alpha, expr, "Alpha", alpha_out)
        return expr

    def saturate(self, a):
        return self.single(unreal.MaterialExpressionSaturate, a)

    def texture(self, name, default, sampler, uv=None, group="Textures"):
        expr = self.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name=name, texture=default, sampler_type=sampler, group=group)
        if uv is not None:
            self.link(uv, expr, "UVs")
        return expr

    def output(self, expr, prop, out=""):
        if not mel.connect_material_property(expr, out, prop):
            log("ERROR could not connect %s to %s" % (expr.get_name(), prop))


ST = unreal.MaterialSamplerType
MP = unreal.MaterialProperty


def build_prop_paint(defaults):
    """Prop master with a repaint by mask: the painted parts of a scan (picked by color: dot(color, MaskVector)) take
    PaintColor, modulated by the texture detail. One container scan gives four container colors; the moss of the rock
    formation becomes quarry dust."""
    mat, created = load_or_create(MAT_DIR, "M_MS_PropPaint", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        return mat
    g = Graph(mat)
    color = g.texture("BaseColorMap", defaults["D"], ST.SAMPLERTYPE_COLOR)
    normal = g.texture("NormalMap", defaults["N"], ST.SAMPLERTYPE_NORMAL)
    orm = g.texture("ORMMap", defaults["ORM"], ST.SAMPLERTYPE_MASKS)
    rgb = g.mask(color, "rgb")
    tinted = g.mul(rgb, g.vector("Tint", lc(1.0, 1.0, 1.0)))
    gray = g.node(unreal.MaterialExpressionDesaturation)
    g.link(rgb, gray, "")
    g.link(g.const(1.0), gray, "Fraction")
    detail = g.lerp(g.const(1.0), g.div(gray, g.scalar("MeanLuminance", 0.08, "Paint")), g.scalar("DetailStrength", 1.0, "Paint"))
    painted = g.mul(g.vector("PaintColor", lc(0.06, 0.07, 0.04), "Paint"), detail)
    sel = g.saturate(g.add(g.mul(g.dot(rgb, g.vector("MaskVector", lc(-1.0, 0.0, 1.0), "Paint")), g.scalar("MaskScale", 6.0, "Paint")), g.scalar("MaskBias", 0.0, "Paint")))
    base = g.lerp(tinted, painted, g.mul(sel, g.scalar("PaintAmount", 0.0, "Paint")))
    g.output(base, MP.MP_BASE_COLOR)
    g.output(g.saturate(g.add(g.mul(orm, g.scalar("RoughnessScale", 1.0), "G"), g.scalar("RoughnessAdd", 0.0))), MP.MP_ROUGHNESS)
    g.output(g.saturate(g.mul(orm, g.scalar("MetallicScale", 1.0), "B")), MP.MP_METALLIC)
    g.output(orm, MP.MP_AMBIENT_OCCLUSION, "R")
    g.output(normal, MP.MP_NORMAL)
    mat.set_editor_property("used_with_nanite", True)
    mel.recompile_material(mat)
    counts["materials"] += 1
    log("created M_MS_PropPaint")
    return mat


def build_ground_decal(defaults):
    """Deferred decal laying a tiling ground surface (world aligned, XY) with a soft, broken edge: patches of gravel,
    packed dirt, sand or asphalt projected on the quarry terrain whatever its slope."""
    mat, created = load_or_create(MAT_DIR, "M_MS_GroundDecal", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        # SF_REBUILD_GROUND_DECAL=1: the graph is rebuilt in place (version 2 of Lot 19 added the slope fade); the
        # instances keep their parent and their parameters
        if os.environ.get("SF_REBUILD_GROUND_DECAL", "0") != "1":
            return mat
        mel.delete_all_material_expressions(mat)
        log("M_MS_GroundDecal: graph rebuilt (slope fade)")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    g = Graph(mat)
    wp = g.node(unreal.MaterialExpressionWorldPosition)
    uv = g.div(g.mask(wp, "rg"), g.scalar("TileSize", 400.0, "Mapping"))
    color = g.texture("BaseColorMap", defaults["D"], ST.SAMPLERTYPE_COLOR, uv)
    normal = g.texture("NormalMap", defaults["N"], ST.SAMPLERTYPE_NORMAL, uv)
    orm = g.texture("ORMMap", defaults["ORM"], ST.SAMPLERTYPE_MASKS, uv)
    g.output(g.mul(g.mask(color, "rgb"), g.vector("Tint", lc(1.0, 1.0, 1.0))), MP.MP_BASE_COLOR)
    g.output(g.saturate(g.add(g.mul(orm, g.scalar("RoughnessScale", 1.0), "G"), g.scalar("RoughnessAdd", 0.0))), MP.MP_ROUGHNESS)
    g.output(g.const(0.0), MP.MP_METALLIC)
    g.output(normal, MP.MP_NORMAL)
    # edge: distance to the closest side of the decal (decal UV 0..1), broken by a world noise
    tc = g.node(unreal.MaterialExpressionTextureCoordinate)
    u, v = g.mask(tc, "r"), g.mask(tc, "g")
    one = g.const(1.0)
    edge = g.mul(g.min(g.min(u, g.sub(one, u)), g.min(v, g.sub(one, v))), g.const(2.0))
    noise = g.node(unreal.MaterialExpressionNoise, scale=0.006, levels=3, noise_function=unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_TEX,
                   turbulence=False, output_min=0.0, output_max=1.0)
    broken = g.add(edge, g.mul(g.sub(noise, g.const(0.5)), g.scalar("EdgeNoise", 0.35, "Edge")))
    opacity = g.saturate(g.mul(g.sub(broken, g.scalar("EdgeStart", 0.12, "Edge")), g.scalar("EdgeSharpness", 5.0, "Edge")))
    # slope fade: the surface normal rebuilt from the screen derivatives of the world position (the decal reads the
    # depth of the scene): only near horizontal surfaces take the decal, never the walls and props it crosses
    wp2 = g.node(unreal.MaterialExpressionWorldPosition)
    tangent_x = g.single(unreal.MaterialExpressionDDX, wp2)
    tangent_y = g.single(unreal.MaterialExpressionDDY, wp2)
    normal_ws = g.single(unreal.MaterialExpressionNormalize, g.op(unreal.MaterialExpressionCrossProduct, tangent_x, tangent_y))
    up = g.single(unreal.MaterialExpressionAbs, g.mask(normal_ws, "b"))
    slope = g.saturate(g.mul(g.sub(up, g.scalar("SlopeStart", 0.72, "Edge")), g.scalar("SlopeSharpness", 6.0, "Edge")))
    g.output(g.mul(g.mul(opacity, slope), g.scalar("OpacityScale", 1.0, "Edge")), MP.MP_OPACITY)
    mel.recompile_material(mat)
    counts["materials"] += 1
    log("created M_MS_GroundDecal")
    return mat


def make_instance(folder, name, parent, textures=None, scalars=None, vectors=None, switches=None, pm=None):
    mi, created = load_or_create(folder, name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for key, value in (textures or {}).items():
        if value is not None:
            mel.set_material_instance_texture_parameter_value(mi, key, value)
    for key, value in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, key, float(value))
    for key, value in (vectors or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, key, lc(*value))
    for key, value in (switches or {}).items():
        mel.set_material_instance_static_switch_parameter_value(mi, key, value)
    mi.set_editor_property("phys_material", unreal.load_asset(pm) if pm else None)
    mel.update_material_instance(mi)
    counts["instances"] += 1
    return mi


def fbx_options(combine=True, scale=1.0):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    data = ui.get_editor_property("static_mesh_import_data")
    data.set_editor_property("combine_meshes", combine)
    data.set_editor_property("auto_generate_collision", False)
    data.set_editor_property("generate_lightmap_u_vs", False)
    data.set_editor_property("build_nanite", True)
    data.set_editor_property("remove_degenerates", True)
    data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    data.set_editor_property("convert_scene", True)
    data.set_editor_property("import_uniform_scale", scale)
    return ui


def setup_mesh(mesh, collision, material, keep_custom=False):
    mesh.set_material(0, material)
    if not keep_custom:
        sme.remove_collisions(mesh)
        if collision == "box":
            sme.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
    body = mesh.get_editor_property("body_setup")
    if body is not None:
        flag = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if collision == "complex" else unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX
        body.set_editor_property("collision_trace_flag", flag)
    nanite = sme.get_nanite_settings(mesh)
    if not nanite.get_editor_property("enabled"):
        nanite.set_editor_property("enabled", True)
        sme.set_nanite_settings(mesh, nanite, True)
    box = mesh.get_bounding_box()
    size = box.max - box.min
    return "%7.1f x %7.1f x %7.1f cm, min z %6.1f, center (%.0f, %.0f)" % (size.x, size.y, size.z, box.min.z, (box.min.x + box.max.x) / 2, (box.min.y + box.max.y) / 2)


# Repaint variants of the prop scans: (mesh, variant suffix, scalars, vectors)
VARIANTS = [
    ("Container", "Blue", {}, {}),
    ("Container", "Olive", {"PaintAmount": 1.0, "MeanLuminance": 0.07, "DetailStrength": 0.85, "MaskScale": 7.0, "MaskBias": 0.05}, {"PaintColor": (0.052, 0.060, 0.032)}),
    ("Container", "Red", {"PaintAmount": 1.0, "MeanLuminance": 0.07, "DetailStrength": 0.85, "MaskScale": 7.0, "MaskBias": 0.05}, {"PaintColor": (0.115, 0.026, 0.016)}),
    ("Container", "Sand", {"PaintAmount": 1.0, "MeanLuminance": 0.07, "DetailStrength": 0.8, "MaskScale": 7.0, "MaskBias": 0.05}, {"PaintColor": (0.26, 0.20, 0.12)}),
    ("Container", "Gray", {"PaintAmount": 1.0, "MeanLuminance": 0.07, "DetailStrength": 0.8, "MaskScale": 7.0, "MaskBias": 0.05}, {"PaintColor": (0.13, 0.135, 0.13)}),
    # moss of the rock scan turned into quarry dust (green over red and blue)
    ("RockFormation", "Dusty", {"PaintAmount": 0.92, "MeanLuminance": 0.09, "DetailStrength": 0.9, "MaskScale": 9.0, "MaskBias": 0.02},
     {"PaintColor": (0.20, 0.17, 0.13), "MaskVector": (-0.6, 1.0, -0.4), "Tint": (1.05, 1.0, 0.95)}),
    # Lot 20: the flat forest rock, its moss turned to quarry dust the same way
    ("RockFlat", "Dusty", {"PaintAmount": 0.92, "MeanLuminance": 0.09, "DetailStrength": 0.9, "MaskScale": 9.0, "MaskBias": 0.02},
     {"PaintColor": (0.20, 0.17, 0.13), "MaskVector": (-0.6, 1.0, -0.4), "Tint": (1.05, 1.0, 0.95)}),
]

# Building and kit surfaces (M_WH_Surface instances): (name, warehouse texture set or quarry texture, tile cm, scalars, vectors, pm)
CON = "/Game/Weapons/Shared/Physics/PM_SF_Concrete"
MET = "/Game/Weapons/Shared/Physics/PM_SF_Metal"
WOOD = "/Game/Weapons/Shared/Physics/PM_SF_Wood"
SURFACE_MIS = [
    ("Plaster_Sand", "WH:Concrete", 320, {"PaintAmount": 1.0, "DetailStrength": 0.55, "MacroStrength": 0.22, "GrimeStrength": 0.8, "GrimeHeight": 170}, {"PaintColor": (0.33, 0.27, 0.19)}, CON),
    ("Plaster_Gray", "WH:Concrete", 320, {"PaintAmount": 1.0, "DetailStrength": 0.6, "MacroStrength": 0.2, "GrimeStrength": 0.8, "GrimeHeight": 170}, {"PaintColor": (0.21, 0.21, 0.20)}, CON),
    ("Plaster_Olive", "WH:Concrete", 320, {"PaintAmount": 1.0, "DetailStrength": 0.6, "MacroStrength": 0.18, "GrimeStrength": 0.7, "GrimeHeight": 160}, {"PaintColor": (0.16, 0.16, 0.11)}, CON),
    ("Interior_Paint", "WH:Concrete", 260, {"PaintAmount": 1.0, "DetailStrength": 0.45, "MacroStrength": 0.12, "GrimeStrength": 0.6, "GrimeHeight": 90}, {"PaintColor": (0.19, 0.185, 0.17)}, CON),
    ("Concrete_Precast", "WH:Concrete", 260, {"PaintAmount": 0.55, "DetailStrength": 1.0, "MacroStrength": 0.25, "GrimeStrength": 0.6, "GrimeHeight": 120}, {"PaintColor": (0.23, 0.22, 0.20), "Tint": (1.15, 1.12, 1.05)}, CON),
    ("Canvas_Sand", "WH:Concrete", 70, {"PaintAmount": 1.0, "DetailStrength": 1.35, "RoughnessAdd": 0.15, "MacroStrength": 0.12, "NormalStrength": 1.0}, {"PaintColor": (0.25, 0.21, 0.145)}, WOOD),
    ("Asphalt", "Q:Asphalt_Quarry", 500, {"MetallicScale": 0.0, "MacroStrength": 0.25, "PaintAmount": 0.35}, {"PaintColor": (0.05, 0.05, 0.05)}, CON),
    ("Steel_Rusted", "MS:RustedMetal", 220, {"MacroStrength": 0.15}, {}, MET),
    ("Metal_Frame", "WH:MetalPanels", 180, {"PaintAmount": 1.0, "DetailStrength": 0.7, "MetallicAdd": 0.3}, {"PaintColor": (0.045, 0.047, 0.045)}, MET),
    ("Ground_MudGravel", "MS:MudGravel", 300, {"MacroStrength": 0.2}, {}, CON),
    ("Ground_PackedDirt", "MS:PackedDirt", 350, {"MacroStrength": 0.2}, {}, CON),
    ("Ground_Sand", "MS:CompactedSand", 350, {"MacroStrength": 0.2}, {}, CON),
]

GROUND_DECALS = [
    # (name, texture set, tile cm, scalars, vectors)
    ("MudGravel", "MS:MudGravel", 300, {"EdgeNoise": 0.4}, {}),
    ("PackedDirt", "MS:PackedDirt", 350, {"EdgeNoise": 0.35}, {}),
    ("Sand", "MS:CompactedSand", 350, {"EdgeNoise": 0.45, "OpacityScale": 0.85}, {"Tint": (0.74, 0.70, 0.64)}),
    ("Asphalt", "Q:Asphalt_Quarry", 500, {"EdgeNoise": 0.25, "EdgeSharpness": 9.0}, {"Tint": (0.75, 0.75, 0.75)}),
    ("Concrete", "WH:Concrete", 420, {"EdgeNoise": 0.12, "EdgeSharpness": 14.0, "EdgeStart": 0.04}, {"Tint": (0.62, 0.62, 0.62)}),
]

KIT = [
    # (mesh, material instance, collision)
    ("SM_R4_TWall", "Concrete_Precast", "custom"),
    ("SM_R4_TWallLow", "Concrete_Precast", "custom"),
    ("SM_R4_Jersey", "Concrete_Precast", "custom"),
    ("SM_R4_SandbagsChest", "Canvas_Sand", "custom"),
    ("SM_R4_SandbagsLow", "Canvas_Sand", "custom"),
    ("SM_R4_SandbagsCorner", "Canvas_Sand", "custom"),
    ("SM_R4_Stair340", "/Game/Environment/Warehouse/MaterialInstances/Surfaces/MI_WH_Concrete_Floor", "custom"),
    ("SM_R4_Stair170", "/Game/Environment/Warehouse/MaterialInstances/Surfaces/MI_WH_Concrete_Floor", "custom"),
]


def surface_textures(key, ms_surfaces):
    kind, name = key.split(":")
    if kind == "WH":
        return {s: eal.load_asset(WH_TEX + "T_WH_%s_%s" % (name, s)) for s in ("D", "N", "ORM")}
    if kind == "Q":
        return {"D": eal.load_asset(Q_TEX + "T_%s_BC" % name), "N": eal.load_asset(Q_TEX + "T_%s_N" % name), "ORM": eal.load_asset(Q_TEX + "T_%s_DRO" % name)}
    return ms_surfaces[name]


def mean_lum(key, stats):
    kind, name = key.split(":")
    if kind == "MS" and name in stats:
        return stats[name]["mean_luminance"]
    return 0.1


def steps():
    global sme
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if sme is None:
        raise RuntimeError("StaticMeshEditorSubsystem unavailable: run in the full editor")
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    stats = json.load(open(os.path.join(C.PREPARED_DIR, "texture_stats.json")))

    log("Textures")
    props, surfaces, decals = {}, {}, {}
    for e in C.MESHES:
        props[e["name"]] = texture_set(e, "Props")
        yield
    for e in C.SURFACES:
        surfaces[e["name"]] = texture_set(e, "Surfaces")
        yield
    for e in C.DECALS:
        decals[e["name"]] = texture_set(e, "Decals", ("D", "N"))
        yield
    eal.save_directory(TEX_DIR, only_if_is_dirty=True, recursive=True)
    yield

    log("Materials")
    paint = build_prop_paint(props["Container"])
    ground = build_ground_decal(surfaces["MudGravel"])
    surface_master = eal.load_asset("/Game/Environment/Warehouse/Materials/M_WH_Surface")
    decal_master = eal.load_asset("/Game/Environment/Warehouse/Materials/M_WH_Decal")
    eal.save_directory(MAT_DIR, only_if_is_dirty=True, recursive=True)
    yield

    log("Material instances")
    for (name, key, tile, scalars, vectors, pm) in SURFACE_MIS:
        tex = surface_textures(key, surfaces)
        values = {"TileSize": tile, "MeanLuminance": mean_lum(key, stats) if key.split(":")[0] == "MS" else 0.1}
        if key == "WH:Concrete":
            # the Lot 6 instances use the measured luminance of the Warehouse concrete (prepare_warehouse_textures.py)
            values["MeanLuminance"] = 0.105
        values.update(scalars)
        make_instance(KIT_ROOT + "/Materials", "MI_R4_" + name, surface_master, {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}, values, vectors, pm=pm)
    for (name, key, tile, scalars, vectors) in GROUND_DECALS:
        tex = surface_textures(key, surfaces)
        values = {"TileSize": tile}
        values.update(scalars)
        make_instance(MI_DIR + "/GroundDecals", "MI_MS_Ground_" + name, ground, {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}, values, vectors)
    for e in C.DECALS:
        tex = decals[e["name"]]
        make_instance(MI_DIR + "/Decals", "MI_MS_Decal_" + e["name"], decal_master, {"DecalMap": tex["D"], "NormalMap": tex["N"]},
                      {"Roughness": 0.35 if "Oil" in e["name"] else 0.85}, None, switches={"UseNormalMap": tex["N"] is not None})
    eal.save_directory(MI_DIR, only_if_is_dirty=True, recursive=True)
    eal.save_directory(KIT_ROOT + "/Materials", only_if_is_dirty=True, recursive=True)
    yield

    log("Megascans meshes")
    for e in C.MESHES:
        tex = props[e["name"]]
        textures = {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}
        variants = [v for v in VARIANTS if v[0] == e["name"]]
        mis = []
        if variants:
            for (_, suffix, scalars, vectors) in variants:
                mis.append(make_instance(MI_DIR + "/Props", "MI_MS_%s_%s" % (e["name"], suffix), paint, textures, scalars, vectors, pm=e["pm"]))
        else:
            mis.append(make_instance(MI_DIR + "/Props", "MI_MS_" + e["name"], paint, textures, {}, {}, pm=e["pm"]))
        folder = MESH_DIR + "/" + e["category"]
        name = "SM_MS_" + e["name"]
        path = folder + "/" + name
        if not eal.does_asset_exist(path):
            fbx = [f for f in os.listdir(os.path.join(C.PACK_DIR, e["folder"])) if f.lower().endswith(".fbx")][0]
            import_task(os.path.join(C.PACK_DIR, e["folder"], fbx), folder, name, fbx_options(True))
            counts["meshes"] += 1
        mesh = eal.load_asset(path)
        if mesh is None:
            log("ERROR mesh %s not imported" % name)
            continue
        # the dusty variant of the rock is its default look in the quarry
        default = mis[-1] if e["name"] in ("RockFormation", "RockFlat") else mis[0]
        log("  %-26s %s" % (name, setup_mesh(mesh, e["collision"], default)))
        for asset in mis + [mesh]:
            eal.save_loaded_asset(asset, only_if_is_dirty=True)
        unreal.SystemLibrary.collect_garbage()
        yield

    log("Kit meshes")
    for (name, material, collision) in KIT:
        fbx = os.path.join(KIT_FBX, name + ".fbx")
        folder = KIT_ROOT + "/Meshes"
        path = folder + "/" + name
        if eal.does_asset_exist(path):
            box = eal.load_asset(path).get_bounding_box()
            if (box.max - box.min).z < 20.0:
                # first import of the lot came in 100 times too small (Blender exports meters): deleted and imported again
                eal.delete_asset(path)
                log("  %s was imported at 1/100 scale: deleted, imported again" % name)
        if not eal.does_asset_exist(path):
            # Blender writes meters with a unit scale the legacy importer ignores: x100 (UCX collisions follow)
            import_task(fbx, folder, name, fbx_options(True, 100.0))
            counts["meshes"] += 1
        mesh = eal.load_asset(path)
        if mesh is None:
            log("ERROR kit mesh %s not imported" % name)
            continue
        mi = eal.load_asset(material if material.startswith("/Game") else KIT_ROOT + "/Materials/MI_R4_" + material)
        body = mesh.get_editor_property("body_setup")
        agg = body.get_editor_property("agg_geom") if body else None
        n_convex = len(agg.get_editor_property("convex_elems")) if agg else -1
        log("  %-26s %s, %d UCX convex pieces" % (name, setup_mesh(mesh, "simple", mi, keep_custom=True), n_convex))
        eal.save_loaded_asset(mesh, only_if_is_dirty=True)
        yield
    eal.save_directory(ROOT, only_if_is_dirty=True, recursive=True)
    eal.save_directory(KIT_ROOT, only_if_is_dirty=True, recursive=True)
    log("Summary: %s" % counts)


STEP_INTERVAL = 20
runner = {"tick": 0, "handle": None, "steps": None, "busy": False}


def finish():
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    log("Done")
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["busy"] or runner["tick"] < 30 or runner["tick"] % STEP_INTERVAL:
        return
    runner["busy"] = True
    try:
        if runner["steps"] is None:
            runner["steps"] = steps()
        next(runner["steps"])
    except StopIteration:
        finish()
    except Exception:
        log("EXCEPTION " + traceback.format_exc())
        finish()
    finally:
        runner["busy"] = False


if not LIBRARY:
    runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
