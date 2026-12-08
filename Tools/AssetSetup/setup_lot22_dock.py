# Strike Force - Lot 22: assets of the Dockside map (full editor)
#
#   Tools/Automation/run_editor.ps1 -Script .../Tools/AssetSetup/setup_lot22_dock.py
# Prerequisites (outside Unreal):
#   blender -b --factory-startup -P Tools/AssetSetup/blender_lot22_dock.py -- <SF_DOCK_SRC>\fbx
#   python Tools/AssetSetup/make_lot22_dock_textures.py <SF_DOCK_SRC>
# Environment: SF_REPORT (report file), SF_QUIT_EDITOR=1, SF_DOCK_SRC (default D:\StrikeForce_Storage\Work\Lot22\dock),
# SF_REIMPORT (comma separated mesh names imported again, or "all"), SF_REBUILD_MATERIALS=1 (rain and water rebuilt in place).
#
#   /Game/Environment/R4Kit/Materials   MI_R4_Asphalt_Wet, MI_R4_Concrete_Wet (the ground of a quay under the rain: the
#                                       surfaces of the kit, darker and smooth), MI_R4_Paint_Yellow, MI_R4_Hull_Dark,
#                                       MI_R4_Hull_Red
#   /Game/Environment/Dock/Materials    M_Dock_Rain (falling streaks, unlit, translucent), M_Dock_Water (the harbor at night)
#   /Game/Environment/Dock/Textures     T_Dock_RainStreaks
#   /Game/Environment/Dock/Meshes       SM_Dock_RainShell, SM_Dock_Bollard, SM_Dock_LightMast, SM_Dock_Crane
#   /Game/Environment/R4Kit/Textures    T_R4_Sign_PortOffice, T_R4_Sign_Workshop, T_R4_Sign_GateHouse and their decals
#                                       MI_R4_Decal_Sign_<name> beside those of the quarry (the builders find a plate by
#                                       its name)
# Uses the helpers of import_lot19_assets.py (same folder).

import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "setup_lot22_dock.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
open(REPORT, "w", encoding="utf-8").close()
os.environ["SF_IMPORT_LIBRARY"] = "1"
os.environ["SF_REPORT"] = REPORT
import import_lot19_assets as L19  # noqa: E402

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
ST = unreal.MaterialSamplerType
KIT_MAT = L19.KIT_ROOT + "/Materials"
DOCK = "/Game/Environment/Dock"
SRC = os.environ.get("SF_DOCK_SRC", r"D:\StrikeForce_Storage\Work\Lot22\dock")
REIMPORT = [n for n in os.environ.get("SF_REIMPORT", "").split(",") if n]
REBUILD_MATERIALS = os.environ.get("SF_REBUILD_MATERIALS", "0") == "1"
log = L19.log

MESHES = ["SM_Dock_RainShell", "SM_Dock_Bollard", "SM_Dock_LightMast", "SM_Dock_Crane"]
SIGNS = ["PortOffice", "Workshop", "GateHouse"]
# drawn as ordinary meshes: the translucent shell, and the thin mast Nanite turns into noise
NOT_NANITE = ("SM_Dock_RainShell", "SM_Dock_LightMast")

# (name, texture set, tile cm, scalars, vectors, physical material)
SURFACES = [
    ("Asphalt_Wet", "Q:Asphalt_Quarry", 500, {"MetallicScale": 0.0, "MacroStrength": 0.3, "PaintAmount": 0.45, "RoughnessAdd": -0.6}, {"PaintColor": (0.02, 0.022, 0.025)}, L19.CON),
    ("Concrete_Wet", "WH:Concrete", 420, {"PaintAmount": 0.85, "DetailStrength": 0.9, "MacroStrength": 0.4, "RoughnessAdd": -0.6}, {"PaintColor": (0.04, 0.042, 0.045)}, L19.CON),
    ("Paint_Yellow", "WH:MetalPanels", 200, {"PaintAmount": 1.0, "DetailStrength": 0.4, "RoughnessAdd": -0.1, "MetallicScale": 0.0, "MacroStrength": 0.15}, {"PaintColor": (0.5, 0.33, 0.02)}, L19.MET),
    ("Hull_Dark", "WH:MetalPanels", 400, {"PaintAmount": 1.0, "DetailStrength": 0.5, "RoughnessAdd": 0.0, "MetallicScale": 0.0, "MacroStrength": 0.3}, {"PaintColor": (0.012, 0.016, 0.03)}, L19.MET),
    ("Hull_Red", "WH:MetalPanels", 400, {"PaintAmount": 1.0, "DetailStrength": 0.5, "RoughnessAdd": 0.0, "MetallicScale": 0.0, "MacroStrength": 0.3}, {"PaintColor": (0.2, 0.02, 0.015)}, L19.MET),
]


