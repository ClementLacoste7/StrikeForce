# Strike Force - Lot 24, cycle 41: the agent of the navigation of R4, Varnovo and Dockside as tall as the characters,
# in place in the maps. Full editor (Tools/Automation/run_editor.ps1).
#
# The navigation is built for its default agent, 34 cm wide and 144 cm high, while the capsule of the player and of the
# bots is 192 cm high. Under anything between 1.44 m and 1.92 m over the ground the navigation lays its ways where the
# capsule cannot go: at the back of the truck of the lane A of Dockside a way to flag A passed under the end of its bed,
# and the automatic player held flag A pressed against its back wheels for 9 s, the tyres over half the picture (rev50_4,
# 60 to 71 s). The agent height of each RecastNavMesh is set to SF_NAVH_HEIGHT, the navigation rebuilt, and 120 ways
# between places of the navigation (fixed seed) measured before and after, with how many of their legs the whole capsule
# cannot sweep. The map is saved only when no way is lost.
#
# Environment:
#   SF_NAVH_MAPS    maps, comma separated (default the three)
#   SF_NAVH_HEIGHT  agent height in cm (default 192)
#   SF_NAVH_APPLY   1 to set it, rebuild and save, else a report of the agent and the ways only (default 0)
#   SF_NAVH_REPORT  text report (default Saved/Lot24/fix_nav_height.txt)
#   SF_NAVH_DRY     1 with SF_NAVH_APPLY=1: set the height, rebuild and measure, never save (cycle 47)
import json
import os
import random

import unreal

MAPS = os.environ.get("SF_NAVH_MAPS", "/Game/Maps/L_QuarryOutpost_R4,/Game/Maps/L_Varnovo,/Game/Maps/L_Dockside").split(",")
HEIGHT = float(os.environ.get("SF_NAVH_HEIGHT", "192"))
APPLY = os.environ.get("SF_NAVH_APPLY", "0") == "1"
DRY = os.environ.get("SF_NAVH_DRY", "0") == "1"
REPORT = os.environ.get("SF_NAVH_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_nav_height.txt"))
PROPS = ("agent_radius", "agent_height", "agent_max_slope", "agent_max_step_height", "runtime_generation")
# the back of the truck of the lane A of Dockside (rev50_4, C41g_dockdom_a)
# cycle 47: in the gatehouse of Dockside, around the east end of its stair and along its north wall (C47b_dockC 16.3 and
# 134.0 s); on R4, along the north end of the tank wagon of lane B to flag A (ten matches since cycle 36)
EXTRA = {"L_Dockside": [((-3020.0, -246.0, None), (-3420.0, -95.0, None)), ((-3307.0, -218.0, None), (-3420.0, -95.0, None)),
                        ((-3056.0, -814.0, None), (-3420.0, -95.0, None)), ((2738.0, 60.0, None), (2395.0, 126.0, None)),
                        ((3036.0, 461.0, None), (1862.0, 494.0, None)), ((3250.0, 457.0, None), (2300.0, 0.0, None))],
         "L_QuarryOutpost_R4": [((-3000.0, 700.0, None), (-5200.0, 380.0, None)), ((-3378.0, 710.0, None), (-3591.0, 703.0, None)),
                                ((-2900.0, 0.0, None), (-5200.0, 380.0, None))]}
# the checks of the builders: each stair from its foot to its top, so that no floor is lost under a low ceiling
CHECKS = {"L_Dockside": "build_dock_checks.json", "L_Varnovo": "build_town_checks.json", "L_QuarryOutpost_R4": "build_r4_checks.json"}
CHECKS_DIR = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "build")
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False, "before": None, "pairs": None}
lines = []


def log(text):
    lines.append(text)
    unreal.log("[FixNavHeight] " + text)


def navmeshes(world):
    return list(unreal.GameplayStatics.get_all_actors_of_class(world, unreal.RecastNavMesh))


