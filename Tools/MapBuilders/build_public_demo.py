# Strike Force - public demo map builder (Lot 25)
#
# Builds /Game/Maps/L_PublicDemo.umap, the map of the public repository: it only uses content made for the project and
# the engine's own, so it opens the same way with or without the third-party packs (Docs/licenses, category 1). A walled
# yard open to the sky, its ground and walls in the cobbles and the facade textures of Varnovo (on M_SF_DemoSurface, a
# small master material of the project with a tiling per instance, made here), and on plinths the models built by
# script for the game: the PA-12 pump shotgun, the MLR-46 light machine gun, the pistol, the attachments, the 12 gauge
# shell, the drone and the bomb of the killstreaks, the strike aircraft hung above the yard, a Domination flag. The game
# mode is the engine's GameModeBase: a free camera (WASD, mouse, E and Q up and down).
#
#   powershell -File Tools/Automation/run_editor.ps1 -Script "<absolute path>/Tools/MapBuilders/build_public_demo.py" -Lot Lot25
#
# Environment: SF_BUILD_REPORT (JSON report, default Saved/Lot25/build_public_demo.json), SF_QUIT_EDITOR=1.
# Every generated actor is tagged SF_PublicDemo: running the script again rebuilds the map. No other map is opened.

import json
import math
import os
import traceback

import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
REPORT = os.environ.get("SF_BUILD_REPORT", os.path.join(PROJECT, "Saved", "Lot25", "build_public_demo.json"))
MAP_PATH = "/Game/Maps/L_PublicDemo"
FOLDER = "/Game/Publish/Demo"
GEN_TAG = "SF_PublicDemo"
CUBE = "/Engine/BasicShapes/Cube"

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
report = {"errors": [], "exhibits": {}}

# the yard: X from 0 (the camera side, open) to DEPTH, Y from -HALF to HALF, walls HEIGHT high (cm)
DEPTH, HALF, HEIGHT, WALL = 2600.0, 1200.0, 500.0, 30.0
PLINTH = (120.0, 120.0, 100.0)

# exhibits: label, pieces (assembled at one origin, as modelled), row X, Y, largest size wanted on the plinth (cm, None:
# on the ground at its own size, no plinth)
EXHIBITS = [
    ("PA-12", ["/Game/Weapons/Shotgun/Meshes/SM_SF_Shotgun_Body", "/Game/Weapons/Shotgun/Meshes/SM_SF_Shotgun_Pump",
               "/Game/Weapons/Shotgun/Meshes/SM_SF_Shotgun_RearSight"], 700.0, -750.0, 100.0),
    ("MLR-46", ["/Game/Weapons/LMG/Meshes/SM_SF_LMG_Body", "/Game/Weapons/LMG/Meshes/SM_SF_LMG_Box",
                "/Game/Weapons/LMG/Meshes/SM_SF_LMG_Cover", "/Game/Weapons/LMG/Meshes/SM_SF_LMG_RearSight"], 700.0, -250.0, 110.0),
    ("PISTOL", ["/Game/Weapons/Pistol/Meshes/SM_SF_Pistol_Frame", "/Game/Weapons/Pistol/Meshes/SM_SF_Pistol_Slide",
                "/Game/Weapons/Pistol/Meshes/SM_SF_Pistol_Mag"], 700.0, 250.0, 60.0),
    ("SUPPRESSOR", ["/Game/Weapons/Shared/Attachments/SM_SF_Att_Suppressor"], 700.0, 750.0, 50.0),
    ("RED DOT", ["/Game/Weapons/Shared/Attachments/SM_SF_Att_RedDot"], 1150.0, -750.0, 40.0),
    ("GRIP", ["/Game/Weapons/Shared/Attachments/SM_SF_Att_Grip"], 1150.0, -250.0, 40.0),
    ("12 GAUGE", ["/Game/Weapons/Shotgun/Meshes/SM_SF_Shotgun_Shell"], 1150.0, 250.0, 30.0),
    ("BOMB", ["/Game/Weapons/Shared/Streaks/SM_SF_Bomb"], 1150.0, 750.0, 110.0),
    ("DRONE", ["/Game/Weapons/Shared/Streaks/SM_SF_Drone"], 2050.0, -100.0, None),
]
AIRCRAFT = "/Game/Weapons/Shared/Streaks/SM_SF_StrikeAircraft"
FLAG = "/Game/Environment/Shared/SM_SF_FlagBanner"
PLINTH_MATERIAL = "/Game/Weapons/Shared/Streaks/M_SF_Aircraft_Dark"


