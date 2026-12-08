# Strike Force - Dockside map builder (Lot 22)
#
# Builds /Game/Maps/L_Dockside.umap: a container terminal held by a military detachment, at night under the rain. Second
# map of the game, built with the helpers of build_quarry_outpost_r4.py (imported as a library: buildings with real floors
# and openings, covers with their bot points, kit pieces) on a flat quay. Every generated actor is tagged SF_Dockside:
# running the script again rebuilds them. No other map is opened by this script.
#
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities
#                    -ExecCmds="py <path>/build_dockside.py" -unattended -nosplash
# Environment variables: SF_BUILD_REPORT (report file), SF_CHECKS_JSON (checks read by Tools/Tests/lot19_probe.py),
# SF_QUIT_EDITOR=1.
# Assets: Tools/AssetSetup/setup_lot22_dock.py (wet ground, water, rain, crane, mast, bollard), the R4 kit and the scans.
#
# Layout (attack axis Y: team 0 spawns south, team 1 north; mirrored on Y = 0, the dressing differs between the halves):
#   X -42..-15.5 m  LANE A, THE QUAY, long range. The water and a moored cargo ship to the west, two gantry cranes whose
#                   legs stand in the lane, containers set down across it, a truck in the middle.
#   X -15.5..13.5 m LANE B, THE CONTAINER YARD, close range. Three rows of container blocks per half, staggered: alleys
#                   2.9 m and 4.1 m wide, no straight line from a base to the other. An open street crosses the middle
#                   of the map under a lighting mast.
#   X 13.5..42 m    LANE C, THE TERMINAL, mid range around buildings. Per half an OFFICE of two storeys (windows to the
#                   middle) and a WORKSHOP with a bay; the GATEHOUSE in the middle (one storey, four doors).
#   Y +-33.5 m      BASE LINE of each team: a wall with six exits, each behind a baffle: no line of sight into the spawns.
# Light: a dim cold moon, sodium lamps on posts, white floodlights on the masts and under the cranes, the lamps of the
# rooms. AShooterWeather draws the rain around the player, plays it, and throws lightning now and then.

import json
import math
import os
import random
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get("SF_BUILD_REPORT", os.path.join(HERE, "build_dockside_report.txt"))
os.environ["SF_BUILD_REPORT"] = REPORT
os.environ.setdefault("SF_CHECKS_JSON", os.path.splitext(REPORT)[0] + "_checks.json")
os.environ["SF_R4_LIBRARY"] = "1"
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_quarry_outpost_r4 as r4  # noqa: E402

r1 = r4.r1
MAP_PATH = "/Game/Maps/L_Dockside"
GEN_TAG = "SF_Dockside"
r4.MAP_PATH = MAP_PATH
r4.GEN_TAG = GEN_TAG
r1.GEN_TAG = GEN_TAG
r4.FOLDER_ROOT = "Dockside/"

X0, X1, Y0, Y1 = -4200.0, 4200.0, -4300.0, 4300.0
BASE_LINE = 3350.0
LANE_AB, LANE_BC = -1550.0, 1350.0
DOCK = "/Game/Environment/Dock/"


def flat(x, y):
    """The quay is flat: its top is the zero of the map"""
    return 0.0


r1.ground = flat
r4.ground = flat
eas, eal, log, finish, lc = r4.eas, r4.eal, r4.log, r4.finish, r4.lc
place, cube, folder, rot = r4.place, r4.cube, r4.folder, r4.rot
checks, counts, stats = r4.checks, r4.counts, r4.stats
Frame = r4.Frame

# exits of the base line (X of their middle, 4 m wide): two per lane
EXITS = [-3300.0, -1900.0, -600.0, 300.0, 1500.0, 3600.0]
# Lot 24, cycle 16: 3.1 to 3.3 m behind the baffles of the base instead of 1.8 to 2.6 m (half the lives of the review
# matches began on a T-wall), clear of the containers, the pallets, the generator and the floodlights of the two yards
SPAWN_POINTS = [(-3700, -4100), (-2700, -4110), (-2100, -4090), (-1100, -4110), (-150, -4090), (800, -4110), (2380, -4090), (3050, -4110)]
r4.SPAWN_POINTS = SPAWN_POINTS
r4.CHECK_STARTS = {0: (-150.0, -3970.0), 1: (-150.0, 3970.0)}
r4.CHECK_ROUTES = [("T0 -> T1 spawn", 0, 1), ("T0 -> quay middle", 0, (-2150, 100, 90)), ("T0 -> yard street", 0, (0, 0, 90)),
                   ("T0 -> gatehouse", 0, (2200, -150, 110)), ("T0 -> terminal north", 0, (3800, 2300, 90)), ("T1 -> crane south", 1, (-3200, -1050, 90)),
                   ("T1 -> workshop south", 1, (3000, -1400, 110)), ("T0 -> yard alley north", 0, (-600, 2050, 90))]
r4.CHECK_PASSAGES = [("alley between rows 1 and 2", (-1400, -2050), (1200, -2050)), ("alley between rows 2 and 3", (-1400, -1150), (1200, -1150)),
                     ("quay along the water", (-3950, -2900), (-3950, -300)), ("terminal west alley", (1500, -3050), (1500, -2200)),
                     ("terminal east strip", (4080, -2900), (4080, -500)), ("office - workshop alley", (2300, -2000), (3900, -1950))]
r4.CHECK_QUARRY_FACE = False
r4.EXPORT_LAYOUT = False

# the look of the night: a cold moon, a haze that carries the light of the lamps, a film that keeps the blacks
LOOK = dict(r4.LOOK)
LOOK.update({
    "sun_pitch": -34.0, "sun_yaw": 20.0, "sun_intensity": 0.2, "sun_color": (0.60, 0.72, 1.0), "sun_source_angle": 1.2, "rayleigh": 0.02,
    "sun_volumetric": 0.5, "sun_shaft_bloom": 0.0, "sun_contact_shadow": 0.04, "sun_indirect": 1.0,
    "sky_intensity": 12.0, "sky_volumetric": 0.6,
    "fog_z": -100.0, "fog_density": 0.03, "fog_falloff": 0.12, "fog_start": 150.0, "fog_max_opacity": 0.9,
    "fog_color": (0.010, 0.014, 0.022), "fog_sun_color": (0.02, 0.03, 0.05), "fog_sun_exponent": 8.0, "fog_sun_start": 1500.0,
    "vfog": True, "vfog_distribution": 0.55, "vfog_albedo": (205, 214, 228), "vfog_extinction": 1.5, "vfog_distance": 6500.0, "vfog_near": 200.0,
    # Lot 24, cycle 20: local shadow contrast 0.45 (0.8 before). The flanks of the containers in the shade of the yard
    # were near black on half the picture in the films (15.6 % of the band between the HUD bars under 14 of 255 over a
    # whole match). At five places of the yard and the quay under four headings (C20_dock_a to d), 30.4 % of the band
    # is near black with 0.8, 12.9 % with 0.6, 4.4 % with 0.45, the median luma 38, 49 and 60; the lit places move by a
    # few levels only and the night stays dark blue. 0.6 with a sky light of 18 instead of 12 gave 10.7 %
    "exposure_bias": 1.5, "local_highlight": 0.8, "local_shadow": 0.45, "local_detail": 1.0,
    "film_slope": 0.9, "film_toe": 0.55, "film_shoulder": 0.26, "film_black_clip": 0.0, "film_white_clip": 0.04,
    "white_temp": 6900.0, "white_tint": 0.0,
    "saturation": (0.9, 0.9, 0.9, 1.0), "contrast": (1.08, 1.08, 1.08, 1.0),
    "gain_shadows": (0.9, 0.98, 1.12, 1.0), "saturation_shadows": (0.9, 0.9, 0.9, 1.0), "gain_highlights": (1.02, 1.0, 0.97, 1.0),
    "gain_midtones": (0.98, 1.0, 1.02, 1.0),
    "bloom": 0.6, "vignette": 0.4, "grain": 0.2, "grain_shadows": 0.8, "grain_highlights": 0.2, "fringe": 0.16, "lens_flare": 0.0,
    "sky_dome": False, "clouds": False,
    # Lot 23: a layer of clouds lit by the moon, which lights nothing (R4 builder, build_cloud_layer), and the glow of
    # the town inland over the horizon, in the same material (the overviews see only the lowest 3 degrees of the sky)
    "cloud_layer": True, "cloud_intensity": 0.03, "city_glow": 0.02, "city_glow_yaw": 10.0, "city_glow_width": 0.05,
})
# Lot 23: a sky that is not one flat color. Four tries failed during the lot: a dome of the panorama of R4, dark, under
# 0.03 did not show through the fog at all (captures equal to the pixel with and without it); brighter, the sky light
# captured it and lit the port like an overcast day; kept out of that capture behind a second dome only the capture
# sees, the whole scene still came out a third brighter and the rain lost its contrast against the clouds (motion probe:
# the fall of the drops was no longer found); the moon scattered by the fog toward it lit almost nothing. What stayed,
# in the loop of improvement: a sphere of clouds in an additive unlit material that is not a sky material, no fog on it,
# out of every capture (M_SF_CloudLayer, T_SF_Clouds_Night made from the panorama by make_lot23_cloud_texture.py). The
# lower two thirds of the views move by less than 2 levels of 255, the sky overhead by 3 to 10, the motion probe stays
# at 54 of 54. The overviews, which look down by 22 degrees, see only 3 degrees of sky, the brightest of the fog, where
# such faint clouds do not show
if os.environ.get("SF_DOCK_LOOK"):
    # key=value pairs separated by commas, to try a look without editing this file (numbers only)
    for pair in os.environ["SF_DOCK_LOOK"].split(","):
        k, v = pair.split("=")
        LOOK[k.strip()] = float(v)
