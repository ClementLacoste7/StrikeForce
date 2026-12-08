# Strike Force - Lot 24, cycle 39: the junction boxes of the buildings of R4, Varnovo and Dockside moved onto a blind
# stretch of their wall, in place in the maps. Full editor (Tools/Automation/run_editor.ps1). The builder (dress_building
# in build_quarry_outpost_r4.py, which Dockside and Varnovo use) places them the same way for the next full build.
#
# dress_building hung the box (and the conduit that drops to it from the run under the slab) at 30 % of the west wall,
# 1.5 m above the floor, whatever stood there. At Varnovo it hung 31 cm in front of the west door of the west shop at the
# height of the eyes: a player in the doorway had that pale box over the whole picture for 4 s (rev42_2, 106 to 110 s).
# The garages of R4 and the workshops of Dockside had theirs in front of their west door too, and the four shops of
# Varnovo over an opening. A box with an opening behind any part of it goes to the nearest place along the same wall
# where the wall is whole 70 cm on each side of its middle from 1.3 m to 3.3 m (as the builder, 45 cm from an opening
# and 25 cm of half box), else 45 cm, and where nothing else hangs on the wall, its conduit with it.
#
# Environment:
#   SF_JBOX_MAPS    maps, comma separated (default the three)
#   SF_JBOX_APPLY   1 to move the boxes and save the maps, else a report only (default 0)
#   SF_JBOX_REPORT  text report (default Saved/Lot24/fix_junction_boxes.txt)
#   SF_JBOX_DEBUG   1 to write, for a box left where it is, what hangs on its wall and why each place nearby was refused
import os

import unreal

MAPS = os.environ.get("SF_JBOX_MAPS", "/Game/Maps/L_QuarryOutpost_R4,/Game/Maps/L_Varnovo,/Game/Maps/L_Dockside").split(",")
APPLY = os.environ.get("SF_JBOX_APPLY", "0") == "1"
REPORT = os.environ.get("SF_JBOX_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_junction_boxes.txt"))
VISIBILITY = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False}
lines = []
totals = {"boxes": 0, "fine": 0, "moved": 0, "left": 0}


def log(text):
    lines.append(text)
    unreal.log("[FixJBox] " + text)


def vec(v):
    return unreal.Vector(v[0], v[1], v[2])