def log(text):
    unreal.log_warning("[build_public_demo] " + str(text))


def error(text):
    report["errors"].append(text)
    log("ERROR " + text)


# --- the surface material -------------------------------------------------------------------------------------------

def sampler_for(texture):
    """The sampler type a texture parameter needs, from the compression of its default texture"""
    compression = texture.get_editor_property("compression_settings")
    srgb = texture.get_editor_property("srgb")
    if compression == unreal.TextureCompressionSettings.TC_NORMALMAP:
        return unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
    if compression == unreal.TextureCompressionSettings.TC_MASKS:
        return unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
    if compression == unreal.TextureCompressionSettings.TC_GRAYSCALE:
        return unreal.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE if srgb else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    return unreal.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR


def surface_master():
    """Colour, normal and ORM textures repeated TilingU x TilingV times over the UVs of the mesh"""
    path = FOLDER + "/M_SF_DemoSurface"
    mat = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset("M_SF_DemoSurface", FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    defaults = {k: eal.load_asset("/Game/Environment/Town/Textures/T_Town_Cobble_" + k) for k in ("D", "N", "ORM")}
    x = [-1400]

    def node(cls, **props):
        x[0] += 160
        expr = mel.create_material_expression(mat, cls, x[0], 0)
        for key, value in props.items():
            expr.set_editor_property(key, value)
        return expr

    def link(src, dst, dst_input, src_output=""):
        if not mel.connect_material_expressions(src, src_output, dst, dst_input):
            error("could not connect %s.%s -> %s.%s" % (src.get_name(), src_output, dst.get_name(), dst_input))

    uv = node(unreal.MaterialExpressionTextureCoordinate)
    tile_u = node(unreal.MaterialExpressionScalarParameter, parameter_name="TilingU", default_value=4.0)
    tile_v = node(unreal.MaterialExpressionScalarParameter, parameter_name="TilingV", default_value=4.0)
    tiles = node(unreal.MaterialExpressionAppendVector)
    link(tile_u, tiles, "A")
    link(tile_v, tiles, "B")
    scaled = node(unreal.MaterialExpressionMultiply)
    link(uv, scaled, "A")
    link(tiles, scaled, "B")
    samples = {}
    for name, key in (("BaseColorMap", "D"), ("NormalMap", "N"), ("ORMMap", "ORM")):
        sample = node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name=name, texture=defaults[key], sampler_type=sampler_for(defaults[key]))
        link(scaled, sample, "UVs")
        samples[key] = sample
    mel.connect_material_property(samples["D"], "RGB", MP.MP_BASE_COLOR)
    mel.connect_material_property(samples["N"], "RGB", MP.MP_NORMAL)
    mel.connect_material_property(samples["ORM"], "R", MP.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(samples["ORM"], "G", MP.MP_ROUGHNESS)
    mel.connect_material_property(samples["ORM"], "B", MP.MP_METALLIC)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    report["material"] = {"expressions": mel.get_num_material_expressions(mat),
                          "samplers": {k: str(sampler_for(t)) for k, t in defaults.items()}}
    return mat


def surface(name, texture_set, tiling_u, tiling_v, master):
    path = FOLDER + "/" + name
    mi = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", master)
    for param, key in (("BaseColorMap", "D"), ("NormalMap", "N"), ("ORMMap", "ORM")):
        texture = eal.load_asset("/Game/Environment/Town/Textures/T_Town_%s_%s" % (texture_set, key))
        if texture:
            mel.set_material_instance_texture_parameter_value(mi, param, texture)
        else:
            error("texture T_Town_%s_%s missing" % (texture_set, key))
    mel.set_material_instance_scalar_parameter_value(mi, "TilingU", tiling_u)
    mel.set_material_instance_scalar_parameter_value(mi, "TilingV", tiling_v)
    eal.save_loaded_asset(mi, False)
    return mi


# --- actors ------------------------------------------------------------------------------------------------------------

def tag(actor, label):
    actor.tags = [unreal.Name(GEN_TAG)]
    actor.set_actor_label(label)
    return actor


def box(label, center, size, material):
    """An engine cube (1 m, centered) scaled to size (cm), with a material"""
    actor = eas.spawn_actor_from_object(eal.load_asset(CUBE), unreal.Vector(*center), unreal.Rotator())
    actor.set_actor_scale3d(unreal.Vector(size[0] / 100.0, size[1] / 100.0, size[2] / 100.0))
    actor.get_component_by_class(unreal.StaticMeshComponent).set_material(0, material)
    return tag(actor, label)


def label_text(text, location, size=22.0):
    actor = eas.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(*location), unreal.Rotator(0.0, 0.0, 180.0))
    comp = actor.get_component_by_class(unreal.TextRenderComponent)
    comp.set_editor_property("text", unreal.Text(text))
    comp.set_editor_property("world_size", size)
    comp.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)
    comp.set_editor_property("text_render_color", unreal.Color(230, 230, 230, 255))
    return tag(actor, "Label " + text)


