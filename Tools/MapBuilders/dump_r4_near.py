# Strike Force - Lot 22: what stands near given places of Quarry Outpost R4 (full editor, Tools/Automation/run_editor.ps1).
# For each place of SF_NEAR_POINTS ("x,y|x,y", cm) the actors whose bounds come within SF_NEAR_RADIUS (350 cm) are listed
# with their mesh, their bounds and their collision: what holds a character where the journals of the matches say it stays.
# Output: SF_DUMP_OUT (default Saved/Lot22/r4_near.json). The map is opened, never saved.
import json
import os
import traceback

import unreal

OUT = os.environ.get("SF_DUMP_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "r4_near.json"))
POINTS = [tuple(float(v) for v in item.split(",")) for item in os.environ.get("SF_NEAR_POINTS", "").split("|") if item.strip()]
RADIUS = float(os.environ.get("SF_NEAR_RADIUS", "350"))
# Lot 24, cycle 47: SF_NEAR_MAP for another map
MAP_PATH = os.environ.get("SF_NEAR_MAP", "/Game/Maps/L_QuarryOutpost_R4")


def main():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    out = {}
    for (px, py) in POINTS:
        rows = []
        for actor in actors:
            origin, extent = actor.get_actor_bounds(False)
            if extent.x > 3000.0 or extent.y > 3000.0:
                continue
            dx = max(abs(origin.x - px) - extent.x, 0.0)
            dy = max(abs(origin.y - py) - extent.y, 0.0)
            if (dx * dx + dy * dy) ** 0.5 > RADIUS:
                continue
            comp = actor.get_component_by_class(unreal.StaticMeshComponent)
            mesh = comp.static_mesh.get_name() if comp and comp.static_mesh else actor.get_class().get_name()
            profile = str(comp.get_collision_profile_name()) if comp else ""
            rows.append({"label": actor.get_actor_label(), "name": actor.get_name(), "mesh": mesh, "collision": profile, "x": [round(origin.x - extent.x), round(origin.x + extent.x)],
                         "y": [round(origin.y - extent.y), round(origin.y + extent.y)], "z": [round(origin.z - extent.z), round(origin.z + extent.z)]})
        # the ground and the navigation under the place
        hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(px, py, 3000.0), unreal.Vector(px, py, -2000.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
                                                     unreal.DrawDebugTrace.NONE, True)
        ground = None
        if hit:
            data = hit.to_tuple()
            ground = {"z": round(data[4].z, 1), "normal_z": round(data[7].z, 3), "actor": data[9].get_actor_label() if data[9] else None}
        nav = unreal.NavigationSystemV1.project_point_to_navigation(world, unreal.Vector(px, py, (ground or {}).get("z", 0.0)), None, None, unreal.Vector(60.0, 60.0, 250.0))
        out["%.0f,%.0f" % (px, py)] = {"ground": ground, "on_navigation": bool(nav), "actors": sorted(rows, key=lambda r: r["label"])}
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
