# Strike Force - Quarry Outpost R3 map builder (Lot 18)
#
# Builds /Game/Maps/L_QuarryOutpost_R3.umap, the main version of Quarry Outpost. L_QuarryOutpost (Lot 15) and
# L_QuarryOutpost_R2 (Lot 16) are kept as they are. Reuses the helpers of build_quarry_outpost.py (terrain heights,
# placement, lights, environment), imported as a library. Every generated actor is tagged SF_QuarryOutpostR3: running the
# script again rebuilds them, actors added by hand are kept.
#
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities
#                    -ExecCmds="py <path>/build_quarry_outpost_r3.py" -unattended -nosplash
# Environment variables: SF_BUILD_REPORT (report file), SF_SCREENSHOTS (review shots folder), SF_QUIT_EDITOR=1,
# SF_CHECKS_JSON (file of the building checks, default next to the report).
#
# Layout (attack axis Y: team 0 spawns south, team 1 north; mirrored on Y = 0):
#   X -70..-42 m  LANE A, QUARRY BENCHES (upper plateau, +6 m): open, long range. Crane and stockpile in the middle, one
#                 timber WATCH POST per half (raised deck, parapet, roof on steel posts, stairs from two sides).
#   X -42..-13 m  LANE B, PROCESSING PLANT (terrace, slope): main conveyor over two concrete walls, screening towers,
#                 tank wagons, a PUMP HOUSE per half (raised floor, steps, doors toward lanes B and C).
#   X -13..+40 m  LANE C, LOGISTICS YARD (lower plateau): two loading HALLS (racks aisles), an alley between them, a
#                 two storey WORKSHOP per half and the two storey OPERATIONS building in the middle (contested).
# Buildings are timber framed with the parts of the Quarry pack (plank walls SM_Wall, plank floors SM_Platform, stairs
# SM_Stair, railings), the same wood as the pack's sheds. Doors and windows are real openings (window sill 100 cm,
# lintel 210 cm: the player shoots through them standing). Every staircase leads to a floor, every floor is reached by a
# staircase: checked here by navigation paths, floor traces at the top of each staircase and traces through each opening.

import json
import math
import os
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get("SF_BUILD_REPORT", os.path.join(HERE, "build_quarry_outpost_r3_report.txt"))
os.environ["SF_BUILD_REPORT"] = REPORT
os.environ["SF_QUARRY_LIBRARY"] = "1"
CHECKS_JSON = os.environ.get("SF_CHECKS_JSON", os.path.splitext(REPORT)[0] + "_checks.json")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_quarry_outpost as r1  # noqa: E402

MAP_PATH = "/Game/Maps/L_QuarryOutpost_R3"
GEN_TAG = "SF_QuarryOutpostR3"
r1.GEN_TAG = GEN_TAG

# playable bounds (cm): the perimeter stands on these lines
X0, X1, Y0, Y1 = -7000.0, 3960.0, -4400.0, 4400.0

eas = r1.eas
eal = r1.eal
log = r1.log
ground = r1.ground
place = r1.place
finish = r1.finish
light = r1.light
lamp = r1.lamp
sign = r1.sign
lc = r1.lc
stats = r1.stats
counts = {"covers": 0, "cover_points": 0, "walls": 0, "buildings": 0, "stairs": 0, "windows": 0, "doors": 0}
checks = {"stairs": [], "openings": [], "floors": [], "nav": []}


def folder(name):
    r1.ctx["folder"] = "QuarryOutpostR3/" + name


# =====================================================================================================================
# Concrete blocks (perimeter, spawn courts, covers)
# =====================================================================================================================

BLOCK = {2: ("SM_ConcreteBlock_2", 1403.0, 312.0), 1: ("SM_ConcreteBlock_1", 1002.0, 235.0)}
CORE_MATERIAL = "/Game/Environment/Warehouse/MaterialInstances/Surfaces/MI_WH_Concrete_Wall"


def concrete_core(label, x0, y0, x1, y1, z0, height):
    """40 cm concrete slab in the axis of a wall of quarry blocks: it fills the slits between the chamfered bricks
    (no see-through slit). Visible, concrete material of the Warehouse pack (Lot 16)."""
    length = math.hypot(x1 - x0, y1 - y0)
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    actor = eas.spawn_actor_from_object(cube, unreal.Vector((x0 + x1) * 0.5, (y0 + y1) * 0.5, z0 + height * 0.5), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    actor.set_actor_scale3d(unreal.Vector(length / 100.0, 0.4, height / 100.0))
    comp = actor.static_mesh_component
    comp.set_material(0, unreal.load_asset(CORE_MATERIAL))
    comp.set_collision_profile_name("BlockAll")
    finish(actor, label)
    stats["meshes"] += 1
    return actor


def block(label, x0, y0, x1, y1, height=312.0, kind=2, z=None, zoff=-8.0, tier=0, core=False):
    name, length0, height0 = BLOCK[kind]
    length = math.hypot(x1 - x0, y1 - y0)
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0)) - 90.0
    if tier > 0 and z is None:
        z = min(ground(x0, y0), ground(x1, y1), ground((x0 + x1) * 0.5, (y0 + y1) * 0.5)) + zoff + tier * (height - 4.0)
    actor = place(label, name, (x0 + x1) * 0.5, (y0 + y1) * 0.5, yaw, scale=(1.0, length / length0, height / height0), z=z, zoff=zoff, ground_mode="min")
    counts["walls"] += 1
    if core and actor:
        bottom = z if z is not None else min(ground(x0, y0), ground(x1, y1), ground((x0 + x1) * 0.5, (y0 + y1) * 0.5)) + zoff
        concrete_core(label + "_Core", x0, y0, x1, y1, bottom - 2.0, height - 2.0)
    return actor


def wall_run(label, x0, y0, x1, y1, height=312.0, kind=2, gaps=(), max_piece=1400.0, tiers=1, core=False):
    """A wall of blocks from (x0, y0) to (x1, y1), leaving the gaps (distances from the start, cm)."""
    length = math.hypot(x1 - x0, y1 - y0)
    dx, dy = (x1 - x0) / length, (y1 - y0) / length
    cuts = [0.0]
    for a, b in sorted(gaps):
        cuts += [a, b]
    cuts.append(length)
    k = 0
    for i in range(0, len(cuts), 2):
        a, b = cuts[i], cuts[i + 1]
        if b - a < 50.0:
            continue
        n = max(1, int(math.ceil((b - a) / max_piece)))
        for j in range(n):
            s0 = a + (b - a) * j / n - (20.0 if j > 0 else 0.0)
            s1 = a + (b - a) * (j + 1) / n + (20.0 if j < n - 1 else 0.0)
            for tier in range(tiers):
                block("%s_%02d_T%d" % (label, k, tier), x0 + dx * s0, y0 + dy * s0, x0 + dx * s1, y0 + dy * s1, height, kind, tier=tier, core=core)
            k += 1


def cover_point(label, x, y, z=None):
    point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, (ground(x, y) if z is None else z) + 60.0), unreal.Rotator())
    finish(point, "BotCover_" + label, ("BotCover",))
    counts["cover_points"] += 1


def roam_point(label, x, y, z=None):
    point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, (ground(x, y) if z is None else z) + 60.0), unreal.Rotator())
    finish(point, "BotRoamPoint_" + label, ("BotRoamPoint",))


def nav_block(label, x0, x1, y0, y1, above=80.0, height=1500.0):
    """No navigation above the ground of this area (NavArea_Null): bots never walk onto conveyors and plinths."""
    gz = max(ground(x0, y0), ground(x1, y1), ground((x0 + x1) * 0.5, (y0 + y1) * 0.5), ground(x0, y1), ground(x1, y0))
    z0 = gz + above
    vol = eas.spawn_actor_from_class(unreal.NavModifierVolume, unreal.Vector((x0 + x1) * 0.5, (y0 + y1) * 0.5, z0 + height * 0.5), unreal.Rotator())
    origin, extent = vol.get_actor_bounds(False)
    if extent.x > 1.0:
        vol.set_actor_scale3d(unreal.Vector((x1 - x0) * 0.5 / extent.x, (y1 - y0) * 0.5 / extent.y, height * 0.5 / extent.z))
    try:
        vol.set_editor_property("area_class", unreal.NavArea_Null)
    except Exception as error:
        log("WARNING nav block %s: %s" % (label, error))
    finish(vol, "NavBlock_" + label)


