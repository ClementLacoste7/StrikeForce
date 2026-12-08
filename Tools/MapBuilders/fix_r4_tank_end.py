# Strike Force - Lot 24, cycle 47: an invisible box under the north end of the tank wagon of lane B of Quarry Outpost R4,
# fixed in place in the map. Full editor (Tools/Automation/run_editor.ps1). The builder places the same box
# (tank_end_guard in build_quarry_outpost_r4.py); both use tank_end_guard.py.
#
# The way from lane B to the rim passage and flag A climbs a 29 to 31 degree slope along the north end of the tank wagon
# B_TankWagon. The navigation, 144 cm high, does not see the part of the dished end that bulges out higher, and the
# automatic player, 192 cm high, was held against it, the end over half the picture or all of it, then jumped or took
# another way: ten matches since cycle 36 (film_r4_c30 19.2 to 20.3 s; C38, C39, C40b, C42, C46 twice, rev52), the reway
# line naming the tank at 9 to 53 cm. Measured before and after on the same editor world: the paths from the yard, the
# bases and flag B to flag A and the rim passage, and along their part near the end, how many places of 10 cm a standing
# capsule of the player (34 cm) or of a bot (40 cm) overlaps the tank there. The map is saved only when no path is lost.
#
# Cycle 48: the same boxes along the north edge of the rock A_Outcrop near flag A (site outcrop). The rock is a ridge up
# to 1.45 m high with a lip of 16 to 18 cm reaching 40 cm farther north, its west face at 43 degrees, under the 44 of the
# navigation: the way to the east of flag A ran over the lip, and the capsule, on it, met the ridge beside it. The
# automatic player stayed 4.5 s there (C47c_r4A_a, 215.9 to 220.4 s, c48_r4_rock2.json).
#
# Environment:
#   SF_TANKEND_SITE    tank (default) or outcrop
#   SF_TANKEND_MAP     map (default /Game/Maps/L_QuarryOutpost_R4)
#   SF_TANKEND_DRY     1 to measure and plan only (no box, no save)
#   SF_TANKEND_REPORT  text report (default Saved/Lot24/fix_r4_tank_end.txt, fix_r4_outcrop.txt for the rock)
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tank_end_guard  # noqa: E402

SITES = {
    # from the yard north and south of the tank, the two bases and flag B, to flag A, the top and the foot of the rim passage
    "tank": {"actor": "B_TankWagon", "label": "B_TankWagon_EndGuard_N", "tag": "SF_TankEndGuard", "report": "fix_r4_tank_end.txt",
             "pairs": [((-3000.0, 700.0), (-5200.0, 380.0)), ((-3000.0, 700.0), (-4480.0, 0.0)), ((-3000.0, -700.0), (-5200.0, 380.0)),
                       ((-2200.0, -4000.0), (-5200.0, 380.0)), ((-2200.0, 4000.0), (-5200.0, 380.0)), ((-2900.0, 0.0), (-5200.0, 380.0)),
                       ((-3300.0, 1150.0), (-3950.0, 800.0)), ((-3378.0, 710.0), (-3591.0, 703.0)), ((-2900.0, 0.0), (-4480.0, 0.0))]},
    # from flag A and the place the automatic player was held to the lane boundary east of the rock, around the rock, and
    # from flag A to the yard, the two bases and the south of lane A
    "outcrop": {"actor": "A_Outcrop", "label": "A_Outcrop_EdgeGuard_N", "tag": "SF_OutcropGuard", "report": "fix_r4_outcrop.txt",
                "pairs": [((-5200.0, 380.0), (-4313.0, 0.0)), ((-5200.0, 380.0), (-4313.0, 171.0)), ((-5080.0, 70.0), (-4560.0, 95.0)),
                          ((-4750.0, 300.0), (-4750.0, -300.0)), ((-5200.0, 380.0), (-3000.0, 700.0)), ((-5200.0, 380.0), (-2200.0, -4000.0)),
                          ((-5200.0, 380.0), (-2200.0, 4000.0)), ((-5346.0, -1045.0), (-4480.0, 400.0))]},
}
SITE = SITES[os.environ.get("SF_TANKEND_SITE", "tank")]
MAP = os.environ.get("SF_TANKEND_MAP", "/Game/Maps/L_QuarryOutpost_R4")
DRY = os.environ.get("SF_TANKEND_DRY", "0") == "1"
REPORT = os.environ.get("SF_TANKEND_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", SITE["report"]))
TANK = SITE["actor"]
LABEL = SITE["label"]
PAIRS = SITE["pairs"]
runner = {"tick": 0, "phase": "load", "wait": 0, "handle": None, "busy": False, "before": None, "tank": None}
lines = []


def log(text):
    lines.append(text)
    unreal.log("[FixTankEnd %s] " % TANK + text)


def ground(world, x, y, ignore):
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 3000.0), unreal.Vector(x, y, -2000.0),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore, unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    return t[4].z if t and t[0] else 0.0


