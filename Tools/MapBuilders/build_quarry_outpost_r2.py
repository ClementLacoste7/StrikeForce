# Strike Force - Quarry Outpost R2 map builder (Lot 16)
#
# Builds /Game/Maps/L_QuarryOutpost_R2.umap, the competitive version of Quarry Outpost. L_QuarryOutpost (Lot 15) is kept as is,
# as a backup. Reuses the helpers of build_quarry_outpost.py (terrain heights, placement, lights), imported as a library.
# Every generated actor is tagged SF_QuarryOutpostR2: running the script again rebuilds them, actors added by hand are kept.
#
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin -ExecCmds="py <path>/build_quarry_outpost_r2.py"
#                    -unattended -nosplash
# Environment variables: SF_BUILD_REPORT, SF_SCREENSHOTS, SF_QUIT_EDITOR=1 (as the Lot 15 builder).
#
# What changes from R1 (Lot 15), for a 5 v 5 built around the fight:
# - spawns: each team spawns in a courtyard closed by a continuous 3.1 m concrete wall toward the map, exits on the sides,
#   behind baffles: no line of fire from the other half of the map into a spawn (checked in game by Tools/Tests/lot16_probe.py);
# - the limits of the map are a visible concrete wall all around (3.1 m, not climbable), the invisible limits stand right behind it;
# - no interior of the pack whose stairs could not be checked (wooden mezzanines and gantries removed); the central OPS POST is
#   built from parts of known size: concrete walls, two doors, two windows with a sill (shoot from inside, lean on the sill),
#   an outside staircase to a roof with railings (a power position, exposed);
# - each lane has a central blocker with staggered passages, and covers every few meters: low, chest high and full covers,
#   with BotCover points next to them for the bots;
# - lanes: A quarry benches (open, long range), B processing plant (mixed), C sheds and yard (close range), D the OPS POST between B and C.

import math
import os
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get("SF_BUILD_REPORT", os.path.join(HERE, "build_quarry_outpost_r2_report.txt"))
os.environ["SF_BUILD_REPORT"] = REPORT
os.environ["SF_QUARRY_LIBRARY"] = "1"
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_quarry_outpost as r1  # noqa: E402

MAP_PATH = "/Game/Maps/L_QuarryOutpost_R2"
GEN_TAG = "SF_QuarryOutpostR2"
r1.GEN_TAG = GEN_TAG

# playable bounds (cm): the concrete wall stands on these lines
X0, X1, Y0, Y1 = -7150.0, 4060.0, -4400.0, 4400.0

eas = r1.eas
eal = r1.eal
log = r1.log
ground = r1.ground
place = r1.place
folder = r1.folder
finish = r1.finish
light = r1.light
lamp = r1.lamp
sign = r1.sign
lc = r1.lc
stats = r1.stats
counts = {"covers": 0, "cover_points": 0, "walls": 0}


# =====================================================================================================================
# Building blocks
# =====================================================================================================================

BLOCK = {2: ("SM_ConcreteBlock_2", 1403.0, 312.0), 1: ("SM_ConcreteBlock_1", 1002.0, 235.0)}


CORE_MATERIAL = "/Game/Environment/Warehouse/MaterialInstances/Surfaces/MI_WH_Concrete_Wall"


def concrete_core(label, x0, y0, x1, y1, z0, height):
    """A 40 cm concrete slab in the axis of a wall of quarry blocks: the blocks are stacks of chamfered bricks with a stepped top,
    the slab fills the gaps they leave (no see-through slit, no fake opening). Concrete material of the Warehouse pack"""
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
    """One concrete block between two points (its length scaled to fit), standing on the ground (or at z).
    tier 1: a second block stacked on the first one (walls of 6.2 m)."""
    name, length0, height0 = BLOCK[kind]
    length = math.hypot(x1 - x0, y1 - y0)
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0)) - 90.0
    if tier > 0 and z is None:
        z = min(ground(x0, y0), ground(x1, y1), ground((x0 + x1) * 0.5, (y0 + y1) * 0.5)) + zoff + tier * (height - 4.0)
    actor = place(label, name, (x0 + x1) * 0.5, (y0 + y1) * 0.5, yaw, scale=(1.0, length / length0, height / height0), z=z, zoff=zoff, ground_mode="min")
    counts["walls"] += 1
    if core and actor:
        bottom = z if z is not None else min(ground(x0, y0), ground(x1, y1), ground((x0 + x1) * 0.5, (y0 + y1) * 0.5)) + zoff
        # 2 cm below and above the block: the cores of two stacked tiers overlap, no slit between them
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
        n = max(1, int(math.ceil((b - a) / max_piece)))
        for j in range(n):
            # neighbouring blocks overlap by 40 cm: their chamfered ends leave no slit at the seams
            s0 = a + (b - a) * j / n - (20.0 if j > 0 else 0.0)
            s1 = a + (b - a) * (j + 1) / n + (20.0 if j < n - 1 else 0.0)
            for tier in range(tiers):
                block("%s_%02d_T%d" % (label, k, tier), x0 + dx * s0, y0 + dy * s0, x0 + dx * s1, y0 + dy * s1, height, kind, tier=tier, core=core)
            k += 1


