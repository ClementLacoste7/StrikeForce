# Strike Force - imports the Quixel Megascans "Warehouse" pack (Lot 6)
#
# Prerequisite: python Tools/AssetSetup/prepare_warehouse_textures.py (resized and packed textures).
# Runs in the full editor (the static mesh editing subsystem, for collisions and Nanite, does not exist in a
# commandlet). With the editor closed:
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin -unattended -nosplash
#                    -ExecCmds="py <path>/import_warehouse.py"   (-ExecutePythonScript would quit before the import)
# Environment: SF_REPORT (report file), SF_QUIT_EDITOR=1 (closes the editor at the end), SF_REIMPORT=1,
# SF_ONLY_DECALS=1 (Lot 12: imports the decal textures that are missing and creates the missing decal instances and
# decal variants only; the existing assets, meshes and other instances are not touched).
#
# Creates, in Content/Environment/Warehouse:
#   Textures/Props, Surfaces, Decals          T_WH_<name>_D / _N / _ORM
#   Materials/                                 M_WH_Prop, M_WH_Surface (world aligned box mapping), M_WH_Decal
#   MaterialInstances/Props, Surfaces, Decals  MI_WH_<name>
#   Meshes/<category>/                         SM_WH_<name>, Nanite, simple box collision or none (warehouse_catalog.py)
# Existing assets are kept: a texture or a mesh is only imported when it does not exist yet (SF_REIMPORT=1 reimports
# the textures in place). A material graph is only built when the material is created. The material instances are
# always updated, so their parameters can be tuned here and the script run again.

import json
import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True  # no __pycache__ in the project
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import warehouse_catalog as C  # noqa: E402

ROOT = C.CONTENT_ROOT
TEX_DIR = ROOT + "/Textures"
MESH_DIR = ROOT + "/Meshes"
MAT_DIR = ROOT + "/Materials"
MI_DIR = ROOT + "/MaterialInstances"
REIMPORT = os.environ.get("SF_REIMPORT", "0") == "1"
ONLY_DECALS = os.environ.get("SF_ONLY_DECALS", "0") == "1"
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "import_warehouse_report.txt"))

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
sme = None  # StaticMeshEditorSubsystem, fetched in main() once the editor is up
counts = {"textures_imported": 0, "meshes_imported": 0, "materials_created": 0, "instances": 0}

with open(REPORT, "w", encoding="utf-8") as _handle:
    _handle.write("")


def log(text):
    unreal.log("[Warehouse] " + str(text))
    with open(REPORT, "a", encoding="utf-8") as handle:
        handle.write(str(text) + "\n")


def lc(r, g, b, a=1.0):
    return unreal.LinearColor(r, g, b, a)


def load_or_create(folder, name, cls, factory):
    """Returns (asset, created)."""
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
    return [str(path) for path in task.get_editor_property("imported_object_paths")]


# =====================================================================================================================
# Textures
# =====================================================================================================================

TEXTURE_SETTINGS = {
    # suffix: (sRGB, compression, LOD group)
    "D": (True, unreal.TextureCompressionSettings.TC_DEFAULT, unreal.TextureGroup.TEXTUREGROUP_WORLD),
    "N": (False, unreal.TextureCompressionSettings.TC_NORMALMAP, unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP),
    "ORM": (False, unreal.TextureCompressionSettings.TC_MASKS, unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR),
}


def import_texture(entry, suffix, subfolder):
    """Imports T_WH_<name>_<suffix> if its prepared file exists. Returns the texture or None."""
    name = "T_WH_%s_%s" % (entry["name"], suffix)
    folder = TEX_DIR + "/" + subfolder
    path = folder + "/" + name
    source = None
    for ext in (".jpg", ".png"):
        candidate = os.path.join(C.PREPARED_DIR, entry["name"], name + ext)
        if os.path.exists(candidate):
            source = candidate
    if source is None:
        return None
    if REIMPORT or not eal.does_asset_exist(path):
        import_task(source, folder, name)
        counts["textures_imported"] += 1
    texture = eal.load_asset(path)
    if texture is None:
        log("ERROR texture %s was not imported" % name)
        return None
    srgb, compression, group = TEXTURE_SETTINGS[suffix]
    if (texture.get_editor_property("srgb") != srgb or texture.get_editor_property("compression_settings") != compression
            or texture.get_editor_property("lod_group") != group):
        texture.set_editor_property("srgb", srgb)
        texture.set_editor_property("compression_settings", compression)
        texture.set_editor_property("lod_group", group)
    return texture


