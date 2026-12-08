# Strike Force - Lot 24, cycle 36: text map of a place where the autoplayer stops, with the room its capsule needs.
# Full editor (Tools/Automation/run_editor.ps1). Environment:
#   SF_SPOT_MAP    map to load (/Game/Maps/L_Dockside)
#   SF_SPOT_BOX    "x0,x1,y0,y1" in cm
#   SF_SPOT_Z      height of the ground in cm
#   SF_SPOT_STEP   size of a cell in cm (default 20)
#   SF_SPOT_RADIUS radius of the capsule tested (default 33, 1 cm under the player's of 34)
#   SF_SPOT_OUT    text file written (default Saved/Lot24/spot_map.txt)
# One character per cell, north (+Y) at the top: "#" on the navigation with room for the capsule, "+" on the navigation
# but the capsule overlaps something there (something the navigation does not know), "X" off it
# under something at least 60 cm high, "." off it on open ground. Then the actors whose bounds cross the box.
import os

import unreal

MAP = os.environ.get("SF_SPOT_MAP", "/Game/Maps/L_Dockside")
BOX = [float(v) for v in os.environ.get("SF_SPOT_BOX", "-3900,-3300,-3000,-2400").split(",")]
GROUND = float(os.environ.get("SF_SPOT_Z", "0"))
STEP = float(os.environ.get("SF_SPOT_STEP", "20"))
RADIUS = float(os.environ.get("SF_SPOT_RADIUS", "33"))
OUT = os.environ.get("SF_SPOT_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "spot_map.txt"))
runner = {"tick": 0, "handle": None}
STATIC = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2]


def main():
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    nav = unreal.NavigationSystemV1.get_navigation_system(world)
    rows = ["map %s box %s ground %.0f step %.0f cm radius %.0f (x grows to the right, y to the top)" % (MAP, BOX, GROUND, STEP, RADIUS)]
    blockers = {}
    y = BOX[3]
    while y >= BOX[2]:
        row = ""
        x = BOX[0]
        while x <= BOX[1]:
            on_nav = nav.project_point_to_navigation(world, unreal.Vector(x, y, GROUND + 20.0), None, None, unreal.Vector(STEP * 0.4, STEP * 0.4, 120.0))
            if on_nav:
                # the capsule stands 2 cm above the ground, its foot rounded: the overlap below 30 cm is the ground and steps
                found = unreal.SystemLibrary.capsule_overlap_actors(world, unreal.Vector(x, y, GROUND + 98.0 + 30.0), RADIUS, 96.0 - 30.0, STATIC, None, [])
                # (the Python call gives the list of actors, or a tuple with the result first in some versions)
                hits = list(found[1] if isinstance(found, tuple) else (found or []))
                if hits:
                    row += "+"
                    for a in hits:
                        blockers[a.get_name()] = blockers.get(a.get_name(), 0) + 1
                else:
                    row += "#"
            else:
                hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, GROUND + 400.0), unreal.Vector(x, y, GROUND - 50.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
                                                             unreal.DrawDebugTrace.NONE, True)
                t = hit.to_tuple() if hit else None
                row += "X" if t and t[5].z > GROUND + 60.0 else "."
            x += STEP
        rows.append("y %6.0f %s" % (y, row))
        y -= STEP
    rows.append("actors the capsule overlaps on the navigation (cells): " + ", ".join("%s %d" % kv for kv in sorted(blockers.items(), key=lambda kv: -kv[1])))
    rows.append("actors crossing the box:")
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor):
        origin, extent = actor.get_actor_bounds(False)
        if extent.x > 20000 or extent.y > 20000:
            continue
        if origin.x + extent.x < BOX[0] or origin.x - extent.x > BOX[1] or origin.y + extent.y < BOX[2] or origin.y - extent.y > BOX[3]:
            continue
        if origin.z - extent.z > GROUND + 300.0 or origin.z + extent.z < GROUND - 50.0:
            continue
        mesh = ""
        comp = actor.get_component_by_class(unreal.StaticMeshComponent)
        if comp and comp.static_mesh:
            mesh = comp.static_mesh.get_name()
        rows.append("  %s (%s) %s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f yaw %.0f" % (
            actor.get_name(), actor.get_class().get_name(), mesh, origin.x - extent.x, origin.x + extent.x, origin.y - extent.y, origin.y + extent.y,
            origin.z - extent.z, origin.z + extent.z, actor.get_actor_rotation().yaw))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(rows))
    unreal.log("[SpotMap] written %s" % OUT)


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] == 60:
        unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    if runner["tick"] != 260:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    try:
        main()
    except Exception as error:
        unreal.log_error("[SpotMap] %s" % error)
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
