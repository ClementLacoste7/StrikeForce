# Strike Force - Lot 24: the pump shotgun (PA-12) and the light machine gun (MLR-46) in the project (full editor)
#
#   Tools/Automation/run_editor.ps1 -Script .../Tools/AssetSetup/setup_lot24_weapons.py
#
# Both are children of BP_ShooterWeapon_Rifle (its first person animations, its arms, its skeleton) whose mesh draws
# nothing (hide_weapon_mesh): what is seen are the pieces modelled by Tools/AssetSetup/blender_lot24_weapons.py, on the
# bone of the rifle. Each one has a copy of the rifle mesh (SKM_SF_<W>_Rig, the same skeleton, so the same animations)
# carrying its own sockets Muzzle and ShellEject where its barrel ends and its port opens: the muzzle socket of the rifle
# belongs to the skeleton, shared with the rifle and both Kalashnikovs.
# Stages (SF_STAGES, all by default):
#   audio       the synthesized sounds (Tools/Audio/synth_lot24_weapons.py, SF_LOT24_AUDIO), the cues of the shots heard
#               by the shooter and by the others (with the distance layers of the rifle), of the shells pushed in
#   meshes      the pieces (SF_LOT24_WEAPONS_FBX), the textures (SF_LOT24_WEAPONS_TEX, make_lot24_weapon_textures.py), the
#               material M_SF_WeaponAtlas (colour, normal, ORM of an atlas) and its instances MI_SF_Shotgun, MI_SF_LMG
#   rigs        SKM_SF_Shotgun_Rig, SKM_SF_LMG_Rig and their sockets
#   blueprints  BP_ShooterWeapon_Shotgun, BP_ShooterWeapon_LMG: everything set on them (a child reads on its parent
#               whatever it does not set)
#   balance     their lines in DA_SF_Balance and their place among the weapons of the Assault and Scout classes, taken
#               from the defaults of the C++ (the asset itself is not rebuilt)
#   icons       T_UI_Weapon_Shotgun, T_UI_Weapon_LMG (Tools/AssetSetup/data/ui)
# Environment: SF_STAGES, SF_REPORT, SF_QUIT_EDITOR=1, SF_REIMPORT (mesh or texture names imported again, or "all")
import os
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:/Dev/Projects/StrikeForce/Tools/AssetSetup"
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "setup_lot24_weapons.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
os.environ["SF_IMPORT_LIBRARY"] = "1"
from setup_weapon_feel_assets import Graph  # noqa: E402

STAGES = [s for s in os.environ.get("SF_STAGES", "audio,meshes,rigs,blueprints,balance,icons").split(",") if s]
FBX = os.environ.get("SF_LOT24_WEAPONS_FBX", r"D:\StrikeForce_Storage\Work\Lot24\weapons_fbx")
TEX = os.environ.get("SF_LOT24_WEAPONS_TEX", r"D:\StrikeForce_Storage\Work\Lot24\weapons_tex")
AUDIO = os.environ.get("SF_LOT24_AUDIO", r"D:\StrikeForce_Storage\Work\Lot24\audio")
REIMPORT = [n for n in os.environ.get("SF_REIMPORT", "").split(",") if n]
BP_DIR = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons"
RIFLE_BP = BP_DIR + "/BP_ShooterWeapon_Rifle"
RIFLE_MESH = "/Game/Weapons/Rifle/Meshes/SKM_Rifle"
SHARED = "/Game/Weapons/Shared/Materials"
MIX = "/Game/Audio/Mixes"
WAVES = "/Game/Audio/Weapons/Waves/"
BONE = "LP_LowerFront_001"
tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
lines = []

