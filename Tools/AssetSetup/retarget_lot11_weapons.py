"""
Lot 11.3: retargeting of the first person animations of the SMG (Ironbelly German SMG pack) and of the SR96 (SR-S96 pack)
onto the Strike Force arms (UE5 mannequin, SKM_Manny_Simple). Rerunnable: existing assets are updated or replaced.

Three stages, chosen with the environment variable SF_RETARGET_STAGE, StrikeForce editor closed:
    1. adapt    : SR96 only, copies of the pack animations without the root track (see "strip_root" below)
    2. retarget : IK Rigs, IK Retargeters and batch retarget. Needs the full editor (the batch operation uses the editor
                  UI and crashes in a commandlet); the adapted copies must have been saved by an earlier run
    3. hands    : exact placement of the hands (see "Hands pass" below). Commandlet or editor, after the C++ is built
Command for stages 1 and 2 (the editor quits when the script is done):
    UnrealEditor.exe StrikeForce.uproject -ExecutePythonScript="<absolute path>/Tools/AssetSetup/retarget_lot11_weapons.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nosplash
Stage 3:
    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/retarget_lot11_weapons.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
SF_RETARGET_ONLY=<names, comma separated> limits a run to some animations (e.g. A_FP_SR96_Idle).
Check the result with Tools/AssetSetup/check_lot11_retarget.py.

What it makes, in /Game/Weapons/Shared/Retarget:
- IK_SF_Ironbelly_Arms, IK_SF_SR96_Hands: IK Rigs of the two pack arms (UE4 mannequin skeletons), retarget chains only;
- IK_SF_Manny_FP: IK Rig of the Strike Force arms, retarget chains and a full body IK solver (hands and feet goals);
- RTG_SF_Ironbelly_To_Manny, RTG_SF_SR96_To_Manny: IK Retargeters. Bone rotations are copied chain by chain (arms,
  fingers, spine), the hands are driven toward the pack hands by IK (Blend To Source = 1). No root motion.
Then it retargets only the animations the game plays into /Game/Weapons/<Weapon>/Animations (A_FP_SMG_*, A_FP_SR96_*).
The pack animations are not modified. The retargeted copies have no notifies: the game plays the sounds itself
(Reload Sounds of the weapon), so nothing can play twice.
"""
import unreal, math, os

EAL = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
RIG_FOLDER = "/Game/Weapons/Shared/Retarget"
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
ONLY = [n for n in os.environ.get("SF_RETARGET_ONLY", "").split(",") if n]
STAGE = os.environ.get("SF_RETARGET_STAGE", "retarget")


def log(text):
    unreal.log_warning("[retarget_lot11] " + text)


SETS = {
    "SMG": {
        "source_rig": ("IK_SF_Ironbelly_Arms", "/Game/Weapons/SMG/Pack/FirstPersonArms/zShared/SkeletalMeshes/SK_Arms"),
        "retargeter": "RTG_SF_Ironbelly_To_Manny",
        "folder": "/Game/Weapons/SMG/Animations",
        # pack animation -> retargeted name
        "anims": {
            "/Game/Weapons/SMG/Pack/FirstPersonArms/GermanSMG/AnimSequences/AS_GermanSMG_%s_Arms" % key: "A_FP_SMG_%s" % name
            for key, name in [("Idle", "Idle"), ("IdleADS", "AimIdle"), ("Walk", "Walk"), ("WalkADS", "AimWalk"), ("Sprint", "Sprint"),
                              ("Fire", "Fire"), ("FireADS", "AimFire"), ("Reload", "Reload"), ("Raise", "Raise"), ("Lower", "Lower")]
        },
    },
    "SR96": {
        "source_rig": ("IK_SF_SR96_Hands", "/Game/Weapons/SR96/Pack/Props/FPS_Hands/SK_FPS_Hands"),
        "retargeter": "RTG_SF_SR96_To_Manny",
        "folder": "/Game/Weapons/SR96/Animations",
        # the SR-S96 animations turn their root bone by -90 degrees (the body faces +X instead of +Y; the pack camera is
        # the head socket, so it doesn't show there). Retargeted as they are, the mannequin ends twisted and the hands
        # about 20 cm off. They are retargeted from adapted copies without the root track (Animations/Source): same
        # motion, body facing +Y like the mannequin
        "strip_root": True,
        "anims": {
            "/Game/Weapons/SR96/Pack/Animations/FPS_Hands_Animations/AS_Hands_SR_S96_%s" % key: "A_FP_SR96_%s" % name
            for key, name in [("Idle_Standing", "Idle"), ("Walking", "Walk"), ("Running", "Sprint"), ("Aim_Scope", "AimIn"), ("UnAim", "AimOut"),
                              ("Aim_Shoot", "AimFire"), ("Shooting", "Fire"), ("Bolt_Chamber", "Bolt"), ("Aimed_Bolt_Chamber", "AimBolt"),
                              ("RELOAD", "Reload"), ("Equip", "Equip"), ("Unequip", "Unequip")]
        },
    },
}