r4.LOOK = LOOK

SODIUM = (1.0, 0.60, 0.28)
WHITE = (0.82, 0.90, 1.0)


def register():
    r4.register_meshes()
    for name in ("SM_Dock_RainShell", "SM_Dock_Bollard", "SM_Dock_LightMast", "SM_Dock_Crane"):
        r1._meshes[name] = r4.asset(DOCK + "Meshes/" + name)


def no_collision(actor):
    if actor:
        comp = actor.static_mesh_component
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("can_ever_affect_navigation", False)
    return actor


# =====================================================================================================================
# Ground, water, limits
# =====================================================================================================================

def build_ground():
    folder("DK_01_Ground")
    # the quay: one slab, its west face is the quay wall over the water
    cube("Quay_Slab", (X0 + X1 + 1500.0) * 0.5, 0.0, -600.0, X1 + 1500.0 - X0, 11000.0, 600.0, 0.0, "Asphalt_Wet")
    # concrete of the wharf along the water and of the aprons of the buildings: 6 mm over the asphalt, nothing to walk into
    aprons = [("Apron_Wharf", (X0 + (-2300.0)) * 0.5, 0.0, -2300.0 - X0, 8600.0)]
    for side, sy in (("S", 1.0), ("N", -1.0)):
        aprons.append(("Apron_Office_" + side, 2450.0, -2550.0 * sy, 1900.0, 1200.0))
        aprons.append(("Apron_Workshop_" + side, 3375.0, -1175.0 * sy, 1450.0, 1350.0))
    aprons.append(("Apron_Gatehouse", 2450.0, 0.0, 1500.0, 1300.0))
    for label, cx, cy, sx, sy_ in aprons:
        cube(label, cx, cy, 0.0, sx, sy_, 0.6, 0.0, "Concrete_Wet", collide=False, shadow=False)
    # kerb of the quay, its yellow line, the rails of the cranes
    cube("Quay_Kerb", X0 + 30.0, 0.0, 0.0, 60.0, 8600.0, 28.0, 0.0, "Concrete_Precast")
    cube("Quay_Line", X0 + 110.0, 0.0, 0.5, 22.0, 8600.0, 0.5, 0.0, "Paint_Yellow", collide=False, shadow=False)
    for k, x in enumerate((-3900.0, -2500.0)):
        cube("Quay_Rail_%d" % k, x, 0.0, 0.4, 12.0, 8600.0, 2.2, 0.0, "Steel_Rusted", collide=False, shadow=False)
    for k in range(-5, 6):
        r4.spawn_pivot("Quay_Bollard_%02d" % (k + 5), "SM_Dock_Bollard", X0 + 190.0, k * 800.0 + 400.0 * (1 if k < 0 else -1 if k > 0 else 0), 0.0, 90.0)
    # nobody goes into the water: a chain-link fence along the kerb, which the player meets before the blocker behind it
    # (a limit of the map is something that is seen). The water and the ship stay in view through the mesh
    for k in range(29):
        r4.spawn_pivot("Quay_Fence_%02d" % k, "SM_R4_FencePanel", X0 + 78.0, -4200.0 + k * 300.0, 0.0, 90.0)
    folder("DK_01_Ground/Water")
    water = eas.spawn_actor_from_object(r4.asset("/Engine/BasicShapes/Plane"), unreal.Vector(X0 - 14900.0, 0.0, -190.0), unreal.Rotator())
    water.set_actor_scale3d(unreal.Vector(300.0, 400.0, 1.0))
    material = r4.asset(DOCK + "Materials/M_Dock_Water")
    if material:
        water.static_mesh_component.set_material(0, material)
    no_collision(water)
    water.static_mesh_component.set_cast_shadow(False)
    finish(water, "Harbor_Water")
    stats["meshes"] += 1
    # far side of the harbor: a dark shore so that the water has an end
    cube("Harbor_FarShore", X0 - 22000.0, 0.0, -400.0, 2000.0, 40000.0, 900.0, 0.0, "Wall_Dark", collide=False, shadow=False)


def build_perimeter():
    folder("DK_02_Perimeter")
    r4.twall_run("Limit_S", X0, Y0, X1 + 60, Y0)
    r4.twall_run("Limit_N", X0, Y1, X1 + 60, Y1)
    r4.twall_run("Limit_E", X1, Y0, X1, Y1)
    folder("DK_02_Perimeter/Limits")
    for label, xa, ya, xb, yb in (("Limit_South", X0 - 200, Y0, X1 + 200, Y0), ("Limit_North", X0 - 200, Y1, X1 + 200, Y1), ("Limit_East", X1, Y0 - 200, X1, Y1 + 200)):
        r4.limit_collider(label, min(xa, xb) - 10, min(ya, yb) - 10, max(xa, xb) + 10, max(ya, yb) + 10, 352.0, 2600.0)
    # nobody goes into the water: a blocker over the kerb, from the ground
    r4.tag(r1.collider("Limit_West", X0 - 40.0, X0 + 20.0, Y0 - 200.0, Y1 + 200.0, 0.0, 2600.0), "SF_InvisibleLimit")
    checks["limits"] = [
        {"name": "west_quay_edge", "start": [-3900, 900], "dir": [-1.0, 0.0], "shot": True},
        {"name": "south_wall", "start": [-2600, -4100], "dir": [0.0, -1.0], "shot": True},
        {"name": "north_wall", "start": [1000, 4100], "dir": [0.0, 1.0], "shot": False},
        {"name": "east_wall", "start": [4050, 600], "dir": [1.0, 0.0], "shot": True},
    ]
    folder("DK_02_Perimeter/Backdrop")
    # what stands beyond the walls: stacks of the rest of the terminal, two more cranes along the quay
    rng = random.Random(22)
    k = 0
    for side, sy in (("S", 1.0), ("N", -1.0)):
        for x in range(-2600, 4300, 680):
            for row in range(2):
                height = rng.choice((1, 2, 2, 3))
                for tier in range(height):
                    a = r4.container("Backdrop_Stack_%03d" % k, float(x), -(Y1 + 420.0 + row * 300.0) * sy, 0.0, rng.choice(r4.CONTAINER_COLORS), tier=tier)
                    no_collision(a)
                    k += 1
        r4.spawn_pivot("Backdrop_Crane_" + side, "SM_Dock_Crane", -3200.0, -6400.0 * sy, 0.0, 0.0, collide=False)
    for j in range(13):
        y = -3900.0 + j * 650.0
        for row in range(2):
            for tier in range(rng.choice((1, 2, 3))):
                a = r4.container("Backdrop_East_%03d" % k, X1 + 420.0 + row * 640.0, y, 90.0, rng.choice(r4.CONTAINER_COLORS), tier=tier)
                no_collision(a)
                k += 1


