# Strike Force - Lot 24, cycle 41: the window shutters of the ground floors of R4, Varnovo and Dockside that hung wide
# open, turned back against the wall, in place in the maps. Full editor (Tools/Automation/run_editor.ps1). The builder
# (dress_building in build_quarry_outpost_r4.py, which Dockside and Varnovo use) places them the same way for the next
# full build.
#
# One shutter in eleven hung open at 78 degrees from its wall, a steel leaf of 50 to 90 cm standing out of the facade from
# 1 m to 2.1 m above the floor, without collision. On a ground floor it stood at eye height across the walk along the
# wall: players walked through it and the view of a player passing it was the rusty leaf over half of the picture
# (rev48_5, Varnovo, 74 s). Upper floors keep theirs. Each ground floor leaf more than 45 degrees off its wall turns on its
# hinge to 4 degrees from the wall, as the others lie. Its pivot (the hinge, 6 cm off the wall face) does not move.
#
# Environment:
#   SF_SHUTTER_MAPS    maps, comma separated (default the three)
#   SF_SHUTTER_APPLY   1 to turn the leaves and save the maps, else a report only (default 0)
#   SF_SHUTTER_REPORT  text report (default Saved/Lot24/fix_shutters.txt)
import math
import os
import re

import unreal

MAPS = os.environ.get("SF_SHUTTER_MAPS", "/Game/Maps/L_QuarryOutpost_R4,/Game/Maps/L_Varnovo,/Game/Maps/L_Dockside").split(",")
APPLY = os.environ.get("SF_SHUTTER_APPLY", "0") == "1"
REPORT = os.environ.get("SF_SHUTTER_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_shutters.txt"))
LABEL = re.compile(r"_Shutter_\d+_[ab]$")
VISIBILITY = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
LYING = 4.0          # degrees off the wall of a leaf turned back
WIDE = 45.0          # a leaf further off its wall than this stands out of the facade
GROUND_FLOOR = 200.0  # a pivot less than this above the ground below it is on a ground floor (sill 100 cm, minus 2)
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False}
lines = []
totals = {"shutters": 0, "wide_ground": 0, "wide_upper": 0, "turned": 0, "no_wall": 0}


def log(text):
    lines.append(text)
    unreal.log("[FixShutters] " + text)


def vec(v):
    return unreal.Vector(v[0], v[1], v[2])