def make_rig(name, mesh_path, full_body_ik):
    path = "%s/%s" % (RIG_FOLDER, name)
    rig = unreal.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, RIG_FOLDER, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    controller = unreal.IKRigController.get_controller(rig)
    controller.set_skeletal_mesh(unreal.load_asset(mesh_path))
    # the UE4 and UE5 mannequins are recognized: spine, neck, head, clavicles, arms, fingers, legs
    controller.apply_auto_generated_retarget_definition()
    if full_body_ik and controller.get_num_solvers() == 0:
        controller.apply_auto_fbik()
    EAL.save_loaded_asset(rig)
    return rig


def make_retargeter(name, source_rig, target_rig):
    path = "%s/%s" % (RIG_FOLDER, name)
    retargeter = unreal.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, RIG_FOLDER, unreal.IKRetargeter, unreal.IKRetargetFactory())
    controller = unreal.IKRetargeterController.get_controller(retargeter)
    controller.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, source_rig)
    controller.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, target_rig)
    controller.remove_all_ops()
    controller.add_default_ops()
    controller.auto_map_chains(unreal.AutoMapChainType.EXACT, True)
    # the target retarget pose takes the directions of the source bones: rotations copy as they are
    controller.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET)

    for index in range(controller.get_num_retarget_ops()):
        op = controller.get_op_controller(index)
        settings = op.get_settings()
        if type(settings).__name__ == "IKRetargetRootMotionOpSettings":
            # first person arms: no root motion
            controller.set_retarget_op_enabled(index, False)
            continue
        if type(settings).__name__ != "IKRetargetIKChainsOpSettings":
            continue
        chains = []
        for chain in settings.chains_to_retarget:
            if str(chain.target_chain_name) in ("LeftArm", "RightArm"):
                # the hands toward where the pack puts them, relative to the camera of the animations
                chain.enable_ik = True
                chain.blend_to_source = 1.0
                chain.blend_to_source_translation = 1.0
                chain.blend_to_source_rotation = 0.0
                chain.blend_to_source_weights = unreal.Vector(1.0, 1.0, 1.0)
            else:
                # first person arms: the legs never show
                chain.enable_ik = False
            chains.append(chain)
        settings.chains_to_retarget = chains
        op.set_settings(settings)
    EAL.save_loaded_asset(retargeter)
    return retargeter


def delete_if_exists(path):
    """Deletes an asset. The animation controller can report a binding message as a Python error during the delete"""
    if EAL.does_asset_exist(path):
        try:
            EAL.delete_asset(path)
        except Exception as error:
            log("delete %s reported: %s" % (path, str(error)[:160]))
    return not EAL.does_asset_exist(path)


def strip_notifies(sequence):
    for track in unreal.AnimationLibrary.get_animation_notify_track_names(sequence):
        unreal.AnimationLibrary.remove_animation_notify_events_by_track(sequence, track)


# =====================================================================================================================
# Hands pass (stage "hands"). The IK of the retargeter leaves the hands up to a few cm from where the pack puts them
# (SR96: 3 to 7 cm, the right elbow bent the other way). Each arm of the retargeted animation is solved again, frame by
# frame, with a two bone IK: the hand goes exactly to the pack hand (same component space: both skeletons stand on the
# same root), the elbow toward the pack elbow. The hand takes the rotation of the pack hand, with the constant offset
# between the two skeletons measured on the first frame of the idle (the retargeted hand rotation drifts by up to 20
# degrees, and each hand carries a weapon); fingers, twist bones and spine stay as retargeted. A hand out of reach of the mannequin arm makes the
# clavicle turn the shoulder toward it first. Keys are written at 30 frames per second.
# =====================================================================================================================
P = unreal.AnimPoseExtensions
WORLD = unreal.AnimPoseSpaces.WORLD
FRAME_RATE = 30
BRANCH = {}


def conjugate(q):
    """Inverse of a unit quaternion"""
    return unreal.Quat(-q.x, -q.y, -q.z, q.w)


def find_between(a, b):
    """Shortest rotation taking direction a to direction b"""
    a, b = a.normal(), b.normal()
    axis = a.cross(b)
    dot = max(-1.0, min(1.0, a.dot(b)))
    if axis.length() < 1e-8:
        return unreal.Quat()
    axis, half = axis.normal(), 0.5 * math.acos(dot)
    return unreal.Quat(axis.x * math.sin(half), axis.y * math.sin(half), axis.z * math.sin(half), math.cos(half))