def cover_point(label, x, y):
    point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, ground(x, y) + 60.0), unreal.Rotator())
    finish(point, "BotCover_" + label, ("BotCover",))
    counts["cover_points"] += 1


def nav_block(label, x0, x1, y0, y1, above=80.0, height=1500.0):
    """Navigation removed above the ground on this area (NavArea_Null): the bots never walk onto the conveyors and the tower
    plinths, where they would get stuck. The ground under them stays navigable; the player can still climb them"""
    # above the highest ground of the area: the ground itself always stays navigable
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


COVER_KINDS = {
    # low: a stack of pallets and a crate (crouch, hip height)
    "low": [("WH:Pallet_Euro", 0, 0, 0), ("WH:Pallet_Euro", 0, 0, 14), ("WH:PlasticCrate_A", 90, 0, 28)],
    # chest high: tarped cargo and drums
    "chest": [("WH:TarpCargo_A", 0, 0, 0), ("WH:Barrel_Gray", 0, 140, 0)],
    "chest2": [("WH:TarpCargo_B", 0, 0, 0), ("WH:Barrel_Blue", 120, -40, 0), ("WH:Barrel_Green", 120, 50, 0)],
    # full: a short concrete block (2.35 m)
    "full": [("BLOCK", 0, 0, 0)],
    # wall to lean on: a 1.2 m concrete sill, 4 m long
    "sill": [("SILL", 0, 0, 0)],
}


def cover(label, kind, x, y, yaw=0.0, mirror=True):
    """A cover cluster and its two bot cover points (one on each side), south half and its mirror in the north half."""
    def build(lbl, cx, cy, cyaw, sy):
        for k, (name, ox, oy, oz) in enumerate(COVER_KINDS[kind]):
            px, py = r1.rot(ox, oy * sy, cyaw)
            if name == "BLOCK":
                dx, dy = r1.rot(0.0, 200.0, cyaw)
                block("%s_%d" % (lbl, k), cx - dx, cy - dy, cx + dx, cy + dy, 235.0, 1)
            elif name == "SILL":
                dx, dy = r1.rot(0.0, 200.0, cyaw)
                block("%s_%d" % (lbl, k), cx - dx, cy - dy, cx + dx, cy + dy, 118.0, 1)
            else:
                place("%s_%d" % (lbl, k), name, cx + px, cy + py, cyaw, zoff=oz)
        nx, ny = r1.rot(150.0, 0.0, cyaw)
        cover_point(lbl + "_A", cx + nx, cy + ny)
        cover_point(lbl + "_B", cx - nx, cy - ny)
        counts["covers"] += 1

    build(label + ("_S" if mirror else ""), x, y, yaw, 1.0)
    if mirror:
        build(label + "_N", x, -y, -yaw, -1.0)


# =====================================================================================================================
# Perimeter, backdrop
# =====================================================================================================================

