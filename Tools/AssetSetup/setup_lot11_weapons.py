"""
Lot 11: the SMG and the SR96 sniper rifle of Strike Force, from the migrated packs (Content/Weapons/<Weapon>/Pack).
Rerunnable: existing assets are updated, never duplicated. The pack assets are not modified, except the SR96 mesh,
which gets a "Muzzle" socket at the end of its barrel (it has none).

Order (StrikeForce editor closed, C++ built):
    1. Tools/AssetSetup/retarget_lot11_weapons.py   (stages adapt, retarget, hands: see its header)
    2. Tools/AssetSetup/check_lot11_retarget.py     (writes Saved/Lot11/retarget_check.json, read here)
    3. this script:
    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/setup_lot11_weapons.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,GeometryScripting -unattended -nullrhi

What it makes:
- /Game/Weapons/<Weapon>/Animations/Weapon: copies of the weapon mesh animations without notifies (the weapon plays
  its sounds itself: nothing plays twice);
- /Game/Weapons/<Weapon>/Audio: sound cues built from the pack waves, in the classes, attenuations and concurrency
  groups of the Lot 9 mix (Docs/Audio.md);
- /Game/Weapons/<Weapon>/Blueprints: spent casings of the right size; BP_ShooterProjectile_SniperBullet (Variant_Shooter);
- /Game/Weapons/<Weapon>/Animations/DA_FP_<Weapon>: the first person animation set (View Animations, Lot 11);
- /Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_SMG and BP_ShooterWeapon_SR96, children of
  BP_ShooterWeaponBase. All the gameplay values are in WEAPONS below (Docs/LOT11 report, section balance).
"""
import unreal, json, math, os

EAL = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
P = unreal.AnimPoseExtensions
WORLD = unreal.AnimPoseSpaces.WORLD
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
WEAPONS_BP = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons"
CHECK = unreal.Paths.project_saved_dir() + "Lot11/retarget_check.json"


def log(text):
    unreal.log_warning("[setup_lot11] " + text)


def load(path):
    asset = unreal.load_asset(path)
    if not asset:
        raise RuntimeError("missing asset " + path)
    return asset


def transform(values):
    """[x, y, z, pitch, yaw, roll] -> Transform"""
    return unreal.Transform(unreal.Vector(values[0], values[1], values[2]), unreal.Rotator(pitch=values[3], yaw=values[4], roll=values[5]), unreal.Vector(1, 1, 1))


# =====================================================================================================================
# Weapon mesh animations without notifies
# =====================================================================================================================

def strip_copy(source, folder, name):
    path = "%s/%s" % (folder, name)
    if not EAL.does_asset_exist(path):
        EAL.duplicate_asset(source, path)
    sequence = load(path)
    for track in unreal.AnimationLibrary.get_animation_notify_track_names(sequence):
        unreal.AnimationLibrary.remove_animation_notify_events_by_track(sequence, track)
    EAL.save_loaded_asset(sequence)
    return sequence


# =====================================================================================================================
# Sounds (Lot 9 families: Tools/AssetSetup/setup_audio_sounds.py)
# =====================================================================================================================

CLASS_WEAPONS = "/Game/Audio/Mixes/SC_SF_Weapons"
ATT = "/Game/Audio/Attenuation/"