# Cover clusters: each one has a purpose (written next to its use). Heights: low = crouch (75-90 cm), chest = standing
# cover with shooting over (110-130 cm), full = no shot over (235 cm).
COVER_KINDS = {
    "low": [("WH:Pallet_Euro", 0, 0, 0), ("WH:Pallet_Euro", 0, 0, 14), ("WH:Pallet_Euro", 0, 0, 28), ("WH:PlasticCrate_A", 30, 20, 42)],
    "chest": [("WH:TarpCargo_A", 0, -45, 0), ("WH:TarpCargo_B", 0, 45, 0), ("WH:Barrel_Gray", 20, 140, 0)],
    "chest2": [("WH:TarpCargo_B", 0, 0, 0), ("WH:Barrel_Blue", 110, -40, 0), ("WH:Barrel_Green", 110, 50, 0), ("WH:Barrel_GrayDented", 50, 115, 0)],
    "crates": [("WH:StorageChest", 0, -70, 0), ("WH:StorageChest", 0, 70, 0), ("WH:StorageChest", 0, 0, 62), ("WH:JerryCan", 90, 0, 0)],
    "drums": [("WH:Barrel_Blue", 0, 0, 0), ("WH:Barrel_Gray", 0, 62, 0), ("WH:Barrel_Green", 58, 30, 0), ("WH:Barrel_RedCrushed", -60, 40, 0), ("WH:Drum_PlasticA", 50, -55, 0)],
    "full": [("BLOCK", 0, 0, 0)],
    "sill": [("SILL", 0, 0, 0)],
}


def cover(label, kind, x, y, yaw=0.0, mirror=True):
    """A cover cluster and its two bot cover points (one on each side), south half and its mirror in the north half."""
    def build(lbl, cx, cy, cyaw, sy):
        for k, (name, ox, oy, oz) in enumerate(COVER_KINDS[kind]):
            px, py = r1.rot(ox, oy * sy, cyaw)
            if name == "BLOCK":
                dx, dy = r1.rot(0.0, 200.0, cyaw)
                block("%s_%d" % (lbl, k), cx - dx, cy - dy, cx + dx, cy + dy, 235.0, 1, core=True)
            elif name == "SILL":
                dx, dy = r1.rot(0.0, 200.0, cyaw)
                block("%s_%d" % (lbl, k), cx - dx, cy - dy, cx + dx, cy + dy, 118.0, 1)
            else:
                place("%s_%d" % (lbl, k), name, cx + px, cy + py, cyaw + k * 7.0, zoff=oz)
        nx, ny = r1.rot(150.0, 0.0, cyaw)
        cover_point(lbl + "_A", cx + nx, cy + ny)
        cover_point(lbl + "_B", cx - nx, cy - ny)
        counts["covers"] += 1

    build(label + ("_S" if mirror else ""), x, y, yaw, 1.0)
    if mirror:
        build(label + "_N", x, -y, -yaw, -1.0)


# =====================================================================================================================
# Timber buildings: a local frame (u, v) per building, mirrored for the north half
# =====================================================================================================================

WALL_T = 18.0          # plank wall thickness (SM_Wall_3)
STOREY = 300.0         # wall height of a storey (SM_Wall_3 is 300 x 300 cm)
DECK = 25.0            # plank floor thickness (SM_Platform_*)
SILL, LINTEL = 100.0, 210.0
DOOR_TOP = 220.0


class Frame:
    """Local frame of a building: u along its length, v along its depth; origin and yaw in the world, v mirrored
    (sy = -1) for the north copy. World yaw of a local direction is computed from the transformed vector."""

    def __init__(self, ox, oy, yaw=0.0, sy=1.0):
        self.ox, self.oy, self.yaw, self.sy = ox, oy, yaw, sy

    def p(self, u, v):
        x, y = r1.rot(u, v * self.sy, self.yaw)
        return self.ox + x, self.oy + y

    def d(self, du, dv):
        return r1.rot(du, dv * self.sy, self.yaw)

    def yaw_of(self, du, dv):
        x, y = self.d(du, dv)
        return math.degrees(math.atan2(y, x))


def place_rot(label, name, x, y, z, rotator, scale):
    """Spawns a mesh with its pivot at (x, y, z) and any rotation (steel posts)."""
    sm = r1.mesh(name)
    actor = eas.spawn_actor_from_object(sm, unreal.Vector(x, y, z), rotator)
    actor.set_actor_scale3d(unreal.Vector(*scale))
    finish(actor, label)
    stats["meshes"] += 1
    return actor


def plank_wall(label, f, u0, v0, u1, v1, z0, height):
    """A plank wall (SM_Wall_3, 300 x 300 cm) from local (u0, v0) to (u1, v1), bottom at z0, split in pieces of 2-3.2 m."""
    length = math.hypot(u1 - u0, v1 - v0)
    if length < 20.0 or height < 10.0:
        return
    n = max(1, int(math.ceil(length / 320.0)))
    du, dv = (u1 - u0) / length, (v1 - v0) / length
    yaw = f.yaw_of(du, dv)
    for k in range(n):
        a, b = length * k / n, length * (k + 1) / n
        cu, cv = u0 + du * (a + b) * 0.5, v0 + dv * (a + b) * 0.5
        x, y = f.p(cu, cv)
        place("%s_%d" % (label, k), "SM_Wall_3", x, y, yaw, scale=((b - a) / 300.0, 1.0, height / 300.0), z=z0)


def deck_rect(label, f, u0, v0, u1, v1, z_top, tags=("SF_NoSpawn",)):
    """Plank floor (SM_Platform_3, 400 x 600 x 25 cm) covering the local rectangle, top at z_top."""
    w, h = abs(u1 - u0), abs(v1 - v0)
    if w < 20.0 or h < 20.0:
        return
    nu, nv = max(1, int(math.ceil(w / 620.0))), max(1, int(math.ceil(h / 440.0)))
    ua, va = min(u0, u1), min(v0, v1)
    yaw = f.yaw_of(1.0, 0.0)
    for i in range(nu):
        for j in range(nv):
            cu = ua + w * (i + 0.5) / nu
            cv = va + h * (j + 0.5) / nv
            x, y = f.p(cu, cv)
            # Platform_3: 400 along its X, 600 along its Y: turned 90 deg so its 600 runs along u
            a = place("%s_%d_%d" % (label, i, j), "SM_Platform_3", x, y, yaw + 90.0, scale=(h / nv / 400.0, w / nu / 600.0, 1.0), z=z_top - DECK)
            if a and tags:
                a.set_editor_property("tags", [unreal.Name(GEN_TAG)] + [unreal.Name(t) for t in tags])


def stair(label, f, u_base, v_center, run_du, run_dv, z_bottom, z_top, kind="SM_Stair_3"):
    """A staircase whose first step is at (u_base, v_center) on z_bottom and which climbs along (run_du, run_dv) to z_top.
    Scaled in height and run together (same slope). Returns the local point just past its top step."""
    rise0, run0 = {"SM_Stair_3": (300.5, 524.0), "SM_Stair_2": (201.5, 350.0), "SM_Stair_1": (102.5, 176.0)}[kind]
    s = (z_top - z_bottom) / rise0
    run = run0 * s
    cu, cv = u_base + run_du * run * 0.5, v_center + run_dv * run * 0.5
    x, y = f.p(cu, cv)
    wx, wy = f.d(run_du, run_dv)
    # the mesh climbs toward its local -Y: world yaw so that -Y points along the run
    yaw = math.degrees(math.atan2(wy, wx)) + 90.0
    place(label, kind, x, y, yaw, scale=(1.0, s, s), z=z_bottom - 2.0)
    counts["stairs"] += 1
    top = (u_base + run_du * (run + 60.0), v_center + run_dv * (run + 60.0))
    bottom = (u_base - run_du * 80.0, v_center - run_dv * 80.0)
    tx, ty = f.p(*top)
    bx, by = f.p(*bottom)
    checks["stairs"].append({"name": label, "top": [tx, ty, z_top], "bottom": [bx, by, z_bottom], "scale": round(s, 3)})
    return top, run


def stair_to(label, f, u_top, v_top, du, dv, z_top, kind="SM_Stair_3"):
    """A staircase arriving at local (u_top, v_top) (the edge of the floor it serves) on z_top, climbing along (du, dv):
    its foot is found on the real ground (the run depends on the rise, iterated)."""
    rise0, run0 = {"SM_Stair_3": (300.5, 524.0), "SM_Stair_2": (201.5, 350.0), "SM_Stair_1": (102.5, 176.0)}[kind]
    run = run0
    z_b = z_top - rise0
    for _ in range(4):
        z_b = ground(*f.p(u_top - du * run, v_top - dv * run))
        run = run0 * (z_top - z_b) / rise0
    return stair(label, f, u_top - du * run, v_top - dv * run, du, dv, z_b, z_top, kind)