def build_perimeter():
    folder("R2_01_Perimeter")
    base = eas.spawn_actor_from_object(r1.mesh("SM_Base_Quarry"), unreal.Vector(0, 0, r1.BASE_Z), unreal.Rotator())
    finish(base, "Quarry_Ground")
    stats["meshes"] += 1

    # the visible limit: a continuous wall of quarry blocks, 3.1 m, all around
    wall_run("Limit_Wall_W", X0, Y0, X0, Y1)
    wall_run("Limit_Wall_E", X1, Y0, X1, Y1)
    wall_run("Limit_Wall_S", X0, Y0, X1, Y0)
    wall_run("Limit_Wall_N", X0, Y1, X1, Y1)

    # right behind it, the invisible limits (18 m high): nobody gets out by climbing a prop
    m = 70.0
    r1.collider("Limit_West", X0 - m - 200, X0 - m, Y0 - 400, Y1 + 400, -500, 2400)
    r1.collider("Limit_East", X1 + m, X1 + m + 200, Y0 - 400, Y1 + 400, -500, 2400)
    r1.collider("Limit_South", X0 - 400, X1 + 400, Y0 - m - 200, Y0 - m, -500, 2400)
    r1.collider("Limit_North", X0 - 400, X1 + 400, Y1 + m, Y1 + m + 200, -500, 2400)

    folder("R2_02_Backdrop")
    r1.building("Backdrop_Shed_S", "SM_Warehouse_1", None, 100, -5000, 90, 380, None)
    r1.building("Backdrop_Shed_N", "SM_Warehouse_1", None, 100, 5000, -90, 380, None)
    r1.building("Backdrop_OpsTower", "SM_Warehouse_4", None, 5300, -2300, 90, 406, None)
    r1.building("Backdrop_Hall_E", "SM_Warehouse_3", None, 5200, 1800, 180, 601, None)
    for k, (x, y, s, name) in enumerate(((-8500, -3600, 2.2, "SM_Peak_1"), (-8800, -800, 2.6, "SM_Peak_2"), (-8400, 2600, 2.0, "SM_Peak_1"),
                                         (-9200, 4800, 2.4, "SM_Peak_2"), (-9000, -5600, 2.2, "SM_Peak_2"))):
        place("Backdrop_Stockpile_%d" % k, name, x, y, k * 47.0, scale=s, zoff=-30, collide=False)
    place("Backdrop_RailTrestle", "SM_RailroadBridge", -8300, 1200, 90, zoff=-40, collide=False)
    place("Backdrop_Crane", "SM_Crane_1", 6600, -3600, 220, collide=False)
    for k in range(26):
        ang = math.radians(k * (360.0 / 26) + 8.0)
        r = 11000.0 + (k % 3) * 1400.0
        x, y = -900.0 + math.cos(ang) * r * 1.05, math.sin(ang) * r
        place("Backdrop_QuarryWall_%02d" % k, "SM_Peak_2" if k % 2 else "SM_Peak_1", x, y, math.degrees(ang) + 90.0,
              scale=(6.5, 5.5, 3.2 + (k % 4) * 0.6), z=ground(max(min(x, 7600), -9300), max(min(y, 7800), -9200)) - 250.0, collide=False, shadow=False)


# =====================================================================================================================
# Spawns: closed courtyards
# =====================================================================================================================

SPAWN_POINTS = [(-1400, -4150), (-800, -4150), (-200, -4150), (400, -4150), (1000, -4150), (-1100, -3750), (-500, -3750), (100, -3750)]
COURT_X0, COURT_X1, COURT_FRONT = -1850.0, 1650.0, -3350.0
EXIT_GAP = (4100.0 - 3750.0)


def build_spawns():
    folder("R2_03_Spawns")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        front = COURT_FRONT * sy
        back = Y0 * sy
        # the front wall: continuous, two rows of blocks (6.2 m): no line of fire into the courtyard from the map, even from
        # the quarry benches 6 m higher
        wall_run("Spawn_%s_Front" % side, COURT_X0, front, COURT_X1, front, tiers=2, core=True)
        # the side walls, with the exits (3.5 m) near the back
        gap_a, gap_b = abs(back - (-4100.0 * sy)) , abs(back - (-3750.0 * sy))
        wall_run("Spawn_%s_West" % side, COURT_X0, back, COURT_X0, front, gaps=[(min(gap_a, gap_b), max(gap_a, gap_b))], tiers=2, core=True)
        wall_run("Spawn_%s_East" % side, COURT_X1, back, COURT_X1, front, gaps=[(min(gap_a, gap_b), max(gap_a, gap_b))], tiers=2, core=True)
        # baffle in front of the west exit: the exit turns, no view into it from the quarry benches
        block("Spawn_%s_BaffleW" % side, COURT_X0 - 480, -4350 * sy, COURT_X0 - 480, -3050 * sy, core=True)
        block("Spawn_%s_BaffleW_T1" % side, COURT_X0 - 480, -4350 * sy, COURT_X0 - 480, -3050 * sy, tier=1, core=True)
        # inside: a few crates to fight from if the courtyard is pushed
        place("Spawn_%s_Crates_A" % side, "WH:TarpCargo_A", -1350, -3650 * sy, 0)
        place("Spawn_%s_Crates_B" % side, "WH:TarpCargo_B", 1200, -3650 * sy, 90)
        place("Spawn_%s_Drums" % side, "WH:Barrel_Blue" if sy > 0 else "WH:Barrel_Green", 1350, -4200 * sy, 0)
        for k, x in enumerate((-900, 600)):
            light("spot", "Spawn_%s_Flood_%d" % (side, k), x, -3950 * sy, ground(x, -3950 * sy) + 900, 55.0, lc(1.0, 0.84, 0.66), 1800, k == 0, pitch=-80, cone=(35, 70))

    for team, sy, yaw in ((0, 1.0, 90), (1, -1.0, -90)):
        for index, (px, py) in enumerate(SPAWN_POINTS):
            y = py * sy
            start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px, y, ground(px, y) + 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
            start.set_editor_property("player_start_tag", unreal.Name("Team%d" % team))
            finish(start, "PlayerStart_Team%d_%d" % (team, index))