def rotate_branch(cs, root, pivot, q):
    """Rotates a bone and all its descendants around a point (component space)"""
    for bone in BRANCH[root]:
        t = cs[bone]
        cs[bone] = unreal.Transform(pivot + q.rotate_vector(t.translation - pivot), (q * t.rotation).rotator(), t.scale3d)


def solve_arm(cs, side, target, pole, hand_rotation):
    """Two bone IK of upperarm / lowerarm / hand in the component space pose cs (modified): the hand to target, with the
    given rotation, the elbow toward pole"""
    upper, lower, hand, clavicle = "upperarm_" + side, "lowerarm_" + side, "hand_" + side, "clavicle_" + side
    a = (cs[lower].translation - cs[upper].translation).length()
    b = (cs[hand].translation - cs[lower].translation).length()
    reach = a + b - 0.05
    excess = (target - cs[upper].translation).length() - reach
    turn = 0.0
    if excess > 0.0:
        pivot, shoulder = cs[clavicle].translation, cs[upper].translation
        q = find_between(shoulder - pivot, shoulder + (target - shoulder).normal() * excess - pivot)
        turn = math.degrees(q.get_angle())
        rotate_branch(cs, clavicle, pivot, q)
    upper_p = cs[upper].translation
    to_target = target - upper_p
    d = min(to_target.length(), reach)
    direction = to_target.normal()
    cos_a = max(-1.0, min(1.0, (a * a + d * d - b * b) / (2.0 * a * d)))
    side_dir = (pole - upper_p) - direction * (pole - upper_p).dot(direction)
    if side_dir.length() < 1e-4:
        current = cs[lower].translation - upper_p
        side_dir = current - direction * current.dot(direction)
    side_dir = side_dir.normal()
    elbow = upper_p + (direction * cos_a + side_dir * math.sqrt(max(0.0, 1.0 - cos_a * cos_a))) * a
    # upper arm toward the elbow, then the forearm toward the hand. The children follow
    rotate_branch(cs, upper, upper_p, find_between(cs[lower].translation - upper_p, elbow - upper_p))
    lower_p = cs[lower].translation
    rotate_branch(cs, lower, lower_p, find_between(cs[hand].translation - lower_p, upper_p + direction * d - lower_p))
    # the hand takes its rotation; the fingers follow it
    rotate_branch(cs, hand, cs[hand].translation, hand_rotation * conjugate(cs[hand].rotation))
    return max(0.0, excess), turn


def fix_hands(sequence, source, name, manny, rotation_offsets):
    length = sequence.get_play_length()
    keys = max(2, int(round(length * FRAME_RATE)) + 1)
    options = unreal.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", manny)
    ref = P.get_reference_pose(manny.skeleton)
    names = [str(n) for n in P.get_bone_names(ref)]
    parents = {}
    for n in names:
        path = [str(b) for b in unreal.AnimationLibrary.find_bone_path_to_root(sequence, n)]
        parents[n] = path[1] if len(path) > 1 else None
    if not BRANCH:
        for root in [part + s for s in ("_l", "_r") for part in ("clavicle", "upperarm", "lowerarm", "hand")]:
            branch = [root]
            for n in names:
                if parents.get(n) in branch:
                    branch.append(n)
            BRANCH[root] = branch
    tracks = {n: [] for n in names}
    worst_excess, worst_turn = 0.0, 0.0
    source_options = unreal.AnimPoseEvaluationOptions()
    for k in range(keys):
        t = min(length, k / float(FRAME_RATE))
        target_pose = P.get_anim_pose_at_time(sequence, t, options)
        source_pose = P.get_anim_pose_at_time(source, min(t, source.get_play_length()), source_options)
        cs = {n: P.get_bone_pose(target_pose, n, WORLD) for n in names}
        for side in ("r", "l"):
            source_hand = P.get_bone_pose(source_pose, "hand_" + side, WORLD)
            hand_rotation = (rotation_offsets[side] * unreal.Transform(rotation=source_hand.rotation.rotator())).rotation
            excess, turn = solve_arm(cs, side, source_hand.translation, P.get_bone_pose(source_pose, "lowerarm_" + side, WORLD).translation, hand_rotation)
            worst_excess, worst_turn = max(worst_excess, excess), max(worst_turn, turn)
        for n in names:
            parent = parents[n]
            tracks[n].append(cs[n] * cs[parent].inverse() if parent in cs else cs[n])
    flat = []
    for n in names:
        flat.extend(tracks[n])
    # written into a new sequence: the retargeted ones keep the frame rate of the pack (59.5 frames per second for the
    # SMG), which the keys at 30 frames per second can't replace in place
    path = sequence.get_path_name().split(".")[0]
    folder, asset_name = path.rsplit("/", 1)
    temporary = "%s/%s_Hands" % (folder, asset_name)
    delete_if_exists(temporary)
    factory = unreal.AnimSequenceFactory()
    factory.set_editor_property("target_skeleton", manny.skeleton)
    factory.set_editor_property("preview_skeletal_mesh", manny)
    fixed = tools.create_asset(asset_name + "_Hands", folder, unreal.AnimSequence, factory)
    ok = unreal.ShooterAnimationEditorLibrary.write_animation_keys(fixed, FRAME_RATE, keys, [unreal.Name(n) for n in names], flat)
    EAL.save_loaded_asset(fixed)
    if ok and delete_if_exists(path) and EAL.rename_asset(temporary, path):
        EAL.save_asset(path)
    else:
        log("%s: could not replace the sequence" % name)
        ok = False
    log("%s: hands solved on %d keys (out of reach by up to %.2f cm, clavicle turned up to %.1f deg), written=%s" % (name, keys, worst_excess, worst_turn, ok))