def first_hit(world, start, end, ignore):
    """The hit tuple of the first thing a line on the visibility channel meets, else None"""
    hit = unreal.SystemLibrary.line_trace_single(world, vec(start), vec(end), VISIBILITY, True, ignore, unreal.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[0] if hit and not isinstance(hit[0], bool) else (hit[1] if len(hit) > 1 and hit[0] else None)
    if hit is None:
        return None
    return hit.to_tuple()


def fix(world, path):
    """Measures every leaf, then turns the wide ground floor ones only when every angle measured on the map is one the
    builder gives (4 to 20 degrees, or 78): a face found by the hinge that is not the wall (a window frame) would give
    other angles, and the map is then left as it is"""
    plan = []
    angles = []
    shutters = [a for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor) if LABEL.search(a.get_actor_label())]
    log("%s: %d shutters" % (path, len(shutters)))
    for leaf in sorted(shutters, key=lambda a: a.get_actor_label()):
        totals["shutters"] += 1
        label = leaf.get_actor_label()
        loc = leaf.get_actor_location()
        rot = leaf.get_actor_rotation()
        fwd = rot.get_forward_vector()
        d = (fwd.x, fwd.y)
        ignore = [leaf]
        # the wall face: the nearest thing around the hinge at mid height of the leaf, its normal
        mid = (loc.x, loc.y, loc.z + 55.0)
        best = None
        for k in range(72):
            a = math.radians(k * 5.0)
            t = first_hit(world, mid, (mid[0] + math.cos(a) * 30.0, mid[1] + math.sin(a) * 30.0, mid[2]), ignore)
            if t is not None and (best is None or t[3] < best[3]):
                best = t
        if best is None or best[3] > 15.0:
            totals["no_wall"] += 1
            log("  %s: no wall within 15 cm of the hinge" % label)
            continue
        nx, ny = best[7].x, best[7].y
        norm = math.hypot(nx, ny)
        if norm < 0.5:
            totals["no_wall"] += 1
            log("  %s: the nearest face is not upright" % label)
            continue
        nx, ny = nx / norm, ny / norm
        out = d[0] * nx + d[1] * ny
        angle = math.degrees(math.asin(max(-1.0, min(1.0, out))))
        angles.append(angle)
        down = first_hit(world, (loc.x + d[0] * 30.0, loc.y + d[1] * 30.0, loc.z), (loc.x + d[0] * 30.0, loc.y + d[1] * 30.0, loc.z - 1200.0), ignore)
        above = (loc.z - down[4].z) if down is not None else 9999.0
        if angle <= WIDE:
            continue
        if above >= GROUND_FLOOR:
            totals["wide_upper"] += 1
            log("  %s: %.0f degrees off the wall, %.0f cm above the ground, upper floor, kept" % (label, angle, above))
            continue
        totals["wide_ground"] += 1
        # the leaf in the plane of the wall (the side away from the window), then 4 degrees out
        wx, wy = d[0] - nx * out, d[1] - ny * out
        wn = math.hypot(wx, wy)
        if wn < 0.05:
            log("  %s: square to the wall, side unknown, kept" % label)
            continue
        wx, wy = wx / wn, wy / wn
        c, s = math.cos(math.radians(LYING)), math.sin(math.radians(LYING))
        yaw = math.degrees(math.atan2(wy * c + ny * s, wx * c + nx * s))
        log("  %s at %.0f %.0f %.0f: %.0f degrees off the wall (wall %.1f cm, normal %.2f %.2f), %.0f cm above the ground, yaw %.1f -> %.1f" % (
            label, loc.x, loc.y, loc.z, angle, best[3], nx, ny, above, rot.yaw, yaw))
        plan.append((leaf, unreal.Rotator(roll=rot.roll, pitch=rot.pitch, yaw=yaw)))
    odd = [a for a in angles if not (-1.0 <= a <= 23.0 or 74.0 <= a <= 82.0)]
    bins = {}
    for a in angles:
        bins[int(a // 5) * 5] = bins.get(int(a // 5) * 5, 0) + 1
    log("  angles by 5 degrees %s, %d outside 0..23 and 74..82%s" % (sorted(bins.items()), len(odd), (": " + ", ".join("%.0f" % a for a in odd[:20])) if odd else ""))
    if odd:
        log("  %s left as it is: angles the builder does not give" % path)
        return False
    totals["turned"] += len(plan)
    if APPLY:
        for leaf, rotator in plan:
            leaf.set_actor_rotation(rotator, False)
    return True


def on_tick(delta_time):
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        step()
    finally:
        runner["busy"] = False


def step():
    runner["tick"] += 1
    if runner["map"] >= len(MAPS):
        return
    path = MAPS[runner["map"]]
    try:
        if runner["phase"] == "load":
            if runner["tick"] >= 60:
                unreal.EditorLoadingAndSavingUtils.load_map(path)
                runner["phase"] = "settle"
                runner["wait"] = 0
        elif runner["phase"] == "settle":
            runner["wait"] += 1
            if runner["wait"] >= 200:
                world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
                clean = fix(world, path)
                if APPLY and clean:
                    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, path)
                    log("%s saved %s" % (path, saved))
                runner["map"] += 1
                runner["phase"] = "load"
                runner["tick"] = 0
    except Exception as error:
        # never save a map left half done
        log("EXCEPTION %s: %s" % (path, error))
        runner["map"] = len(MAPS)
    if runner["map"] >= len(MAPS):
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        log("totals %s apply %s" % (totals, APPLY))
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
            unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