# =====================================================================================================================
# ZONE A - quarry benches (upper plateau): open, long lines broken in the middle
# =====================================================================================================================

def build_zone_a():
    folder("R2_10_ZoneA_Quarry")
    # center: the crawler crane, a stockpile north-east of it and a block west of it: the passages zigzag
    place("A_Crane", "SM_Crane_1", -6200, 0, 90)
    place("A_Stockpile_Center", "SM_Peak_1", -4950, 700, 0, scale=0.8)
    r1.mirrored("A_Hopper", "SM_Silo_2", -6500, -1550, 0, north={"name": "SM_Silo_1"})
    r1.mirrored("A_Conveyor", "SM_Structure_3", -6750, -2850, 0, north={"name": "SM_Structure_4"})
    r1.mirrored("A_Stockpile_Rim", "SM_Peak_2", -5450, -2950, 20, scale=0.9, north={"name": "SM_Peak_1", "yaw": 160})
    r1.mirrored("A_Hauler", "SM_OldTruck_2", -5200, -3900, 0, north={"name": "SM_OldTruck_1", "yaw": 180})
    # bench barriers, staggered: each blocks one straight line along the lane
    block("A_Bench_S", -6300, -1100, -5500, -1100, 235.0, 1)
    block("A_Bench_N", -6300, 1100, -5500, 1100, 235.0, 1)
    block("A_Rim_S", -4500, -2350, -4500, -950, 312.0)
    block("A_Rim_N", -4500, 2350, -4500, 950, 312.0)
    for label, kind, x, y, yaw in (("A_C1", "chest", -6300, -2300, 0), ("A_C2", "full", -5000, -2050, 0), ("A_C3", "low", -6650, -650, 0),
                                   ("A_C4", "chest2", -5450, -500, 90), ("A_C5", "sill", -4950, -1650, 90), ("A_C6", "full", -6100, -3750, 90),
                                   ("A_C7", "chest", -4200, -3950, 30)):
        cover(label, kind, x, y, yaw)
    for k, (x, y) in enumerate(((-6200, -2050), (-5200, -900), (-7300, -3350), (-4600, -2900))):
        r1.mirrored("A_Stones_%d" % k, "SM_Stones_2", x, y, k * 70.0, scale=3.0, collide=False)
    for k, (x, y) in enumerate(((-6900, -2200), (-6600, -4200), (-4700, -600), (-5800, -3950))):
        r1.mirrored("A_DryGrass_%d" % k, "SM_Plant_%d" % (1 + k % 4), x, y, k * 40.0, scale=1.6, collide=False, shadow=False)
    light("spot", "A_Crane_Flood", -6200, 0, ground(-6200, 0) + 1100, 45.0, lc(1.0, 0.80, 0.58), 2400, True, pitch=-70, cone=(30, 70))
    sign("A_Sign_S", "QUARRY PIT", -4440, -1650, ground(-4440, -1650) + 230, 0, 80)
    sign("A_Sign_N", "QUARRY PIT", -4440, 1650, ground(-4440, 1650) + 230, 0, 80)


# =====================================================================================================================
# ZONE B - processing plant (terrace): towers, conveyors, tank wagons
# =====================================================================================================================