def railing(label, f, u0, v0, u1, v1, z):
    length = math.hypot(u1 - u0, v1 - v0)
    if length < 30.0:
        return
    n = max(1, int(math.ceil(length / 310.0)))
    du, dv = (u1 - u0) / length, (v1 - v0) / length
    yaw = f.yaw_of(du, dv)
    for k in range(n):
        a, b = length * k / n, length * (k + 1) / n
        x, y = f.p(u0 + du * (a + b) * 0.5, v0 + dv * (a + b) * 0.5)
        place("%s_%d" % (label, k), "SM_Railing_3", x, y, yaw, scale=((b - a) / 300.0, 1.0, 1.0), z=z)


def steel_post(label, f, u, v, z0, height):
    """Vertical steel I-beam (Megascans Warehouse) as a roof post."""
    x, y = f.p(u, v)
    sm = r1.mesh("WH:IBeam")
    length = sm.get_bounding_box().max.x - sm.get_bounding_box().min.x
    place_rot(label, "WH:IBeam", x, y, z0 + height * 0.5, unreal.Rotator(roll=0, pitch=90, yaw=f.yaw_of(1, 0)), (height / length, 1.4, 1.4))


def wall_side(label, f, a, b, fixed, along_u, z0, height, openings, outward):
    """One side of a storey from a to b (local coordinate along the side), at the fixed other coordinate. openings:
    list of (start, end, kind) along the side, kind door | window. Records the openings for the checks."""
    cuts = sorted(openings)
    pos = a
    pieces = []
    for (o0, o1, kind) in cuts:
        pieces.append((pos, o0, 0.0, height))
        if kind == "door":
            pieces.append((o0, o1, DOOR_TOP, height))
            counts["doors"] += 1
        else:
            pieces.append((o0, o1, 0.0, SILL))
            pieces.append((o0, o1, LINTEL, height))
            counts["windows"] += 1
        mid = (o0 + o1) * 0.5
        zc = z0 + (110.0 if kind == "door" else (SILL + LINTEL) * 0.5)
        lu, lv = (mid, fixed) if along_u else (fixed, mid)
        nu, nv = (0.0, outward) if along_u else (outward, 0.0)
        ix, iy = f.p(lu - nu * 90.0, lv - nv * 90.0)
        ox, oy = f.p(lu + nu * 90.0, lv + nv * 90.0)
        checks["openings"].append({"name": "%s_%s_%d" % (label, kind, int(mid)), "kind": kind, "inside": [ix, iy, zc], "outside": [ox, oy, zc]})
        pos = o1
    pieces.append((pos, b, 0.0, height))
    for k, (p0, p1, h0, h1) in enumerate(pieces):
        if p1 - p0 < 15.0 or h1 - h0 < 10.0:
            continue
        if along_u:
            plank_wall("%s_%d" % (label, k), f, p0, fixed, p1, fixed, z0 + h0, h1 - h0)
        else:
            plank_wall("%s_%d" % (label, k), f, fixed, p0, fixed, p1, z0 + h0, h1 - h0)


def dress_exterior(name, f, L, D, zf, openings):
    """What makes a site building lived in: a bulkhead lamp over each ground floor door, a junction box and a cable run
    on a side wall, pallets and drums against a blind wall. Small props, no collision on the wall fixtures."""
    k = 0
    for (storey, side), ops in openings.items():
        if storey != 0:
            continue
        for (o0, o1, kind) in ops:
            if kind != "door":
                continue
            mid = (o0 + o1) * 0.5
            u, v, du, dv = {"S": (mid, 0.0, 0.0, -1.0), "N": (mid, D, 0.0, 1.0), "W": (0.0, mid, -1.0, 0.0), "E": (L, mid, 1.0, 0.0)}[side]
            x, y = f.p(u + du * 22.0, v + dv * 22.0)
            place("%s_DoorLamp_%d" % (name, k), "WH:BulkheadLamp", x, y, f.yaw_of(du, dv), z=zf + 245.0, collide=False, shadow=False)
            k += 1
    # junction box and cable tray on the west wall, outside
    x, y = f.p(-14.0, D * 0.25)
    place(name + "_JunctionBox", "WH:JunctionBox", x, y, f.yaw_of(-1.0, 0.0), z=zf + 150.0, collide=False, shadow=False)
    x, y = f.p(-16.0, D * 0.5)
    place(name + "_CableTray", "WH:CableTray", x, y, f.yaw_of(0.0, 1.0), z=zf + 270.0, collide=False, shadow=False)
    # stock against the south (back) wall where it has no opening at mid length
    blocked = any(o0 < L * 0.5 + 120.0 and o1 > L * 0.5 - 120.0 for (o0, o1, kind) in openings.get((0, "S"), []))
    if not blocked:
        x, y = f.p(L * 0.5, -75.0)
        place(name + "_Pallets", "WH:Pallet_Euro", x, y, f.yaw_of(1.0, 0.0), zoff=0.0)
        place(name + "_PalletsTop", "WH:Pallet_Euro", x, y, f.yaw_of(1.0, 0.0) + 8.0, zoff=14.0)
        x, y = f.p(L * 0.5 + 140.0, -55.0)
        place(name + "_Drum", "WH:Barrel_GrayDented", x, y, 0.0)


def footprint_ground(f, L, D):
    zs = [ground(*f.p(u, v)) for u in (0.0, L * 0.25, L * 0.5, L * 0.75, L) for v in (0.0, D * 0.5, D)]
    return min(zs), max(zs)