def agent(nav):
    row = {}
    for prop in PROPS:
        try:
            row[prop] = nav.get_editor_property(prop)
        except Exception:
            row[prop] = "n/a"
    return row


def ground(world, x, y):
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 3000.0), unreal.Vector(x, y, -2000.0),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    return t[4].z if t and t[0] else 0.0


def on_nav(world, x, y, z=None):
    if z is None:
        return unreal.NavigationSystemV1.project_point_to_navigation(world, unreal.Vector(x, y, ground(world, x, y) + 90.0), None, None,
                                                                     unreal.Vector(100.0, 100.0, 300.0))
    return unreal.NavigationSystemV1.project_point_to_navigation(world, unreal.Vector(x, y, z + 50.0), None, None, unreal.Vector(100.0, 100.0, 150.0))


def stair_pairs(world):
    name = CHECKS.get(world.get_name())
    if not name or not os.path.exists(os.path.join(CHECKS_DIR, name)):
        return []
    with open(os.path.join(CHECKS_DIR, name), encoding="utf-8-sig") as f:
        data = json.load(f)
    raw = data.get("raw", data)
    pairs = []
    for stair in raw.get("stairs", []):
        if stair.get("scale", 1.0) < 0.5:
            continue
        b, t = stair["bottom"], stair["top"]
        pairs.append(((b[0], b[1], b[2]), (t[0], t[1], t[2])))
    return pairs


def choose_pairs(world):
    """120 pairs of places of a 4 m grid that are on the navigation, fixed seed, plus the places of EXTRA"""
    bounds = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.NavMeshBoundsVolume)
    if not bounds:
        return []
    origin, extent = bounds[0].get_actor_bounds(False)
    places = []
    x = origin.x - extent.x + 200.0
    while x < origin.x + extent.x - 200.0:
        y = origin.y - extent.y + 200.0
        while y < origin.y + extent.y - 200.0:
            if on_nav(world, x, y):
                places.append((x, y, None))
            y += 400.0
        x += 400.0
    rng = random.Random(41)
    pairs = [tuple(rng.sample(places, 2)) for _ in range(120)] if len(places) > 1 else []
    stairs = stair_pairs(world)
    log("%s: %d ways of the list, %d stairs, %d drawn" % (world.get_name(), len(EXTRA.get(world.get_name(), [])), len(stairs), len(pairs)))
    return EXTRA.get(world.get_name(), []) + stairs + pairs


def capsule_blocked(world, a, b):
    hit = unreal.SystemLibrary.capsule_trace_single_for_objects(
        world, unreal.Vector(a.x, a.y, a.z + 100.0), unreal.Vector(b.x, b.y, b.z + 100.0), 34.0, 96.0,
        [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2], False, [], unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    if t and t[0]:
        return round(t[5].z - min(a.z, b.z), 1)
    return None


def measure(world, title, pairs):
    out = []
    blocked_legs = 0
    high_legs = 0
    for (ax, ay, az), (bx, by, bz) in pairs:
        a, b = on_nav(world, ax, ay, az), on_nav(world, bx, by, bz)
        if not a or not b:
            out.append({"ok": False, "length": 0.0, "points": [], "off": True})
            continue
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, a, b)
        points = list(path.get_editor_property("path_points")) if path and path.is_valid() else []
        ok = len(points) > 1 and not path.is_partial()
        length = sum((points[i + 1] - points[i]).length() for i in range(len(points) - 1)) / 100.0 if ok else 0.0
        highs = []
        for i in range(len(points) - 1):
            h = capsule_blocked(world, points[i], points[i + 1])
            if h is not None:
                blocked_legs += 1
                if h > 140.0:
                    high_legs += 1
                    highs.append([round(points[i].x), round(points[i].y), round(points[i + 1].x), round(points[i + 1].y), h])
        out.append({"ok": ok, "length": length, "points": [[round(p.x), round(p.y)] for p in points], "off": False, "high": highs})
    good = sum(1 for r in out if r["ok"])
    log("%s: %d of %d ways found, %d legs the capsule cannot sweep, %d of them stopped above 1.4 m" % (title, good, len(out), blocked_legs, high_legs))
    for k, r in enumerate(out[:len(EXTRA.get(world.get_name(), []))]):
        log("  way %d: %s %s" % (k, r["points"], r.get("high")))
    stairs_ok = [r["ok"] for (a, b), r in zip(pairs, out) if a[2] is not None]
    log("  stairs walkable %d of %d" % (sum(1 for v in stairs_ok if v), len(stairs_ok)))
    for r in out:
        for h in r.get("high", []):
            log("  high leg %s" % h)
    return out


