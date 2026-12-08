# Strike Force - Lot 24, cycle 38: the open door leaves of the buildings of R4, Varnovo and Dockside, put back against the
# wall beside their door, in place in the maps. Full editor (Tools/Automation/run_editor.ps1). The builder
# (wall_storey in build_quarry_outpost_r4.py, which Dockside and Varnovo use) places them the same way for the next full
# build.
#
# A leaf was meant to lie open against the inside of the wall, hinged on the jamb. It was placed from the jamb across the
# opening: 92 cm of a door of 160 (or 100, all of it) covered by a steel panel without collision, 3 cm inside the wall.
# Players walked and shot through it, and the view of a player in the doorway was a dark panel over most of the picture
# (rev42_6, R4, 72 to 92 s: an upper floor door, the fight through it for 20 s; cycle 21 had only lightened its paint
# at Varnovo). Each leaf in an opening turns on its hinge against the wall on the side of the opening where it was hinged,
# or the other side when that one has no room (a window, another door, a corner, something against the wall), else it is
# removed. Nothing collides with a leaf: the navigation stays as it is.
#
# Environment:
#   SF_LEAF_MAPS    maps, comma separated (default the three)
#   SF_LEAF_APPLY   1 to move the leaves and save the maps, else a report only (default 0)
#   SF_LEAF_REPORT  text report (default Saved/Lot24/fix_door_leaves.txt)
import math
import os
import re

import unreal

MAPS = os.environ.get("SF_LEAF_MAPS", "/Game/Maps/L_QuarryOutpost_R4,/Game/Maps/L_Varnovo,/Game/Maps/L_Dockside").split(",")
APPLY = os.environ.get("SF_LEAF_APPLY", "0") == "1"
REPORT = os.environ.get("SF_LEAF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_door_leaves.txt"))
LEAF_LABEL = re.compile(r"_Leaf\d+$")
VISIBILITY = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False}
lines = []
totals = {"leaves": 0, "in_opening": 0, "hinge": 0, "other": 0, "removed": 0, "fine": 0}


def log(text):
    lines.append(text)
    unreal.log("[FixLeaves] " + text)


def vec(v):
    return unreal.Vector(v[0], v[1], v[2])