def union_bounds(meshes):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for mesh in meshes:
        b = mesh.get_bounding_box()
        for i, (a, c) in enumerate(((b.min.x, b.max.x), (b.min.y, b.max.y), (b.min.z, b.max.z))):
            lo[i] = min(lo[i], a)
            hi[i] = max(hi[i], c)
    return lo, hi


def exhibit(name, pieces, x, y, wanted, plinth_material):
    meshes = [eal.load_asset(p) for p in pieces]
    if not all(meshes):
        error("%s: missing %s" % (name, [p for p, m in zip(pieces, meshes) if not m]))
        meshes = [m for m in meshes if m]
        if not meshes:
            return
    lo, hi = union_bounds(meshes)
    size = [hi[i] - lo[i] for i in range(3)]
    # the long side across the view of the camera (along Y): a mesh longest along X turns a quarter
    yaw = 90.0 if size[0] >= size[1] else 0.0
    scale = max(1.0, min(4.0, wanted / max(size))) if wanted else 1.0
    top = PLINTH[2] if wanted else 0.0
    if wanted:
        box("Plinth " + name, (x, y, PLINTH[2] * 0.5), PLINTH, plinth_material)
    center = [(hi[i] + lo[i]) * 0.5 for i in range(3)]
    # the pieces turn about the middle of their bounds, which sits on the middle of the plinth top, the lowest point on it
    rot = unreal.Rotator(0.0, 0.0, yaw)
    cos, sin = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    ox, oy = center[0] * scale * cos - center[1] * scale * sin, center[0] * scale * sin + center[1] * scale * cos
    base = unreal.Vector(x - ox, y - oy, top + 2.0 - lo[2] * scale)
    for path, mesh in zip(pieces, meshes):
        actor = eas.spawn_actor_from_object(mesh, base, rot)
        actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        tag(actor, "%s %s" % (name, path.rsplit("/", 1)[1]))
    front = (PLINTH[0] * 0.5 if wanted else size[1 if yaw else 0] * 0.5) + 2.0
    label_text(name, (x - front, y, 55.0 if wanted else 30.0))
    report["exhibits"][name] = {"size_cm": [round(s, 1) for s in size], "scale": round(scale, 2), "yaw": yaw}


