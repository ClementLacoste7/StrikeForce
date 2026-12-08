# Strike Force - Lot 20: assets of the gun feel pass. Run in the full editor (Tools/Automation/run_editor.ps1).
#
#   Sounds      SW_SF_Tail_Outdoor_1..3 and SW_SF_Tail_Indoor_1..3 (Tools/Audio/synth_lot20_gunfeel.py) under
#               /Game/Audio/Weapons/Waves, the cues SCUE_Tail_Outdoor and SCUE_Tail_Indoor, their concurrency CON_SF_Tails;
#               SW_SF_UI_Hit and SW_SF_UI_Kill under /Game/Audio/UI/Waves
#   Materials   M_SF_ImpactDust (dust puff lit by the scene), M_SF_ImpactSpray (jet along the normal: dust or sparks),
#               M_SF_MuzzleFlash (rebuilt: irregular star), M_SF_MuzzleFlashSide (tongue of flame), M_SF_Tracer (rebuilt:
#               bright head, fading tail), M_SF_BulletCrater (hole in a crater), parent of the four MI_SF_BulletHole instances
#   Physics     PM_SF_Dirt (surface 4) and PM_SF_Soft (surface 5), given to the ground, the sandbags, the rubber and
#               plastic props; rock and a few props left without a physical material get one
#   Weapons     per weapon: punch of the view, size of the flash and of its light, weight of the sway; tracers of the bullets
#
# Environment: SF_LOT20_AUDIO (folder of the WAV files), SF_REPORT (report file), SF_STAGES (sounds,materials,physics,weapons)
import os
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["SF_IMPORT_LIBRARY"] = "1"
import setup_weapon_feel_assets as feel
from setup_weapon_feel_assets import Graph, lc, load_or_create, make_mi, weapon_cdo, set_feel

AUDIO_SRC = os.environ.get("SF_LOT20_AUDIO", "D:/StrikeForce_Storage/Work/Lot20/audio")
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "Lot20", "gunfeel_setup.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "sounds,materials,physics,weapons").split(",") if s]

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MAT_DIR = "/Game/Weapons/Shared/Materials"
PHYS_DIR = "/Game/Weapons/Shared/Physics"
WEAPONS = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
PROJECTILES = "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/"
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[GunFeel] " + str(text))


# =====================================================================================================================
# Sounds
# =====================================================================================================================

def import_wave(name, folder, sound_class):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(AUDIO_SRC, name + ".wav")
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    wave = eal.load_asset(folder + "/" + name)
    if wave:
        wave.set_editor_property("sound_class_object", unreal.load_asset(sound_class))
        eal.save_loaded_asset(wave, False)
    else:
        log("WARNING sound not imported: " + name)
    return wave


def build_sounds():
    for name in ("SW_SF_UI_Hit", "SW_SF_UI_Kill"):
        wave = import_wave(name, "/Game/Audio/UI/Waves", "/Game/Audio/Mixes/SC_SF_UI")
        log("sound %s: %s" % (name, "%.2f s" % wave.get_editor_property("duration") if wave else "MISSING"))

    # at most six tails at once in a fight, the quietest one gives way
    concurrency, _ = load_or_create("/Game/Audio/Attenuation", "CON_SF_Tails", unreal.SoundConcurrency, unreal.SoundConcurrencyFactory())
    settings = concurrency.get_editor_property("concurrency")
    settings.set_editor_property("max_count", 6)
    settings.set_editor_property("limit_to_owner", False)
    settings.set_editor_property("resolution_rule", unreal.MaxConcurrentResolutionRule.STOP_QUIETEST)
    concurrency.set_editor_property("concurrency", settings)
    eal.save_loaded_asset(concurrency, False)

    for place in ("Outdoor", "Indoor"):
        waves = [import_wave("SW_SF_Tail_%s_%d" % (place, k), "/Game/Audio/Weapons/Waves", "/Game/Audio/Mixes/SC_SF_Weapons") for k in (1, 2, 3)]
        waves = [w for w in waves if w]
        cue, _ = load_or_create("/Game/Audio/Weapons", "SCUE_Tail_" + place, unreal.SoundCue, unreal.SoundCueFactoryNew())
        layer = unreal.StrikeForceCueLayer()
        layer.set_editor_property("waves", waves)
        layer.set_editor_property("volume", 1.0)
        ok = unreal.StrikeForceAudioEditorLibrary.build_sound_cue(cue, [layer], 0.9, 1.0, 0.96, 1.04, False, 0.0, 0.0)
        cue.set_editor_property("sound_class_object", unreal.load_asset("/Game/Audio/Mixes/SC_SF_Weapons"))
        cue.set_editor_property("attenuation_settings", unreal.load_asset("/Game/Audio/Attenuation/ATT_SF_Gunshot"))
        cue.set_editor_property("concurrency_set", [concurrency])
        eal.save_loaded_asset(cue, False)
        log("cue SCUE_Tail_%s: %d waves, built %s" % (place, len(waves), ok))


