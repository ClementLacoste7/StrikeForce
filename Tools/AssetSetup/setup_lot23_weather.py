# Strike Force - Lot 23: the rain of Dockside (full editor, Tools/Automation/run_editor.ps1)
#
#   M_Dock_Rain         rebuilt from setup_lot22_dock.py, where the direction of the streaks is now right: they ran up the
#                       shells until Lot 22 (the V of the shell grows downward in the engine, the time was added to it).
#                       Lot 23: drawn with T_Dock_RainDrops (short streaks, make_lot23_rain_texture.py), its run given by
#                       the Phase parameter, and Responsive AA on: the temporal anti aliasing kept the streaks of the
#                       previous frames and the rain stood still in slow motion
#   T_Dock_RainDrops    imported from D:/StrikeForce_Storage/Work/Lot23/dock (SF_RAIN_SRC). Never streamed: in a package
#                       its small mips came first, blurred until nothing showed, and the rain appeared at once a third of
#                       a second into the match (stage resident sets it alone)
#   M_Dock_RainSplash   a drop hitting what stands in the open: a ring that widens and fades on a small quad, drawn by the
#                       instances of AShooterWeather (Splashes). Its spawn time is the custom data 0 of the instance.
#                       Unlit and translucent like the streaks, used with instanced meshes
#
#   MPC_SF_Wind         the wind of the map for the materials (Wind = x, y in cm/s, 0, strength), set by the game
#   SM_SF_FlagBanner    the cloth of the flags of Domination: 170 x 105 cm, 24 x 8 cells, in the XZ plane, its edge on
#                       the pole at x = 0 (GeometryScript)
#   M_SF_FlagBanner     its material: the team color (Color, EmissiveStrength as M_SF_TeamMarker), waves running from the
#                       pole to the free edge, larger toward it and with the wind, normal bent by the waves
#                       Lot 24, cycle 41 (stages flagtex then flagmat): the letter of the zone in a frame, hems, sleeve,
#                       seams and creases (T_SF_FlagMarks_A to E, LetterMap, set by AShooterFlag; T_SF_FlagCloth_N), and
#                       the normal turned toward the side of the camera
#   M_Dock_Water        rebuilt from setup_lot22_dock.py: its waves go downwind
#   M_SF_FoliageWind    the dry grass and the dead bushes of the quarry bend with the wind (MPC_SF_Wind): the higher a
#                       point of the plant over its foot, the more it moves; gusts run across the ground downwind. Its
#                       color is that of the paint of M_WH_Surface over a world aligned detail (Tint, DetailMap, TileSize)
#   MI_SF_DryGrassWind, MI_SF_DeadWoodWind   its instances, laid on the slots of SM_R4_DryGrass_A/B/C and SM_R4_DeadBush
#
# Environment: SF_STAGES (rain,splash,wind,flag,flagtex,flagmat,water: rain and splash by default), SF_FLAG_SRC, SF_REPORT, SF_QUIT_EDITOR=1
import math
import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:/Dev/Projects/StrikeForce/Tools/AssetSetup"
sys.path.insert(0, HERE)
SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
REPORT = os.environ.get("SF_REPORT", os.path.join(SAVED, "Lot23", "setup_lot23_weather.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "rain,splash").split(",") if s]
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
# the Dockside script is used as a library: its materials are built again in place, nothing else of it runs
os.environ["SF_DOCK_LIBRARY"] = "1"
os.environ["SF_REBUILD_MATERIALS"] = "1"
os.environ["SF_REPORT"] = REPORT
import setup_lot22_dock as D  # noqa: E402

L19 = D.L19
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
ST = unreal.MaterialSamplerType
lines = []


def log(text):
    lines.append(text)
    unreal.log("[weather] " + text)


RAIN_SRC = os.environ.get("SF_RAIN_SRC", "D:/StrikeForce_Storage/Work/Lot23/dock")


def import_drops():
    path = D.DOCK + "/Textures/T_Dock_RainDrops"
    source = os.path.join(RAIN_SRC, "T_Dock_RainDrops.png")
    if not os.path.exists(source):
        log("ERROR missing file %s" % source)
        return None
    L19.import_task(source, D.DOCK + "/Textures", "T_Dock_RainDrops")
    texture = eal.load_asset(path)
    if texture:
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        texture.set_editor_property("never_stream", True)
        eal.save_loaded_asset(texture, False)
    return texture


def stage_resident():
    """Lot 23: the streaks of the rain always in memory with all their mips (a package streamed them in a third of a
    second after the first frame, and the rain showed up at once)"""
    texture = eal.load_asset(D.DOCK + "/Textures/T_Dock_RainDrops")
    if not texture:
        log("ERROR resident: no T_Dock_RainDrops")
        return
    texture.set_editor_property("never_stream", True)
    eal.save_loaded_asset(texture, False)
    log("resident: %s never streamed %s, %d x %d" % (texture.get_name(), texture.get_editor_property("never_stream"),
                                                    texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))


def stage_rain():
    texture = import_drops()
    if not texture:
        log("ERROR rain: no streak texture")
        return
    mat = D.build_rain(texture)
    # drawn after the temporal anti aliasing: in its history the streaks of the last frames won over those of the frame,
    # and the rain stood still on the screen at the speed of the game (motion probe, Lot 23)
    mat.set_editor_property("translucency_pass", unreal.MaterialTranslucencyPass.MTP_AFTER_MOTION_BLUR)
    mat.set_editor_property("enable_responsive_aa", True)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("rain: %s rebuilt with %s, %d expressions, responsive AA %s, pass %s" % (mat.get_name(), texture.get_name(), mel.get_num_material_expressions(mat),
                                                                               mat.get_editor_property("enable_responsive_aa"), mat.get_editor_property("translucency_pass")))


def power(g, a, exponent):
    """a to a constant power (the pins of the node are Base and Exp, not A and B)"""
    expr = g.node(unreal.MaterialExpressionPower, const_exponent=exponent)
    g.link(a, expr, "Base")
    return expr


def stage_splash():
    mat, build = D.start("M_Dock_RainSplash", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_UNLIT,
                         two_sided=True)
    if not build:
        return
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    g = L19.Graph(mat)
    spawn = g.node(unreal.MaterialExpressionPerInstanceCustomData, data_index=0, const_default_value=-100.0)
    time = g.node(unreal.MaterialExpressionTime)
    life = g.scalar("Life", 0.45, "Splash")
    age = g.saturate(g.div(g.sub(time, spawn), life))
    # distance from the middle of the quad: 0 in its middle, 1 at the middle of its edges
    coord = g.node(unreal.MaterialExpressionTextureCoordinate)
    centred = g.mul(g.sub(coord, g.node(unreal.MaterialExpressionConstant2Vector, r=0.5, g=0.5)), g.const(2.0))
    d = g.single(unreal.MaterialExpressionSquareRoot, g.dot(centred, centred))
    # the ring leaves the point of impact fast and slows down, it thickens and fades as it goes
    radius = g.mul(power(g, age, 0.6), g.const(0.9))
    width = g.add(g.const(0.07), g.mul(age, g.const(0.1)))
    gap = g.single(unreal.MaterialExpressionAbs, g.sub(d, radius))
    ring = g.saturate(g.sub(g.const(1.0), g.div(gap, width)))
    # the drop itself at the very start: a small bright spot that is gone after a fifth of the life
    spot = g.mul(g.saturate(g.sub(g.const(1.0), g.div(d, g.const(0.22)))), g.saturate(g.sub(g.const(1.0), g.mul(age, g.const(5.0)))))
    fade = power(g, g.sub(g.const(1.0), age), 2.0)
    inside = g.saturate(g.mul(g.sub(g.const(1.0), d), g.const(8.0)))
    shape = g.mul(g.mul(g.add(g.mul(ring, g.const(0.8)), spot), fade), inside)
    g.output(g.mul(shape, g.scalar("Opacity", 0.45, "Splash")), MP.MP_OPACITY)
    g.output(g.mul(g.vector("SplashColor", L19.lc(0.6, 0.66, 0.74), "Splash"), g.scalar("Brightness", 0.3, "Splash")), MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("splash: %s built, %d expressions, used with instanced meshes %s" % (mat.get_name(), mel.get_num_material_expressions(mat),
                                                                            mat.get_editor_property("used_with_instanced_static_meshes")))


SHARED = "/Game/Environment/Shared"


def stage_wind():
    path = SHARED + "/MPC_SF_Wind"
    if eal.does_asset_exist(path):
        mpc = eal.load_asset(path)
    else:
        mpc = unreal.AssetToolsHelpers.get_asset_tools().create_asset("MPC_SF_Wind", SHARED, unreal.MaterialParameterCollection,
                                                                     unreal.MaterialParameterCollectionFactoryNew())
    names = [str(p.get_editor_property("parameter_name")) for p in mpc.get_editor_property("vector_parameters")]
    if "Wind" not in names:
        p = unreal.CollectionVectorParameter()
        p.set_editor_property("parameter_name", "Wind")
        # the breeze of a map without a weather actor (AShooterWeather::GetWorldWind)
        p.set_editor_property("default_value", unreal.LinearColor(180.0, -60.0, 0.0, 0.38))
        mpc.set_editor_property("vector_parameters", list(mpc.get_editor_property("vector_parameters")) + [p])
    eal.save_loaded_asset(mpc, False)
    log("wind: %s, vector parameters %s" % (path, [str(p.get_editor_property("parameter_name")) for p in mpc.get_editor_property("vector_parameters")]))


def stage_flag_mesh():
    path = SHARED + "/SM_SF_FlagBanner"
    dm = unreal.DynamicMesh()
    options = unreal.GeometryScriptPrimitiveOptions()
    # the rectangle of GeometryScript lies in XY around its center: turned up into XZ, its edge moved onto the pole
    place = unreal.Transform(unreal.Vector(85.0, 0.0, 0.0), unreal.Rotator(roll=90.0, pitch=0.0, yaw=0.0), unreal.Vector(1.0, 1.0, 1.0))
    unreal.GeometryScript_Primitives.append_rectangle_xy(dm, options, place, 170.0, 105.0, 24, 8)
    if not eal.does_asset_exist(path):
        # a copy of the engine plane, whose mesh is then replaced
        eal.duplicate_asset("/Engine/BasicShapes/Plane", path)
    mesh = eal.load_asset(path)
    copy_options = unreal.GeometryScriptCopyMeshToAssetOptions()
    copy_options.set_editor_property("enable_recompute_normals", True)
    copy_options.set_editor_property("enable_recompute_tangents", True)
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, mesh, copy_options, unreal.GeometryScriptMeshWriteLOD())
    eal.save_asset(path)
    mesh = eal.load_asset(path)
    box = mesh.get_bounding_box()
    log("flag mesh: %s, bounds %s to %s, %d vertices" % (path, [round(v) for v in (box.min.x, box.min.y, box.min.z)], [round(v) for v in (box.max.x, box.max.y, box.max.z)],
                                                      unreal.GeometryScript_MeshQueries.get_vertex_count(dm)))


FLAG_SRC = os.environ.get("SF_FLAG_SRC", "D:/StrikeForce_Storage/Work/Lot24/flag_tex")
FLAG_LETTERS = ("A", "B", "C", "D", "E")


def import_flag_texture(name, normal):
    path = SHARED + "/" + name
    source = os.path.join(FLAG_SRC, name + ".png")
    if not os.path.exists(source):
        log("ERROR missing file %s" % source)
        return None
    L19.import_task(source, SHARED, name)
    texture = eal.load_asset(path)
    if texture:
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if normal else unreal.TextureCompressionSettings.TC_MASKS)
        texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if normal else unreal.TextureGroup.TEXTUREGROUP_WORLD)
        # never streamed (85 KB each with their mips): the letter was blurred for the first frames each time the view came
        # near a flag, while its fine mips came in (C41b_flag_dock, frame 0 against frame 6)
        texture.set_editor_property("never_stream", True)
        eal.save_loaded_asset(texture, False)
    return texture