def timber_building(name, f, L, D, storeys, openings, stair_spec=None, roof=True, raised_floor=False, steps=(), interior=(), lamps=True):
    """A timber building of L x D cm (walls on the rectangle lines, local origin at the south-west corner).
    openings: {(storey, side): [(start, end, kind)]}, side S (v = 0), N (v = D), W (u = 0), E (u = L).
    stair_spec: (u_base, v_center, du, dv) of the inner staircase from the ground floor to the upper floor; the upper
    deck leaves its well open, with railings around it. raised_floor: plank floor at the highest ground of the footprint
    (sloped ground); steps: [(u, v, du, dv)] outside steps up to the doors of a raised floor.
    Returns the floor heights."""
    folder("R3_40_Buildings/" + name)
    gmin, gmax = footprint_ground(f, L, D)
    zf = (gmax + 6.0) if raised_floor else (gmin + (gmax - gmin) * 0.5 + 2.0)
    if raised_floor:
        deck_rect(name + "_FloorGF", f, 0.0, 0.0, L, D, zf + DECK, tags=())
        zf += DECK
    # a plinth of planks down to the ground under the walls (sloped ground): walls start under the lowest ground
    wall_bottom = min(gmin - 6.0, zf)
    floors = [zf]
    z_storey = zf
    for s in range(storeys):
        z0 = wall_bottom if s == 0 else z_storey
        extra = z_storey - z0
        h = STOREY + extra
        sides = {"S": (0.0, L, 0.0, True, -1.0), "N": (0.0, L, D, True, 1.0), "W": (0.0, D, 0.0, False, -1.0), "E": (0.0, D, L, False, 1.0)}
        for side, (a, b, fixed, along_u, outward) in sides.items():
            ops = [(o0, o1, kind) for (o0, o1, kind) in openings.get((s, side), [])]
            # openings are measured from the floor of the storey: shift them by the plinth height
            if along_u:
                a2, b2 = a - WALL_T * 0.5, b + WALL_T * 0.5
            else:
                a2, b2 = a + WALL_T * 0.5, b - WALL_T * 0.5
            wall_side("%s_W%d%s" % (name, s, side), f, a2, b2, fixed, along_u, z_storey, STOREY, ops, outward)
            if extra > 5.0:
                # plinth below the floor: full planks, no opening
                if along_u:
                    plank_wall("%s_P%d%s" % (name, s, side), f, a2, fixed, b2, fixed, z0, extra)
                else:
                    plank_wall("%s_P%d%s" % (name, s, side), f, fixed, a2, fixed, b2, z0, extra)
        z_storey += STOREY
        if s < storeys - 1:
            # upper floor: deck on the walls, with the stair well open
            z_top = z_storey + DECK
            if stair_spec:
                ub, vc, du, dv = stair_spec
                run = 524.0 * (z_top - floors[-1]) / 300.5
                wu0, wu1 = sorted((ub - 20.0 * du, ub + du * (run + 10.0))) if du else (vc - 120.0, vc + 120.0)
                wv0, wv1 = sorted((vc - 20.0 * dv, vc + dv * (run + 10.0))) if dv else (vc - 120.0, vc + 120.0)
                if du:
                    wv0, wv1 = vc - 120.0, vc + 120.0
                # four floor strips around the well
                deck_rect(name + "_Floor%d_A" % (s + 1), f, 0.0, 0.0, L, wv0, z_top)
                deck_rect(name + "_Floor%d_B" % (s + 1), f, 0.0, wv1, L, D, z_top)
                deck_rect(name + "_Floor%d_C" % (s + 1), f, 0.0, wv0, wu0, wv1, z_top)
                deck_rect(name + "_Floor%d_D" % (s + 1), f, wu1, wv0, L, wv1, z_top)
                top, _ = stair(name + "_Stair", f, ub, vc, du, dv, floors[-1], z_top)
                # railings along the well on the open sides (not on the arrival side, not against a wall)
                rz = z_top
                if du:
                    if wv0 > 40.0:
                        railing(name + "_WellRail_A", f, wu0, wv0, wu1 - (60.0 if du > 0 else 0.0), wv0, rz)
                    if wv1 < D - 40.0:
                        railing(name + "_WellRail_B", f, wu0, wv1, wu1 - (60.0 if du > 0 else 0.0), wv1, rz)
                    back = wu0 if du > 0 else wu1
                    if 40.0 < back < L - 40.0:
                        railing(name + "_WellRail_C", f, back, wv0, back, wv1, rz)
                else:
                    if wu0 > 40.0:
                        railing(name + "_WellRail_A", f, wu0, wv0, wu0, wv1 - (60.0 if dv > 0 else 0.0), rz)
                    if wu1 < L - 40.0:
                        railing(name + "_WellRail_B", f, wu1, wv0, wu1, wv1 - (60.0 if dv > 0 else 0.0), rz)
                    back = wv0 if dv > 0 else wv1
                    if 40.0 < back < D - 40.0:
                        railing(name + "_WellRail_C", f, wu0, back, wu1, back, rz)
            else:
                deck_rect(name + "_Floor%d" % (s + 1), f, 0.0, 0.0, L, D, z_top)
            z_storey = z_top
            floors.append(z_top)
    if roof:
        deck_rect(name + "_Roof", f, -30.0, -30.0, L + 30.0, D + 30.0, z_storey + DECK)
    for k, (u, v, odu, odv) in enumerate(steps):
        # outside steps from the ground up to a door of the raised floor: they arrive at the wall line of the door
        gz = ground(*f.p(u + odu * 150.0, v + odv * 150.0))
        if zf - gz > 30.0:
            kind = "SM_Stair_1" if zf - gz < 150.0 else "SM_Stair_2"
            stair_to("%s_Steps_%d" % (name, k), f, u + odu * (WALL_T * 0.5 + 2.0), v + odv * (WALL_T * 0.5 + 2.0), -odu, -odv, zf, kind)
    for k, (mesh_name, u, v, yaw, storey) in enumerate(interior):
        x, y = f.p(u, v)
        place("%s_In_%d" % (name, k), mesh_name, x, y, f.yaw_of(*r1.rot(1.0, 0.0, yaw)), z=floors[min(storey, len(floors) - 1)])
    if lamps:
        for s, z in enumerate(floors):
            x, y = f.p(L * 0.5, D * 0.5)
            lamp("%s_Lamp_%d" % (name, s), x, y, z + 285.0, 30.0, False, fixture="WH:BulkheadLamp")
    for s, z in enumerate(floors):
        # upper floors: a point of the floor strip along the far wall, never the stair well
        x, y = f.p(L * 0.5, D * 0.5 if s == 0 else D - 150.0)
        checks["floors"].append({"name": "%s_Floor%d" % (name, s), "point": [x, y, z]})
    dress_exterior(name, f, L, D, floors[0], openings)
    counts["buildings"] += 1
    log("Building %s: floors %s (ground %.0f..%.0f)" % (name, ["%.0f" % z for z in floors], gmin, gmax))
    return floors


# =====================================================================================================================
# Perimeter, backdrop
# =====================================================================================================================

def limit_collider(label, x0, y0, x1, y1, z0, z1):
    """Invisible limit standing exactly on a visible wall (from its top upward): it only stops climbing over a wall,
    never in an open place."""
    r1.collider(label, min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), z0, z1)


def build_perimeter():
    folder("R3_01_Perimeter")
    base = eas.spawn_actor_from_object(r1.mesh("SM_Base_Quarry"), unreal.Vector(0, 0, r1.BASE_Z), unreal.Rotator())
    finish(base, "Quarry_Ground")
    stats["meshes"] += 1
    # the visible limit: concrete blocks retaining the stockpiles of the quarry (west), the site fence wall (south/north),
    # the back walls of the halls (east). Two tiers (6.2 m) on the west plateau side, one tier elsewhere
    wall_run("Limit_Wall_W", X0, Y0, X0, Y1, tiers=2, core=True)
    wall_run("Limit_Wall_S", X0, Y0, X1, Y0, core=True)
    wall_run("Limit_Wall_N", X0, Y1, X1, Y1, core=True)
    wall_run("Limit_Wall_E", X1, -650, X1, 650, core=True)
    # invisible limits only above the walls (a wall can't be climbed over), 60 cm thick, in the wall axis
    for label, xa, ya, xb, yb, h in (("Limit_West", X0 - 30, Y0 - 300, X0 + 30, Y1 + 300, 600), ("Limit_South", X0 - 300, Y0 - 30, X1 + 300, Y0 + 30, 300),
                                     ("Limit_North", X0 - 300, Y1 - 30, X1 + 300, Y1 + 30, 300), ("Limit_East", X1 - 30, Y0 - 300, X1 + 30, Y1 + 300, 300)):
        gz = max(ground(xa, ya), ground(xb, yb), ground((xa + xb) * 0.5, (ya + yb) * 0.5))
        limit_collider(label, xa, ya, xb, yb, min(ground(xa, ya), ground(xb, yb)) + h - 20.0, gz + 2400.0)
    # behind the walls: what the limit holds back
    folder("R3_02_Backdrop")
    for k, (x, y, s, name) in enumerate(((-8000, -3200, 1.9, "SM_Peak_1"), (-8200, -600, 2.3, "SM_Peak_2"), (-7900, 2200, 1.8, "SM_Peak_1"),
                                         (-8500, 4600, 2.2, "SM_Peak_2"), (-8300, -5300, 2.0, "SM_Peak_2"))):
        place("Backdrop_Stockpile_%d" % k, name, x, y, k * 47.0, scale=s, zoff=-30, collide=False)
    r1.building("Backdrop_Shed_S", "SM_Warehouse_1", None, 100, -5000, 90, 380, None)
    r1.building("Backdrop_Shed_N", "SM_Warehouse_1", None, 100, 5000, -90, 380, None)
    r1.building("Backdrop_OpsTower", "SM_Warehouse_4", None, 5300, -300, 90, 406, None)
    place("Backdrop_RailTrestle", "SM_RailroadBridge", -8300, 1200, 90, zoff=-40, collide=False)
    place("Backdrop_Crane", "SM_Crane_1", 6400, 2600, 220, collide=False)
    for side, sy in (("S", 1), ("N", -1)):
        place("Backdrop_Cabin_%s" % side, "SM_Container_1" if sy > 0 else "SM_Container_2", -3600, -5200 * sy, 0 if sy > 0 else 180, collide=False)
        place("Backdrop_Truck_%s" % side, "SM_OldTruck_2", -5600, -5100 * sy, 10 * sy, collide=False)
    for k in range(26):
        ang = math.radians(k * (360.0 / 26) + 8.0)
        r = 11000.0 + (k % 3) * 1400.0
        x, y = -900.0 + math.cos(ang) * r * 1.05, math.sin(ang) * r
        place("Backdrop_QuarryWall_%02d" % k, "SM_Peak_2" if k % 2 else "SM_Peak_1", x, y, math.degrees(ang) + 90.0,
              scale=(6.5, 5.5, 3.2 + (k % 4) * 0.6), z=ground(max(min(x, 7600), -9300), max(min(y, 7800), -9200)) - 250.0, collide=False, shadow=False)


# =====================================================================================================================
# Spawns: courts closed toward the map, exits on the sides behind baffles (no line of fire into a spawn)
# =====================================================================================================================

SPAWN_POINTS = [(-1400, -4150), (-800, -4150), (-200, -4150), (400, -4150), (1000, -4150), (-1100, -3750), (-500, -3750), (100, -3750)]
COURT_X0, COURT_X1, COURT_FRONT = -1850.0, 1650.0, -3350.0


