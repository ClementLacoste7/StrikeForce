# Strike Force - Lot 22: bones and sockets of the weapon meshes, in the space of each mesh (full editor,
# Tools/Automation/run_editor.ps1). What a part attached to a bone needs to know: where the bone is in the rest pose.
# Output: SF_DUMP_OUT (default Saved/Lot22/weapons/bones.json). Environment: SF_BONES_ONLY (weapon names)
import json
import os
import traceback

import unreal

OUT = os.environ.get("SF_DUMP_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "weapons", "bones.json"))
ONLY = [n for n in os.environ.get("SF_BONES_ONLY", "").split(",") if n]
WEAPONS = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
NAMES = ["Rifle", "Pistol", "AK47", "AKS", "SMG", "SR96"]
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def describe(t):
    r = t.rotation.rotator()
    return {"location": [round(t.translation.x, 3), round(t.translation.y, 3), round(t.translation.z, 3)], "rotation": [round(r.pitch, 2), round(r.yaw, 2), round(r.roll, 2)]}


def main():
    out = {}
    for name in NAMES:
        if ONLY and name not in ONLY:
            continue
        asset = unreal.EditorAssetLibrary.load_asset(WEAPONS + name)
        actor = eas.spawn_actor_from_object(asset, unreal.Vector(0.0, 0.0, 500.0), unreal.Rotator())
        if not actor:
            continue
        info = {"components": []}
        for comp in actor.get_components_by_class(unreal.SkeletalMeshComponent):
            mesh = comp.get_editor_property("skeletal_mesh_asset")
            row = {"component": comp.get_name(), "mesh": mesh.get_path_name() if mesh else None, "materials": [m.get_path_name() if m else None for m in comp.get_materials()],
                   "bones": [], "sockets": []}
            for index in range(comp.get_num_bones()):
                bone = comp.get_bone_name(index)
                entry = describe(comp.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT))
                entry.update(name=str(bone), parent=str(comp.get_parent_bone(bone)))
                row["bones"].append(entry)
            for socket in comp.get_all_socket_names():
                if str(socket) in [b["name"] for b in row["bones"]]:
                    continue
                entry = describe(comp.get_socket_transform(socket, unreal.RelativeTransformSpace.RTS_COMPONENT))
                entry.update(name=str(socket), bone=str(comp.get_socket_bone_name(socket)))
                row["sockets"].append(entry)
            info["components"].append(row)
        try:
            info["parts"] = [{"mesh": p.get_editor_property("mesh").get_name() if p.get_editor_property("mesh") else None, "socket": str(p.get_editor_property("socket"))}
                             for p in actor.get_editor_property("attached_parts")]
            anim = actor.get_editor_property("first_person_anim_set")
            info["anim_set"] = anim.get_path_name() if anim else None
        except Exception as error:
            info["error"] = str(error)
        out[name] = info
        actor.destroy_actor()
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1)


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    try:
        main()
    except Exception:
        with open(OUT + ".error.txt", "w", encoding="utf-8") as report:
            report.write(traceback.format_exc())
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
