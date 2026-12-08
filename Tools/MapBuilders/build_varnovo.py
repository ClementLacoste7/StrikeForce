# Strike Force - Varnovo map builder (Lot 24)
#
# Builds /Game/Maps/L_Varnovo.umap: a small town of Eastern Europe at the end of winter, under an overcast sky. Third map
# of the game, built with the helpers of build_quarry_outpost_r4.py (imported as a library, as Dockside does: buildings
# with real floors and openings, covers with their bot points, kit pieces, automatic checks) on flat ground. Every
# generated actor is tagged SF_Varnovo: running the script again rebuilds them. No other map is opened by this script.
#
#   Tools/Automation/lookdev_town.ps1 -Name v1 -Phase p1     (or run_editor.ps1 -Script .../build_varnovo.py)
# Environment variables: SF_BUILD_REPORT (report file), SF_CHECKS_JSON (checks read by Tools/Tests/lot19_probe.py),
# SF_QUIT_EDITOR=1, SF_TOWN_LOOK (key=value pairs of LOOK to try a light without editing this file).
# Assets: Tools/AssetSetup/import_lot24_town.py (pieces, surfaces, signs of the town), the R4 kit and the scans.
#
# Layout (attack axis Y: team 0 spawns south, team 1 north; mirrored on Y = 0, the dressing differs between the halves):
#   X -42..-14.5 m  LANE A, THE GARAGES, close range. A cooperative of garages: a row along the west wall, a double row
#                   in the middle with a cross alley, driveways of mud and slush between them, garages left open with
#                   what people keep in them; the rows stop at the middle of the map around a yard with a burnt car.
#   X -14.5..14.5 m LANE B, THE STREET AND THE SQUARE, mid range. A street lined with two storey shops with flats over
#                   them, a cobbled square in the middle with the monument, a kiosk, a bus shelter, benches, cars.
#   X 14.5..42 m    LANE C, THE BLOCKS, mid range from the floors. A panel block of three storeys per half (flats with
#                   their furniture, balconies over the courtyard, windows on the square), a courtyard in the middle with
#                   a playground and a small grocery of one storey.
#   Y +-34.5 m      BASE LINE of each team: a wall of T-walls with six exits behind baffles: no line of sight into the
#                   spawns.
# Light: an overcast day at the end of winter, the sun veiled, soft shadows, a pale grey sky (the panorama of R4,
# desaturated and veiled), a light haze, a cold and slightly desaturated grade.

import json
import math
import os
import random
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get("SF_BUILD_REPORT", os.path.join(HERE, "build_varnovo_report.txt"))
os.environ["SF_BUILD_REPORT"] = REPORT
os.environ.setdefault("SF_CHECKS_JSON", os.path.splitext(REPORT)[0] + "_checks.json")
os.environ["SF_R4_LIBRARY"] = "1"
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_quarry_outpost_r4 as r4  # noqa: E402

r1 = r4.r1
MAP_PATH = "/Game/Maps/L_Varnovo"
GEN_TAG = "SF_Varnovo"
r4.MAP_PATH = MAP_PATH
r4.GEN_TAG = GEN_TAG
r1.GEN_TAG = GEN_TAG
r4.FOLDER_ROOT = "Varnovo/"

X0, X1, Y0, Y1 = -4200.0, 4200.0, -4400.0, 4400.0
BASE_LINE = 3450.0
LANE_AB, LANE_BC = -1450.0, 1450.0
TOWN = "/Game/Environment/Town/"


def flat(x, y):
    """The town is flat: the top of its roads is the zero of the map"""
    return 0.0


r1.ground = flat
r4.ground = flat
eas, eal, log, finish, lc = r4.eas, r4.eal, r4.log, r4.finish, r4.lc
place, cube, folder, rot = r4.place, r4.cube, r4.folder, r4.rot
checks, counts, stats = r4.checks, r4.counts, r4.stats
Frame = r4.Frame

# exits of the base line (X of their middle, 4 m wide): two per lane
EXITS = [-3300.0, -1650.0, -550.0, 550.0, 2000.0, 3500.0]
# Lot 24, cycle 16: 3 m behind the baffles of the base instead of 1.2 to 1.9 m (half the lives of the review matches began
# on a T-wall a meter away), clear of the cars, the shelter, the crates, the pallets, the snow heaps, the playground and
# the fences of the two yards (the starts of the north base are the same points mirrored)
SPAWN_POINTS = [(-3700, -4180), (-2450, -4190), (-2050, -4170), (-600, -4190), (-50, -4170), (1200, -4180), (2400, -4170), (3300, -4190)]
r4.SPAWN_POINTS = SPAWN_POINTS
r4.CHECK_STARTS = {0: (300.0, -4000.0), 1: (300.0, 4000.0)}
r4.CHECK_ROUTES = [("T0 -> T1 spawn", 0, 1), ("T0 -> garages middle", 0, (-2700, 0, 90)), ("T0 -> square", 0, (0, -900, 90)),
                   ("T0 -> courtyard", 0, (3500, 0, 90)), ("T0 -> garage cross alley", 0, (-2400, -1980, 90)), ("T1 -> block south", 1, (2600, -1900, 90)),
                   ("T1 -> street south", 1, (0, -2500, 90)), ("T0 -> garages north", 0, (-3300, 2400, 90))]
r4.CHECK_PASSAGES = [("west driveway", (-3300, -2900), (-3300, -900)), ("garage cross alley", (-3400, -1980), (-1600, -1980)),
                     ("east driveway", (-1630, -2900), (-1630, -900)), ("street", (0, -3100), (0, -1500)),
                     ("passage south of the square", (-1300, -1550), (1300, -1550)), ("alley west of the block", (1550, -3200), (1550, -1800))]
r4.CHECK_QUARRY_FACE = False
r4.EXPORT_LAYOUT = False

# the look of an overcast day at the end of winter: the sun veiled by a thick sky, soft shadows, a grey sky, a haze, a
# cold grade. Lot 24, cycle 9: the town looked flat (review of the cycle 6), the sky lit it more than the sun (3.2 for
# the sun, 2.1 for the sky, shadows of 18 degrees that hardly showed). Three looks compared on the review cameras and the
# first person views (Saved/Lot24/sheets/c9_*): the sun 5.2 and the sky 1.45, shadows of 5 degrees, a little more
# contrast, a darker exposure; the overcast stays, the volumes read
LOOK = dict(r4.LOOK)
LOOK.update({
    "sun_pitch": -42.0, "sun_yaw": 140.0, "sun_intensity": 5.2, "sun_color": (0.93, 0.95, 1.0), "sun_source_angle": 5.0,
    "sun_volumetric": 0.4, "sun_shaft_bloom": 0.0, "sun_contact_shadow": 0.03, "sun_indirect": 1.3,
    "sky_intensity": 1.45, "sky_volumetric": 0.8, "rayleigh": 0.012, "mie_scattering": 0.012, "mie_anisotropy": 0.4,
    "fog_z": -150.0, "fog_density": 0.026, "fog_falloff": 0.11, "fog_start": 400.0, "fog_max_opacity": 0.85, "fog_cutoff": 0.0,
    "fog_color": (0.60, 0.63, 0.68), "fog_sun_color": (0.66, 0.68, 0.72), "fog_sun_exponent": 6.0, "fog_sun_start": 2500.0,
    "vfog": True, "vfog_distribution": 0.6, "vfog_albedo": (214, 220, 228), "vfog_extinction": 1.0, "vfog_distance": 6500.0, "vfog_near": 300.0,
    "exposure_bias": 0.55, "local_highlight": 0.8, "local_shadow": 0.55, "local_detail": 1.0,
    "film_slope": 0.9, "film_toe": 0.58, "film_shoulder": 0.26, "film_black_clip": 0.0, "film_white_clip": 0.04,
    "white_temp": 7100.0, "white_tint": 0.0,
    "saturation": (0.82, 0.82, 0.82, 1.0), "contrast": (1.15, 1.15, 1.15, 1.0),
    "gain_shadows": (0.95, 0.99, 1.06, 1.0), "saturation_shadows": (0.85, 0.85, 0.85, 1.0), "gain_highlights": (1.0, 1.0, 1.0, 1.0),
    "gain_midtones": (0.99, 1.0, 1.02, 1.0),
    "bloom": 0.3, "vignette": 0.35, "grain": 0.14, "grain_shadows": 0.6, "grain_highlights": 0.2, "fringe": 0.12, "lens_flare": 0.0,
    # the panorama of R4, its veil turned into a thick grey sky: no glow of a sun, a grey haze over the horizon
    "sky_dome": True, "clouds": False, "sky_instance": "/Game/Environment/Sky/MI_SF_Sky_Overcast", "sky_yaw": 233.0,
    "sky_dome_intensity": 0.62, "sky_desaturation": 0.9, "sky_tint": (0.86, 0.89, 0.93),
    "haze_height": 0.35, "haze_exponent": 1.6, "haze_amount": 1.0, "haze_color": (0.72, 0.75, 0.80), "haze_intensity": 0.9,
    "glow_exponent": 8.0, "glow_intensity": 0.15, "glow_color": (0.9, 0.92, 0.95),
})
if os.environ.get("SF_TOWN_LOOK"):
    # key=value pairs separated by commas, to try a look without editing this file (numbers only)
    for pair in os.environ["SF_TOWN_LOOK"].split(","):
        k, v = pair.split("=")
        k = k.strip()
        # a grade of four channels (contrast, saturation) takes the number on its three colours
        LOOK[k] = (float(v),) * 3 + (1.0,) if isinstance(LOOK.get(k), tuple) and len(LOOK[k]) == 4 else float(v)
