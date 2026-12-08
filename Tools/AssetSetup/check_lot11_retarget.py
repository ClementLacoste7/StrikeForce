"""
Lot 11.3: checks the retargeted first person animations against the pack animations, frame by frame, and measures the
values the game needs (camera of the animations, place of the weapon on its hand). Read only: saves nothing.

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/check_lot11_retarget.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi

Writes Saved/Lot11/retarget_check.json:
- for each animation: largest distance between the pack hand and the retargeted hand (component space, both skeletons
  share the root), largest drift of the weapon on the hand that carries it, distance of the elbows;
- camera of the animations (component space) and weapon offset on the carrying hand of the mannequin.
"""
import unreal, json, os, math

P = unreal.AnimPoseExtensions
WORLD = unreal.AnimPoseSpaces.WORLD
OPTIONS = unreal.AnimPoseEvaluationOptions()
MANNY = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")


def pose_at(anim, time, mesh=None):
    options = unreal.AnimPoseEvaluationOptions()
    if mesh:
        options.set_editor_property("optional_skeletal_mesh", mesh)
    return P.get_anim_pose_at_time(anim, time, options)


def cs(pose, bone):
    return P.get_bone_pose(pose, bone, WORLD)


def as_list(transform):
    l, r = transform.translation, transform.rotation.rotator()
    return [round(l.x, 3), round(l.y, 3), round(l.z, 3), round(r.pitch, 3), round(r.yaw, 3), round(r.roll, 3)]


def angle(a, b):
    return math.degrees(a.angular_distance(b))


def socket(mesh_path, name):
    mesh = unreal.load_asset(mesh_path)
    s = mesh.find_socket(name)
    return str(s.bone_name), s.get_socket_local_transform()


SMG_PACK = "/Game/Weapons/SMG/Pack/FirstPersonArms/GermanSMG/AnimSequences/AS_GermanSMG_%s_Arms"
# the SR96 animations are retargeted from adapted copies without the root track (retarget_lot11_weapons.py, strip_root)
SR_PACK = "/Game/Weapons/SR96/Animations/Source/AS_Hands_SR_S96_%s_NoRoot"
SETS = {
    "SMG": {
        "mesh": "/Game/Weapons/SMG/Pack/FirstPersonArms/zShared/SkeletalMeshes/SK_Arms",
        "weapon_socket": "WeaponSocket_RH", "carrier": "hand_r",
        # demo character: the arms mesh is a child of the camera
        "camera": unreal.Transform(unreal.Vector(-10.072, -0.33, -163.585), unreal.Rotator(roll=2.258, pitch=0.0, yaw=-90.0), unreal.Vector(1, 1, 1)).inverse(),
        "pairs": [(SMG_PACK % a, "/Game/Weapons/SMG/Animations/A_FP_SMG_" + b) for a, b in
                  [("Idle", "Idle"), ("IdleADS", "AimIdle"), ("Walk", "Walk"), ("WalkADS", "AimWalk"), ("Sprint", "Sprint"), ("Fire", "Fire"),
                   ("FireADS", "AimFire"), ("Reload", "Reload"), ("Raise", "Raise"), ("Lower", "Lower")]],
    },
    "SR96": {
        "mesh": "/Game/Weapons/SR96/Pack/Props/FPS_Hands/SK_FPS_Hands",
        "weapon_socket": "GripPoint", "carrier": "hand_l",
        "camera_socket": "headSocket",
        "pairs": [(SR_PACK % a, "/Game/Weapons/SR96/Animations/A_FP_SR96_" + b) for a, b in
                  [("Idle_Standing", "Idle"), ("Walking", "Walk"), ("Running", "Sprint"), ("Aim_Scope", "AimIn"), ("UnAim", "AimOut"),
                   ("Aim_Shoot", "AimFire"), ("Shooting", "Fire"), ("Bolt_Chamber", "Bolt"), ("Aimed_Bolt_Chamber", "AimBolt"),
                   ("RELOAD", "Reload"), ("Equip", "Equip"), ("Unequip", "Unequip")]],
    },
}

out = {}
for weapon, config in SETS.items():
    socket_bone, socket_local = socket(config["mesh"], config["weapon_socket"])
    carrier = config["carrier"]
    result = {"weapon_socket_bone": socket_bone, "anims": {}}
    offsets = []
    for source_path, target_path in config["pairs"]:
        source, target = unreal.load_asset(source_path), unreal.load_asset(target_path)
        length = source.get_play_length()
        steps = max(2, int(length * 30) + 1)
        worst = {"hand_r": 0.0, "hand_l": 0.0, "lowerarm_r": 0.0, "lowerarm_l": 0.0, "weapon_drift": 0.0, "weapon_drift_deg": 0.0}
        first_offset = None
        for i in range(steps):
            t = min(length, i / 30.0)
            sp, tp = pose_at(source, t), pose_at(target, t, MANNY)
            for bone in ("hand_r", "hand_l", "lowerarm_r", "lowerarm_l"):
                worst[bone] = max(worst[bone], (cs(sp, bone).translation - cs(tp, bone).translation).length())
            # weapon transform in the pack, relative to the mannequin hand that carries it
            weapon_pose = socket_local * cs(sp, socket_bone)
            offset = weapon_pose * cs(tp, carrier).inverse()
            if first_offset is None:
                first_offset = offset
            worst["weapon_drift"] = max(worst["weapon_drift"], (offset.translation - first_offset.translation).length())
            worst["weapon_drift_deg"] = max(worst["weapon_drift_deg"], angle(offset.rotation, first_offset.rotation))
        offsets.append(first_offset)
        result["anims"][target_path.split("/")[-1]] = {k: round(v, 3) for k, v in worst.items()}
        result["anims"][target_path.split("/")[-1]]["length"] = round(length, 4)
    result["weapon_offset_on_" + carrier] = as_list(offsets[0])
    result["weapon_offset_spread_cm"] = round(max((o.translation - offsets[0].translation).length() for o in offsets), 3)
    if "camera" in config:
        camera = config["camera"]
    else:
        mesh = unreal.load_asset(config["mesh"])
        bone, local = socket(config["mesh"], config["camera_socket"])
        camera = local * cs(pose_at(unreal.load_asset(config["pairs"][0][0]), 0.0), bone)
    result["camera"] = as_list(camera)
    result["camera_quat"] = [camera.rotation.x, camera.rotation.y, camera.rotation.z, camera.rotation.w]
    # the weapon in the view at the hip idle: where the pack shows it
    idle = pose_at(unreal.load_asset(config["pairs"][0][0]), 0.0)
    result["weapon_in_view_idle"] = as_list((socket_local * cs(idle, socket_bone)) * camera.inverse())
    out[weapon] = result

folder = unreal.Paths.project_saved_dir() + "Lot11"
os.makedirs(folder, exist_ok=True)
json.dump(out, open(folder + "/retarget_check.json", "w"), indent=1)
unreal.log_warning("[check_lot11_retarget] written " + folder + "/retarget_check.json")