def on_tick(delta_time):
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        step()
    finally:
        runner["busy"] = False


def finish_map():
    runner["map"] += 1
    runner["phase"] = "load"
    runner["tick"] = 0


def wrap_up():
    """the report, once, and the editor closed when asked"""
    if runner.get("done"):
        return
    runner["done"] = True
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    log("done, apply %s" % APPLY)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


def step():
    runner["tick"] += 1
    # the last map measured in report mode returns from its phase at once: the report is written on the next tick
    if runner["map"] >= len(MAPS):
        wrap_up()
        return
    path = MAPS[runner["map"]]
    try:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if runner["phase"] == "load":
            if runner["tick"] >= 60:
                unreal.EditorLoadingAndSavingUtils.load_map(path)
                runner["phase"] = "settle"
                runner["wait"] = 0
        elif runner["phase"] == "settle":
            runner["wait"] += 1
            if runner["wait"] >= 300:
                navs = navmeshes(world)
                log("%s: %d navmesh(es) %s" % (path, len(navs), [(n.get_name(), agent(n)) for n in navs]))
                runner["pairs"] = choose_pairs(world)
                runner["before"] = measure(world, "%s before" % path, runner["pairs"])
                if not APPLY or not navs:
                    finish_map()
                    return
                for nav in navs:
                    nav.set_editor_property("agent_height", HEIGHT)
                log("%s: agent height set to %.0f, read back %s" % (path, HEIGHT, [agent(n)["agent_height"] for n in navs]))
                unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
                runner["phase"] = "nav"
                runner["wait"] = 0
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            if (runner["wait"] >= 120 and not unreal.NavigationSystemV1.is_navigation_being_built(world)) or runner["wait"] > 6000:
                navs = navmeshes(world)
                log("%s: after %d ticks of navigation, agent %s" % (path, runner["wait"], [agent(n) for n in navs]))
                after = measure(world, "%s after" % path, runner["pairs"])
                lost = [k for k, (b, a) in enumerate(zip(runner["before"], after)) if b["ok"] and not a["ok"]]
                longer = [(k, round(b["length"], 1), round(a["length"], 1)) for k, (b, a) in enumerate(zip(runner["before"], after))
                          if b["ok"] and a["ok"] and a["length"] > b["length"] + 3.0]
                log("%s: %d ways lost %s, %d longer by more than 3 m %s" % (path, len(lost), lost, len(longer), longer))
                for k in lost:
                    pts = runner["before"][k]["points"]
                    log("  lost way %d from %s to %s, %d points before" % (k, pts[0] if pts else "?", pts[-1] if pts else "?", len(pts)))
                if lost or DRY:
                    log("%s NOT SAVED%s" % (path, " (dry run)" if DRY else ""))
                    # the next map is loaded without a prompt about this one
                    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
                else:
                    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, path)
                    log("%s saved %s" % (path, saved))
                finish_map()
    except Exception as error:
        # never save a map left half done
        log("EXCEPTION %s: %s" % (path, error))
        runner["map"] = len(MAPS)
        try:
            unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
        except Exception:
            pass
    if runner["map"] >= len(MAPS):
        wrap_up()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