def hand_rotation_offsets(config, manny):
    """Rotation of each mannequin hand relative to the pack hand, on the first frame of the first animation (the idle)"""
    source_path, name = list(config["anims"].items())[0]
    if config.get("strip_root"):
        source_path = "%s/Source/%s_NoRoot" % (config["folder"], source_path.split("/")[-1])
    options = unreal.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", manny)
    target_pose = P.get_anim_pose_at_time(unreal.load_asset("%s/%s" % (config["folder"], name)), 0.0, options)
    source_pose = P.get_anim_pose_at_time(unreal.load_asset(source_path), 0.0, unreal.AnimPoseEvaluationOptions())
    offsets = {}
    for side in ("r", "l"):
        target = unreal.Transform(rotation=P.get_bone_pose(target_pose, "hand_" + side, WORLD).rotation.rotator())
        source = unreal.Transform(rotation=P.get_bone_pose(source_pose, "hand_" + side, WORLD).rotation.rotator())
        offsets[side] = target * source.inverse()
    return offsets


# =====================================================================================================================

manny = unreal.load_asset(MANNY)
target_rig = make_rig("IK_SF_Manny_FP", MANNY, True) if STAGE == "retarget" else None

for weapon, config in SETS.items():
    rig_name, source_mesh_path = config["source_rig"]
    source_mesh = unreal.load_asset(source_mesh_path)
    retargeter = None
    if STAGE == "retarget":
        retargeter = make_retargeter(config["retargeter"], make_rig(rig_name, source_mesh_path, False), target_rig)
    folder = config["folder"]
    rotation_offsets = None

    for source_path, new_name in config["anims"].items():
        if ONLY and new_name not in ONLY:
            continue
        destination = "%s/%s" % (folder, new_name)
        if config.get("strip_root"):
            adapted = "%s/Source/%s_NoRoot" % (folder, source_path.split("/")[-1])
            if STAGE == "adapt":
                delete_if_exists(adapted)
                EAL.duplicate_asset(source_path, adapted)
                adapted_sequence = unreal.load_asset(adapted)
                unreal.AnimationLibrary.remove_bone_animation(adapted_sequence, "root", False, True)
                strip_notifies(adapted_sequence)
                EAL.save_loaded_asset(adapted_sequence)
                log("%s -> %s" % (source_path.split("/")[-1], adapted))
            source_path = adapted
        if STAGE == "adapt":
            continue
        if STAGE == "hands":
            if rotation_offsets is None:
                rotation_offsets = hand_rotation_offsets(config, manny)
            fix_hands(unreal.load_asset(destination), unreal.load_asset(source_path), new_name, manny, rotation_offsets)
            continue

        if not delete_if_exists(destination):
            log("%s: could not replace %s" % (new_name, destination))
            continue
        data = EAL.find_asset_data(source_path)
        # the batch operation duplicates into /Game. Some messages of the animation controller (target bones without a
        # source track, e.g. center_of_mass) are reported as Python errors although the retarget completes: the result
        # is checked below by its presence and by Tools/AssetSetup/check_lot11_retarget.py
        created = "/Game/%s_SFRT" % source_path.split("/")[-1]
        try:
            results = unreal.IKRetargetBatchOperation.duplicate_and_retarget([data], source_mesh, manny, retargeter, "", "", "", "_SFRT", False)
            if results:
                created = str(results[0].package_name)
        except Exception as error:
            log("%s: batch retarget reported: %s" % (source_path.split("/")[-1], str(error)[:200]))
        if not EAL.does_asset_exist(created):
            log("%s: retarget FAILED" % source_path)
            continue
        if not EAL.rename_asset(created, destination):
            log("%s: could not move %s to %s" % (source_path, created, destination))
            continue
        sequence = unreal.load_asset(destination)
        strip_notifies(sequence)
        EAL.save_loaded_asset(sequence)
        log("%s -> %s (%.3f s)" % (source_path.split("/")[-1], destination, sequence.get_play_length()))

log("done (stage %s)" % STAGE)