def make_cue(folder, name, layers, family, gain=1.0):
    """layers: list of lists of wave paths. family: own_shot, other_shot or foley"""
    path = "%s/%s" % (folder, name)
    cue = load(path) if EAL.does_asset_exist(path) else tools.create_asset(name, folder, unreal.SoundCue, unreal.SoundCueFactoryNew())
    entries = []
    for waves in layers:
        entry = unreal.StrikeForceCueLayer()
        entry.set_editor_property("waves", [load(w) for w in waves])
        entry.set_editor_property("volume", 1.0)
        entries.append(entry)
    volume, pitch = (0.92, 1.0), (0.97, 1.03)
    if family == "other_shot":
        pitch = (0.96, 1.04)
    if family == "foley":
        volume = (1.0, 1.0)
    unreal.StrikeForceAudioEditorLibrary.build_sound_cue(cue, entries, volume[0], volume[1], pitch[0], pitch[1], False, 0.0, 0.0)
    cue.set_editor_property("sound_class_object", load(CLASS_WEAPONS))
    attenuation = {"other_shot": "ATT_SF_Gunshot", "foley": "ATT_SF_Foley"}.get(family)
    cue.set_editor_property("attenuation_settings", load(ATT + attenuation) if attenuation else None)
    concurrency = {"own_shot": "CON_SF_GunshotOwn", "other_shot": "CON_SF_GunshotOthers", "foley": "CON_SF_Foley"}[family]
    cue.set_editor_property("concurrency_set", [load(ATT + concurrency)])
    cue.set_editor_property("volume_multiplier", gain)
    EAL.save_loaded_asset(cue)
    return cue


def timed(ratio, cue, volume=1.0, stop_when_interrupted=False):
    entry = unreal.ShooterTimedSound()
    entry.set_editor_property("time_ratio", ratio)
    entry.set_editor_property("sound", cue)
    entry.set_editor_property("volume", volume)
    entry.set_editor_property("stop_when_interrupted", stop_when_interrupted)
    return entry


# =====================================================================================================================
# Blueprints
# =====================================================================================================================

def make_blueprint(folder, name, parent_class):
    path = "%s/%s" % (folder, name)
    if not EAL.does_asset_exist(path):
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", parent_class)
        tools.create_asset(name, folder, unreal.Blueprint, factory)
    blueprint = load(path)
    return blueprint, unreal.get_default_object(blueprint.generated_class())


def generated_class(path):
    name = path.split("/")[-1]
    return unreal.load_object(None, "%s.%s_C" % (path, name))


def make_part(mesh, socket, offset=None):
    part = unreal.ShooterWeaponPart()
    part.set_editor_property("mesh", load(mesh))
    part.set_editor_property("socket", socket)
    part.set_editor_property("offset", offset or unreal.Transform())
    return part


# =====================================================================================================================
# SR96 muzzle socket: end of the barrel, measured on the mesh
# =====================================================================================================================

def add_sr96_muzzle_socket():
    mesh = load("/Game/Weapons/SR96/Pack/Props/SR_S96/SK_SR_96")
    if mesh.find_socket("Muzzle"):
        socket = mesh.find_socket("Muzzle")
        log("SK_SR_96 already has Muzzle at %s" % socket.relative_location)
        return
    dynamic = unreal.DynamicMesh()
    options = unreal.GeometryScriptCopyMeshFromAssetOptions()
    lod = unreal.GeometryScriptMeshReadLOD()
    unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, dynamic, options, lod)
    result = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dynamic, False)
    vector_list = [r for r in result if isinstance(r, unreal.GeometryScriptVectorList)][0] if isinstance(result, tuple) else result
    points = list(unreal.GeometryScript_List.convert_vector_list_to_array(vector_list))
    if not points:
        raise RuntimeError("no vertices read from SK_SR_96")
    front = max(p.y for p in points)
    tip = [p for p in points if p.y > front - 1.0]
    x = sum(p.x for p in tip) / len(tip)
    z = sum(p.z for p in tip) / len(tip)
    # mesh space: barrel along +Y; the socket faces it (X forward). Its bone, Root, is turned in the reference pose
    ref = P.get_reference_pose(mesh.skeleton)
    root = P.get_ref_bone_pose(ref, "Root", WORLD)
    wanted = unreal.Transform(unreal.Vector(x, front, z), unreal.Rotator(pitch=0.0, yaw=90.0, roll=0.0), unreal.Vector(1, 1, 1))
    local = wanted * root.inverse()
    if not unreal.ShooterAnimationEditorLibrary.add_mesh_socket(mesh, "Muzzle", "Root", local.translation, local.rotation.rotator()):
        raise RuntimeError("could not add the Muzzle socket to SK_SR_96")
    EAL.save_loaded_asset(mesh)
    log("SK_SR_96: socket Muzzle at the barrel end (%.2f, %.2f, %.2f) from %d vertices" % (x, front, z, len(tip)))