def build_spawns():
    folder("R3_03_Spawns")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        front = COURT_FRONT * sy
        back = Y0 * sy
        wall_run("Spawn_%s_Front" % side, COURT_X0, front, COURT_X1, front, tiers=2, core=True)
        gap_a, gap_b = abs(back - (-4100.0 * sy)), abs(back - (-3750.0 * sy))
        wall_run("Spawn_%s_West" % side, COURT_X0, back, COURT_X0, front, gaps=[(min(gap_a, gap_b), max(gap_a, gap_b))], tiers=2, core=True)
        wall_run("Spawn_%s_East" % side, COURT_X1, back, COURT_X1, front, gaps=[(min(gap_a, gap_b), max(gap_a, gap_b))], tiers=2, core=True)
        block("Spawn_%s_BaffleW" % side, COURT_X0 - 480, -4350 * sy, COURT_X0 - 480, -3050 * sy, core=True)
        block("Spawn_%s_BaffleW_T1" % side, COURT_X0 - 480, -4350 * sy, COURT_X0 - 480, -3050 * sy, tier=1, core=True)
        # inside: a loading area (cargo, crates), lamps
        place("Spawn_%s_Cargo_A" % side, "WH:TarpCargo_A", -1350, -3650 * sy, 0)
        place("Spawn_%s_Cargo_B" % side, "WH:TarpCargo_B", 1200, -3650 * sy, 90)
        place("Spawn_%s_Drums" % side, "WH:Barrel_Blue" if sy > 0 else "WH:Barrel_Green", 1350, -4200 * sy, 0)
        place("Spawn_%s_Rack" % side, "WH:PalletRack", -1550, -4200 * sy, 90 if sy > 0 else -90)
        place("Spawn_%s_Chest" % side, "WH:StorageChest", 700, -3500 * sy, 10)
        for k, x in enumerate((-900, 600)):
            light("spot", "Spawn_%s_Flood_%d" % (side, k), x, -3950 * sy, ground(x, -3950 * sy) + 900, 55.0, lc(1.0, 0.84, 0.66), 1800, k == 0, pitch=-80, cone=(35, 70))
    for team, sy, yaw in ((0, 1.0, 90), (1, -1.0, -90)):
        for index, (px, py) in enumerate(SPAWN_POINTS):
            y = py * sy
            start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px, y, ground(px, y) + 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
            start.set_editor_property("player_start_tag", unreal.Name("Team%d" % team))
            finish(start, "PlayerStart_Team%d_%d" % (team, index))


# =====================================================================================================================
# LANE A - quarry benches (upper plateau): long range, broken in the middle, a watch post per half
# =====================================================================================================================

def watch_post(name, f):
    """Timber watch post: a closed store room under a 4 x 6 m deck (2.8 m up), parapet of planks (1.1 m: shoot standing,
    hide crouched), roof on four steel posts. Stairs from the back (own side) and from the side (lane B): two accesses."""
    L, D = 600.0, 420.0
    gmin, gmax = footprint_ground(f, L, D)
    zf = gmax + 4.0
    z_deck = zf + 280.0
    folder("R3_40_Buildings/" + name)
    # store room: walls on three sides, open toward the back (v = 0), door toward the front is closed (store)
    plank_wall(name + "_RoomN", f, -9, D, L + 9, D, gmin - 6.0, 280.0 + zf - gmin + 6.0 - DECK)
    plank_wall(name + "_RoomW", f, 0, 9, 0, D - 9, gmin - 6.0, 280.0 + zf - gmin + 6.0 - DECK)
    plank_wall(name + "_RoomE", f, L, 9, L, D - 9, gmin - 6.0, 280.0 + zf - gmin + 6.0 - DECK)
    # posts under the open back of the deck
    for k, u in enumerate((0.0, L)):
        steel_post("%s_PostLow_%d" % (name, k), f, u, 0.0, gmin - 5.0, z_deck - gmin + 5.0)
    deck_rect(name + "_Deck", f, -20.0, -20.0, L + 20.0, D + 20.0, z_deck)
    # parapet: front (toward the middle of the map) and the two sides, gaps for the two stairs
    par = 110.0
    plank_wall(name + "_ParN", f, -20, D + 10, L + 20, D + 10, z_deck, par)
    plank_wall(name + "_ParW", f, -10, -20, -10, D + 10, z_deck, par)
    plank_wall(name + "_ParE_A", f, L + 10, D + 10, L + 10, 260, z_deck, par)
    plank_wall(name + "_ParS", f, 260, -10, L + 20, -10, z_deck, par)
    # roof on four steel posts (2.6 m clearance)
    for k, (u, v) in enumerate(((0.0, 0.0), (L, 0.0), (0.0, D), (L, D))):
        steel_post("%s_Post_%d" % (name, k), f, u, v, z_deck, 260.0)
    deck_rect(name + "_Roof", f, -40.0, -40.0, L + 40.0, D + 40.0, z_deck + 260.0 + DECK)
    # stairs: from the back (v < 0) climbing toward +v, arriving on the deck in the back gap; from the east side
    stair_to(name + "_StairBack", f, 130.0, -20.0, 0.0, 1.0, z_deck)
    stair_to(name + "_StairSide", f, L + 20.0, 130.0, -1.0, 0.0, z_deck)
    lamp(name + "_Lamp", *f.p(L * 0.5, D * 0.5), z_deck + 240.0, 25.0, False)
    x, y = f.p(L * 0.5, D * 0.6)
    cover_point(name + "_Deck", x, y, z_deck)
    roam_point(name + "_Deck", x, y, z_deck)
    checks["floors"].append({"name": name + "_Deck", "point": [x, y, z_deck]})
    x, y = f.p(L * 0.5, D * 0.5)
    checks["floors"].append({"name": name + "_Room", "point": [x, y, zf - 4.0]})
    counts["buildings"] += 1
    log("Watch post %s: deck %.0f (ground %.0f..%.0f)" % (name, z_deck, gmin, gmax))
    return z_deck


def build_lane_a():
    folder("R3_10_LaneA_Quarry")
    # middle: the crawler crane and a stockpile, the passages zigzag around them
    place("A_Crane", "SM_Crane_1", -6100, 0, 90)
    place("A_Stockpile_Center", "SM_Peak_1", -4650, 0, 0, scale=0.8)
    r1.mirrored("A_Hopper", "SM_Silo_2", -6380, -1450, 0, north={"name": "SM_Silo_1"})
    r1.mirrored("A_Stockpile_Rim", "SM_Peak_2", -4650, -3150, 20, scale=0.75, north={"name": "SM_Peak_1", "yaw": 160})
    r1.mirrored("A_Hauler", "SM_OldTruck_2", -5250, -3950, 0, north={"name": "SM_OldTruck_1", "yaw": 180})
    # bench walls, staggered: each cuts one long line along the lane
    block("A_Bench_S", -5700, -1050, -5000, -1050, 235.0, 1, core=True)
    block("A_Bench_N", -5700, 1050, -5000, 1050, 235.0, 1, core=True)
    # rim of the plateau toward lane B: two walls with the passages between them (Y 0, Y +-25 m)
    block("A_Rim_S", -4450, -2450, -4450, -1000, 312.0, core=True)
    block("A_Rim_N", -4450, 2450, -4450, 1000, 312.0, core=True)
    for label, kind, x, y, yaw in (("A_C1", "chest", -6550, -2350, 0),      # hold the hopper corner
                                   ("A_C2", "full", -5250, -2000, 0),       # break the line post -> crane
                                   ("A_C3", "low", -6600, -500, 0),         # crouch cover at the crane foot
                                   ("A_C4", "chest2", -5500, -450, 90),     # cross from the crane to the stockpile
                                   ("A_C5", "sill", -4800, -1550, 90),      # lean over toward lane B
                                   ("A_C6", "crates", -6000, -3600, 90),    # exit of the south bench
                                   ("A_C7", "drums", -4300, -3950, 30)):    # rim corner, near the court baffle
        cover(label, kind, x, y, yaw)
    for k, (x, y) in enumerate(((-6200, -2050), (-5200, -900), (-6800, -3350), (-4600, -2900))):
        r1.mirrored("A_Stones_%d" % k, "SM_Stones_2", x, y, k * 70.0, scale=3.0, collide=False)
    for k, (x, y) in enumerate(((-6900, -2200), (-6600, -4200), (-4700, -600), (-5800, -3950))):
        r1.mirrored("A_DryGrass_%d" % k, "SM_Plant_%d" % (1 + k % 4), x, y, k * 40.0, scale=1.6, collide=False, shadow=False)
    light("spot", "A_Crane_Flood", -6100, 0, ground(-6100, 0) + 1100, 45.0, lc(1.0, 0.80, 0.58), 2400, True, pitch=-70, cone=(30, 70))
    decks = []
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # watch post: deck facing the middle of the map, back toward the own spawn side
        f = Frame(-6150.0, -2650.0 * sy, 0.0, sy)
        decks.append(watch_post("A_WatchPost_" + side, f))
    sign("A_Sign_S", "QUARRY PIT", -4390, -1700, ground(-4390, -1700) + 230, 0, 80)
    sign("A_Sign_N", "QUARRY PIT", -4390, 1700, ground(-4390, 1700) + 230, 0, 80)
    return decks