def build_zone_b():
    folder("R2_11_ZoneB_Processing")
    place("B_MainConveyor", "SM_Structure_1", -2400, 0, 90)
    # on each side of the conveyor, at ground level: two concrete walls across the lane block its long line
    block("B_Center_S", -3550, -650, -2250, -650, 312.0)
    block("B_Center_N", -3550, 650, -2250, 650, 312.0)
    r1.mirrored("B_Tower", "SM_Silo_4", -2750, -1750, 0, north={"yaw": 180})
    r1.mirrored("B_Conveyor_Yard", "SM_Structure_2", -1350, -1300, 90)
    r1.mirrored("B_TankWagon", "SM_FuelTank", -1750, -2550, 0)
    r1.mirrored("B_Cabinet", "WH:ElectricalCabinet", -2300, -3000, 90)
    for label, kind, x, y, yaw in (("B_C1", "full", -3900, -3150, 0), ("B_C2", "chest", -3550, -950, 0), ("B_C3", "sill", -3950, -350, 0),
                                   ("B_C4", "low", -2050, -850, 0), ("B_C5", "chest2", -1300, -2100, 90), ("B_C6", "low", -3600, -2450, 0),
                                   ("B_C7", "full", -3000, -3900, 90)):
        cover(label, kind, x, y, yaw)
    for k, (x, y) in enumerate(((-2450, -1750), (-3050, -1750))):
        for side, sy in (("S", 1), ("N", -1)):
            light("spot", "B_Tower_Light_%s_%d" % (side, k), x, sy * y, ground(x, sy * y) + 1300, 40.0, lc(1.0, 0.78, 0.55), 2000, k == 0, pitch=-75, cone=(30, 70))
    # the bots stay off the conveyors and the tower plinths (they got stuck up there)
    for k in range(6):
        x0 = -3950 + k * 517
        nav_block("MainConveyor_%d" % k, x0, x0 + 517, -420, 420, above=90.0)
    for side, sy in (("S", 1), ("N", -1)):
        y0, y1 = sorted((-2600 * sy, -900 * sy))
        nav_block("Tower_%s" % side, -3260, -2240, y0, y1, above=60.0)
        y0, y1 = sorted((-1650 * sy, -950 * sy))
        for k in range(4):
            nav_block("YardConveyor_%s_%d" % (side, k), -2350 + k * 500, -1850 + k * 500, y0, y1, above=90.0)
        for k in range(4):
            ya, yb = sorted((-3850 * sy + k * 500 * sy, -3350 * sy + k * 500 * sy))
            nav_block("QuarryConveyor_%s_%d" % (side, k), -7100, -6400, ya, yb, above=90.0)
    sign("B_Sign_S", "PROCESSING", -3600, -1640, ground(-3600, -1640) + 150, 0, 60)
    sign("B_Sign_N", "PROCESSING", -3600, 1640, ground(-3600, 1640) + 150, 0, 60)


# =====================================================================================================================
# ZONE C - sheds and yard (lower plateau): close quarters
# =====================================================================================================================

def build_zone_c():
    folder("R2_12_ZoneC_Logistics")
    # the two loading sheds, without the wooden mezzanines of the pack (their stairs could not be checked): one hall each
    r1.building("C_Shed_S", "SM_Warehouse_2", None, 3000, -2400, 180, 498, None)
    r1.building("C_Shed_N", "SM_Warehouse_2", None, 3000, 2400, 180, 498, None)
    # (both sheds face the same way, their open side toward the yard: the same entries for both teams)
    # inside the sheds: aisles of pallet racks and cargo (close quarters)
    for side, sy in (("S", 1), ("N", -1)):
        for k, (x, y) in enumerate(((2550, -3400), (3450, -3400), (2550, -2100), (3450, -2100))):
            place("C_Shed_%s_Rack_%d" % (side, k), "WH:PalletRack" if k % 2 == 0 else "WH:ShelvingUnit", x, y * sy, 90)
        place("C_Shed_%s_Cargo_A" % side, "WH:TarpCargo_A", 3000, -2750 * sy, 0)
        place("C_Shed_%s_Cargo_B" % side, "WH:TarpCargo_B", 3000, -1250 * sy, 90)
        place("C_Shed_%s_Crates" % side, "WH:PlasticCrate_Bulk", 2400, -1050 * sy, 0)
        lamp("C_Shed_%s_Lamp_A" % side, 3000, -1600 * sy, ground(3000, -1600 * sy) + 760, 70.0, True, fixture="WH:PendantLamp")
        lamp("C_Shed_%s_Lamp_B" % side, 3000, -3300 * sy, ground(3000, -3300 * sy) + 760, 70.0, False, fixture="WH:PendantLamp")
    # alley between the sheds
    place("C_Alley_Cargo", "WH:TarpCargo_B", 2600, 200, 90)
    place("C_Alley_Drums", "WH:Barrel_Blue", 3300, -250, 0)
    place("C_Alley_Pallets", "WH:Pallet_Euro", 3600, 300, 0)
    lamp("C_Alley_Lamp", 3000, 0, ground(3000, 0) + 420, 40.0, False)
    # yard
    r1.mirrored("C_Office", "SM_Container_2", -650, -2350, 90, north={"name": "SM_Container_1"})
    r1.mirrored("C_Truck", "SM_OldTruck_1", 600, -1450, -20, north={"name": "SM_OldTruck_2", "yaw": 20})
    for label, kind, x, y, yaw in (("C_C1", "chest", -800, -650, 0), ("C_C2", "full", 300, -2750, 90), ("C_C3", "low", 1350, -2150, 0),
                                   ("C_C4", "chest2", 1600, -950, 0), ("C_C5", "sill", -300, -900, 0), ("C_C6", "low", 1450, -2950, 90)):
        cover(label, kind, x, y, yaw)
    sign("C_Sign_S", "LOGISTICS", 2010, -2400, ground(2010, -2400) + 330, 180, 70)
    sign("C_Sign_N", "LOGISTICS", 2010, 2400, ground(2010, 2400) + 330, 180, 70)


