# Strike Force - Lot 22: writes on each weapon Blueprint where its attachments go (full editor,
# Tools/Automation/run_editor.ps1).
#
# Reads the measures of the weapons (measure.json of measure_lot22_weapons.py) and the places found on their silhouettes
# (mounts.json of weapon_mounts.py), and sets on the Blueprint of each primary weapon:
#   SightMount       base of the reflex sight, in the space of the first person mesh: X along the barrel, Z up
#   GripMount        top of the grip, under the handguard, same axes
#   SuppressorMount  rear face of the suppressor on the muzzle socket, turned so that its X runs along the barrel
#   bHasAttachmentMounts
# The pistol takes no attachment. Order of the tools:
#   run_editor measure_lot22_weapons.py, python weapon_mounts.py <folder>, run_editor setup_lot22_weapons.py
# Environment: SF_REPORT, SF_MEASURE_OUT (folder of the measures, default Saved/Lot22/weapons), SF_MOUNT_ONLY (names)
import json
import os
import traceback

import unreal

OUT = os.environ.get("SF_MEASURE_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "weapons"))
REPORT = os.environ.get("SF_REPORT", os.path.join(OUT, "setup.txt"))
ONLY = [n for n in os.environ.get("SF_MOUNT_ONLY", "").split(",") if n]
WEAPONS = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
PRIMARY = ["Rifle", "AK47", "AKS", "SMG", "SR96"]
# distance between the eye and the rear sight when aiming (cm). The Kalashnikovs had 36 and 28 cm: the eye stood behind the
# receiver, whose rear end filled the middle of the view
AIM_EYE = {"AK47": 14.0, "AKS": 14.0}
eal = unreal.EditorAssetLibrary
ml = unreal.MathLibrary
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot22Mounts] " + str(text))


def V(values):
    return unreal.Vector(values[0], values[1], values[2])


def describe(transform):
    r = transform.rotation.rotator()
    t = transform.translation
    return "at %.2f %.2f %.2f, pitch %.1f yaw %.1f roll %.1f" % (t.x, t.y, t.z, r.pitch, r.yaw, r.roll)


def main():
    measures = {m["name"]: m for m in json.load(open(os.path.join(OUT, "measure.json"), encoding="utf-8"))}
    mounts = json.load(open(os.path.join(OUT, "mounts.json"), encoding="utf-8"))
    for name in PRIMARY:
        if ONLY and name not in ONLY:
            continue
        if name not in measures or name not in mounts:
            log("WARNING %s: not measured" % name)
            continue
        m, places = measures[name], mounts[name]
        to_world = unreal.Transform(V(m["mesh_to_world"]["location"]),
                                    unreal.Rotator(roll=m["mesh_to_world"]["rotation"][2], pitch=m["mesh_to_world"]["rotation"][0], yaw=m["mesh_to_world"]["rotation"][1]),
                                    V(m["mesh_to_world"]["scale"]))
        along = ml.make_rot_from_xz(V(m["axis_world"]), V(m["up_world"]))
        path = WEAPONS + name
        bp = eal.load_asset(path)
        cdo = unreal.get_default_object(unreal.load_class(None, "%s.BP_ShooterWeapon_%s_C" % (path, name)))
        done = []
        for key, prop in (("sight", "sight_mount"), ("grip", "grip_mount")):
            if not places.get(key + "_world"):
                log("WARNING %s: no place for the %s" % (name, key))
                continue
            world = unreal.Transform(V(places[key + "_world"]), along, unreal.Vector(1.0, 1.0, 1.0))
            local = ml.make_relative_transform(world, to_world)
            local.scale3d = unreal.Vector(1.0, 1.0, 1.0)
            cdo.set_editor_property(prop, local)
            done.append("%s %s" % (key, describe(local)))
        # suppressor: on the muzzle socket, its X along the barrel whatever the axes of the socket
        if "muzzle_rotation_world" in m and m.get("muzzle_socket_exists", True):
            p, y, r = m["muzzle_rotation_world"]
            socket = unreal.Transform(V(m["muzzle_world"]), unreal.Rotator(roll=r, pitch=p, yaw=y), unreal.Vector(1.0, 1.0, 1.0))
            world = unreal.Transform(V(m["muzzle_world"]), along, unreal.Vector(1.0, 1.0, 1.0))
            local = ml.make_relative_transform(world, socket)
            local.scale3d = unreal.Vector(1.0, 1.0, 1.0)
            cdo.set_editor_property("suppressor_mount", local)
            done.append("suppressor %s" % describe(local))
        else:
            log("WARNING %s: no muzzle socket, the suppressor keeps its place" % name)
        cdo.set_editor_property("has_attachment_mounts", len(done) >= 2)
        # aiming with the iron sights: the eye over the receiver, not behind it (AIM_EYE), and the sight line on the view
        feel = cdo.get_editor_property("feel_settings")
        before = (feel.get_editor_property("aim_eye_distance"), feel.get_editor_property("align_sights_when_aiming"))
        if name in AIM_EYE:
            feel.set_editor_property("aim_eye_distance", AIM_EYE[name])
            feel.set_editor_property("align_sights_when_aiming", True)
            cdo.set_editor_property("feel_settings", feel)
        done.append("eye %.0f cm behind the rear sight (it was %.0f, aligned %s)" % (feel.get_editor_property("aim_eye_distance"), before[0], before[1]))
        # folding iron sights given as parts: put away under the reflex sight
        parts = list(cdo.get_editor_property("attached_parts"))
        folding = 0
        for part in parts:
            part_mesh = part.get_editor_property("mesh")
            if part_mesh and "ironsight" in part_mesh.get_name().lower():
                part.set_editor_property("hide_with_sight", True)
                folding += 1
        if folding:
            cdo.set_editor_property("attached_parts", parts)
            done.append("%d folding sight part(s)" % folding)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        eal.save_loaded_asset(bp, False)
        check = unreal.get_default_object(unreal.load_class(None, "%s.BP_ShooterWeapon_%s_C" % (path, name)))
        log("%s: %s; mounts %s" % (name, "; ".join(done), check.get_editor_property("has_attachment_mounts")))