def build_ship():
    """The cargo ship moored along the quay: what closes the view to the west. Boxes: hull, deck, house, funnel, and the
    containers of its deck. Nothing of it can be reached"""
    folder("DK_03_Ship")
    cx, y0, y1 = -6850.0, -9200.0, 5600.0
    cy, length = (y0 + y1) * 0.5, y1 - y0
    deck = 1250.0
    cube("Ship_Hull", cx, cy, -420.0, 3000.0, length, deck + 420.0 - 60.0, 0.0, "Hull_Dark", collide=False)
    cube("Ship_Boot", cx, cy, -420.0, 3012.0, length + 12.0, 420.0 + 30.0, 0.0, "Hull_Red", collide=False, shadow=False)
    cube("Ship_Deck", cx, cy, deck - 60.0, 3040.0, length + 40.0, 60.0, 0.0, "Metal_Frame", collide=False)
    cube("Ship_Bulwark_E", cx + 1500.0, cy, deck, 14.0, length, 110.0, 0.0, "Hull_Dark", collide=False, shadow=False)
    # what breaks the flat side seen from the quay: a pale band under the deck, the rubbing strake, a row of scuppers
    cube("Ship_Band", cx + 1502.0, cy, deck - 260.0, 6.0, length, 120.0, 0.0, "Metal_White", collide=False, shadow=False)
    cube("Ship_Strake", cx + 1508.0, cy, deck - 480.0, 18.0, length, 26.0, 0.0, "Steel_Rusted", collide=False, shadow=False)
    for k in range(int(length // 900.0)):
        cube("Ship_Scupper_%02d" % k, cx + 1503.0, y0 + 450.0 + k * 900.0, deck - 130.0, 8.0, 46.0, 22.0, 0.0, "Wall_Dark", collide=False, shadow=False)
    # bow: three steps narrowing to the north
    for k, (w, l) in enumerate(((2300.0, 900.0), (1500.0, 800.0), (700.0, 600.0))):
        yb = y1 + sum(v[1] for v in ((2300.0, 900.0), (1500.0, 800.0), (700.0, 600.0))[:k]) + l * 0.5
        cube("Ship_Bow_%d" % k, cx, yb, -420.0, w, l, deck + 420.0, 0.0, "Hull_Dark", collide=False)
    # the house at the stern, its bridge, the funnel
    cube("Ship_House", cx, y0 + 1300.0, deck, 2500.0, 1500.0, 2100.0, 0.0, "Metal_White", collide=False)
    cube("Ship_Bridge", cx, y0 + 1500.0, deck + 2100.0, 3100.0, 700.0, 330.0, 0.0, "Metal_White", collide=False)
    cube("Ship_BridgeGlass", cx, y0 + 1855.0, deck + 2180.0, 2900.0, 6.0, 170.0, 0.0, "Glass_Dirty", collide=False, shadow=False)
    cube("Ship_Funnel", cx, y0 + 600.0, deck + 2100.0, 700.0, 500.0, 900.0, 0.0, "Hull_Red", collide=False)
    cube("Ship_Mast", cx, y0 + 1500.0, deck + 2430.0, 30.0, 30.0, 900.0, 0.0, "Metal_Frame", collide=False, shadow=False)
    for row in range(6):
        cube("Ship_Windows_%d" % row, cx + 1253.0, y0 + 1300.0, deck + 230.0 + row * 300.0, 6.0, 1300.0, 90.0, 0.0, "Lamp_Glass", collide=False, shadow=False)
    # Lot 23: the deck lights of a ship at berth along its side toward the quay, a lamp every 21 m on the bulwark aimed
    # down along the hull: they show the seams, the marks and the rust that the dark hull hid at night from the quay. The
    # light comes from 4 m off the side, aimed 5 m under the deck: on a wall the light falls as d / r^3, and from 1.5 m
    # off it burned a white patch under the deck 35 times brighter than the hull 8 m lower (8 times from 4 m). No
    # shadows; the pools stay on the hull
    if LOOK.get("hull_lights", 1.0) > 0.0:
        side = cx + 1500.0
        span = (y1 - 600.0) - (y0 + 2300.0)
        for k in range(7):
            y = y0 + 2300.0 + span * k / 6.0
            cube("Ship_DeckLamp_%d" % k, side + 30.0, y, deck + 110.0, 40.0, 50.0, 26.0, 0.0, "Metal_Frame", collide=False, shadow=False)
            cube("Ship_DeckLamp_%d_Glass" % k, side + 52.0, y, deck + 112.0, 4.0, 40.0, 20.0, 0.0, "Lamp_Glass", collide=False, shadow=False)
            r4.lamp_light("spot", "Ship_DeckLight_%d" % k, side + 400.0, y, deck + 120.0, LOOK.get("hull_lights", 1.0) * 200.0, lc(1.0, 0.86, 0.66), 1900.0,
                          shadows=False, pitch=-51.0, yaw=180.0, cone=(30.0, 60.0), draw_distance=14000.0)
    # Lot 24: the lower hull stayed black between the pools of the deck lights. The sodium lamps of the quay, thrown back
    # by the water, light it from below: wide spots at the water, aimed up along the plates, between the deck lights, no
    # shadows. First try (60, 3 m off the side, 13 m, pitch 62): only the boot top and the lowest metre came out, the
    # plates between the pools stayed as dark. Now 4.5 m off the side, 20 m, steeper and wider
    if LOOK.get("hull_low_lights", 1.0) > 0.0:
        side = cx + 1500.0
        span = (y1 - 600.0) - (y0 + 2300.0)
        for k in range(6):
            y = y0 + 2300.0 + span * (k + 0.5) / 6.0
            r4.lamp_light("spot", "Ship_WaterGlow_%d" % k, side + 450.0, y, -150.0, LOOK.get("hull_low_lights", 1.0) * 150.0, lc(1.0, 0.62, 0.32), 2000.0,
                          shadows=False, pitch=70.0, yaw=180.0, cone=(50.0, 80.0), draw_distance=14000.0)
    # deck cargo: bays of containers across the beam, two to four high
    rng = random.Random(7)
    k = 0
    for bay in range(15):
        y = y0 + 2600.0 + bay * 640.0
        if y > y1 - 500.0:
            break
        height = rng.choice((2, 3, 3, 4))
        for col in range(4):
            x = cx - 990.0 + col * 660.0
            for tier in range(max(1, height - (1 if rng.random() < 0.3 else 0))):
                a = r4.container("Ship_Box_%03d" % k, x, y, 0.0, rng.choice(r4.CONTAINER_COLORS), z=deck + tier * 262.0)
                no_collision(a)
                k += 1
    # Lot 23: what makes a hull of a box seen from the quay. The plates of its side (seams along it, butts across it), the
    # draught marks at the bow, the middle and the stern, the anchor in its hawse pipe, the rail along the deck, the decks
    # and the lifeboat of the house, the bands of the funnel, the radar mast, and the ropes that hold it. Two deck cranes
    # of boxes were tried and taken out: two yellow blocks over the stacks in the overviews, the ship is gearless
    side = cx + 1500.0
    for k, z in enumerate((-60.0, 200.0, 460.0, 720.0)):
        cube("Ship_Seam_%d" % k, side + 3.0, cy, z, 4.0, length, 5.0, 0.0, "Wall_Dark", collide=False, shadow=False)
    for k in range(int(length // 1500.0)):
        cube("Ship_Butt_%02d" % k, side + 3.0, y0 + 750.0 + k * 1500.0, -380.0, 4.0, 5.0, 1120.0, 0.0, "Wall_Dark", collide=False, shadow=False)
    for j, y in enumerate((y0 + 300.0, cy, y1 - 300.0)):
        for m in range(6):
            cube("Ship_Draught_%d_%d" % (j, m), side + 4.0, y, -380.0 + m * 100.0, 4.0, 60.0 if m % 2 == 0 else 30.0, 12.0, 0.0, "Metal_White", collide=False, shadow=False)
    cube("Ship_Hawse", side + 6.0, y1 - 500.0, deck - 420.0, 10.0, 240.0, 170.0, 0.0, "Wall_Dark", collide=False, shadow=False)
    cube("Ship_Anchor", side + 18.0, y1 - 500.0, deck - 560.0, 14.0, 70.0, 200.0, 0.0, "Steel_Rusted", collide=False, shadow=False)
    cube("Ship_AnchorFlukes", side + 18.0, y1 - 500.0, deck - 600.0, 16.0, 180.0, 40.0, 0.0, "Steel_Rusted", collide=False, shadow=False)
    for k, z in enumerate((deck + 110.0, deck + 60.0)):
        cube("Ship_Rail_%d" % k, side - 10.0, (y0 + 2400.0 + y1) * 0.5, z, 6.0, y1 - y0 - 2400.0, 5.0, 0.0, "Metal_White", collide=False, shadow=False)
    for k in range(int((y1 - y0 - 2400.0) // 450.0) + 1):
        cube("Ship_Stanchion_%02d" % k, side - 10.0, y0 + 2400.0 + k * 450.0, deck, 5.0, 5.0, 115.0, 0.0, "Metal_White", collide=False, shadow=False)
    # rust run down from the scuppers under the deck, and patches of rust over the boot topping: on a dark hull at night
    # the seams alone did not read, these lighter marks do (decals projected on the side that faces the quay)
    hull_rng = random.Random(23)
    for k in range(int(length // 700.0)):
        y = y0 + 450.0 + k * 700.0 + hull_rng.uniform(-150.0, 150.0)
        r4.decal_at("Ship_RustRun_%02d" % k, r4.KIT + "Materials/Decals/MI_R4_Decal_RustStreaks", side + 10.0, y, deck - 330.0 - hull_rng.uniform(0.0, 120.0),
                    hull_rng.uniform(70.0, 110.0), hull_rng.uniform(200.0, 280.0), yaw=180.0, pitch=0.0, depth=40.0)
    for k in range(int(length // 1300.0)):
        y = y0 + 900.0 + k * 1300.0 + hull_rng.uniform(-250.0, 250.0)
        r4.decal_at("Ship_RustPatch_%02d" % k, r4.KIT + "Materials/Decals/MI_R4_Decal_RustPlate_%s" % "ABCD"[k % 4], side + 10.0, y, 150.0 + hull_rng.uniform(0.0, 160.0),
                    hull_rng.uniform(120.0, 200.0), hull_rng.uniform(60.0, 110.0), yaw=180.0, pitch=0.0, depth=40.0)
    for k in range(3):
        z = deck + 600.0 + k * 600.0
        cube("Ship_HouseDeck_%d" % k, cx + 1320.0, y0 + 1300.0, z - 20.0, 140.0, 1500.0, 20.0, 0.0, "Metal_White", collide=False, shadow=False)
        cube("Ship_HouseRail_%d" % k, cx + 1388.0, y0 + 1300.0, z + 90.0, 5.0, 1500.0, 5.0, 0.0, "Metal_White", collide=False, shadow=False)
    cube("Ship_Lifeboat", cx + 1420.0, y0 + 900.0, deck + 1220.0, 220.0, 750.0, 230.0, 0.0, "Hull_Red", collide=False)
    cube("Ship_Davit", cx + 1330.0, y0 + 900.0, deck + 1200.0, 30.0, 900.0, 40.0, 0.0, "Metal_Frame", collide=False, shadow=False)
    cube("Ship_FunnelBand", cx, y0 + 600.0, deck + 2700.0, 712.0, 512.0, 120.0, 0.0, "Metal_White", collide=False, shadow=False)
    cube("Ship_FunnelTop", cx, y0 + 600.0, deck + 2900.0, 712.0, 512.0, 100.0, 0.0, "Wall_Dark", collide=False, shadow=False)
    cube("Ship_RadarYard", cx, y0 + 1500.0, deck + 3050.0, 600.0, 25.0, 25.0, 0.0, "Metal_Frame", collide=False, shadow=False)
    cube("Ship_Radar", cx, y0 + 1500.0, deck + 3330.0, 260.0, 40.0, 30.0, 0.0, "Metal_White", collide=False, shadow=False)
    # the ropes: from the bollards of the quay up to the rail, bow and stern lines and two springs
    for j, (yq, ys) in enumerate(((-3600.0, -5200.0), (-1200.0, -2500.0), (1200.0, 2600.0), (3600.0, 5000.0))):
        rope = r4.cable_between("Ship_Rope_%d" % j, "SM_R4_CableSingle", (X0 + 190.0, yq, 50.0), (side - 10.0, ys, deck + 120.0))
        if rope:
            rope.set_actor_scale3d(unreal.Vector(rope.get_actor_scale3d().x, 3.0, 3.0))
    # lights of the ship: its house lit from below, a few deck lamps (no shadow, seen from the quay)
    r4.lamp_light("point", "Ship_Light_House", cx + 1500.0, y0 + 1300.0, deck + 900.0, 600.0, lc(1.0, 0.86, 0.66), 3000.0, draw_distance=30000.0)
    for j, y in enumerate((-4200.0, -1200.0, 1800.0, 4600.0)):
        r4.lamp_light("point", "Ship_Light_Deck_%d" % j, cx + 1560.0, y, deck + 260.0, 220.0, lc(*WHITE), 2200.0, draw_distance=30000.0)
    log("Ship: %d containers on deck" % k)


# =====================================================================================================================
# Bases
# =====================================================================================================================

def build_bases():
    for side, sy in (("S", 1.0), ("N", -1.0)):
        folder("DK_04_Base_" + side)
        yl = -BASE_LINE * sy
        r4.twall_run("Base_%s_Line" % side, X0 + 60.0, yl, X1 - 40.0, yl, gaps=[(ex - 200.0 - (X0 + 60.0), ex + 200.0 - (X0 + 60.0)) for ex in EXITS])
        for k, ex in enumerate(EXITS):
            yb = -(BASE_LINE + 430.0) * sy
            r4.twall_run("Base_%s_Baffle_%d" % (side, k), max(ex - 600.0, X0 + 150.0), yb, min(ex + 600.0, X1 - 60.0), yb)
            r4.sandbags("Base_%s_Guard_%d" % (side, k), "WallCorner", ex + 330.0, -(BASE_LINE + 200.0) * sy, 180.0 if sy > 0 else -90.0)
        # what a detachment keeps behind its line: loads under tarps, a generator, crates, two containers, floodlights
        for k, (x, y) in enumerate(((-3900, -4130), (-2400, -4150), (500, -4160), (2700, -4150))):
            place("Base_%s_Pallet_%d" % (side, k), "MS:TarpPallet", x, y * sy, 15.0 * k)
        r4.kit_on_ground("Base_%s_Generator" % side, "SM_R4_Generator", 1250.0, -4190.0 * sy, 0.0)
        for k, (cx, cy) in enumerate(((-1500, -4150), (3500, -4130))):
            place("Base_%s_CratePallet_%d" % (side, k), "WH:Pallet_Euro", cx, cy * sy, 20.0 * k)
            r4.crates("Base_%s_Crates_%d" % (side, k), cx, cy * sy, 20.0 * k, (2, 2, 1), z=14.0)
        r4.container("Base_%s_Store_0" % side, -3250.0, -4150.0 * sy, 0.0, "Olive")
        r4.container("Base_%s_Store_1" % side, 1900.0, -4160.0 * sy, 0.0, "Sand")
        for k, x in enumerate((-3000.0, -500.0, 2400.0)):
            r4.lamp_post("Base_%s_Flood_%d" % (side, k), x, -4230.0 * sy, 90.0 * sy, 260.0, SODIUM, 2400.0)
        for k, ex in enumerate(EXITS[1:5]):
            wx, wy = ex + 330.0, -(BASE_LINE - 15.5) * sy
            r4.sign_plate("Base_%s_Restricted_%d" % (side, k), "Restricted", wx, wy, 190.0, 90.0 * sy, 60.0, 60.0)
    folder("DK_04_Spawns")
    for team, sy, yaw in ((0, 1.0, 90.0), (1, -1.0, -90.0)):
        for index, (px, py) in enumerate(SPAWN_POINTS):
            start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px, py * sy, 100.0), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
            start.set_editor_property("player_start_tag", unreal.Name("Team%d" % team))
            finish(start, "PlayerStart_Team%d_%d" % (team, index))


# =====================================================================================================================
# Lane A: the quay
# =====================================================================================================================

def build_quay():
    folder("DK_10_LaneA_Quay")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # the gantry crane: its boom over the ship, its four legs in the lane
        r4.spawn_pivot("A_Crane_" + side, "SM_Dock_Crane", -3200.0, -1500.0 * sy, 0.0, 0.0)
        # white floodlights under its portal, 19 m over the lane: two wide pools (under the sill beams, 4 m up, they
        # burned the ground white)
        for k, (x, y) in enumerate(((-3200.0, -1250.0), (-3200.0, -1750.0))):
            r4.lamp_light("spot", "A_Crane_%s_Flood_%d" % (side, k), x, y * sy, 1950.0, 700.0, lc(*WHITE), 3300.0, shadows=(k == 0), pitch=-90.0, cone=(22.0, 46.0), draw_distance=30000.0)
        # red beacons of the crane
        r4.lamp_light("point", "A_Crane_%s_Beacon" % side, -3500.0, -1500.0 * sy, 3440.0, 14.0, lc(1.0, 0.06, 0.03), 900.0, draw_distance=30000.0)
    # the middle: a truck across the lane, a container set down by the water
    place("A_Truck", "SM_OldTruck_1", -2800.0, 0.0, 0.0)
    r4.container("A_MidBox", -3700.0, 0.0, 90.0, "Blue")
    r4.cover_point("A_MidBox_A", -3480.0, 150.0)
    r4.cover_point("A_MidBox_B", -3480.0, -150.0)
    folder("DK_10_LaneA_Quay/Covers")
    r4.mirrored(r4.covers, [
        ("A_C1", "container2", -3200.0, -2650.0, 0),    # first cover out of the base: a stack across the lane
        ("A_C2", "container", -3550.0, -600.0, 90),     # along the water, toward the middle
        ("A_C3", "jersey2", -2000.0, -1500.0, 90),      # the edge of the yard: a line of barriers along the lane
        ("A_C4", "jersey2", -3300.0, -1500.0, 0),       # under the crane, between its legs
        ("A_C5", "pallets", -2250.0, -550.0, 0),        # loads waiting near the truck
        ("A_C6", "drums", -3750.0, -2600.0, 90),        # by the water, base side
        ("A_C7", "sbcorner", -1900.0, -350.0, 0),       # corner post at the mouth of the yard street
    ])
    folder("DK_10_LaneA_Quay/Dressing")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        r4.kit_on_ground("A_Reel_%s" % side, "SM_R4_CableReel", -2350.0, -2300.0 * sy, 30.0 * sy)
        place("A_Stillage_%s" % side, "MS:Stillage", -4060.0, -2350.0 * sy, 90.0)
        place("A_Drum_%s" % side, "MS:PlasticDrum", -2520.0, -2180.0 * sy, 0.0)
        place("A_Plate_%s" % side, "MS:SteelPlate", -2900.0, -1000.0 * sy, 20.0, collide=False)
        place("A_Grate_%s" % side, "MS:Grate", -2200.0, -2700.0 * sy, 90.0, collide=False)
        place("A_Hose_%s" % side, "MS:Hose", -4000.0, -700.0 * sy, 0.0, collide=False)
        for k, (x, y, yaw) in enumerate(((-1700.0, -2600.0, 180.0), (-1700.0, -900.0, 180.0))):
            r4.lamp_post("A_Lamp_%s_%d" % (side, k), x, y * sy, yaw, 320.0, SODIUM, 2600.0)


# =====================================================================================================================
# Lane B: the container yard
# =====================================================================================================================

# blocks of the south half: (x of the middle, y of the middle, height of its west stack, of its east stack)
YARD_BLOCKS = [(-1050, -2500, 2, 1), (-150, -2500, 1, 2), (750, -2500, 2, 2),
               (-750, -1600, 1, 2), (150, -1600, 3, 2), (1050, -1600, 2, 1),
               (-1050, -700, 2, 3), (-150, -700, 2, 1), (750, -700, 1, 2)]


def build_yard():
    folder("DK_20_LaneB_Yard")
    colors = r4.CONTAINER_COLORS
    k = 0
    for side, sy in (("S", 1.0), ("N", -1.0)):
        for b, (bx, by, hw, he) in enumerate(YARD_BLOCKS):
            # the north half is not the copy of the south one: its stacks are swapped
            heights = (hw, he) if sy > 0 else (he, hw)
            for j, (dx, h) in enumerate(((-123.0, heights[0]), (123.0, heights[1]))):
                for tier in range(h):
                    r4.container("B_Block_%s_%d_%d_%d" % (side, b, j, tier), bx + dx, by * sy, 90.0, colors[(k * 3 + tier * 2 + j) % 5], tier=tier)
                    k += 1
            # bot points at the two ends of the block, in the alleys
            for end, off in (("S", -1.0), ("N", 1.0)):
                r4.cover_point("B_Block_%s_%d_%s" % (side, b, end), bx, by * sy + off * 420.0)
            checks["covers"].append({"name": "B_Block_%s_%d" % (side, b), "kind": "container2", "x": bx, "y": by * sy, "yaw": 0.0, "reach": 420.0})
            counts["covers"] += 1
        # a warm light over the crossings of the alleys (work lamps of the yard, hung from the stacks): the alleys are
        # never black
        for j, (x, y) in enumerate(((-600.0, -2050.0), (600.0, -2050.0), (-300.0, -1150.0), (900.0, -1150.0))):
            r4.lamp_light("point", "B_AlleyLamp_%s_%d" % (side, j), x, y * sy, 330.0, 26.0, lc(*SODIUM), 950.0, draw_distance=7000.0)
        r4.lamp_post("B_Apron_Lamp_%s" % side, -150.0, -3260.0 * sy, 90.0 * sy, 300.0, SODIUM, 2600.0)
    folder("DK_20_LaneB_Yard/Street")
    # the street across the middle: the lighting mast, two barriers staggered across the long line, a few loads
    r4.spawn_pivot("B_Mast", "SM_Dock_LightMast", -450.0, 0.0, 0.0, 0.0)
    r4.lamp_light("spot", "B_Mast_Light", -450.0, 0.0, 1540.0, 520.0, lc(*WHITE), 3800.0, shadows=True, pitch=-90.0, cone=(40.0, 76.0), draw_distance=30000.0)
    r4.lamp_light("point", "B_Mast_Glow", -450.0, 0.0, 1570.0, 90.0, lc(*WHITE), 1200.0, draw_distance=30000.0)
    r4.covers("M", 1.0, [
        ("B_M1", "jersey", -1300.0, 170.0, 90),
        ("B_M2", "jersey", 1050.0, -170.0, 90),
        ("B_M3", "pallets", 250.0, 230.0, 0),
        ("B_M4", "drums", 300.0, -230.0, 0),
    ])
    place("B_Manhole", "MS:Manhole", 450.0, 60.0, 0, collide=False)
    place("B_SteelCover", "MS:SteelCover", -800.0, -150.0, 30.0, collide=False)


# =====================================================================================================================
# Lane C: the terminal
# =====================================================================================================================

def build_terminal():
    folder("DK_30_LaneC_Terminal")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # OFFICE: two storeys, two rooms per floor, stair along the south wall, windows to the middle
        f = Frame(1700.0, -2950.0 * sy, 0.0, sy)
        L, D = 1500.0, 800.0
        openings = {(0, "W"): [(320.0, 480.0, "door")], (0, "E"): [(320.0, 480.0, "door")],
                    (0, "N"): [(220.0, 380.0, "door"), (720.0, 900.0, "window"), (1000.0, 1180.0, "window"), (1240.0, 1400.0, "door")],
                    (0, "S"): [(420.0, 580.0, "door"), (140.0, 300.0, "window")],
                    (1, "N"): [(150.0, 330.0, "window"), (700.0, 880.0, "window"), (1000.0, 1180.0, "window"), (1240.0, 1400.0, "window")],
                    (1, "S"): [(250.0, 410.0, "window")], (1, "E"): [(320.0, 480.0, "window")], (1, "W"): [(320.0, 480.0, "window")]}
        style = {"wall": "Wall_Gray", "inner": "Wall_Interior", "number": 1 if sy > 0 else 2, "lamp_color": (1.0, 0.88, 0.70), "sign": "PortOffice", "sign_side": "N",
                 "shutter_paint": "Metal_Frame",
                 "roof_kit": [("SM_R4_WaterTank", 1320.0, 620.0, 0.0), ("SM_R4_RoofUnit", 500.0, 300.0, 0.0), ("SM_R4_SatDish", 1400.0, 240.0, 200.0),
                              ("SM_R4_RoofShed_900", 520.0, 400.0, 0.0, (1.0, 1.3, 1.0)), ("SM_R4_SolarPanels", 1180.0, 330.0, 0.0)],
                 "vents": [(900.0, 200.0), (300.0, 600.0)]}
        floors = r4.concrete_building("C_Office_" + side, f, L, D, 2, openings, style, stair=(800.0, 115.0, 1.0, 0.0),
                                      partitions=[(640.0, 30.0, 640.0, 770.0, [(420.0, 580.0)])],
                                      interior=[("WH:Locker", 60.0, 120.0, 90.0, 0), ("WH:Locker", 60.0, 190.0, 90.0, 0), ("WH:Workbench", 470.0, 723.0, 0.0, 0),
                                                ("MS:KhakiBox", 60.0, 620.0, 0.0, 0),
                                                ("WH:StorageChest", 120.0, 76.0, 0.0, 1), ("MS:TrashCan", 1435.0, 660.0, 0.0, 1)],
                                      shots=(240.0, 790.0),
                                      furnish=[("SM_R4_CampBed", 300.0, 205.0, "N", 0, 0.0), ("SM_R4_CampBed", 300.0, 335.0, "N", 0, 0.0),
                                               ("SM_R4_Footlocker", 425.0, 205.0, "W", 0, 0.0), ("SM_R4_Footlocker", 425.0, 335.0, "W", 0, 0.0),
                                               ("SM_R4_FoldingTable", 1000.0, 270.0, "S", 0, 0.0), ("SM_R4_FoldingChair", 960.0, 345.0, "N", 0, 0.0),
                                               ("SM_R4_FoldingChair", 1040.0, 345.0, "N", 0, 0.0),
                                               ("SM_R4_CampBed", 525.0, 64.0, "N", 1, 0.0), ("SM_R4_CampBed", 64.0, 222.0, "E", 1, 0.0), ("SM_R4_CampBed", 64.0, 580.0, "E", 1, 0.0),
                                               ("SM_R4_Footlocker", 125.0, 165.0, "E", 1, 0.0), ("SM_R4_Footlocker", 125.0, 620.0, "E", 1, 0.0),
                                               ("SM_R4_FoldingTable", 950.0, 480.0, "S", 1, 0.0), ("SM_R4_RadioSet", 950.0, 480.0, "S", 1, 74.0),
                                               ("SM_R4_FoldingChair", 900.0, 555.0, "S", 1, 0.0), ("SM_R4_FoldingChair", 1000.0, 405.0, "N", 1, 0.0),
                                               ("SM_R4_SteelDesk", 1425.0, 575.0, "W", 0, 0.0), ("SM_R4_Monitors", 1432.0, 575.0, "W", 0, 77.0),
                                               ("SM_R4_FoldingChair", 1340.0, 575.0, "E", 0, 0.0), ("SM_R4_Shelving", 1400.0, 53.0, "N", 0, 0.0),
                                               ("SM_R4_SteelDesk", 1425.0, 560.0, "W", 1, 0.0), ("SM_R4_Monitors", 1432.0, 560.0, "W", 1, 77.0)],
                                      wall_items=[("SM_R4_Whiteboard", 650.0, 250.0, "E", 0), ("SM_R4_Extinguisher", 1470.0, 270.0, "W", 0), ("SM_R4_MapBoard", 650.0, 670.0, "E", 1)])
        for k, u in enumerate((240.0, 790.0, 1090.0, 1320.0)):
            x, y = f.p(u, 680.0)
            r4.cover_point("C_Office_%s_Up%d" % (side, k), x, y, floors[1])
        for k, (u, v) in enumerate(((330.0, 520.0), (1100.0, 420.0))):
            x, y = f.p(u, v)
            r4.roam_point("C_Office_%s_GF%d" % (side, k), x, y, floors[0])
        x, y = f.p(400.0, 600.0)
        r4.roam_point("C_Office_%s_UF" % side, x, y, floors[1])
        # Lot 24: a second high point in the east room of the upper floor (three high points on the whole map kept the
        # bots upstairs 1.2 % of a team match)
        x, y = f.p(1100.0, 420.0)
        r4.roam_point("C_Office_%s_East_UF" % side, x, y, floors[1])
        # WORKSHOP: one storey, cladding over a concrete plinth, a bay toward the middle, doors on three sides
        f = Frame(2800.0, -1700.0 * sy, 0.0, sy)
        L, D = 1150.0, 1050.0
        openings = {(0, "N"): [(300.0, 750.0, "bay")], (0, "W"): [(250.0, 410.0, "door"), (700.0, 860.0, "window")], (0, "S"): [(780.0, 940.0, "door")],
                    (0, "E"): [(450.0, 610.0, "door")]}
        style = {"wall": "WH:Metal_Cladding", "plinth": "Wall_Dark", "band": "Wall_Dark", "inner": "Wall_Interior", "bay_top": 340.0, "leaves": False,
                 "roof": "WH:Metal_PaintedDark", "number": 3 if sy > 0 else 4, "sign": "Workshop", "sign_side": "N", "shutters": True, "shutter_paint": "Steel_Rusted",
                 "roof_kit": [("SM_R4_RoofUnit", 850.0, 300.0, 0.0), ("SM_R4_RoofVent", 300.0, 420.0, 0.0), ("SM_R4_RoofVent", 620.0, 420.0, 180.0)],
                 "vents": [(300.0, 800.0), (500.0, 800.0)]}
        r4.concrete_building("C_Workshop_" + side, f, L, D, 1, openings, style,
                             interior=[("WH:Workbench", 77.0, 942.0, 90.0, 0), ("WH:ShelvingUnit", 1079.0, 250.0, 90.0, 0), ("MS:Stillage", 1040.0, 965.0, 0.0, 0),
                                       ("MS:JerryCan", 930.0, 990.0, 20.0, 0), ("MS:Trestle", 560.0, 820.0, 0.0, 0), ("MS:IBeam", 560.0, 600.0, 0.0, 0),
                                       ("WH:ShelvingUnit", 1079.0, 760.0, 90.0, 0), ("MS:TarpPallet", 150.0, 150.0, 0.0, 0),
                                       ("MS:Tyre", 1058.0, 402.0, 0.0, 0), ("MS:GasBottle", 60.0, 600.0, 0.0, 0), ("MS:GasBottle", 62.0, 652.0, 0.0, 0),
                                       ("MS:PlasticDrum", 1062.0, 85.0, 0.0, 0), ("MS:AirTank", 330.0, 100.0, 0.0, 0)],
                             furnish=[("SM_R4_Shelving", 560.0, 53.0, "N", 0, 0.0), ("SM_R4_Shelving", 690.0, 53.0, "N", 0, 0.0), ("SM_R4_SteelDesk", 70.0, 496.0, "E", 0, 0.0),
                                      ("SM_R4_FoldingChair", 150.0, 496.0, "W", 0, 0.0), ("SM_R4_CableRun", 940.0, 700.0, "E", 0, 0.0)],
                             wall_items=[("SM_R4_Extinguisher", 1120.0, 634.0, "W", 0), ("SM_R4_Whiteboard", 30.0, 496.0, "E", 0)])
        x, y = f.p(200.0, 300.0)
        r4.roam_point("C_Workshop_%s" % side, x, y)
    folder("DK_30_LaneC_Terminal/Center")
    # GATEHOUSE: in the middle, four doors, an antenna on the roof. Lot 24: two storeys, as the command post of R4 at the
    # same place of its lane (Lot 23). The only upper floors of Dockside were the two offices by the bases: the bots spent
    # 0.3 % of a Domination match upstairs. A stair in the middle of the single room of the ground floor goes up to a floor
    # with two windows on each side, toward flag C 5 m east, the yard, the street and the offices
    f = Frame(1900.0, -450.0, 0.0, 1.0)
    L, D = 1100.0, 900.0
    openings = {(0, "W"): [(370.0, 530.0, "door")], (0, "E"): [(370.0, 530.0, "door")],
                (0, "S"): [(150.0, 310.0, "door"), (720.0, 900.0, "window")], (0, "N"): [(150.0, 310.0, "door"), (720.0, 900.0, "window")],
                (1, "N"): [(140.0, 320.0, "window"), (770.0, 950.0, "window")], (1, "S"): [(140.0, 320.0, "window"), (770.0, 950.0, "window")],
                (1, "W"): [(150.0, 300.0, "window"), (600.0, 750.0, "window")], (1, "E"): [(150.0, 300.0, "window"), (600.0, 750.0, "window")]}
    style = {"wall": "Wall_Olive", "inner": "Wall_Interior", "number": 0, "lamp_color": (1.0, 0.88, 0.70), "sign": "GateHouse", "sign_side": "S", "shutter_paint": "Metal_Sand",
             "awnings": ("S", "N", "W", "E"),
             "roof_kit": [("SM_R4_AntennaMast", 900.0, 600.0, 0.0), ("SM_R4_SatDish", 250.0, 650.0, 160.0), ("SM_R4_RoofUnit", 500.0, 250.0, 0.0),
                          ("SM_R4_RoofHatch", 140.0, 220.0, 0.0)],
             "vents": [(850.0, 200.0)]}
    # the rooms and furniture of the command post of R4, which passed the checks of stairs, floors and furniture
    gate_floors = r4.concrete_building("C_Gatehouse", f, L, D, 2, openings, style, stair=(300.0, 450.0, 1.0, 0.0),
                                       interior=[("WH:ElectricalCabinet", 60.0, 150.0, 90.0, 0), ("WH:Locker", 1040.0, 200.0, 90.0, 0),
                                                 ("crates", 450.0, 805.0, 0.0, 0, (2, 1)), ("MS:KhakiBox", 62.0, 700.0, 0.0, 0), ("MS:KhakiBox", 60.0, 770.0, 15.0, 0),
                                                 ("WH:Locker", 1040.0, 275.0, 90.0, 0), ("MS:TrashCan", 610.0, 800.0, 0.0, 0),
                                                 ("WH:StorageChest", 700.0, 250.0, 0.0, 1), ("MS:KhakiBox", 60.0, 450.0, 0.0, 1)],
                                       furnish=[("SM_R4_SteelDesk", 430.0, 71.0, "N", 0, 0.0), ("SM_R4_RadioSet", 430.0, 60.0, "N", 0, 76.0), ("SM_R4_FoldingChair", 430.0, 150.0, "S", 0, 0.0),
                                                ("SM_R4_Footlocker", 360.0, 845.0, "S", 0, 0.0),
                                                ("SM_R4_CampBed", 1036.0, 660.0, "W", 0, 0.0), ("SM_R4_Footlocker", 955.0, 700.0, "W", 0, 0.0),
                                                ("SM_R4_SteelDesk", 560.0, 71.0, "N", 1, 0.0), ("SM_R4_Monitors", 560.0, 71.0, "N", 1, 77.0), ("SM_R4_FoldingChair", 560.0, 150.0, "S", 1, 0.0),
                                                ("SM_R4_CampBed", 550.0, 830.0, "S", 1, 0.0)],
                                       wall_items=[("SM_R4_Whiteboard", 30.0, 270.0, "E", 0), ("SM_R4_Extinguisher", 1070.0, 700.0, "W", 0), ("SM_R4_MapBoard", 30.0, 450.0, "E", 1)],
                                       power=[(700.0, 650.0)])
    x, y = f.p(900.0, 600.0)
    r4.lamp_light("point", "C_Gatehouse_Beacon", x + 9.0, y, gate_floors[-1] + r4.STOREY + 665.0, 9.0, lc(1.0, 0.06, 0.03), 700.0, draw_distance=12000.0)
    for k, (u, v) in enumerate(((150.0, 230.0), (900.0, 250.0))):
        x, y = f.p(u, v)
        r4.roam_point("C_Gatehouse_%d" % k, x, y, gate_floors[0])
        r4.cover_point("C_Gatehouse_%d" % k, x, y, gate_floors[0])
    # the upper floor, a point to go to (its name ends in UF: a high point for the bots) and its windows to watch from
    x, y = f.p(700.0, 650.0)
    r4.roam_point("C_Gatehouse_UF", x, y, gate_floors[1])
    x, y = f.p(250.0, 250.0)
    r4.roam_point("C_Gatehouse_West_UF", x, y, gate_floors[1])
    for k, (u, v) in enumerate(((230.0, 820.0), (860.0, 820.0), (230.0, 80.0), (860.0, 80.0), (1020.0, 225.0), (1020.0, 675.0), (80.0, 225.0), (80.0, 675.0))):
        x, y = f.p(u, v)
        r4.cover_point("C_Gatehouse_Up%d" % k, x, y, gate_floors[1])
    # a truck stopped east of the gatehouse: a long cover in the middle of the east strip. Lot 24, cycle 47: 2 m further east
    # (3800 instead of 3600, fix_dock_truck.py for the saved map). Flag C stood in a corridor 4.1 m wide between the gatehouse
    # and the truck, and the views of a player holding it met a wall within 3 m over most of the picture whatever way it
    # looked (films film_dock_ac, ae and af); the corridor is now 6.1 m wide, the strip east of the truck 1.5 m to the foot of
    # the T-walls of the limit
    place("C_Truck", "SM_OldTruck_2", 3800.0, 0.0, 90.0)
    folder("DK_30_LaneC_Terminal/Covers")
    r4.mirrored(r4.covers, [
        ("C_C1", "container2", 1620.0, -1800.0, 90),    # west of the alley between the office and the workshop
        ("C_C2", "jersey2", 2250.0, -1250.0, 0),        # the yard in front of the office: concrete barriers, as a port has
        ("C_C3", "pallets", 2150.0, -830.0, 0),         # in front of the south door of the gatehouse
        ("C_C4", "drums", 2300.0, -1930.0, 0),          # the alley
        ("C_C5", "tyres", 3500.0, -2600.0, 0),          # east strip, base side
        ("C_C6", "sbcorner", 1750.0, -600.0, 0),        # south-west corner of the gatehouse
        ("C_C7", "stillages", 3450.0, -2250.0, 90),     # east strip, at the corner of the office
    ])
    folder("DK_30_LaneC_Terminal/Dressing")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        for k, (x, y, yaw) in enumerate(((1500.0, -1500.0, 0.0), (3250.0, -1950.0, 90.0 * sy), (4050.0, -600.0, 180.0))):
            r4.lamp_post("C_Lamp_%s_%d" % (side, k), x, y * sy, yaw, 300.0, SODIUM, 2500.0)
        place("C_Bin_%s" % side, "MS:TrashCan", 1640.0, -2100.0 * sy, 0.0)
        place("C_Manhole_%s" % side, "MS:Manhole", 2100.0, -1700.0 * sy, 0, collide=False)
        place("C_Sheet_%s" % side, "MS:SheetRusty", 3900.0, -2800.0 * sy, 30.0, collide=False)
        r4.crates("C_Crates_%s" % side, 2600.0, -620.0 * sy, 10.0 * sy, (2, 2, 1))
        r4.post_sign("C_Checkpoint_%s" % side, "Checkpoint", 1450.0, -500.0 * sy, -90.0 * sy, 200.0, 50.0, 240.0)
    r4.kit_on_ground("C_Generator", "SM_R4_Generator", 1780.0, 200.0, 90.0)


# =====================================================================================================================
# Weather and sounds
# =====================================================================================================================

def build_weather():
    folder("DK_05_Weather")
    if hasattr(unreal, "ShooterWeather"):
        weather = eas.spawn_actor_from_class(unreal.ShooterWeather, unreal.Vector(0, 0, 300), unreal.Rotator())
        finish(weather, "Weather_Rain")
    else:
        log("WARNING no ShooterWeather class: the map is built without its rain (compile the project)")
    folder("DK_05_Weather/Sounds")
    # the harbor along the quay, the rain on the steel of the stacks (point sources: heard when near)
    for label, cue_name, location, volume in (("Amb_Harbor_S", "SCUE_Amb_Harbor", (-4000, -1800, 150), 0.5), ("Amb_Harbor_N", "SCUE_Amb_Harbor", (-4000, 1800, 150), 0.5),
                                              ("Amb_RainMetal_S", "SCUE_Amb_RainMetal", (-150, -1600, 300), 0.5), ("Amb_RainMetal_N", "SCUE_Amb_RainMetal", (150, 1600, 300), 0.5),
                                              ("Amb_RainMetal_Mid", "SCUE_Amb_RainMetal", (-1050, -500, 300), 0.4),
                                              ("Emitter_Generator", "SCUE_Amb_Generator", (1780, 200, 90), 0.5), ("Event_Yard_Drag", "SCUE_Evt_MetalDrag", (-150, 1600, 150), 0.3)):
        r4.ambient_sound(label, cue_name, location, volume)
    # rooms: the tone of a closed place (the rain itself lowers under a roof, AShooterWeather)
    r4.ambient_sound("Bed_Gatehouse", "SCUE_Amb_Office", (2450, 0, 170), 0.32, (520, 420, 170), 150)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        r4.ambient_sound("Bed_Office_" + side, "SCUE_Amb_Office", (2450, -2550 * sy, 330), 0.3, (720, 370, 340), 150)
        r4.ambient_sound("Bed_Workshop_" + side, "SCUE_Amb_Warehouse", (3375, -1175 * sy, 170), 0.3, (545, 495, 180), 180)
        r4.ambient_sound("Emitter_BaseGenerator_" + side, "SCUE_Amb_Generator", (1250, -4190 * sy, 90), 0.5)
        r4.ambient_sound("Event_Crane_" + side, "SCUE_Evt_Crane", (-3200, -1500 * sy, 1500), 0.4)


# =====================================================================================================================
# Gameplay: roam points, lanes, flags, navigation, cameras, views
# =====================================================================================================================

def build_gameplay():
    folder("DK_50_Gameplay")
    half = [("A_Quay", (-3300, -2200)), ("A_Crane", (-3200, -1050)), ("A_Edge", (-2100, -900)), ("B_Alley1", (-600, -2050)), ("B_Alley2", (450, -1150)),
            ("B_Apron", (0, -3050)), ("C_Yard", (2000, -1650)), ("C_East", (3850, -2300)), ("C_Gate", (1550, -1250)), ("Exit_A", (-3300, -3100)), ("Exit_C", (1500, -3100))]
    center = [("A_Mid", (-2150, 100)), ("B_Mid", (0, 0)), ("B_MidE", (1000, 150)), ("C_Mid", (3250, 300))]
    for name, (x, y) in [(n + "_S", (x, y)) for n, (x, y) in half] + [(n + "_N", (x, -y)) for n, (x, y) in half] + center:
        r4.roam_point(name, x, y)
    # the limits between the three lanes, read by the bots (AShooterAIController::GetLaneOf)
    for name, x in (("A_B", LANE_AB), ("B_C", LANE_BC)):
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, 0.0, 60.0), unreal.Rotator())
        finish(point, "BotLaneBoundary_" + name, ("BotLaneBoundary",))
    # the flags of the Domination mode: one in the middle of each lane, at equal distance from the two bases
    for name, (x, y) in (("A", (-3200.0, 420.0)), ("B", (0.0, 0.0)), ("C", (3250.0, 300.0))):
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, 60.0), unreal.Rotator())
        finish(point, "DominationFlag_" + name, ("DominationFlag",))
        checks["points"].append({"name": "DominationFlag_" + name, "p": [x, y, 0.0]})
    nav = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector((X0 + X1) * 0.5, 0, 700), unreal.Rotator())
    origin, extent = nav.get_actor_bounds(False)
    if extent.x > 1.0:
        nav.set_actor_scale3d(unreal.Vector((X1 - X0) * 0.5 / extent.x, (Y1 - Y0) * 0.5 / extent.y, 1300.0 / extent.z))
    finish(nav, "NavMeshBounds_Dockside")
    folder("DK_60_ReviewCameras")
    # Lot 24: the overviews look down by 14 degrees instead of 22: about 11 degrees of the night sky above the port
    cams = [("01_Overview_SW", (-7600, -6800, 4300), (-600, 0, 1800)), ("02_Overview_NE", (6600, 6200, 3900), (0, 0, 1500)),
            ("03_Quay", (-2450, -3150, 190), (-3200, -600, 500)), ("04_Crane", (-2100, -2700, 170), (-3200, -1500, 1500)),
            ("05_Yard_Street", (-1450, 150, 165), (1300, 0, 150)), ("06_Yard_Alley", (-1400, -2050, 165), (900, -2050, 150)),
            ("07_Terminal", (1500, -1300, 170), (3000, -1200, 250)), ("08_Office", (2400, -1750, 200), (2450, -2600, 350)),
            ("09_Gate", (1550, -900, 170), (2400, 0, 200)), ("10_Base", (-1150, -4120, 165), (2000, -3950, 200)),
            ("11_Ship", (-2300, 500, 170), (-6000, 1500, 1200)), ("12_Mast", (300, -300, 165), (-450, 0, 900)),
            ("16_Quay_Mid", (-2000, 900, 165), (-3300, -400, 200)), ("17_Yard_In", (-1400, -1150, 165), (1200, -1150, 150))]
    inside = [("13_In_Office", "C_Office_S", 0, (1850, -2770), (2220, -2250), 165, 130), ("14_In_OfficeUp", "C_Office_S", 1, (2120, -2730), (2400, -2050), 165, 60),
              ("15_In_Workshop", "C_Workshop_S", 0, (3730, -1480), (3270, -630), 165, 150)]
    for name, building, storey, loc, target, eye, look in inside:
        z = r4.FLOORS[building][storey]
        cams.append((name, (loc[0], loc[1], z + eye), (target[0], target[1], z + look)))
    for name, loc, target in cams:
        l, t = unreal.Vector(*loc), unreal.Vector(*target)
        cam = eas.spawn_actor_from_class(unreal.CameraActor, l, unreal.MathLibrary.find_look_at_rotation(l, t))
        cam.camera_component.set_editor_property("field_of_view", 80.0)
        cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
        finish(cam, "ReviewCam_" + name, ("SF_ReviewCamera", name))
    # first person views for the in-game captures: feet position, floor (None: the quay), yaw, pitch
    office = r4.FLOORS["C_Office_S"]
    views = [("p1_quay_from_base", (-2450, -3000), None, 100.0, 0.0), ("p2_yard_street", (-1400, 0), None, 0.0, 0.0),
             ("p3_yard_alley", (-1400, -2050), None, 0.0, 2.0), ("p4_office_window", (2490, -2310), office[1], 92.0, -8.0),
             ("p5_crane_view", (-2100, -900), None, 150.0, 8.0), ("p6_terminal", (1550, -1250), None, 20.0, 0.0),
             ("p7_office_room", (2030, -2430), office[0], 35.0, 0.0), ("p8_gate_door", (1650, -700), None, 50.0, 0.0)]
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
    # the moon lights the map through the clouds of the rain: its disc is not drawn in the sky
    for actor in eas.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight) and unreal.Name(GEN_TAG) in actor.tags:
            r4._set(actor.get_component_by_class(unreal.DirectionalLightComponent), "atmosphere_sun_disk_color_scale", lc(0.0, 0.0, 0.0), "moon")
    for step in (build_ground, build_perimeter, build_ship, build_bases, build_quay, build_yard, build_terminal, build_weather, build_gameplay):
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


log("Dockside report file: " + REPORT)
runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