# =====================================================================================================================
# ZONE D - the OPS POST: a two level blockhouse of known parts (doors, windows, staircase, roof with railings)
# =====================================================================================================================

POST_X0, POST_X1, POST_Y0, POST_Y1 = 0.0, 1100.0, -350.0, 350.0


def build_ops_post():
    folder("R2_13_ZoneD_OpsPost")
    floor = max(ground(x, y) for x in (POST_X0, POST_X1) for y in (POST_Y0, POST_Y1))
    zf = floor - 8.0
    H = 312.0

    def piece(label, xa, ya, xb, yb, z0, z1):
        block(label, xa, ya, xb, yb, z1 - z0, 2, z=zf + z0, core=True)

    # south wall (y = POST_Y0): full, window (sill 1.05 m, lintel from 2.25 m), full
    piece("Post_S_A", POST_X0, POST_Y0, 300, POST_Y0, 0, H)
    piece("Post_S_Sill", 300, POST_Y0, 600, POST_Y0, 0, 105)
    piece("Post_S_Lintel", 300, POST_Y0, 600, POST_Y0, 225, H)
    piece("Post_S_B", 600, POST_Y0, POST_X1, POST_Y0, 0, H)
    # north wall: full, window, full
    piece("Post_N_A", POST_X0, POST_Y1, 500, POST_Y1, 0, H)
    piece("Post_N_Sill", 500, POST_Y1, 800, POST_Y1, 0, 105)
    piece("Post_N_Lintel", 500, POST_Y1, 800, POST_Y1, 225, H)
    piece("Post_N_B", 800, POST_Y1, POST_X1, POST_Y1, 0, H)
    # west wall: door in the middle (1.6 m)
    piece("Post_W_A", POST_X0, POST_Y0, POST_X0, -80, 0, H)
    piece("Post_W_B", POST_X0, 80, POST_X0, POST_Y1, 0, H)
    piece("Post_W_Lintel", POST_X0, -80, POST_X0, 80, 225, H)
    # east wall: door toward the south end (the staircase lands in the middle of the roof edge)
    piece("Post_E_A", POST_X1, POST_Y0, POST_X1, -330 + 30, 0, H)
    piece("Post_E_B", POST_X1, -140, POST_X1, POST_Y1, 0, H)
    piece("Post_E_Lintel", POST_X1, -300, POST_X1, -140, 225, H)

    # roof: four wooden decks (6 x 4 m) resting on the walls, 12 x 8 m
    deck_z = zf + H
    for k, (cx, cy) in enumerate(((250, -200), (850, -200), (250, 200), (850, 200))):
        place("Post_Roof_%d" % k, "SM_Platform_3", cx, cy, 90, z=deck_z)
    # outside staircase on the east side, climbing westward straight onto the edge of the roof. The ground falls toward the east:
    # the staircase is scaled (height and length together, same slope) so its first step is on the ground and its last one
    # at the level of the roof
    deck_top = deck_z + 25.0
    stair_scale = 1.0
    for _ in range(3):
        base_x = POST_X1 + 50 + 524.0 * stair_scale
        base_z = ground(base_x, 0)
        stair_scale = (deck_top - 4.0 - base_z) / 300.0
    base_x = POST_X1 + 50 + 524.0 * stair_scale
    place("Post_Stair", "SM_Stair_3", POST_X1 + 50 + 262.0 * stair_scale, 0, -90, scale=(1.0, stair_scale, stair_scale), z=ground(base_x, 0) - 2.0)
    log("OPS POST staircase scale %.3f, base %.0f, top %.0f" % (stair_scale, ground(base_x, 0), deck_top))
    # railings on the roof edges (1.2 m): an exposed position, with something to lean on
    top = deck_z + 25.0
    for k, x in enumerate((-50, 250, 550, 850)):
        place("Post_Rail_S_%d" % k, "SM_Railing_3", x + 150, POST_Y0 - 45, 0, z=top)
        place("Post_Rail_N_%d" % k, "SM_Railing_3", x + 150, POST_Y1 + 45, 0, z=top)
    for k, y in enumerate((-400, -100)):
        place("Post_Rail_W_%d" % k, "SM_Railing_3", POST_X0 - 45, y + 150, 90, z=top)
    place("Post_Rail_W_2", "SM_Railing_4", POST_X0 - 45, 275, 90, z=top)
    place("Post_Rail_E_0", "SM_Railing_3", POST_X1 + 45, -255, 90, z=top)
    place("Post_Rail_E_1", "SM_Railing_3", POST_X1 + 45, 265, 90, z=top)
    # inside: a workshop
    place("Post_Workbench", "WH:Workbench", 300, 200, 180)
    place("Post_Lockers", "WH:Locker", 950, -230, 0)
    place("Post_Cabinet", "WH:ElectricalCabinet", 120, -250, 90)
    place("Post_Crates", "WH:PlasticCrate_A", 700, 150, 15)
    lamp("Post_Lamp_In", 550, 0, zf + 290, 35.0, True)
    lamp("Post_Lamp_Roof", 550, 0, top + 240, 30.0, False)
    sign("Post_Sign_S", "OPS POST", 450, POST_Y0 - 62, zf + 270, -90, 55)
    sign("Post_Sign_N", "OPS POST", 650, POST_Y1 + 62, zf + 270, 90, 55)
    for label, x, y in (("Post_W", -200, -200), ("Post_E", 1300, -400), ("Post_In", 550, -150), ("Post_Roof", 550, 0)):
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, (top if label == "Post_Roof" else zf) + 60.0), unreal.Rotator())
        finish(point, "BotCover_" + label, ("BotCover",))
    log("OPS POST floor %.0f, roof %.0f" % (zf, top))
    return zf, top