def stage_flag_textures():
    """Lot 24, cycle 41: the letters, hems and creases of the cloth (make_lot24_flag_textures.py, SF_FLAG_SRC)"""
    done = [name for name in ["T_SF_FlagMarks_" + letter for letter in FLAG_LETTERS] if import_flag_texture(name, False)]
    if import_flag_texture("T_SF_FlagCloth_N", True):
        done.append("T_SF_FlagCloth_N")
    log("flag textures: %s" % done)


def stage_flag_material():
    mat, created = L19.load_or_create(SHARED, "M_SF_FlagBanner", unreal.Material, unreal.MaterialFactoryNew())
    for _ in range(8):
        if mel.get_num_material_expressions(mat) == 0:
            break
        mel.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("tangent_space_normal", False)
    g = L19.Graph(mat)
    wind = g.node(unreal.MaterialExpressionCollectionParameter, collection=eal.load_asset(SHARED + "/MPC_SF_Wind"), parameter_name="Wind")
    strength = g.mask(wind, "a")
    along = g.node(unreal.MaterialExpressionTransform, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                   transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.link(g.const3(1.0, 0.0, 0.0), along, "")
    across = g.node(unreal.MaterialExpressionTransform, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                    transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.link(g.const3(0.0, 1.0, 0.0), across, "")
    length = g.scalar("Length", 170.0, "Flag")
    # share of the length from the pole (0) to the free edge (1), from the place of the point on the banner.
    # Lot 24, cycle 41: the object position of a material is the middle of the bounds of the cloth, not its pivot on the
    # pole: U was 0 over the half of the cloth by the pole, and the waves began in its middle (AlongShift 0.5 puts it right)
    offset = g.sub(g.node(unreal.MaterialExpressionWorldPosition), g.node(unreal.MaterialExpressionObjectPositionWS))
    along_shift = g.scalar("AlongShift", 0.5, "Flag")
    u = g.saturate(g.add(g.div(g.dot(offset, along), length), along_shift))
    waves = g.scalar("Waves", 1.3, "Flag")
    # turns of the wave: it runs from the pole to the free edge (the phase goes down along the banner)
    turns = g.add(g.sub(g.mul(g.node(unreal.MaterialExpressionTime), g.scalar("Frequency", 2.2, "Flag")), g.mul(u, waves)),
                  g.scalar("Phase", 0.0, "Flag"))
    turns2 = g.add(g.mul(turns, g.const(2.3)), g.const(0.27))
    s1 = g.single(unreal.MaterialExpressionSine, turns, period=1.0)
    s2 = g.single(unreal.MaterialExpressionSine, turns2, period=1.0)
    c1 = g.single(unreal.MaterialExpressionCosine, turns, period=1.0)
    c2 = g.single(unreal.MaterialExpressionCosine, turns2, period=1.0)
    # the cloth is held at the pole and free at its edge: the waves grow along it, already there in its middle
    grow = g.node(unreal.MaterialExpressionPower, const_exponent=0.8)
    g.link(u, grow, "Base")
    # (Lot 24, cycle 41: 16 cm at the free edge, which had 11.5 cm with the U of the bounds)
    amp = g.mul(g.mul(grow, g.scalar("Flutter", 16.0, "Flag")), g.add(g.const(0.45), g.mul(strength, g.const(0.55))))
    wave = g.add(s1, g.mul(s2, g.const(0.35)))
    # in a light wind the free edge sags a little
    sag = g.mul(g.mul(g.mul(u, u), g.sub(g.const(1.0), g.mul(strength, g.const(0.7)))), g.scalar("Sag", -6.0, "Flag"))
    up = g.const3(0.0, 0.0, 1.0)
    g.output(g.add(g.mul(across, g.mul(amp, wave)), g.mul(up, sag)), MP.MP_WORLD_POSITION_OFFSET)
    # slope of the cloth along its length (cm per cm), and the normal it bends
    slope = g.mul(g.mul(amp, g.div(g.mul(waves, g.const(-6.2832)), length)), g.add(c1, g.mul(c2, g.const(0.8))))
    normal = g.single(unreal.MaterialExpressionNormalize, g.sub(across, g.mul(along, slope)))
    color = g.vector("Color", L19.lc(0.45, 0.45, 0.42), "Flag")
    # a cloth is darker than the flat color of the markers: lit by a lamp, the gray of a neutral flag was white and its
    # folds did not show
    albedo = g.scalar("Albedo", 0.5, "Flag")
    # its glow follows the folds: brighter on the side of each wave turned one way, darker on the other, so that the
    # waves read even where the flag is lit by its own glow
    clamp = g.node(unreal.MaterialExpressionClamp, min_default=-1.0, max_default=1.0)
    g.link(g.mul(slope, g.const(1.2)), clamp, "")
    fold = g.add(g.const(0.6), g.mul(clamp, g.const(0.4)))
    glow = g.scalar("EmissiveStrength", 0.25, "Flag")
    marks_default = eal.load_asset(SHARED + "/T_SF_FlagMarks_A") if eal.does_asset_exist(SHARED + "/T_SF_FlagMarks_A") else None
    cloth_default = eal.load_asset(SHARED + "/T_SF_FlagCloth_N") if eal.does_asset_exist(SHARED + "/T_SF_FlagCloth_N") else None
    if marks_default is None or cloth_default is None:
        g.output(normal, MP.MP_NORMAL)
        g.output(g.mul(color, albedo), MP.MP_BASE_COLOR)
        g.output(g.mul(g.mul(color, glow), fold), MP.MP_EMISSIVE_COLOR)
    else:
        # Lot 24, cycle 41: what a sewn flag has (make_lot24_flag_textures.py). The place on the cloth is taken without
        # the waves (U from the pole to the free edge, V from the foot to the top), mirrored on the face seen from the
        # other side so that the letter reads the right way round from both
        flat_offset = g.sub(g.node(unreal.MaterialExpressionWorldPosition, world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS),
                            g.node(unreal.MaterialExpressionObjectPositionWS))
        u_flat = g.saturate(g.add(g.div(g.dot(flat_offset, along), length), along_shift))
        v_flat = g.saturate(g.add(g.div(g.dot(flat_offset, up), g.scalar("Height", 105.0, "Flag")), g.const(0.5)))
        # the side of the cloth the camera is on, one for the whole flag (from its middle), never 0
        facing = g.single(unreal.MaterialExpressionSign, g.dot(g.sub(g.node(unreal.MaterialExpressionCameraPositionWS), g.node(unreal.MaterialExpressionObjectPositionWS)), across))
        side = g.add(facing, g.sub(g.const(1.0), g.single(unreal.MaterialExpressionAbs, facing)))
        u_tex = g.add(g.const(0.5), g.mul(g.sub(u_flat, g.const(0.5)), g.mul(side, g.scalar("FlipSign", 1.0, "Flag"))))
        uv = g.node(unreal.MaterialExpressionAppendVector)
        g.link(u_tex, uv, "A")
        g.link(g.sub(g.const(1.0), v_flat), uv, "B")
        marks = g.texture("LetterMap", marks_default, ST.SAMPLERTYPE_MASKS, uv, "Flag")
        cloth = g.texture("ClothNormal", cloth_default, ST.SAMPLERTYPE_NORMAL, uv, "Flag")
        mark = g.saturate(g.add(g.mask(marks, "r"), g.mask(marks, "g")))
        shade = g.mask(marks, "b")
        # light marks on the team colors, dark ones on the light gray of a neutral flag (the light letter did not show on it)
        light_cloth = g.saturate(g.mul(g.sub(g.dot(g.mask(color, "rgb"), g.const3(0.3, 0.59, 0.11)), g.const(0.35)), g.const(10.0)))
        mark_color = g.lerp(g.vector("MarkColor", L19.lc(0.8, 0.79, 0.74), "Flag"), g.vector("MarkDark", L19.lc(0.035, 0.035, 0.033), "Flag"), light_cloth)
        g.output(g.mul(g.lerp(g.mul(color, albedo), g.mul(mark_color, g.scalar("MarkAlbedo", 0.7, "Flag")), mark), shade), MP.MP_BASE_COLOR)
        g.output(g.mul(g.mul(g.mul(g.lerp(color, g.mul(mark_color, g.scalar("MarkGlow", 0.6, "Flag")), mark), glow), fold), shade), MP.MP_EMISSIVE_COLOR)
        # the creases of the texture bend the normal of the waves (U along the length, V down), and the normal faces the
        # side the camera is on: the engine does not turn a world space normal round on the back face of a two sided
        # material, and the back of the flag was lit as its front
        bend = g.sub(g.mul(g.mul(along, side), g.mask(cloth, "r")), g.mul(up, g.mask(cloth, "g")))
        bent = g.single(unreal.MaterialExpressionNormalize, g.add(normal, g.mul(bend, g.scalar("ClothNormal", 1.0, "Flag"))))
        g.output(g.mul(bent, side), MP.MP_NORMAL)
        # a canvas shines little: the default specular turned the blue of a flag in the sun to lavender (C41_flag_r4)
        g.output(g.scalar("Specular", 0.25, "Flag"), MP.MP_SPECULAR)
    g.output(g.const(0.75), MP.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("flag material: %s, %d expressions" % (mat.get_name(), mel.get_num_material_expressions(mat)))


def import_waves():
    path = D.DOCK + "/Textures/T_Dock_WaterWaves"
    source = os.path.join(RAIN_SRC, "T_Dock_WaterWaves.png")
    if not os.path.exists(source):
        log("ERROR missing file %s" % source)
        return None
    L19.import_task(source, D.DOCK + "/Textures", "T_Dock_WaterWaves")
    texture = eal.load_asset(path)
    if texture:
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        eal.save_loaded_asset(texture, False)
    return texture


def stage_foliage():
    mat, created = L19.load_or_create(SHARED, "M_SF_FoliageWind", unreal.Material, unreal.MaterialFactoryNew())
    for _ in range(8):
        if mel.get_num_material_expressions(mat) == 0:
            break
        mel.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)
    g = L19.Graph(mat)
    world = g.node(unreal.MaterialExpressionWorldPosition)
    uv = g.div(g.mask(world, "rg"), g.scalar("TileSize", 40.0, "Foliage"))
    detail = g.texture("DetailMap", L19.surface_textures("WH:Concrete", {})["D"], ST.SAMPLERTYPE_COLOR, uv, "Foliage")
    lum = g.div(g.dot(g.mask(detail, "rgb"), g.const3(0.3, 0.59, 0.11)), g.scalar("MeanLuminance", 0.105, "Foliage"))
    shade = g.lerp(g.const(1.0), lum, g.scalar("DetailStrength", 0.5, "Foliage"))
    g.output(g.mul(g.vector("Tint", L19.lc(0.34, 0.27, 0.13), "Foliage"), shade), MP.MP_BASE_COLOR)
    g.output(g.scalar("Roughness", 0.9, "Foliage"), MP.MP_ROUGHNESS)
    g.output(g.const(0.0), MP.MP_METALLIC)
    # the wind: its direction on the ground and its strength (0 to 1)
    wind = g.node(unreal.MaterialExpressionCollectionParameter, collection=eal.load_asset(SHARED + "/MPC_SF_Wind"), parameter_name="Wind")
    flat = g.mask(wind, "rg")
    down = g.div(flat, g.single(unreal.MaterialExpressionSquareRoot, g.add(g.dot(flat, flat), g.const(1.0))))
    strength = g.mask(wind, "a")
    # height of the point over the foot of the plant, as a share of its height: the foot stays, the tips move
    rise = g.sub(g.mask(world, "b"), g.mask(g.node(unreal.MaterialExpressionObjectPositionWS), "b"))
    height = g.saturate(g.div(rise, g.add(g.mask(g.node(unreal.MaterialExpressionObjectBounds), "b"), g.const(1.0))))
    bend = g.mul(height, height)
    # a lean with the wind, gusts that run downwind across the field (their phase falls along the wind), and a quick
    # tremble of the blades
    pos = g.mask(world, "rg")
    gust_turns = g.sub(g.mul(g.node(unreal.MaterialExpressionTime), g.const(0.55)), g.div(g.dot(pos, down), g.const(900.0)))
    gust = g.single(unreal.MaterialExpressionSine, gust_turns, period=1.0)
    tremble_turns = g.add(g.mul(g.node(unreal.MaterialExpressionTime), g.const(2.6)), g.mul(g.mask(world, "r"), g.const(0.013)))
    tremble = g.single(unreal.MaterialExpressionSine, tremble_turns, period=1.0)
    amount = g.add(g.add(g.mul(strength, g.const(0.55)), g.mul(g.mul(strength, g.const(0.45)), gust)), g.mul(tremble, g.const(0.12)))
    offset = g.mul(g.mul(bend, g.scalar("Sway", 8.0, "Foliage")), amount)
    along = g.node(unreal.MaterialExpressionAppendVector)
    g.link(down, along, "A")
    g.link(g.const(0.0), along, "B")
    g.output(g.mul(along, offset), MP.MP_WORLD_POSITION_OFFSET)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("foliage material: %s, %d expressions" % (mat.get_name(), mel.get_num_material_expressions(mat)))
    instances = {}
    for name, texture_key, tile, values, tint in (("MI_SF_DryGrassWind", "WH:Concrete", 40.0, {"DetailStrength": 0.5, "Sway": 14.0, "MeanLuminance": 0.105}, (0.34, 0.27, 0.13)),
                                                  ("MI_SF_DeadWoodWind", "Q:WoodPlank_1", 60.0, {"DetailStrength": 1.0, "Sway": 6.0, "MeanLuminance": 0.1}, (0.6, 0.56, 0.52))):
        tex = L19.surface_textures(texture_key, {})
        values = dict(values, TileSize=tile)
        mi = L19.make_instance(SHARED, name, mat, {"DetailMap": tex["D"]}, values, {"Tint": tint})
        instances[name] = mi if mi else eal.load_asset(SHARED + "/" + name)
    eal.save_directory(SHARED, only_if_is_dirty=True, recursive=True)
    # the slots of the plants of the quarry
    for mesh_name in ("SM_R4_DryGrass_A", "SM_R4_DryGrass_B", "SM_R4_DryGrass_C", "SM_R4_DeadBush"):
        path = L19.KIT_ROOT + "/Meshes/" + mesh_name
        mesh = eal.load_asset(path)
        if not mesh:
            log("ERROR foliage: no mesh %s" % path)
            continue
        slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
        laid = []
        for index, slot in enumerate(slots):
            mi = instances["MI_SF_DeadWoodWind"] if "Wood" in slot else instances["MI_SF_DryGrassWind"]
            mesh.set_material(index, mi)
            laid.append("%s=%s" % (slot, mi.get_name()))
        eal.save_loaded_asset(mesh, False)
        log("foliage: %s %s" % (mesh_name, laid))


def stage_crane():
    """Lot 23: the gantry crane of Dockside with its walkways, bracing, bands, handrails and house details
    (blender_lot22_dock.py, written to D:/StrikeForce_Storage/Work/Lot23/dock/fbx), imported again over SM_Dock_Crane"""
    name = "SM_Dock_Crane"
    fbx = os.path.join(RAIN_SRC, "fbx", name + ".fbx")
    if not os.path.exists(fbx):
        log("ERROR crane: missing %s" % fbx)
        return
    folder = D.DOCK + "/Meshes"
    L19.sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    L19.import_task(fbx, folder, name, L19.fbx_options(True, 100.0))
    mesh = eal.load_asset(folder + "/" + name)
    slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
    mis = [eal.load_asset(D.KIT_MAT + "/MI_R4_" + slot) for slot in slots]
    missing = [slot for slot, m in zip(slots, mis) if m is None]
    if missing:
        log("ERROR crane: no material for the slots %s" % missing)
        return
    for index, m in enumerate(mis):
        mesh.set_material(index, m)
    summary = L19.setup_mesh(mesh, "simple", mis[0], keep_custom=True)
    eal.save_loaded_asset(mesh, only_if_is_dirty=False)
    log("crane: %s, %d triangles, slots %s, %s" % (name, mesh.get_num_triangles(0), slots, summary))


def stage_sheet():
    """Lot 23: the corrugated sheet of the garages (blender_lot23_kit.py, D:/StrikeForce_Storage/Work/Lot23/kit), in the
    cladding material of the Warehouse surfaces, without collision"""
    name = "SM_R4_CorrugatedSheet"
    fbx = os.path.join(os.environ.get("SF_KIT_SRC", "D:/StrikeForce_Storage/Work/Lot23/kit"), name + ".fbx")
    if not os.path.exists(fbx):
        log("ERROR sheet: missing %s" % fbx)
        return
    folder = L19.KIT_ROOT + "/Meshes"
    L19.sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    L19.import_task(fbx, folder, name, L19.fbx_options(True, 100.0))
    mesh = eal.load_asset(folder + "/" + name)
    # this piece was first imported by Interchange, which keeps its own import settings on the asset, and the import
    # options are not applied to it any more: its size is checked (100 x 300 cm) and its vertices scaled when it is off
    size = mesh.get_bounding_box().max - mesh.get_bounding_box().min if mesh else None
    if size is not None and not (95.0 < size.x < 105.0):
        factor = 100.0 / size.x
        dm = unreal.DynamicMesh()
        unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(mesh, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        unreal.GeometryScript_MeshTransforms.scale_mesh(dm, unreal.Vector(factor, factor, factor), unreal.Vector(0.0, 0.0, 0.0), True)
        copy_options = unreal.GeometryScriptCopyMeshToAssetOptions()
        copy_options.set_editor_property("enable_recompute_normals", False)
        copy_options.set_editor_property("enable_recompute_tangents", True)
        unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, mesh, copy_options, unreal.GeometryScriptMeshWriteLOD())
        mesh = eal.load_asset(folder + "/" + name)
        size = mesh.get_bounding_box().max - mesh.get_bounding_box().min
        log("sheet: vertices scaled by %.1f" % factor)
    if size is None or not (95.0 < size.x < 105.0 and 290.0 < size.z < 310.0):
        log("ERROR sheet: size %s, expected 100 x 2 x 300 cm" % size)
        return
    cladding = eal.load_asset("/Game/Environment/Warehouse/MaterialInstances/Surfaces/MI_WH_Metal_Cladding")
    if mesh is None or cladding is None:
        log("ERROR sheet: mesh %s, material %s" % (mesh, cladding))
        return
    mesh.set_material(0, cladding)
    summary = L19.setup_mesh(mesh, "none", cladding, keep_custom=False)
    nanite = L19.sme.get_nanite_settings(mesh)
    nanite.set_editor_property("enabled", False)
    L19.sme.set_nanite_settings(mesh, nanite, True)
    eal.save_loaded_asset(mesh, only_if_is_dirty=False)
    box = mesh.get_bounding_box()
    log("sheet: %s, %d triangles, bounds %s to %s, %s" % (name, mesh.get_num_triangles(0), [round(v) for v in (box.min.x, box.min.y, box.min.z)],
                                                   [round(v) for v in (box.max.x, box.max.y, box.max.z)], summary))


# Lot 23: the plasters of the rooms (the R4 builder gives one to each building), linear colors. The plaster of Lot 22
# (0.19, 0.185, 0.17) stays for one building in four; the others are paler, a cream, a pale green and a cool gray, on
# which the grime at the foot of the walls reads
PLASTER_TINTS = {"Warm": (0.33, 0.28, 0.20), "Green": (0.22, 0.27, 0.20), "Gray": (0.27, 0.265, 0.25)}
PLASTER_DIRT = (1.1, 40.0)


def stage_plaster():
    base_path = L19.KIT_ROOT + "/Materials/MI_R4_Wall_Interior"
    base = eal.load_asset(base_path)
    if not base:
        log("ERROR plaster: no %s" % base_path)
        return
    parent = base.get_editor_property("parent")
    vectors = {}
    for p in base.get_editor_property("vector_parameter_values"):
        info = p.get_editor_property("parameter_info")
        vectors[str(info.get_editor_property("name"))] = p.get_editor_property("parameter_value")
    scalars = {}
    for p in base.get_editor_property("scalar_parameter_values"):
        info = p.get_editor_property("parameter_info")
        scalars[str(info.get_editor_property("name"))] = p.get_editor_property("parameter_value")
    log("plaster: %s on %s, vectors %s, scalars %s" % (base.get_name(), parent.get_name() if parent else None, {k: (round(v.r, 3), round(v.g, 3), round(v.b, 3)) for k, v in vectors.items()},
                                                    {k: round(v, 3) for k, v in scalars.items()}))
    key = next((k for k in ("PaintColor", "Tint", "BaseColor", "Color") if k in vectors), None)
    if not key:
        log("ERROR plaster: no color parameter among %s" % list(vectors))
        return
    for name, (r, g, b) in PLASTER_TINTS.items():
        path = base_path + "_" + name
        if not eal.does_asset_exist(path):
            eal.duplicate_asset(base_path, path)
        mi = eal.load_asset(path)
        mel.set_material_instance_vector_parameter_value(mi, key, unreal.LinearColor(r, g, b, vectors[key].a))
        # the dust at the foot of the walls, stronger and a little lower than on the dark plaster it came from: on these
        # pale plasters it is what makes a lived in room
        for name_, value in (("DirtStrength", PLASTER_DIRT[0]), ("DirtHeight", PLASTER_DIRT[1])):
            mel.set_material_instance_scalar_parameter_value(mi, name_, value)
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi, False)
        pivot = mel.get_material_instance_static_switch_parameter_value(mi, "HeightFromPivot")
        log("plaster: %s, %s (%.2f, %.2f, %.2f), dirt %.2f over %.0f cm, height from pivot %s" % (mi.get_name(), key, r, g, b, PLASTER_DIRT[0], PLASTER_DIRT[1], pivot))


SKY_WORK = os.environ.get("SF_SKY_WORK", "D:/StrikeForce_Storage/Work/Lot23/sky")


def stage_skyexport():
    """Lot 23: the panorama of the sky of R4 (T_SF_Sky_Veiled, an HDR cube without mips) written to an HDR file of
    longitude and latitude, for make_lot23_cloud_texture.py"""
    cube = eal.load_asset("/Game/Environment/Sky/T_SF_Sky_Veiled")
    if not cube:
        log("ERROR skyexport: no T_SF_Sky_Veiled")
        return
    os.makedirs(SKY_WORK, exist_ok=True)
    task = unreal.AssetExportTask()
    task.object = cube
    task.filename = SKY_WORK + "/T_SF_Sky_Veiled.hdr"
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    log("skyexport: %s %s" % (unreal.Exporter.run_asset_export_task(task), task.filename))


def stage_clouds():
    """Lot 23: the layer of clouds of a night sky (the R4 builder, build_cloud_layer). Additive, unlit, two sided, no fog on
    it, not a sky material, so that it lights nothing and the capture of the sky light does not see it.
    Its clouds are T_SF_Clouds_Night, a gray image of the upper half of the sky made by make_lot23_cloud_texture.py from
    the panorama of R4 (stage skyexport): the local contrast of the panorama, since the panorama itself, a day sky in
    HDR, only shows the large glow of its sun under a threshold, and has no mips to blur it in the material. Read with
    the direction of the view turned by the yaw of the sky: longitude in U, height in V (0 at the zenith, 1 at the
    horizon). No mips: no seam where the longitude wraps around"""
    sky_dir = "/Game/Environment/Sky"
    source = SKY_WORK + "/T_SF_Clouds_Night.png"
    if not os.path.exists(source):
        log("ERROR clouds: missing %s (make_lot23_cloud_texture.py)" % source)
        return
    L19.import_task(source, sky_dir, "T_SF_Clouds_Night")
    tex = eal.load_asset(sky_dir + "/T_SF_Clouds_Night")
    if not tex:
        log("ERROR clouds: T_SF_Clouds_Night not imported")
        return
    for prop, value in (("srgb", False), ("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE),
                        ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS), ("never_stream", True),
                        ("address_x", unreal.TextureAddress.TA_WRAP), ("address_y", unreal.TextureAddress.TA_CLAMP)):
        tex.set_editor_property(prop, value)
    eal.save_loaded_asset(tex, False)
    mat, created = L19.load_or_create(sky_dir, "M_SF_CloudLayer", unreal.Material, unreal.MaterialFactoryNew())
    for _ in range(8):
        if mel.get_num_material_expressions(mat) == 0:
            break
        mel.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("two_sided", True)
    for prop, value in (("use_translucency_vertex_fog", False), ("compute_fog_per_pixel", False), ("is_sky", False)):
        try:
            mat.set_editor_property(prop, value)
        except Exception as error:
            log("clouds: %s not set (%s)" % (prop, error))
    g = L19.Graph(mat)

    def append(a, b):
        node = g.node(unreal.MaterialExpressionAppendVector)
        g.link(a, node, "A")
        g.link(b, node, "B")
        return node

    view = g.mul(g.node(unreal.MaterialExpressionCameraVectorWS), g.const(-1.0))
    x, y, z = g.mask(view, "r"), g.mask(view, "g"), g.mask(view, "b")
    cos_yaw, sin_yaw = g.scalar("SkyYawCos", 1.0), g.scalar("SkyYawSin", 0.0)
    tx = g.sub(g.mul(x, cos_yaw), g.mul(y, sin_yaw))
    ty = g.add(g.mul(x, sin_yaw), g.mul(y, cos_yaw))
    angle = g.node(unreal.MaterialExpressionArctangent2)
    g.link(ty, angle, "Y")
    g.link(tx, angle, "X")
    u = g.add(g.mul(angle, g.const(0.5 / math.pi)), g.const(0.5))
    rise = g.node(unreal.MaterialExpressionArcsine)
    g.link(g.saturate(z), rise)
    v = g.sub(g.const(1.0), g.mul(rise, g.const(2.0 / math.pi)))
    sample = g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="Clouds", texture=tex,
                    sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    g.link(append(u, v), sample, "UVs")
    # a flash of lightning lights the clouds from inside (Flash, 0 to 1, pushed by AShooterWeather with the strokes of the
    # flash): the clouds FlashGain times brighter, the gaps between them FlashSky of a full cloud
    clouds = g.mask(sample, "r")
    flash = g.scalar("Flash", 0.0)
    lit = g.add(g.mul(clouds, g.add(g.const(1.0), g.mul(flash, g.scalar("FlashGain", 5.0)))), g.mul(flash, g.scalar("FlashSky", 0.25)))
    color = g.mul(g.mul(g.vector("CloudColor", L19.lc(0.55, 0.65, 0.9)), g.scalar("CloudIntensity", 0.03)), lit)
    # the glow of the town over the horizon (sodium light under the low clouds): strongest toward the town (CityDirX,
    # CityDirY in the world), a quarter of it elsewhere, fading over the first degrees of height (GlowWidth in the height
    # of the direction of the view), and into the haze down to 1.7 degrees under the horizon (cut at the horizon it drew
    # a straight line over the overviews); the low clouds catch more of it
    toward = g.dot(append(x, y), append(g.scalar("CityDirX", 1.0), g.scalar("CityDirY", 0.0)))
    side = g.saturate(g.add(g.mul(toward, g.const(0.5)), g.const(0.5)))
    around = g.add(g.const(0.25), g.mul(g.mul(g.mul(side, side), side), g.const(0.75)))
    height = g.op(unreal.MaterialExpressionMax, z, g.const(0.0))
    fade = g.node(unreal.MaterialExpressionExponential)
    g.link(g.mul(g.div(height, g.scalar("GlowWidth", 0.06)), g.const(-1.0)), fade)
    above = g.saturate(g.mul(g.add(z, g.const(0.03)), g.const(33.0)))
    glow = g.mul(g.mul(g.mul(around, fade), above), g.add(g.const(1.0), g.mul(clouds, g.scalar("GlowClouds", 2.0))))
    color = g.add(color, g.mul(g.mul(g.vector("GlowColor", L19.lc(1.0, 0.55, 0.25)), g.scalar("GlowIntensity", 0.0)), glow))
    g.output(color, MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    mi, _ = L19.load_or_create(sky_dir, "MI_SF_CloudLayer_Night", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, mat)
    # the overrides of the first tries (threshold, contrast, horizon) go
    mel.clear_all_material_instance_parameters(mi)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
    log("clouds: %s, %d expressions, instance %s, texture %s (%s, mips %s), blend %s, vertex fog %s" % (
        mat.get_name(), mel.get_num_material_expressions(mat), mi.get_name(), tex.get_name(), tex.get_editor_property("compression_settings"),
        tex.get_editor_property("mip_gen_settings"), mat.get_editor_property("blend_mode"), mat.get_editor_property("use_translucency_vertex_fog")))


def stage_water():
    mat = D.build_water(import_waves())
    log("water: %s rebuilt, %d expressions" % (mat.get_name(), mel.get_num_material_expressions(mat)))


def main():
    # the legacy FBX importer, as every setup script of the project: Interchange applies the unit scale of the Blender
    # files on top of the x100 of the import options (a piece of 1 m came in 100 m long)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    try:
        if "wind" in STAGES:
            stage_wind()
        if "rain" in STAGES:
            stage_rain()
        if "resident" in STAGES:
            stage_resident()
        if "splash" in STAGES:
            stage_splash()
        if "flag" in STAGES:
            stage_flag_mesh()
            stage_flag_material()
        if "flagtex" in STAGES:
            stage_flag_textures()
        if "flagmat" in STAGES:
            stage_flag_material()
        if "water" in STAGES:
            stage_water()
        if "foliage" in STAGES:
            stage_foliage()
        if "crane" in STAGES:
            stage_crane()
        if "skyexport" in STAGES:
            stage_skyexport()
        if "clouds" in STAGES:
            stage_clouds()
        if "plaster" in STAGES:
            stage_plaster()
        if "sheet" in STAGES:
            stage_sheet()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        with open(REPORT, "a", encoding="utf-8") as report:
            report.write("\n".join(lines) + "\n")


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