# where each weapon ends and throws its casings (UE cm, in the space of the rifle mesh: Y along the barrel, Z up, +X on
# the LEFT of the weapon: the ports are on the right, at -X)
WEAPONS = {
    "Shotgun": {"pieces": ["SM_SF_Shotgun_Body", "SM_SF_Shotgun_Pump", "SM_SF_Shotgun_Shell", "SM_SF_Shotgun_RearSight"], "muzzle": (0.0, 72.0, 7.8), "eject": (-1.9, 5.5, 6.7)},
    "LMG": {"pieces": ["SM_SF_LMG_Body", "SM_SF_LMG_Cover", "SM_SF_LMG_Box", "SM_SF_LMG_RearSight"], "muzzle": (0.0, 80.0, 8.6), "eject": (-2.8, 8.0, 2.7)},
}
# the distance layers of the shot of the rifle heard from far (as setup_lot22_audio.py gives them to the other weapons)
FAR_LAYERS = [
    ("SW_Weapons_Rifle2_Noise-Interior-Distant_%02d_M", 1, 12, (2000.0, 4000.0), (0.0, 0.0), 0.75),
    ("SW_Weapons_Rifle_Punch-Distant_%02d_M", 1, 8, (2000.0, 4000.0), (5500.0, 8000.0), 0.9),
    ("SW_Weapons_Rifle_Punch-Far_%02d_M", 1, 8, (5000.0, 7500.0), (0.0, 0.0), 1.0),
]


def log(text):
    lines.append(str(text))
    unreal.log("[Lot24Weapons] " + str(text))


def V(*c):
    return unreal.Vector(*c)


def along(location):
    """A mount: X along the barrel (+Y of the mesh), Z up"""
    return unreal.Transform(V(*location), unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0), V(1.0, 1.0, 1.0))


def load_or_create(folder, name, cls, factory):
    path = "%s/%s" % (folder, name)
    if eal.does_asset_exist(path):
        return eal.load_asset(path)
    created = tools.create_asset(name, folder, cls, factory)
    if not created:
        raise RuntimeError("could not create " + path)
    return created


# =====================================================================================================================
# audio
# =====================================================================================================================

def import_wave(name, folder, sound_class="SC_SF_Weapons"):
    source = os.path.join(AUDIO, name + ".wav")
    if not os.path.exists(source):
        log("ERROR missing file %s" % source)
        return None
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    wave = eal.load_asset(folder + "/" + name)
    if not wave:
        log("ERROR sound not imported: " + name)
        return None
    wave.set_editor_property("sound_class_object", unreal.load_asset(MIX + "/" + sound_class))
    eal.save_loaded_asset(wave, False)
    log("sound %-28s %.2f s" % (name, wave.get_editor_property("duration")))
    return wave


def layer(waves, volume, fade_in=(0.0, 0.0), fade_out=(0.0, 0.0)):
    entry = unreal.StrikeForceCueLayer()
    entry.set_editor_property("waves", waves)
    entry.set_editor_property("volume", volume)
    entry.set_editor_property("fade_in_start", fade_in[0])
    entry.set_editor_property("fade_in_end", fade_in[1])
    entry.set_editor_property("fade_out_start", fade_out[0])
    entry.set_editor_property("fade_out_end", fade_out[1])
    return entry


def cue(folder, name, layers, like, volume=(0.92, 1.0), pitch=(0.96, 1.04), level=1.0, sound_class="SC_SF_Weapons"):
    asset = load_or_create(folder, name, unreal.SoundCue, unreal.SoundCueFactoryNew())
    ok = unreal.StrikeForceAudioEditorLibrary.build_sound_cue(asset, layers, volume[0], volume[1], pitch[0], pitch[1], False, 0.0, 0.0)
    asset.set_editor_property("sound_class_object", unreal.load_asset(MIX + "/" + sound_class))
    reference = eal.load_asset(like) if like else None
    if reference:
        asset.set_editor_property("attenuation_settings", reference.get_editor_property("attenuation_settings"))
        asset.set_editor_property("concurrency_set", reference.get_editor_property("concurrency_set"))
    asset.set_editor_property("volume_multiplier", level)
    eal.save_loaded_asset(asset, False)
    log("cue %-28s %d layers, ok=%s, like %s, level %.2f" % (name, len(layers), ok, like.split("/")[-1] if like else "nothing", level))
    return asset