# =====================================================================================================================
# Gameplay: roam points, nav bounds, review cameras
# =====================================================================================================================

def build_gameplay(post_floor, post_roof):
    folder("R2_20_Gameplay")
    half = [("A_Hopper", (-6150, -1500)), ("A_Bench", (-5300, -2300)), ("A_Rim", (-4300, -3000)), ("A_West", (-6900, -2600)),
            ("B_Tower", (-2300, -2500)), ("B_Terrace", (-1800, -1650)), ("B_West", (-3600, -2300)),
            ("C_Yard", (500, -2300)), ("C_ShedIn", (2400, -1600)), ("C_ShedDeep", (2600, -3000)), ("C_Racks", (1200, -3000)),
            ("Court_Exit_W", (-2250, -3200)), ("Court_Exit_E", (1850, -3200))]
    center = [("A_Crane", (-5000, 0)), ("B_Under", (-3800, 0)), ("B_East", (-1900, 0)), ("D_PostW", (-300, 0)), ("D_PostE", (1500, 0)),
              ("C_Alley", (3000, 0))]
    points = [(n + "_S", (x, y)) for n, (x, y) in half] + [(n + "_N", (x, -y)) for n, (x, y) in half] + center
    for name, (x, y) in points:
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, ground(x, y) + 60), unreal.Rotator())
        finish(point, "BotRoamPoint_" + name, ("BotRoamPoint",))
    roof = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(550, 0, post_roof + 60), unreal.Rotator())
    finish(roof, "BotRoamPoint_D_PostRoof", ("BotRoamPoint",))
    log("Bot roam points: %d" % (len(points) + 1))

    nav = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector((X0 + X1) * 0.5, 0, 900), unreal.Rotator())
    origin, extent = nav.get_actor_bounds(False)
    if extent.x > 1.0:
        nav.set_actor_scale3d(unreal.Vector((X1 - X0) * 0.5 / extent.x, (Y1 - Y0) * 0.5 / extent.y, 1400.0 / extent.z))
    finish(nav, "NavMeshBounds_QuarryOutpostR2")

    folder("R2_30_ReviewCameras")
    cams = [("Overview_SW", (-9800, -7600, 4600), (-1600, 0, 300)), ("Overview_NE", (5600, 7200, 4200), (-2200, 0, 300)),
            ("Preview", (-3300, -3900, 420), (-2600, -300, 500)), ("Post_Window", (450, -150, 160), (450, -2500, 150)),
            ("Spawn_S", (-200, -4300, 260), (-200, -2000, 150)), ("Spawn_N", (-200, 4300, 260), (-200, 2000, 150)),
            ("Lane_A", (-5800, -4000, 300), (-5600, 0, 200)), ("Lane_B", (-3300, -3800, 300), (-2600, 0, 300)), ("Lane_C", (1000, -3200, 260), (1300, 0, 150)),
            ("Post_Roof", (550, -100, 0), (-2000, -1500, 0))]
    for name, loc, target in cams:
        l = unreal.Vector(*loc)
        t = unreal.Vector(*target)
        if name not in ("Overview_SW", "Overview_NE", "Preview"):
            l.z = (post_roof + 170 if name == "Post_Roof" else ground(loc[0], loc[1]) + loc[2])
            t.z = ground(target[0], target[1]) + (target[2] if name != "Post_Roof" else 120)
        cam = eas.spawn_actor_from_class(unreal.CameraActor, l, unreal.MathLibrary.find_look_at_rotation(l, t))
        cam.camera_component.set_editor_property("field_of_view", 80.0)
        finish(cam, "ReviewCam_" + name, ("SF_ReviewCamera", name))