# =====================================================================================================================
# LANE B - processing plant (terrace): conveyor over two walls, towers, tank wagons, pump houses
# =====================================================================================================================

def build_lane_b():
    folder("R3_20_LaneB_Processing")
    place("B_MainConveyor", "SM_Structure_1", -2450, 0, 90)
    block("B_Center_S", -3550, -650, -2250, -650, 312.0, core=True)
    block("B_Center_N", -3550, 650, -2250, 650, 312.0, core=True)
    r1.mirrored("B_Tower", "SM_Silo_4", -2800, -1850, 0, north={"yaw": 180})
    r1.mirrored("B_TankWagon", "SM_FuelTank", -3600, -3050, 90)
    r1.mirrored("B_Cabinet", "WH:ElectricalCabinet", -2350, -3150, 90)
    for label, kind, x, y, yaw in (("B_C1", "full", -3950, -2400, 0),      # tower corner, cuts the terrace line
                                   ("B_C2", "chest", -3500, -1050, 0),     # front of the center walls
                                   ("B_C3", "sill", -4000, -300, 0),       # lean over at the conveyor foot
                                   ("B_C4", "low", -1950, -500, 0),        # east end of the conveyor, toward lane C
                                   ("B_C5", "crates", -2150, -2350, 90),   # behind the tower, toward the pump house
                                   ("B_C6", "drums", -3200, -3700, 0)):    # spawn exit west, first cover
        cover(label, kind, x, y, yaw)
    for k, (x, y) in enumerate(((-2550, -1850), (-3050, -1850))):
        for side, sy in (("S", 1), ("N", -1)):
            light("spot", "B_Tower_Light_%s_%d" % (side, k), x, sy * y, ground(x, sy * y) + 1300, 40.0, lc(1.0, 0.78, 0.55), 2000, k == 0, pitch=-75, cone=(30, 70))
    for k in range(6):
        x0 = -3950 + k * 517
        nav_block("MainConveyor_%d" % k, x0, x0 + 517, -420, 420, above=90.0)
    for side, sy in (("S", 1), ("N", -1)):
        y0, y1 = sorted((-2700 * sy, -1000 * sy))
        nav_block("Tower_%s" % side, -3310, -2290, y0, y1, above=60.0)
        y0, y1 = sorted((-3750 * sy, -2350 * sy))
        nav_block("TankWagon_%s" % side, -3800, -3400, y0, y1, above=70.0)
    floors = []
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # PUMP HOUSE: raised floor (the terrace slopes), doors toward lane B (west) and lane C (east), windows toward the
        # middle and toward the own side; a pump bench and cabinets inside
        f = Frame(-1500.0, -1600.0 * sy, 0.0, sy)
        L, D = 800.0, 560.0
        openings = {(0, "W"): [(200.0, 360.0, "door")], (0, "E"): [(240.0, 400.0, "door")],
                    (0, "N"): [(120.0, 300.0, "window"), (480.0, 660.0, "window")], (0, "S"): [(500.0, 660.0, "window")]}
        floors.append(timber_building("B_PumpHouse_" + side, f, L, D, 1, openings, raised_floor=True,
                                      steps=[(L, 320.0, 1.0, 0.0), (0.0, 280.0, -1.0, 0.0)],
                                      interior=[("WH:Workbench", 400.0, 470.0, 0.0, 0), ("WH:ElectricalCabinet", 60.0, 470.0, 0.0, 0),
                                                ("WH:Locker", 740.0, 480.0, 0.0, 0), ("WH:Barrel_Gray", 700.0, 80.0, 0.0, 0)]))
        x, y = f.p(400.0, 280.0)
        cover_point("B_PumpHouse_%s_In" % side, x, y, floors[-1][0])
        roam_point("B_PumpHouse_%s" % side, x, y, floors[-1][0])
        for k, u in enumerate((210.0, 570.0)):
            x, y = f.p(u, 460.0)
            cover_point("B_PumpHouse_%s_Win%d" % (side, k), x, y, floors[-1][0])
    sign("B_Sign_S", "PROCESSING", -3600, -1640, ground(-3600, -1640) + 150, 0, 60)
    sign("B_Sign_N", "PROCESSING", -3600, 1640, ground(-3600, 1640) + 150, 0, 60)
    return floors


# =====================================================================================================================
# LANE C - logistics yard (lower plateau): halls, alley, workshops, operations building
# =====================================================================================================================