def stage_audio():
    far = []
    for pattern, first, last, fade_in, fade_out, volume in FAR_LAYERS:
        waves = [w for w in (eal.load_asset(WAVES + pattern % k) for k in range(first, last + 1)) if w]
        if waves:
            far.append(layer(waves, volume, fade_in, fade_out))
    # shotgun: the shot (three takes), the pump, the shells
    folder = "/Game/Weapons/Shotgun/Audio"
    shots = [import_wave("SW_SF_Shotgun_Fire_%02d" % k, folder) for k in (1, 2, 3)]
    shots = [w for w in shots if w]
    # the synthesized shot carries more energy in its first 100 ms than the recorded AK-47 (0.37 against 0.16 rms): its
    # cues are lowered so it stands about 2 dB over it
    cue(folder, "SCUE_Shotgun_Fire_FP", [layer(shots, 1.0)], "/Game/Weapons/AK47/Audio/SCUE_AK47_Fire_FP", level=0.55)
    cue(folder, "SCUE_Shotgun_Fire_3P", [layer(shots, 1.0, fade_out=(2500.0, 4500.0))] + far, "/Game/Weapons/AK47/Audio/SCUE_AK47_Fire_3P", level=0.55)
    shells = [w for w in (import_wave("SW_SF_Shotgun_ShellIn_%02d" % k, folder) for k in (1, 2, 3)) if w]
    # handling: the attenuation of the foley of the weapon is given when it is played
    cue(folder, "SCUE_Shotgun_ShellIn", [layer(shells, 1.0)], None, (0.85, 1.0), (0.95, 1.05))
    for name in ("SW_SF_Shotgun_PumpBack", "SW_SF_Shotgun_PumpForward", "SW_SF_Shotgun_ReloadStart"):
        import_wave(name, folder)
    # machine gun: the shot (four takes), the cover, the box, the belt, the handle
    folder = "/Game/Weapons/LMG/Audio"
    shots = [w for w in (import_wave("SW_SF_LMG_Fire_%02d" % k, folder) for k in (1, 2, 3, 4)) if w]
    cue(folder, "SCUE_LMG_Fire_FP", [layer(shots, 1.0)], "/Game/Weapons/AK47/Audio/SCUE_AK47_Fire_FP", level=0.62)
    cue(folder, "SCUE_LMG_Fire_3P", [layer(shots, 1.0, fade_out=(2500.0, 4500.0))] + far, "/Game/Weapons/AK47/Audio/SCUE_AK47_Fire_3P", level=0.62)
    for name in ("SW_SF_LMG_CoverOpen", "SW_SF_LMG_CoverClose", "SW_SF_LMG_MagOut", "SW_SF_LMG_MagIn", "SW_SF_LMG_Belt", "SW_SF_LMG_Charge"):
        import_wave(name, folder)


# =====================================================================================================================
# meshes, textures, material
# =====================================================================================================================

def import_texture(name, folder, kind):
    source = os.path.join(TEX, name + ".png")
    path = folder + "/" + name
    if not os.path.exists(source):
        log("ERROR missing file %s" % source)
        return None
    if not eal.does_asset_exist(path) or name in REIMPORT or "all" in REIMPORT:
        task = unreal.AssetImportTask()
        task.filename = source
        task.destination_path = folder
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        tools.import_asset_tasks([task])
    texture = eal.load_asset(path)
    if texture is None:
        log("ERROR texture %s not imported" % name)
        return None
    if kind == "N":
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    elif kind == "ORM":
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    else:
        texture.set_editor_property("srgb", True)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    try:
        texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WEAPON)
    except Exception:
        texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    eal.save_loaded_asset(texture, False)
    return texture