# =====================================================================================================================
# Third person: the weapon in the right hand of the third person mannequin, as the first person idle holds it
# =====================================================================================================================

def third_person_offset(idle_anim, carrier, first_person_offset):
    manny = load(MANNY)
    options = unreal.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", manny)
    pose = P.get_anim_pose_at_time(load(idle_anim), 0.0, options)
    weapon = first_person_offset * P.get_bone_pose(pose, carrier, WORLD)
    grip_socket = manny.find_socket("HandGrip_R")
    grip = grip_socket.get_socket_local_transform() * P.get_bone_pose(pose, "hand_r", WORLD)
    return weapon * grip.inverse()


# =====================================================================================================================

def setup():
    check = json.load(open(CHECK))

    # --- weapon mesh animations, sounds
    smg_anims = "/Game/Weapons/SMG/Animations"
    sr_anims = "/Game/Weapons/SR96/Animations"
    smg_weapon_reload = strip_copy("/Game/Weapons/SMG/Pack/ModernWeapons/GermanSMG/AnimSequences/MWL_WEP3D_MP7A1_AMN_Reload", smg_anims + "/Weapon", "A_SMG_Weapon_Reload")
    smg_weapon_fire = strip_copy("/Game/Weapons/SMG/Pack/ModernWeapons/GermanSMG/AnimSequences/MWL_WEP3D_MP7A1_AMN_Fire", smg_anims + "/Weapon", "A_SMG_Weapon_Fire")
    sr_weapon_bolt = strip_copy("/Game/Weapons/SR96/Pack/Animations/SR_S96_Animations/AS_Weapon_SR_S96_Bolt_Chamber", sr_anims + "/Weapon", "A_SR96_Weapon_Bolt")
    sr_weapon_reload = strip_copy("/Game/Weapons/SR96/Pack/Animations/SR_S96_Animations/AS_Weapon_SR_S96_RELOAD", sr_anims + "/Weapon", "A_SR96_Weapon_Reload")
    add_sr96_muzzle_socket()

    W = "/Game/Weapons/SMG/Pack/ModernWeapons/GermanSMG/SoundWavs/SW_GermanSMG_"
    smg_audio = "/Game/Weapons/SMG/Audio"
    smg_fire_fp = make_cue(smg_audio, "SCUE_SMG_Fire_FP", [[W + "Fire_a", W + "Fire_b", W + "Fire_c"], [W + "Mechanics_a", W + "Mechanics_b", W + "Mechanics_c"],
                                                          [W + "Tail_a", W + "Tail_b", W + "Tail_c"]], "own_shot", 0.5)
    smg_fire_3p = make_cue(smg_audio, "SCUE_SMG_Fire_3P", [[W + "Fire_a", W + "Fire_b", W + "Fire_c"], [W + "Tail_a", W + "Tail_b", W + "Tail_c"]], "other_shot")
    smg_reload = make_cue(smg_audio, "SCUE_SMG_Reload", [[W + "Reload_a"]], "foley")

    SR = "/Game/Weapons/SR96/Pack/Sounds/SR_S96_Sounds/Wavs/S_SR_96_P_"
    SH = "/Game/Weapons/SR96/Pack/Sounds/FPS_Hands_Sounds/Wavs/S_SR_S96_"
    sr_audio = "/Game/Weapons/SR96/Audio"
    shots = [SR + "Shot_Single_%02d" % i for i in range(1, 6)]
    sr_fire_fp = make_cue(sr_audio, "SCUE_SR96_Fire_FP", [shots], "own_shot", 0.5)
    sr_fire_3p = make_cue(sr_audio, "SCUE_SR96_Fire_3P", [shots], "other_shot")
    sr_bolt_open = make_cue(sr_audio, "SCUE_SR96_BoltOpen", [[SR + "Extractor_Open"]], "foley")
    sr_bolt_close = make_cue(sr_audio, "SCUE_SR96_BoltClose", [[SR + "Extractor_Close"]], "foley")
    sr_mag_out = make_cue(sr_audio, "SCUE_SR96_MagOut", [[SR + "Clip_Remove"]], "foley")
    sr_mag_in = make_cue(sr_audio, "SCUE_SR96_MagIn", [[SR + "Clip_Insert"]], "foley")
    sr_reload_hands = make_cue(sr_audio, "SCUE_SR96_ReloadHands", [[SH + "Reload"]], "foley")
    sr_equip = make_cue(sr_audio, "SCUE_SR96_Equip", [["/Game/Weapons/SR96/Pack/Sounds/SR_S96_Sounds/Wavs/S_SR_S96_Equip"]], "foley")
    sr_holster = make_cue(sr_audio, "SCUE_SR96_Holster", [[SH + "Unequip"]], "foley")
    sr_aim_in = make_cue(sr_audio, "SCUE_SR96_AimIn", [[SH + "Aim_Scope"]], "foley")
    sr_aim_out = make_cue(sr_audio, "SCUE_SR96_AimOut", [[SH + "UnAim_Scope"]], "foley")
    dry_fire = load("/Game/Audio/Weapons/SCUE_Rifle_DryFire")
    equip = load("/Game/Audio/Weapons/SCUE_Weapon_Equip")
    log("sound cues: SMG 3, SR96 11")

    # --- spent casings, sniper bullet
    smg_shell_bp, smg_shell = make_blueprint("/Game/Weapons/SMG/Blueprints", "BP_ShellCasing_SMG", unreal.ShooterShellCasing)
    smg_shell.set_editor_property("diameter", 0.8)
    smg_shell.set_editor_property("length", 2.6)
    EAL.save_loaded_asset(smg_shell_bp)
    sr_shell_bp, sr_shell = make_blueprint("/Game/Weapons/SR96/Blueprints", "BP_ShellCasing_SR96", unreal.ShooterShellCasing)
    sr_shell.set_editor_property("diameter", 1.4)
    sr_shell.set_editor_property("length", 8.0)
    EAL.save_loaded_asset(sr_shell_bp)

    bullet_path = "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/BP_ShooterProjectile_Bullet"
    sniper_bp, sniper = make_blueprint("/Game/Variant_Shooter/Blueprints/Pickups/Projectiles", "BP_ShooterProjectile_SniperBullet", generated_class(bullet_path))
    movement = sniper.get_editor_property("projectile_movement")
    movement.set_editor_property("initial_speed", SNIPER_BULLET_SPEED)
    movement.set_editor_property("max_speed", SNIPER_BULLET_SPEED)
    EAL.save_loaded_asset(sniper_bp)
    log("casings SMG and SR96; sniper bullet %.0f cm/s" % SNIPER_BULLET_SPEED)

    # --- first person animation sets
    rifle_set = load("/Game/Variant_Shooter/Anims/FirstPerson/Rifle/DA_FP_Rifle")

    def anim_set(folder, name, values, camera):
        path = "%s/%s" % (folder, name)
        if EAL.does_asset_exist(path):
            data = load(path)
        else:
            factory = unreal.DataAssetFactory()
            factory.set_editor_property("data_asset_class", unreal.ShooterFPAnimSet)
            data = tools.create_asset(name, folder, unreal.ShooterFPAnimSet, factory)
        # slide pose and jump settings of the rifle; no Manny locomotion, sprint pose or support elbow
        for key in ["slide_weapon_offset", "slide_pivot", "slide_weapon_rotation", "slide_procedural_weight", "slide_pose_stiffness", "slide_pose_damping",
                    "air_blend_time", "full_landing_speed", "speed_smoothing", "direction_smoothing"]:
            data.set_editor_property(key, rifle_set.get_editor_property(key))
        data.set_editor_property("view_camera", unreal.Transform(unreal.Vector(*camera["loc"]), unreal.Quat(*camera["quat"]).rotator(), unreal.Vector(1, 1, 1)))
        for key, value in values.items():
            data.set_editor_property(key, load(value) if isinstance(value, str) else value)
        EAL.save_loaded_asset(data)
        return data

    def camera_of(weapon):
        c = check[weapon]
        return {"loc": c["camera"][:3], "quat": c["camera_quat"]}

    A = smg_anims + "/A_FP_SMG_"
    smg_set = anim_set(smg_anims, "DA_FP_SMG", {
        "view_idle": A + "Idle", "view_walk": A + "Walk", "view_sprint": A + "Sprint", "view_aim_idle": A + "AimIdle", "view_aim_walk": A + "AimWalk",
        "view_fire": A + "Fire", "view_aim_fire": A + "AimFire", "view_reload": A + "Reload", "view_equip": A + "Raise", "view_holster": A + "Lower",
        "view_walk_speed": 300.0, "view_sprint_speed": 875.0, "view_fire_weight": 1.0}, camera_of("SMG"))
    B = sr_anims + "/A_FP_SR96_"
    sr_set = anim_set(sr_anims, "DA_FP_SR96", {
        "view_idle": B + "Idle", "view_walk": B + "Walk", "view_sprint": B + "Sprint",
        # no aimed idle in the pack: the last frame of the transition to the scope, held
        "view_aim_idle": B + "AimIn", "view_aim_idle_fixed_time": 100.0,
        "view_aim_in": B + "AimIn", "view_aim_out": B + "AimOut", "view_fire": B + "Fire", "view_aim_fire": B + "AimFire",
        "view_reload": B + "Reload", "view_equip": B + "Equip", "view_holster": B + "Unequip", "view_cycle": B + "Bolt", "view_aim_cycle": B + "AimBolt",
        "view_walk_speed": 300.0, "view_sprint_speed": 875.0, "view_fire_weight": 1.0}, camera_of("SR96"))
    log("anim sets DA_FP_SMG, DA_FP_SR96")

    # --- weapon Blueprints
    base_class = generated_class("/Game/Variant_Shooter/Blueprints/Pickups/BP_ShooterWeaponBase")
    abp_fp = generated_class("/Game/Variant_Shooter/Anims/ABP_FP_Weapon")
    abp_tp = generated_class("/Game/Variant_Shooter/Anims/ABP_TP_Rifle")
    bullet = generated_class(bullet_path)
    sniper_bullet = generated_class("/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/BP_ShooterProjectile_SniperBullet")

    smg_fp_offset = transform(check["SMG"]["weapon_offset_on_hand_r"])
    sr_fp_offset = transform(check["SR96"]["weapon_offset_on_hand_l"])

    specs = {
        "BP_ShooterWeapon_SMG": dict(
            mesh="/Game/Weapons/SMG/Pack/ModernWeapons/GermanSMG/SkeletalMeshes/SK_GermanSMG", anim_set=smg_set,
            fp_socket="hand_r", fp_offset=smg_fp_offset, tp_offset=third_person_offset(A + "Idle", "hand_r", smg_fp_offset),
            parts=[make_part("/Game/Weapons/SMG/Pack/ModernWeapons/GermanSMG/StaticMeshes/GermanSMG_Ironsights", "SightAttachmentPoint")],
            values=dict(SMG, projectile_class=bullet, fire_sound=smg_fire_3p, fire_sound_first_person=smg_fire_fp, empty_sound=dry_fire, equip_sound=equip,
                        holster_sound=equip, reload_weapon_animation=smg_weapon_reload, fire_weapon_animation=smg_weapon_fire,
                        shell_casing_class=smg_shell_bp.generated_class(),
                        reload_sounds=[timed(0.0, smg_reload, 1.0, True)])),
        "BP_ShooterWeapon_SR96": dict(
            mesh="/Game/Weapons/SR96/Pack/Props/SR_S96/SK_SR_96", anim_set=sr_set,
            fp_socket="hand_l", fp_offset=sr_fp_offset, tp_offset=third_person_offset(B + "Idle", "hand_l", sr_fp_offset),
            parts=[make_part("/Game/Weapons/SR96/Pack/Props/SR_S96/SM_Magazine", "MagazineBoneSocket"),
                   make_part("/Game/Weapons/SR96/Pack/Props/SR_S96/SM_Bullets_In_Magazine", "MagazineBoneSocket")],
            values=dict(SR96, projectile_class=sniper_bullet, fire_sound=sr_fire_3p, fire_sound_first_person=sr_fire_fp, empty_sound=dry_fire,
                        equip_sound=sr_equip, holster_sound=sr_holster, aim_start_sound=sr_aim_in, aim_stop_sound=sr_aim_out,
                        reload_weapon_animation=sr_weapon_reload, cycle_weapon_animation=sr_weapon_bolt,
                        shell_casing_class=sr_shell_bp.generated_class(),
                        # times of the pack: hands reload foley 0.062 s, magazine out 0.33 s and in 1.025 s of the weapon
                        # reload (1.833 s, played over Reload Time); bolt opened 0.534 s and closed 0.973 s of 1.467 s
                        reload_sounds=[timed(0.03, sr_reload_hands, 1.0, True), timed(0.18, sr_mag_out), timed(0.56, sr_mag_in)],
                        cycle_sounds=[timed(0.364, sr_bolt_open, 1.0, True), timed(0.663, sr_bolt_close, 1.0, True)])),
    }

    for name, spec in specs.items():
        blueprint, cdo = make_blueprint(WEAPONS_BP, name, base_class)
        mesh = load(spec["mesh"])
        for component_name in ("first_person_mesh", "third_person_mesh"):
            component = cdo.get_editor_property(component_name)
            component.set_editor_property("skeletal_mesh_asset", mesh)
        cdo.set_editor_property("first_person_anim_instance_class", abp_fp)
        cdo.set_editor_property("third_person_anim_instance_class", abp_tp)
        cdo.set_editor_property("first_person_anim_set", spec["anim_set"])
        cdo.set_editor_property("firing_montage", None)
        cdo.set_editor_property("reload_animation", None)
        cdo.set_editor_property("dry_fire_animation", None)
        cdo.set_editor_property("first_person_attach_socket", spec["fp_socket"])
        cdo.set_editor_property("first_person_attach_offset", spec["fp_offset"])
        cdo.set_editor_property("third_person_attach_socket", "HandGrip_R")
        cdo.set_editor_property("third_person_attach_offset", spec["tp_offset"])
        cdo.set_editor_property("attached_parts", spec["parts"])
        feel = cdo.get_editor_property("feel_settings")
        for key, value in spec["values"].pop("feel").items():
            feel.set_editor_property(key, value)
        cdo.set_editor_property("feel_settings", feel)
        for key, value in spec["values"].items():
            cdo.set_editor_property(key, value)
        EAL.save_loaded_asset(blueprint)
        log("%s: %s, anim set %s, attached to %s" % (name, spec["mesh"].split("/")[-1], spec["anim_set"].get_name(), spec["fp_socket"]))