def build_surfaces():
    master = eal.load_asset("/Game/Environment/Warehouse/Materials/M_WH_Surface")
    for (name, key, tile, scalars, vectors, pm) in SURFACES:
        tex = L19.surface_textures(key, {})
        values = {"TileSize": tile, "MeanLuminance": 0.105 if key == "WH:Concrete" else 0.1}
        values.update(scalars)
        L19.make_instance(KIT_MAT, "MI_R4_" + name, master, {"BaseColorMap": tex["D"], "NormalMap": tex["N"], "ORMMap": tex["ORM"]}, values, vectors, pm=pm)
        log("surface MI_R4_%s" % name)
    eal.save_directory(KIT_MAT, only_if_is_dirty=True, recursive=True)


def build_signs():
    """The plates of the terminal: their textures in the folder of the kit, a decal instance each on the decal master
    of Quarry Outpost R4, with the values its own plates have"""
    master = eal.load_asset(KIT_MAT + "/M_R4_Decal")
    if master is None:
        log("ERROR no decal master M_R4_Decal: run import_lot20_assets.py")
        return
    for name in SIGNS:
        texture_name = "T_R4_Sign_" + name
        source = os.path.join(SRC, texture_name + ".png")
        path = L19.KIT_ROOT + "/Textures/" + texture_name
        if not os.path.exists(source):
            log("ERROR missing file %s" % source)
            continue
        if not eal.does_asset_exist(path) or texture_name in REIMPORT or "all" in REIMPORT:
            L19.import_task(source, L19.KIT_ROOT + "/Textures", texture_name)
        texture = eal.load_asset(path)
        if texture is None:
            log("ERROR texture %s not imported" % texture_name)
            continue
        texture.set_editor_property("srgb", True)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
        texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
        eal.save_loaded_asset(texture, only_if_is_dirty=False)
        L19.make_instance(KIT_MAT + "/Decals", "MI_R4_Decal_Sign_" + name, master, {"DecalMap": texture}, {"Roughness": 0.55, "FadeStart": 0.6}, {}, {"UseNormalMap": False})
        log("sign MI_R4_Decal_Sign_%s" % name)
    eal.save_directory(KIT_MAT + "/Decals", only_if_is_dirty=True, recursive=True)


def import_rain_texture():
    path = DOCK + "/Textures/T_Dock_RainStreaks"
    source = os.path.join(SRC, "T_Dock_RainStreaks.png")
    if not eal.does_asset_exist(path) or "T_Dock_RainStreaks" in REIMPORT or "all" in REIMPORT:
        if not os.path.exists(source):
            log("ERROR missing file %s" % source)
            return None
        L19.import_task(source, DOCK + "/Textures", "T_Dock_RainStreaks")
    texture = eal.load_asset(path)
    if texture:
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        eal.save_loaded_asset(texture, False)
    return texture