r4.LOOK = LOOK

WARM = (1.0, 0.86, 0.66)
CAR_PAINTS = ["CarPaint_Red", "CarPaint_Blue", "CarPaint_Beige", "CarPaint_Green", "CarPaint_White"]
TOWN_MESHES = ["SM_Town_Car", "SM_Town_CarWreck", "SM_Town_Kiosk", "SM_Town_BusShelter", "SM_Town_Monument", "SM_Town_Bench", "SM_Town_BareTree_A",
               "SM_Town_BareTree_B", "SM_Town_SnowPile_A", "SM_Town_SnowPile_B", "SM_Town_SnowPile_C", "SM_Town_Playground", "SM_Town_Dumpster",
               "SM_Town_LowFence", "SM_Town_StreetSign", "SM_Town_GarageDoors", "SM_Town_GarageDoorsOpen", "SM_Town_Balcony", "SM_Town_Sofa",
               "SM_Town_Bed", "SM_Town_Wardrobe", "SM_Town_KitchenUnit", "SM_Town_WoodTable", "SM_Town_WoodChair", "SM_Town_TV", "SM_Town_Radiator",
               "SM_Town_Fridge"]


def register():
    r4.register_meshes()
    for name in TOWN_MESHES:
        r1._meshes[name] = r4.asset(TOWN + "Meshes/" + name)


def no_collision(actor):
    if actor:
        comp = actor.static_mesh_component
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("can_ever_affect_navigation", False)
    return actor