# =====================================================================================================================
# Gameplay values. Docs: docs/LOT11_IMPLEMENTATION_REPORT.md, section "Paramètres des armes"
# Bots have 100 HP, the player 500. Rifle and pistol: 25 damage (bullet at 8000 cm/s)
# =====================================================================================================================

SNIPER_BULLET_SPEED = 40000.0

SMG = dict(
    weapon_name=unreal.Text("MP7 SMG"), damage=19.0, max_range=7000.0, magazine_size=40, reserve_magazines=4,
    # the pack reload lasts 3.73 s, its recorded sound 3.16 s from its start: played at the same pace
    reload_time=3.72, full_auto=True, refire_rate=0.065, equip_time=0.32, holster_time=0.3,
    base_spread=0.8, max_spread=5.0, spread_per_shot=0.18, spread_recovery_rate=9.0, spread_recovery_delay=0.08,
    moving_spread_multiplier=1.6, air_spread_multiplier=3.0, aiming_spread_multiplier=0.45,
    recoil_vertical=0.32, recoil_horizontal=0.28, recoil_horizontal_bias=0.1, aiming_recoil_multiplier=0.75,
    aim_field_of_view=0.0, hide_crosshair_while_aiming=True, first_person_field_of_view=75.0,
    muzzle_socket_name="Fire_FX_Slot", muzzle_offset=5.0, shell_eject_socket_name="None",
    shell_eject_offset=unreal.Vector(-34.0, 1.5, 0.3), shot_loudness=0.9,
    feel=dict(align_sights_when_aiming=False, sight_rear=unreal.Vector(0.0, -7.5, 13.6), sight_front=unreal.Vector(0.0, 19.4, 13.7),
              aim_transition_time=0.16, kick_back=0.7, kick_pitch=0.7, kick_roll=0.9, kick_side=0.15, aim_kick_multiplier=0.5,
              max_kick_accumulation=2.0, equip_drop=0.0, equip_pitch=0.0),
)