def nav_checks(post_floor, post_roof):
    s0, s1 = (-300, -3950), (-300, 3950)
    targets = [("T0 -> T1 spawn", s0, s1, None), ("T0 -> quarry crane", s0, (-5000, 0), None), ("T0 -> quarry hopper N", s0, (-6150, 1500), None),
               ("T0 -> plant tower N", s0, (-2000, 2800), None), ("T0 -> under conveyor", s0, (-3800, 0), None),
               ("T0 -> shed S inside", s0, (2400, -1600), None), ("T0 -> shed N deep", s0, (2600, 3000), None), ("T0 -> alley", s0, (3000, 0), None),
               ("T0 -> OPS POST inside", s0, (550, -150), post_floor), ("T0 -> OPS POST roof", s0, (550, 0), post_roof),
               ("T1 -> OPS POST roof", s1, (550, 0), post_roof), ("T1 -> quarry hopper S", s1, (-6150, -1500), None),
               ("T1 -> shed S deep", s1, (2600, -3000), None)]
    out = []
    for name, a, b, zb in targets:
        za = ground(*a) + 100
        out.append((name, (a[0], a[1], za), (b[0], b[1], (zb if zb is not None else ground(*b)) + 100)))
    return out


def check_navigation(world, post_floor, post_roof):
    ok_all = True
    for name, start, end in nav_checks(post_floor, post_roof):
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, unreal.Vector(*start), unreal.Vector(*end))
        if path is None or not path.is_valid():
            log("NAV FAIL  %-28s no path" % name)
            ok_all = False
            continue
        pts = path.get_editor_property("path_points")
        last = pts[-1]
        miss = math.hypot(last.x - end[0], last.y - end[1])
        dz = abs(last.z - end[2])
        good = (not path.is_partial()) and miss < 200 and dz < 200
        ok_all = ok_all and good
        log("NAV %s %-28s length %5.0f m, %2d points, end miss %4.0f cm, dz %4.0f, partial=%s" % ("OK  " if good else "FAIL", name, path.get_path_length() / 100.0, len(pts), miss, dz, path.is_partial()))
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
    build_zone_a()
    build_zone_b()
    build_zone_c()
    post_floor, post_roof = build_ops_post()
    build_gameplay(post_floor, post_roof)
    state["post"] = (post_floor, post_roof)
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
    ("03_spawn_south", g3(-200, -4250, 170), g3(-200, -2000, 120)),
    ("04_court_exit_w", g3(-2090, -2950, 175), g3(-1990, -4000, 130)),
    ("05_ops_post", g3(-1500, -1500, 300), g3(550, 0, 200)),
    ("06_post_stair", g3(1700, -900, 250), g3(1200, 100, 250)),
    ("07_lane_a", g3(-5800, -4000, 170), g3(-5600, 0, 200)),
    ("08_lane_b", g3(-3300, -3800, 170), g3(-2600, 0, 300)),
    ("09_lane_c", g3(1000, -3200, 170), g3(1300, 0, 150)),
    ("10_shed_inside", g3(2300, -3900, 170), g3(3000, -800, 150)),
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
            if (runner["wait"] >= 60 and not unreal.NavigationSystemV1.is_navigation_being_built(runner["world"])) or runner["wait"] > 4000:
                ok = check_navigation(runner["world"], *state["post"])
                log("NAV summary: %s" % ("all paths found" if ok else "SOME PATHS FAILED"))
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


log("R2 report file: " + REPORT)
runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