def car(label, x, y, yaw, paint=None, wreck=False, cover=True):
    """A parked or abandoned car (pivot on the ground, length along X), a little out of level on a soft tyre, with its
    two bot cover points on its long sides"""
    actor = r4.spawn_pivot(label, "SM_Town_CarWreck" if wreck else "SM_Town_Car", x, y, 0.0, yaw)
    if actor and not wreck:
        actor.static_mesh_component.set_material(0, r4.mat(paint or CAR_PAINTS[(abs(int(x)) // 200 + abs(int(y)) // 300) % len(CAR_PAINTS)]))
    if actor:
        actor.set_actor_rotation(unreal.Rotator(roll=1.2 if (int(x) // 100) % 2 else -0.8, pitch=0.6, yaw=yaw), False)
    if cover:
        nx, ny = rot(0.0, 150.0, yaw)
        r4.cover_point(label + "_A", x + nx, y + ny)
        r4.cover_point(label + "_B", x - nx, y - ny)
        checks["covers"].append({"name": label, "kind": "car", "x": x, "y": y, "yaw": yaw, "reach": 150.0})
        counts["covers"] += 1
    return actor


def snow(label, x, y, yaw, size="B"):
    a = r4.spawn_pivot(label, "SM_Town_SnowPile_" + size, x, y, -2.0, yaw)
    if a:
        a.static_mesh_component.set_material(0, r4.mat("Snow_Pile"))
    no_collision(a)
    return a


GLAZED = {"SM_Town_Kiosk": 2, "SM_Town_BusShelter": 2}


# Lot 24, cycle 9: the kiosk was painted in the flat blue and red of the kit, the brightest colours of the town (the
# review of the cycle 6 found the town looked like a toy): the darker car paints, with their wear, on the same slots
REPAINT = {"SM_Town_Kiosk": {"Paint_Blue": "CarPaint_Blue", "Paint_Red": "CarPaint_Red"},
           "SM_Town_Playground": {"Paint_Blue": "CarPaint_Blue", "Paint_Red": "CarPaint_Red", "Paint_Yellow": "CarPaint_Beige"}}


def glaze(actor, mesh):
    """The kiosk and the bus shelter get the translucent dirty pane of the kit on their glass slot (their first import
    named it Glass_Dirty, an opaque dark glass; a reimport keeps the names of the slots)"""
    if actor and mesh in GLAZED:
        actor.static_mesh_component.set_material(GLAZED[mesh], r4.mat("Glass_Pane"))
    if actor and mesh in REPAINT and WEATHER:
        comp = actor.static_mesh_component
        for slot in comp.get_material_slot_names():
            for old, new in REPAINT[mesh].items():
                if str(slot).endswith(old):
                    comp.set_material_by_name(slot, r4.mat(new))
                    log("REPAINT %s slot %s -> %s" % (mesh, slot, new))
    return actor


def nav_null(label, x0, x1, y0, y1, z0=-40.0, height=340.0):
    """No navigation on this area (NavArea_Null volume, as the conveyors of Quarry Outpost R3): the bots and the automatic
    player walk round it"""
    vol = eas.spawn_actor_from_class(unreal.NavModifierVolume, unreal.Vector((x0 + x1) * 0.5, (y0 + y1) * 0.5, z0 + height * 0.5), unreal.Rotator())
    origin, extent = vol.get_actor_bounds(False)
    if extent.x > 1.0:
        vol.set_actor_scale3d(unreal.Vector((x1 - x0) * 0.5 / extent.x, (y1 - y0) * 0.5 / extent.y, height * 0.5 / extent.z))
    try:
        vol.set_editor_property("area_class", unreal.NavArea_Null)
    except Exception as error:
        log("WARNING nav null %s: %s" % (label, error))
    finish(vol, "NavNull_" + label)
    return vol


def town_tree(label, mesh, x, y, yaw):
    """A bare tree in the playing area. Lot 24, cycle 21: no navigation 0.9 m around its trunk. Its collision is the
    trunk alone, 42 cm wide, and its limbs fork from 1.5 m: the paths went past the trunk, the automatic player caught on
    its box twice in one film (60 cm from the middle of the trunks of the square and of a courtyard) and the camera stood
    in the limbs or against the bark for seconds (film_town_d, 100 to 138 s). The bots and the player now walk round"""
    tree = r4.spawn_pivot(label, mesh, x, y, 0.0, yaw)
    nav_null(label, x - 90.0, x + 90.0, y - 90.0, y + 90.0)
    return tree


# half width of the band without navigation along a row of T-walls: the foot reaches 60 cm from the line, a bot capsule is
# 40 cm in radius, 10 cm to spare
TWALL_CLEAR = 110.0


def twall_row(label, x0, y0, x1, y1, gaps=()):
    """A row of T-walls of the R4 library (along X or along Y), with a band without navigation on both sides.
    Lot 24, improvement loop: the navigation takes the 46 cm foot of a T-wall for a step and runs 35 cm from the stem, over
    the foot. Bots following a path along a row rode up onto the foot and stuck at a joint between two segments, hopping
    aside and walking back into the same place (seen at the baffles of both bases of Varnovo, up to ten hops). The band
    keeps the paths beside the foot"""
    r4.twall_run(label, x0, y0, x1, y1, gaps=gaps)
    if os.environ.get("SF_TOWN_TWALL_NAV", "1") == "0":
        return
    length = math.hypot(x1 - x0, y1 - y0)
    dx, dy = (x1 - x0) / length, (y1 - y0) / length
    stretches, pos = [], 0.0
    for (a, b) in sorted((max(0.0, a), min(length, b)) for a, b in gaps if b > 0.0 and a < length):
        if a - pos > 40.0:
            stretches.append((pos, a))
        pos = max(pos, b)
    if length - pos > 40.0:
        stretches.append((pos, length))
    for k, (a, b) in enumerate(stretches):
        xa, ya, xb, yb = x0 + dx * a, y0 + dy * a, x0 + dx * b, y0 + dy * b
        nav_null("%s_%d" % (label, k), min(xa, xb) - (TWALL_CLEAR if abs(dx) < 0.5 else 0.0), max(xa, xb) + (TWALL_CLEAR if abs(dx) < 0.5 else 0.0),
                 min(ya, yb) - (TWALL_CLEAR if abs(dy) < 0.5 else 0.0), max(ya, yb) + (TWALL_CLEAR if abs(dy) < 0.5 else 0.0))


def town_cover(label, mesh, x, y, yaw, reach=150.0, kind="town"):
    """A town piece that hides a player (dumpster, kiosk, bus shelter): placed on the ground with its bot points"""
    glaze(r4.spawn_pivot(label, mesh, x, y, 0.0, yaw), mesh)
    nx, ny = rot(0.0, reach, yaw)
    r4.cover_point(label + "_A", x + nx, y + ny)
    r4.cover_point(label + "_B", x - nx, y - ny)
    checks["covers"].append({"name": label, "kind": kind, "x": x, "y": y, "yaw": yaw, "reach": reach})
    counts["covers"] += 1


# =====================================================================================================================
# Ground, limits, background
# =====================================================================================================================

def build_ground():
    folder("VN_01_Ground")
    # the roads: a slab of asphalt under melting snow over the town, its top the zero of the map; around it snow
    # fields 2 cm lower (seen in the overviews: one slab of slush to the horizon repeated its patches like a chessboard)
    cube("Town_Slab", 0.0, 0.0, -600.0, X1 - X0 + 2400.0, Y1 - Y0 + 2400.0, 600.0, 0.0, "Slush")
    cube("Fields_Slab", 0.0, 0.0, -602.0, 30000.0, 30000.0, 600.0, 0.0, "Snow_Dirty", shadow=False)
    # the garages: dark mud over the driveways (6 mm: nothing to walk into)
    cube("Garages_Mud", (X0 + LANE_AB) * 0.5, 0.0, 0.0, LANE_AB - X0, 2 * BASE_LINE + 600.0, 0.6, 0.0, "Mud_Town", collide=False, shadow=False)
    # the square: setts, a kerb around it
    cube("Square_Setts", 0.0, 0.0, 0.0, 2 * LANE_BC, 2800.0, 0.8, 0.0, "Cobble", collide=False, shadow=False)
    # sidewalks of the street (12 cm, kerbs of precast concrete) from the base line to the square
    for side, sy in (("S", 1.0), ("N", -1.0)):
        for k, (xa, xb) in enumerate(((-700.0, -400.0), (400.0, 700.0))):
            cy = -(BASE_LINE + 1400.0) * 0.5 * sy
            cube("Sidewalk_%s_%d" % (side, k), (xa + xb) * 0.5, cy, 0.0, xb - xa, BASE_LINE - 1400.0, 12.0, 0.0, "Concrete_Wet", shadow=False)
            kx = xb if xa < 0 else xa
            cube("Kerb_%s_%d" % (side, k), kx, cy, 0.0, 18.0, BASE_LINE - 1400.0, 14.0, 0.0, "Concrete_Precast", shadow=False)
        # the courtyard of the blocks: trodden snow over mud
        cube("Courtyard_Snow_%s" % side, (LANE_BC + X1) * 0.5, -1300.0 * sy, 0.0, X1 - LANE_BC - 400.0, 1400.0, 0.7, 0.0, "Snow_Dirty", collide=False, shadow=False)
    cube("Courtyard_Mud", (LANE_BC + X1) * 0.5, 0.0, 0.0, X1 - LANE_BC, 1400.0, 0.6, 0.0, "Mud_Town", collide=False, shadow=False)


def build_perimeter():
    folder("VN_02_Perimeter")
    # the west wall of the cooperative (the garages stand against it) and the east fence behind the blocks
    cube("Wall_West", X0 - 30.0, 0.0, 0.0, 60.0, Y1 - Y0, 300.0, 0.0, "Wall_Render")
    cube("Wall_West_Cap", X0 - 30.0, 0.0, 300.0, 80.0, Y1 - Y0, 12.0, 0.0, "Concrete_Precast", shadow=False)
    twall_row("Limit_E", X1, Y0, X1, Y1)
    twall_row("Limit_S", X0, Y0, X1 + 60, Y0)
    twall_row("Limit_N", X0, Y1, X1 + 60, Y1)
    folder("VN_02_Perimeter/Limits")
    for label, xa, ya, xb, yb in (("Limit_South", X0 - 200, Y0, X1 + 200, Y0), ("Limit_North", X0 - 200, Y1, X1 + 200, Y1), ("Limit_East", X1, Y0 - 200, X1, Y1 + 200)):
        r4.limit_collider(label, min(xa, xb) - 10, min(ya, yb) - 10, max(xa, xb) + 10, max(ya, yb) + 10, 352.0, 2600.0)
    r4.limit_collider("Limit_West", X0 - 70.0, Y0 - 200.0, X0 + 10.0, Y1 + 200.0, 300.0, 2600.0)
    checks["limits"] = [
        {"name": "west_wall", "start": [-3500, 1500], "dir": [-1.0, 0.0], "shot": True},
        {"name": "south_wall", "start": [-2600, -4200], "dir": [0.0, -1.0], "shot": True},
        {"name": "north_wall", "start": [1000, 4200], "dir": [0.0, 1.0], "shot": False},
        {"name": "east_wall", "start": [4050, 600], "dir": [1.0, 0.0], "shot": True},
    ]
    folder("VN_02_Perimeter/Backdrop")
    # what stands around the town: panel blocks of five storeys (flat boxes in the facade texture), a factory chimney,
    # bare trees along the edges
    rng = random.Random(24)
    blocks = [(-6200.0, -2600.0, 90.0, 3600.0), (-6200.0, 2600.0, 90.0, 3600.0), (6400.0, -2200.0, 90.0, 4200.0), (6400.0, 2400.0, 90.0, 3800.0),
              (-1800.0, -6800.0, 0.0, 4800.0), (2600.0, -6600.0, 0.0, 3600.0), (-2400.0, 6800.0, 0.0, 4200.0), (2200.0, 7000.0, 0.0, 5000.0)]
    for k, (x, y, yaw, length) in enumerate(blocks):
        storeys = rng.choice((5, 5, 9))
        a = cube("Backdrop_Block_%d" % k, x, y, -20.0, length, 1200.0, storeys * 280.0 + 60.0, yaw, "Facade_Block", collide=False)
        a2 = cube("Backdrop_Block_%d_Roof" % k, x, y, storeys * 280.0 + 40.0, length + 40.0, 1240.0, 30.0, yaw, "Wall_Dark", collide=False, shadow=False)
    chimney = cube("Backdrop_Chimney", 7200.0, 6200.0, 0.0, 280.0, 280.0, 4200.0, 0.0, "Blockwork", collide=False)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        for k, x in enumerate((-3600.0, -1200.0, 1500.0, 3800.0)):
            r4.spawn_pivot("Backdrop_Tree_%s_%d" % (side, k), "SM_Town_BareTree_B" if k % 2 else "SM_Town_BareTree_A", x, -(Y1 + 700.0 + 300.0 * (k % 2)) * sy, 0.0, 40.0 * k,
                           collide=False)


def build_bases():
    for side, sy in (("S", 1.0), ("N", -1.0)):
        folder("VN_04_Base_" + side)
        yl = -BASE_LINE * sy
        twall_row("Base_%s_Line" % side, X0 + 40.0, yl, X1 - 40.0, yl, gaps=[(ex - 200.0 - (X0 + 40.0), ex + 200.0 - (X0 + 40.0)) for ex in EXITS])
        for k, ex in enumerate(EXITS):
            yb = -(BASE_LINE + 430.0) * sy
            twall_row("Base_%s_Baffle_%d" % (side, k), max(ex - 600.0, X0 + 100.0), yb, min(ex + 600.0, X1 - 60.0), yb)
        # the yard behind the line: the south team holds the bus depot, the north one the school yard
        if sy > 0:
            car("Base_S_Car_0", 1900.0, -4250.0, 0.0, "CarPaint_White", cover=False)
            car("Base_S_Car_1", -3250.0, -4270.0, 0.0, "CarPaint_Green", cover=False)
            glaze(r4.spawn_pivot("Base_S_Shelter", "SM_Town_BusShelter", 800.0, -4250.0, 0.0, 0.0), "SM_Town_BusShelter")
            r4.kit_on_ground("Base_S_Generator", "SM_R4_Generator", -1200.0, -4260.0, 0.0)
        else:
            for k, x in enumerate((-3800.0, -3200.0, -2600.0, 3000.0, 3600.0)):
                r4.spawn_pivot("Base_N_Fence_%d" % k, "SM_Town_LowFence", x, 4250.0, 0.0, 0.0)
            glaze(r4.spawn_pivot("Base_N_Playground", "SM_Town_Playground", -1500.0, 4230.0, 0.0, 0.0), "SM_Town_Playground")
            car("Base_N_Car_0", 1900.0, 4250.0, 180.0, "CarPaint_Blue", cover=False)
            r4.kit_on_ground("Base_N_Generator", "SM_R4_Generator", 900.0, 4260.0, 0.0)
        for k, (x, y) in enumerate(((-3900.0, -4150.0), (2700.0, -4150.0))):
            place("Base_%s_Pallet_%d" % (side, k), "MS:TarpPallet", x, y * sy, 15.0 * k)
        r4.crates("Base_%s_Crates" % side, 300.0, -4250.0 * sy, 10.0, (2, 1))
        for k, x in enumerate((-3000.0, -500.0, 2400.0)):
            r4.lamp_post("Base_%s_Flood_%d" % (side, k), x, -4300.0 * sy, 90.0 * sy, 120.0, WARM, 2000.0)
        for k, x in enumerate((-3200.0, 0.0, 3200.0)):
            snow("Base_%s_Snow_%d" % (side, k), x + 400.0, -4350.0 * sy, 0.0, "C")
    folder("VN_04_Spawns")
    for team, sy, yaw in ((0, 1.0, 90.0), (1, -1.0, -90.0)):
        for index, (px, py) in enumerate(SPAWN_POINTS):
            start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px, py * sy, 100.0), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
            start.set_editor_property("player_start_tag", unreal.Name("Team%d" % team))
            finish(start, "PlayerStart_Team%d_%d" % (team, index))


# =====================================================================================================================
# Lane A: the garages
# =====================================================================================================================

GARAGE_W, GARAGE_D, GARAGE_H = 320.0, 600.0, 260.0
GARAGE_WALLS = ["Wall_Render", "Blockwork", "Wall_Render", "Wall_Gray"]
# Lot 24, cycle 9: the faded blue of the cars instead of the flat bright blue of the kit
# Lot 24, cycle 19: the steel shutters of the windows were painted in the near black frame steel of the kit. Opened at
# right angles to the wall, under the overcast, their faces read as black boards standing out of the facades (review
# rev11, Varnovo Domination at 84 s): sand paint and rusted steel, as on the buildings of R4 (the dark olive paint of R4,
# tried first, stayed near black on the faces in the shade, probe spots C17_cars)
SHUTTER_PAINTS = ["Metal_Sand", "Steel_Rusted"]
# Lot 24, cycle 21: the open door leaves inside the buildings too (leaf_paint), the same paint as the shutters
DOOR_PAINTS = ["Metal_Olive", "CarPaint_Blue", "Steel_Rusted", "Metal_Frame", "Paint_Green", "Metal_Olive"]


def garage_row(label, x_front, y0, count, facing, open_ones=(), seed=0):
    """A row of count garages from y0 toward +Y, their doors at x_front facing +X (facing 1) or -X (facing -1). Concrete
    block walls, a flat roof with an overhang, steel doors; the garages named in open_ones have one leaf swung open and
    what is kept inside (a car, a bench, tyres), and can be entered"""
    rng = random.Random(seed)
    x_back = x_front - facing * GARAGE_D
    cx = (x_front + x_back) * 0.5
    length = count * GARAGE_W
    wall_mat = GARAGE_WALLS[seed % len(GARAGE_WALLS)]
    cube(label + "_Back", x_back + facing * 10.0, y0 + length * 0.5, 0.0, 20.0, length, GARAGE_H, 0.0, wall_mat)
    for k in range(count + 1):
        cube("%s_Side%d" % (label, k), cx, y0 + k * GARAGE_W, 0.0, GARAGE_D, 16.0, GARAGE_H, 0.0, wall_mat)
    roof = cube(label + "_Roof", cx + facing * 25.0, y0 + length * 0.5, GARAGE_H, GARAGE_D + 50.0, length + 30.0, 16.0, 0.0, "Wall_Dark")
    cube(label + "_Lintel", x_front - facing * 8.0, y0 + length * 0.5, GARAGE_H - 30.0, 16.0, length, 30.0, 0.0, wall_mat)
    door_yaw = -90.0 if facing > 0 else 90.0
    for k in range(count):
        gy = y0 + (k + 0.5) * GARAGE_W
        is_open = k in open_ones
        door = r4.spawn_pivot("%s_Door%d" % (label, k), "SM_Town_GarageDoorsOpen" if is_open else "SM_Town_GarageDoors", x_front, gy, 0.0, door_yaw)
        if door:
            door.static_mesh_component.set_material(1, r4.mat(DOOR_PAINTS[(seed * 3 + k) % len(DOOR_PAINTS)]))
        if is_open:
            inner = x_front - facing * GARAGE_D * 0.5
            kind = rng.choice(("car", "bench", "bench"))
            # the right leaf of the doors swings open: it is the half of the door toward -Y when the doors face +X,
            # toward +Y when they face -X
            open_y = gy - 60.0 * facing
            if kind == "car":
                car("%s_Car%d" % (label, k), inner, gy, 0.0 if facing > 0 else 180.0, cover=False)
            else:
                place("%s_Bench%d" % (label, k), "WH:Workbench", x_back + facing * 70.0, gy, 90.0)
                place("%s_Shelf%d" % (label, k), "WH:ShelvingUnit", inner, gy + GARAGE_W * 0.5 - 40.0, 0.0)
                for t in range(3):
                    place("%s_Tyre%d_%d" % (label, k, t), "MS:Tyre", inner + facing * 80.0, gy - 80.0, 30.0 * t, zoff=t * 20.0)
                place("%s_Drum%d" % (label, k), "WH:Barrel_Gray", x_front - facing * 90.0, gy + 90.0, 20.0)
            r4.lamp_light("point", "%s_Light%d" % (label, k), inner, gy, GARAGE_H - 25.0, 6.0, lc(*WARM), 600.0, draw_distance=6000.0)
            # the way in, checked by the builder: from the driveway to the back of the garage
            ax, bx = x_front + facing * 150.0, x_front - facing * (70.0 if kind == "car" else 200.0)
            # a garage with its car: open, but the car fills it (70 cm in front of its bumper), nobody walks in; a bay for the
            # checks (traced, not walked through by the probe)
            checks["openings"].append({"name": "%s_Door%d" % (label, k), "kind": "bay" if kind == "car" else "door", "inside": [bx, open_y, 110.0], "outside": [ax, open_y, 110.0]})
            if kind != "car":
                r4.roam_point("%s_In%d" % (label, k), x_front - facing * 160.0, open_y)
    counts["buildings"] += 1
    return x_back


def build_garages():
    folder("VN_10_LaneA_Garages")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # the north half is no copy of the south one: other garages open, other paints (seeds)
        s = 0 if sy > 0 else 10
        # west row against the wall: two blocks with a nook between them
        for b, (y0, n, opens) in enumerate(((-3250.0, 4, (1,)), (-1650.0, 3, (2,)))):
            ys = y0 if sy > 0 else -(y0 + n * GARAGE_W)
            garage_row("A_West_%s_%d" % (side, b), X0 + 20.0 + GARAGE_D, ys, n, 1.0, open_ones=opens if sy > 0 else tuple(n - 1 - o for o in opens), seed=s + b)
        # middle double row: back to back garages, doors to the west driveway and to the east one, a cross alley
        for b, (y0, n, opens_w, opens_e) in enumerate(((-3150.0, 3, (0,), (2,)), (-1820.0, 3, (1,), ()))):
            ys = y0 if sy > 0 else -(y0 + n * GARAGE_W)
            garage_row("A_MidW_%s_%d" % (side, b), -3000.0, ys, n, -1.0, open_ones=opens_w, seed=s + b + 2)
            garage_row("A_MidE_%s_%d" % (side, b), -1800.0, ys, n, 1.0, open_ones=opens_e, seed=s + b + 4)
            for end, yy in (("S", ys - 160.0), ("N", ys + n * GARAGE_W + 160.0)):
                r4.cover_point("A_Mid_%s_%d_%s" % (side, b, end), -2400.0, yy)
    folder("VN_10_LaneA_Garages/Yard")
    # the yard in the middle of the cooperative: the burnt car, a dumpster, heaps of snow
    car("A_Wreck", -2650.0, -250.0, 25.0, wreck=True)
    town_cover("A_Dumpster", "SM_Town_Dumpster", -2250.0, 450.0, 0.0, reach=140.0)
    folder("VN_10_LaneA_Garages/Covers")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        car("A_Car_%s_0" % side, -3300.0, -2050.0 * sy, 90.0 + 8.0 * sy)
        town_cover("A_Bin_%s" % side, "SM_Town_Dumpster", -3460.0, -1050.0 * sy, 90.0, reach=140.0)
        r4.covers(side, sy, [("A_C1", "jersey", -3250.0, -3050.0, 0), ("A_C2", "tyres", -2500.0, -760.0, 0)])
        for k, (x, y, yaw, size) in enumerate(((-3500.0, -2600.0, 90.0, "B"), (-3050.0, -1300.0, 90.0, "A"), (-2000.0, -1100.0, 0.0, "C"),
                                               (-3450.0, -500.0, 90.0, "C"), (-1550.0, -2000.0, 90.0, "A"))):
            snow("A_Snow_%s_%d" % (side, k), x, y * sy, yaw, size)
    folder("VN_10_LaneA_Garages/Dressing")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        for k, (x, y, yaw) in enumerate(((-3300.0, -2350.0, 0.0), (-3300.0, -600.0, 0.0))):
            r4.lamp_post("A_Lamp_%s_%d" % (side, k), x - 230.0, y * sy, yaw, 90.0, WARM, 1800.0)
        town_tree("A_Tree_%s" % side, "SM_Town_BareTree_A", -2000.0, -400.0 * sy, 70.0 * sy)
        place("A_Hose_%s" % side, "MS:Hose", -3250.0, -1500.0 * sy, 0.0, collide=False)
        place("A_Sheet_%s" % side, "MS:SheetRusty", -2200.0, -2400.0 * sy, 30.0, collide=False)


# =====================================================================================================================
# Lane B: the street and the square
# =====================================================================================================================

WEATHER = os.environ.get("SF_TOWN_WEATHER", "1") != "0"

# Lot 24, cycle 12: the rooms were bare in the films (a table and a TV in 7 m of flat): six marks on each floor instead of
# two or three (debris, papers, a crack, a stain), and boxes, bins and crates in the corners of the shops and the flats.
# SF_TOWN_CLUTTER=0 builds the rooms as before
CLUTTER = os.environ.get("SF_TOWN_CLUTTER", "1") != "0"
FLOOR_MARKS = 6 if CLUTTER else None


def weather(name, f, L, D, zf, storeys, openings, style):
    """Lot 24, cycle 9: the outer walls of the town were clean, one flat colour per face under the flat light of the
    overcast (review of the cycle 6: the town looks like a toy). Decals of the R4 kit, already validated on walls (Lot 12
    and Lot 22), laid in the spans between the openings: streaks of rain from the cornice down the top storey, grime along
    the foot of the walls over the plinth band, and on plaster a patch of peeled paint here and there. SF_TOWN_WEATHER=0
    builds the walls clean"""
    if not WEATHER:
        return
    rng = random.Random(sum(ord(c) for c in name) + 9)
    z_roof = zf + storeys * r4.STOREY
    plaster = "Plaster" in str(style.get("wall", ""))
    for side in ("S", "N", "W", "E"):
        a, b, fixed, along_u, outward = r4.side_geometry(side, L, D)
        nu, nv = (0.0, outward) if along_u else (outward, 0.0)
        into = f.yaw_of(-nu, -nv)
        laid = [0]

        def lay(along, z, decal, w, h):
            lu, lv = (along, fixed + outward * 6.0) if along_u else (fixed + outward * 6.0, along)
            x, y = f.p(lu, lv)
            if r4.wall_decal("%s_Weather%s_%d" % (name, side, laid[0]), r4.KIT + "Materials/Decals/MI_R4_Decal_" + decal, x, y, z, into, w, h):
                counts["weather"] = counts.get("weather", 0) + 1
            laid[0] += 1

        def spans(storey, kinds, margin, ends=40.0):
            cuts = sorted((o0 - margin, o1 + margin) for (o0, o1, kind) in openings.get((storey, side), []) if kind in kinds)
            out, pos = [], a + ends
            for (c0, c1) in cuts + [(b - ends, b - ends)]:
                if c0 - pos >= 90.0:
                    out.append((pos, c0))
                pos = max(pos, c1)
            return out

        # streaks of rain under the cornice, over the top storey: one every 3 m or so in the spans between its windows
        for (p0, p1) in spans(storeys - 1, ("window", "door", "bay"), 12.0):
            n = max(1, int((p1 - p0) / 300.0))
            for k in range(n):
                w = min(rng.uniform(90.0, 130.0), (p1 - p0) / n - 10.0)
                along = p0 + (k + 0.5) * (p1 - p0) / n + rng.uniform(-0.2, 0.2) * ((p1 - p0) / n - w)
                h = rng.uniform(160.0, 240.0)
                lay(along, z_roof + r4.PARAPET - 12.0 - h * 0.5, "Leak_A" if (k + laid[0]) % 2 else "Leak_B", w, h)
        # grime along the foot of the walls, over the plinth band (doors and bays cut it, windows stand above it)
        for (p0, p1) in spans(0, ("door", "bay"), 8.0, ends=10.0):
            pos = p0
            while p1 - pos >= 90.0:
                w = min(p1 - pos, rng.uniform(220.0, 320.0))
                lay(pos + w * 0.5, zf + 45.0 + 26.0, "Grime", w, 56.0)
                pos += w
        # peeled paint on plaster, on one storey of the face out of two
        if plaster:
            for storey in range(storeys):
                if rng.random() < 0.5:
                    continue
                room = [(p0, p1) for (p0, p1) in spans(storey, ("window", "door", "bay"), 20.0) if p1 - p0 >= 150.0]
                if room:
                    p0, p1 = room[rng.randrange(len(room))]
                    w = min(rng.uniform(110.0, 160.0), p1 - p0 - 20.0)
                    along = rng.uniform(p0 + w * 0.5 + 10.0, p1 - w * 0.5 - 10.0)
                    lay(along, zf + storey * r4.STOREY + rng.uniform(150.0, 240.0), "PaintPeel", w, w * 0.62)


def shop_building(name, x0, y0, sy, west, sign, number, interior_kind):
    """A shop of two storeys along the street: the shop on the ground floor (shop windows and its door on the street, a
    door at the back and one at the base end), a flat over it reached by a stair along the back wall, toward the square
    end (it climbed into the depth from the street before: 750 cm left a landing of 66 cm against the back wall, too
    narrow for the navigation to reach the flat); windows on the street, the back and the base end.
    The frame is axis aligned (the furniture checks of R4 compare world extents): u along +X over the depth of the shop,
    v along the street from the base side. Everything below is written in d (depth from the street, 0 to 750) and a
    (along the street from the base side, 0 to 1500), then put in the frame: the west shop has its street side at
    u = L, the east one at u = 0"""
    D_DEPTH, A_LEN = 750.0, 1500.0
    f = Frame(x0 - D_DEPTH if west else x0, y0, 0.0, sy)
    L, D = D_DEPTH, A_LEN
    street, back = ("E", "W") if west else ("W", "E")
    facing = {"street": street, "back": back, "base": "S", "square": "N"}

    def uv(d, a):
        return (L - d if west else d), a

    def end_span(d0, d1):
        u0, u1 = uv(d0, 0)[0], uv(d1, 0)[0]
        return min(u0, u1), max(u0, u1)

    b0, b1 = end_span(300.0, 460.0)
    w0, w1 = end_span(280.0, 460.0)
    openings = {(0, street): [(250.0, 650.0, "window"), (760.0, 920.0, "door"), (1030.0, 1250.0, "window")],
                (0, back): [(300.0, 460.0, "door"), (560.0, 740.0, "window")],
                (0, "S"): [(b0, b1, "door")],
                (1, street): [(180.0, 360.0, "window"), (560.0, 740.0, "window"), (940.0, 1120.0, "window")],
                (1, back): [(250.0, 430.0, "window")],
                (1, "S"): [(w0, w1, "window")]}
    style = {"wall": ("Plaster_Sand" if number % 2 else "Plaster_Gray"), "inner": "Wall_Interior", "number": number, "lamp_color": WARM, "sign": sign, "sign_side": street,
             "shutter_paint": SHUTTER_PAINTS[number % 2], "leaf_paint": SHUTTER_PAINTS[number % 2], "roof_kit": [("SM_R4_WaterTank", 400.0, 1200.0, 0.0), ("SM_R4_SatDish", 200.0, 300.0, 90.0)], "vents": [(400.0, 700.0)]}

    def item(mesh, d, a, toward, storey):
        u, v = uv(d, a)
        return (mesh, u, v, facing[toward], storey, 0.0)

    # the counter in the middle, shelves against the street wall by the base end and under the landing of the stair
    if interior_kind == "grocery":
        furnish = [item("SM_R4_SteelDesk", 300.0, 1100.0, "street", 0), item("SM_Town_Fridge", 687.0, 150.0, "street", 0),
                   item("SM_R4_Shelving", 53.0, 140.0, "back", 0), item("SM_R4_Shelving", 500.0, 1447.0, "base", 0)]
    else:
        furnish = [item("SM_R4_SteelDesk", 300.0, 1100.0, "street", 0), item("SM_R4_FoldingChair", 390.0, 1100.0, "back", 0),
                   item("SM_R4_Shelving", 53.0, 140.0, "back", 0), item("SM_R4_Locker", 684.0, 1415.0, "street", 0)]
    # the flat: the bed against the base end, the wardrobe on the street wall, the sofa on the back wall facing the TV,
    # the table on the side of the square, the free floor along the well
    furnish += [item("SM_Town_Bed", 600.0, 140.0, "square", 1), item("SM_Town_Wardrobe", 61.0, 460.0, "back", 1), item("SM_Town_Sofa", 675.0, 620.0, "street", 1),
                item("SM_Town_TV", 380.0, 620.0, "back", 1), item("SM_Town_WoodTable", 250.0, 1100.0, "back", 1), item("SM_Town_WoodChair", 340.0, 1100.0, "street", 1),
                item("SM_Town_Radiator", 34.0, 830.0, "back", 1)]
    # Lot 24, cycle 12: what was left behind, out of the keep-out zones of the doors, windows and stair (the rooms were
    # bare in the films: a desk and a shelf in 11 m of shop)
    clutter = [("WH:PlasticCrate_A", 60.0, 700.0, 0.0, 0), ("MS:TrashCan", 60.0, 1300.0, 0.0, 0), ("WH:PlasticCrate_A", 300.0, 1300.0, 20.0, 0),
               ("MS:KhakiBox", 60.0, 1400.0, 0.0, 1), ("MS:TrashCan", 150.0, 60.0, 0.0, 1)]
    interior = []
    for (mesh, d, a, yaw, storey) in (clutter if CLUTTER else []):
        u, v = uv(d, a)
        interior.append((mesh, u, v, yaw, storey))
    # the stair along the back wall, climbing toward the square end: its landing (1.2 m) opens on the whole flat
    su, sv = uv(640.0, 840.0)
    stair = (su, sv, 0.0, 1.0)
    ex, ey = uv(30.0, 1300.0)
    floors = r4.concrete_building(name, f, L, D, 2, openings, style, stair=stair, furnish=furnish, interior=interior,
                                  wall_items=[("SM_R4_Extinguisher", ex, 1300.0, facing["back"], 0)], shots=(560.0, 1030.0), floor_decals=FLOOR_MARKS)
    weather(name, f, L, D, floors[0], 2, openings, style)
    for k, (d, a) in enumerate(((400.0, 300.0), (400.0, 700.0))):
        x, y = f.p(*uv(d, a))
        r4.roam_point("%s_GF%d" % (name, k), x, y, floors[0])
    for k, a in enumerate((650.0, 1030.0)):
        x, y = f.p(*uv(90.0, a))
        r4.cover_point("%s_Up%d" % (name, k), x, y, floors[1])
    x, y = f.p(*uv(450.0, 1000.0))
    r4.roam_point("%s_UF" % name, x, y, floors[1])
    # a second high point of the flat, by the street windows of the base end (the label ends in UF: tag BotHigh)
    x, y = f.p(*uv(250.0, 380.0))
    r4.roam_point("%s_Base_UF" % name, x, y, floors[1])
    return floors


def build_street():
    folder("VN_20_LaneB_Street")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        number = 1 if sy > 0 else 5
        # west and east shops: the u axis runs north (south half) from the base side; v from the street outward
        shop_building("B_ShopW_" + side, -700.0, -3200.0 * sy, sy, True, "Produkty" if sy > 0 else "Bar", number, "grocery" if sy > 0 else "bar")
        shop_building("B_ShopE_" + side, 700.0, -3200.0 * sy, sy, False, "Apteka" if sy > 0 else "Hleb", number + 1, "shop")
        # the street: parked cars along the kerbs, a sign, lamps, heaps of snow pushed against the kerbs
        car("B_Car_%s_0" % side, -280.0, -2700.0 * sy, 90.0 + 3.0 * sy)
        car("B_Car_%s_1" % side, 290.0, -2050.0 * sy, -88.0 * sy)
        # across the bottom of the street, in front of the two exits of the base: a bot coming out was shot from the
        # street 2.9 s after its respawn
        car("B_Car_%s_2" % side, 250.0, -3000.0 * sy, 8.0 * sy, "CarPaint_Blue" if sy > 0 else "CarPaint_Beige")
        r4.spawn_pivot("B_StreetSign_%s" % side, "SM_Town_StreetSign", 560.0, -3100.0 * sy, 0.0, 90.0 * sy)
        for k, (x, y) in enumerate(((-560.0, -2900.0), (560.0, -2300.0), (-560.0, -1800.0))):
            r4.lamp_post("B_Lamp_%s_%d" % (side, k), x, y * sy, 0.0 if x < 0 else 180.0, 80.0, WARM, 1600.0)
        for k, (x, y, size) in enumerate(((-380.0, -3150.0, "B"), (380.0, -2550.0, "A"), (-380.0, -2050.0, "C"), (380.0, -1700.0, "B"))):
            snow("B_Snow_%s_%d" % (side, k), x, y * sy, 90.0, size)
    folder("VN_20_LaneB_Street/Square")
    # the square: the monument in the middle breaks the line down the street; kiosk and bus shelter at opposite corners
    r4.spawn_pivot("B_Monument", "SM_Town_Monument", 0.0, 0.0, 0.0, 0.0)
    for k, (x, y) in enumerate(((0.0, 260.0), (0.0, -260.0), (260.0, 0.0), (-260.0, 0.0))):
        r4.cover_point("B_Monument_%d" % k, x, y)
    checks["covers"].append({"name": "B_Monument", "kind": "monument", "x": 0.0, "y": 0.0, "yaw": 0.0, "reach": 260.0})
    counts["covers"] += 1
    town_cover("B_Kiosk", "SM_Town_Kiosk", -900.0, -780.0, 0.0, reach=180.0)
    town_cover("B_Kiosk_N", "SM_Town_Kiosk", 900.0, 780.0, 180.0, reach=180.0)
    town_cover("B_Shelter_S", "SM_Town_BusShelter", 1050.0, -950.0, 90.0, reach=150.0)
    town_cover("B_Shelter_N", "SM_Town_BusShelter", -1050.0, 950.0, -90.0, reach=150.0)
    # Lot 24, cycle 8: the two shelters were the first place where the automatic player got stuck on the map (28 blocks
    # of 164 in 55 journals): it went into the pocket in front of the bench (95 cm deep, open on one side), jumped onto
    # the bench, or caught the end of the back wall. No navigation under them nor 20 cm around: the bots and the player
    # go round them; their cover points stand 1.5 m in front and behind, outside
    nav_null("B_Shelter_S", 965.0, 1135.0, -1170.0, -730.0)
    nav_null("B_Shelter_N", -1135.0, -965.0, 730.0, 1170.0)
    car("B_Car_Square_0", -1050.0, 250.0, 90.0, "CarPaint_Beige")
    car("B_Car_Square_1", 1100.0, -200.0, -90.0, "CarPaint_Green")
    for k, (x, y, yaw) in enumerate(((-450.0, 650.0, 0.0), (450.0, -650.0, 180.0), (-650.0, -300.0, 90.0), (650.0, 300.0, -90.0))):
        r4.spawn_pivot("B_Bench_%d" % k, "SM_Town_Bench", x, y, 0.0, yaw)
    for k, (x, y) in enumerate(((-1300.0, -1250.0), (1300.0, 1250.0), (-1300.0, 1250.0), (1300.0, -1250.0))):
        town_tree("B_Tree_%d" % k, "SM_Town_BareTree_B" if k % 2 else "SM_Town_BareTree_A", x, y, 50.0 * k)
    for k, (x, y, yaw) in enumerate(((-1350.0, 0.0, 0.0), (1350.0, 600.0, 180.0), (0.0, -1330.0, 90.0), (0.0, 1330.0, -90.0))):
        r4.lamp_post("B_SquareLamp_%d" % k, x, y, yaw, 90.0, WARM, 1800.0)
    for k, (x, y, size) in enumerate(((-1300.0, -500.0, "C"), (1300.0, 900.0, "B"), (700.0, -1300.0, "A"), (-700.0, 1300.0, "B"))):
        snow("B_Snow_Square_%d" % k, x, y, 0.0 if abs(x) > abs(y) else 90.0, size)
    place("B_Manhole", "MS:Manhole", 300.0, 700.0, 0, collide=False)
    # Lot 24, improvement loop: a checkpoint of T-walls at the mouth of each street. From the bottom of one street the
    # player saw down the other one over the square, 30 to 60 m (72 % of the lines between the two streets were free,
    # the pedestal of the monument is 1.8 m wide): the automatic player made half of its kills beyond 25 m there, where
    # a bot spots four times slower, and the average profile won 12 matches of 15. A run of three segments (4.5 m) on
    # the left hand of each team as it comes out of its street, point symmetric like the rest of the square; about 80 %
    # of the lines between the two streets are cut, 7 m of the street stay open on the other side. SF_TOWN_CHECKPOINTS=0
    # builds the map without them.
    if os.environ.get("SF_TOWN_CHECKPOINTS", "1") == "1":
        folder("VN_20_LaneB_Street/Checkpoints")
        r4.covers("S", 1.0, [("B_Checkpoint", "twall3", 250.0, -1550.0, 0.0)])
        r4.covers("N", -1.0, [("B_Checkpoint", "twall3", -250.0, -1550.0, 0.0)])
        # Lot 24, cycle 21b: the band without navigation of the rows of T-walls (twall_row) on both sides of each
        # checkpoint too. Made before those bands, the checkpoints kept the paths over the 46 cm foot of their walls: in a
        # film of Domination the automatic player stood on the foot of the south one, 44 cm up, slid along the stem three
        # times and stuck (film_towndom_h, 155.9 to 159.8 s, and once more at 59.2 s). The cover points stay 1.6 m out
        if os.environ.get("SF_TOWN_TWALL_NAV", "1") != "0":
            nav_null("B_Checkpoint_S", 25.0, 475.0, -1550.0 - TWALL_CLEAR, -1550.0 + TWALL_CLEAR)
            nav_null("B_Checkpoint_N", -475.0, -25.0, 1550.0 - TWALL_CLEAR, 1550.0 + TWALL_CLEAR)


# =====================================================================================================================
# Lane C: the blocks and the courtyard
# =====================================================================================================================

def panel_block(name, sy):
    """A panel block of three storeys: three flats per storey along a corridor of rooms, a stair at the back, the
    entrance from the courtyard, balconies over it, windows on every side (the west ones on the square)"""
    f = Frame(1900.0, -3000.0 * sy, 0.0, sy)
    L, D = 2000.0, 900.0
    openings = {(0, "N"): [(180.0, 360.0, "window"), (780.0, 940.0, "door"), (1250.0, 1430.0, "window"), (1650.0, 1830.0, "window")],
                (0, "S"): [(250.0, 430.0, "window"), (1200.0, 1380.0, "window"), (1650.0, 1830.0, "window")], (0, "W"): [(380.0, 540.0, "door")],
                (0, "E"): [(380.0, 560.0, "window")]}
    for s in (1, 2):
        openings[(s, "N")] = [(180.0, 360.0, "window"), (480.0, 660.0, "window"), (790.0, 930.0, "window"), (1150.0, 1330.0, "window"), (1650.0, 1830.0, "window")]
        openings[(s, "S")] = [(250.0, 430.0, "window"), (1200.0, 1380.0, "window"), (1650.0, 1830.0, "window")]
        openings[(s, "W")] = [(200.0, 380.0, "window"), (520.0, 700.0, "window")]
        openings[(s, "E")] = [(380.0, 560.0, "window")]
    style = {"wall": "Wall_Precast_137", "inner": "Wall_Interior", "number": 7 if sy > 0 else 9, "lamp_color": WARM, "shutter_paint": SHUTTER_PAINTS[0], "leaf_paint": SHUTTER_PAINTS[0],
             "roof_kit": [("SM_R4_WaterTank", 2000.0, 700.0, 0.0), ("SM_R4_AntennaMast", 400.0, 300.0, 0.0), ("SM_R4_RoofHatch", 1200.0, 300.0, 0.0)],
             "vents": [(800.0, 500.0), (1600.0, 500.0)]}
    partitions = [(700.0, 30.0, 700.0, 870.0, [(700.0, 860.0)]), (1100.0, 30.0, 1100.0, 870.0, [(700.0, 860.0)]),
                  (1550.0, 30.0, 1550.0, 870.0, [(620.0, 780.0)])]
    furnish = []
    for s in (0, 1, 2):
        furnish += [("SM_Town_Sofa", 560.0, 75.0, "N", s, 0.0), ("SM_Town_TV", 560.0, 400.0, "S", s, 0.0), ("SM_Town_WoodTable", 250.0, 620.0, "S", s, 0.0),
                    ("SM_Town_Bed", 1310.0, 450.0, "W", s, 0.0), ("SM_Town_Wardrobe", 1480.0, 61.0, "N", s, 0.0),
                    ("SM_Town_KitchenUnit", 1939.0, 220.0, "W", s, 0.0), ("SM_Town_Fridge", 1600.0, 837.0, "S", s, 0.0), ("SM_Town_WoodTable", 1750.0, 500.0, "N", s, 0.0),
                    ("SM_Town_WoodChair", 1750.0, 580.0, "S", s, 0.0)]
    # Lot 24, cycle 12: boxes, bins and crates in the corners of the three flats of each storey, out of the keep-out zones
    clutter = []
    for s in (0, 1, 2):
        clutter += [("MS:KhakiBox", 80.0, 62.0, 0.0, s), ("MS:TrashCan", 650.0, 250.0, 0.0, s),
                    ("MS:Bin", 1500.0, 300.0, 0.0, s), ("MS:TrashCan", 1610.0, 90.0, 0.0, s), ("WH:PlasticCrate_A", 1925.0, 800.0, 0.0, s)]
        # not on the top storey: the landing of the stair reaches there (the builder found the clash)
        if s < 2:
            clutter.append(("WH:PlasticCrate_A", 1165.0, 300.0, 15.0, s))
    # two flights side by side in the corridor between the partitions: the first climbs north from the south wall, the
    # second back south from the landing (stacked in one well, the second closed the head room of the first)
    flights = [(855.0, 150.0, 0.0, 1.0), (1012.0, 700.0, 0.0, -1.0)]
    floors = r4.concrete_building(name, f, L, D, 3, openings, style, stair=flights, partitions=partitions, furnish=furnish, interior=(clutter if CLUTTER else []),
                                  wall_items=[("SM_R4_Extinguisher", 1090.0, 300.0, "W", 0)], shots=(270.0, 1740.0), floor_decals=FLOOR_MARKS)
    weather(name, f, L, D, floors[0], 3, openings, style)
    # balconies over the courtyard, on the upper storeys
    for s in (1, 2):
        for u in (270.0, 1740.0):
            x, y = f.p(u, D)
            # the piece stands on the -Y side of its plane once in Unreal (the FBX export turns the Y of Blender): yaw
            # 180 sends it outward (+Y) in the south half, 0 in the north one
            r4.spawn_pivot("%s_Balcony%d_%d" % (name, s, int(u)), "SM_Town_Balcony", x, y, floors[s] + 2.0, 180.0 if sy > 0 else 0.0)
    # the points of the upper storeys end in UF or Up<n>: the bots read them as high points (tag BotHigh) and go up to
    # watch from the windows (named F1_0, Top0, West0 at first, they were not, and the bots spent 0.5 % of their time
    # upstairs)
    for k, (u, v) in enumerate(((400.0, 620.0), (1300.0, 700.0), (1750.0, 720.0))):
        x, y = f.p(u, v)
        r4.roam_point("%s_GF%d" % (name, k), x, y, floors[0])
        r4.roam_point("%s_F1%d_UF" % (name, k), x, y, floors[1])
        r4.roam_point("%s_F2%d_UF" % (name, k), x, y, floors[2])
    for k, (u, v) in enumerate(((350.0, 760.0), (1300.0, 760.0), (1850.0, 780.0))):
        x, y = f.p(u, v)
        r4.cover_point("%s_Up%d" % (name, k), x, y, floors[1])
        r4.cover_point("%s_Top_Up%d" % (name, k), x, y, floors[2])
    for k, v in enumerate((290.0, 610.0)):
        x, y = f.p(90.0, v)
        r4.cover_point("%s_West_Up%d" % (name, k), x, y, floors[1])
        r4.cover_point("%s_WestTop_Up%d" % (name, k), x, y, floors[2])
    return floors


def grocery(name):
    """The small grocery in the middle of the courtyard: one storey, four doors, the counter and its shelves"""
    f = Frame(1950.0, -400.0, 0.0, 1.0)
    L, D = 1000.0, 800.0
    openings = {(0, "W"): [(320.0, 480.0, "door")], (0, "E"): [(320.0, 480.0, "door")],
                (0, "S"): [(150.0, 310.0, "door"), (620.0, 860.0, "window")], (0, "N"): [(690.0, 850.0, "door"), (140.0, 380.0, "window")]}
    style = {"wall": "Plaster_Olive", "inner": "Wall_Interior", "number": 0, "lamp_color": WARM, "sign": "Produkty", "sign_side": "W", "shutter_paint": SHUTTER_PAINTS[1], "leaf_paint": SHUTTER_PAINTS[1],
             "awnings": ("S", "N"), "roof_kit": [("SM_R4_RoofUnit", 500.0, 400.0, 0.0)], "vents": [(800.0, 200.0)]}
    floors = r4.concrete_building(name, f, L, D, 1, openings, style, partitions=[(500.0, 30.0, 500.0, 770.0, [(320.0, 480.0)])],
                                  interior=[("WH:ShelvingUnit", 70.0, 640.0, 90.0, 0), ("WH:ShelvingUnit", 930.0, 160.0, 90.0, 0), ("WH:PlasticCrate_A", 450.0, 700.0, 0.0, 0),
                                            ("MS:KhakiBox", 930.0, 690.0, 0.0, 0), ("MS:TrashCan", 450.0, 120.0, 0.0, 0)],
                                  furnish=[("SM_R4_SteelDesk", 250.0, 380.0, "W", 0, 0.0), ("SM_Town_Fridge", 900.0, 600.0, "E", 0, 0.0)], floor_decals=FLOOR_MARKS)
    weather(name, f, L, D, floors[0], 1, openings, style)
    for k, (u, v) in enumerate(((250.0, 220.0), (750.0, 560.0))):
        x, y = f.p(u, v)
        r4.roam_point("%s_%d" % (name, k), x, y, floors[0])
        r4.cover_point("%s_%d" % (name, k), x, y, floors[0])
    return floors


def build_blocks():
    folder("VN_30_LaneC_Blocks")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        panel_block("C_Block_" + side, sy)
    folder("VN_30_LaneC_Blocks/Center")
    grocery("C_Grocery")
    folder("VN_30_LaneC_Blocks/Courtyard")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # playground fenced on two sides, cars parked along the east fence, dumpsters, a transformer hut
        px = 3200.0 if sy > 0 else 2750.0
        glaze(r4.spawn_pivot("C_Playground_%s" % side, "SM_Town_Playground", px, -1500.0 * sy, 0.0, 0.0), "SM_Town_Playground")
        checks["covers"].append({"name": "C_Playground_%s" % side, "kind": "playground", "x": px - 180.0, "y": -1500.0 * sy, "yaw": 0.0, "reach": 120.0})
        for k in range(3):
            r4.spawn_pivot("C_Fence_%s_%d" % (side, k), "SM_Town_LowFence", px - 200.0 + k * 210.0, -1500.0 * sy - 160.0 * sy, 0.0, 0.0)
        car("C_Car_%s_0" % side, 3950.0, -1800.0 * sy, 0.0 + 4.0 * sy)
        car("C_Car_%s_1" % side, 3950.0, -800.0 * sy, 180.0, wreck=(sy < 0))
        town_cover("C_Dumpster_%s" % side, "SM_Town_Dumpster", 2050.0, -1700.0 * sy, 0.0, reach=140.0)
        r4.covers(side, sy, [("C_C1", "jersey2", 3100.0, -950.0, 0)])
        cube("C_Transformer_%s" % side, 3500.0, -1650.0 * sy, 0.0, 300.0, 240.0, 260.0, 0.0, "Wall_Gray")
        cube("C_Transformer_%s_Roof" % side, 3500.0, -1650.0 * sy, 260.0, 340.0, 280.0, 14.0, 0.0, "Wall_Dark")
        r4.cover_point("C_Transformer_%s_A" % side, 3500.0, -1650.0 * sy + 250.0 * sy)
        r4.cover_point("C_Transformer_%s_B" % side, 3800.0, -1650.0 * sy)
        checks["covers"].append({"name": "C_Transformer_%s" % side, "kind": "hut", "x": 3500.0, "y": -1650.0 * sy, "yaw": 0.0, "reach": 230.0})
        for k, (x, y, yaw) in enumerate(((2600.0, -1250.0, 0.0), (3700.0, -1150.0, 90.0))):
            r4.spawn_pivot("C_Bench_%s_%d" % (side, k), "SM_Town_Bench", x, y * sy, 0.0, yaw * sy)
        for k, (x, y) in enumerate(((1750.0, -1100.0), (3900.0, -300.0))):
            town_tree("C_Tree_%s_%d" % (side, k), "SM_Town_BareTree_A" if k else "SM_Town_BareTree_B", x, y * sy, 30.0 * k)
        for k, (x, y, size) in enumerate(((1750.0, -2150.0, "C"), (2800.0, -2150.0, "B"), (4000.0, -2200.0, "B"), (2500.0, -600.0, "A"))):
            snow("C_Snow_%s_%d" % (side, k), x, y * sy, 0.0, size)
        for k, (x, y) in enumerate(((2400.0, -2100.0), (3900.0, -1300.0))):
            r4.lamp_post("C_Lamp_%s_%d" % (side, k), x, y * sy, 90.0 * sy, 80.0, WARM, 1700.0)


# =====================================================================================================================
# Sounds
# =====================================================================================================================

def build_sounds():
    folder("VN_05_Sounds")
    for label, cue_name, location, volume in (("Amb_Outdoor_A", "SCUE_Amb_OutdoorA", (-2700, 0, 300), 0.45), ("Amb_Outdoor_B", "SCUE_Amb_OutdoorC", (0, 0, 400), 0.45),
                                              ("Amb_Outdoor_C", "SCUE_Amb_OutdoorA", (3000, 0, 300), 0.4),
                                              ("Emitter_Transformer_S", "SCUE_Amb_ElectricHum", (3500, -1650, 120), 0.4),
                                              ("Emitter_Transformer_N", "SCUE_Amb_ElectricHum", (3500, 1650, 120), 0.4)):
        r4.ambient_sound(label, cue_name, location, volume)
    r4.ambient_sound("Bed_Grocery", "SCUE_Amb_Office", (2450, 0, 170), 0.3, (480, 380, 170), 150)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        r4.ambient_sound("Bed_Block_" + side, "SCUE_Amb_Office", (2825, -2750 * sy, 500), 0.3, (1150, 480, 500), 150)
        r4.ambient_sound("Bed_ShopW_" + side, "SCUE_Amb_Office", (-1075, -2450 * sy, 340), 0.28, (370, 740, 340), 150)
        r4.ambient_sound("Bed_ShopE_" + side, "SCUE_Amb_Office", (1075, -2450 * sy, 340), 0.28, (370, 740, 340), 150)
        r4.ambient_sound("Emitter_BaseGenerator_" + side, "SCUE_Amb_Generator", (-1200 if sy > 0 else 900, -4260 * sy, 90), 0.45)


# =====================================================================================================================
# Gameplay: roam points, lanes, flags, navigation, cameras, views
# =====================================================================================================================

def build_gameplay():
    folder("VN_50_Gameplay")
    half = [("A_West", (-3300, -2400)), ("A_Cross", (-2400, -1980)), ("A_East", (-1630, -1500)), ("A_Yard", (-3000, -700)),
            ("B_Street", (0, -2400)), ("B_SquareS", (0, -1100)), ("C_Alley", (1650, -2600)), ("C_Court", (2700, -1200)), ("C_East", (3700, -1300)),
            ("Exit_A", (-3300, -3150)), ("Exit_C", (2000, -3150))]
    center = [("A_Mid", (-2700, 0)), ("B_Mid", (0, 600)), ("B_MidE", (850, 0)), ("C_Mid", (3500, 0))]
    for name, (x, y) in [(n + "_S", (x, y)) for n, (x, y) in half] + [(n + "_N", (x, -y)) for n, (x, y) in half] + center:
        r4.roam_point(name, x, y)
    # the limits between the three lanes, read by the bots (AShooterAIController::GetLaneOf)
    for name, x in (("A_B", LANE_AB), ("B_C", LANE_BC)):
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, 0.0, 60.0), unreal.Rotator())
        finish(point, "BotLaneBoundary_" + name, ("BotLaneBoundary",))
    # the flags of the Domination mode: one in the middle of each lane, at equal distance from the two bases
    for name, (x, y) in (("A", (-2750.0, 300.0)), ("B", (850.0, 0.0)), ("C", (3550.0, 0.0))):
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, 60.0), unreal.Rotator())
        finish(point, "DominationFlag_" + name, ("DominationFlag",))
        checks["points"].append({"name": "DominationFlag_" + name, "p": [x, y, 0.0]})
    nav = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector((X0 + X1) * 0.5, 0, 900), unreal.Rotator())
    origin, extent = nav.get_actor_bounds(False)
    if extent.x > 1.0:
        nav.set_actor_scale3d(unreal.Vector((X1 - X0) * 0.5 / extent.x, (Y1 - Y0) * 0.5 / extent.y, 1800.0 / extent.z))
    finish(nav, "NavMeshBounds_Varnovo")
    folder("VN_60_ReviewCameras")
    cams = [("01_Overview_SW", (-7600, -6800, 4300), (-600, 0, 200)), ("02_Overview_NE", (6600, 6200, 3900), (0, 0, 200)),
            ("03_Garages", (-3300, -3100, 170), (-3300, -500, 200)), ("04_GarageCross", (-3400, -1980, 170), (-1500, -1980, 150)),
            ("05_Street", (0, -3200, 170), (0, 0, 250)), ("06_Square", (-1200, -1200, 180), (500, 500, 250)),
            ("07_Courtyard", (1700, -2000, 170), (3600, 500, 250)), ("08_Block", (2600, -1500, 180), (2600, -2600, 500)),
            ("09_Grocery", (3400, -900, 170), (2450, 0, 200)), ("10_Base", (-1150, -4200, 165), (2000, -3950, 200)),
            ("11_Monument", (500, -800, 170), (0, 0, 450)), ("12_GarageYard", (-3300, -900, 170), (-2400, 400, 150))]
    inside = [("13_In_Block", "C_Block_S", 1, (2050, -2850), (2600, -2200), 165, 130), ("14_In_BlockTop", "C_Block_S", 2, (2540, -2850), (1900, -2550), 165, 130),
              ("15_In_Shop", "B_ShopW_S", 0, (-850, -3050), (-1100, -2100), 165, 130), ("16_In_ShopUp", "B_ShopE_S", 1, (900, -3050), (900, -1500), 165, 120)]
    for name, building, storey, loc, target, eye, look in inside:
        z = r4.FLOORS[building][storey]
        cams.append((name, (loc[0], loc[1], z + eye), (target[0], target[1], z + look)))
    for name, loc, target in cams:
        l, t = unreal.Vector(*loc), unreal.Vector(*target)
        cam = eas.spawn_actor_from_class(unreal.CameraActor, l, unreal.MathLibrary.find_look_at_rotation(l, t))
        cam.camera_component.set_editor_property("field_of_view", 80.0)
        cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
        finish(cam, "ReviewCam_" + name, ("SF_ReviewCamera", name))
    # first person views for the in-game captures: feet position, floor (None: the ground), yaw, pitch
    block = r4.FLOORS["C_Block_S"]
    shop = r4.FLOORS["B_ShopW_S"]
    views = [("p1_garages", (-3300, -3000), None, 90.0, 0.0), ("p2_street", (0, -3000), None, 90.0, 2.0),
             ("p3_square", (-1100, -1100), None, 45.0, 0.0), ("p4_block_window", (2470, -2180), block[1], 90.0, -6.0),
             ("p5_courtyard", (1700, -1900), None, 60.0, 0.0), ("p6_garage_yard", (-3300, -900), None, 60.0, 0.0),
             ("p7_flat_room", (2100, -2750), block[0], 30.0, 0.0), ("p8_shop", (-850, -3050), shop[0], 80.0, 0.0)]
    for name, (x, y), z, yaw, pitch in views:
        checks["views"].append({"name": name, "p": [x, y, 0.0 if z is None else z], "yaw": yaw, "pitch": pitch})


# =====================================================================================================================
# Run
# =====================================================================================================================

def main():
    register()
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
        ws.set_editor_property("kill_z", -1500.0)
    except Exception:
        pass
    r4.build_environment_r4()
    # the sun is behind the clouds: its disc is not drawn in the sky
    for actor in eas.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight) and unreal.Name(GEN_TAG) in actor.tags:
            r4._set(actor.get_component_by_class(unreal.DirectionalLightComponent), "atmosphere_sun_disk_color_scale", lc(0.0, 0.0, 0.0), "sun")
    for step in (build_ground, build_perimeter, build_bases, build_garages, build_street, build_blocks, build_sounds, build_gameplay):
        try:
            step()
        except Exception:
            log("EXCEPTION in %s\n%s" % (step.__name__, traceback.format_exc()))
    log("Generated: %s %s" % (stats, counts))
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        log("ERROR: could not save %s" % MAP_PATH)
        return None
    log("Saved %s" % MAP_PATH)
    return world


