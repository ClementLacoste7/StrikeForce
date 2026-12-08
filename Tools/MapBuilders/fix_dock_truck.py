# Strike Force - Lot 24, cycle 47: the truck of lane C of Dockside moved east, away from flag C, in place in the map. Full
# editor (Tools/Automation/run_editor.ps1). The builder (build_dockside.py) places it at the same spot for the next full build.
#
# Flag C stood in a corridor 4.1 m wide between the east wall of the gatehouse (2.5 m west of the flag) and the truck (1.6 m
# east of it, 11.6 m long), closed north by the south wall of a workshop 3.5 m away. Holding the flag, the views of a player
# met a wall within 1 to 3 m on most sides: films film_dock_ac, film_dock_ae and film_dock_af showed the gatehouse wall, the
# truck or the slit between the workshop and the gatehouse over most of the picture for 1 to 7 s at each visit, whatever
# direction the automatic player chose. The truck goes DX further east (default 200 cm): the corridor of the flag grows to
# 6.1 m and the strip east of the truck keeps 1.5 m to the foot of the T-walls of the limit (250 cm left it about 1 m).
# Measured before and after on the same editor world: the truck bounds, the paths from the flag to the ground around it and
# to the lanes, and from five places of the flag zone, every 10 degrees, the line at the height of the eyes, how many of the
# lines 20 and 35 degrees each side stop within 4 m and how many of nine over the middle 80 degrees stop within 3 m (the
# watch rule and the picture probe of the automatic player). The map is saved only with SF_TRUCK_APPLY=1 and no path lost.
#
# Environment:
#   SF_TRUCK_MAP     map (default /Game/Maps/L_Dockside)
#   SF_TRUCK_DX      move along X in cm (default 200)
#   SF_TRUCK_APPLY   1 to save the map when no path is lost, else measure only (default 0)
#   SF_TRUCK_REPORT  text report (default Saved/Lot24/fix_dock_truck.txt)
import math
import os

import unreal

MAP = os.environ.get("SF_TRUCK_MAP", "/Game/Maps/L_Dockside")
DX = float(os.environ.get("SF_TRUCK_DX", "200"))
APPLY = os.environ.get("SF_TRUCK_APPLY", "0") == "1"
REPORT = os.environ.get("SF_TRUCK_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_dock_truck.txt"))
LABEL = "C_Truck"
FLAG_C = (3250.0, 300.0)
# the doors and ways around the flag, the strip east of the truck, the yards and the middle of the lanes
TARGETS = [(3650.0, -560.0), (3650.0, 560.0), (2950.0, 0.0), (2900.0, 550.0), (2900.0, -550.0), (3850.0, -1000.0), (3850.0, 1000.0),
           (4090.0, 0.0), (4090.0, -650.0), (4090.0, 650.0), (3850.0, -2300.0), (3850.0, 2300.0), (2000.0, -1650.0), (2000.0, 1650.0),
           (0.0, 0.0), (1500.0, -3100.0)]
# places of the zone off the truck before and after: the hold place the automatic player chose most, the flag, three more
PLACES = [(3250.0, 457.0), (3250.0, 300.0), (3250.0, 0.0), (3350.0, 300.0), (3350.0, -200.0)]
VIS = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
runner = {"tick": 0, "phase": "load", "wait": 0, "handle": None, "busy": False, "before": None, "truck": None}
lines = []


def log(text):
    lines.append(text)
    unreal.log("[FixTruck] " + text)


def ground(world, x, y):
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 3000.0), unreal.Vector(x, y, -2000.0), VIS, True, [],
                                                 unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    return t[4].z if t and t[0] else 0.0