def setup_pistol():
    """The sidearm remodelled as three static pieces on the skeleton of the first pistol (frame on Grip, slide on Slide,
    magazine on Magazine): its own mesh draws nothing, its animations, sockets and hands are kept. The pieces are drawn
    with X along the barrel from the top of their rear sight; the mesh of the pistol has its barrel along +Y, its rear
    sight was at (0, -0.5, 12.45) and its muzzle socket is 4.08 cm lower: the new sight line is 1.6 cm lower"""
    path = WEAPONS + "Pistol"
    root = "/Game/Weapons/Pistol/Meshes/"
    pieces = [("SM_SF_Pistol_Frame", "Grip"), ("SM_SF_Pistol_Slide", "Slide"), ("SM_SF_Pistol_Mag", "Magazine")]
    meshes = [eal.load_asset(root + name) for name, bone in pieces]
    if not all(meshes):
        log("WARNING Pistol: pieces not imported, left as it is")
        return
    bp = eal.load_asset(path)
    cls = unreal.load_class(None, path + ".BP_ShooterWeapon_Pistol_C")
    cdo = unreal.get_default_object(cls)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = eas.spawn_actor_from_object(bp, unreal.Vector(0.0, 0.0, 800.0), unreal.Rotator())
    comp = [c for c in actor.get_components_by_class(unreal.SkeletalMeshComponent) if "First" in c.get_name()][0]
    origin = unreal.Vector(0.0, -0.5, 10.85)
    piece_tf = unreal.Transform(origin, unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0), unreal.Vector(1.0, 1.0, 1.0))
    parts = []
    for (name, bone), mesh in zip(pieces, meshes):
        bone_tf = comp.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT)
        bone_tf.scale3d = unreal.Vector(1.0, 1.0, 1.0)
        part = unreal.ShooterWeaponPart()
        part.set_editor_property("mesh", mesh)
        part.set_editor_property("socket", bone)
        part.set_editor_property("offset", ml.make_relative_transform(piece_tf, bone_tf))
        parts.append(part)
        log("Pistol: %s on %s, %s" % (name, bone, describe(part.get_editor_property("offset"))))
    actor.destroy_actor()
    cdo.set_editor_property("attached_parts", parts)
    cdo.set_editor_property("hide_weapon_mesh", True)
    feel = cdo.get_editor_property("feel_settings")
    feel.set_editor_property("sight_rear", unreal.Vector(0.0, -1.65, 10.85))
    feel.set_editor_property("sight_front", unreal.Vector(0.0, 17.55, 10.83))
    cdo.set_editor_property("feel_settings", feel)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_loaded_asset(bp, False)
    check = unreal.get_default_object(unreal.load_class(None, path + ".BP_ShooterWeapon_Pistol_C"))
    log("Pistol: %d parts, mesh hidden %s, aligned when aiming %s, eye %.0f cm" % (
        len(check.get_editor_property("attached_parts")), check.get_editor_property("hide_weapon_mesh"),
        check.get_editor_property("feel_settings").get_editor_property("align_sights_when_aiming"), check.get_editor_property("feel_settings").get_editor_property("aim_eye_distance")))


def run():
    try:
        main()
        if not ONLY or "Pistol" in ONLY:
            setup_pistol()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    run()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
