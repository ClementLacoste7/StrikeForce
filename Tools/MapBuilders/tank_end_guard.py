# Strike Force - Lot 24, cycle 47: an invisible box under the overhang of the end of a lying tank, shared by
# fix_r4_tank_end.py (fixed in place in the map) and build_quarry_outpost_r4.py (the next full build).
#
# The navigation agent is 144 cm high and the characters 192 cm (fix_nav_height.py, cycle 41). The dished end of the tank
# wagon of lane B of Quarry Outpost R4 bulges out above 1.4 m over the slope that climbs to the rim passage: the
# navigation does not see that part and lays the way to flag A along the end, and the capsule meets it. The automatic
# player was held there, the end over half the picture or all of it, and jumped or took another way in ten matches since
# cycle 36 (film_r4_c30 at 19.2 to 20.3 s). The simple collision of the tank, what the characters meet, reaches 50 to 80 cm
# beyond the visible end (c47_r4_spot2.txt), up to y 688 at the foot of the slope where the way passes at 705. Boxes stand
# under the end, one per 60 cm across it, from below the ground to 2.2 m over it, each face MARGIN beyond the farthest point
# of the simple collision met in its segment by a flat line between the ground and 2 m above it. It blocks the pawns
# only, so the navigation keeps its agent away from it; shots, sight, camera and grenades go through it to the tank.
import math

import unreal

STEP_X = 20.0       # profile step across the end (cm)
STEP_Z = 10.0       # heights of the flat lines over the ground (cm)
TOP = 200.0         # highest line over the ground: the capsule is 192 cm high
NAV_TOP = 144.0     # height of the navigation agent
MARGIN = 20.0       # face of the box beyond the end
DEPTH = 80.0        # the box goes this far back under the end
HEADROOM = 220.0    # top of the box over the highest ground under it
SEGMENT = 60.0      # one box per segment of the end, its face following the end


def _ground(world, x, y, ignore):
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 3000.0), unreal.Vector(x, y, -2000.0),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore, unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    return t[4].z if t and t[0] else None


def _hit_y(world, actor, comp, x, y_from, y_to, z):
    """Where a flat line along y meets the simple collision of the component, or None. The component trace is the
    LineTraceComponent node (script name line_trace_component); without it, a world trace that must meet the actor first"""
    start, end = unreal.Vector(x, y_from, z), unreal.Vector(x, y_to, z)
    trace = getattr(comp, "line_trace_component", None)
    if trace is not None:
        try:
            out = trace(start, end, False, False, False)
        except Exception:
            out = False
        if out is None:
            return None
        if out is not False:
            values = out if isinstance(out, tuple) else (out,)
            for value in values:
                if isinstance(value, unreal.Vector):
                    return value.y
            return None
    hit = unreal.SystemLibrary.line_trace_single(world, start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
                                                 unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    if t and t[0] and t[9] == actor:
        return t[5].y
    return None


def measure(world, actor, side, report=None):
    """The end of the actor on its +y (side 1) or -y (side -1) side: per x, the farthest y of the simple collision
    between the ground and NAV_TOP and between the ground and TOP. Returns (rows, x0, x1, ground_min, ground_max)"""
    origin, extent = actor.get_actor_bounds(False)
    comp = actor.get_component_by_class(unreal.StaticMeshComponent)
    end = origin.y + side * extent.y
    outside = end + side * 300.0
    inside = end - side * 400.0
    rows = []
    x = origin.x - extent.x + STEP_X * 0.5
    while x < origin.x + extent.x:
        g = _ground(world, x, end + side * 60.0, [actor])
        if g is not None:
            low, high = None, None
            h = STEP_Z
            while h <= TOP + 0.1:
                y = _hit_y(world, actor, comp, x, outside, inside, g + h)
                if y is not None:
                    far = y * side
                    high = far if high is None else max(high, far)
                    if h <= NAV_TOP:
                        low = far if low is None else max(low, far)
                h += STEP_Z
            rows.append((x, g, None if low is None else low * side, None if high is None else high * side))
            if report is not None:
                report.append("  x %6.0f ground %5.0f end below %3.0f cm: %s, below %3.0f cm: %s" % (x, g, NAV_TOP,
                              "none" if low is None else "%.0f" % (low * side), TOP, "none" if high is None else "%.0f" % (high * side)))
        x += STEP_X
    hits = [r for r in rows if r[3] is not None]
    if not hits:
        return rows, None, None, None, None
    x0 = min(r[0] for r in hits) - STEP_X
    x1 = max(r[0] for r in hits) + STEP_X
    grounds = [r[1] for r in rows if x0 <= r[0] <= x1]
    return rows, x0, x1, min(grounds), max(grounds)


def plan(world, actor, side, report=None):
    """The boxes (x0, x1, y0, y1, z0, z1) under the end, one per SEGMENT cm across it, each face MARGIN beyond the farthest
    point of the end in its segment, or an empty list when the end is not met"""
    rows, x0, x1, gmin, gmax = measure(world, actor, side, report)
    if x0 is None:
        return []
    far_all = max(r[3] * side for r in rows if r[3] is not None)
    far_low = max((r[2] * side for r in rows if r[2] is not None), default=None)
    if report is not None:
        report.append("end of %s: farthest %.0f below %.0f cm, %s below %.0f cm (simple collision)" % (actor.get_actor_label(), far_all * side, TOP,
                      "none" if far_low is None else "%.0f" % (far_low * side), NAV_TOP))
    boxes = []
    a = x0
    while a < x1 - 0.1:
        b = min(a + SEGMENT, x1)
        seg = [r for r in rows if a - STEP_X <= r[0] <= b + STEP_X and r[3] is not None]
        if seg:
            far = max(r[3] * side for r in seg)
            face = (far + MARGIN) * side
            back = (far - DEPTH) * side
            g = [r[1] for r in rows if a - STEP_X <= r[0] <= b + STEP_X]
            boxes.append((a, b, min(face, back), max(face, back), min(g) - 20.0, max(g) + HEADROOM))
        a = b
    return boxes


def spawn(eas, box, label, folder, tags):
    x0, x1, y0, y1, z0, z1 = box
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    actor = eas.spawn_actor_from_object(cube, unreal.Vector((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), unreal.Rotator())
    actor.set_actor_scale3d(unreal.Vector((x1 - x0) / 100.0, (y1 - y0) / 100.0, (z1 - z0) / 100.0))
    comp = actor.static_mesh_component
    # a static mesh actor takes the collision of its mesh (BlockAll) at each load while it uses the default collision:
    # the responses below are kept only with it off (climb guards of the cycle 36, fix_hidden_boxes.py)
    comp.set_editor_property("use_default_collision", False)
    comp.set_visibility(False, True)
    comp.set_cast_shadow(False)
    actor.set_actor_hidden_in_game(True)
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    comp.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_STATIC)
    comp.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
    actor.set_actor_label(label)
    if folder:
        actor.set_folder_path(folder)
    actor.set_editor_property("tags", [unreal.Name(t) for t in tags])
    return actor