def atlas_master(defaults):
    """Colour, normal and ORM of a texture atlas (the UVs of the weapon), a tint and a roughness scale. Each texture
    parameter has a default texture (those of the shotgun): without one the material does not compile and the engine
    draws its default material, white (seen on the first weapon sheet)"""
    path = SHARED + "/M_SF_WeaponAtlas"
    if eal.does_asset_exist(path) and os.environ.get("SF_REBUILD_MATERIALS", "1") != "1":
        return eal.load_asset(path)
    mat = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset("M_SF_WeaponAtlas", SHARED, unreal.Material, unreal.MaterialFactoryNew())
    for _ in range(8):
        if mel.get_num_material_expressions(mat) == 0:
            break
        mel.delete_all_material_expressions(mat)
    g = Graph(mat)
    color = g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="BaseColorMap", texture=defaults["D"])
    normal = g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="NormalMap", sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, texture=defaults["N"])
    orm = g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="ORMMap", sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, texture=defaults["ORM"])
    tint = g.vector("Tint", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    base = g.op(unreal.MaterialExpressionMultiply, color, tint, "RGB", "")
    rough_scale = g.scalar("RoughnessScale", 1.0)
    rough = g.op(unreal.MaterialExpressionMultiply, orm, rough_scale, "G", "")
    mel.connect_material_property(base, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(normal, "RGB", MP.MP_NORMAL)
    mel.connect_material_property(orm, "R", MP.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    mel.connect_material_property(orm, "B", MP.MP_METALLIC)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material M_SF_WeaponAtlas built, %d expressions" % mel.get_num_material_expressions(mat))
    return mat


def stage_meshes():
    import import_lot19_assets as L19
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    textures = {w: {k: import_texture("T_SF_%s_%s" % (w, k), "/Game/Weapons/%s/Textures" % w, k) for k in ("D", "N", "ORM")} for w in WEAPONS}
    master = atlas_master(textures["Shotgun"])
    for weapon, spec in WEAPONS.items():
        root = "/Game/Weapons/%s" % weapon
        tex = textures[weapon]
        mi = load_or_create(root + "/Materials", "MI_SF_" + weapon, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", master)
        for param, key in (("BaseColorMap", "D"), ("NormalMap", "N"), ("ORMMap", "ORM")):
            if tex[key]:
                mel.set_material_instance_texture_parameter_value(mi, param, tex[key])
        eal.save_loaded_asset(mi, False)
        for name in spec["pieces"]:
            fbx = os.path.join(FBX, name + ".fbx")
            folder = root + "/Meshes"
            path = folder + "/" + name
            if not os.path.exists(fbx):
                log("ERROR missing file %s" % fbx)
                continue
            if not eal.does_asset_exist(path) or name in REIMPORT or "all" in REIMPORT:
                # Blender writes meters with a unit scale the legacy importer ignores: x100
                L19.import_task(fbx, folder, name, L19.fbx_options(True, 100.0))
            mesh = eal.load_asset(path)
            if mesh is None:
                log("ERROR mesh %s not imported" % name)
                continue
            mesh.set_material(0, mi)
            nanite = sme.get_nanite_settings(mesh)
            if nanite.get_editor_property("enabled"):
                nanite.set_editor_property("enabled", False)
                sme.set_nanite_settings(mesh, nanite, True)
            sme.remove_collisions(mesh)
            box = mesh.get_bounding_box()
            size = box.max - box.min
            log("mesh %-22s %.1f x %.1f x %.1f cm, from (%.1f, %.1f, %.1f), %d slot(s)" % (name, size.x, size.y, size.z, box.min.x, box.min.y, box.min.z,
                                                                                         len(mesh.get_editor_property("static_materials"))))
            eal.save_loaded_asset(mesh, False)


# =====================================================================================================================
# rigs: a copy of the rifle mesh with its own sockets
# =====================================================================================================================

def mesh_socket(rig, name):
    """A socket of the mesh itself (not of the skeleton it shares with the rifle), or None"""
    for index in range(rig.num_sockets()):
        socket = rig.get_socket_by_index(index)
        if socket and str(socket.get_editor_property("socket_name")) == name and socket.get_outer() == rig:
            return socket
    return None


def stage_rigs():
    rifle = eal.load_asset(RIFLE_MESH)
    reference = rifle.find_socket("Muzzle")
    eject_ref = rifle.find_socket("ShellEject")
    for weapon, spec in WEAPONS.items():
        folder = "/Game/Weapons/%s/Meshes" % weapon
        path = folder + "/SKM_SF_%s_Rig" % weapon
        if not eal.does_asset_exist(path):
            eal.duplicate_asset(RIFLE_MESH, path)
        rig = eal.load_asset(path)
        for name, ref, location in (("Muzzle", reference, spec["muzzle"]), ("ShellEject", eject_ref, spec["eject"])):
            # Python can't name a socket: the editor library of the project makes it on the mesh
            bone = ref.get_editor_property("bone_name") if ref else BONE
            rotation = ref.get_editor_property("relative_rotation") if ref else unreal.Rotator()
            ok = unreal.StrikeForceAudioEditorLibrary.set_mesh_socket(rig, name, bone, V(*location), rotation)
            socket = mesh_socket(rig, name)
            if not ok or socket is None:
                log("ERROR rig %s: socket %s not made" % (weapon, name))
                continue
            found = rig.find_socket(name)
            log("rig %s: socket %s on %s at %s, the one found %s at %s" % (weapon, name, socket.get_editor_property("bone_name"), location,
                                                                       "is the mesh's" if found == socket else "IS NOT the mesh's",
                                                                       found.get_editor_property("relative_location") if found else None))
        # the rifle keeps its own muzzle
        kept = rifle.find_socket("Muzzle").get_editor_property("relative_location")
        log("rifle muzzle still at %.2f %.2f %.2f" % (kept.x, kept.y, kept.z))
        eal.save_loaded_asset(rig, False)


# =====================================================================================================================
# blueprints
# =====================================================================================================================

def timed(sound, ratio, volume=1.0):
    entry = unreal.ShooterTimedSound()
    entry.set_editor_property("time_ratio", ratio)
    entry.set_editor_property("sound", sound)
    entry.set_editor_property("volume", volume)
    return entry


def part(mesh, offset=None, **values):
    p = unreal.ShooterWeaponPart()
    p.set_editor_property("mesh", mesh)
    p.set_editor_property("socket", BONE)
    p.set_editor_property("offset", offset or unreal.Transform())
    for key, value in values.items():
        p.set_editor_property(key, value)
    return p


def child_blueprint(weapon):
    path = BP_DIR + "/BP_ShooterWeapon_" + weapon
    if not eal.does_asset_exist(path):
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", eal.load_asset(RIFLE_BP).generated_class())
        tools.create_asset("BP_ShooterWeapon_" + weapon, BP_DIR, unreal.Blueprint, factory)
    bp = eal.load_asset(path)
    return bp, unreal.get_default_object(bp.generated_class())


def apply(cdo, weapon, values):
    for key, value in values.items():
        try:
            cdo.set_editor_property(key, value)
        except Exception as e:
            log("ERROR %s: %s not set (%s)" % (weapon, key, e))


def feel_of(cdo, rear, front, eye, kick, aim_time):
    feel = cdo.get_editor_property("feel_settings")
    feel.set_editor_property("sight_rear", V(*rear))
    feel.set_editor_property("sight_front", V(*front))
    feel.set_editor_property("aim_eye_distance", eye)
    feel.set_editor_property("align_sights_when_aiming", True)
    feel.set_editor_property("kick_back", feel.get_editor_property("kick_back") * kick[0])
    feel.set_editor_property("kick_pitch", feel.get_editor_property("kick_pitch") * kick[1])
    feel.set_editor_property("aim_transition_time", aim_time)
    return feel


def stage_blueprints():
    load = eal.load_asset
    rifle_cdo = unreal.get_default_object(load(RIFLE_BP).generated_class())
    rifle_feel = rifle_cdo.get_editor_property("feel_settings")
    attenuation = load("/Game/Weapons/Shared/Audio/ATT_SF_Gunshot")

    # ---- PA-12
    W = "/Game/Weapons/Shotgun/"
    bp, cdo = child_blueprint("Shotgun")
    cdo.set_editor_property("feel_settings", rifle_feel)
    rig = load(W + "Meshes/SKM_SF_Shotgun_Rig")
    for comp in ("first_person_mesh", "third_person_mesh"):
        cdo.get_editor_property(comp).set_editor_property("skeletal_mesh_asset", rig)
    pump = part(load(W + "Meshes/SM_SF_Shotgun_Pump"), motion=unreal.ShooterPartMotion.CYCLE, motion_translation=V(0.0, -9.0, 0.0),
                motion_start=0.0, motion_full=0.42, motion_return=0.52, motion_end=0.92, carries_support_hand=True)
    apply(cdo, "Shotgun", dict(
        weapon_name=unreal.Text("PA-12"), magazine_size=7, reserve_magazines=4, reload_time=3.0, tactical_reload_scale=1.0, bolt_sounds_from=1.0,
        pellet_count=8, pellet_spread=2.6, reload_round_by_round=True, round_reload_start=0.32, round_reload_time=0.5, round_reload_end=0.28,
        round_insert_sound=load(W + "Audio/SCUE_Shotgun_ShellIn"), round_mesh=load(W + "Meshes/SM_SF_Shotgun_Shell"),
        # the shell 4 cm ahead of the hand and 3 cm over it, in the space of the weapon, its crimp toward the muzzle (+Y)
        round_in_hand=unreal.Transform(V(0.0, 4.0, 3.0), unreal.Rotator(roll=90.0, pitch=0.0, yaw=0.0), V(1.0, 1.0, 1.0)),
        # the pouch of the left hand is on the left of the weapon, +X in the space of its mesh
        round_pouch_hand=V(9.0, -27.0, -22.0),
        reload_sound=load(W + "Audio/SW_SF_Shotgun_ReloadStart"), reload_sounds=[], reload_animation_window=unreal.Vector2D(0.0, 1.0),
        full_auto=False, refire_rate=0.15, equip_time=0.5,
        manual_cycle=True, cycle_delay=0.08, cycle_time=0.46, cycle_shell_eject_ratio=0.32,
        cycle_sounds=[timed(load(W + "Audio/SW_SF_Shotgun_PumpBack"), 0.0), timed(load(W + "Audio/SW_SF_Shotgun_PumpForward"), 0.47)],
        base_spread=0.6, max_spread=2.5, spread_per_shot=0.8, spread_recovery_rate=4.0, moving_spread_multiplier=1.5, air_spread_multiplier=2.5, aiming_spread_multiplier=0.7,
        recoil_vertical=2.4, recoil_horizontal=0.7, recoil_horizontal_bias=0.1, aiming_recoil_multiplier=0.85, max_range=4500.0,
        fire_sound=load(W + "Audio/SCUE_Shotgun_Fire_3P"), fire_sound_first_person=load(W + "Audio/SCUE_Shotgun_Fire_FP"), fire_sound_volume=1.0,
        fire_sound_attenuation=attenuation, muzzle_socket_name="Muzzle", shell_eject_socket_name="ShellEject",
        shell_casing_mesh=load(W + "Meshes/SM_SF_Shotgun_Shell"), shell_casing_diameter=2.5, shell_life_time=0.9,
        attached_parts=[part(load(W + "Meshes/SM_SF_Shotgun_Body")), pump, part(load(W + "Meshes/SM_SF_Shotgun_RearSight"), hide_with_sight=True)],
        hide_weapon_mesh=True, built_in_sight=False, accepts_grip=False,
        support_hand_offset=V(0.0, 0.0, -0.6), movement_speed_scale=0.97, bot_preferred_range=unreal.Vector2D(300.0, 1100.0),
        has_attachment_mounts=True, sight_mount=along((0.0, 9.5, 10.95)), grip_mount=along((0.0, 28.5, 3.4)),
        suppressor_mount=unreal.Transform(V(-1.0, 0.0, 0.0), unreal.Rotator(), V(1.0, 1.0, 1.0))))
    cdo.set_editor_property("feel_settings", feel_of(cdo, (0.0, -1.5, 11.6), (0.0, 69.5, 11.6), 14.0, (1.6, 1.5), 0.24))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_loaded_asset(bp, False)
    report_weapon("Shotgun")

    # ---- MLR-46
    W = "/Game/Weapons/LMG/"
    bp, cdo = child_blueprint("LMG")
    cdo.set_editor_property("feel_settings", rifle_feel)
    rig = load(W + "Meshes/SKM_SF_LMG_Rig")
    for comp in ("first_person_mesh", "third_person_mesh"):
        cdo.get_editor_property(comp).set_editor_property("skeletal_mesh_asset", rig)
    # the feed cover turns on its hinge (its mesh is written around it), the rear going up
    cover = part(load(W + "Meshes/SM_SF_LMG_Cover"), unreal.Transform(V(0.0, 22.0, 13.2), unreal.Rotator(), V(1.0, 1.0, 1.0)),
                 motion=unreal.ShooterPartMotion.RELOAD, motion_rotation=unreal.Rotator(roll=-62.0, pitch=0.0, yaw=0.0),
                 motion_start=0.0, motion_full=0.12, motion_return=0.80, motion_end=0.90)
    # the box goes down out of view when the hand takes it off (the magazine of the rifle, held by the hand, floated over
    # the weapon with this one), and comes back up when the hand puts it on; the parts follow the window of the animation
    box = part(load(W + "Meshes/SM_SF_LMG_Box"), motion=unreal.ShooterPartMotion.RELOAD, motion_translation=V(0.0, -6.0, -34.0),
               motion_start=0.27, motion_full=0.37, motion_return=0.45, motion_end=0.53)
    rear = part(load(W + "Meshes/SM_SF_LMG_RearSight"), unreal.Transform(V(0.0, 22.0, 13.2), unreal.Rotator(), V(1.0, 1.0, 1.0)),
                motion=unreal.ShooterPartMotion.RELOAD, motion_rotation=unreal.Rotator(roll=-62.0, pitch=0.0, yaw=0.0),
                motion_start=0.0, motion_full=0.12, motion_return=0.80, motion_end=0.90, hide_with_sight=True)
    a = lambda n: load(W + "Audio/" + n)
    apply(cdo, "LMG", dict(
        weapon_name=unreal.Text("MLR-46"), magazine_size=100, reserve_magazines=2, reload_time=4.6, tactical_reload_scale=0.92, bolt_sounds_from=0.88,
        pellet_count=1, pellet_spread=0.0, reload_round_by_round=False, reload_animation_window=unreal.Vector2D(0.18, 0.74),
        reload_sound=a("SW_SF_LMG_Belt"),
        reload_sounds=[timed(a("SW_SF_LMG_CoverOpen"), 0.02), timed(a("SW_SF_LMG_MagOut"), 0.275), timed(a("SW_SF_LMG_MagIn"), 0.516), timed(a("SW_SF_LMG_Belt"), 0.62, 0.8),
                       timed(a("SW_SF_LMG_CoverClose"), 0.81), timed(a("SW_SF_LMG_Charge"), 0.9)],
        full_auto=True, refire_rate=0.082, equip_time=0.85, manual_cycle=False,
        base_spread=0.9, max_spread=5.5, spread_per_shot=0.18, spread_recovery_rate=5.0, moving_spread_multiplier=2.6, air_spread_multiplier=3.5, aiming_spread_multiplier=0.45,
        recoil_vertical=0.62, recoil_horizontal=0.42, recoil_horizontal_bias=0.15, aiming_recoil_multiplier=0.75, max_range=15000.0,
        fire_sound=a("SCUE_LMG_Fire_3P"), fire_sound_first_person=a("SCUE_LMG_Fire_FP"), fire_sound_volume=1.0, fire_sound_attenuation=attenuation,
        muzzle_socket_name="Muzzle", shell_eject_socket_name="ShellEject", shell_casing_mesh=None,
        attached_parts=[part(load(W + "Meshes/SM_SF_LMG_Body")), cover, box, rear], hide_weapon_mesh=True, built_in_sight=False, accepts_grip=True,
        support_hand_offset=V(0.0, 0.0, -0.6), movement_speed_scale=0.82, bot_preferred_range=unreal.Vector2D(1500.0, 4500.0),
        has_attachment_mounts=True, sight_mount=along((0.0, 31.5, 12.35)), grip_mount=along((0.0, 28.5, 3.4)),
        suppressor_mount=unreal.Transform(V(-1.5, 0.0, 0.0), unreal.Rotator(), V(1.0, 1.0, 1.0))))
    cdo.set_editor_property("feel_settings", feel_of(cdo, (0.0, 4.6, 15.4), (0.0, 70.5, 15.4), 14.0, (1.15, 1.1), 0.38))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_loaded_asset(bp, False)
    report_weapon("LMG")


def report_weapon(weapon):
    cdo = unreal.get_default_object(eal.load_asset(BP_DIR + "/BP_ShooterWeapon_" + weapon).generated_class())
    feel = cdo.get_editor_property("feel_settings")
    parts = cdo.get_editor_property("attached_parts")
    log("BP_ShooterWeapon_%s: %s, %d rounds, pellets %d, round by round %s, %d parts (%s), motions %s, sight %s to %s, speed %.2f, bots %s" % (
        weapon, cdo.get_editor_property("weapon_name"), cdo.get_editor_property("magazine_size"), cdo.get_editor_property("pellet_count"),
        cdo.get_editor_property("reload_round_by_round"), len(parts), [p.get_editor_property("mesh").get_name() if p.get_editor_property("mesh") else None for p in parts],
        [str(p.get_editor_property("motion")) for p in parts], feel.get_editor_property("sight_rear"), feel.get_editor_property("sight_front"),
        cdo.get_editor_property("movement_speed_scale"), cdo.get_editor_property("bot_preferred_range")))


# =====================================================================================================================
# balance: the lines of the two weapons and the choices of the classes, from the defaults of the C++
# =====================================================================================================================

def stage_balance():
    asset = eal.load_asset("/Game/Variant_Shooter/Data/DA_SF_Balance")
    defaults = unreal.new_object(unreal.ShooterBalanceData)
    keys = ("BP_ShooterWeapon_Shotgun", "BP_ShooterWeapon_LMG")

    def key_of(entry):
        return str(entry.get_editor_property("weapon")).split(".")[-1].replace("_C", "")

    weapons = list(asset.get_editor_property("weapons"))
    present = [key_of(e) for e in weapons]
    for entry in defaults.get_editor_property("weapons"):
        key = key_of(entry)
        if key in keys and key not in present:
            weapons.append(entry)
            log("balance: line of %s added (body %.0f, head %.0f, falloff %.0f to %.0f cm, min %.2f)" % (
                key, entry.get_editor_property("damage").get_editor_property("body"), entry.get_editor_property("damage").get_editor_property("head"),
                entry.get_editor_property("damage").get_editor_property("falloff_start"), entry.get_editor_property("damage").get_editor_property("falloff_end"),
                entry.get_editor_property("damage").get_editor_property("min_damage_scale")))
    asset.set_editor_property("weapons", weapons)
    classes = list(asset.get_editor_property("classes"))
    wanted = {str(c.get_editor_property("id")): c.get_editor_property("primary_options") for c in defaults.get_editor_property("classes")}
    for c in classes:
        options = wanted.get(str(c.get_editor_property("id")))
        if options is not None and len(options) > len(c.get_editor_property("primary_options")):
            c.set_editor_property("primary_options", options)
        log("balance: class %s, weapons %s" % (c.get_editor_property("id"), [str(o).split(".")[-1] for o in c.get_editor_property("primary_options")]))
    asset.set_editor_property("classes", classes)
    eal.save_loaded_asset(asset, False)


# =====================================================================================================================
# icons
# =====================================================================================================================

def stage_icons():
    for weapon in WEAPONS:
        name = "T_UI_Weapon_" + weapon
        source = os.path.join(HERE, "data", "ui", name + ".png")
        if not os.path.exists(source):
            log("ERROR missing icon %s" % source)
            continue
        task = unreal.AssetImportTask()
        task.filename = source
        task.destination_path = "/Game/UI/Textures/Weapons"
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        tools.import_asset_tasks([task])
        texture = eal.load_asset("/Game/UI/Textures/Weapons/" + name)
        if not texture:
            log("ERROR icon %s not imported" % name)
            continue
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        texture.set_editor_property("never_stream", True)
        texture.set_editor_property("srgb", True)
        eal.save_loaded_asset(texture, False)
        log("icon %s %d x %d" % (name, texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))


def main():
    try:
        for stage, fn in (("audio", stage_audio), ("meshes", stage_meshes), ("rigs", stage_rigs), ("blueprints", stage_blueprints), ("balance", stage_balance),
                          ("icons", stage_icons)):
            if stage in STAGES:
                log("---- " + stage)
                try:
                    fn()
                except Exception:
                    log("EXCEPTION in %s\n%s" % (stage, traceback.format_exc()))
    finally:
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