SR96 = dict(
    weapon_name=unreal.Text("SR-S96"), damage=110.0, max_range=30000.0, magazine_size=5, reserve_magazines=4,
    reload_time=1.95, full_auto=False, refire_rate=0.2, equip_time=0.8, holster_time=0.6,
    manual_cycle=True, cycle_delay=0.3, cycle_time=1.467, cycle_shell_eject_ratio=0.42,
    base_spread=2.5, max_spread=6.0, spread_per_shot=3.0, spread_recovery_rate=4.0, spread_recovery_delay=0.3,
    moving_spread_multiplier=2.5, air_spread_multiplier=4.0, aiming_spread_multiplier=0.01,
    recoil_vertical=3.2, recoil_horizontal=0.6, recoil_horizontal_bias=0.1, aiming_recoil_multiplier=0.9,
    # zoom levels x4, x7, x10 against a 90 degree view
    aim_field_of_view=28.07, aim_zoom_fields_of_view=[28.07, 16.26, 11.42], aim_field_of_view_while_busy=55.0, scope_overlay=True,
    hide_crosshair_while_aiming=True, first_person_field_of_view=90.0,
    muzzle_socket_name="Muzzle", muzzle_offset=5.0, shell_eject_socket_name="None",
    shell_eject_offset=unreal.Vector(-82.0, 1.5, 3.0), shell_eject_velocity=unreal.Vector(-20.0, 220.0, 80.0), shot_loudness=1.0,
    feel=dict(align_sights_when_aiming=False, sight_rear=unreal.Vector(0.0, 5.0, 17.9), sight_front=unreal.Vector(0.0, 32.0, 17.9),
              aim_transition_time=0.32, kick_back=2.2, kick_pitch=2.5, kick_roll=1.0, kick_side=0.2, aim_kick_multiplier=0.6,
              max_kick_accumulation=1.5, equip_drop=0.0, equip_pitch=0.0),
)

# =====================================================================================================================
# Optimization: the weapon textures of the packs are 4096 px. A first person weapon covers well under 2048 px of a
# 1920 x 1080 screen: their in-game size is limited to 2048 (a quarter of the video memory). The source data is kept:
# Max In-Game Size can be set back to 0 at any time. The arms textures of the packs are not used in game
# =====================================================================================================================

def limit_weapon_textures():
    textures = ["/Game/Weapons/SMG/Pack/ModernWeapons/GermanSMG/Textures/Weapon/MP7A1_%s_%s" % (part, kind) for part in "AB" for kind in ("AO", "COL", "MET", "NRM", "RGS")]
    textures += ["/Game/Weapons/SR96/Pack/Textures/SR_S96_Textures/T_SR_S96_%s" % kind for kind in ("AO_MT_R", "BC", "N")]
    for path in textures:
        texture = load(path)
        texture.set_editor_property("max_texture_size", 2048)
        EAL.save_loaded_asset(texture)
    log("%d weapon textures limited to 2048 px in game" % len(textures))


try:
    setup()
    limit_weapon_textures()
    log("DONE")
except Exception:
    import traceback
    log("FAILED " + traceback.format_exc())
