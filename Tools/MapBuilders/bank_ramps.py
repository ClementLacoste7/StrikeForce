# Strike Force - Lot 24, cycle 40: invisible ramps over the banks of the ground too steep to walk, shared by
# fix_r4_bank.py (fixed in place in the map) and build_quarry_outpost_r4.py (the next full build).
#
# The ground mesh of Quarry Outpost R4 has a bank east of flag B, 60 cm high, at 41 to 47 degrees over 30 to 40 cm,
# steeper than the characters walk (44.77). The players walked into it and jumped (the automatic player 30 times in the
# journals of the Lot 24, all at its foot), the navigation crossed it where its cells passed under 45 degrees. A thin
# box tilted along the bank, hidden, blocking the pawns only (as the climb guards of the tyre walls), lies on it: its top
# meets the ground at the top of the bank and at its foot and passes over the steep part at 30 to 36 degrees, at most
# 15 cm above the visible ground. Shots, sight, camera and grenades go through it to the ground.
import math

import unreal

STEP = 5.0          # profile step along the bank's fall line (cm)
STEEP = 38.0        # a profile step steeper than this must be under the ramp (degrees)
MAX_SLOPE = 36.0    # steepest ramp (degrees)
MAX_FLOAT = 16.0    # highest ramp over the visible ground (cm)
THICKNESS = 30.0


def profile(world, x0, x1, y, ground_name):
    """Ground heights along x at y (traces down, complex). None where the trace hits anything but the ground mesh"""
    out = []
    x = x0
    while x <= x1 + 0.1:
        hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 3000.0), unreal.Vector(x, y, -2000.0),
                                                     unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
        t = hit.to_tuple() if hit else None
        actor = t[9] if t and t[0] else None
        label = actor.get_actor_label() if actor is not None and hasattr(actor, "get_actor_label") else ""
        if not t or not t[0] or ground_name not in label:
            out.append(None)
        else:
            out.append(t[4].z)
        x += STEP
    return out


def plan(xs, zs):
    """The ramp over one profile (zs at xs, the bank falling toward +x): (xa, za, xb, zb, slope, float) or None.
    The foot point B is tried from the end of the steep run eastward; the line from B rises westward at the least slope
    that keeps it over every steep step, and meets the ground at A on the top of the bank"""
    n = len(zs)
    steep = [i for i in range(n - 1) if math.degrees(math.atan2(abs(zs[i + 1] - zs[i]), STEP)) >= STEEP]
    if not steep:
        return None
    s0, s1 = steep[0], steep[-1] + 1
    best = None
    for b in range(s1 + 1, min(n, s1 + 30)):
        xb, zb = xs[b], zs[b]
        # over the steep run and up to the foot point the line stays over the ground
        k = max((zs[i] - zb) / (xb - xs[i]) for i in range(s0, b))
        if k <= 0.0:
            continue
        if math.degrees(math.atan(k)) > MAX_SLOPE:
            continue
        # A: going west from the steep run, the first point where the ground is at or over the line
        a = None
        for i in range(s0, -1, -1):
            if zs[i] >= zb + k * (xb - xs[i]) - 0.5:
                a = i
                break
        if a is None:
            continue
        lift = max(zb + k * (xb - xs[i]) - zs[i] for i in range(a, b + 1))
        if lift > MAX_FLOAT:
            continue
        cand = (lift, math.degrees(math.atan(k)), a, b, k)
        if best is None or cand[:2] < best[:2]:
            best = cand
    if best is None:
        return None
    lift, slope, a, b, k = best
    xb, zb = xs[b], zs[b]
    xa = xs[a]
    return xa, zb + k * (xb - xa), xb, zb, slope, lift


def plan_bank(world, x0, x1, y0, y1, seg, ground_name="Quarry_Ground", report=None):
    """Ramps along a bank that runs along y and falls toward +x, one per segment of seg cm (the profile of a segment
    is the highest ground of five lines across it)"""
    ramps = []
    xs = [x0 + i * STEP for i in range(int(round((x1 - x0) / STEP)) + 1)]
    y = y0
    while y + seg <= y1 + 0.1:
        lines = [profile(world, x0, x1, y + seg * f, ground_name) for f in (0.0, 0.25, 0.5, 0.75, 1.0)]
        if any(v is None for line in lines for v in line):
            if report is not None:
                report.append("segment y %.0f..%.0f: something else than the ground, no ramp" % (y, y + seg))
            y += seg
            continue
        zs = [max(line[i] for line in lines) for i in range(len(xs))]
        got = plan(xs, zs)
        if got is None:
            if report is not None:
                steepest = max(math.degrees(math.atan2(abs(zs[i + 1] - zs[i]), STEP)) for i in range(len(zs) - 1))
                report.append("segment y %.0f..%.0f: no ramp (steepest step %.0f degrees)" % (y, y + seg, steepest))
        else:
            xa, za, xb, zb, slope, lift = got
            ramps.append({"y0": y, "y1": y + seg, "xa": xa, "za": za, "xb": xb, "zb": zb, "slope": slope, "lift": lift})
            if report is not None:
                report.append("segment y %.0f..%.0f: ramp x %.0f z %.0f to x %.0f z %.0f, %.1f degrees, at most %.1f cm over the ground"
                              % (y, y + seg, xa, za, xb, zb, slope, lift))
        y += seg
    return ramps


def spawn(eas, ramp, label, folder, tags, overlap=6.0, foot_extra=15.0):
    """The hidden box of one ramp, its top face on the line from A to B (extended past the foot, where it goes under
    the ground), blocking the pawns only"""
    xa, za, xb, zb = ramp["xa"], ramp["za"], ramp["xb"], ramp["zb"]
    pitch = math.atan2(zb - za, xb - xa)          # negative: the ramp falls toward +x
    ux, uz = math.cos(pitch), math.sin(pitch)
    xb2, zb2 = xb + ux * foot_extra, zb + uz * foot_extra
    length = math.hypot(xb2 - xa, zb2 - za)
    mx, mz = (xa + xb2) * 0.5, (za + zb2) * 0.5
    nx, nz = -math.sin(pitch), math.cos(pitch)    # the up normal of the top face
    cx, cz = mx - nx * THICKNESS * 0.5, mz - nz * THICKNESS * 0.5
    width = ramp["y1"] - ramp["y0"] + overlap
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    actor = eas.spawn_actor_from_object(cube, unreal.Vector(cx, (ramp["y0"] + ramp["y1"]) * 0.5, cz),
                                        unreal.Rotator(roll=0.0, pitch=math.degrees(pitch), yaw=0.0))
    actor.set_actor_scale3d(unreal.Vector(length / 100.0, width / 100.0, THICKNESS / 100.0))
    comp = actor.static_mesh_component
    # a static mesh actor takes the collision of its mesh (BlockAll) at each load while it uses the default collision:
    # the responses below are kept only with it off (the climb guards of the cycle 36 blocked the shots and the sight)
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