def build_lane_c():
    folder("R3_30_LaneC_Logistics")
    r1.building("C_Hall_S", "SM_Warehouse_2", None, 3000, -2400, 180, 498, None)
    r1.building("C_Hall_N", "SM_Warehouse_2", None, 3000, 2400, 180, 498, None)
    for side, sy in (("S", 1), ("N", -1)):
        # inside the halls: two aisles of racks with a cross passage, cargo to fight from
        for k, (x, y) in enumerate(((2550, -3500), (2550, -2950), (3450, -3500), (3450, -2950), (2550, -1700), (3450, -1700))):
            place("C_Hall_%s_Rack_%d" % (side, k), "WH:PalletRack" if k % 2 == 0 else "WH:ShelvingUnit", x, y * sy, 90)
        place("C_Hall_%s_Cargo_A" % side, "WH:TarpCargo_A", 3000, -2350 * sy, 0)
        place("C_Hall_%s_Cargo_B" % side, "WH:TarpCargo_B", 3050, -1150 * sy, 90)
        place("C_Hall_%s_Crates" % side, "WH:PlasticCrate_Bulk", 2400, -1050 * sy, 0)
        place("C_Hall_%s_HandTruck" % side, "WH:HandTruck", 2700, -2300 * sy, 30)
        cover("C_HallIn_%s" % side, "crates", 3050, -2700 * sy, 0, mirror=False)
        lamp("C_Hall_%s_Lamp_A" % side, 3000, -1600 * sy, ground(3000, -1600 * sy) + 760, 70.0, True, fixture="WH:PendantLamp")
        lamp("C_Hall_%s_Lamp_B" % side, 3000, -3300 * sy, ground(3000, -3300 * sy) + 760, 70.0, False, fixture="WH:PendantLamp")
        roam_point("C_HallIn_%s" % side, 2400, -1600 * sy)
        roam_point("C_HallDeep_%s" % side, 2600, -3200 * sy)
    # the alley between the halls: a narrow flank toward the middle
    place("C_Alley_Cargo", "WH:TarpCargo_B", 2600, 200, 90)
    place("C_Alley_Drums", "WH:Barrel_Blue", 3300, -250, 0)
    place("C_Alley_Pallets", "WH:Pallet_Euro", 3600, 300, 0)
    place("C_Alley_Ladder", "WH:StepLadder", 3750, -200, 90)
    lamp("C_Alley_Lamp", 3000, 0, ground(3000, 0) + 420, 40.0, False)
    roam_point("C_Alley", 3000, 0)
    # yard
    r1.mirrored("C_Truck", "SM_OldTruck_1", -100, -1300, 90, north={"name": "SM_OldTruck_2"})
    for label, kind, x, y, yaw in (("C_C1", "chest", 1900, -800, 0),       # hall entry, facing the operations building
                                   ("C_C2", "full", 1700, -2700, 90),      # workshop east door, cuts the hall line
                                   ("C_C3", "low", -800, -2200, 0),        # between the pump house and the workshop
                                   ("C_C4", "chest2", 1250, -3000, 0),     # spawn exit east
                                   ("C_C5", "drums", -700, -150, 0),       # middle, west of the operations building
                                   ("C_C6", "crates", 1800, -1700, 90)):   # hall mouth
        cover(label, kind, x, y, yaw)
    floors = {}
    # WORKSHOP (two storeys) per half: ground floor workshop, upper floor overlooking the yard. Doors W, E and N
    # (toward the middle) on the ground floor, windows toward the middle and the west on both floors
    for side, sy in (("S", 1.0), ("N", -1.0)):
        f = Frame(150.0, -2450.0 * sy, 0.0, sy)
        L, D = 1200.0, 800.0
        openings = {(0, "W"): [(300.0, 460.0, "door")], (0, "E"): [(500.0, 660.0, "door")], (0, "N"): [(150.0, 330.0, "window"), (820.0, 980.0, "door")],
                    (0, "S"): [(700.0, 880.0, "window")],
                    (1, "N"): [(120.0, 300.0, "window"), (480.0, 660.0, "window"), (860.0, 1040.0, "window")],
                    (1, "W"): [(250.0, 430.0, "window")], (1, "E"): [(300.0, 480.0, "window")]}
        floors[side] = timber_building("C_Workshop_" + side, f, L, D, 2, openings, stair_spec=(150.0, 140.0, 1.0, 0.0),
                                       interior=[("WH:Workbench", 640.0, 700.0, 0.0, 0), ("WH:Locker", 1130.0, 120.0, 90.0, 0),
                                                 ("WH:Locker", 1130.0, 190.0, 90.0, 0), ("WH:ShelvingUnit", 1080.0, 690.0, 0.0, 0),
                                                 ("WH:ElectricalCabinet", 40.0, 700.0, 90.0, 0), ("WH:StorageChest", 1000.0, 420.0, 0.0, 0),
                                                 ("WH:TarpCargo_A", 120.0, 680.0, 0.0, 1), ("WH:StorageChest", 1060.0, 700.0, 0.0, 1),
                                                 ("WH:Workbench", 760.0, 720.0, 0.0, 1)])
        for k, u in enumerate((210.0, 570.0, 950.0)):
            x, y = f.p(u, 680.0)
            cover_point("C_Workshop_%s_Up%d" % (side, k), x, y, floors[side][1])
        x, y = f.p(600.0, 400.0)
        roam_point("C_Workshop_%s_GF" % side, x, y, floors[side][0])
        x, y = f.p(400.0, 600.0)
        roam_point("C_Workshop_%s_UF" % side, x, y, floors[side][1])
        cover_point("C_Workshop_%s_GF" % side, *f.p(250.0, 600.0), floors[side][0])
    # OPERATIONS building (two storeys) in the middle, contested: doors on the four sides, windows toward both halves on
    # both floors, inner staircase. The strongest position of lane C, reachable from four doors and seen from both
    # workshops (counter)
    f = Frame(250.0, -450.0, 0.0, 1.0)
    L, D = 1200.0, 900.0
    openings = {(0, "W"): [(370.0, 530.0, "door")], (0, "E"): [(370.0, 530.0, "door")],
                (0, "S"): [(150.0, 310.0, "door"), (700.0, 880.0, "window")], (0, "N"): [(890.0, 1050.0, "door"), (320.0, 500.0, "window")],
                (1, "S"): [(150.0, 330.0, "window"), (560.0, 740.0, "window"), (930.0, 1100.0, "window")],
                (1, "N"): [(100.0, 270.0, "window"), (460.0, 640.0, "window"), (870.0, 1050.0, "window")],
                (1, "W"): [(360.0, 540.0, "window")], (1, "E"): [(360.0, 540.0, "window")]}
    floors["Ops"] = timber_building("C_Operations", f, L, D, 2, openings, stair_spec=(330.0, 450.0, 1.0, 0.0),
                                    interior=[("WH:Workbench", 250.0, 780.0, 0.0, 0), ("WH:Locker", 1130.0, 760.0, 90.0, 0),
                                              ("WH:ElectricalCabinet", 40.0, 150.0, 90.0, 0), ("WH:StorageChest", 950.0, 150.0, 0.0, 0),
                                              ("WH:ShelvingUnit", 600.0, 110.0, 0.0, 0), ("WH:StorageChest", 70.0, 650.0, 90.0, 1),
                                              ("WH:TarpCargo_B", 1110.0, 300.0, 0.0, 1), ("WH:FlatCase", 760.0, 820.0, 0.0, 1)])
    for k, (u, v) in enumerate(((240.0, 110.0), (650.0, 110.0), (1010.0, 110.0), (180.0, 790.0), (550.0, 790.0), (960.0, 790.0))):
        x, y = f.p(u, v)
        cover_point("C_Operations_Up%d" % k, x, y, floors["Ops"][1])
    x, y = f.p(600.0, 250.0)
    roam_point("C_Operations_GF", x, y, floors["Ops"][0])
    x, y = f.p(800.0, 700.0)
    roam_point("C_Operations_UF", x, y, floors["Ops"][1])
    sign("C_Sign_S", "LOGISTICS", 2010, -2400, ground(2010, -2400) + 330, 180, 70)
    sign("C_Sign_N", "LOGISTICS", 2010, 2400, ground(2010, 2400) + 330, 180, 70)
    return floors


# =====================================================================================================================
# Gameplay: roam points, nav bounds, review cameras
# =====================================================================================================================

def build_gameplay():
    folder("R3_50_Gameplay")
    half = [("A_Hopper", (-6150, -1500)), ("A_Bench", (-5300, -2300)), ("A_Rim", (-4700, -3000)), ("A_West", (-6800, -2300)),
            ("B_Tower", (-2300, -2600)), ("B_Terrace", (-3300, -1300)), ("B_West", (-3900, -3300)),
            ("C_Yard", (700, -1300)), ("C_Racks", (1200, -3000)), ("Court_Exit_W", (-2250, -3200)), ("Court_Exit_E", (1950, -3200))]
    center = [("A_Crane", (-5200, 0)), ("B_Under", (-3800, 0)), ("B_East", (-1700, 0)), ("C_OpsW", (-200, 0)), ("C_OpsE", (1900, 0))]
    points = [(n + "_S", (x, y)) for n, (x, y) in half] + [(n + "_N", (x, -y)) for n, (x, y) in half] + center
    for name, (x, y) in points:
        roam_point(name, x, y)
    nav = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector((X0 + X1) * 0.5, 0, 900), unreal.Rotator())
    origin, extent = nav.get_actor_bounds(False)
    if extent.x > 1.0:
        nav.set_actor_scale3d(unreal.Vector((X1 - X0) * 0.5 / extent.x, (Y1 - Y0) * 0.5 / extent.y, 1500.0 / extent.z))
    finish(nav, "NavMeshBounds_QuarryOutpostR3")

    folder("R3_60_ReviewCameras")
    cams = [("Overview_SW", (-9800, -7600, 4600), (-1600, 0, 300)), ("Overview_NE", (5600, 7200, 4200), (-2200, 0, 300)),
            ("Preview", (-3300, -3900, 420), (-2600, -300, 500)), ("Spawn_S", (-200, -4300, 260), (-200, -2000, 150)),
            ("Spawn_N", (-200, 4300, 260), (-200, 2000, 150)), ("Lane_A", (-5600, -4000, 300), (-5800, 0, 200)),
            ("Lane_B", (-3300, -3800, 300), (-2600, 0, 300)), ("Lane_C", (1000, -3200, 260), (900, 0, 150))]
    for name, loc, target in cams:
        l = unreal.Vector(*loc)
        t = unreal.Vector(*target)
        if name not in ("Overview_SW", "Overview_NE", "Preview"):
            l.z = ground(loc[0], loc[1]) + loc[2]
            t.z = ground(target[0], target[1]) + target[2]
        cam = eas.spawn_actor_from_class(unreal.CameraActor, l, unreal.MathLibrary.find_look_at_rotation(l, t))
        cam.camera_component.set_editor_property("field_of_view", 80.0)
        finish(cam, "ReviewCam_" + name, ("SF_ReviewCamera", name))


# =====================================================================================================================
# Checks (editor world, after the navigation is built)
# =====================================================================================================================