def overlaps(world, tank, pts):
    """Along the path, every 10 cm within 2 m of the north end of the tank: places where a standing capsule of 34 and
    of 40 cm overlaps the tank"""
    o, e = tank.get_actor_bounds(False)
    end = o.y + e.y
    counts = {34.0: 0, 40.0: 0}
    near = 0
    for p, q in zip(pts[:-1], pts[1:]):
        n = max(1, int(math.hypot(q.x - p.x, q.y - p.y) / 10.0))
        for k in range(n):
            x = p.x + (q.x - p.x) * k / n
            y = p.y + (q.y - p.y) * k / n
            if not (o.x - e.x - 100.0 <= x <= o.x + e.x + 100.0 and end - 100.0 <= y <= end + 200.0):
                continue
            near += 1
            g = ground(world, x, y, [tank])
            for r in counts:
                got = unreal.SystemLibrary.capsule_overlap_actors(world, unreal.Vector(x, y, g + 96.0 + 3.0), r, 96.0,
                                                                  [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1], unreal.Actor.static_class(), [])
                actors = got if isinstance(got, (list, tuple)) else ([] if got is None else list(got))
                if any(a == tank for a in actors):
                    counts[r] += 1
    return near, counts


def measure(world, title):
    nav = unreal.NavigationSystemV1
    tank = runner["tank"]
    out = {}
    log("== paths, %s" % title)
    for (fx, fy), (tx, ty) in PAIRS:
        for name, a, b in (("%.0f %.0f to %.0f %.0f" % (fx, fy, tx, ty), (fx, fy), (tx, ty)), ("%.0f %.0f to %.0f %.0f" % (tx, ty, fx, fy), (tx, ty), (fx, fy))):
            p = unreal.Vector(a[0], a[1], ground(world, a[0], a[1], [tank]) + 90.0)
            q = unreal.Vector(b[0], b[1], ground(world, b[0], b[1], [tank]) + 90.0)
            path = nav.find_path_to_location_synchronously(world, p, q)
            if path is None or not path.is_valid():
                out[name] = (False, 0.0)
                log("  %-34s none" % name)
                continue
            pts = path.get_editor_property("path_points")
            last = pts[-1]
            good = (not path.is_partial()) and math.hypot(last.x - q.x, last.y - q.y) < 150 and abs(last.z - q.z) < 130
            near, counts = overlaps(world, tank, list(pts))
            out[name] = (good, path.get_path_length() / 100.0)
            log("  %-34s %s %6.1f m, %3d places near the end, capsule 34 on the tank %d, capsule 40 %d" % (name, "ok" if good else "PARTIAL",
                path.get_path_length() / 100.0, near, counts[34.0], counts[40.0]))
    return out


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
        eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        if runner["phase"] == "load":
            if runner["tick"] >= 60:
                unreal.EditorLoadingAndSavingUtils.load_map(MAP)
                runner["phase"] = "settle"
                runner["wait"] = 0
        elif runner["phase"] == "settle":
            runner["wait"] += 1
            if runner["wait"] >= 300:
                for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
                    if actor.get_actor_label() == TANK:
                        runner["tank"] = actor
                if runner["tank"] is None:
                    log("NO ACTOR %s" % TANK)
                    runner["phase"] = "done"
                    return
                removed = 0
                for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
                    if actor.get_actor_label().startswith(LABEL):
                        eas.destroy_actor(actor)
                        removed += 1
                if removed:
                    log("removed %d earlier %s" % (removed, LABEL))
                    unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
                    runner["phase"] = "renav"
                    runner["wait"] = 0
                    return
                runner["phase"] = "before"
        elif runner["phase"] == "renav":
            runner["wait"] += 1
            if (runner["wait"] >= 120 and not unreal.NavigationSystemV1.is_navigation_being_built(world)) or runner["wait"] > 6000:
                runner["phase"] = "before"
        elif runner["phase"] == "before":
            runner["before"] = measure(world, "before")
            report = []
            boxes = tank_end_guard.plan(world, runner["tank"], 1.0, report)
            for line in report:
                log(line)
            if not boxes:
                log("the end is not met, no box")
                runner["phase"] = "done"
                return
            for box in boxes:
                log("box x %.0f to %.0f, y %.0f to %.0f, z %.0f to %.0f" % box)
            if DRY:
                log("dry run, not saved")
                runner["phase"] = "done"
                return
            for i, box in enumerate(boxes):
                tank_end_guard.spawn(eas, box, "%s_%02d" % (LABEL, i), "QuarryOutpostR4/R4_50_Gameplay", ("SF_QuarryOutpostR4", SITE["tag"]))
            unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
            runner["phase"] = "nav"
            runner["wait"] = 0
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            if (runner["wait"] >= 120 and not unreal.NavigationSystemV1.is_navigation_being_built(world)) or runner["wait"] > 6000:
                after = measure(world, "after, %d ticks of navigation" % runner["wait"])
                before = runner["before"]
                broken = [n for n, v in after.items() if not v[0] and before[n][0]]
                log("longer by more than 5 m: %s" % ", ".join("%s %.1f>%.1f" % (n, before[n][1], v[1]) for n, v in after.items()
                                                             if v[0] and before[n][0] and v[1] > before[n][1] + 5.0))
                if broken:
                    log("NOT SAVED, paths lost: %s" % ", ".join(broken))
                    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
                else:
                    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)
                    log("%s saved %s" % (MAP, saved))
                runner["phase"] = "done"
    except Exception as error:
        log("EXCEPTION %s" % error)
        runner["phase"] = "done"
        # a box spawned before the error is dropped with the world, so the editor quits without a save prompt
        try:
            unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
        except Exception:
            pass
    if runner["phase"] == "done":
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
            unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
