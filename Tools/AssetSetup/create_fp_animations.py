"""
Lot 8: first person arms animation assets of Strike Force. Rerunnable: existing assets are updated, never duplicated.

Run with the Unreal Python API (editor or commandlet), after compiling the C++ module:
    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="Tools/AssetSetup/create_fp_animations.py"

What it makes, in /Game/Variant_Shooter/Anims/FirstPerson:
- additive copies of the Manny rifle and pistol animations (walk, jog, idle, jump), each holding the difference from the
  idle pose of its weapon. The Manny originals are not modified;
- BS_FP_<Weapon>_Locomotion: additive 2D blend spaces, direction x speed, with the walk at about 300 cm/s and the run at
  600 cm/s, the speeds the motion capture was recorded at;
- DA_FP_<Weapon>: the UShooterFPAnimSet of each weapon (animations and settings);
- ABP_FP_ArmsLayer: Anim Blueprint of UShooterFPArmsAnimInstance, Input Pose -> Output Pose, the post process layer of the
  first person arms.
Then it assigns the sets to BP_ShooterWeapon_Rifle / BP_ShooterWeapon_Pistol and the layer to BP_ShooterCharacter.
"""
import unreal

ANIMS = "/Game/Characters/Mannequins/Anims"
OUT = "/Game/Variant_Shooter/Anims/FirstPerson"
SKELETON = "/Game/Characters/Mannequins/Meshes/SK_Mannequin"

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
log_lines = []


def log(text):
    log_lines.append(text)
    # warning level: shown in the commandlet output
    unreal.log_warning("[create_fp_animations] " + text)


# Direction of each Manny locomotion clip relative to the view, in degrees (right is positive)
DIRECTIONS = {"Fwd": 0.0, "Fwd_Right": 45.0, "Right": 90.0, "Bwd_Right": 135.0, "Bwd": 180.0, "Bwd_Left": -135.0, "Left": -90.0, "Fwd_Left": -45.0}

WEAPONS = {
    "Rifle": {
        "idle": ANIMS + "/Rifle/MF_Rifle_Idle_ADS",
        "walk": ANIMS + "/Rifle/Walk/MF_Rifle_Walk_{}",
        "jog": ANIMS + "/Rifle/Jog/MF_Rifle_Jog_{}",
        "jump_start": ANIMS + "/Rifle/Jump/MM_Rifle_Jump_Start",
        "in_air": ANIMS + "/Rifle/Jump/MM_Rifle_Jump_Fall_Loop",
        # already an additive clip made for landing: used as is
        "land": ANIMS + "/Rifle/Jump/MM_Rifle_Jump_RecoveryAdditive",
        "weapon_bp": "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle",
        "set": {"sprint_weapon_offset": unreal.Vector(-2.0, -2.0, -6.0), "sprint_weapon_rotation": unreal.Rotator(roll=-24.0, pitch=-22.0, yaw=-26.0), "sprint_pivot": unreal.Vector(14.0, 0.0, 6.0)},
    },
    "Pistol": {
        "idle": ANIMS + "/Pistol/MF_Pistol_Idle_ADS",
        "walk": ANIMS + "/Pistol/Walk/MF_Pistol_Walk_{}",
        "jog": ANIMS + "/Pistol/Jog/MF_Pistol_Jog_{}",
        "jump_start": ANIMS + "/Pistol/Jump/MM_Pistol_Jump_Start",
        "in_air": ANIMS + "/Pistol/Jump/MM_Pistol_Jump_Fall_Loop",
        "land": ANIMS + "/Pistol/Jump/MM_Pistol_Jump_RecoveryAdditive",
        "weapon_bp": "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Pistol",
        # the pistol is carried close and low, muzzle down, without turning across the body
        "set": {"sprint_weapon_offset": unreal.Vector(-2.0, -1.0, -4.0), "sprint_weapon_rotation": unreal.Rotator(roll=-22.0, pitch=-14.0, yaw=0.0), "sprint_pivot": unreal.Vector(0.0, 0.0, 0.0),
                # the pistol jog swings the arms more than the rifle jog: lower weights for the same motion on screen
                "walk_weight": 0.25, "run_weight": 0.1, "sprint_locomotion_weight": 0.15},
    },
}

WALK_SPEED = 300.0
RUN_SPEED = 600.0


def make_additive(source_path, folder, name, base):
    """
    Additive copy of a Manny clip, local space (each bone relative to its parent), relative to its own first frame.
    Only the motion of the clip is kept: the third person stance differs between clips (the jog carries the rifle low,
    the idle shoulders it), and that difference would swing the weapon out of the first person view
    """
    path = "%s/%s" % (folder, name)
    if not assets.does_asset_exist(path):
        if not assets.duplicate_asset(source_path, path):
            raise RuntimeError("could not duplicate %s" % source_path)
    sequence = unreal.load_asset(path)
    # local space: the arms motion relative to the torso stays separate from the torso twist, which is scaled down (Torso Weight)
    sequence.set_editor_property("additive_anim_type", unreal.AdditiveAnimationType.AAT_LOCAL_SPACE_BASE)
    sequence.set_editor_property("ref_pose_type", unreal.AdditiveBasePoseType.ABPT_LOCAL_ANIM_FRAME)
    sequence.set_editor_property("ref_pose_seq", None)
    sequence.set_editor_property("ref_frame_index", 0)
    assets.save_loaded_asset(sequence)
    return sequence