def add(a, b, s=1.0):
    return (a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def trace(world, start, end, ignore):
    """The distance to the first thing a line on the visibility channel meets, else None"""
    hit = unreal.SystemLibrary.line_trace_single(world, vec(start), vec(end), VISIBILITY, True, ignore, unreal.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[0] if hit and not isinstance(hit[0], bool) else (hit[1] if len(hit) > 1 and hit[0] else None)
    if hit is None:
        return None
    t = hit.to_tuple()
    return t[3]  # distance


def wall_at(world, base, axis, along, z, toward, ignore):
    """Is there a wall within 12 cm of the plane of the leaf, at 'along' cm on the axis, height z, side 'toward'"""
    p = add(base, axis, along)
    p = (p[0], p[1], z)
    return trace(world, p, add(p, toward, 12.0), ignore)


def small_props(world, skip):
    """Meshes without collision small enough to stand against a wall (lamps, boxes, signs), with their 8 corners"""
    found = []
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        if actor in skip:
            continue
        label = actor.get_actor_label()
        if label.endswith("_In") or LEAF_LABEL.search(label):
            continue
        comp = actor.static_mesh_component
        if not comp or not comp.static_mesh:
            continue
        if comp.get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION:
            continue
        origin, extent = actor.get_actor_bounds(False)
        if max(extent.x, extent.y, extent.z) > 150.0:
            continue
        corners = [(origin.x + sx * extent.x, origin.y + sy * extent.y, origin.z + sz * extent.z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        found.append((label, corners))
    return found


def option_clear(world, start, axis, room, z0, z1, ignore, props, toward_wall):
    """The leaf from 'start' (its corner by the hinge, in its plane) along the axis: a wall behind it all the way at three
    heights, nothing with collision in the band 5 to 11 cm off the wall (the plinth band reaches
    3 cm off it, the leaf lies 3 to 5 cm off it) in front of it, no small prop without collision
    there. Returns None when clear, else what is in the way"""
    for along in range(0, 93, 4):
        for z in (z0 + 40.0, z0 + 107.0, z0 + 190.0):
            if wall_at(world, start, axis, along, z, toward_wall, ignore) is None:
                return "no wall at %d cm, height %.0f" % (along, z - z0)
    # a box over the band, turned with the wall, swept 1 cm: what overlaps it at the start is in the way
    center = add(add(start, axis, 46.0), room, 4.0)
    center = (center[0], center[1], (z0 + z1) * 0.5)
    yaw = math.degrees(math.atan2(axis[1], axis[0]))
    hit = unreal.SystemLibrary.box_trace_single(world, vec(center), vec(add(center, room, 1.0)), unreal.Vector(44.0, 3.0, (z1 - z0) * 0.5 - 6.0),
                                                unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), VISIBILITY, False, ignore, unreal.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[0] if hit and not isinstance(hit[0], bool) else (hit[1] if len(hit) > 1 and hit[0] else None)
    if hit is not None:
        t = hit.to_tuple()
        other = t[9] if len(t) > 9 else None
        name = other.get_actor_label() if other else "?"
        return "in the way: %s" % name
    for label, corners in props:
        a = [dot((c[0] - start[0], c[1] - start[1], 0.0), axis) for c in corners]
        n = [dot((c[0] - start[0], c[1] - start[1], 0.0), room) for c in corners]
        zs = [c[2] for c in corners]
        # inside the room (the grass and the snow at the foot of the wall outside reach through it)
        if max(a) > 0.0 and min(a) < 92.0 and max(n) > -2.0 and min(n) < 8.0 and max(n) + min(n) > 0.0 and max(zs) > z0 + 5.0 and min(zs) < z1 - 5.0:
            return "prop: %s" % label
    return None


def fix(world, path):
    leaves = []
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        if LEAF_LABEL.search(actor.get_actor_label()):
            leaves.append(actor)
    props = small_props(world, set(leaves))
    log("%s: %d leaves, %d small props without collision" % (path, len(leaves), len(props)))
    for leaf in sorted(leaves, key=lambda a: a.get_actor_label()):
        totals["leaves"] += 1
        label = leaf.get_actor_label()
        loc = leaf.get_actor_location()
        rot = leaf.get_actor_rotation()
        scale = leaf.get_actor_scale3d()
        fwd = rot.get_forward_vector()
        right = rot.get_right_vector()
        # the long side of the leaf (92 cm) and its thin side (2 cm)
        if scale.x >= scale.y:
            axis, normal, length = (fwd.x, fwd.y, 0.0), (right.x, right.y, 0.0), scale.x * 100.0
        else:
            axis, normal, length = (right.x, right.y, 0.0), (fwd.x, fwd.y, 0.0), scale.y * 100.0
        z0 = loc.z - scale.z * 50.0 - 2.0
        z1 = loc.z + scale.z * 50.0
        center = (loc.x, loc.y, loc.z)
        ignore = [leaf]
        # the wall: on the side of the leaf where lines meet something within 12 cm, beside the leaf (sampled along it)
        score = {1.0: 0, -1.0: 0}
        for along in range(-300, 301, 10):
            for sign in (1.0, -1.0):
                if wall_at(world, center, axis, along, z0 + 107.0, (normal[0] * sign, normal[1] * sign, 0.0), ignore) is not None:
                    score[sign] += 1
        sign = 1.0 if score[1.0] >= score[-1.0] else -1.0
        toward_wall = (normal[0] * sign, normal[1] * sign, 0.0)
        room = (-toward_wall[0], -toward_wall[1], 0.0)
        # the wall along the leaf's line, every 2 cm from 3 m before its middle to 3 m after it
        wall = {}
        for along in range(-300, 301, 2):
            wall[along] = all(wall_at(world, center, axis, along, z, toward_wall, ignore) is not None for z in (z0 + 40.0, z0 + 107.0))
        over = [a for a in range(-44, 45, 2) if not wall[a]]
        if len(over) < 10:
            totals["fine"] += 1
            log("  %s: against the wall (%d of 45 points over an opening)" % (label, len(over)))
            continue
        totals["in_opening"] += 1
        # the opening the leaf lies over: the run of points without a wall around its middle
        mid = over[len(over) // 2]
        o0 = mid
        while o0 - 2 >= -300 and not wall[o0 - 2]:
            o0 -= 2
        o1 = mid
        while o1 + 2 <= 300 and not wall[o1 + 2]:
            o1 += 2
        o0 -= 1
        o1 += 1
        # the hinge: the jamb nearer to an end of the leaf
        start = -length * 0.5
        end = length * 0.5
        hinge_low = abs(start - o0) <= abs(end - o1)
        face = add(center, toward_wall, 0.0)
        choices = []
        # against the wall before the opening (from o0 - 8 - length to o0 - 8), or after it (o1 + 8 to o1 + 8 + length): the
        # jambs of a modelled frame stand a few cm into the opening and are counted as wall
        low_start = add(face, axis, o0 - 8.0 - length)
        high_start = add(face, axis, o1 + 8.0)
        for name, s in (("hinge", low_start if hinge_low else high_start), ("other", high_start if hinge_low else low_start)):
            why = option_clear(world, s, axis, room, z0, z1, ignore, props, toward_wall)
            choices.append((name, s, why))
        chosen = next((c for c in choices if c[2] is None), None)
        report = "  %s: over the opening %.0f..%.0f (leaf %.0f..%.0f, hinge %s) %s" % (
            label, o0, o1, start, end, "low" if hinge_low else "high", "; ".join("%s %s" % (c[0], c[2] or "clear") for c in choices))
        if chosen is None:
            totals["removed"] += 1
            log(report + " -> removed")
            if APPLY:
                unreal.get_editor_subsystem(unreal.EditorActorSubsystem).destroy_actor(leaf)
            continue
        totals[chosen[0]] += 1
        new_center = add(chosen[1], axis, length * 0.5)
        log(report + " -> %s, moved %.0f cm" % (chosen[0], dot((new_center[0] - center[0], new_center[1] - center[1], 0.0), axis)))
        if APPLY:
            leaf.set_actor_location(unreal.Vector(new_center[0], new_center[1], loc.z), False, False)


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