QUIT_EDITOR = os.environ.get("SF_QUIT_EDITOR", "0") == "1"
runner = {"tick": 0, "phase": "wait", "wait": 0, "handle": None, "busy": False, "world": None}


def finish_run():
    log("Done")
    if runner["handle"] is not None:
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        runner["handle"] = None
    if QUIT_EDITOR:
        unreal.SystemLibrary.quit_editor()


def step():
    try:
        runner["tick"] += 1
        if runner["phase"] == "wait":
            if runner["tick"] >= 60:
                runner["phase"] = "build"
        elif runner["phase"] == "build":
            runner["world"] = main()
            runner["phase"] = "done" if runner["world"] is None else "settle"
            runner["wait"] = 0
        elif runner["phase"] == "settle":
            # the collisions of what was just spawned answer the traces after a couple of hundred ticks
            runner["wait"] += 1
            if runner["wait"] >= 220:
                unreal.SystemLibrary.execute_console_command(runner["world"], "RebuildNavigation")
                runner["phase"] = "nav"
                runner["wait"] = 0
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            if (runner["wait"] >= 120 and not unreal.NavigationSystemV1.is_navigation_being_built(runner["world"])) or runner["wait"] > 6000:
                ok = r4.run_checks(runner["world"])
                log("CHECKS summary: %s" % ("all good" if ok else "SOME CHECKS FAILED"))
                unreal.EditorLoadingAndSavingUtils.save_map(runner["world"], MAP_PATH)
                log("Saved %s with its navigation data" % MAP_PATH)
                runner["phase"] = "done"
        if runner["phase"] == "done":
            runner["phase"] = "finished"
            finish_run()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
        runner["phase"] = "failed"
        finish_run()


def on_tick(delta_time):
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        step()
    finally:
        runner["busy"] = False


log("Varnovo report file: " + REPORT)
runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