def start(name, **props):
    """The material, emptied when it is built again. Returns (material, to build)"""
    mat, created = L19.load_or_create(DOCK + "/Materials", name, unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        if not REBUILD_MATERIALS:
            return mat, False
        for _ in range(8):
            if mel.get_num_material_expressions(mat) == 0:
                break
            mel.delete_all_material_expressions(mat)
    for key, value in props.items():
        mat.set_editor_property(key, value)
    return mat, True


def build_rain(texture):
    """Falling streaks: the texture is repeated TileU times around the shell and TileV times along its height, and runs down
    it at Speed turns a second. Unlit and faint: a shimmer in front of what is lit. It fades at the top and the bottom of
    the shell and where it meets what stands in it.
    Lot 23: the shell is mapped in Blender with V = 0 at its bottom, and the FBX import turns V over: in the engine V = 0 is
    at its top and grows downward. A pattern that runs down must therefore go to larger V, so the time is taken off V
    (V = UV.y x TileV - Phase). It was added until Lot 22, and the rain of Dockside went up.
    Lot 23: the run of the streaks is the Phase parameter, summed each frame by AShooterWeather from the speed of the
    drops (turns of the texture). A Time x Speed product jumped as soon as the speed changed (a player who starts to run
    moved the pattern by the whole time of the match times the change of speed)"""
    mat, build = start("M_Dock_Rain", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)
    if not build:
        return mat
    g = L19.Graph(mat)
    coord = g.node(unreal.MaterialExpressionTextureCoordinate)
    u = g.add(g.mul(g.mask(coord, "r"), g.scalar("TileU", 8.0, "Rain")), g.scalar("Offset", 0.0, "Rain"))
    v = g.sub(g.mul(g.mask(coord, "g"), g.scalar("TileV", 2.0, "Rain")), g.scalar("Phase", 0.0, "Rain"))
    uv = g.node(unreal.MaterialExpressionAppendVector)
    g.link(u, uv, "A")
    g.link(v, uv, "B")
    streaks = g.texture("Streaks", texture, ST.SAMPLERTYPE_MASKS, uv)
    # ends of the shell: nothing at its very top and bottom
    along = g.mask(coord, "g")
    one = g.const(1.0)
    ends = g.mul(g.saturate(g.mul(along, g.const(6.0))), g.saturate(g.mul(g.sub(one, along), g.const(6.0))))
    opacity = g.mul(g.mul(streaks, ends, "R"), g.scalar("Opacity", 0.6, "Rain"))
    fade = g.node(unreal.MaterialExpressionDepthFade, fade_distance_default=45.0)
    # the pin is named Opacity in the graph (InOpacity is its C++ name)
    g.link(opacity, fade, "Opacity")
    g.output(g.mul(g.vector("RainColor", L19.lc(0.6, 0.66, 0.74), "Rain"), g.scalar("Brightness", 0.22, "Rain")), MP.MP_EMISSIVE_COLOR)
    g.output(fade, MP.MP_OPACITY)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material M_Dock_Rain (unlit, translucent, two sided)")
    return mat


def build_water(waves=None):
    """The harbor at night: nearly black, smooth, its surface moved by two layers of a normal map sliding across each other.
    Lot 23: both layers go downwind (the wind of the map, MPC_SF_Wind), the large one at 55 cm/s, the small one at 32 cm/s
    and 24 degrees off the wind. Until Lot 22 they slid at fixed speeds, the large one against the wind of Dockside"""
    mat, build = start("M_Dock_Water")
    if not build:
        return mat
    g = L19.Graph(mat)
    # Lot 23: the waves of T_Dock_WaterWaves when it is given (the normals of the concrete were nearly flat on the water)
    normal_map = waves if waves else L19.surface_textures("WH:Concrete", {})["N"]
    world = g.mask(g.node(unreal.MaterialExpressionWorldPosition), "rg")
    time = g.node(unreal.MaterialExpressionTime)
    wind = g.mask(g.node(unreal.MaterialExpressionCollectionParameter, collection=unreal.EditorAssetLibrary.load_asset("/Game/Environment/Shared/MPC_SF_Wind"),
                         parameter_name="Wind"), "rg")
    # downwind, of length 1 (a calm map keeps a slow drift along +X)
    length = g.single(unreal.MaterialExpressionSquareRoot, g.add(g.dot(wind, wind), g.const(1.0)))
    down = g.div(wind, length)
    side = g.node(unreal.MaterialExpressionAppendVector)
    g.link(g.mul(g.mask(down, "g"), g.const(-1.0)), side, "A")
    g.link(g.mask(down, "r"), side, "B")
    down2 = g.single(unreal.MaterialExpressionNormalize, g.add(down, g.mul(side, g.const(0.45))))

    def layer(tile, direction, speed):
        # the pattern moves where the texture coordinate comes from: a drift against the direction carries it along it
        drift = g.mul(g.mul(direction, g.const(-speed / tile)), time)
        return g.texture("Waves", normal_map, ST.SAMPLERTYPE_NORMAL, g.add(g.div(world, g.const(tile)), drift))

    # each layer has its weight (tests: the motion probe films them one at a time)
    mixed = g.add(g.mul(layer(900.0 if waves else 1400.0, down, 55.0), g.scalar("Layer1", 1.0, "Water")),
                  g.mul(layer(330.0 if waves else 520.0, down2, 32.0), g.scalar("Layer2", 1.0, "Water")))
    # flattened: the waves of a harbor are low
    flat = g.node(unreal.MaterialExpressionConstant3Vector, constant=L19.lc(0.0, 0.0, 1.0))
    normal = g.single(unreal.MaterialExpressionNormalize, g.lerp(flat, mixed, g.scalar("WaveStrength", 0.5 if waves else 0.22, "Water")))
    g.output(g.vector("WaterColor", L19.lc(0.005, 0.009, 0.013), "Water"), MP.MP_BASE_COLOR)
    g.output(g.scalar("Roughness", 0.07, "Water"), MP.MP_ROUGHNESS)
    g.output(g.const(0.0), MP.MP_METALLIC)
    g.output(g.const(0.6), MP.MP_SPECULAR)
    g.output(normal, MP.MP_NORMAL)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material M_Dock_Water")
    return mat


def steps():
    L19.sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    log("Surfaces of the dock")
    build_surfaces()
    yield
    build_signs()
    yield
    texture = import_rain_texture()
    rain = build_rain(texture) if texture else None
    build_water()
    yield
    log("Meshes of the dock")
    for name in MESHES:
        fbx = os.path.join(SRC, "fbx", name + ".fbx")
        folder = DOCK + "/Meshes"
        path = folder + "/" + name
        if not os.path.exists(fbx):
            log("ERROR missing file %s" % fbx)
            continue
        if not eal.does_asset_exist(path) or name in REIMPORT or "all" in REIMPORT:
            # Blender writes meters with a unit scale the legacy importer ignores: x100 (UCX collisions follow)
            L19.import_task(fbx, folder, name, L19.fbx_options(True, 100.0))
        mesh = eal.load_asset(path)
        if mesh is None:
            log("ERROR mesh %s not imported" % name)
            continue
        slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
        mis = [rain if slot == "Dock_Rain" else eal.load_asset(KIT_MAT + "/MI_R4_" + slot) for slot in slots]
        missing = [slot for slot, m in zip(slots, mis) if m is None]
        if missing:
            log("ERROR %s: no material for the slots %s" % (name, missing))
            continue
        for index, m in enumerate(mis):
            mesh.set_material(index, m)
        summary = L19.setup_mesh(mesh, "simple", mis[0], keep_custom=True)
        if name in NOT_NANITE:
            nanite = L19.sme.get_nanite_settings(mesh)
            nanite.set_editor_property("enabled", False)
            L19.sme.set_nanite_settings(mesh, nanite, True)
        log("  %-22s %s, slots %s" % (name, summary, slots))
        eal.save_loaded_asset(mesh, only_if_is_dirty=False)
        yield
    eal.save_directory(DOCK, only_if_is_dirty=True, recursive=True)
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


# Lot 23: SF_DOCK_LIBRARY=1 imports the builders of this script without running them (setup_lot23_weather.py)
if os.environ.get("SF_DOCK_LIBRARY", "0") != "1":
    runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