def run_checks(world):
    results = {"stairs": [], "openings": [], "floors": [], "nav": []}
    nav = unreal.NavigationSystemV1
    starts = {0: unreal.Vector(-300, -3950, ground(-300, -3950) + 100), 1: unreal.Vector(-300, 3950, ground(-300, 3950) + 100)}

    def path_to(a, b):
        path = nav.find_path_to_location_synchronously(world, a, b)
        if path is None or not path.is_valid():
            return False, None, None
        pts = path.get_editor_property("path_points")
        last = pts[-1]
        miss = math.hypot(last.x - b.x, last.y - b.y)
        good = (not path.is_partial()) and miss < 150 and abs(last.z - b.z) < 120
        return good, path.get_path_length() / 100.0, miss

    def floor_under(x, y, z):
        hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, z + 80.0), unreal.Vector(x, y, z - 120.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        if hit is None:
            return None
        t = hit.to_tuple()
        # (blocking hit, initial overlap, time, distance, location, impact point, normal, impact normal, phys mat, actor...)
        return t[4].z if t[0] else None

    ok_all = True
    for s in checks["stairs"]:
        tx, ty, tz = s["top"]
        z = floor_under(tx, ty, tz)
        good_floor = z is not None and abs(z - tz) < 30.0
        bx, by, bz = s["bottom"]
        good_path, length, miss = path_to(unreal.Vector(bx, by, bz + 90), unreal.Vector(tx, ty, tz + 90))
        good = good_floor and good_path
        ok_all = ok_all and good
        results["stairs"].append({"name": s["name"], "floor_at_top": z, "expected": tz, "path": good_path, "length_m": length, "ok": good})
        log("STAIR %s %-36s floor at top %s (expected %.0f), path bottom->top %s" % ("OK  " if good else "FAIL", s["name"], "none" if z is None else "%.0f" % z, tz, good_path))
    for o in checks["openings"]:
        a, b = unreal.Vector(*o["inside"]), unreal.Vector(*o["outside"])
        hit = unreal.SystemLibrary.line_trace_single(world, a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        blocked = bool(hit is not None and hit.to_tuple()[0])
        ok_all = ok_all and not blocked
        results["openings"].append({"name": o["name"], "kind": o["kind"], "clear": not blocked})
        if blocked:
            log("OPENING FAIL %s blocked" % o["name"])
    log("OPENINGS: %d checked, %d blocked" % (len(checks["openings"]), sum(1 for r in results["openings"] if not r["clear"])))
    for fl in checks["floors"]:
        x, y, z = fl["point"]
        zf = floor_under(x, y, z)
        for team in (0, 1):
            good, length, miss = path_to(starts[team], unreal.Vector(x, y, z + 90))
            results["floors"].append({"name": fl["name"], "team": team, "floor": zf, "path": good, "length_m": length})
            ok_all = ok_all and good
            log("FLOOR %s %-30s team %d floor %s path %s %s" % ("OK  " if good else "FAIL", fl["name"], team, "none" if zf is None else "%.0f" % zf, good, "" if length is None else "%.0f m" % length))
    lanes = [("T0 -> T1 spawn", starts[0], starts[1]), ("T0 -> crane", starts[0], unreal.Vector(-5200, 0, ground(-5200, 0) + 90)),
             ("T0 -> under conveyor", starts[0], unreal.Vector(-3800, 0, ground(-3800, 0) + 90)), ("T0 -> alley", starts[0], unreal.Vector(3000, 0, ground(3000, 0) + 90)),
             ("T0 -> hall N deep", starts[0], unreal.Vector(2600, 3200, ground(2600, 3200) + 90)), ("T1 -> hall S deep", starts[1], unreal.Vector(2600, -3200, ground(2600, -3200) + 90)),
             ("T0 -> hopper N", starts[0], unreal.Vector(-6150, 1500, ground(-6150, 1500) + 90)), ("T1 -> hopper S", starts[1], unreal.Vector(-6150, -1500, ground(-6150, -1500) + 90))]
    for name, a, b in lanes:
        good, length, miss = path_to(a, b)
        ok_all = ok_all and good
        results["nav"].append({"name": name, "path": good, "length_m": length})
        log("NAV %s %-24s %s" % ("OK  " if good else "FAIL", name, "" if length is None else "%.0f m" % length))
    results["ok"] = ok_all
    # the raw geometry of the checks (stairs, openings, floors): the in-game probe walks them (Tools/Tests/lot18_probe.py)
    results["raw"] = checks
    with open(CHECKS_JSON, "w") as fjson:
        json.dump(results, fjson, indent=1)
    return ok_all


# =====================================================================================================================
# Main and editor runner
# =====================================================================================================================

state = {}


def main():
    if eal.does_asset_exist(MAP_PATH):
        world = unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
        removed = 0
        for actor in eas.get_all_level_actors():
            if unreal.Name(GEN_TAG) in actor.tags:
                eas.destroy_actor(actor)
                removed += 1
        log("Loaded the existing map, removed %d generated actors" % removed)
    else:
        world = unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
        log("Created a new blank map")
    ws = world.get_world_settings()
    ws.set_editor_property("default_game_mode", unreal.load_class(None, "/Game/Variant_Shooter/Blueprints/BP_ShooterGameMode.BP_ShooterGameMode_C"))
    try:
        ws.set_editor_property("kill_z", -3000.0)
    except Exception:
        pass
    r1.build_environment()
    build_perimeter()
    build_spawns()
    state["decks"] = build_lane_a()
    state["pump"] = build_lane_b()
    state["floors"] = build_lane_c()
    build_gameplay()
    log("Generated: %s %s" % (stats, counts))
    r1.report_overlaps()
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        log("ERROR: could not save %s" % MAP_PATH)
        return None
    log("Saved %s" % MAP_PATH)
    return world


SCREENSHOT_DIR = os.environ.get("SF_SCREENSHOTS", "")
QUIT_EDITOR = os.environ.get("SF_QUIT_EDITOR", "0") == "1"


def g3(x, y, dz):
    return (x, y, ground(x, y) + dz)


SHOTS = [
    ("01_overview_sw", (-9500, -8500, 5200), (-1800, 0, 0)),
    ("02_topdown", (-1500, 0, 15000), (-1500, 1, 0)),
    ("03_lane_a", g3(-6650, -4050, 260), g3(-5600, 0, 250)),
    ("04_watch_post", g3(-4700, -1200, 250), g3(-5850, -2450, 300)),
    ("05_lane_b", g3(-3300, -3800, 220), g3(-2600, 0, 300)),
    ("06_pump_house", g3(-300, -1100, 220), g3(-1100, -1350, 150)),
    ("07_lane_c", g3(1000, -3150, 200), g3(900, 0, 200)),
    ("08_workshop", g3(-600, -800, 260), g3(750, -2050, 250)),
    ("09_operations", g3(-1100, -1500, 300), g3(850, 0, 300)),
    ("10_hall_inside", g3(2300, -3900, 170), g3(3000, -800, 150)),
    ("11_spawn_south", g3(-200, -4250, 170), g3(-200, -2000, 120)),
    ("12_workshop_inside", g3(300, -2350, 160), g3(1250, -1800, 120)),
]

runner = {"tick": 0, "phase": "wait", "shot": 0, "wait": 0, "handle": None, "busy": False}


def finish_run():
    log("Done")
    if runner["handle"] is not None:
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        runner["handle"] = None
    if QUIT_EDITOR:
        unreal.SystemLibrary.quit_editor()


def aim_viewport(index):
    name, location, target = SHOTS[index]
    loc = unreal.Vector(*location)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(loc, unreal.MathLibrary.find_look_at_rotation(loc, unreal.Vector(*target)))


def on_tick(delta_time):
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        step()
    finally:
        runner["busy"] = False


def step():
    try:
        runner["tick"] += 1
        if runner["phase"] == "wait":
            if runner["tick"] >= 60:
                runner["phase"] = "build"
        elif runner["phase"] == "build":
            runner["world"] = main()
            if runner["world"] is None:
                runner["phase"] = "done"
            else:
                unreal.SystemLibrary.execute_console_command(runner["world"], "RebuildNavigation")
                runner["phase"] = "nav"
                runner["wait"] = 0
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            if (runner["wait"] >= 90 and not unreal.NavigationSystemV1.is_navigation_being_built(runner["world"])) or runner["wait"] > 5000:
                ok = run_checks(runner["world"])
                log("CHECKS summary: %s" % ("all good" if ok else "SOME CHECKS FAILED"))
                unreal.EditorLoadingAndSavingUtils.save_map(runner["world"], MAP_PATH)
                log("Saved %s with its navigation data" % MAP_PATH)
                if SCREENSHOT_DIR:
                    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
                    runner["phase"] = "shots"
                    runner["shot"] = 0
                    runner["wait"] = 0
                    aim_viewport(0)
                else:
                    runner["phase"] = "done"
        elif runner["phase"] == "shots":
            runner["wait"] += 1
            if runner["wait"] == 150:
                unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, os.path.join(SCREENSHOT_DIR, SHOTS[runner["shot"]][0] + ".png"))
            elif runner["wait"] >= 200:
                runner["shot"] += 1
                runner["wait"] = 0
                if runner["shot"] >= len(SHOTS):
                    runner["phase"] = "done"
                else:
                    aim_viewport(runner["shot"])
        if runner["phase"] == "done":
            runner["phase"] = "finished"
            finish_run()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
        runner["phase"] = "failed"
        finish_run()


log("R3 report file: " + REPORT)
runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
