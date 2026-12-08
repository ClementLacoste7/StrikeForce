# Strike Force - Lot 22: what stands in the buildings of Quarry Outpost R4, in the frame of each building (full editor,
# Tools/Automation/run_editor.ps1). Opens the map without saving it and writes, for each building of the south half and
# the command post, the footprint of every piece of furniture (actors named <building>_In_<n>): where a new piece can go.
#
# Output: SF_DUMP_OUT (default Saved/Lot22/r4_interiors.json). Lengths in cm, u along the length of the building, v along
# its depth, from its south-west corner.
import json
import os
import traceback

import unreal

OUT = os.environ.get("SF_DUMP_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "r4_interiors.json"))
MAP_PATH = "/Game/Maps/L_QuarryOutpost_R4"
# name, origin x, origin y, length, depth (the frames of build_quarry_outpost_r4.py, south half: v = y - origin y)
BUILDINGS = [("A_Tower_S", -6650.0, -3000.0, 900.0, 620.0), ("B_Crusher_S", -3300.0, -2600.0, 1200.0, 800.0), ("C_Barracks_S", -250.0, -2650.0, 1600.0, 800.0),
             ("C_Garage_S", 1950.0, -2450.0, 1150.0, 1050.0), ("C_CommandPost", 250.0, -450.0, 1100.0, 900.0)]


def main():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    out = {}
    for (name, ox, oy, length, depth) in BUILDINGS:
        rows = []
        for actor in actors:
            label = actor.get_actor_label()
            if not label.startswith(name + "_"):
                continue
            kind = label[len(name) + 1:]
            if not (kind.startswith("In_") or kind.startswith("Floor") or kind.startswith("Stair") or kind.startswith("Part") or kind.startswith("Fluo")):
                continue
            origin, extent = actor.get_actor_bounds(False)
            mesh = ""
            comp = actor.get_component_by_class(unreal.StaticMeshComponent)
            if comp and comp.static_mesh:
                mesh = comp.static_mesh.get_name()
            rows.append({"label": kind, "mesh": mesh, "u": [round(origin.x - extent.x - ox), round(origin.x + extent.x - ox)],
                         "v": [round(origin.y - extent.y - oy), round(origin.y + extent.y - oy)], "z": [round(origin.z - extent.z), round(origin.z + extent.z)]})
        rows.sort(key=lambda r: (r["z"][0], r["label"]))
        out[name] = {"length": length, "depth": depth, "items": rows}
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