def reach(world, start, yaw, length):
    end = unreal.Vector(start.x + math.cos(math.radians(yaw)) * length, start.y + math.sin(math.radians(yaw)) * length, start.z)
    hit = unreal.SystemLibrary.line_trace_single(world, start, end, VIS, False, [], unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    if not t or not t[0]:
        return length
    return t[3]


def views(world, title):
    """Per place: the yaws whose middle line runs 8 m or more with at most one side line within 4 m (open ways), the best
    score of the watch rule (middle, minus 1500 under 8 m, minus 500 per side line within 4 m) and the mean of the lines of
    nine within 3 m over the 36 yaws"""
    log("== views, %s" % title)
    out = {}
    for x, y in PLACES:
        eye = unreal.Vector(x, y, ground(world, x, y) + 160.0)
        open_ways, best, walled = [], -1.0e9, 0
        for step in range(36):
            yaw = step * 10.0
            mid = reach(world, eye, yaw, 2500.0)
            sides = sum(1 for a in (-35.0, -20.0, 20.0, 35.0) if reach(world, eye, yaw + a, 400.0) < 400.0)
            nine = sum(1 for k in range(-4, 5) if reach(world, eye, yaw + 10.0 * k, 300.0) < 300.0)
            walled += nine
            score = (mid if mid >= 800.0 else mid - 1500.0) - (500.0 * sides if mid > 400.0 else 0.0)
            best = max(best, score)
            if mid >= 800.0 and sides <= 1:
                open_ways.append(int(yaw))
        out[(x, y)] = (len(open_ways), best, walled / 36.0)
        log("  %5.0f %5.0f floor %4.0f open ways %2d (%s) best %5.0f mean lines within 3 m %.2f" % (x, y, eye.z - 160.0, len(open_ways),
            " ".join(str(v) for v in open_ways), best, walled / 36.0))
    return out


def paths(world, title):
    nav = unreal.NavigationSystemV1
    out = {}
    a = unreal.Vector(FLAG_C[0], FLAG_C[1], ground(world, *FLAG_C) + 90.0)
    for x, y in TARGETS:
        b = unreal.Vector(x, y, ground(world, x, y) + 90.0)
        for name, p, q in (("flag to %.0f %.0f" % (x, y), a, b), ("%.0f %.0f to flag" % (x, y), b, a)):
            path = nav.find_path_to_location_synchronously(world, p, q)
            if path is None or not path.is_valid():
                out[name] = (False, 0.0)
                continue
            pts = path.get_editor_property("path_points")
            last = pts[-1]
            good = (not path.is_partial()) and math.hypot(last.x - q.x, last.y - q.y) < 150 and abs(last.z - q.z) < 130
            out[name] = (good, path.get_path_length() / 100.0)
    log("== paths, %s" % title)
    for name, (good, length) in out.items():
        log("  %-26s %s %6.1f m" % (name, "ok" if good else "PARTIAL", length))
    return out


def truck(world):
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        if actor.get_actor_label() == LABEL:
            return actor
    return None


def bounds(actor):
    o, e = actor.get_actor_bounds(False)
    return "x %.0f to %.0f, y %.0f to %.0f, z %.0f to %.0f" % (o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z)


def on_tick(delta_time):
    # saving a map ticks the editor: the guard keeps the save from running again from inside itself (fix_post_signs.py)
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        step()
    finally:
        runner["busy"] = False


def step():
    runner["tick"] += 1
    try:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if runner["phase"] == "load":
            if runner["tick"] >= 60:
                unreal.EditorLoadingAndSavingUtils.load_map(MAP)
                runner["phase"] = "settle"
                runner["wait"] = 0
        elif runner["phase"] == "settle":
            runner["wait"] += 1
            if runner["wait"] >= 300:
                actor = truck(world)
                if actor is None:
                    log("NO ACTOR %s" % LABEL)
                    runner["phase"] = "done"
                    return
                log("%s before: %s" % (LABEL, bounds(actor)))
                runner["before"] = (paths(world, "before"), views(world, "before"))
                loc = actor.get_actor_location()
                actor.set_actor_location(unreal.Vector(loc.x + DX, loc.y, loc.z), False, False)
                log("%s moved %.0f cm along X: %s" % (LABEL, DX, bounds(actor)))
                unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
                runner["phase"] = "nav"
                runner["wait"] = 0
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            if (runner["wait"] >= 120 and not unreal.NavigationSystemV1.is_navigation_being_built(world)) or runner["wait"] > 6000:
                after = paths(world, "after, %d ticks of navigation" % runner["wait"])
                views(world, "after")
                before = runner["before"][0]
                broken = [n for n, v in after.items() if not v[0] and before[n][0]]
                log("longer by more than 5 m: %s" % ", ".join("%s %.1f>%.1f" % (n, before[n][1], v[1]) for n, v in after.items()
                                                             if v[0] and before[n][0] and v[1] > before[n][1] + 5.0))
                if broken or not APPLY:
                    log("NOT SAVED, paths lost: %s" % ", ".join(broken) if broken else "measure only, not saved")
                    # the moved truck is dropped with the world, so the editor quits without a save prompt
                    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
                else:
                    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)
                    log("%s saved %s" % (MAP, saved))
                runner["phase"] = "done"
    except Exception as error:
        log("EXCEPTION %s" % error)
        runner["phase"] = "done"
    if runner["phase"] == "done":
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
            unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