def import_texture_set(entry, subfolder, suffixes=("D", "N", "ORM")):
    return {suffix: import_texture(entry, suffix, subfolder) for suffix in suffixes}


# =====================================================================================================================
# Material graphs
# =====================================================================================================================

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

    def max(self, a, b):
        return self.op(unreal.MaterialExpressionMax, a, b)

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

    def append(self, a, b):
        return self.op(unreal.MaterialExpressionAppendVector, a, b)

    def lerp(self, a, b, alpha, alpha_out=""):
        expr = self.node(unreal.MaterialExpressionLinearInterpolate)
        self.link(a, expr, "A")
        self.link(b, expr, "B")
        self.link(alpha, expr, "Alpha", alpha_out)
        return expr

    def saturate(self, a):
        return self.single(unreal.MaterialExpressionSaturate, a)

    def greater_equal(self, a, b):
        """1 when a >= b, else 0."""
        expr = self.node(unreal.MaterialExpressionIf)
        one, zero = self.const(1.0), self.const(0.0)
        self.link(a, expr, "A")
        self.link(b, expr, "B")
        self.link(one, expr, "A > B")
        self.link(one, expr, "A == B")
        self.link(zero, expr, "A < B")
        return expr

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


def build_prop_master(defaults):
    mat, created = load_or_create(MAT_DIR, "M_WH_Prop", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        return mat
    g = Graph(mat)
    color = g.texture("BaseColorMap", defaults["D"], ST.SAMPLERTYPE_COLOR)
    normal = g.texture("NormalMap", defaults["N"], ST.SAMPLERTYPE_NORMAL)
    orm = g.texture("ORMMap", defaults["ORM"], ST.SAMPLERTYPE_MASKS)
    tint = g.vector("Tint", lc(1.0, 1.0, 1.0))
    g.output(g.mul(color, tint), MP.MP_BASE_COLOR)
    rough = g.saturate(g.add(g.mul(orm, g.scalar("RoughnessScale", 1.0), "G"), g.scalar("RoughnessAdd", 0.0)))
    g.output(rough, MP.MP_ROUGHNESS)
    g.output(g.saturate(g.mul(orm, g.scalar("MetallicScale", 1.0), "B")), MP.MP_METALLIC)
    g.output(orm, MP.MP_AMBIENT_OCCLUSION, "R")
    g.output(normal, MP.MP_NORMAL)
    # used by Nanite meshes: without the flag a game build falls back to the default material
    mat.set_editor_property("used_with_nanite", True)
    mel.recompile_material(mat)
    counts["materials_created"] += 1
    log("created M_WH_Prop")
    return mat


def build_surface_master(defaults):
    """
    Tiling material for the blockout geometry, whose UVs are stretched by the scale of the cubes.
    UVs come from the world position, projected on the plane facing the dominant axis of the vertex normal
    (box mapping: one texture fetch per map, hard seams on the box edges). Then:
      - Tint, or repaint (PaintAmount): PaintColor modulated by the texture luminance / its mean (MeanLuminance)
      - large scale brightness variation (noise) against the visible repetition
      - grime at the foot of the vertical surfaces (GrimeStrength, GrimeHeight)
    """
    mat, created = load_or_create(MAT_DIR, "M_WH_Surface", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        return mat
    g = Graph(mat)
    wp = g.node(unreal.MaterialExpressionWorldPosition)
    normal_ws = g.node(unreal.MaterialExpressionVertexNormalWS)
    a = g.single(unreal.MaterialExpressionAbs, normal_ws)
    ax, ay, az = g.mask(a, "r"), g.mask(a, "g"), g.mask(a, "b")
    x_over_y = g.greater_equal(ax, ay)
    z_dominant = g.greater_equal(az, g.max(ax, ay))
    # texture "up" follows the world up on the vertical faces
    wpf = g.mul(wp, g.const3(1.0, 1.0, -1.0))
    side = g.lerp(g.mask(wpf, "rb"), g.mask(wpf, "gb"), x_over_y)
    uv = g.lerp(side, g.mask(wpf, "rg"), z_dominant)
    swapped = g.append(g.mask(uv, "g"), g.mask(uv, "r"))
    uv = g.lerp(uv, swapped, g.scalar("RotateUV", 0.0, "Mapping"))
    tile = g.scalar("TileSize", 300.0, "Mapping")
    tile2 = g.append(g.mul(tile, g.scalar("TileAspect", 1.0, "Mapping")), tile)
    uv = g.div(uv, tile2)

    color = g.texture("BaseColorMap", defaults["D"], ST.SAMPLERTYPE_COLOR, uv)
    normal = g.texture("NormalMap", defaults["N"], ST.SAMPLERTYPE_NORMAL, uv)
    orm = g.texture("ORMMap", defaults["ORM"], ST.SAMPLERTYPE_MASKS, uv)

    rgb = g.mask(color, "rgb")
    tinted = g.mul(rgb, g.vector("Tint", lc(1.0, 1.0, 1.0)))
    gray = g.node(unreal.MaterialExpressionDesaturation)
    g.link(rgb, gray, "")
    g.link(g.const(1.0), gray, "Fraction")
    detail = g.div(gray, g.scalar("MeanLuminance", 0.1, "Paint"))
    detail = g.lerp(g.const(1.0), detail, g.scalar("DetailStrength", 1.0, "Paint"))
    painted = g.mul(g.vector("PaintColor", lc(0.2, 0.2, 0.2), "Paint"), detail)
    base = g.lerp(tinted, painted, g.scalar("PaintAmount", 0.0, "Paint"))

    noise = g.node(unreal.MaterialExpressionNoise, scale=0.004, levels=2, noise_function=unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_TEX,
                   turbulence=False, output_min=0.0, output_max=1.0)
    # Position left unconnected: the noise node then uses the absolute world position
    macro_strength = g.scalar("MacroStrength", 0.2, "Variation")
    macro = g.lerp(g.sub(g.const(1.0), macro_strength), g.add(g.const(1.0), macro_strength), noise)
    base = g.mul(base, macro)

    height = g.scalar("GrimeHeight", 100.0, "Grime")
    foot = g.saturate(g.div(g.sub(height, g.mask(wp, "b")), height))
    vertical = g.sub(g.const(1.0), az)
    grime = g.mul(g.mul(g.mul(foot, foot), vertical), g.scalar("GrimeStrength", 0.0, "Grime"))
    base = g.lerp(base, g.mul(base, g.vector("GrimeColor", lc(0.35, 0.3, 0.25), "Grime")), grime)
    g.output(base, MP.MP_BASE_COLOR)

    rough = g.add(g.add(g.mul(orm, g.scalar("RoughnessScale", 1.0), "G"), g.scalar("RoughnessAdd", 0.0)), g.mul(grime, g.const(0.15)))
    g.output(g.saturate(rough), MP.MP_ROUGHNESS)
    g.output(g.saturate(g.add(g.mul(orm, g.scalar("MetallicScale", 1.0), "B"), g.scalar("MetallicAdd", 0.0))), MP.MP_METALLIC)
    g.output(orm, MP.MP_AMBIENT_OCCLUSION, "R")
    flat = g.const3(0.0, 0.0, 1.0)
    g.output(g.lerp(flat, g.mask(normal, "rgb"), g.scalar("NormalStrength", 0.8)), MP.MP_NORMAL)
    # some Nanite meshes of the pack (beams, racks) use the surface instances too
    mat.set_editor_property("used_with_nanite", True)
    mel.recompile_material(mat)
    counts["materials_created"] += 1
    log("created M_WH_Surface")
    return mat


def build_decal_master(default_color, default_normal):
    mat, created = load_or_create(MAT_DIR, "M_WH_Decal", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        return mat
    # blend mode first: a decal material compiled as opaque fails
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    g = Graph(mat)
    color = g.texture("DecalMap", default_color, ST.SAMPLERTYPE_COLOR)
    g.output(g.mul(color, g.vector("Tint", lc(1.0, 1.0, 1.0))), MP.MP_BASE_COLOR)
    g.output(g.saturate(g.mul(color, g.scalar("OpacityScale", 1.0), "A")), MP.MP_OPACITY)
    g.output(g.scalar("Roughness", 0.85), MP.MP_ROUGHNESS)
    g.output(g.const(0.0), MP.MP_METALLIC)
    normal = g.texture("NormalMap", default_normal, ST.SAMPLERTYPE_NORMAL)
    switch = g.node(unreal.MaterialExpressionStaticSwitchParameter, parameter_name="UseNormalMap", default_value=False, group="Textures")
    g.link(normal, switch, "True")
    g.link(g.const3(0.0, 0.0, 1.0), switch, "False")
    g.output(switch, MP.MP_NORMAL)
    mel.recompile_material(mat)
    counts["materials_created"] += 1
    log("created M_WH_Decal")
    return mat


# =====================================================================================================================
# Material instances
# =====================================================================================================================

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


# Surface instances: replacing the blockout materials of Industrial (see Tools/MapBuilders/art_pass_industrial.py).
# (name, surface texture set, tile size cm, scalars, vectors, physical material)
SURFACE_INSTANCES = [
    # the scanned concrete is warm: PaintAmount ~0.5 with a neutral PaintColor desaturates it by half
    ("Concrete_Floor", "Concrete", 420, {"MacroStrength": 0.22, "PaintAmount": 0.45}, {"PaintColor": (0.125, 0.125, 0.125)}, C.PM_CONCRETE),
    ("Concrete_Wall", "Concrete", 350, {"MacroStrength": 0.18, "GrimeStrength": 0.75, "GrimeHeight": 140, "PaintAmount": 0.5},
     {"Tint": (1.3, 1.27, 1.2), "PaintColor": (0.165, 0.165, 0.16)}, C.PM_CONCRETE),
    ("Concrete_Yard", "Concrete", 650, {"MacroStrength": 0.3, "RoughnessAdd": 0.05, "PaintAmount": 0.5},
     {"Tint": (0.62, 0.62, 0.64), "PaintColor": (0.085, 0.085, 0.088)}, C.PM_CONCRETE),
    ("Concrete_Dark", "Concrete", 250, {"GrimeStrength": 0.5, "GrimeHeight": 60, "PaintAmount": 0.5},
     {"Tint": (0.62, 0.62, 0.62), "PaintColor": (0.08, 0.08, 0.08)}, C.PM_CONCRETE),
    ("Concrete_Office", "Concrete", 300, {"PaintAmount": 1.0, "DetailStrength": 0.7, "GrimeStrength": 0.6, "GrimeHeight": 70},
     {"PaintColor": (0.12, 0.118, 0.11)}, C.PM_CONCRETE),
    ("Canvas_Olive", "Concrete", 120, {"PaintAmount": 1.0, "DetailStrength": 1.0, "RoughnessAdd": 0.1, "NormalStrength": 0.7, "MacroStrength": 0.1},
     {"PaintColor": (0.12, 0.115, 0.07)}, C.PM_WOOD),
    ("Metal_Cladding", "CorrugatedMetal", 300, {"MetallicAdd": 0.25, "GrimeStrength": 0.4, "GrimeHeight": 400}, {"Tint": (1.7, 1.7, 1.7)}, C.PM_METAL),
    ("Metal_PaintedDark", "MetalPanels", 250, {"MacroStrength": 0.15}, {"Tint": (0.8, 0.82, 0.85)}, C.PM_METAL),
    ("Metal_Steel", "MetalPanels", 200, {"PaintAmount": 1.0, "DetailStrength": 0.8, "MetallicAdd": 0.55, "RoughnessScale": 0.85},
     {"PaintColor": (0.16, 0.16, 0.155)}, C.PM_METAL),
    ("Metal_Machine", "MetalPanels", 200, {"PaintAmount": 1.0, "DetailStrength": 0.7}, {"PaintColor": (0.06, 0.09, 0.075)}, C.PM_METAL),
    ("Paint_Yellow", "MetalPanels", 150, {"PaintAmount": 1.0, "DetailStrength": 0.55}, {"PaintColor": (0.50, 0.32, 0.02)}, C.PM_METAL),
    ("Paint_Red", "MetalPanels", 150, {"PaintAmount": 1.0, "DetailStrength": 0.55}, {"PaintColor": (0.28, 0.03, 0.02)}, C.PM_METAL),
    ("Paint_Blue", "MetalPanels", 150, {"PaintAmount": 1.0, "DetailStrength": 0.55}, {"PaintColor": (0.03, 0.07, 0.17)}, C.PM_METAL),
    ("Container_Blue", "CorrugatedPainted", 95, {"TileAspect": 2.0, "PaintAmount": 1.0, "DetailStrength": 1.0, "GrimeStrength": 0.5, "GrimeHeight": 120},
     {"PaintColor": (0.035, 0.07, 0.14)}, C.PM_METAL),
    ("Container_Green", "CorrugatedPainted", 95, {"TileAspect": 2.0, "GrimeStrength": 0.5, "GrimeHeight": 120}, {"Tint": (0.55, 0.6, 0.55)}, C.PM_METAL),
    ("Container_Gray", "CorrugatedPainted", 95, {"TileAspect": 2.0, "PaintAmount": 1.0, "DetailStrength": 1.0, "GrimeStrength": 0.5, "GrimeHeight": 120},
     {"PaintColor": (0.15, 0.15, 0.14)}, C.PM_METAL),
    ("Container_Rust", "RustedMetal", 300, {"GrimeStrength": 0.4, "GrimeHeight": 120}, {}, C.PM_METAL),
    ("Crate_Olive", "MetalPanels", 140, {"PaintAmount": 1.0, "DetailStrength": 1.3}, {"PaintColor": (0.085, 0.09, 0.045)}, C.PM_WOOD),
    ("Wood_Dark", "MetalPanels", 120, {"PaintAmount": 1.0, "DetailStrength": 0.9, "RoughnessAdd": 0.15}, {"PaintColor": (0.13, 0.08, 0.04)}, C.PM_WOOD),
]

DECAL_SETTINGS = {
    "Leak_A": {"OpacityScale": 0.9},
    "Leak_B": {"OpacityScale": 0.9},
    "Grime": {"OpacityScale": 1.0},
    "PaintWorn_Yellow": {"OpacityScale": 0.95, "Roughness": 0.6},
    "Papers": {"Roughness": 0.7},
    # Lot 12
    "RustPlate_A": {"Roughness": 0.75},
    "RustPlate_B": {"Roughness": 0.7},
    "RustPlate_C": {"Roughness": 0.75},
    "RustPlate_D": {"Roughness": 0.75},
    "PaintPeel": {"OpacityScale": 0.85, "Roughness": 0.8},
    "FloorLine": {"Roughness": 0.6},
}
# Decal colors (Tint, multiplies the texture)
DECAL_VECTORS = {
    # the peeling paint of the pack is a saturated red: dulled to a dark rust brown
    "PaintPeel": {"Tint": (0.55, 0.72, 0.78)},
    "FloorLine": {"Tint": (0.92, 0.92, 0.9)},
}
# Variants of a decal: another instance of the same textures with other parameters (name, decal, scalars, vectors)
DECAL_VARIANTS = [
    ("FloorLine_Yellow", "FloorLine", {"Roughness": 0.6}, {"Tint": (1.0, 0.62, 0.07)}),
]


# =====================================================================================================================
# Meshes
# =====================================================================================================================

def fbx_options(combine):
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
    return ui


def fbx_path(entry):
    folder = os.path.join(C.PACK_DIR, entry["id"])
    for file_name in os.listdir(folder):
        if file_name.lower().endswith(".fbx"):
            return os.path.join(folder, file_name)
    return None


def setup_mesh(mesh, entry, material):
    mesh.set_material(0, material)
    sme.remove_collisions(mesh)
    if entry["collision"] == "box":
        sme.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
    body = mesh.get_editor_property("body_setup")
    if body is not None:
        # projectiles and traces use the same simple shape (no hit on the invisible Nanite fallback)
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    nanite = sme.get_nanite_settings(mesh)
    if not nanite.get_editor_property("enabled"):
        nanite.set_editor_property("enabled", True)
        sme.set_nanite_settings(mesh, nanite, True)
    box = mesh.get_bounding_box()
    size = box.max - box.min
    return "%6.1f x %6.1f x %6.1f cm, z %6.1f..%6.1f" % (size.x, size.y, size.z, box.min.z, box.max.z)


def import_mesh_entry(entry, material):
    folder = MESH_DIR + "/" + entry["category"]
    fbx = fbx_path(entry)
    variants = entry.get("variants", False)
    if not variants:
        name = "SM_WH_" + entry["name"]
        path = folder + "/" + name
        if not eal.does_asset_exist(path):
            import_task(fbx, folder, name, fbx_options(True))
            counts["meshes_imported"] += 1
        mesh = eal.load_asset(path)
        if mesh is None:
            log("ERROR mesh %s was not imported" % name)
            return []
        log("  %-32s %s" % (name, setup_mesh(mesh, entry, material)))
        return [mesh]
    # several variants in one FBX: one mesh each, renamed in the order of their FBX node names
    first = folder + "/SM_WH_%s_00" % entry["name"]
    if not eal.does_asset_exist(first):
        temp = MESH_DIR + "/_Import_" + entry["id"]
        imported = import_task(fbx, temp, None, fbx_options(False))
        meshes = sorted(p for p in imported if eal.load_asset(p) is not None and isinstance(eal.load_asset(p), unreal.StaticMesh))
        for index, source in enumerate(meshes):
            eal.rename_asset(source, folder + "/SM_WH_%s_%02d" % (entry["name"], index))
            counts["meshes_imported"] += 1
        eal.delete_directory(temp)
    result = []
    index = 0
    while eal.does_asset_exist(folder + "/SM_WH_%s_%02d" % (entry["name"], index)):
        mesh = eal.load_asset(folder + "/SM_WH_%s_%02d" % (entry["name"], index))
        log("  %-32s %s" % (mesh.get_name(), setup_mesh(mesh, entry, material)))
        result.append(mesh)
        index += 1
    return result


# =====================================================================================================================
# Main
# =====================================================================================================================

def decal_steps():
    """SF_ONLY_DECALS=1: the decal textures and instances that do not exist yet, and the decal variants"""
    log("Decals only (missing textures and instances)")
    decal_master = eal.load_asset(MAT_DIR + "/M_WH_Decal")
    if decal_master is None:
        raise RuntimeError("M_WH_Decal missing: run the full import first")
    decal_textures = {}
    for entry in C.DECALS:
        decal_textures[entry["name"]] = import_texture_set(entry, "Decals", ("D", "N"))
        yield
    eal.save_directory(TEX_DIR + "/Decals", only_if_is_dirty=True, recursive=True)
    yield
    created = []
    for entry in C.DECALS:
        name = "MI_WH_Decal_" + entry["name"]
        if eal.does_asset_exist(MI_DIR + "/Decals/" + name):
            continue
        textures = decal_textures[entry["name"]]
        if textures["D"] is None:
            log("ERROR no prepared texture for %s: run prepare_warehouse_textures.py %s" % (entry["name"], entry["name"]))
            continue
        make_instance(MI_DIR + "/Decals", name, decal_master, {"DecalMap": textures["D"], "NormalMap": textures["N"]},
                      DECAL_SETTINGS.get(entry["name"], {}), DECAL_VECTORS.get(entry["name"]), switches={"UseNormalMap": textures["N"] is not None})
        created.append(name)
    for (name, source, scalars, vectors) in DECAL_VARIANTS:
        textures = decal_textures[source]
        make_instance(MI_DIR + "/Decals", "MI_WH_Decal_" + name, decal_master, {"DecalMap": textures["D"], "NormalMap": textures["N"]},
                      scalars, vectors, switches={"UseNormalMap": textures["N"] is not None})
        created.append("MI_WH_Decal_" + name)
    eal.save_directory(MI_DIR + "/Decals", only_if_is_dirty=True, recursive=True)
    log("Decal instances created or updated: %s; %s" % (created, counts))


def steps():
    """
    The import as a sequence of steps, one per few editor frames, saving as it goes: the texture compression,
    the Nanite builds and the shader compilation run in the background between the steps, instead of piling up
    in memory (importing everything in one frame ran out of memory on the development PC).
    """
    global sme
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if sme is None:
        raise RuntimeError("StaticMeshEditorSubsystem unavailable: run the script in the full editor, not in a commandlet")
    # legacy FBX importer: its options (combine meshes, Nanite, no collision generation) are applied as given
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    stats = json.load(open(os.path.join(C.PREPARED_DIR, "texture_stats.json")))

    log("Textures")
    prop_textures, surface_textures, decal_textures = {}, {}, {}
    for entry in C.MESHES:
        prop_textures[entry["name"]] = import_texture_set(entry, "Props")
        yield
    for entry in C.SURFACES:
        surface_textures[entry["name"]] = import_texture_set(entry, "Surfaces")
        yield
    for entry in C.DECALS:
        decal_textures[entry["name"]] = import_texture_set(entry, "Decals", ("D", "N"))
        yield
    eal.save_directory(TEX_DIR, only_if_is_dirty=True, recursive=True)
    yield

    log("Materials")
    prop_master = build_prop_master(prop_textures["Barrel_Blue"])
    surface_master = build_surface_master(surface_textures["Concrete"])
    decal_master = build_decal_master(decal_textures["Leak_A"]["D"], decal_textures["Crack"]["N"])
    eal.save_directory(MAT_DIR, only_if_is_dirty=True, recursive=True)
    yield

    log("Material instances")
    for (name, surface, tile, scalars, vectors, pm) in SURFACE_INSTANCES:
        textures = surface_textures[surface]
        values = {"TileSize": tile, "MeanLuminance": stats[surface]["mean_luminance"]}
        values.update(scalars)
        make_instance(MI_DIR + "/Surfaces", "MI_WH_" + name, surface_master,
                      {"BaseColorMap": textures["D"], "NormalMap": textures["N"], "ORMMap": textures["ORM"]}, values, vectors, pm=pm)
    for entry in C.DECALS:
        textures = decal_textures[entry["name"]]
        make_instance(MI_DIR + "/Decals", "MI_WH_Decal_" + entry["name"], decal_master,
                      {"DecalMap": textures["D"], "NormalMap": textures["N"]}, DECAL_SETTINGS.get(entry["name"], {}),
                      DECAL_VECTORS.get(entry["name"]), switches={"UseNormalMap": textures["N"] is not None})
    for (name, source, scalars, vectors) in DECAL_VARIANTS:
        textures = decal_textures[source]
        make_instance(MI_DIR + "/Decals", "MI_WH_Decal_" + name, decal_master, {"DecalMap": textures["D"], "NormalMap": textures["N"]},
                      scalars, vectors, switches={"UseNormalMap": textures["N"] is not None})
    eal.save_directory(MI_DIR, only_if_is_dirty=True, recursive=True)
    yield

    log("Meshes")
    mesh_count = 0
    for entry in C.MESHES:
        textures = prop_textures[entry["name"]]
        mi = make_instance(MI_DIR + "/Props", "MI_WH_" + entry["name"], prop_master,
                           {"BaseColorMap": textures["D"], "NormalMap": textures["N"], "ORMMap": textures["ORM"]}, pm=entry["pm"])
        meshes = import_mesh_entry(entry, mi)
        mesh_count += len(meshes)
        for asset in [mi] + meshes:
            eal.save_loaded_asset(asset, only_if_is_dirty=True)
        unreal.SystemLibrary.collect_garbage()
        yield

    eal.save_directory(ROOT, only_if_is_dirty=True, recursive=True)
    log("Summary: %d meshes from %d FBX (%d excluded), %d surfaces, %d decals, %s" % (
        mesh_count, len(C.MESHES), len(C.EXCLUDED_MESHES), len(C.SURFACES), len(C.DECALS), counts))


STEP_INTERVAL = 20  # editor frames between two steps
runner = {"tick": 0, "handle": None, "steps": None, "busy": False}


def finish():
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    log("Done")
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


def on_tick(delta_time):
    # starts once the editor has finished starting: the editor subsystems (static mesh editing) exist from then on.
    # Saving ticks Slate: a step never starts from inside another one
    runner["tick"] += 1
    if runner["busy"] or runner["tick"] < 30 or runner["tick"] % STEP_INTERVAL:
        return
    runner["busy"] = True
    try:
        if runner["steps"] is None:
            runner["steps"] = decal_steps() if ONLY_DECALS else steps()
        next(runner["steps"])
    except StopIteration:
        finish()
    except Exception:
        log("EXCEPTION " + traceback.format_exc())
        finish()
    finally:
        runner["busy"] = False


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