def make_blend_space(folder, name, samples):
    path = "%s/%s" % (folder, name)
    blend_space = unreal.load_asset(path) if assets.does_asset_exist(path) else None
    if not blend_space:
        factory = unreal.BlendSpaceFactoryNew()
        factory.set_editor_property("target_skeleton", unreal.load_asset(SKELETON))
        blend_space = tools.create_asset(name, folder, unreal.BlendSpace, factory)
    entries = []
    for animation, direction, speed in samples:
        entry = unreal.ShooterBlendSpaceSample()
        entry.animation = animation
        entry.direction = direction
        entry.speed = speed
        entries.append(entry)
    ok = unreal.ShooterAnimationEditorLibrary.setup_locomotion_blend_space(blend_space, entries, RUN_SPEED, 8, 4)
    # direction changes blend over about a fifth of a second rather than snapping
    blend_space.set_editor_property("target_weight_interpolation_speed_per_sec", 5.0)
    assets.save_loaded_asset(blend_space)
    count = unreal.ShooterAnimationEditorLibrary.get_blend_space_sample_count(blend_space)
    log("%s: %d samples (%s)" % (name, count, "ok" if ok and count == len(samples) else "PROBLEM"))
    return blend_space


def make_anim_set(folder, name, values):
    path = "%s/%s" % (folder, name)
    anim_set = unreal.load_asset(path) if assets.does_asset_exist(path) else None
    if not anim_set:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.ShooterFPAnimSet)
        anim_set = tools.create_asset(name, folder, unreal.ShooterFPAnimSet, factory)
    for key, value in values.items():
        anim_set.set_editor_property(key, value)
    assets.save_loaded_asset(anim_set)
    return anim_set


def set_default(blueprint_path, prop, value):
    blueprint = unreal.load_asset(blueprint_path)
    default = unreal.get_default_object(blueprint.generated_class())
    default.set_editor_property(prop, value)
    assets.save_loaded_asset(blueprint)
    log("%s.%s = %s" % (blueprint_path.split("/")[-1], prop, value.get_name() if value else None))


for weapon, config in WEAPONS.items():
    folder = "%s/%s" % (OUT, weapon)
    base = unreal.load_asset(config["idle"])
    idle = make_additive(config["idle"], folder, "A_FP_%s_Idle_Add" % weapon, base)

    samples = [(idle, direction, 0.0) for direction in (-180.0, -90.0, 0.0, 90.0, 180.0)]
    for gait, speed in (("walk", WALK_SPEED), ("jog", RUN_SPEED)):
        for suffix, direction in DIRECTIONS.items():
            source = config[gait].format(suffix)
            if not assets.does_asset_exist(source):
                log("missing %s" % source)
                continue
            clip = make_additive(source, folder, "A_FP_%s_%s_%s_Add" % (weapon, gait.capitalize(), suffix), base)
            samples.append((clip, direction, speed))
            # backward is both ends of the wrapped direction axis
            if suffix == "Bwd":
                samples.append((clip, -180.0, speed))

    locomotion = make_blend_space(folder, "BS_FP_%s_Locomotion" % weapon, samples)
    jump_start = make_additive(config["jump_start"], folder, "A_FP_%s_JumpStart_Add" % weapon, base)
    in_air = make_additive(config["in_air"], folder, "A_FP_%s_InAir_Add" % weapon, base)
    land = unreal.load_asset(config["land"])

    values = {"locomotion": locomotion, "locomotion_max_speed": RUN_SPEED, "jump_start": jump_start, "air_loop": in_air, "land": land}
    values.update(config["set"])
    anim_set = make_anim_set(folder, "DA_FP_%s" % weapon, values)
    set_default(config["weapon_bp"], "first_person_anim_set", anim_set)

# the arms layer: Anim Blueprint of the C++ class, Input Pose -> Output Pose
layer_path = OUT + "/ABP_FP_ArmsLayer"
layer = unreal.load_asset(layer_path) if assets.does_asset_exist(layer_path) else None
if not layer:
    factory = unreal.AnimBlueprintFactory()
    factory.set_editor_property("target_skeleton", unreal.load_asset(SKELETON))
    factory.set_editor_property("parent_class", unreal.ShooterFPArmsAnimInstance)
    layer = tools.create_asset("ABP_FP_ArmsLayer", OUT, unreal.AnimBlueprint, factory)
compiled = unreal.ShooterAnimationEditorLibrary.setup_input_pose_anim_blueprint(layer)
assets.save_loaded_asset(layer)
log("ABP_FP_ArmsLayer compiled: %s" % compiled)
set_default("/Game/Variant_Shooter/Blueprints/BP_ShooterCharacter", "first_person_arms_anim_class", layer.generated_class())

log("done")