# =====================================================================================================================
# Materials
# =====================================================================================================================

def sat(g, a):
    return g.single(unreal.MaterialExpressionSaturate, a)


def inv(g, a):
    return g.single(unreal.MaterialExpressionOneMinus, a)


def absn(g, a):
    return g.single(unreal.MaterialExpressionAbs, a)


def div(g, a, b):
    return g.op(unreal.MaterialExpressionDivide, a, b)


def sine(g, a):
    """sin(2 pi a): the Sine node has a period of 1"""
    return g.single(unreal.MaterialExpressionSine, a)


def lerp(g, a, b, alpha):
    node = g.node(unreal.MaterialExpressionLinearInterpolate)
    g.link(a, node, "A")
    g.link(b, node, "B")
    g.link(alpha, node, "Alpha")
    return node


def fresh_material(name, folder=MAT_DIR):
    """The material, emptied when it already exists: its graph is rebuilt on every run"""
    mat, created = load_or_create(folder, name, unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        mel.delete_all_material_expressions(mat)
    return mat


def finish_material(mat):
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material %s built" % mat.get_name())
    return mat


def depth_faded(g, opacity, distance=14.0):
    """Opacity fading out where the quad comes close to the surface behind it: no straight cut where a cloud enters a wall"""
    fade = g.node(unreal.MaterialExpressionDepthFade, fade_distance_default=distance)
    for pin in ("Opacity", "InOpacity", ""):
        if mel.connect_material_expressions(opacity, "", fade, pin):
            return fade
    log("WARNING depth fade not connected: the clouds keep a hard edge against the walls")
    return opacity


def age_of(g, spawn, duration):
    return sat(g, div(g, g.sub(g.node(unreal.MaterialExpressionTime), spawn), duration))


def build_impact_dust():
    """Camera facing puff of dust, lit by the scene: grey in the shade, pale in the sun, lit by a muzzle flash.
    Custom primitive data (AShooterImpactFX::StartPuff): 0 spawn time, 1 duration, 2 growth, 3..6 color and opacity"""
    mat = fresh_material("M_SF_ImpactDust")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    mat.set_editor_property("two_sided", True)
    g = Graph(mat)
    spawn = g.scalar("SpawnTime", 0.0, 0)
    duration = g.scalar("Duration", 0.4, 1)
    growth = g.scalar("Growth", 1.5, 2)
    color = g.vector("Color", lc(0.5, 0.48, 0.44, 0.6), 3)
    age = age_of(g, spawn, duration)
    _, radius, angle = g.centered_uv()
    # irregular outline, different for each puff (the spawn time is the seed): three and five soft lobes
    # (between 1.0 and 1.5 times the radius: the cloud always ends inside the quad)
    outline = g.add_c(g.add(g.mul_c(g.wave(angle, 3.0, g.mul_c(spawn, 2.1)), 0.16), g.mul_c(g.wave(angle, 5.0, g.mul_c(spawn, -3.7)), 0.09)), 1.25)
    reach = g.mul(radius, outline)
    # dense in its core, thinning smoothly to the edge
    soft = g.pow_c(sat(g, g.mul_c(inv(g, reach), 1.3)), 1.7)
    # dense for most of its life, gone quickly at the end
    fade = inv(g, g.pow_c(age, 1.6))
    opacity = sat(g, g.mul(g.mul(soft, fade), color, "", "A"))
    g.output(color, unreal.MaterialProperty.MP_BASE_COLOR)
    g.output(g.mul(color, g.scalar("SelfLight", 0.1)), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    g.output(depth_faded(g, opacity), unreal.MaterialProperty.MP_OPACITY)
    g.output(g.const(0.0), unreal.MaterialProperty.MP_SPECULAR)
    g.output(g.const(1.0), unreal.MaterialProperty.MP_ROUGHNESS)
    # growth: fast at first, then slowing as the cloud hangs
    local = g.sub(g.node(unreal.MaterialExpressionWorldPosition), g.node(unreal.MaterialExpressionObjectPositionWS))
    g.output(g.mul(g.mul(local, g.pow_c(age, 0.55)), growth), unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    return finish_material(mat)


def build_impact_spray():
    """Jet thrown along the X axis of its quad (U of the engine plane runs along X, V along Y): a cone of dust that fills
    from the surface to its head, or thin bright rays flying with the head (sparks).
    Custom primitive data (AShooterImpactFX::StartSpray): 0 spawn time, 1 duration, 2 streaks, 3..6 color, 7 seed"""
    mat = fresh_material("M_SF_ImpactSpray")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    mat.set_editor_property("two_sided", True)
    g = Graph(mat)
    spawn = g.scalar("SpawnTime", 0.0, 0)
    duration = g.scalar("Duration", 0.35, 1)
    streaks = g.scalar("Streaks", 0.0, 2)
    color = g.vector("Color", lc(0.55, 0.53, 0.48, 0.7), 3)
    seed = g.scalar("Seed", 0.5, 7)
    age = age_of(g, spawn, duration)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    x = g.mask(uv, "r")
    across_axis = g.mul_c(g.sub_c(g.mask(uv, "g"), 0.5), 2.0)
    # the head of the jet leaves fast and slows down; the cone opens with the distance
    front = g.pow_c(age, 0.45)
    # the cone of the sparks opens wide; the plume of dust stays narrower
    v = div(g, across_axis, g.add_c(g.mul_c(x, 0.80), 0.10))
    wander = g.mul(g.mul_c(sine(g, g.add(g.mul_c(x, 1.4), g.mul_c(seed, 7.0))), 0.12), x)
    swell = g.add_c(g.mul_c(sine(g, g.add(g.mul_c(x, 2.3), g.mul_c(seed, 3.0))), 0.22), 1.0)
    v_dust = div(g, g.add(across_axis, wander), g.mul(g.add_c(g.mul_c(x, 0.36), 0.16), swell))
    inside_dust = sat(g, inv(g, absn(g, v_dust)))
    inside = sat(g, inv(g, absn(g, v)))
    # dust: fills the cone from the surface to the head, in lumps
    body = g.mul(sat(g, g.mul_c(g.sub(front, x), 3.5)), sat(g, g.add_c(g.mul_c(x, 14.0), 0.25)))
    lumps = g.add_c(g.mul_c(sine(g, g.add(g.add(g.mul_c(v_dust, 0.35), g.mul_c(x, 1.3)), g.mul_c(seed, 3.1))), 0.2), 0.8)
    thinning = inv(g, g.mul_c(x, 0.55))
    dust = g.mul(g.mul(g.mul(g.mul(g.pow_c(inside_dust, 1.4), body), lumps), thinning), inv(g, g.pow_c(age, 1.5)))
    # sparks: the cone is cut in cells across; each cell holds one spark, a dash with its own speed, length and
    # brightness (two random numbers from the index of the cell and the seed), and one cell in four holds none
    cell = g.add(g.mul_c(v, 4.5), g.mul_c(seed, 5.0))
    index = g.single(unreal.MaterialExpressionFloor, cell)
    offset = absn(g, g.sub_c(g.single(unreal.MaterialExpressionFrac, cell), 0.5))
    line = g.pow_c(sat(g, inv(g, g.mul_c(offset, 5.0))), 2.0)

    def random(shift):
        return g.single(unreal.MaterialExpressionFrac, g.mul_c(sine(g, g.add(g.mul_c(g.add_c(index, shift), 0.137), g.mul_c(seed, 0.71))), 4375.85))

    r1 = random(0.0)
    r2 = random(17.3)
    head = g.mul(front, g.add_c(g.mul_c(r1, 0.6), 0.4))
    length = g.add_c(g.mul_c(r2, 0.2), 0.1)
    dash = g.mul(sat(g, g.mul_c(g.sub(head, x), 30.0)), sat(g, g.mul_c(g.add(g.sub(x, head), length), 12.0)))
    present = sat(g, g.mul_c(g.sub_c(r1, 0.25), 50.0))
    sparks = g.mul(g.mul(g.mul(g.mul(g.mul(line, dash), present), g.add_c(g.mul_c(r2, 0.6), 0.4)), g.pow_c(inv(g, age), 0.6)), sat(g, g.mul_c(inside, 6.0)))
    shape = lerp(g, dust, sparks, streaks)
    g.output(g.mul(color, inv(g, streaks)), unreal.MaterialProperty.MP_BASE_COLOR)
    # sparks glow with their full color; dust has a little light of its own, like the puff
    g.output(g.mul(color, g.add(streaks, g.mul_c(inv(g, streaks), 0.1))), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    g.output(depth_faded(g, sat(g, g.mul(shape, color, "", "A")), 8.0), unreal.MaterialProperty.MP_OPACITY)
    g.output(g.const(0.0), unreal.MaterialProperty.MP_SPECULAR)
    g.output(g.const(1.0), unreal.MaterialProperty.MP_ROUGHNESS)
    return finish_material(mat)


def flash_material(name):
    mat = fresh_material(name)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    return mat


def flash_output(g, flame, core):
    color = g.vector("Color", lc(1.0, 0.5, 0.18))
    core_color = g.vector("CoreColor", lc(1.0, 0.88, 0.66))
    intensity = g.scalar("Intensity", 9.0)
    g.output(g.mul(g.add(g.mul(color, flame), g.mul(core_color, core)), intensity), unreal.MaterialProperty.MP_EMISSIVE_COLOR)


def build_muzzle_flash():
    """Front quad of the flash: an irregular star. Two sets of spikes (5 and 7) turn with the seed of the shot (custom
    primitive data 0), so no two flashes are the same; a small white core at the muzzle"""
    mat = flash_material("M_SF_MuzzleFlash")
    g = Graph(mat)
    seed = g.scalar("Seed", 0.37, 0)
    _, radius, angle = g.centered_uv()
    spikes_a = g.pow_c(absn(g, g.wave(angle, 2.5, g.mul_c(seed, 3.0))), 5.0)
    spikes_b = g.pow_c(absn(g, g.wave(angle, 3.5, g.mul_c(seed, 7.3))), 9.0)
    reach = g.add_c(g.add(g.mul_c(spikes_a, 0.45), g.mul_c(spikes_b, 0.25)), 0.30)
    flame = g.pow_c(sat(g, inv(g, div(g, radius, reach))), 2.2)
    core = g.mul_c(g.pow_c(sat(g, inv(g, g.mul_c(radius, 3.2))), 2.0), 1.6)
    flash_output(g, flame, core)
    return finish_material(mat)


def build_muzzle_flash_side():
    """Quads along the barrel: a tongue of flame, wide just after the muzzle (U = 0) and tapering to its tip (U = 1), its
    edge wavering with the seed of the shot"""
    mat = flash_material("M_SF_MuzzleFlashSide")
    g = Graph(mat)
    seed = g.scalar("Seed", 0.37, 0)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    u = g.mask(uv, "r")
    v = absn(g, g.mul_c(g.sub_c(g.mask(uv, "g"), 0.5), 2.0))
    profile = g.mul(g.pow_c(sat(g, g.mul_c(u, 6.0)), 0.6), g.pow_c(sat(g, inv(g, u)), 0.9))
    waver = g.mul(g.mul_c(sine(g, g.add(g.mul_c(u, 2.2), g.mul_c(seed, 4.0))), 0.14), profile)
    width = g.add_c(g.add(g.mul_c(profile, 0.75), waver), 0.10)
    flame = g.mul(g.pow_c(sat(g, inv(g, div(g, v, width))), 1.6), sat(g, inv(g, g.mul_c(u, 0.9))))
    core = g.mul_c(g.mul(g.pow_c(sat(g, inv(g, g.mul_c(v, 5.0))), 2.0), g.pow_c(sat(g, inv(g, g.mul_c(u, 1.8))), 2.0)), 1.5)
    flash_output(g, flame, core)
    return finish_material(mat)


def build_tracer():
    """Light streak of a bullet, on a cylinder whose +Z end is at the bullet: bright at the head, fading to the tail.
    No softening of its edges: seen from the shooter's eye the cylinder is nothing but edge"""
    mat = fresh_material("M_SF_Tracer", "/Game/Weapons/Shared/Projectile")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    g = Graph(mat)
    along = sat(g, g.add_c(g.mul_c(g.mask(g.node(unreal.MaterialExpressionLocalPosition), "b"), 0.01), 0.5))
    color = g.vector("Color", lc(1.0, 0.7, 0.36))
    intensity = g.scalar("Intensity", 7.0)
    g.output(g.mul(g.mul(color, intensity), g.pow_c(along, 1.6)), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    finish_material(mat)
    mi = unreal.load_asset("/Game/Weapons/Shared/Projectile/MI_SF_Tracer")
    if mi:
        mel.set_material_instance_scalar_parameter_value(mi, "Intensity", 7.0)
        mel.set_material_instance_vector_parameter_value(mi, "Color", lc(1.0, 0.7, 0.36))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi, False)


def build_bullet_hole():
    """Bullet hole decal: a dark hole with a ragged edge in the middle of a crater of bare material. M_SF_BulletHole drew a
    thin ring around the hole, which read as a bubble. Same parameters, so the instances only change parent: Rim Radius is
    now the radius of the crater and Rim Sharpness the hardness of its edge.
    A new material (M_SF_BulletCrater) and not a rebuilt one: the instances are loaded by the projectile class when the
    editor starts, their parent with them, and the nodes of a material loaded that early cannot be deleted by a script.
    For the same reason its graph is only built when it is created: to rebuild it, close the editor, delete
    Content/Weapons/Shared/Materials/M_SF_BulletCrater.uasset and run this script (the instances find their parent again)"""
    mat, created = load_or_create(MAT_DIR, "M_SF_BulletCrater", unreal.Material, unreal.MaterialFactoryNew())
    if created:
        build_bullet_crater_graph(mat)
    # hole, crater, hardness of the crater edge, opacity of the crater, colors of the hole and of the bare material
    for name, hole_radius, rim_radius, sharpness, rim_opacity, roughness, metallic, hole_color, rim_color in (
            ("Concrete", 0.16, 0.62, 5.0, 0.85, 0.9, 0.0, lc(0.012, 0.012, 0.012), lc(0.56, 0.54, 0.5)),
            ("Metal", 0.24, 0.46, 9.0, 0.9, 0.3, 1.0, lc(0.02, 0.02, 0.022), lc(0.62, 0.62, 0.64)),
            ("Wood", 0.17, 0.58, 5.0, 0.85, 0.85, 0.0, lc(0.02, 0.012, 0.006), lc(0.5, 0.36, 0.2)),
            ("Dirt", 0.26, 0.66, 3.0, 0.6, 0.95, 0.0, lc(0.03, 0.022, 0.014), lc(0.16, 0.12, 0.08))):
        mi = make_mi("MI_SF_BulletHole_" + name, mat, {"HoleColor": hole_color, "RimColor": rim_color},
                     {"HoleRadius": hole_radius, "RimRadius": rim_radius, "RimSharpness": sharpness, "RimOpacity": rim_opacity, "Roughness": roughness, "Metallic": metallic})
        eal.save_loaded_asset(mi, False)
    log("bullet hole instances set on M_SF_BulletCrater (%s): Concrete, Metal, Wood, Dirt" % ("created" if created else "kept"))


def build_bullet_crater_graph(mat):
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    g = Graph(mat)
    _, radius, angle = g.centered_uv()
    # ragged outlines: the crater chips in bites of four sizes that never line up (a single wave drew a regular star)
    crater_edge = g.add_c(g.add(g.add(g.add(g.mul_c(g.wave(angle, 3.0, g.const(0.13)), 0.16), g.mul_c(g.wave(angle, 5.0, g.const(0.41)), 0.12)),
                                      g.mul_c(g.wave(angle, 8.0, g.const(0.77)), 0.09)), g.mul_c(g.wave(angle, 13.0, g.const(0.29)), 0.06)), 1.0)
    hole_edge = g.add_c(g.add(g.mul_c(g.wave(angle, 5.0), 0.1), g.mul_c(g.wave(angle, 11.0), 0.06)), 1.0)
    hole_radius = g.scalar("HoleRadius", 0.18)
    hole = sat(g, g.mul_c(g.sub(hole_radius, g.mul(radius, hole_edge)), 25.0))
    rim_radius = g.scalar("RimRadius", 0.6)
    crater = sat(g, g.mul(g.sub(rim_radius, g.mul(radius, crater_edge)), g.scalar("RimSharpness", 5.0)))
    border = sat(g, g.mul_c(inv(g, radius), 4.0))
    opacity = g.mul(g.op(unreal.MaterialExpressionMax, hole, g.mul(crater, g.scalar("RimOpacity", 0.8))), border)
    # the crater is darker toward the hole, where it is deeper
    depth = g.add_c(g.mul_c(sat(g, div(g, radius, rim_radius)), 0.35), 0.65)
    g.output(lerp(g, g.mul(g.vector("RimColor", lc(0.5, 0.48, 0.44)), depth), g.vector("HoleColor", lc(0.015, 0.015, 0.015)), hole), unreal.MaterialProperty.MP_BASE_COLOR)
    g.output(opacity, unreal.MaterialProperty.MP_OPACITY)
    g.output(g.scalar("Roughness", 0.85), unreal.MaterialProperty.MP_ROUGHNESS)
    g.output(g.scalar("Metallic", 0.0), unreal.MaterialProperty.MP_METALLIC)
    finish_material(mat)


def build_materials():
    build_impact_dust()
    build_impact_spray()
    build_muzzle_flash()
    build_muzzle_flash_side()
    build_tracer()
    build_bullet_hole()


# =====================================================================================================================
# Physical materials
# =====================================================================================================================

SURFACE_OF = {
    # the ground of the quarry, the sandbags and the bastions (sand behind the cloth), the dirt fills
    "Dirt": ["MI_Base", "M_Master_Base", "MI_R4_Canvas_Sand", "MI_R4_Geotextile", "MI_R4_Ground_MudGravel", "MI_R4_Ground_PackedDirt", "MI_R4_Ground_Sand"],
    # rubber, plastic, tarpaulin, netting, cardboard
    "Soft": ["MI_R4_Rubber_Black", "MI_R4_Plastic_Black", "MI_R4_CamoNet", "MI_MS_Tyre", "MI_MS_HoseCoil", "MI_MS_SteeringWheel", "MI_MS_PlasticBinGreen",
             "MI_MS_PlasticDrumBlue", "MI_MS_TarpPallet", "MI_WH_Drum_PlasticA", "MI_WH_Drum_PlasticB", "MI_WH_PlasticCrate_A", "MI_WH_PlasticCrate_B",
             "MI_WH_PlasticCrate_C", "MI_WH_PlasticCrate_Bulk", "MI_WH_Canister_Plastic", "MI_WH_TarpSheet", "MI_WH_CardboardFlat_A", "MI_WH_CardboardFlat_B",
             "MI_WH_CardboardFlat_C", "MI_WH_PowerCable"],
    # rock of the quarry
    "Concrete": ["MI_Peak", "M_Master_Peak", "MI_Stones_1_2", "MI_Stones_3"],
    "Metal": ["MI_MS_CanBlue"],
}


def build_physics():
    physical = {}
    for name, surface in (("Dirt", unreal.PhysicalSurface.SURFACE_TYPE4), ("Soft", unreal.PhysicalSurface.SURFACE_TYPE5)):
        pm, _ = load_or_create(PHYS_DIR, "PM_SF_" + name, unreal.PhysicalMaterial, unreal.PhysicalMaterialFactoryNew())
        pm.set_editor_property("surface_type", surface)
        eal.save_loaded_asset(pm, False)
        physical[name] = pm
    physical["Concrete"] = unreal.load_asset(PHYS_DIR + "/PM_SF_Concrete")
    physical["Metal"] = unreal.load_asset(PHYS_DIR + "/PM_SF_Metal")

    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    flt = unreal.ARFilter(class_paths=[unreal.TopLevelAssetPath("/Script/Engine", "Material"), unreal.TopLevelAssetPath("/Script/Engine", "MaterialInstanceConstant")],
                          package_paths=["/Game"], recursive_paths=True)
    by_name = {}
    for data in registry.get_assets(flt):
        by_name.setdefault(str(data.asset_name), []).append(data)
    for surface, names in SURFACE_OF.items():
        done = 0
        for name in names:
            for data in by_name.get(name, []):
                material = data.get_asset()
                material.set_editor_property("phys_material", physical[surface])
                eal.save_loaded_asset(material, False)
                done += 1
            if name not in by_name:
                log("WARNING material not found: " + name)
        log("physical material %s given to %d materials" % (surface, done))


# =====================================================================================================================
# Weapons
# =====================================================================================================================

# punch of the view (degrees of field of view and of roll), flash (size and length in cm, light in candelas), weight of the
# weapon when the view turns (lag per degree per second, speed at which it catches up)
IDENTITY = {
    "Rifle": {"view_punch_field_of_view": 0.8, "view_punch_roll": 0.30, "flash": (16.0, 34.0, 4.5), "look_sway": 0.012, "sway_smoothing": 9.0},
    "AK47": {"view_punch_field_of_view": 1.1, "view_punch_roll": 0.42, "flash": (19.0, 40.0, 5.5), "look_sway": 0.013, "sway_smoothing": 8.0},
    "AKS": {"view_punch_field_of_view": 0.9, "view_punch_roll": 0.34, "flash": (17.0, 32.0, 4.5), "look_sway": 0.012, "sway_smoothing": 9.5},
    "SMG": {"view_punch_field_of_view": 0.5, "view_punch_roll": 0.22, "flash": (12.0, 22.0, 3.0), "look_sway": 0.010, "sway_smoothing": 11.0},
    "Pistol": {"view_punch_field_of_view": 0.9, "view_punch_roll": 0.45, "flash": (11.0, 16.0, 3.0), "look_sway": 0.009, "sway_smoothing": 12.0},
    "SR96": {"view_punch_field_of_view": 2.6, "view_punch_roll": 0.90, "flash": (24.0, 55.0, 7.0), "look_sway": 0.015, "sway_smoothing": 7.0,
             "aim_view_punch_multiplier": 0.5},
}

# longest streak and thickness of the tracers, cm; scale of the model of the bullet
TRACERS = {"BP_ShooterProjectile_Bullet": (600.0, 1.5, 1.5), "BP_ShooterProjectile_SniperBullet": (900.0, 2.0, 2.0)}


def setup_weapons():
    for name, values in IDENTITY.items():
        path = WEAPONS + name
        cdo = weapon_cdo(path + ".BP_ShooterWeapon_" + name + "_C")
        values = dict(values)
        size, length, light = values.pop("flash")
        set_feel(cdo, values)
        flash = cdo.get_editor_property("muzzle_flash")
        flash.set_editor_property("flash_size", size)
        flash.set_editor_property("flash_length", length)
        flash.set_editor_property("light_intensity", light)
        eal.save_asset(path, False)
        log("weapon %s set: %s, flash %.0f x %.0f cm, %.1f cd" % (name, values, size, length, light))

    native = unreal.get_default_object(unreal.ShooterProjectile)
    for name, (length, width, model_scale) in TRACERS.items():
        path = PROJECTILES + name
        cdo = unreal.get_default_object(unreal.load_class(None, path + "." + name + "_C"))
        cdo.set_editor_property("tracer_length", length)
        cdo.set_editor_property("tracer_width", width)
        cdo.set_editor_property("bullet_mesh_scale", unreal.Vector(model_scale, model_scale, model_scale))
        # the impacts of the bullets are the ones of the C++ class (a Blueprint that had saved its own would hide the new ones)
        for prop in ("default_impact", "surface_impacts", "character_impact", "head_impact"):
            cdo.set_editor_property(prop, native.get_editor_property(prop))
        eal.save_asset(path, False)
        log("projectile %s: tracer %.0f x %.1f cm, %d surface impacts" % (name, length, width, len(cdo.get_editor_property("surface_impacts"))))


def check():
    for path in (MAT_DIR + "/M_SF_ImpactDust", MAT_DIR + "/M_SF_ImpactSpray", MAT_DIR + "/M_SF_MuzzleFlash", MAT_DIR + "/M_SF_MuzzleFlashSide",
                 MAT_DIR + "/MI_SF_BulletHole_Dirt", "/Game/Weapons/Shared/Projectile/M_SF_Tracer", PHYS_DIR + "/PM_SF_Dirt", PHYS_DIR + "/PM_SF_Soft",
                 "/Game/Audio/Weapons/SCUE_Tail_Outdoor", "/Game/Audio/Weapons/SCUE_Tail_Indoor", "/Game/Audio/UI/Waves/SW_SF_UI_Hit",
                 "/Game/Audio/UI/Waves/SW_SF_UI_Kill", "/Game/Audio/Attenuation/CON_SF_Tails"):
        log("CHECK %s exists=%s" % (path, eal.does_asset_exist(path)))
    ground = unreal.load_asset("/Game/Environment/Quarry/Materials/MI_Base")
    if ground:
        log("CHECK MI_Base physical material = %s" % ground.get_physical_material().get_name())
    for name in IDENTITY:
        cdo = weapon_cdo(WEAPONS + name + ".BP_ShooterWeapon_" + name + "_C")
        fs = cdo.get_editor_property("feel_settings")
        flash = cdo.get_editor_property("muzzle_flash")
        log("CHECK %s punch %.2f / %.2f, sway %.3f / %.1f, flash %.0f x %.0f, light %.1f" % (
            name, fs.get_editor_property("view_punch_field_of_view"), fs.get_editor_property("view_punch_roll"), fs.get_editor_property("look_sway"),
            fs.get_editor_property("sway_smoothing"), flash.get_editor_property("flash_size"), flash.get_editor_property("flash_length"),
            flash.get_editor_property("light_intensity")))
    for name in TRACERS:
        cdo = unreal.get_default_object(unreal.load_class(None, PROJECTILES + name + "." + name + "_C"))
        impacts = cdo.get_editor_property("surface_impacts")
        log("CHECK %s tracer %.0f x %.1f, impacts %s" % (name, cdo.get_editor_property("tracer_length"), cdo.get_editor_property("tracer_width"),
                                                          sorted(str(k).split(".")[-1].split(":")[0] for k in impacts.keys())))


def main():
    try:
        if "sounds" in STAGES:
            build_sounds()
        if "materials" in STAGES:
            build_materials()
        if "physics" in STAGES:
            build_physics()
        if "weapons" in STAGES:
            setup_weapons()
        check()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


# run once the editor ticks (imports and material compilation need it started), then quit when asked to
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