def build():
    if eal.does_asset_exist(MAP_PATH):
        world = unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
        removed = 0
        for actor in eas.get_all_level_actors():
            if unreal.Name(GEN_TAG) in actor.tags:
                eas.destroy_actor(actor)
                removed += 1
        log("loaded the existing map, removed %d generated actors" % removed)
    else:
        world = unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
        log("created a new blank map")
    ws = world.get_world_settings()
    ws.set_editor_property("default_game_mode", unreal.GameModeBase.static_class())

    master = surface_master()
    ground = surface("MI_SF_Demo_Cobble", "Cobble", DEPTH / 200.0, HALF * 2.0 / 200.0, master)
    back = surface("MI_SF_Demo_Facade_Back", "Facade", HALF * 2.0 / 400.0, HEIGHT / 400.0, master)
    side = surface("MI_SF_Demo_Facade_Side", "Facade", DEPTH / 400.0, HEIGHT / 400.0, master)
    plinth_material = eal.load_asset(PLINTH_MATERIAL)

    box("Ground", (DEPTH * 0.5, 0.0, -10.0), (DEPTH + 400.0, HALF * 2.0 + 400.0, 20.0), ground)
    box("Wall Back", (DEPTH + WALL * 0.5, 0.0, HEIGHT * 0.5), (WALL, HALF * 2.0 + WALL * 2.0, HEIGHT), back)
    box("Wall Left", (DEPTH * 0.5, -HALF - WALL * 0.5, HEIGHT * 0.5), (DEPTH, WALL, HEIGHT), side)
    box("Wall Right", (DEPTH * 0.5, HALF + WALL * 0.5, HEIGHT * 0.5), (DEPTH, WALL, HEIGHT), side)

    for name, pieces, x, y, wanted in EXHIBITS:
        try:
            exhibit(name, pieces, x, y, wanted, plinth_material)
        except Exception:
            error("%s: %s" % (name, traceback.format_exc()))

    # the aircraft hangs above the back of the yard, nose to the left; the flag stands against the back wall
    aircraft = eal.load_asset(AIRCRAFT)
    if aircraft:
        lo, hi = union_bounds([aircraft])
        length = max(hi[0] - lo[0], hi[1] - lo[1])
        scale = min(1.0, 1600.0 / max(length, 1.0))
        tag(eas.spawn_actor_from_object(aircraft, unreal.Vector(1450.0, 0.0, 780.0), unreal.Rotator(0.0, 0.0, 90.0 if hi[0] - lo[0] >= hi[1] - lo[1] else 0.0)), "Strike Aircraft")
        report["exhibits"]["AIRCRAFT"] = {"length_cm": round(length, 1), "scale": scale}
    flag = eal.load_asset(FLAG)
    if flag:
        lo, hi = union_bounds([flag])
        # a cloth without thickness, modelled in the XZ plane: turned a quarter to face the camera, twice its size
        banner = tag(eas.spawn_actor_from_object(flag, unreal.Vector(DEPTH - 40.0, 950.0, 140.0 - lo[2] * 2.0), unreal.Rotator(0.0, 0.0, 90.0)), "Domination Flag")
        banner.set_actor_scale3d(unreal.Vector(2.0, 2.0, 2.0))
        label_text("DOMINATION FLAG", (DEPTH - 42.0, 950.0, 90.0))
        report["exhibits"]["FLAG"] = {"size_cm": [round(hi[i] - lo[i], 1) for i in range(3)]}
    label_text("STRIKE FORCE  /  CONTENT MADE FOR THE PROJECT", (DEPTH - 2.0, 0.0, HEIGHT - 80.0), 40.0)

    # light: the engine sun, sky, atmosphere and fog, nothing of the project
    sun = tag(eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1000), unreal.Rotator(0.0, -42.0, 35.0)), "Sun")
    sun_comp = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sun_comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sun_comp.set_editor_property("intensity", 8.0)
    sun_comp.set_editor_property("atmosphere_sun_light", True)
    sky = tag(eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 600), unreal.Rotator()), "Sky Light")
    sky_comp = sky.get_component_by_class(unreal.SkyLightComponent)
    sky_comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky_comp.set_editor_property("real_time_capture", True)
    tag(eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator()), "Sky Atmosphere")
    tag(eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, -200), unreal.Rotator()), "Fog")

    # the camera starts at the open side, looking at the plinths
    tag(eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(150.0, 0.0, 180.0), unreal.Rotator(0.0, 0.0, 0.0)), "Player Start")

    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        error("could not save %s" % MAP_PATH)
    else:
        log("saved %s" % MAP_PATH)
    report["actors"] = sum(1 for a in eas.get_all_level_actors() if unreal.Name(GEN_TAG) in a.tags)


runner = {"tick": 0, "handle": None}


def step(_delta):
    runner["tick"] += 1
    if runner["tick"] < 30:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    try:
        build()
    except Exception:
        error(traceback.format_exc())
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    log("[SF_PUBLIC_DEMO_DONE] %d errors, %s actors -> %s" % (len(report["errors"]), report.get("actors"), REPORT))
    if os.environ.get("SF_QUIT_EDITOR") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(step)