def add(a, b, s=1.0):
    return (a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def hit_distance(world, start, end, ignore):
    hit = unreal.SystemLibrary.line_trace_single(world, vec(start), vec(end), VISIBILITY, True, ignore, unreal.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[0] if hit and not isinstance(hit[0], bool) else (hit[1] if len(hit) > 1 and hit[0] else None)
    return None if hit is None else hit.to_tuple()[3]


def wall_whole(world, line_point, axis, inward, s0, s1, z0, z1, ignore):
    """The outer face of the wall is met within 12 cm by lines from 15 cm outside it, every 5 cm from s0 to s1 along it,
    every 40 cm from z0 to z1"""
    s = s0
    while s <= s1 + 0.1:
        z = z0
        while z <= z1 + 0.1:
            p = add(line_point, axis, s)
            p = (p[0], p[1], z)
            start = add(p, inward, -15.0)
            d = hit_distance(world, start, add(start, inward, 27.0), ignore)
            if d is None or d > 27.0:
                return False
            z += 40.0
        s += 5.0
    return True


def fix(world, path):
    actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
    by_label = {a.get_actor_label(): a for a in actors}
    boxes = sorted([a for a in actors if a.get_actor_label().endswith("_JunctionBox")], key=lambda a: a.get_actor_label())
    log("%s: %d junction boxes" % (path, len(boxes)))
    for box in boxes:
        totals["boxes"] += 1
        label = box.get_actor_label()
        name = label[:-len("_JunctionBox")]
        run = by_label.get(name + "_Conduit_0")
        drop = by_label.get(name + "_ConduitDrop")
        if run is None:
            totals["left"] += 1
            log("  %s: no conduit run, left" % label)
            continue
        # the run of conduit under the slab lies along the wall, 2 to 5 cm off its outer face
        rloc = run.get_actor_location()
        rrot = run.get_actor_rotation()
        rscale = run.get_actor_scale3d()
        fwd, right = rrot.get_forward_vector(), rrot.get_right_vector()
        if rscale.x >= rscale.y:
            axis, normal = (fwd.x, fwd.y, 0.0), (right.x, right.y, 0.0)
        else:
            axis, normal = (right.x, right.y, 0.0), (fwd.x, fwd.y, 0.0)
        ignore = [box, run] + ([drop] if drop else [])
        line_point = (rloc.x, rloc.y, rloc.z)
        # the side of the run where lines meet the wall within 10 cm, along the run (a bay may reach above it)
        score = {1.0: 0, -1.0: 0}
        for along in range(-300, 301, 25):
            for sign in (1.0, -1.0):
                p = add(line_point, axis, float(along))
                p = (p[0], p[1], rloc.z - 40.0)
                d = hit_distance(world, p, add(p, normal, 10.0 * sign), ignore)
                score[sign] += 1 if d is not None else 0
        inward = (normal[0], normal[1], 0.0) if score[1.0] >= score[-1.0] else (-normal[0], -normal[1], 0.0)
        bloc = box.get_actor_location()
        b_origin, b_extent = box.get_actor_bounds(False)
        zf = bloc.z - 150.0
        s_box = dot((bloc.x - rloc.x, bloc.y - rloc.y, 0.0), axis)
        if wall_whole(world, line_point, axis, inward, s_box - 30.0, s_box + 30.0, zf + 140.0, zf + 180.0, ignore):
            totals["fine"] += 1
            log("  %s: on a whole wall at %.0f %.0f %.0f, out %.2f %.2f" % (label, bloc.x, bloc.y, bloc.z, -inward[0], -inward[1]))
            continue
        # what else hangs on that wall: small meshes within 40 cm outside its face, from 1.3 m to 3.3 m
        others = []
        for actor in actors:
            # the walls of the building and the corrugated sheets that clad some of them are the wall itself
            if actor in ignore or actor.get_actor_label().startswith(name + "_W") or "_Sheet" in actor.get_actor_label():
                continue
            origin, extent = actor.get_actor_bounds(False)
            if max(extent.x, extent.y) > 300.0:
                continue
            corners = [(origin.x + sx * extent.x, origin.y + sy * extent.y, origin.z + sz * extent.z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
            out = [-dot((c[0] - rloc.x, c[1] - rloc.y, 0.0), inward) for c in corners]
            if max(out) < -2.0 or min(out) > 40.0 or max(c[2] for c in corners) < zf + 130.0 or min(c[2] for c in corners) > zf + 330.0:
                continue
            along = [dot((c[0] - rloc.x, c[1] - rloc.y, 0.0), axis) for c in corners]
            others.append((actor.get_actor_label(), min(along), max(along)))
        best = None
        # 70 cm of whole wall on each side first, then 45 cm (the edge of the box 20 cm from the opening) on a wall
        # with openings close together, as the east shops of Varnovo
        for margin in (70.0, 45.0):
            for step in range(1, 61):
                for sign in (1.0, -1.0):
                    s = s_box + sign * step * 10.0
                    if any(a0 < s + 35.0 and a1 > s - 35.0 for (_, a0, a1) in others):
                        continue
                    if wall_whole(world, line_point, axis, inward, s - margin, s + margin, zf + 130.0, zf + 330.0, ignore):
                        best = s
                        break
                if best is not None:
                    break
            if best is not None:
                break
        if best is None:
            totals["left"] += 1
            log("  %s: over an opening, no whole wall within 6 m, left" % label)
            if os.environ.get("SF_JBOX_DEBUG", "0") == "1":
                log("    box at %.0f, things on the wall: %s" % (s_box, ", ".join("%s %.0f..%.0f" % o for o in sorted(others, key=lambda o: o[1]))))
                for k in range(-12, 13):
                    s = s_box + k * 50.0
                    blocked = [o[0] for o in others if o[1] < s + 35.0 and o[2] > s - 35.0]
                    whole = wall_whole(world, line_point, axis, inward, s - 70.0, s + 70.0, zf + 130.0, zf + 330.0, ignore)
                    log("    at %.0f: wall %s, in the way %s" % (s, whole, blocked[:3]))
            continue
        shift = best - s_box
        totals["moved"] += 1
        log("  %s: over an opening, moved %.0f cm along the wall, %.0f cm of whole wall each side (%d things hang on it)" % (label, shift, margin, len(others)))
        if APPLY:
            for actor in [box] + ([drop] if drop else []):
                loc = actor.get_actor_location()
                actor.set_actor_location(unreal.Vector(loc.x + axis[0] * shift, loc.y + axis[1] * shift, loc.z), False, False)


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
                fix(world, path)
                if APPLY:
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
