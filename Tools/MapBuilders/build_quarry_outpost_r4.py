# Strike Force - Quarry Outpost R4 map builder (Lot 19)
#
# Builds /Game/Maps/L_QuarryOutpost_R4.umap, a complete rebuild of Quarry Outpost as a modern military outpost set up in a
# quarry. L_QuarryOutpost_R3 (Lot 18) and the older versions are never opened by this script. Reuses the helpers of
# build_quarry_outpost.py (terrain heights, placement, lights, environment), imported as a library. Every generated actor
# is tagged SF_QuarryOutpostR4: running the script again rebuilds them.
#
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities
#                    -ExecCmds="py <path>/build_quarry_outpost_r4.py" -unattended -nosplash
# Environment variables: SF_BUILD_REPORT (report file), SF_SCREENSHOTS (review shots folder), SF_QUIT_EDITOR=1,
# SF_CHECKS_JSON (checks of the buildings, read by Tools/Tests/lot19_probe.py).
# Assets: Tools/AssetSetup/import_lot19_assets.py (Megascans selection, T-walls, Jersey barriers, sandbags, stairs).
#
# Layout (attack axis Y: team 0 spawns south, team 1 north; mirrored on Y = 0, the dressing differs between the halves):
#   X -70..-43 m  LANE A, QUARRY BENCHES (upper plateau +6 m), long range. Crawler crane and stockpile in the middle,
#                 rock outcrops, T-walls and sandbag nests as staggered covers; a two storey CONTROL TOWER per half
#                 (sniper windows to the north only, blind toward lane B).
#   X -43 m       RIM of the plateau: T-walls and sandbags, three passages A <-> B (Y -20, 0, +20 m).
#   X -43..-11 m  LANE B, CRUSHER YARD (mid bench, slopes), mid range. Tank wagon and container in the middle, a two
#                 storey CRUSHER HOUSE per half (windows to the middle, doors on four sides), silos as landmarks.
#   X -11..+34 m  LANE C, OUTPOST COMPOUND (lower plateau), close range. A two storey BARRACKS per half (two rooms per
#                 floor), a MOTOR POOL GARAGE per half (truck, workshop), a container alley between them, the COMMAND
#                 POST in the middle (one storey, four doors, two rooms), checkpoint on the east road, alley along the wall.
#   Y +-33 m      BASE LINE of each team: T-walls and container stacks with five exits, each one behind a baffle: no line
#                 of sight from the field into the spawn area. Spawn starts in three groups (lanes A, B, C).
# Buildings: concrete walls 30 cm thick (box pieces, world aligned Megascans concrete), real openings (doors 1.6 x 2.2 m,
# windows sill 1 m / lintel 2.1 m), frames, lintels, sills, plinth band, floor slabs, concrete stairs (SM_R4_Stair340, ramp
# collision), railings around the stair wells, roof parapets and coping. Checked here after the navigation build: floor at
# the top of each staircase, nav path up each staircase, trace through each opening, path from both spawns to each floor,
# no line of sight between the two spawn areas.

import json
import math
import os
import random
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get("SF_BUILD_REPORT", os.path.join(HERE, "build_quarry_outpost_r4_report.txt"))
os.environ["SF_BUILD_REPORT"] = REPORT
os.environ["SF_QUARRY_LIBRARY"] = "1"
CHECKS_JSON = os.environ.get("SF_CHECKS_JSON", os.path.splitext(REPORT)[0] + "_checks.json")
# Lot 21: plan of the ground (obstacles, painted patches, worn paths), read by Tools/MapBuilders/make_r4_ground_masks.py
LAYOUT_JSON = os.environ.get("SF_LAYOUT_JSON", os.path.splitext(REPORT)[0] + "_layout.json")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import bank_ramps  # noqa: E402
import tank_end_guard  # noqa: E402
import build_quarry_outpost as r1  # noqa: E402

MAP_PATH = "/Game/Maps/L_QuarryOutpost_R4"
GEN_TAG = "SF_QuarryOutpostR4"
r1.GEN_TAG = GEN_TAG

X0, X1, Y0, Y1 = -7000.0, 3400.0, -4400.0, 4400.0
BASE_LINE = 3300.0

eas = r1.eas
eal = r1.eal
log = r1.log
ground = r1.ground
place = r1.place
finish = r1.finish
light = r1.light
lc = r1.lc
stats = r1.stats


def rock(label, x, y, yaw, scale, zoff):
    """A rock formation (Megascans scan) that is no floor for the characters: its flanks were slopes a character walked
    up (Lot 24, cycle 45: the cover A_C4, 70 to 140 cm over the navigation and three unblocks in one match, fix_rocks.py).
    It still blocks shots, sight and characters"""
    a = place(label, "MS:Rock", x, y, yaw, scale=scale, zoff=zoff)
    if a:
        comp = a.static_mesh_component
        comp.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
        slope = unreal.WalkableSlopeOverride()
        slope.set_editor_property("walkable_slope_behavior", unreal.WalkableSlopeBehavior.WALKABLE_SLOPE_UNWALKABLE)
        slope.set_editor_property("walkable_slope_angle", 0.0)
        comp.set_walkable_slope_override(slope)
    return a


counts = {"buildings": 0, "storeys": 0, "doors": 0, "windows": 0, "stairs": 0, "covers": 0, "cover_points": 0, "roam_points": 0,
          "containers": 0, "twalls": 0, "sandbags": 0, "boxes": 0, "decals": 0}
checks = {"stairs": [], "openings": [], "floors": [], "nav": [], "power": [], "limits": [], "covers": [], "clashes": [], "rocks": [], "points": [], "views": []}
FLOORS = {}   # floor levels of each building, by name
# Lot 21: the ground is one layered material (MI_R4_Terrain, Tools/AssetSetup/setup_lot21_terrain.py) painted by two mask
# textures made from this plan, instead of decals projected on the terrain
GROUND = {"patches": []}
# Lot 21: what the site pass may add against the buildings once the collisions answer the traces (heaps, scaffolds)
SITE = {"heaps": [], "scaffolds": []}
TERRAIN_MATERIAL = "/Game/Environment/R4Kit/Materials/MI_R4_Terrain"

MS = "/Game/Environment/MegaScan/"
KIT = "/Game/Environment/R4Kit/"
CUBE = "/Engine/BasicShapes/Cube"
CYL = "/Engine/BasicShapes/Cylinder"
_assets = {}


def asset(path):
    if path not in _assets:
        _assets[path] = unreal.load_asset(path)
        if _assets[path] is None:
            log("WARNING missing asset " + path)
    return _assets[path]


def mat(name):
    """Material instance by short name: R4 kit surfaces (MI_R4_*), Warehouse surfaces (WH:*), Megascans props (MS:*)"""
    if name.startswith("WH:"):
        return asset("/Game/Environment/Warehouse/MaterialInstances/Surfaces/MI_WH_" + name[3:])
    if name.startswith("MS:"):
        return asset(MS + "MaterialInstances/Props/MI_MS_" + name[3:])
    return asset(KIT + "Materials/MI_R4_" + name)


# Megascans and kit meshes for r1.place (it knows the Quarry SM_* and the Warehouse WH:*): registered in its cache
MS_MESHES = {"MS:Container": "Structures/SM_MS_Container", "MS:ConcreteStairs": "Structures/SM_MS_ConcreteStairs",
             "MS:Rock": "Nature/SM_MS_RockFormation", "MS:TarpPallet": "Cover/SM_MS_TarpPallet", "MS:Stillage": "Cover/SM_MS_Stillage",
             "MS:FuelTank": "Industrial/SM_MS_FuelTank", "MS:IBeam": "Structures/SM_MS_IBeamRusty", "MS:SheetRusty": "Structures/SM_MS_SheetRusty",
             "MS:SheetGalv": "Structures/SM_MS_SheetGalvanized", "MS:SteelPlate": "Ground/SM_MS_SteelPlate", "MS:Tyre": "Debris/SM_MS_Tyre",
             "MS:Manhole": "Ground/SM_MS_ManholeCover", "MS:Grate": "Ground/SM_MS_DrainGrate", "MS:JerryCan": "Storage/SM_MS_JerryCanBlack",
             "MS:Trestle": "Industrial/SM_MS_Trestle",
             # Lot 20: the proposed assets of the review of the pack
             "MS:PlasticDrum": "Storage/SM_MS_PlasticDrumBlue", "MS:CageLow": "Cover/SM_MS_CageLow", "MS:PlatePierced": "Ground/SM_MS_SteelPlatePierced",
             "MS:Fan": "Industrial/SM_MS_FanBlade", "MS:UProfile": "Structures/SM_MS_UProfileThin", "MS:IBeamShort": "Structures/SM_MS_IBeamShort",
             "MS:AirTank": "Industrial/SM_MS_AirTankSmall", "MS:DriveShaft": "Vehicle/SM_MS_DriveShaft", "MS:Muffler": "Vehicle/SM_MS_Muffler",
             "MS:SteeringWheel": "Vehicle/SM_MS_SteeringWheel", "MS:TruckAirTank": "Vehicle/SM_MS_TruckAirTank", "MS:TowBar": "Vehicle/SM_MS_TowBar",
             "MS:Propane": "Storage/SM_MS_PropaneBottle", "MS:GasBottle": "Storage/SM_MS_GasBottleRed", "MS:TrashCan": "Storage/SM_MS_TrashCan",
             "MS:GasBottleLying": "Storage/SM_MS_GasBottleLying", "MS:ConcreteRing": "Structures/SM_MS_ConcreteRing", "MS:Hose": "Debris/SM_MS_HoseCoil",
             "MS:CanBlue": "Storage/SM_MS_CanBlue", "MS:Bin": "Storage/SM_MS_PlasticBinGreen", "MS:KhakiBox": "Storage/SM_MS_KhakiBox",
             "MS:SteelCover": "Ground/SM_MS_SteelCover", "MS:Stones": "Nature/SM_MS_Stones", "MS:RockFlat": "Nature/SM_MS_RockFlat",
             "MS:RockPatch": "Nature/SM_MS_RockPatch"}
KIT_MESHES = ["SM_R4_TWall", "SM_R4_TWallLow", "SM_R4_Jersey", "SM_R4_SandbagsChest", "SM_R4_SandbagsLow", "SM_R4_SandbagsCorner",
              "SM_R4_Stair340", "SM_R4_Stair170", "SM_R4_SandbagsWall", "SM_R4_SandbagsWallCorner", "SM_R4_BarrierTall",
              "SM_R4_Hesco", "SM_R4_Hesco3", "SM_R4_Generator", "SM_R4_AmmoCrate", "SM_R4_CableReel", "SM_R4_Shutter", "SM_R4_Awning", "SM_R4_ACUnit",
              "SM_R4_WaterTank", "SM_R4_AntennaMast", "SM_R4_SatDish", "SM_R4_RoofUnit", "SM_R4_LampPost", "SM_R4_FencePanel", "SM_R4_WallTopWire",
              "SM_R4_Concertina", "SM_R4_CamoNet",
              # Lot 21: architecture (chamfers, reveals, glass) and site pieces (Tools/AssetSetup/blender_lot21_kit.py)
              "SM_R4_Cornice", "SM_R4_CornerTrim", "SM_R4_Pilaster", "SM_R4_Downpipe_1", "SM_R4_Downpipe_2", "SM_R4_CeilingBeam", "SM_R4_PipeRun",
              "SM_R4_UtilityPole", "SM_R4_UtilityPoleTransformer", "SM_R4_CableSpan", "SM_R4_CableSingle", "SM_R4_DryGrass_A", "SM_R4_DryGrass_B",
              "SM_R4_DryGrass_C", "SM_R4_DeadBush", "SM_R4_RubblePile", "SM_R4_TrashHeap", "SM_R4_Scaffold",
              # Lot 22: wall relief, roofs and furniture (Tools/AssetSetup/blender_lot22_kit.py)
              "SM_R4_PlasterBreak_A", "SM_R4_PlasterBreak_B", "SM_R4_PlasterBreak_C", "SM_R4_Impacts_A", "SM_R4_Impacts_B", "SM_R4_Crack_A", "SM_R4_Crack_B",
              "SM_R4_BlockedWindow_100", "SM_R4_BlockedWindow_160", "SM_R4_BlockedWindow_220", "SM_R4_RoofShed_600", "SM_R4_RoofShed_900", "SM_R4_RoofShed_1200",
              "SM_R4_RoofHatch", "SM_R4_RoofVent", "SM_R4_SolarPanels", "SM_R4_RoofTarp", "SM_R4_CampBed", "SM_R4_SteelDesk", "SM_R4_Locker", "SM_R4_Shelving",
              "SM_R4_FoldingTable", "SM_R4_FoldingChair", "SM_R4_Footlocker", "SM_R4_MapBoard", "SM_R4_Whiteboard", "SM_R4_RadioSet", "SM_R4_Monitors",
              "SM_R4_CableRun", "SM_R4_Extinguisher",
              # Lot 23: the corrugated sheet over the cladding of the garages (Tools/AssetSetup/blender_lot23_kit.py)
              "SM_R4_CorrugatedSheet"] \
    + ["SM_R4_Window_%d" % w for w in range(80, 241, 20)] + ["SM_R4_DoorFrame_%d" % w for w in range(100, 241, 20)] \
    + ["SM_R4_Panes_%d" % w for w in range(80, 241, 20)] + ["SM_R4_PanesBroken_%d" % w for w in range(80, 241, 20)]
# Lot 21: the modelled facade pieces replace the box trims when they are imported
FACADE_KIT = eal.does_asset_exist(KIT + "Meshes/SM_R4_Window_120")
# Lot 22: the relief of the walls and the panes of the windows, when their pieces are imported. SF_NO_RELIEF=1 builds the
# map without them (the "before" side of the comparison captures)
RELIEF_KIT = eal.does_asset_exist(KIT + "Meshes/SM_R4_PlasterBreak_A") and os.environ.get("SF_NO_RELIEF", "0") != "1"
GLASS_KIT = RELIEF_KIT and eal.does_asset_exist(KIT + "Meshes/SM_R4_Panes_120") and hasattr(unreal, "ShooterGlassPane")
# what already stands on the faces of the building being built: {(side, storey): [(start, end, z low, z high)]}, heights
# from the floor of the storey. The relief pieces go where nothing is
OCCUPIED = {}
counts.update({"relief": 0, "panes": 0, "panes_whole": 0, "furniture": 0, "wear": 0})


def occupy(side, storey, start, end, z_low=0.0, z_high=340.0):
    OCCUPIED.setdefault((side, storey), []).append((min(start, end), max(start, end), z_low, z_high))


def register_meshes():
    for key, rel in MS_MESHES.items():
        r1._meshes[key] = asset(MS + "Meshes/" + rel)
    for name in KIT_MESHES:
        r1._meshes[name] = asset(KIT + "Meshes/" + name)


FOLDER_ROOT = "QuarryOutpostR4/"


def folder(name):
    r1.ctx["folder"] = FOLDER_ROOT + name


def tag(actor, *extra):
    if actor:
        actor.set_editor_property("tags", [unreal.Name(GEN_TAG)] + [unreal.Name(t) for t in extra])
    return actor


def set_mat(actor, material):
    if actor and material:
        actor.static_mesh_component.set_material(0, mat(material) if isinstance(material, str) else material)
    return actor


# =====================================================================================================================
# Primitives
# =====================================================================================================================

WALL_LEVELS = []   # [ground z, top z] of the building being built (empty outside a building)


def cube(label, cx, cy, z0, sx, sy, sz, yaw, material, collide=True, shadow=True, mesh=CUBE):
    """A box of size (sx, sy, sz) cm, centered on (cx, cy), bottom at z0, turned by yaw. World aligned materials."""
    actor = eas.spawn_actor_from_object(asset(mesh), unreal.Vector(cx, cy, z0 + sz * 0.5), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    actor.set_actor_scale3d(unreal.Vector(max(sx, 0.5) / 100.0, max(sy, 0.5) / 100.0, max(sz, 0.5) / 100.0))
    comp = actor.static_mesh_component
    comp.set_material(0, mat(material))
    if WALL_LEVELS:
        # the wall material (M_R4_Wall) reads the ground and the top of the building from the piece: dust at the foot of
        # the walls, rain streaks under the parapet
        comp.set_default_custom_primitive_data_float(0, WALL_LEVELS[0])
        comp.set_default_custom_primitive_data_float(1, WALL_LEVELS[1])
    if not collide:
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("can_ever_affect_navigation", False)
    comp.set_cast_shadow(shadow)
    finish(actor, label)
    stats["meshes"] += 1
    counts["boxes"] += 1
    return actor


def spawn_pivot(label, name, x, y, z, yaw, scale=(1.0, 1.0, 1.0), material=None, collide=True, shadow=True):
    """A mesh with its pivot at (x, y, z) (kit stairs, walls: pivot at the bottom center)"""
    sm = r1.mesh(name)
    if sm is None:
        return None
    actor = eas.spawn_actor_from_object(sm, unreal.Vector(x, y, z), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    actor.set_actor_scale3d(unreal.Vector(*scale))
    comp = actor.static_mesh_component
    if material:
        comp.set_material(0, mat(material))
    if not collide:
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("can_ever_affect_navigation", False)
    comp.set_cast_shadow(shadow)
    finish(actor, label)
    stats["meshes"] += 1
    return actor


def mesh_size(name):
    """(x, y, z) size of a mesh in cm"""
    b = r1.mesh(name).get_bounding_box()
    return b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z


def long_axis_yaw(name):
    """Yaw to add so the longest horizontal side of a mesh runs along the local X of what places it"""
    sx, sy, sz = mesh_size(name)
    return 0.0 if sx >= sy else 90.0


def spawn_on_slope(label, name, x, y, yaw, half_length, sink, material=None):
    """A long piece with its pivot at the bottom center, laid along the slope under it: its two ends rest on the ground
    (pitch), a little sunk. Without the pitch one end of a 3 m barrier stands 75 cm out of a 15 degree slope."""
    sm = r1.mesh(name)
    if sm is None:
        return None
    dx, dy = rot(half_length, 0.0, yaw)
    z0, z1 = ground(x - dx, y - dy), ground(x + dx, y + dy)
    pitch = math.degrees(math.atan2(z1 - z0, 2.0 * half_length))
    actor = eas.spawn_actor_from_object(sm, unreal.Vector(x, y, min((z0 + z1) * 0.5, ground(x, y)) - sink), unreal.Rotator(roll=0, pitch=pitch, yaw=yaw))
    if material:
        actor.static_mesh_component.set_material(0, mat(material))
    finish(actor, label)
    stats["meshes"] += 1
    return actor


def lamp_light(kind, label, x, y, z, candelas, color, radius, shadows=False, pitch=-90.0, yaw=0.0, cone=(30.0, 60.0), draw_distance=7000.0):
    """A practical light in candelas (point or spot). The exposure of the map is fixed for a sun of 7 lux: 15 to 25 cd
    light a room, 3 cd is the glow of a door lamp. Culled beyond draw_distance."""
    if LOOK_BEFORE:
        # the lighting of Lot 19 (comparison captures): one weak point light per room, nothing else
        return light("point", label, x, y, z - 36.0, 7.0, lc(0.92, 0.95, 1.0), 800.0, False) if "_Light_" in label else None
    actor = light(kind, label, x, y, z, candelas, color, radius, shadows, pitch=pitch, yaw=yaw, cone=cone)
    comp = actor.get_component_by_class(unreal.LightComponent)
    for prop, value in (("intensity_units", unreal.LightUnits.CANDELAS), ("max_draw_distance", draw_distance), ("max_distance_fade_range", 1200.0),
                        ("volumetric_scattering_intensity", 0.6)):
        try:
            comp.set_editor_property(prop, value)
        except Exception as error:
            log("WARNING light %s %s: %s" % (label, prop, error))
    comp.set_intensity(candelas)
    return actor


def kit_on_ground(label, name, x, y, yaw, sink=2.0, collide=True, scale=(1.0, 1.0, 1.0), reach=60.0):
    """A kit piece (pivot at its bottom center) standing on the lowest ground under it"""
    zs = [ground(x, y)] + [ground(x + d[0], y + d[1]) for d in (rot(reach, 0, yaw), rot(-reach, 0, yaw), rot(0, reach * 0.5, yaw), rot(0, -reach * 0.5, yaw))]
    return spawn_pivot(label, name, x, y, min(zs) - sink, yaw, scale, collide=collide)


def lamp_post(label, x, y, yaw_light, candelas=110.0, color=(1.0, 0.86, 0.66), radius=2000.0):
    """A 7 m steel post with two floodlights turned toward yaw_light, and their light (one spot, no shadow)"""
    # the heads of the mesh face its local -Y
    kit_on_ground(label, "SM_R4_LampPost", x, y, yaw_light + 90.0, sink=3.0, reach=20.0)
    dx, dy = rot(40.0, 0.0, yaw_light)
    lamp_light("spot", label + "_Light", x + dx, y + dy, ground(x, y) + 705.0, candelas, lc(*color), radius, False, pitch=-58.0, yaw=yaw_light, cone=(30.0, 68.0))


def crates(label, x, y, yaw, layout, z=None):
    """Ammunition crates: layout = rows of counts per level, e.g. (2, 1) two side by side and one on top"""
    base = ground(x, y) if z is None else z
    k = 0
    for level, count in enumerate(layout):
        for i in range(count):
            dx, dy = rot((i - (count - 1) * 0.5) * 46.0, 0.0, yaw + 90.0)
            spawn_pivot("%s_%d" % (label, k), "SM_R4_AmmoCrate", x + dx, y + dy, base + level * 32.0, yaw + (k * 7) % 9 - 4.0)
            k += 1


def post_sign(label, sign, x, y, yaw_out, w=100.0, h=100.0, height=200.0):
    """A sign on two steel posts, read from the side yaw_out faces. Lot 24, cycle 36: the posts block (the player walked
    through them, and stays a capsule away from the plate of a narrow sign now); a sign a player walks under stands with
    its plate over the head (the checkpoint signs, at 240 cm, Tools/MapBuilders/fix_post_signs.py)"""
    gz = ground(x, y)
    dx, dy = rot(0.0, w * 0.5 - 6.0, yaw_out)
    for j, sg in enumerate((-1.0, 1.0)):
        cube("%s_Post%d" % (label, j), x + dx * sg, y + dy * sg, gz - 5.0, 5.0, 5.0, height + h * 0.5, yaw_out, "Metal_Galvanized")
    bx, by = rot(4.0, 0.0, yaw_out)
    sign_plate(label, sign, x + bx, y + by, gz + height, yaw_out, w, h)


def decal_at(label, material_path, x, y, z, size_w, size_h, yaw=0.0, pitch=-90.0, roll=0.0, depth=60.0):
    """Deferred decal: pitch -90 projects downward (ground), pitch 0 projects along the yaw direction (wall)."""
    m = asset(material_path)
    if m is None:
        return None
    actor = eas.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(x, y, z), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw))
    actor.set_decal_material(m)
    actor.get_component_by_class(unreal.DecalComponent).set_editor_property("decal_size", unreal.Vector(depth, size_w, size_h))
    finish(actor, label)
    stats["decals"] += 1
    counts["decals"] += 1
    return actor


def ground_decal(label, kind, x, y, w, h, yaw=0.0):
    """Patch of a ground (gravel, packed dirt, sand, asphalt, concrete): painted in the masks of the terrain material. A
    decal projected on the terrain when that material is not there"""
    GROUND["patches"].append({"label": label, "kind": kind, "x": x, "y": y, "w": w, "h": h, "yaw": yaw})
    if eal.does_asset_exist(TERRAIN_MATERIAL):
        return None
    z = max(ground(x, y), ground(x - w * 0.5, y), ground(x + w * 0.5, y), ground(x, y - h * 0.5), ground(x, y + h * 0.5)) + 150.0
    return decal_at(label, MS + "MaterialInstances/GroundDecals/MI_MS_Ground_" + kind, x, y, z, w * 0.5, h * 0.5, yaw=yaw, depth=420.0)


def wall_decal(label, material_path, x, y, z, yaw_into_wall, w, h):
    """Decal on a vertical wall, projected along yaw_into_wall (toward the wall). Roll 90: the top of the texture faces
    up (same convention as the Industrial art pass of Lot 12, validated there)"""
    # with roll 90 the second extent of the decal box is the vertical one (seen on the first build: swapped sizes)
    # Lot 22: 12 cm of reach on each side of its place (it stands 6 cm in front of the wall at most). With 40 cm the decal
    # went through the 30 cm of the wall and was drawn mirrored on its inner face (the signs read backward in the rooms)
    return decal_at(label, material_path, x, y, z, h * 0.5, w * 0.5, yaw=yaw_into_wall, pitch=0.0, roll=90.0, depth=12.0)


def high_tags(tag, label):
    """Tags of a bot point: the points of the upper floors (labels ending in Up<n> or UF) also carry BotHigh, which the bots
    read to go upstairs and watch from the windows"""
    last = label.split("_")[-1]
    return (tag, "BotHigh") if last == "UF" or (last.startswith("Up") and last[2:].isdigit()) else (tag,)


def cover_point(label, x, y, z=None):
    checks["points"].append({"name": "BotCover_" + label, "p": [x, y, ground(x, y) if z is None else z]})
    point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, (ground(x, y) if z is None else z) + 60.0), unreal.Rotator())
    finish(point, "BotCover_" + label, high_tags("BotCover", label))
    counts["cover_points"] += 1


def roam_point(label, x, y, z=None):
    checks["points"].append({"name": "BotRoamPoint_" + label, "p": [x, y, ground(x, y) if z is None else z]})
    point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, (ground(x, y) if z is None else z) + 60.0), unreal.Rotator())
    finish(point, "BotRoamPoint_" + label, high_tags("BotRoamPoint", label))
    counts["roam_points"] += 1


def rot(x, y, yaw):
    return r1.rot(x, y, yaw)


# =====================================================================================================================
# Military kit: T-walls, Jersey barriers, sandbags, containers
# =====================================================================================================================

def twall_run(label, x0, y0, x1, y1, low=False, gaps=(), material=None):
    """A row of T-walls (segments every 1.5 m: a 2 cm joint to the eye, none in the collision) from (x0, y0) to (x1, y1), foot
    on the ground of each segment;
    gaps: (from, to) distances along the row left open. Each stretch between two gaps is filled exactly (segments
    stretched or squeezed by a few centimeters): an opening is exactly as wide as asked. Rows of whole segments centered
    on their stretch left openings up to 1.5 m wider, and diagonal lines of sight into the spawn areas with them."""
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 50:
        return
    dx, dy = (x1 - x0) / length, (y1 - y0) / length
    yaw = math.degrees(math.atan2(dy, dx))
    name = "SM_R4_TWallLow" if low else "SM_R4_TWall"
    stretches, pos = [], 0.0
    for (a, b) in sorted((max(0.0, a), min(length, b)) for a, b in gaps if b > 0.0 and a < length):
        if a - pos > 40.0:
            stretches.append((pos, a))
        pos = max(pos, b)
    if length - pos > 40.0:
        stretches.append((pos, length))
    k = 0
    for (a, b) in stretches:
        n = max(1, int(round((b - a) / 150.0)))
        step = (b - a) / n
        for j in range(n):
            s = a + step * (j + 0.5)
            x, y = x0 + dx * s, y0 + dy * s
            # foot on the lowest ground under the segment, a little sunk (sloped ground)
            gz = min(ground(x + dx * 75, y + dy * 75), ground(x - dx * 75, y - dy * 75), ground(x - dy * 60, y + dx * 60), ground(x + dy * 60, y - dx * 60)) - 6.0
            # 1 cm of overlap between the collisions of two segments: a line exactly in the joint plane went through
            spawn_pivot("%s_%02d" % (label, k), name, x, y, gz, yaw, scale=(step / 149.0, 1.0, 1.0), material=material)
            counts["twalls"] += 1
            k += 1
    return yaw


def jersey(label, x, y, yaw, tall=True):
    """Concrete barrier 3 m long: the tall one (1.37 m, hides a crouched player) or the Jersey (0.81 m, road dressing)"""
    return spawn_on_slope(label, "SM_R4_BarrierTall" if tall else "SM_R4_Jersey", x, y, yaw, 140.0, 3.0)


def sandbags(label, kind, x, y, yaw):
    """kind: Wall (1.37 m: hides a crouched player, a standing one shoots over it), WallCorner (L, 1.37 m), Chest (1.15 m),
    Corner (L, 1.15 m), Low (0.75 m). The last three are dressing: lower than a crouched player (120 cm)."""
    counts["sandbags"] += 1
    if "Corner" in kind:
        zs = [ground(x, y)] + [ground(x + d[0], y + d[1]) for d in (rot(140, 0, yaw), rot(0, -140, yaw), rot(85, -85, yaw))]
        gz = min(min(zs) + 9.0, max(zs)) - 4.0
        return spawn_pivot(label, "SM_R4_Sandbags" + kind, x, y, gz, yaw)
    return spawn_on_slope(label, "SM_R4_Sandbags" + kind, x, y, yaw, 95.0, 4.0)


CONTAINER_COLORS = ["Olive", "Sand", "Blue", "Red", "Gray"]


def container(label, x, y, yaw, color="Olive", tier=0, z=None):
    """A 20 ft container (Megascans scan, repainted by its material instance). tier 1: stacked on another one"""
    if z is None and tier > 0:
        sm = r1.mesh("MS:Container")
        (ox, oy), corners, zmin, zmax = r1.footprint(sm, (1, 1, 1), yaw)
        z = min(ground(x + c[0], y + c[1]) for c in corners[:4]) - 2.0 + 278.0 * tier
    a = place(label, "MS:Container", x, y, yaw, z=z, zoff=-2.0)
    set_mat(a, "MS:Container_" + color)
    counts["containers"] += 1
    return a


# =====================================================================================================================
# Concrete buildings: a local frame per building (u along its length, v along its depth, origin at the south-west
# corner of its outer walls), mirrored for the north half (sy = -1)
# =====================================================================================================================

class Frame:
    def __init__(self, ox, oy, yaw=0.0, sy=1.0):
        self.ox, self.oy, self.yaw, self.sy = ox, oy, yaw, sy

    def p(self, u, v):
        x, y = rot(u, v * self.sy, self.yaw)
        return self.ox + x, self.oy + y

    def d(self, du, dv):
        return rot(du, dv * self.sy, self.yaw)

    def yaw_of(self, du, dv):
        x, y = self.d(du, dv)
        return math.degrees(math.atan2(y, x))


T = 30.0            # wall thickness
STOREY = 340.0      # floor to floor
SLAB = 20.0         # floor slab
SILL, LINTEL, DOOR_TOP = 100.0, 210.0, 220.0
PARAPET = 75.0


def fbox(label, f, u0, v0, u1, v1, z0, z1, material, collide=True, shadow=True):
    """Box in the frame of a building"""
    ua, ub, va, vb = min(u0, u1), max(u0, u1), min(v0, v1), max(v0, v1)
    if ub - ua < 0.5 or vb - va < 0.5 or z1 - z0 < 0.5:
        return None
    x, y = f.p((ua + ub) * 0.5, (va + vb) * 0.5)
    return cube(label, x, y, z0, ub - ua, vb - va, z1 - z0, f.yaw_of(1.0, 0.0), material, collide, shadow)


def side_geometry(side, L, D):
    """(a, b, fixed, along_u, outward) of a side: the wall runs from a to b along u (S, N) or v (W, E)"""
    return {"S": (0.0, L, 0.0, True, -1.0), "N": (0.0, L, D, True, 1.0), "W": (T, D - T, 0.0, False, -1.0), "E": (T, D - T, L, False, 1.0)}[side]


def side_box(label, f, side, L, D, p0, p1, z0, z1, material, depth=T, offset=0.0, collide=True, shadow=True):
    """Box along a side, between p0 and p1 (along the side), from the outer face inward over depth (offset > 0: outward)"""
    a, b, fixed, along_u, outward = side_geometry(side, L, D)
    if along_u:
        if side == "S":
            va, vb = -offset, -offset + depth
        else:
            va, vb = D + offset - depth, D + offset
        return fbox(label, f, p0, va, p1, vb, z0, z1, material, collide, shadow)
    if side == "W":
        ua, ub = -offset, -offset + depth
    else:
        ua, ub = L + offset - depth, L + offset
    return fbox(label, f, ua, p0, ub, p1, z0, z1, material, collide, shadow)


def facade_piece(label, mesh_name, f, side, L, D, pos, z, scale=(1.0, 1.0, 1.0), offset=0.0, shadow=True):
    """A modelled facade piece on the outer face of a side, at pos along it. The pieces are modelled against the plane
    y = 0 and stand toward -Y once in the engine: their yaw is the direction the wall faces plus 90 degrees"""
    a, b, fixed, along_u, outward = side_geometry(side, L, D)
    lu, lv = (pos, fixed + outward * offset) if along_u else (fixed + outward * offset, pos)
    nu, nv = (0.0, outward) if along_u else (outward, 0.0)
    x, y = f.p(lu, lv)
    actor = spawn_pivot(label, mesh_name, x, y, z, f.yaw_of(nu, nv) + 90.0, scale, collide=False, shadow=shadow)
    if actor and WALL_LEVELS:
        comp = actor.static_mesh_component
        comp.set_default_custom_primitive_data_float(0, WALL_LEVELS[0])
        comp.set_default_custom_primitive_data_float(1, WALL_LEVELS[1])
    return actor


def glass_pane(label, size, sx, f, side, L, D, pos, z):
    """Lot 22: the panes of a window (AShooterGlassPane), in the frame of the modelled window. Two windows out of five
    still have their panes when the match starts, the others are already broken; none stops a bullet or a look"""
    a, b, fixed, along_u, outward = side_geometry(side, L, D)
    lu, lv = (pos, fixed) if along_u else (fixed, pos)
    nu, nv = (0.0, outward) if along_u else (outward, 0.0)
    x, y = f.p(lu, lv)
    actor = eas.spawn_actor_from_class(unreal.ShooterGlassPane, unreal.Vector(x, y, z), unreal.Rotator(roll=0, pitch=0, yaw=f.yaw_of(nu, nv) + 90.0))
    if not actor:
        return None
    actor.set_actor_scale3d(unreal.Vector(sx, 1.0, 1.0))
    actor.set_meshes(r1.mesh("SM_R4_Panes_%d" % size), r1.mesh("SM_R4_PanesBroken_%d" % size))
    whole = (sum(ord(c) for c in label) * 7 + int(pos)) % 5 < 2
    actor.set_editor_property("start_broken", not whole)
    finish(actor, label)
    counts["panes"] += 1
    counts["panes_whole"] += 1 if whole else 0
    return actor


def kit_size(width, low, high):
    """Nearest modelled width (every 20 cm) and the scale that brings it to the width asked"""
    size = int(min(max(round(width / 20.0) * 20, low), high))
    return size, width / float(size)


def opening_record(name, f, side, L, D, mid, zc, kind, shot=False):
    a, b, fixed, along_u, outward = side_geometry(side, L, D)
    lu, lv = (mid, fixed) if along_u else (fixed, mid)
    nu, nv = (0.0, outward) if along_u else (outward, 0.0)
    ix, iy = f.p(lu - nu * 90.0, lv - nv * 90.0)
    ox, oy = f.p(lu + nu * 90.0, lv + nv * 90.0)
    checks["openings"].append({"name": name, "kind": kind, "inside": [ix, iy, zc], "outside": [ox, oy, zc], "shot": shot})


# Lot 23: the plaster of the rooms. Its tints, one per building (the name of the building chooses it), and the skin that
# carries it on the inner face of the outer walls and under the slabs. A building clad in sheet metal keeps its metal
# (the dark plaster of the Lot 22, Wall_Interior, is left out: the grime at the foot of its walls did not read)
INTERIOR_TINTS = ("Wall_Interior_Warm", "Wall_Interior_Green", "Wall_Interior_Gray")


def plaster_of(name, style):
    """The plaster of a building: style["skin"] when given, none for a clad building, else one of the tints that exist"""
    if "skin" in style:
        return style["skin"]
    if str(style["wall"]).startswith("WH:"):
        return None
    tints = [t for t in INTERIOR_TINTS if eal.does_asset_exist(KIT + "Materials/MI_R4_" + t)]
    if not tints:
        return None
    return tints[sum(ord(c) for c in name.split("_W")[0]) % len(tints)]


def wall_piece(label, f, side, L, D, p0, p1, z0, z1, wall, skin, floor=None):
    """Lot 23: a piece of an outer wall, and its plaster on the inside (1 cm, no collision). The plaster takes the floor
    of its storey as its ground (custom data of the wall material): the dirt at the foot of the walls runs along each
    floor, and not along the ground outside, under the floor of the upper storeys"""
    side_box(label, f, side, L, D, p0, p1, z0, z1, wall)
    if skin and floor is not None:
        actor = side_box(label + "_In", f, side, L, D, p0, p1, z0, z1, skin, depth=1.0, offset=-T, collide=False, shadow=False)
        if actor:
            comp = actor.static_mesh_component
            comp.set_default_custom_primitive_data_float(0, floor)
            comp.set_default_custom_primitive_data_float(1, floor + STOREY)
    elif skin:
        # no shadow: the wall behind it casts it (hundreds of plaster pieces in the shadow maps overflowed the marking
        # of the virtual shadow maps, a warning on screen inside the barracks)
        side_box(label + "_In", f, side, L, D, p0, p1, z0, z1, skin, depth=1.0, offset=-T, collide=False, shadow=False)


def wall_storey(name, f, side, L, D, z0, height, openings, style, storey, shots=()):
    """One storey of one side: wall pieces around the openings, frames, lintels, sills, door leaves"""
    a, b, fixed, along_u, outward = side_geometry(side, L, D)
    wall = style["wall"]
    skin = plaster_of(name, style)
    trim = style.get("trim", "Wall_Dark")
    frame = style.get("frame", "Metal_Frame")
    pos = a
    k = 0
    for (o0, o1, kind) in sorted(openings):
        top = DOOR_TOP if kind == "door" else (style.get("bay_top", 380.0) if kind == "bay" else LINTEL)
        bottom = 0.0 if kind in ("door", "bay") else SILL
        wall_piece("%s_%d" % (name, k), f, side, L, D, pos, o0, z0, z0 + height, wall, skin, floor=z0)
        k += 1
        if top < height:
            wall_piece("%s_%d" % (name, k), f, side, L, D, o0, o1, z0 + top, z0 + height, wall, skin, floor=z0)
            k += 1
        if bottom > 0:
            wall_piece("%s_%d" % (name, k), f, side, L, D, o0, o1, z0, z0 + bottom, wall, skin, floor=z0)
            k += 1
        mid = (o0 + o1) * 0.5
        if FACADE_KIT and kind == "window":
            # Lot 21: a modelled window (chamfered surround, sloped sill, steel frame set back, what is left of the glass)
            size, sx = kit_size(o1 - o0, 80, 240)
            facade_piece("%s_Window%d" % (name, k), "SM_R4_Window_%d" % size, f, side, L, D, mid, z0 + SILL, (sx, 1.0, 1.0))
            if GLASS_KIT:
                glass_pane("%s_Glass%d" % (name, k), size, sx, f, side, L, D, mid, z0 + SILL)
        elif FACADE_KIT and kind == "door":
            size, sx = kit_size(o1 - o0, 100, 240)
            facade_piece("%s_DoorFrame%d" % (name, k), "SM_R4_DoorFrame_%d" % size, f, side, L, D, mid, z0, (sx, 1.0, 1.0))
        else:
            # trims: lintel band over the opening (proud 3 cm), sill (proud 5 cm), metal frame in the reveal
            side_box("%s_Lintel%d" % (name, k), f, side, L, D, o0 - 15, o1 + 15, z0 + top, z0 + top + 18, trim, depth=T + 6, offset=3.0)
            if kind == "window":
                side_box("%s_Sill%d" % (name, k), f, side, L, D, o0 - 8, o1 + 8, z0 + bottom - 6, z0 + bottom, trim, depth=T + 10, offset=5.0)
            for (fa, fb) in ((o0, o0 + 5), (o1 - 5, o1)):
                side_box("%s_Jamb%d_%d" % (name, k, int(fa)), f, side, L, D, fa, fb, z0 + bottom, z0 + top, frame, depth=12, offset=-9.0, collide=False)
            side_box("%s_Head%d" % (name, k), f, side, L, D, o0, o1, z0 + top - 5, z0 + top, frame, depth=12, offset=-9.0, collide=False)
        zc = z0 + (110.0 if kind in ("door", "bay") else (SILL + LINTEL) * 0.5)
        oname = "%s_%s_%d" % (name, kind, int(mid))
        opening_record(oname, f, side, L, D, mid, zc, "door" if kind == "bay" else kind, shot=(mid in shots))
        if kind in ("door", "bay"):
            counts["doors"] += 1
        else:
            counts["windows"] += 1
        # open steel door leaf against the inside of the wall, hinged on the jamb (credible, never in the way)
        # Lot 24, cycle 21: its paint from the style (leaf_paint), the frame steel otherwise: in the shops of Varnovo the
        # near black leaf filled half the picture while the player went through the door (film_towndom_g, 111.5 s)
        # Lot 24, cycle 38: the leaf lay from the jamb across the opening, 92 cm of it, without collision: the players walked
        # and shot through it, and the view of one in the doorway was a dark panel (rev42_6 at R4, 20 s). It lies against
        # the wall beside the door, 8 cm from the opening, on the side of its hinge when the wall there is long enough,
        # else on the other side, else there is none. fix_door_leaves.py then checks the furniture, the hung items and the
        # partitions after a full build (it moved or removed the leaves of the maps in place)
        leaf_paint = style.get("leaf_paint", frame)
        if kind == "door" and style.get("leaves", True) and (int(mid) // 10) % 2 == 0:
            later = [s0 for (s0, s1, kd) in sorted(openings) if s0 >= o1]
            wall_start = pos + (T if along_u and pos == a else 0.0)
            wall_end = (min(later) if later else b) - (T if along_u and not later else 0.0)
            h0 = o0 - 100.0 if o0 - wall_start >= 104.0 else (o1 + 8.0 if wall_end - o1 >= 104.0 else None)
            if h0 is not None and along_u:
                vv = (T + 3) if side == "S" else (D - T - 3)
                fbox("%s_Leaf%d" % (name, k), f, h0, vv - 2 if side == "N" else vv, h0 + 92, vv + 2 if side == "S" else vv, z0 + 2, z0 + 212, leaf_paint, collide=False)
            elif h0 is not None:
                uu = (T + 3) if side == "W" else (L - T - 3)
                fbox("%s_Leaf%d" % (name, k), f, uu - 2 if side == "E" else uu, h0, uu + 2 if side == "W" else uu, h0 + 92, z0 + 2, z0 + 212, leaf_paint, collide=False)
        pos = o1
    wall_piece("%s_%d" % (name, k), f, side, L, D, pos, b, z0, z0 + height, wall, skin, floor=z0)


def footprint_ground(f, L, D):
    zs = [ground(*f.p(u, v)) for u in (0.0, L * 0.25, L * 0.5, L * 0.75, L) for v in (0.0, D * 0.5, D)]
    return min(zs), max(zs)


def stair_flight(label, f, u_base, v_center, du, dv, z_bottom, z_top, kind="SM_Stair340", material=None):
    """Concrete staircase (kit, ramp collision): first step at (u_base, v_center) on z_bottom, climbing along (du, dv) to
    z_top, scaled in height and run together. Returns the local point just past its top step."""
    rise0, run0 = {"SM_Stair340": (340.0, 504.0), "SM_Stair170": (170.0, 252.0)}[kind]
    s = (z_top - z_bottom) / rise0
    run = run0 * s
    x, y = f.p(u_base, v_center)
    spawn_pivot(label, "SM_R4_" + kind[3:], x, y, z_bottom - 1.0, f.yaw_of(du, dv), (s, 1.0, s), material=material)
    counts["stairs"] += 1
    top = (u_base + du * (run + 60.0), v_center + dv * (run + 60.0))
    bottom = (u_base - du * 60.0, v_center - dv * 60.0)
    tx, ty = f.p(*top)
    bx, by = f.p(*bottom)
    checks["stairs"].append({"name": label, "top": [tx, ty, z_top], "bottom": [bx, by, z_bottom], "scale": round(s, 3)})
    return top, run


def stair_to_ground(label, f, u_top, v_top, du, dv, z_top, kind="SM_Stair170"):
    """Outside steps arriving at (u_top, v_top) on z_top, climbing along (du, dv), the foot on the real ground"""
    rise0, run0 = {"SM_Stair340": (340.0, 504.0), "SM_Stair170": (170.0, 252.0)}[kind]
    run = run0
    z_b = z_top - rise0
    for _ in range(5):
        z_b = ground(*f.p(u_top - du * run, v_top - dv * run))
        run = run0 * (z_top - z_b) / rise0
    if z_top - z_b < 25.0:
        return None
    return stair_flight(label, f, u_top - du * run, v_top - dv * run, du, dv, z_b, z_top, kind)


def rail(label, f, u0, v0, u1, v1, z, material="Metal_Frame"):
    """Steel railing (top rail at 105 cm, mid rail, posts every 1.2 m): boxes, collision on (the player leans on it)"""
    length = math.hypot(u1 - u0, v1 - v0)
    if length < 30:
        return
    du, dv = (u1 - u0) / length, (v1 - v0) / length
    nu, nv = -dv * 2.5, du * 2.5
    fbox(label + "_Top", f, min(u0, u1) + nu * 0 - (2.5 if du == 0 else 0), min(v0, v1) - (2.5 if dv == 0 else 0),
         max(u0, u1) + (2.5 if du == 0 else 0), max(v0, v1) + (2.5 if dv == 0 else 0), z + 100, z + 106, material)
    fbox(label + "_Mid", f, min(u0, u1) - (1.5 if du == 0 else 0), min(v0, v1) - (1.5 if dv == 0 else 0),
         max(u0, u1) + (1.5 if du == 0 else 0), max(v0, v1) + (1.5 if dv == 0 else 0), z + 50, z + 54, material, collide=False)
    n = max(1, int(length // 120))
    for k in range(n + 1):
        pu, pv = u0 + du * length * k / n, v0 + dv * length * k / n
        fbox("%s_Post%d" % (label, k), f, pu - 2.5, pv - 2.5, pu + 2.5, pv + 2.5, z, z + 100, material, collide=(k in (0, n)))


def flight_of(stair, s):
    """Lot 24: stair is one flight (u_base, v_center, du, dv) repeated from every storey to the next (stacked in the same
    well: fine for two storeys), or a list of flights, the one of storey s leading to storey s + 1 (a building of three
    storeys: a second flight stacked over the first one closed the head room of the first)"""
    if not stair:
        return None
    return stair[min(s, len(stair) - 1)] if isinstance(stair, list) else stair


def keep_out_zones(L, D, storeys, openings, partitions, stair):
    """Local zones (u0, v0, u1, v1, storey, name) the furniture must leave free: 1.1 m inside each door, 1.3 m inside each
    window (the player stands and moves at it), 1 m on both sides of the inner doorways, the staircase with its foot and
    its landing"""
    zones = []
    for (s, side), ops in openings.items():
        for (o0, o1, kind) in ops:
            inner = T + (110.0 if kind in ("door", "bay") else 130.0)
            zone = {"S": (o0, T, o1, inner), "N": (o0, D - inner, o1, D - T), "W": (T, o0, inner, o1), "E": (L - inner, o0, L - T, o1)}[side]
            zones.append(zone + (s, "%s%d_%s_%d" % (side, s, kind, int((o0 + o1) * 0.5))))
    for (u0, v0, u1, v1, doorways) in partitions:
        for (d0, d1) in doorways:
            for s in range(storeys):
                zones.append(((d0, v0 - 100.0, d1, v0 + 100.0) if abs(v1 - v0) < 1.0 else (u0 - 100.0, d0, u0 + 100.0, d1)) + (s, "inner_door_%d" % int((d0 + d1) * 0.5)))
    if stair:
        for s in range(storeys - 1):
            ub, vc, du, dv = flight_of(stair, s)
            if du:
                lo, hi = sorted((ub - du * 130.0, ub + du * 509.0))
                zones.append((lo, vc - 75.0, hi, vc + 75.0, s, "stair"))
                lo, hi = sorted((ub - du * 130.0, ub + du * 30.0))
                zones.append((lo, min(vc - 75.0, vc + (225.0 if vc < D * 0.5 else -225.0)), hi, max(vc + 75.0, vc + (225.0 if vc < D * 0.5 else -225.0)), s, "stair_foot"))
                lo, hi = sorted((ub - du * 10.0, ub + du * 740.0))
                zones.append((lo, vc - 75.0, hi, vc + 190.0, s + 1, "stair_landing"))
            else:
                lo, hi = sorted((vc - dv * 130.0, vc + dv * 509.0))
                zones.append((ub - 75.0, lo, ub + 75.0, hi, s, "stair"))
                lo, hi = sorted((vc - dv * 10.0, vc + dv * 740.0))
                zones.append((ub - 75.0, lo, ub + 190.0, hi, s + 1, "stair_landing"))
    return zones


def furniture_clashes(name, label, mesh_name, yaw_world, u, v, storey, zones, L, D):
    """Logs the keep-out zones and the walls a piece of furniture (centered on u, v) overlaps. Buildings are axis aligned."""
    sm = r1.mesh(mesh_name)
    if sm is None:
        return
    (ox, oy), corners, zmin, zmax = r1.footprint(sm, (1, 1, 1), yaw_world)
    hu = max(abs(c[0] - ox) for c in corners[:4])
    hv = max(abs(c[1] - oy) for c in corners[:4])
    found = [z[5] for z in zones if z[4] == storey and u - hu < z[2] - 2.0 and u + hu > z[0] + 2.0 and v - hv < z[3] - 2.0 and v + hv > z[1] + 2.0]
    if u - hu < T - 1.0 or u + hu > L - T + 1.0 or v - hv < T - 1.0 or v + hv > D - T + 1.0:
        found.append("outer_wall")
    for zone in found:
        checks["clashes"].append({"building": name, "item": label, "mesh": mesh_name, "zone": zone})
        log("INTERIOR CLASH %s %s (%s, %.0f x %.0f cm at %.0f, %.0f, storey %d) overlaps %s" % (name, label, mesh_name, hu * 2, hv * 2, u, v, storey, zone))


FACING = {"N": (0.0, 1.0), "S": (0.0, -1.0), "E": (1.0, 0.0), "W": (-1.0, 0.0)}


def furnish_building(name, f, L, D, floors, zones, furnish, wall_items):
    """Lot 22: the furniture of the kit. furnish: [(mesh, u, v, facing, storey, lift)], the middle of the piece on (u, v),
    its front toward the side it faces (N, S, E, W of the building), lift cm above the floor (what stands on a table).
    wall_items: [(mesh, u, v, facing, storey)] hung on a wall, their back on (u, v). The pieces are modelled with their
    front toward +Y: the yaw is the direction they face minus a quarter turn, right in the mirrored buildings too"""
    for k, (mesh_name, u, v, facing, storey, lift) in enumerate(furnish):
        x, y = f.p(u, v)
        yaw = f.yaw_of(*FACING[facing]) - 90.0
        z = floors[min(storey, len(floors) - 1)] + lift
        a = place("%s_Fu_%d" % (name, k), mesh_name, x, y, yaw, z=z, collide=(lift == 0.0 and mesh_name not in ("SM_R4_CableRun", "SM_R4_FoldingChair")), shadow=(lift == 0.0))
        if a:
            counts["furniture"] += 1
        if lift == 0.0:
            furniture_clashes(name, "Fu_%d" % k, mesh_name, yaw, u, v, storey, zones, L, D)
    for k, (mesh_name, u, v, facing, storey) in enumerate(wall_items):
        x, y = f.p(u, v)
        a = spawn_pivot("%s_Wi_%d" % (name, k), mesh_name, x, y, floors[min(storey, len(floors) - 1)], f.yaw_of(*FACING[facing]) - 90.0, collide=False, shadow=False)
        if a:
            counts["furniture"] += 1


def concrete_building(name, f, L, D, storeys, openings, style, stair=None, partitions=(), interior=(), steps=(), shots=(), roof_items=(), power=None,
                      furnish=(), wall_items=(), floor_decals=None):
    """A concrete building of L x D cm. openings: {(storey, side): [(start, end, kind)]}, kind door | window | bay.
    floor_decals: marks on each floor (debris, papers, a crack, a stain); None keeps two, three past 10 m (Lot 24, Varnovo
    asks for more: its rooms were bare).
    stair: (u_base, v_center, du, dv): inner staircase from each floor to the next, the upper slab leaves its well open
    with railings. partitions: [(u0, v0, u1, v1, [(start, end)] doorways)] inner walls on every storey. interior: [(mesh,
    u, v, yaw, storey)]. steps: [(side, position)] outside steps up to a door of a raised floor. Returns the floor levels."""
    folder("R4_40_Buildings/" + name)
    OCCUPIED.clear()
    gmin, gmax = footprint_ground(f, L, D)
    # the floor over the highest ground of the footprint: no terrain through the floor (outside steps when needed)
    zf = gmax + 8.0
    WALL_LEVELS[:] = [(gmin + gmax) * 0.5, zf + storeys * STOREY + PARAPET + 6.0]
    # foundation: from under the lowest ground to the ground floor (sloped ground: a visible concrete plinth)
    # flush with the plinth band above it (3 cm proud of the walls): a 3 cm ledge between them drew a broken light line
    fbox(name + "_Foundation", f, -3, -3, L + 3, D + 3, gmin - 40.0, zf, style.get("plinth", "Wall_Dark"))
    floors = [zf]
    for s in range(storeys):
        z0 = zf + s * STOREY
        for side in ("S", "N", "W", "E"):
            wall_storey("%s_W%d%s" % (name, s, side), f, side, L, D, z0, STOREY, openings.get((s, side), []), style, s, shots)
        # plinth band at the foot of the walls (ground floor), proud 3 cm
        if s == 0:
            for side in ("S", "N", "W", "E"):
                a, b, fixed, along_u, outward = side_geometry(side, L, D)
                cuts = sorted([(o0, o1) for (o0, o1, kind) in openings.get((0, side), []) if kind in ("door", "bay")])
                pos = a - (T if not along_u else 0)
                end = b + (T if not along_u else 0)
                for (o0, o1) in cuts + [(end, end)]:
                    band = side_box("%s_Band%s_%d" % (name, side, int(pos)), f, side, L, D, pos, o0, zf, zf + 45, style.get("band", "Wall_Dark"), depth=T + 6, offset=3.0)
                    # Lot 24, cycle 41: 45 cm high and 3 cm proud, the band was a step the characters climbed when they
                    # pushed into a wall, 25 cm up on its edge (fix_bands.py)
                    if band:
                        band.static_mesh_component.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
                    pos = o1
            # band between the storeys (slab edge)
        if s > 0:
            for side in ("S", "N", "W", "E"):
                a, b, fixed, along_u, outward = side_geometry(side, L, D)
                side_box("%s_SlabEdge%d%s" % (name, s, side), f, side, L, D, a - (0 if along_u else T), b + (0 if along_u else T), z0 - 22, z0 + 2,
                         style.get("band", "Wall_Dark"), depth=T + 4, offset=2.0, collide=False)
        # Lot 23: the inner walls in the plaster of the building
        partition_mat = plaster_of(name, style) or style.get("inner", "Wall_Interior")
        for (u0, v0, u1, v1, doorways) in partitions:
            along_u = abs(v1 - v0) < 1.0
            p_a, p_b = (min(u0, u1), max(u0, u1)) if along_u else (min(v0, v1), max(v0, v1))
            pos = p_a
            for k, (d0, d1) in enumerate(sorted(doorways) + [(p_b, p_b)]):
                if along_u:
                    fbox("%s_Part%d_%d" % (name, s, k), f, pos, v0 - 10, d0, v0 + 10, z0, z0 + STOREY - SLAB, partition_mat)
                    if d1 > d0 and d0 < p_b:
                        fbox("%s_PartHead%d_%d" % (name, s, k), f, d0, v0 - 10, d1, v0 + 10, z0 + DOOR_TOP, z0 + STOREY - SLAB, partition_mat)
                else:
                    fbox("%s_Part%d_%d" % (name, s, k), f, u0 - 10, pos, u0 + 10, d0, z0, z0 + STOREY - SLAB, partition_mat)
                    if d1 > d0 and d0 < p_b:
                        fbox("%s_PartHead%d_%d" % (name, s, k), f, u0 - 10, d0, u0 + 10, d1, z0 + DOOR_TOP, z0 + STOREY - SLAB, partition_mat)
                if d1 > d0 and d0 < p_b:
                    mid = (d0 + d1) * 0.5
                    pu, pv = (mid, v0) if along_u else (u0, mid)
                    nu, nv = (0.0, 1.0) if along_u else (1.0, 0.0)
                    ax, ay = f.p(pu - nu * 80, pv - nv * 80)
                    bx, by = f.p(pu + nu * 80, pv + nv * 80)
                    checks["openings"].append({"name": "%s_Part%d_door_%d" % (name, s, int(mid)), "kind": "door", "inside": [ax, ay, z0 + 110], "outside": [bx, by, z0 + 110]})
                pos = d1
        if s < storeys - 1:
            z_top = z0 + STOREY
            if stair:
                ub, vc, du, dv = flight_of(stair, s)
                run = 504.0 * (z_top - z0) / 340.0
                if du:
                    wu0, wu1 = sorted((ub - 10.0 * du, ub + du * (run + 5.0)))
                    wv0, wv1 = vc - 75.0, vc + 75.0
                else:
                    wv0, wv1 = sorted((vc - 10.0 * dv, vc + dv * (run + 5.0)))
                    wu0, wu1 = ub - 75.0, ub + 75.0
                for k, (a0, b0, a1, b1) in enumerate(((T, T, L - T, wv0), (T, wv1, L - T, D - T), (T, wv0, wu0, wv1), (wu1, wv0, L - T, wv1))):
                    a = fbox("%s_Floor%d_%d" % (name, s + 1, k), f, a0, b0, a1, b1, z_top - SLAB, z_top, style.get("floor", "WH:Concrete_Floor"))
                    tag(a, "SF_NoSpawn")
                stair_flight("%s_Stair%d" % (name, s), f, ub, vc, du, dv, z0, z_top, material=style.get("stair_mat"))
                # railings on the open sides of the well (not on the arrival side)
                if du:
                    back = wu0 if du > 0 else wu1
                    for (va, nm) in ((wv0, "A"), (wv1, "B")):
                        if T + 20 < va < D - T - 20:
                            rail("%s_WellRail%d%s" % (name, s, nm), f, wu0, va, wu1, va, z_top)
                    if T + 20 < back < L - T - 20:
                        rail("%s_WellRail%dC" % (name, s), f, back, wv0, back, wv1, z_top)
                else:
                    back = wv0 if dv > 0 else wv1
                    for (ua, nm) in ((wu0, "A"), (wu1, "B")):
                        if T + 20 < ua < L - T - 20:
                            rail("%s_WellRail%d%s" % (name, s, nm), f, ua, wv0, ua, wv1, z_top)
                    if T + 20 < back < D - T - 20:
                        rail("%s_WellRail%dC" % (name, s), f, wu0, back, wu1, back, z_top)
            else:
                tag(fbox("%s_Floor%d" % (name, s + 1), f, T, T, L - T, D - T, z_top - SLAB, z_top, style.get("floor", "WH:Concrete_Floor")), "SF_NoSpawn")
            floors.append(z_top)
        counts["storeys"] += 1
    z_roof = zf + storeys * STOREY
    tag(fbox(name + "_Roof", f, T, T, L - T, D - T, z_roof - SLAB, z_roof, style.get("roof", "Wall_Dark")), "SF_NoSpawn")
    # parapet and its coping
    for side in ("S", "N", "W", "E"):
        a, b, fixed, along_u, outward = side_geometry(side, L, D)
        side_box("%s_Parapet%s" % (name, side), f, side, L, D, a, b, z_roof, z_roof + PARAPET, style["wall"])
        if FACADE_KIT:
            # Lot 21: cornice with an overhang and a drip. The south and north ones run past the corners, the others
            # butt against them
            if along_u:
                facade_piece("%s_Cornice%s" % (name, side), "SM_R4_Cornice", f, side, L, D, L * 0.5, z_roof + PARAPET, ((L + 19.0) / 100.0, 1.0, 1.0))
            else:
                facade_piece("%s_Cornice%s" % (name, side), "SM_R4_Cornice", f, side, L, D, D * 0.5, z_roof + PARAPET, ((D - 67.0) / 100.0, 1.0, 1.0))
        else:
            side_box("%s_Coping%s" % (name, side), f, side, L, D, a - (4 if along_u else T + 4), b + (4 if along_u else T + 4), z_roof + PARAPET, z_roof + PARAPET + 6,
                     style.get("trim", "Wall_Dark"), depth=T + 8, offset=4.0, collide=False)
    if FACADE_KIT:
        facade_details(name, f, L, D, zf, gmin, storeys, openings, style, stair, z_roof)
    zones = keep_out_zones(L, D, storeys, openings, partitions, stair)
    for k, (mesh_name, u, v, yaw, storey, mat_name) in enumerate([(i + (None,))[:6] if len(i) == 5 else i for i in interior]):
        x, y = f.p(u, v)
        if mesh_name == "crates":
            # ammunition crates stacked (the last field is the layout): checked as one crate footprint per row
            crates("%s_In_%d" % (name, k), x, y, f.yaw_of(*rot(1.0, 0.0, yaw)), mat_name, z=floors[min(storey, len(floors) - 1)])
            for i in range(mat_name[0]):
                du, dv = rot((i - (mat_name[0] - 1) * 0.5) * 46.0, 0.0, yaw + 90.0)
                furniture_clashes(name, "In_%d" % k, "SM_R4_AmmoCrate", f.yaw_of(*rot(1.0, 0.0, yaw)), u + du, v + dv * f.sy, storey, zones, L, D)
            continue
        a = place("%s_In_%d" % (name, k), mesh_name, x, y, f.yaw_of(*rot(1.0, 0.0, yaw)), z=floors[min(storey, len(floors) - 1)])
        furniture_clashes(name, "In_%d" % k, mesh_name, f.yaw_of(*rot(1.0, 0.0, yaw)), u, v, storey, zones, L, D)
        if mat_name:
            set_mat(a, mat_name)
    for k, (mesh_name, u, v, yaw) in enumerate(roof_items):
        x, y = f.p(u, v)
        place("%s_Roof_%d" % (name, k), mesh_name, x, y, f.yaw_of(*rot(1.0, 0.0, yaw)), z=z_roof, collide=False)
    if RELIEF_KIT:
        furnish_building(name, f, L, D, floors, zones, furnish, wall_items)
        # Lot 22: the inner faces of the outer walls, away from what furnishes the rooms
        items = [(it[0], it[1], it[2], it[4]) for it in interior] + [(it[0], it[1], it[2], it[4]) for it in furnish] + [("Wall:" + it[0], it[1], it[2], it[4]) for it in wall_items]
        interior_wear(name, f, L, D, zf, openings, style, storeys, items)
    # what lies on the floors: debris, a crack, papers, a stain (two per storey, never the same place twice)
    floor_rng = random.Random(sum(ord(c) for c in name))
    kinds = ["Debris_A", "Debris_B", "Crack", "Papers", "ConcretePatch", "Trash", "Grime"]
    for s_, z in enumerate(floors):
        for j in range((2 if L < 1000 else 3) if floor_decals is None else floor_decals):
            u, v = floor_rng.uniform(140.0, L - 140.0), floor_rng.uniform(220.0, D - 140.0)
            x, y = f.p(u, v)
            size = floor_rng.uniform(55.0, 95.0)
            decal_at("%s_FloorDecal_%d_%d" % (name, s_, j), KIT + "Materials/Decals/MI_R4_Decal_" + kinds[(s_ * 3 + j + len(name)) % len(kinds)],
                     x, y, z + 12.0, size, size, yaw=floor_rng.uniform(0.0, 360.0), depth=24.0)
    # outside steps: every ground floor door whose threshold is more than 25 cm above the ground outside gets some
    steps = list(steps)
    for side in ("S", "N", "W", "E"):
        a, b, fixed, along_u, outward = side_geometry(side, L, D)
        for (o0, o1, kind) in openings.get((0, side), []):
            if kind not in ("door", "bay") or any(sd == side and o0 <= pos <= o1 for (sd, pos) in steps):
                continue
            mid = (o0 + o1) * 0.5
            lu, lv = (mid, fixed) if along_u else (fixed, mid)
            nu, nv = (0.0, outward) if along_u else (outward, 0.0)
            if zf - ground(*f.p(lu + nu * 150.0, lv + nv * 150.0)) > 25.0:
                steps.append((side, mid))
    for k, (side, pos) in enumerate(steps):
        a, b, fixed, along_u, outward = side_geometry(side, L, D)
        if along_u:
            stair_to_ground("%s_Steps_%d" % (name, k), f, pos, fixed + outward * 4.0, 0.0, -outward, zf, "SM_Stair170")
        else:
            stair_to_ground("%s_Steps_%d" % (name, k), f, fixed + outward * 4.0, pos, -outward, 0.0, zf, "SM_Stair170")
    # Lot 23: the well of the stair (as concrete_building opens it), and the middle of the widest band of floor beside
    # it. A stair in the middle of a building (the command post) had the fixtures of the ground floor hanging in its well
    # and the point of the floor check under its flight
    def well_of(s):
        """The well over storey s (None on the last one) and the middle of the widest band of floor beside it"""
        if not stair or s >= storeys - 1:
            return None, D * 0.5
        ub, vc, du, dv = flight_of(stair, s)
        run = 504.0
        if du:
            wu0, wu1 = sorted((ub - 10.0 * du, ub + du * (run + 5.0)))
            wv0, wv1 = vc - 75.0, vc + 75.0
        else:
            wv0, wv1 = sorted((vc - 10.0 * dv, vc + dv * (run + 5.0)))
            wu0, wu1 = ub - 75.0, ub + 75.0
        box, fv = (wu0 - 40.0, wu1 + 40.0, wv0 - 40.0, wv1 + 40.0), D * 0.5
        if wv0 - 40.0 < D * 0.5 < wv1 + 40.0:
            fv = (T + wv0) * 0.5 if wv0 - T > D - T - wv1 else (wv1 + D - T) * 0.5
        return box, fv

    def in_well(u, v, box):
        return box is not None and box[0] < u < box[1] and box[2] < v < box[3]

    # interior lights (no shadows: cheap), fluorescent fixtures on the ceiling
    # Lot 24, cycle 20: two fixtures along v when only that side is long (the shops of Varnovo, 7.5 by 15 m: with one
    # fixture in the middle, their ends were 6.7 m from it, at the edge of its reach, and near black in the films)
    if L > 900 or D <= 900:
        fixtures = [(uu, D * 0.5) for uu in ((L * 0.3, L * 0.7) if L > 900 else (L * 0.5,))]
    else:
        fixtures = [(L * 0.5, D * 0.25), (L * 0.5, D * 0.75)]
    for s, z in enumerate(floors):
        well_box, free_v = well_of(s)
        for k, (uu, vv) in enumerate(fixtures):
            x, y = f.p(uu, free_v if in_well(uu, vv, well_box) else vv)
            place("%s_Fluo_%d_%d" % (name, s, k), "WH:FluorescentFixture", x, y, f.yaw_of(1, 0), z=z + STOREY - SLAB - 12, collide=False, shadow=False)
            color = lc(*style.get("lamp_color", (0.86, 0.93, 1.0)))
            lamp_light("spot", "%s_Light_%d_%d" % (name, s, k), x, y, z + STOREY - SLAB - 24, style.get("lamp_cd", 45.0) * (1.0 if s == 0 else 0.8), color,
                       820.0 if s == 0 else 680.0, shadows=(s == 0), pitch=-90.0, cone=(28.0, 80.0), draw_distance=5500.0)
            # the tube itself and the light it throws on the walls: a point light under the fixture (the spot only lights
            # down). Lot 21: lower and stronger (it was 3.5 cd at 34 cm of the ceiling): the upper rooms of the crusher house,
            # of the tower and the garage stayed nearly black around their lit floor
            lamp_light("point", "%s_Glow_%d_%d" % (name, s, k), x, y, z + STOREY - SLAB - 85, 11.0, color, 680.0, draw_distance=3500.0)
    for s, z in enumerate(floors):
        well_box, free_v = well_of(0)
        x, y = f.p(L * 0.5, (free_v if in_well(L * 0.5, D * 0.5, well_box) else D * 0.5) if s == 0 else D - 120.0)
        if stair and s > 0:
            # an upper floor point away from the well (the one of the flight arriving on it)
            ub, vc, du, dv = flight_of(stair, s - 1)
            x, y = f.p(L * 0.5 if dv else (L - 150.0 if du < 0 or ub < L * 0.5 else 150.0), D - 120.0 if vc < D * 0.5 else 120.0)
        checks["floors"].append({"name": "%s_Floor%d" % (name, s), "point": [x, y, z]})
    if power:
        for k, (u, v) in enumerate(power):
            x, y = f.p(u, v)
            checks["power"].append({"name": "%s_%d" % (name, k), "point": [x, y, floors[-1]], "side": "S" if f.sy > 0 else "N"})
    dress_building(name, f, L, D, zf, openings, style, z_roof)
    WALL_LEVELS[:] = []
    counts["buildings"] += 1
    FLOORS[name] = floors
    log("Building %s: floors %s (ground %.0f..%.0f)" % (name, ["%.0f" % z for z in floors], gmin, gmax))
    return floors


def facade_details(name, f, L, D, zf, gmin, storeys, openings, style, stair, z_roof):
    """Lot 21: what takes the box out of a generated building. Outside: a chamfered band up each corner, ribs on the
    stretches of the south and north walls that are blind on every storey. Inside: concrete beams under each slab, a run
    of pipes along a wall. None of it has a collision."""
    height = z_roof + PARAPET - (gmin - 20.0)
    # corners: the band is modelled around a corner whose faces look toward +X and -Y
    for j, (u, v, nu, nv, mu, mv) in enumerate(((0.0, 0.0, -1.0, 0.0, 0.0, -1.0), (L, 0.0, 1.0, 0.0, 0.0, -1.0), (L, D, 1.0, 0.0, 0.0, 1.0), (0.0, D, -1.0, 0.0, 0.0, 1.0))):
        x, y = f.p(u, v)
        a_yaw, b_yaw = f.yaw_of(nu, nv), f.yaw_of(mu, mv)
        # local +X goes on the face from which the other one is a quarter turn clockwise (local -Y)
        turn = (b_yaw - a_yaw + 540.0) % 360.0 - 180.0
        yaw = a_yaw if abs(turn + 90.0) < 1.0 else b_yaw
        actor = spawn_pivot("%s_CornerBand_%d" % (name, j), "SM_R4_CornerTrim", x, y, gmin - 20.0, yaw, (1.0, 1.0, height / 100.0), collide=False)
        if actor and style.get("corner_mat"):
            set_mat(actor, style["corner_mat"])
    # ribs: stretches blind from the ground to the roof, on the south and north walls (the others carry the conduits and
    # the air conditioning)
    for side in ("S", "N"):
        a, b, fixed, along_u, outward = side_geometry(side, L, D)
        blocked = sorted((o0 - 130.0, o1 + 130.0) for s_ in range(storeys) for (o0, o1, kd) in openings.get((s_, side), []))
        pos = a + 60.0
        spans = []
        for (o0, o1) in blocked + [(b - 60.0, b - 60.0)]:
            if o0 - pos >= 300.0:
                spans.append((pos, o0))
            pos = max(pos, o1)
        for j, (p0, p1) in enumerate(spans):
            # two ribs on a long stretch, away from its middle (where a sign may hang)
            for i, share in enumerate((0.22, 0.78) if p1 - p0 >= 480.0 else (0.22,)):
                facade_piece("%s_Rib%s_%d_%d" % (name, side, j, i), "SM_R4_Pilaster", f, side, L, D, p0 + (p1 - p0) * share, zf + 45.0, (1.0, 1.0, (z_roof - zf - 45.0) / 100.0))
                for s_ in range(storeys):
                    occupy(side, s_, p0 + (p1 - p0) * share - 30.0, p0 + (p1 - p0) * share + 30.0)
            # the site pass may lean a scaffold (long stretch of a building of two storeys) or a heap against the middle
            mid = (p0 + p1) * 0.5
            lu, lv = (mid, fixed) if along_u else (fixed, mid)
            nu, nv = (0.0, outward) if along_u else (outward, 0.0)
            x, y = f.p(lu, lv)
            ox, oy = f.d(nu, nv)
            entry = {"name": "%s_%s_%d" % (name, side, j), "x": x, "y": y, "out": (ox, oy), "z": zf, "span": p1 - p0}
            if storeys >= 2 and p1 - p0 >= 470.0:
                SITE["scaffolds"].append(entry)
                for s_ in range(storeys):
                    occupy(side, s_, mid - 240.0, mid + 240.0)
            else:
                SITE["heaps"].append(entry)
                occupy(side, 0, mid - 140.0, mid + 140.0, 0.0, 130.0)
    # inside: beams across the short way of the building, under each slab, away from the stair well and the lamps
    def well_for(s_):
        if not stair:
            return None
        ub, vc, du, dv = flight_of(stair, s_)
        run = 504.0
        return (min(ub - 40.0 * du, ub + du * (run + 40.0)) if du else ub - 110.0, max(ub - 40.0 * du, ub + du * (run + 40.0)) if du else ub + 110.0,
                min(vc - 40.0 * dv, vc + dv * (run + 40.0)) if dv else vc - 110.0, max(vc - 40.0 * dv, vc + dv * (run + 40.0)) if dv else vc + 110.0)
    lamps = [L * 0.3, L * 0.7] if L > 900 else [L * 0.5]
    count = max(1, int(round((L - 2 * T) / 280.0)))
    for s_ in range(storeys):
        well = well_for(s_)
        z_under = zf + (s_ + 1) * STOREY - SLAB
        for i in range(1, count):
            u = T + (L - 2 * T) * i / count
            if any(abs(u - lu) < 70.0 for lu in lamps):
                continue
            # under an open well (every storey but the last) the beam would hang in the opening
            if well and s_ < storeys - 1 and well[0] - 20.0 < u < well[1] + 20.0:
                continue
            x, y = f.p(u, D * 0.5)
            spawn_pivot("%s_Beam_%d_%d" % (name, s_, i), "SM_R4_CeilingBeam", x, y, z_under, f.yaw_of(0.0, 1.0), ((D - 2 * T) / 100.0, 1.0, 1.0), collide=False, shadow=False)
        # Lot 23: the ceiling. Its plaster under the slab (around the well of the stair), a duct of the air along the
        # building, its hangers, a cable tray along the north wall, and a stain
        skin = plaster_of(name, style)
        open_well = well if (well and s_ < storeys - 1) else None
        rects = [(T, T, L - T, D - T)]
        if open_well:
            wu0, wu1, wv0, wv1 = open_well
            rects = [(T, T, L - T, wv0), (T, wv1, L - T, D - T), (T, wv0, wu0, wv1), (wu1, wv0, L - T, wv1)]
        if skin:
            for j, (a0, b0, a1, b1) in enumerate(rects):
                fbox("%s_Ceiling_%d_%d" % (name, s_, j), f, a0, b0, a1, b1, z_under - 1.0, z_under, skin, collide=False, shadow=False)
        if D > 500.0:
            vd = D * 0.72
            # the duct stays out of the well and of the head room over the stair under it
            cuts = [(well[0] - 30.0, well[1] + 30.0)] if (well and well[2] - 40.0 < vd < well[3] + 40.0) else []
            pos = T + 40.0
            for (c0, c1) in sorted(cuts) + [(L - T - 40.0, L - T - 40.0)]:
                if c0 - pos > 150.0:
                    fbox("%s_Duct_%d_%d" % (name, s_, int(pos)), f, pos, vd - 25.0, c0, vd + 25.0, z_under - 62.0, z_under - 32.0, "Metal_Galvanized", collide=False, shadow=False)
                    hang = pos + 60.0
                    while hang < c0 - 30.0:
                        fbox("%s_Hanger_%d_%d" % (name, s_, int(hang)), f, hang - 1.5, vd - 1.5, hang + 1.5, vd + 1.5, z_under - 32.0, z_under, "Metal_Frame", collide=False, shadow=False)
                        hang += 300.0
                pos = max(pos, c1)
        vt = D - T - 22.0
        if not (open_well and open_well[3] > D - T - 60.0):
            fbox("%s_Tray_%d" % (name, s_), f, T + 30.0, vt - 15.0, L - T - 30.0, vt + 15.0, z_under - 40.0, z_under - 33.0, "Metal_Frame", collide=False, shadow=False)
        srng = random.Random(sum(ord(c) for c in name) * 31 + s_)
        su, sv = srng.uniform(L * 0.15, L * 0.85), srng.uniform(D * 0.2, D * 0.45)
        if not (open_well and open_well[0] - 80.0 < su < open_well[1] + 80.0 and open_well[2] - 80.0 < sv < open_well[3] + 80.0):
            x, y = f.p(su, sv)
            decal_at("%s_CeilingStain_%d" % (name, s_), KIT + "Materials/Decals/MI_R4_Decal_Grime", x, y, z_under - 4.0, 110.0, 80.0,
                     yaw=srng.uniform(0.0, 180.0), pitch=90.0, depth=20.0)
        # pipes along the south inner wall, in pieces of 2 m
        u = T + 130.0
        while u + 100.0 < L - T - 30.0:
            if not (well and s_ < storeys - 1 and well[2] < T + 60.0 and well[0] - 110.0 < u < well[1] + 110.0):
                x, y = f.p(u, T + 22.0)
                spawn_pivot("%s_Pipes_%d_%d" % (name, s_, int(u)), "SM_R4_PipeRun", x, y, z_under, f.yaw_of(1.0, 0.0), collide=False, shadow=False)
            u += 200.0


def sign_plate(label, sign, x, y, z, yaw_out, w, h):
    """A painted sign on a wall: a steel plate 2 cm proud of the wall and its sign projected on it (decal of the same
    size). yaw_out: the direction the wall faces."""
    dx, dy = rot(1.0, 0.0, yaw_out)
    cube(label + "_Plate", x + dx * 1.5, y + dy * 1.5, z - h * 0.5, 3.0, w, h, yaw_out, "Metal_Frame", collide=False, shadow=False)
    wall_decal(label, KIT + "Materials/Decals/MI_R4_Decal_Sign_" + sign, x + dx * 6.0, y + dy * 6.0, z, yaw_out + 180.0, w - 2.0, h - 2.0)


def free_spans(side, storey, L, D, openings, margin=45.0):
    """Stretches of a wall without opening: [(start, end)] along the side, a margin away from each opening"""
    a, b, fixed, along_u, outward = side_geometry(side, L, D)
    spans, pos = [], a + 20.0
    for (o0, o1, kind) in sorted(openings.get((storey, side), [])):
        if o0 - margin > pos:
            spans.append((pos, o0 - margin))
        pos = o1 + margin
    if b - 20.0 > pos:
        spans.append((pos, b - 20.0))
    return spans


def dress_building(name, f, L, D, zf, openings, style, z_roof):
    """What makes it a place: a lamp and, on the main sides, a sheet canopy over each ground floor door; steel shutters
    swung open beside the windows; an air conditioning unit and its pipe on a blind stretch of wall; conduits, a
    junction box, a cable tray; a downpipe at two corners; a leak under some sills; its number and its name; on the
    roof a water tank, a ventilation unit, vents, a dish or a mast."""
    seed = sum(ord(c) for c in name)
    k = 0
    storeys = int(round((z_roof - zf) / STOREY))
    for (storey, side), ops in openings.items():
        a, b, fixed, along_u, outward = side_geometry(side, L, D)
        du, dv = (1.0, 0.0) if along_u else (0.0, 1.0)
        nu, nv = (0.0, outward) if along_u else (outward, 0.0)
        z0 = zf + storey * STOREY
        edges = sorted([a, b] + [e for (o0, o1, kd) in ops for e in (o0, o1)])
        for (o0, o1, kind) in ops:
            mid = (o0 + o1) * 0.5
            lu, lv = (mid, fixed) if along_u else (fixed, mid)
            if storey == 0 and kind in ("door", "bay"):
                top = DOOR_TOP if kind == "door" else style.get("bay_top", 380.0)
                x, y = f.p(lu + nu * 14.0, lv + nv * 14.0)
                place("%s_DoorLamp_%d" % (name, k), "WH:BulkheadLamp", x, y, f.yaw_of(nu, nv), z=zf + top + 30.0, collide=False, shadow=False)
                gx, gy = f.p(lu + nu * 45.0, lv + nv * 45.0)
                lamp_light("point", "%s_DoorLight_%d" % (name, k), gx, gy, zf + top + 22.0, 2.5, lc(1.0, 0.80, 0.56), 380.0, draw_distance=4000.0)
                if kind == "door" and side in style.get("awnings", ("S", "N")) and (k + seed) % 3 != 0:
                    x, y = f.p(lu + nu * 3.0, lv + nv * 3.0)
                    spawn_pivot("%s_Awning_%d" % (name, k), "SM_R4_Awning", x, y, zf + top + 66.0, f.yaw_of(nu, nv) + 90.0, collide=False)
            if kind == "window":
                if k % 3 == 0:
                    # a leak under some sills (Warehouse leak decal, validated on walls in Lot 12)
                    x, y = f.p(lu + nu * 6.0, lv + nv * 6.0)
                    wall_decal("%s_Leak_%d" % (name, k), KIT + "Materials/Decals/MI_R4_Decal_Leak_%s" % ("A" if k % 2 else "B"),
                               x, y, z0 + SILL - 55.0, f.yaw_of(-nu, -nv), 90.0, 110.0)
                # steel shutters swung open against the wall, one on each side when the wall is free there. A few hang
                # half open on the upper floors (Lot 24, cycle 41: on a ground floor such a leaf, without collision,
                # stood at eye height across the walk along the wall, fix_shutters.py). They stand outside the opening:
                # nothing changes for who shoots through the window.
                half = (o1 - o0) * 0.5
                for (hinge, sign) in ((o0, -1.0), (o1, 1.0)):
                    room = [e for e in edges if (e - hinge) * sign > 1.0]
                    limit = min(abs(e - hinge) for e in room) if room else 0.0
                    if limit < half + 12.0 or not style.get("shutters", True):
                        continue
                    r = (k * 37 + (7 if sign > 0 else 0) + seed) % 11
                    angle = 78.0 if r == 0 and storey > 0 else (4.0 + r * 1.6)
                    hu, hv = (hinge, fixed) if along_u else (fixed, hinge)
                    x, y = f.p(hu + nu * 6.0, hv + nv * 6.0)
                    wx, wy = f.d(du * sign, dv * sign)
                    ox, oy = f.d(nu, nv)
                    c, sn = math.cos(math.radians(angle)), math.sin(math.radians(angle))
                    yaw = math.degrees(math.atan2(wy * c + oy * sn, wx * c + ox * sn))
                    leaf = spawn_pivot("%s_Shutter_%d_%s" % (name, k, "a" if sign < 0 else "b"), "SM_R4_Shutter", x, y, z0 + SILL - 2.0, yaw, (half / 80.0, 1.0, 1.0), collide=False)
                    if leaf and style.get("shutter_paint"):
                        leaf.static_mesh_component.set_material(0, mat(style["shutter_paint"]))
                        leaf.static_mesh_component.set_material(1, mat(style["shutter_paint"]))
            k += 1
    # downpipes at the north-east and south-west corners
    for j, (u, v) in enumerate(((L + 8.0, D - 25.0), (-8.0, 25.0))):
        if FACADE_KIT and storeys in (1, 2):
            # Lot 21: hopper, pipe with its brackets and shoe
            facade_piece("%s_Downpipe_%d" % (name, j), "SM_R4_Downpipe_%d" % storeys, f, "E" if j == 0 else "W", L, D, v, zf)
            continue
        x, y = f.p(u, v)
        cube("%s_Downpipe_%d" % (name, j), x, y, zf - 5.0, 9.0, 9.0, z_roof - zf + PARAPET, 0.0, "Metal_Galvanized", collide=False, mesh=CYL)
    # air conditioning: one unit per storey on the longest blind stretch of the east or west wall, its pipe down the wall
    for storey in range(storeys):
        best = None
        for side in (("E", "W") if (storey + seed) % 2 == 0 else ("W", "E")):
            for (p0, p1) in free_spans(side, storey, L, D, openings, 60.0):
                if p1 - p0 >= 110.0 and (best is None or p1 - p0 > best[2] - best[1]):
                    best = (side, p0, p1)
            if best:
                break
        if best and style.get("ac", True):
            side, p0, p1 = best
            a, b, fixed, along_u, outward = side_geometry(side, L, D)
            pos = (p0 + p1) * 0.5
            x, y = f.p(fixed + outward * 2.0, pos)
            z = zf + storey * STOREY + 255.0
            spawn_pivot("%s_AC_%d" % (name, storey), "SM_R4_ACUnit", x, y, z, f.yaw_of(outward, 0.0) + 90.0, collide=False)
            occupy(side, storey, pos - 85.0, pos + 85.0)
            # its drain pipe to the ground (the unit hangs 46 cm to one side of it)
            ox, oy = rot(46.0, -2.0, f.yaw_of(outward, 0.0) + 90.0)
            cube("%s_ACPipe_%d" % (name, storey), x + ox, y + oy, zf - 4.0, 3.0, 3.0, z - zf - 46.0, 0.0, "Metal_Frame", collide=False, shadow=False, mesh=CYL)
    # conduits: a horizontal run under the first slab on the west wall, a junction box, a cable tray
    # Lot 24, cycle 39: the box on a blind stretch of the wall, the nearest to 30 % of it. At 30 % it hung 31 cm in front
    # of the west door of the west shop of Varnovo at the height of the eyes, over the whole picture of a player in the
    # doorway (rev42_2, 106 to 110 s). fix_junction_boxes.py moved the boxes of the maps in place
    jv = D * 0.3
    blind = [(p0 + 25.0, p1 - 25.0) for (p0, p1) in free_spans("W", 0, L, D, openings, 45.0) if p1 - p0 >= 50.0]
    if blind:
        jv = min((min(max(D * 0.3, s0), s1) for (s0, s1) in blind), key=lambda v: abs(v - D * 0.3))
    x, y = f.p(-12.0, jv)
    place(name + "_JunctionBox", "WH:JunctionBox", x, y, f.yaw_of(-1.0, 0.0), z=zf + 150.0, collide=False, shadow=False)
    x, y = f.p(-14.0, D * 0.6)
    place(name + "_CableTray", "WH:CableTray", x, y, f.yaw_of(0.0, 1.0), z=zf + 300.0, collide=False, shadow=False)
    for j, (zc, v0, v1) in enumerate(((zf + 318.0, 20.0, D - 20.0), (zf + 150.0, jv, jv))):
        if v1 > v0:
            fbox("%s_Conduit_%d" % (name, j), f, -5.0, v0, -2.0, v1, zc, zc + 3.0, "Metal_Galvanized", collide=False, shadow=False)
    fbox(name + "_ConduitDrop", f, -5.0, jv - 1.5, -2.0, jv + 1.5, zf + 168.0, zf + 318.0, "Metal_Galvanized", collide=False, shadow=False)
    occupy("W", 0, jv - 40.0, jv + 40.0, 100.0, 340.0)
    occupy("W", 0, D * 0.6 - 80.0, D * 0.6 + 80.0, 260.0, 340.0)
    occupy("W", 0, 0.0, D, 300.0, 340.0)
    if style.get("number") is not None:
        occupy("S", 0, L - 170.0, L - 70.0, 160.0, 280.0)
        x, y = f.p(L - 120.0, -3.0)
        wall_decal(name + "_Number", KIT + "Materials/Decals/MI_R4_Decal_Stencil_%d" % (style["number"] % 6), x, y, zf + 220.0, f.yaw_of(0.0, 1.0), 70.0, 90.0)
    # its name on a plate over a door of the side given by the style (default: the first door of the north side)
    if style.get("sign"):
        side = style.get("sign_side", "N")
        doors = [(o0, o1) for (o0, o1, kd) in openings.get((0, side), []) if kd in ("door", "bay")]
        spans = free_spans(side, 0, L, D, openings, 30.0)
        a, b, fixed, along_u, outward = side_geometry(side, L, D)
        nu, nv = (0.0, outward) if along_u else (outward, 0.0)
        wide = [sp for sp in spans if sp[1] - sp[0] >= 230.0]
        if wide:
            pos = (wide[0][0] + wide[0][1]) * 0.5
            lu, lv = (pos, fixed) if along_u else (fixed, pos)
            x, y = f.p(lu, lv)
            sign_plate(name + "_Sign", style["sign"], x, y, zf + 265.0, f.yaw_of(nu, nv), 210.0, 52.0)
            occupy(side, 0, pos - 120.0, pos + 120.0, 225.0, 305.0)
    # roof: (mesh, u, v, yaw) given by the style, on the roof slab; vents as short pipes
    for j, item in enumerate(style.get("roof_kit", ())):
        mesh_name, u, v, yaw = item[:4]
        x, y = f.p(u, v)
        spawn_pivot("%s_RoofKit_%d" % (name, j), mesh_name, x, y, z_roof, f.yaw_of(*rot(1.0, 0.0, yaw)), item[4] if len(item) > 4 else (1.0, 1.0, 1.0), collide=False)
    for j, (u, v) in enumerate(style.get("vents", ())):
        x, y = f.p(u, v)
        cube("%s_Vent_%d" % (name, j), x, y, z_roof, 22.0, 22.0, 55.0, 0.0, "Metal_Galvanized", collide=False, mesh=CYL)
        cube("%s_VentCap_%d" % (name, j), x, y, z_roof + 55.0, 38.0, 38.0, 8.0, 0.0, "Metal_Galvanized", collide=False, mesh=CYL)
    if RELIEF_KIT:
        wall_relief(name, f, L, D, zf, openings, style, storeys)


# Lot 22: (width, height, lowest and highest foot above the floor of the storey, ground storey only) of the relief pieces.
# The foot pieces stand on the plinth band (45 cm)
RELIEF = {"SM_R4_PlasterBreak_C": (330.0, 125.0, 45.0, 45.0, True), "SM_R4_PlasterBreak_B": (165.0, 250.0, 45.0, 45.0, True),
          "SM_R4_PlasterBreak_A": (230.0, 185.0, 60.0, 100.0, False), "SM_R4_Crack_A": (160.0, 190.0, 48.0, 90.0, False), "SM_R4_Crack_B": (110.0, 200.0, 48.0, 90.0, False),
          "SM_R4_Impacts_A": (190.0, 60.0, 90.0, 170.0, False), "SM_R4_Impacts_B": (190.0, 60.0, 90.0, 170.0, False),
          "SM_R4_BlockedWindow_100": (130.0, 140.0, SILL, SILL, False), "SM_R4_BlockedWindow_160": (190.0, 140.0, SILL, SILL, False)}


def free_stretches(side, storey, L, D, openings, z_low, z_high):
    """Stretches of a face free of openings (and of the shutters beside them), of the corners and of what OCCUPIED lists
    between two heights"""
    a, b, fixed, along_u, outward = side_geometry(side, L, D)
    taken = [(o0 - 98.0, o1 + 98.0) for (o0, o1, kind) in openings.get((storey, side), [])]
    taken += [(p0, p1) for (p0, p1, z0, z1) in OCCUPIED.get((side, storey), []) if z0 < z_high and z1 > z_low]
    out, pos = [], a + 50.0
    for (p0, p1) in sorted(taken) + [(b - 50.0, b - 50.0)]:
        if p0 > pos:
            out.append((pos, min(p0, b - 50.0)))
        pos = max(pos, p1)
    return [(p0, p1) for (p0, p1) in out if p1 > p0]


# Lot 22: what wears the inner faces of the outer walls, two marks on each face of each storey: one high (a leak under
# the ceiling, or paint peeling), one at the foot of the wall (grime); on the cladding of the garages, rust streaks.
# (decal, width, height, foot above the floor of the storey; None: right under the ceiling)
INTERIOR_WEAR_HIGH = [("Leak_A", 90.0, 120.0, None), ("PaintPeel", 120.0, 90.0, 140.0), ("Leak_B", 90.0, 120.0, None)]
INTERIOR_WEAR_HIGH_CLAD = [("RustStreaks", 110.0, 150.0, None)]
# Lot 23: larger at the foot of the walls, where the grime of the Lot 22 hardly showed on the dark walls; the walls of the
# rooms now carry a pale plaster it stands out on
INTERIOR_WEAR_LOW = [("Grime", 230.0, 85.0, 2.0), ("Grime", 170.0, 70.0, 2.0)]
# what stands high against a wall: a mark high on the wall keeps away from these and from what hangs on the walls
TALL_ITEMS = ("Locker", "Shelving", "Stillage", "Cage", "Whiteboard", "MapBoard", "Extinguisher", "Wall:")


def interior_wear(name, f, L, D, zf, openings, style, storeys, items):
    """Decals on the inner faces of the outer walls (seen on the lot 22 sheets: the upper floor of the crusher house was
    one flat wall with its windows). On each face of each storey a mark high and a mark low, between the openings and
    never where an item of the room stands against that wall (items: (mesh, u, v, storey) of what furnishes the rooms): a
    low mark keeps away from anything within 70 cm of the wall, a high mark only from what stands high there (a table or a
    crate in front of a window does not hide the wall above it). Each mark is written in the report of the build (WEAR
    lines)."""
    rng = random.Random(sum(ord(c) for c in name) * 13 + 22)
    clad = str(style["wall"]).startswith("WH:")
    highs = INTERIOR_WEAR_HIGH_CLAD if clad else INTERIOR_WEAR_HIGH
    turn = 0
    for storey in range(storeys):
        z0 = zf + storey * STOREY
        for side in ("S", "N", "W", "E"):
            a, b, fixed, along_u, outward = side_geometry(side, L, D)
            # the inner face, and what stands against it on this storey
            face = fixed - outward * T
            gaps = [(o0 - 25.0, o1 + 25.0) for (o0, o1, kind) in openings.get((storey, side), [])]
            near_low = [(u if along_u else v) for (m, u, v, s) in items if s == storey and abs((v if along_u else u) - face) < 70.0]
            near_high = [(u if along_u else v) for (m, u, v, s) in items if s == storey and abs((v if along_u else u) - face) < 90.0
                         and any(t in str(m) for t in TALL_ITEMS)]
            marks = []
            for options, near in ((highs, near_high), (INTERIOR_WEAR_LOW, near_low)):
                taken = gaps + marks + [(c - 100.0, c + 100.0) for c in near]
                for (decal, width, height, foot) in options[turn % len(options):] + options[:turn % len(options)]:
                    room, pos = [], a + T + 40.0
                    for (p0, p1) in sorted(taken) + [(b - T - 40.0, b - T - 40.0)]:
                        if p0 - pos >= width + 20.0:
                            room.append((pos, p0))
                        pos = max(pos, p1)
                    if not room:
                        continue
                    p0, p1 = room[rng.randrange(len(room))]
                    along = rng.uniform(p0 + width * 0.5 + 10.0, p1 - width * 0.5 - 10.0)
                    low = (STOREY - SLAB - height - 8.0) if foot is None else foot
                    lu, lv = (along, face - outward * 6.0) if along_u else (face - outward * 6.0, along)
                    nu, nv = (0.0, outward) if along_u else (outward, 0.0)
                    x, y = f.p(lu, lv)
                    if wall_decal("%s_Wear%s%d_%s" % (name, side, storey, decal), KIT + "Materials/Decals/MI_R4_Decal_" + decal,
                                  x, y, z0 + low + height * 0.5, f.yaw_of(nu, nv), width, height):
                        counts["wear"] += 1
                        log("WEAR %s storey %d face %s %s at %.0f, %.0f, %.0f, facing %.0f" % (name, storey, side, decal, x, y, z0 + low + height * 0.5, f.yaw_of(nu, nv)))
                    # the high and the low mark of a face do not stand one over the other
                    marks.append((along - width * 0.5 - 40.0, along + width * 0.5 + 40.0))
                    break
            turn += 1


def corrugated_cladding(name, f, L, D, zf, openings, style, storeys):
    """Lot 23: the cladding of a garage was a flat face with its waves in the texture. Strips of corrugated sheet
    (SM_R4_CorrugatedSheet, 1 m wide and 3 m high, 18 mm waves across it) now cover it from the plinth to the roof between the openings, in the
    world aligned material of the cladding: the waves catch the light and throw their shadow. No collision."""
    if r1.mesh("SM_R4_CorrugatedSheet") is None:
        return
    cladding = mat(style["wall"])
    z_low, z_high = zf + 45.0, zf + storeys * STOREY
    placed = 0
    for side in ("S", "N", "W", "E"):
        a, b, fixed, along_u, outward = side_geometry(side, L, D)
        cuts = sorted((o0 - 12.0, o1 + 12.0) for s_ in range(storeys) for (o0, o1, kd) in openings.get((s_, side), []))
        pos = a + 8.0
        spans = []
        for (c0, c1) in cuts + [(b - 8.0, b - 8.0)]:
            if c0 - pos >= 40.0:
                spans.append((pos, c0))
            pos = max(pos, c1)
        for j, (p0, p1) in enumerate(spans):
            n = max(1, int(round((p1 - p0) / 100.0)))
            width = (p1 - p0) / n
            for i in range(n):
                actor = facade_piece("%s_Sheet%s_%d_%d" % (name, side, j, i), "SM_R4_CorrugatedSheet", f, side, L, D, p0 + (i + 0.5) * width, z_low,
                                     (width / 100.0, 1.0, (z_high - z_low) / 300.0), shadow=False)
                if actor and cladding:
                    actor.static_mesh_component.set_material(0, cladding)
                placed += 1 if actor else 0
    counts["relief"] += placed
    log("Corrugated sheet on %s: %d strips" % (name, placed))


def wall_relief(name, f, L, D, zf, openings, style, storeys):
    """Lot 22: what breaks the flat faces of a rendered building: places where the render fell and shows the blocks, a
    crack up from the plinth, a burst of bullet strikes, a window closed with blocks. Each piece takes the material of
    the wall for its render, and goes where no opening, shutter, rib, sign, unit or conduit is. No collision."""
    if str(style["wall"]).startswith("WH:"):
        corrugated_cladding(name, f, L, D, zf, openings, style, storeys)
        return
    rng = random.Random(sum(ord(c) for c in name) * 7 + 22)
    render = mat(style["wall"])
    blocked = 0
    for storey in range(storeys):
        for side in ("S", "N", "W", "E"):
            wanted = ["SM_R4_PlasterBreak_C", "SM_R4_PlasterBreak_B", "SM_R4_PlasterBreak_A", "SM_R4_Crack_A", "SM_R4_Impacts_A", "SM_R4_Crack_B", "SM_R4_Impacts_B"]
            if storey > 0:
                wanted = ["SM_R4_BlockedWindow_160", "SM_R4_PlasterBreak_A", "SM_R4_Crack_B", "SM_R4_Impacts_B", "SM_R4_BlockedWindow_100", "SM_R4_Crack_A", "SM_R4_Impacts_A"]
            rng.shuffle(wanted)
            placed = 0
            for piece in wanted:
                width, height, low, high, ground_only = RELIEF[piece]
                if (ground_only and storey > 0) or ("Blocked" in piece and blocked >= 2):
                    continue
                foot = rng.uniform(low, high)
                room = [(p0, p1) for (p0, p1) in free_stretches(side, storey, L, D, openings, foot - 10.0, foot + height + 10.0) if p1 - p0 >= width + 20.0]
                if not room:
                    continue
                p0, p1 = room[rng.randrange(len(room))]
                pos = rng.uniform(p0 + width * 0.5 + 10.0, p1 - width * 0.5 - 10.0)
                actor = facade_piece("%s_Relief%s%d_%d" % (name, side, storey, placed), piece, f, side, L, D, pos, zf + storey * STOREY + foot)
                if actor:
                    comp = actor.static_mesh_component
                    slots = [str(n) for n in comp.get_material_slot_names()]
                    if "Wall_Render" in slots and render:
                        comp.set_material(slots.index("Wall_Render"), render)
                    comp.set_editor_property("ld_max_draw_distance", 9000.0)
                    counts["relief"] += 1
                    blocked += 1 if "Blocked" in piece else 0
                occupy(side, storey, pos - width * 0.5 - 15.0, pos + width * 0.5 + 15.0, foot - 10.0, foot + height + 10.0)
                placed += 1
                if placed >= (3 if storey == 0 else 2):
                    break


# =====================================================================================================================
# Environment (Lot 20): one mood for the whole map
# =====================================================================================================================
#
# SF_LOOK_BEFORE=1 builds the map with the lighting of Lot 19 instead (sun, sky, fog and post process of
# build_quarry_outpost.py, one weak light per room): the "before" side of the comparison captures, never the shipped map.
#
# LATE AFTERNOON IN THE DUST. The sun is low in the south-west (24 degrees above the horizon), behind the south team: the
# player attacks north with the light in his back, the facades he looks at are lit, the shadows run north-east across the
# lanes and give the depth; looking back toward his base he faces the light and its shafts in the dust of the quarry.
# Warm key light, cooler shadows filled by the sky, a haze that thickens toward the lower compound and fades the hills
# of the backdrop. The exposure is fixed (no eye adaptation): what is bright stays bright, the interiors are lit by their
# own lamps and by the bounce of the sun (Lumen), the local exposure keeps the windows from burning out.
LOOK_BEFORE = os.environ.get("SF_LOOK_BEFORE", "0") == "1"
LOOK = {
    "sun_pitch": -23.0, "sun_yaw": 48.0, "sun_intensity": 7.6, "sun_color": (1.0, 0.87, 0.70), "sun_source_angle": 2.0,
    "sun_volumetric": 1.1, "sun_shaft_bloom": 0.12, "sun_contact_shadow": 0.06, "sun_indirect": 1.25,
    "sky_intensity": 1.25, "sky_volumetric": 0.8,
    "mie_scattering": 0.0045, "mie_anisotropy": 0.8, "rayleigh": 0.0331, "aerial_distance": 1.7, "atmosphere_fog": 1.0,
    "fog_z": -150.0, "fog_density": 0.014, "fog_falloff": 0.15, "fog_start": 300.0, "fog_max_opacity": 0.8, "fog_cutoff": 0.0,
    "fog_color": (0.56, 0.54, 0.52), "fog_sun_color": (0.85, 0.66, 0.45), "fog_sun_exponent": 14.0, "fog_sun_start": 2500.0,
    "fog2_density": 0.0, "fog2_falloff": 0.02, "fog2_offset": 900.0,
    "vfog": True, "vfog_distribution": 0.70, "vfog_albedo": (226, 223, 216), "vfog_extinction": 0.9, "vfog_distance": 7000.0, "vfog_near": 250.0,
    "exposure_bias": 0.75, "local_highlight": 0.75, "local_shadow": 0.66, "local_detail": 1.1,
    "film_slope": 0.94, "film_toe": 0.60, "film_shoulder": 0.26, "film_black_clip": 0.0, "film_white_clip": 0.04,
    "white_temp": 6200.0, "white_tint": 0.0,
    "saturation": (0.84, 0.84, 0.84, 1.0), "contrast": (1.12, 1.12, 1.12, 1.0),
    "gain_shadows": (0.94, 0.99, 1.06, 1.0), "saturation_shadows": (0.88, 0.88, 0.88, 1.0), "gain_highlights": (1.03, 1.0, 0.96, 1.0),
    "gain_midtones": (1.0, 1.0, 0.99, 1.0),
    "bloom": 0.35, "vignette": 0.36, "grain": 0.12, "grain_shadows": 0.6, "grain_highlights": 0.2, "fringe": 0.14, "lens_flare": 0.0,
    # Lot 21: photographic sky on a dome (Tools/AssetSetup/setup_lot21_sky.py) instead of the default clouds of the engine.
    # sky_yaw is the direction of the map (degrees, as a yaw) where the center of the panorama is shown: its veiled sun
    # stands 5 degrees to the left of its center and must sit on the sun of the map
    "sky_dome": True, "clouds": False, "sky_yaw": 233.0, "sky_dome_intensity": 0.55, "sky_desaturation": 0.30, "sky_tint": (1.0, 0.98, 0.95),
    "haze_height": 0.26, "haze_exponent": 2.0, "haze_amount": 0.95, "haze_color": (0.86, 0.78, 0.68), "haze_intensity": 0.75,
    "glow_exponent": 20.0, "glow_intensity": 1.2, "glow_color": (1.0, 0.86, 0.66),
}
def _set(obj, prop, value, what):
    try:
        obj.set_editor_property(prop, value)
    except Exception as error:
        log("WARNING %s %s: %s" % (what, prop, error))


def build_sky_dome(L):
    """Photographic sky: a dome far beyond the plain, its panorama turned so that its sun is the sun of the map.
    Lot 23: the instance may be another one than the day sky of R4 (L["sky_instance"]), made from it when missing: the
    night of Dockside uses the same panorama, dark, blue, and lit from below by the sodium of the port"""
    dome_mesh = asset("/Engine/EngineSky/SM_SkySphere")
    path = L.get("sky_instance", "/Game/Environment/Sky/MI_SF_Sky_Veiled")
    if not eal.does_asset_exist(path) and eal.does_asset_exist("/Game/Environment/Sky/MI_SF_Sky_Veiled"):
        eal.duplicate_asset("/Game/Environment/Sky/MI_SF_Sky_Veiled", path)
    instance = asset(path)
    if not dome_mesh or not instance:
        log("WARNING sky dome skipped: run Tools/AssetSetup/setup_lot21_sky.py")
        return
    mel = unreal.MaterialEditingLibrary
    turn = math.radians(-L["sky_yaw"])
    pitch, yaw = math.radians(L["sun_pitch"]), math.radians(L["sun_yaw"])
    toward_sun = (-math.cos(pitch) * math.cos(yaw), -math.cos(pitch) * math.sin(yaw), -math.sin(pitch))
    scale = 3000000.0 / max(dome_mesh.get_bounds().sphere_radius, 1.0)

    def dome_of(label, mi, intensity, in_main, in_capture):
        for key, value in (("SkyYawCos", math.cos(turn)), ("SkyYawSin", math.sin(turn)), ("SkyIntensity", intensity),
                           ("SkyDesaturation", L["sky_desaturation"]), ("HazeHeight", L["haze_height"]), ("HazeExponent", L["haze_exponent"]),
                           ("HazeAmount", L["haze_amount"]), ("HazeIntensity", L["haze_intensity"]), ("GlowExponent", L["glow_exponent"]),
                           ("GlowIntensity", L["glow_intensity"])):
            mel.set_material_instance_scalar_parameter_value(mi, key, value)
        for key, value in (("SkyTint", L["sky_tint"]), ("HazeColor", L["haze_color"]), ("GlowColor", L["glow_color"]), ("SunDirection", toward_sun)):
            mel.set_material_instance_vector_parameter_value(mi, key, lc(*value))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi, False)
        dome = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator())
        comp = dome.static_mesh_component
        comp.set_static_mesh(dome_mesh)
        comp.set_material(0, mi)
        comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        comp.set_cast_shadow(False)
        for prop, value in (("can_ever_affect_navigation", False), ("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
            _set(comp, prop, value, "sky dome")
        if not in_main:
            _set(comp, "render_in_main_pass", False, "sky dome")
        if not in_capture:
            _set(comp, "visible_in_real_time_sky_captures", False, "sky dome")
        dome.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        finish(dome, label)

    # Lot 23: a night sky is seen without lighting the scene. With L["sky_capture_intensity"], the dome seen by the eye
    # stays out of the capture of the sky light (real time), bright enough to show its clouds through the fog, and a
    # second dome, dark, that only the capture sees, lights the scene as before (the bright dome in the capture lit the
    # night port like an overcast day). The engine wants one sky mesh in each: a warning on screen otherwise
    capture = L.get("sky_capture_intensity")
    dome_of("SkyDome", instance, L["sky_dome_intensity"], True, capture is None)
    if capture is not None:
        capture_path = path + "_Capture"
        if not eal.does_asset_exist(capture_path):
            eal.duplicate_asset(path, capture_path)
        dome_of("SkyDome_Capture", asset(capture_path), capture, False, True)
    log("Sky dome: scale %.0f, panorama center shown at yaw %.0f%s" % (scale, L["sky_yaw"], ", sky light from a dome of %.2f" % capture if capture is not None else ""))


def build_cloud_layer(L):
    """Lot 23: clouds over a night sky that light nothing. A sphere inside the sky, in an additive unlit material that
    is not a sky material (M_SF_CloudLayer, setup_lot23_weather.py stage clouds): the clouds drawn from the panorama of
    R4 (T_SF_Clouds_Night), with no fog on them, above 16 degrees. The capture of the sky light only takes sky meshes and the atmosphere: this layer changes neither the
    lighting of the map nor that capture (a sky dome bright enough to show its clouds lit the night port like a day, and
    kept out of the capture the scene still came out a third brighter)"""
    mesh = asset("/Engine/EngineSky/SM_SkySphere")
    mi = asset("/Game/Environment/Sky/MI_SF_CloudLayer_Night")
    if not mesh or not mi:
        log("WARNING cloud layer skipped: run Tools/AssetSetup/setup_lot23_weather.py with SF_STAGES=clouds")
        return
    mel = unreal.MaterialEditingLibrary
    turn = math.radians(-L.get("sky_yaw", 0.0))
    city = math.radians(L.get("city_glow_yaw", 0.0))
    for key, value in (("SkyYawCos", math.cos(turn)), ("SkyYawSin", math.sin(turn)), ("CloudIntensity", L["cloud_intensity"]),
                       ("GlowIntensity", L.get("city_glow", 0.0)), ("GlowWidth", L.get("city_glow_width", 0.06)),
                       ("CityDirX", math.cos(city)), ("CityDirY", math.sin(city))):
        mel.set_material_instance_scalar_parameter_value(mi, key, value)
    mel.set_material_instance_vector_parameter_value(mi, "CloudColor", lc(*L.get("cloud_color", (0.55, 0.65, 0.9))))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
    layer = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator())
    comp = layer.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_material(0, mi)
    comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    comp.set_cast_shadow(False)
    for prop, value in (("can_ever_affect_navigation", False), ("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False),
                        ("visible_in_real_time_sky_captures", False), ("visible_in_reflection_captures", False)):
        _set(comp, prop, value, "cloud layer")
    # 28 km, just inside the sky dome (30 km) when a map has one
    scale = 2800000.0 / max(mesh.get_bounds().sphere_radius, 1.0)
    layer.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    # the weather actor finds it by its tag SF_CloudLayer and lights it with its flashes
    finish(layer, "CloudLayer", ("SF_CloudLayer",))
    log("Cloud layer: intensity %.3f, color %s" % (L["cloud_intensity"], L.get("cloud_color")))


def build_environment_r4():
    folder("R4_00_Lighting")
    L = LOOK
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 3000), unreal.Rotator(roll=0, pitch=L["sun_pitch"], yaw=L["sun_yaw"]))
    comp = sun.get_component_by_class(unreal.DirectionalLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_intensity(L["sun_intensity"])
    comp.set_light_color(lc(*L["sun_color"]))
    for prop, value in (("atmosphere_sun_light", True), ("light_source_angle", L["sun_source_angle"]), ("volumetric_scattering_intensity", L["sun_volumetric"]),
                        ("cast_volumetric_shadow", True), ("enable_light_shaft_bloom", L["sun_shaft_bloom"] > 0.0), ("bloom_scale", L["sun_shaft_bloom"]),
                        ("bloom_threshold", 0.25), ("bloom_tint", unreal.Color(r=255, g=214, b=160, a=255)), ("contact_shadow_length", L["sun_contact_shadow"]),
                        ("indirect_lighting_intensity", L["sun_indirect"]), ("cast_cloud_shadows", False)):
        _set(comp, prop, value, "sun")
    finish(sun, "Sun")
    stats["lights"] += 1
    stats["shadow_lights"] += 1
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 2500), unreal.Rotator())
    comp = sky.get_component_by_class(unreal.SkyLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_intensity(L["sky_intensity"])
    for prop, value in (("real_time_capture", True), ("volumetric_scattering_intensity", L["sky_volumetric"])):
        _set(comp, prop, value, "sky light")
    finish(sky, "SkyLight")
    atmosphere = eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator())
    comp = atmosphere.get_component_by_class(unreal.SkyAtmosphereComponent)
    for prop, value in (("mie_scattering_scale", L["mie_scattering"]), ("mie_anisotropy", L["mie_anisotropy"]), ("rayleigh_scattering_scale", L["rayleigh"]),
                        ("aerial_pespective_view_distance_scale", L["aerial_distance"]), ("height_fog_contribution", L["atmosphere_fog"])):
        _set(comp, prop, value, "atmosphere")
    finish(atmosphere, "SkyAtmosphere")
    if L.get("clouds", True):
        clouds = eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0), unreal.Rotator())
        if clouds:
            finish(clouds, "VolumetricCloud")
    if L.get("sky_dome"):
        build_sky_dome(L)
    if L.get("cloud_layer"):
        build_cloud_layer(L)
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, L["fog_z"]), unreal.Rotator())
    comp = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    second = unreal.ExponentialHeightFogData()
    for prop, value in (("fog_density", L["fog2_density"]), ("fog_height_falloff", L["fog2_falloff"]), ("fog_height_offset", L["fog2_offset"])):
        _set(second, prop, value, "second fog")
    for prop, value in (("fog_density", L["fog_density"]), ("fog_height_falloff", L["fog_falloff"]), ("start_distance", L["fog_start"]), ("fog_max_opacity", L["fog_max_opacity"]),
                        ("fog_cutoff_distance", L["fog_cutoff"]), ("fog_inscattering_luminance", lc(*L["fog_color"])), ("directional_inscattering_luminance", lc(*L["fog_sun_color"])),
                        ("directional_inscattering_exponent", L["fog_sun_exponent"]), ("directional_inscattering_start_distance", L["fog_sun_start"]),
                        ("second_fog_data", second), ("enable_volumetric_fog", L["vfog"]), ("volumetric_fog_scattering_distribution", L["vfog_distribution"]),
                        ("volumetric_fog_albedo", unreal.Color(r=L["vfog_albedo"][0], g=L["vfog_albedo"][1], b=L["vfog_albedo"][2], a=255)),
                        ("volumetric_fog_extinction_scale", L["vfog_extinction"]), ("volumetric_fog_distance", L["vfog_distance"]),
                        ("volumetric_fog_near_fade_in_distance", L["vfog_near"])):
        _set(comp, prop, value, "fog")
    finish(fog, "HeightFog")
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 500), unreal.Rotator())
    ppv.set_editor_property("unbound", True)
    settings = ppv.get_editor_property("settings")
    v4 = unreal.Vector4
    for prop, value in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_apply_physical_camera_exposure", False),
                        ("auto_exposure_bias", L["exposure_bias"]),
                        ("local_exposure_highlight_contrast_scale", L["local_highlight"]), ("local_exposure_shadow_contrast_scale", L["local_shadow"]),
                        ("local_exposure_detail_strength", L["local_detail"]),
                        ("film_slope", L["film_slope"]), ("film_toe", L["film_toe"]), ("film_shoulder", L["film_shoulder"]),
                        ("film_black_clip", L["film_black_clip"]), ("film_white_clip", L["film_white_clip"]),
                        ("white_temp", L["white_temp"]), ("white_tint", L["white_tint"]),
                        ("color_saturation", v4(*L["saturation"])), ("color_contrast", v4(*L["contrast"])),
                        ("color_gain_shadows", v4(*L["gain_shadows"])), ("color_saturation_shadows", v4(*L["saturation_shadows"])),
                        ("color_gain_midtones", v4(*L["gain_midtones"])), ("color_gain_highlights", v4(*L["gain_highlights"])),
                        ("bloom_intensity", L["bloom"]), ("vignette_intensity", L["vignette"]),
                        ("film_grain_intensity", L["grain"]), ("film_grain_intensity_shadows", L["grain_shadows"]), ("film_grain_intensity_highlights", L["grain_highlights"]),
                        ("scene_fringe_intensity", L["fringe"]), ("lens_flare_intensity", L["lens_flare"])):
        try:
            settings.set_editor_property("override_" + prop, True)
            settings.set_editor_property(prop, value)
        except Exception as error:
            log("WARNING post process %s: %s" % (prop, error))
    ppv.set_editor_property("settings", settings)
    finish(ppv, "PostProcess_Global")
    log("Environment: %s" % json.dumps(L, sort_keys=True))


# =====================================================================================================================
# Perimeter, backdrop
# =====================================================================================================================

def climb_guard(label, x, y, yaw, length, width, z0, height):
    """Lot 24, cycle 36: an invisible box with flat faces around a pile of round things (the tyre walls), for the pawns
    only. The rounded sides of the stacked tyres made a ladder of walkable ledges: a player walking into the end of the
    wall of the R4 checkpoint went up its 1.4 m and down the other side (C36_walk_r4, 2290 690, from z 64 to 204). The box
    stops the walk up; the mantle still takes a player onto its top (the top of the wall), and the shots, the grenades,
    the sight and the camera go through it to the tyres"""
    actor = eas.spawn_actor_from_object(asset(CUBE), unreal.Vector(x, y, z0 + height * 0.5), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    actor.set_actor_scale3d(unreal.Vector(length / 100.0, width / 100.0, height / 100.0))
    comp = actor.static_mesh_component
    # Lot 24, cycle 40: a static mesh actor takes the collision of its mesh (BlockAll) at each load while it uses the
    # default collision, the responses below are kept only with it off (until then the guards blocked shots and sight)
    comp.set_editor_property("use_default_collision", False)
    comp.set_visibility(False, True)
    comp.set_cast_shadow(False)
    actor.set_actor_hidden_in_game(True)
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    comp.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_STATIC)
    comp.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
    finish(actor, label)
    tag(actor, "SF_ClimbGuard")
    return actor


def limit_collider(label, x0, y0, x1, y1, z0, z1):
    """Invisible blocker ON a visible wall, from its top upward: it only stops climbing over the wall"""
    a = r1.collider(label, min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), z0, z1)
    tag(a, "SF_InvisibleLimit")
    return a


def build_perimeter():
    folder("R4_01_Perimeter")
    base = eas.spawn_actor_from_object(r1.mesh("SM_Base_Quarry"), unreal.Vector(0, 0, r1.BASE_Z), unreal.Rotator())
    finish(base, "Quarry_Ground")
    stats["meshes"] += 1
    if eal.does_asset_exist(TERRAIN_MATERIAL):
        base.static_mesh_component.set_material(0, asset(TERRAIN_MATERIAL))
    else:
        log("WARNING no layered terrain material (%s): ground patches are decals" % TERRAIN_MATERIAL)
    # south and north: the outpost wall (T-walls 3.6 m); east: T-walls along the road; west: the quarry face (rock
    # outcrops in front of T-walls)
    twall_run("Limit_S", X0, Y0, X1 + 60, Y0)
    twall_run("Limit_N", X0, Y1, X1 + 60, Y1)
    twall_run("Limit_E", X1, Y0, X1, Y1)
    twall_run("Limit_W", X0, Y0, X0, Y1)
    folder("R4_01_Perimeter/Wire")
    # concertina wire on brackets along the top of the outer walls (one 3 m piece over two segments): the reason why
    # nobody goes over them
    for label, xa, ya, xb, yb in (("Wire_S", X0, Y0, X1 + 60, Y0), ("Wire_N", X0, Y1, X1 + 60, Y1), ("Wire_E", X1, Y0, X1, Y1), ("Wire_W", X0, Y0, X0, Y1)):
        length = math.hypot(xb - xa, yb - ya)
        n = int(round(length / 300.0))
        yaw = math.degrees(math.atan2(yb - ya, xb - xa))
        for k in range(n):
            t = (k + 0.5) / n
            x, y = xa + (xb - xa) * t, ya + (yb - ya) * t
            dx, dy = (xb - xa) / length * 150.0, (yb - ya) / length * 150.0
            top = min(ground(x - dx, y - dy), ground(x, y), ground(x + dx, y + dy)) - 6.0 + 361.0
            spawn_pivot("%s_%03d" % (label, k), "SM_R4_WallTopWire", x, y, top, yaw, (length / n / 300.0, 1.0, 1.0), collide=False, shadow=False)
    folder("R4_01_Perimeter/QuarryFace")
    # one rock every 7 m, mirrored on Y = 0 like the rest of the layout: (scale, offset from the wall, tilt). The rock of
    # +-28 m stands beside the control tower: smaller and against the wall, it stays out of the tower
    rocks = [(3.0, 120.0, 0.0), (2.6, 210.0, 12.0), (3.2, 120.0, -15.0), (2.2, 140.0, 5.0), (2.0, 60.0, 0.0), (2.8, 120.0, -10.0), (2.5, 150.0, 5.0)]
    for k in range(-6, 7):
        s, off, tilt = rocks[abs(k)]
        a = rock("Limit_W_Rock_%s%d" % ("S" if k < 0 else "N", abs(k)), X0 + off, k * 700.0, 90.0 + (tilt if k >= 0 else -tilt),
                 (s, s * 0.8, s * 1.15), -35)
        if a:
            o, e = a.get_actor_bounds(False)
            checks["rocks"].append({"name": a.get_actor_label(), "box": [o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y]})
    folder("R4_01_Perimeter/Limits")
    for label, xa, ya, xb, yb in (("Limit_West", X0, Y0 - 200, X0, Y1 + 200), ("Limit_South", X0 - 200, Y0, X1 + 200, Y0),
                                  ("Limit_North", X0 - 200, Y1, X1 + 200, Y1), ("Limit_East", X1, Y0 - 200, X1, Y1 + 200)):
        length = math.hypot(xb - xa, yb - ya)
        n = int(math.ceil(length / 304.0))
        for k in range(n):
            x0, y0 = xa + (xb - xa) * k / n, ya + (yb - ya) * k / n
            x1, y1 = xa + (xb - xa) * (k + 1) / n, ya + (yb - ya) * (k + 1) / n
            gz = min(ground(x0, y0), ground(x1, y1), ground((x0 + x1) * 0.5, (y0 + y1) * 0.5))
            # the walls stand on the lowest ground under each 1.5 m segment and are 3.6 m high: the blocker starts at
            # their top and is thinner than their stem, so the wall itself is always what the player touches
            limit_collider("%s_%03d" % (label, k), min(x0, x1) - 10, min(y0, y1) - 10, max(x0, x1) + 10, max(y0, y1) + 10, gz + 352.0, gz + 2600.0)
    checks["limits"] = [
        {"name": "west_quarry_face", "start": [-6500, 1200], "dir": [-1.0, 0.0], "shot": True},
        {"name": "south_wall", "start": [-2600, -4050], "dir": [0.0, -1.0], "shot": True},
        {"name": "north_wall_plateau", "start": [-5800, 4100], "dir": [0.0, 1.0], "shot": False},
        {"name": "east_wall_alley", "start": [3150, 900], "dir": [1.0, 0.0], "shot": True},
        {"name": "east_wall_spawn", "start": [2900, -4000], "dir": [1.0, 0.0], "shot": False},
    ]
    folder("R4_02_Backdrop")
    # the plain around the quarry, 20 km wide, under the lowest edge of the terrain: the ground goes on to the horizon and
    # fades in the haze (without it the lower half of the sky atmosphere shows between the hills from any high point)
    plain = eas.spawn_actor_from_object(asset("/Engine/BasicShapes/Plane"), unreal.Vector(-900.0, 0.0, -590.0), unreal.Rotator())
    plain.set_actor_scale3d(unreal.Vector(20000.0, 20000.0, 1.0))
    plain.static_mesh_component.set_material(0, mat("Ground_PackedDirt"))
    plain.static_mesh_component.set_collision_profile_name("NoCollision")
    plain.static_mesh_component.set_editor_property("can_ever_affect_navigation", False)
    plain.static_mesh_component.set_cast_shadow(False)
    finish(plain, "Backdrop_Plain")
    stats["meshes"] += 1
    for k, (x, y, s, name) in enumerate(((-8000, -3200, 1.9, "SM_Peak_1"), (-8200, -600, 2.3, "SM_Peak_2"), (-7900, 2200, 1.8, "SM_Peak_1"),
                                         (-8500, 4600, 2.2, "SM_Peak_2"), (-8300, -5300, 2.0, "SM_Peak_2"))):
        place("Backdrop_Stockpile_%d" % k, name, x, y, k * 47.0, scale=s, zoff=-30, collide=False)
    r1.building("Backdrop_Shed_S", "SM_Warehouse_1", None, -1500, -5050, 90, 380, None)
    r1.building("Backdrop_Shed_N", "SM_Warehouse_3", None, -1200, 5400, -90, 380, None)
    r1.building("Backdrop_Hall_E", "SM_Warehouse_2", None, 5600, -1800, 0, 498, None)
    r1.building("Backdrop_OpsTower", "SM_Warehouse_4", None, 5200, 2600, 90, 406, None)
    place("Backdrop_RailTrestle", "SM_RailroadBridge", -8300, 1200, 90, zoff=-40, collide=False)
    place("Backdrop_Crane", "SM_Crane_1", 6400, 4600, 220, collide=False)
    place("Backdrop_Silo_S", "SM_Silo_3", -4300, -5600, 0, collide=False)
    for side, sy in (("S", 1), ("N", -1)):
        for k, x in enumerate((-5800, -4200, 1800, 3600)):
            c = place("Backdrop_Container_%s_%d" % (side, k), "MS:Container", x, -4950 * sy, 90 if k % 2 else 0, collide=False)
            set_mat(c, "MS:Container_" + CONTAINER_COLORS[(k + (2 if sy < 0 else 0)) % 5])
        place("Backdrop_Truck_%s" % side, "SM_OldTruck_2", 300, -5100 * sy, 10 * sy, collide=False)
    for k in range(4):
        c = place("Backdrop_EastContainer_%d" % k, "MS:Container", 4300, -3200 + k * 1900, 90, collide=False)
        set_mat(c, "MS:Container_" + CONTAINER_COLORS[k % 5])
    for k in range(26):
        ang = math.radians(k * (360.0 / 26) + 8.0)
        r = 11000.0 + (k % 3) * 1400.0
        x, y = -900.0 + math.cos(ang) * r * 1.05, math.sin(ang) * r
        place("Backdrop_QuarryWall_%02d" % k, "SM_Peak_2" if k % 2 else "SM_Peak_1", x, y, math.degrees(ang) + 90.0,
              scale=(6.5, 5.5, 3.2 + (k % 4) * 0.6), z=ground(max(min(x, 7600), -9300), max(min(y, 7800), -9200)) - 250.0, collide=False, shadow=False)


# =====================================================================================================================
# Base lines and spawns
# =====================================================================================================================

# exits in the base line (X of their middle, 4 m wide) and the spawn starts (three groups: lanes A, B, C)
EXITS = [-6100.0, -3700.0, -1450.0, 1650.0, 3150.0]
SPAWN_POINTS = [(-6500, -4000), (-5400, -3950), (-3200, -3950), (-2200, -4000), (-400, -3950), (500, -4050), (2300, -4000), (1200, -4050)]


def build_bases():
    for side, sy in (("S", 1.0), ("N", -1.0)):
        folder("R4_03_Base_" + side)
        yl = -BASE_LINE * sy
        # the line: T-walls, a stack of two containers in lane C, gaps at the exits
        gaps = []
        for ex in EXITS:
            gaps.append((ex - 200.0 - X0, ex + 200.0 - X0))
        segs = [(X0 + 40, -100.0, "twall"), (-100.0, 1300.0, "containers"), (1300.0, X1 - 40, "twall")]
        for (a, b, kind) in segs:
            if kind == "twall":
                twall_run("Base_%s_Line_%d" % (side, int(a)), a, yl, b, yl, gaps=[(g0 - (a - X0), g1 - (a - X0)) for (g0, g1) in gaps])
            else:
                container("Base_%s_Cont_0" % side, a + 335.0, yl, 0.0, CONTAINER_COLORS[1 if sy > 0 else 4])
                container("Base_%s_Cont_1" % side, a + 335.0, yl, 0.0, CONTAINER_COLORS[0 if sy > 0 else 2], tier=1)
                container("Base_%s_Cont_2" % side, a + 1020.0, yl - 30 * sy, 0.0, CONTAINER_COLORS[3])
        # baffles behind the exits: no straight line from the field into the spawn area
        for k, ex in enumerate(EXITS):
            yb = -(BASE_LINE + 420.0) * sy
            twall_run("Base_%s_Baffle_%d" % (side, k), max(ex - 600.0, X0 + 150.0), yb, min(ex + 600.0, X1 - 60.0), yb, low=False)
            # sandbag guard post beside the exit, inside. Lot 22: against the foot of the wall (it stood 34 cm off it: who
            # jumped on the foot of the T-walls walked into the pocket between the wall and the bags and stayed wedged there)
            sandbags("Base_%s_Guard_%d" % (side, k), "WallCorner", ex + 330.0, -(BASE_LINE + 200.0) * sy, 180.0 if sy > 0 else -90.0)
        # spawn area dressing: tarp pallets, floodlights, fuel tank, generator cabinet
        for k, (x, y) in enumerate(((-6250, -4230), (-4700, -4150), (-2700, -4150), (200, -4200), (2950, -4200))):
            place("Base_%s_Pallet_%d" % (side, k), "MS:TarpPallet", x, y * sy, 15.0 * k)
        # fuel point: two tanks on the ground behind a chain-link fence open toward the base, its sign on the fence
        for k, fy in enumerate((-4270.0, -4140.0)):
            place("Base_%s_FuelTank_%d" % (side, k), "MS:FuelTank", -1600, fy * sy, 0, scale=1.6, ground_mode="center")
        for k, (fx, fy, fyaw) in enumerate(((-1600, -4035, 0.0), (-1810, -4190, 90.0), (-1390, -4190, 90.0))):
            kit_on_ground("Base_%s_FuelFence_%d" % (side, k), "SM_R4_FencePanel", fx, fy * sy, fyaw, sink=3.0, reach=140.0)
        post_sign("Base_%s_FuelSign" % side, "Fuel", -1930, -4010 * sy, 90.0 * sy, 70.0, 70.0, 170.0)
        # generator and its cabinet, crates on a pallet near the exits
        kit_on_ground("Base_%s_Generator" % side, "SM_R4_Generator", 1050, -4290 * sy, 0.0)
        place("Base_%s_Cabinet" % side, "WH:ElectricalCabinet", 760, -4300 * sy, 0 if sy > 0 else 180)
        for k, (cx, cy) in enumerate(((-4250, -4230), (2620, -4220))):
            place("Base_%s_CratePallet_%d" % (side, k), "WH:Pallet_Euro", cx, cy * sy, 20.0 * k)
            crates("Base_%s_Crates_%d" % (side, k), cx, cy * sy, 20.0 * k, (2, 2, 1), z=ground(cx, cy * sy) + 14.0)
        for k, x in enumerate((-5800, -2600, 900)):
            lamp_post("Base_%s_Flood_%d" % (side, k), x, -4330 * sy, 90.0 * sy, 120.0)
        # the way out of each exit is a restricted area for whoever comes the other way
        for k, ex in enumerate(EXITS[1:4]):
            wx, wy = ex + 330.0, -(BASE_LINE - 15.5) * sy
            sign_plate("Base_%s_Restricted_%d" % (side, k), "Restricted", wx, wy, ground(wx, wy) + 190.0, 90.0 * sy, 60.0, 60.0)
        ground_decal("Base_%s_Gravel_A" % side, "MudGravel", -5800, -3900 * sy, 2200, 900)
        ground_decal("Base_%s_Gravel_C" % side, "PackedDirt", 900, -3900 * sy, 3200, 900)
    folder("R4_03_Spawns")
    for team, sy, yaw in ((0, 1.0, 90.0), (1, -1.0, -90.0)):
        for index, (px, py) in enumerate(SPAWN_POINTS):
            y = py * sy
            start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px, y, ground(px, y) + 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
            start.set_editor_property("player_start_tag", unreal.Name("Team%d" % team))
            finish(start, "PlayerStart_Team%d_%d" % (team, index))


# =====================================================================================================================
# Lanes
# =====================================================================================================================

def mirrored(fn, *args, **kw):
    """Calls fn(side, sy, ...) for the south half then the north half"""
    for side, sy in (("S", 1.0), ("N", -1.0)):
        fn(side, sy, *args, **kw)


# distance from the middle of a cluster to its two bot points (half its depth plus the room of a character)
COVER_REACH = {"container": 215.0, "container2": 215.0, "rock": 215.0, "rockbig": 240.0, "tank": 170.0, "pallets": 150.0, "drums": 150.0, "hesco": 150.0, "hesco2": 150.0}


def covers(side, sy, items):
    """Cover clusters of one half: (label, kind, x, y, yaw) with y in the south half; each gets two bot cover points"""
    for (label, kind, x, y, yaw) in items:
        y *= sy
        # mirror: symmetric pieces turn by -yaw; the L of the corner sandbags (arms +X and -Y) by 90 - yaw
        yaw = yaw if sy > 0 else ((90.0 - yaw) if kind == "sbcorner" else -yaw)
        lab = "%s_%s" % (label, side)
        if kind == "twall2":
            dx, dy = rot(150.0, 0.0, yaw)
            twall_run(lab, x - dx, y - dy, x + dx, y + dy)
        elif kind == "twall3":
            dx, dy = rot(225.0, 0.0, yaw)
            twall_run(lab, x - dx, y - dy, x + dx, y + dy)
        elif kind == "jersey":
            jersey(lab, x, y, yaw)
        elif kind == "jersey2":
            dx, dy = rot(149.0, 0.0, yaw)
            jersey(lab + "_a", x - dx, y - dy, yaw)
            jersey(lab + "_b", x + dx, y + dy, yaw)
        elif kind == "hesco":
            # a row of three bastion cells (3.2 m), earth filled: the cover of an outpost
            kit_on_ground(lab, "SM_R4_Hesco3", x, y, yaw, sink=4.0, reach=150.0)
        elif kind == "hesco2":
            # four cells in a row (4.4 m): a row of three and a single one
            dx, dy = rot(1.0, 0.0, yaw)
            kit_on_ground(lab + "_a", "SM_R4_Hesco3", x - dx * 57.0, y - dy * 57.0, yaw, sink=4.0, reach=150.0)
            kit_on_ground(lab + "_b", "SM_R4_Hesco", x + dx * 166.0, y + dy * 166.0, yaw, sink=4.0, reach=50.0)
        elif kind in ("sbchest", "sbcorner"):
            sandbags(lab, {"sbchest": "Wall", "sbcorner": "WallCorner"}[kind], x, y, yaw)
        elif kind == "pallets":
            # tall tarped loads (1.35 m) side by side along the cover line, a lower one behind
            dx, dy = rot(84.0, 0.0, yaw)
            place(lab + "_a", "MS:TarpPallet", x - dx, y - dy, yaw, scale=(1.1, 1.1, 1.3), ground_mode="center")
            place(lab + "_b", "MS:TarpPallet", x + dx, y + dy, yaw + 4.0, scale=(1.1, 1.1, 1.3), ground_mode="center")
            dx, dy = rot(222.0, 25.0, yaw)
            place(lab + "_c", "MS:TarpPallet", x + dx, y + dy, yaw + 90.0)
        elif kind == "stillages":
            place(lab + "_a", "MS:Stillage", x, y, yaw)
            place(lab + "_b", "MS:Stillage", x, y, yaw + 3.0, zoff=76.0)
            dx, dy = rot(130.0, 0.0, yaw)
            place(lab + "_c", "MS:Stillage", x + dx, y + dy, yaw - 4.0)
        elif kind == "drums":
            # depot stack: four drums in a row on two pallets, a third pallet and three drums on top (2 m high over the
            # 1.8 m in the middle of the row), two loose drums at its end
            names = ("WH:Barrel_Green", "WH:Barrel_Blue", "WH:Barrel_GrayDented", "WH:Barrel_Gray")
            gz = ground(x, y) - 2.0
            pal_yaw, pal_h, drum_h = long_axis_yaw("WH:Pallet_Euro"), mesh_size("WH:Pallet_Euro")[2], mesh_size(names[0])[2]
            for k, ox in enumerate((-62.0, 62.0)):
                dx, dy = rot(ox, 0.0, yaw)
                place("%s_Pal%d" % (lab, k), "WH:Pallet_Euro", x + dx, y + dy, yaw + pal_yaw, z=gz)
            for k, ox in enumerate((-93.0, -31.0, 31.0, 93.0)):
                dx, dy = rot(ox, 0.0, yaw)
                place("%s_%d" % (lab, k), names[k], x + dx, y + dy, yaw + k * 23.0, z=gz + pal_h)
            for k, ox in enumerate((-62.0, 34.0)):
                dx, dy = rot(ox, 0.0, yaw)
                place("%s_PalTop%d" % (lab, k), "WH:Pallet_Euro", x + dx, y + dy, yaw + pal_yaw + (0.0 if k == 0 else 90.0), z=gz + pal_h + drum_h)
            for k, ox in enumerate((-93.0, -31.0, 31.0)):
                dx, dy = rot(ox, 0.0, yaw)
                place("%s_T%d" % (lab, k), names[3 - k], x + dx, y + dy, yaw + 50.0 + k * 37.0, z=gz + pal_h * 2.0 + drum_h)
            for k, (ox, oy) in enumerate(((160.0, 14.0), (172.0, -52.0))):
                dx, dy = rot(ox, oy, yaw)
                place("%s_L%d" % (lab, k), names[k + 1], x + dx, y + dy, yaw + k * 61.0)
        elif kind == "tank":
            # site fuel tank: the scan enlarged to 4.3 m (1.4 m high), sandbags at one end
            place(lab, "MS:FuelTank", x, y, yaw, scale=2.0, ground_mode="center")
            dx, dy = rot(275.0, 0.0, yaw)
            sandbags(lab + "_Bags", "Low", x + dx, y + dy, yaw + 90.0)
        elif kind == "tyres":
            # tyre wall: three columns of seven (1.4 m)
            tyre_h = mesh_size("MS:Tyre")[2] - 0.6
            for k in range(21):
                dx, dy = rot((k % 3 - 1) * 64.0, 0.0, yaw)
                place("%s_%02d" % (lab, k), "MS:Tyre", x + dx, y + dy, k * 31.0, z=ground(x, y) - 2.0 + (k // 3) * tyre_h)
            # flat faces for the pawns from the ground to the top of the wall (the tyres made a ladder)
            tyre_d = max(mesh_size("MS:Tyre")[0], mesh_size("MS:Tyre")[1])
            climb_guard(lab + "_ClimbGuard", x, y, yaw, 128.0 + tyre_d + 2.0, tyre_d + 2.0, ground(x, y) - 2.0, 7 * tyre_h + 2.0)
        elif kind == "rock":
            rock(lab, x, y, yaw, (1.3, 1.5, 1.7), -25.0)
        elif kind == "rockbig":
            rock(lab, x, y, yaw, (1.7, 1.7, 2.0), -35.0)
        elif kind == "container":
            container(lab, x, y, yaw, CONTAINER_COLORS[(int(abs(x)) // 300 + (1 if sy < 0 else 0)) % 5])
        elif kind == "container2":
            container(lab, x, y, yaw, CONTAINER_COLORS[(int(abs(x)) // 300) % 5])
            container(lab + "_Top", x, y, yaw, CONTAINER_COLORS[(int(abs(x)) // 300 + 2) % 5], tier=1)
        reach = COVER_REACH.get(kind, 160.0)
        if kind == "sbcorner":
            ex, ey = rot(85.0, -85.0, yaw)
            cover_point(lab + "_A", x + ex, y + ey)
        else:
            nx, ny = rot(0.0, reach, yaw)
            cover_point(lab + "_A", x + nx, y + ny)
            cover_point(lab + "_B", x - nx, y - ny)
        checks["covers"].append({"name": lab, "kind": kind, "x": x, "y": y, "yaw": yaw, "reach": reach})
        counts["covers"] += 1


def build_lane_a():
    folder("R4_10_LaneA_Quarry")
    # middle: the crawler crane parked across the lane and a stockpile: no line down the lane through the middle
    # crane turned 60 deg (a diagonal: angles to play around), a rock outcrop between it and the rim; passages of
    # 2.5 m along the quarry face, 2.5 m between the crane and the rock, 2 m along the rim
    place("A_Crane", "SM_Crane_1", -5850, 0, 60)
    rock("A_Outcrop", -4750, 0, 0, (1.3, 1.2, 1.3), -25.0)
    cover_point("A_Outcrop_S", -4750, -300)
    cover_point("A_Outcrop_N", -4750, 300)
    folder("R4_10_LaneA_Quarry/Covers")
    # staggered covers, each with a role (south half; mirrored north)
    mirrored(covers, [
        ("A_C1", "rockbig", -6300, -2050, 20),       # in front of the tower: the first cover leaving it
        ("A_C2", "twall2", -5450, -1900, 90),        # breaks the line tower -> rim, cover crossing toward the rim
        ("A_C3", "sbcorner", -6250, -900, -90),      # corner nest near the quarry face: watch the crane gap (north) and the lane (east)
        ("A_C4", "rock", -5200, -1050, 70),          # mid lane, crouch / lean
        ("A_C5", "pallets", -5450, -2750, 0),        # tower foot, east side, retreat cover
        ("A_C6", "hesco", -4850, -2600, 90),         # rim side lane, toward the B passage
        ("A_C7", "drums", -6000, -1350, 0),          # drum stack between the tower and the crane (uneven ground: a tall, narrow cover)
        ("A_C8", "container", -4900, -1500, 90),     # full cover along the lane, near the rim: a second, blind route
    ])
    # steel beams on trestles beside the loads of A_C7 (dressing of the crane yard)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        for k in range(4):
            place("A_Beams_%s_%d" % (side, k), "MS:IBeam", -6020, (-1620 - (k % 2) * 26.0) * sy, 3.0 * k, zoff=(k // 2) * 24.0)
        place("A_Beams_%s_Trestle" % side, "MS:Trestle", -5750, -1650 * sy, 20.0 * sy)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # CONTROL TOWER: two storeys, the upper floor sees north down lane A only (the east side is blind toward lane B)
        f = Frame(-6650.0, -3000.0 * sy, 0.0, sy)
        L, D = 900.0, 620.0
        openings = {(0, "S"): [(620.0, 780.0, "door")], (0, "E"): [(380.0, 540.0, "door")], (0, "N"): [(160.0, 320.0, "window")],
                    (1, "N"): [(130.0, 290.0, "window"), (380.0, 540.0, "window"), (630.0, 790.0, "window")], (1, "W"): [(380.0, 520.0, "window")]}
        style = {"wall": "Wall_Concrete", "trim": "Wall_Dark", "inner": "Wall_Interior", "number": 1 if sy > 0 else 2, "sign": "Tower", "sign_side": "E",
                 "shutter_paint": "Metal_Olive", "awnings": ("S", "E"),
                 "roof_kit": [("SM_R4_AntennaMast", 760.0, 500.0, 0.0), ("SM_R4_RoofUnit", 300.0, 200.0, 0.0), ("SM_R4_RoofHatch", 190.0, 335.0, 0.0),
                              ("SM_R4_RoofTarp", 540.0, 400.0, 0.0, (0.85, 0.85, 1.0))], "vents": [(600.0, 150.0), (150.0, 480.0)]}
        floors = concrete_building("A_Tower_" + side, f, L, D, 2, openings, style, stair=(120.0, 130.0, 1.0, 0.0),
                                   interior=[("WH:Workbench", 500.0, 543.0, 0.0, 0), ("WH:Locker", 830.0, 59.0, 0.0, 0), ("WH:StorageChest", 75.0, 442.0, 90.0, 0),
                                             ("MS:TarpPallet", 640.0, 390.0, 0.0, 1), ("WH:ElectricalCabinet", 850.0, 450.0, 90.0, 1),
                                             ("crates", 690.0, 535.0, 0.0, 0, (2, 1)), ("MS:TrashCan", 838.0, 300.0, 0.0, 0),
                                             ("crates", 265.0, 398.0, 90.0, 1, (2, 2, 1)), ("MS:KhakiBox", 60.0, 560.0, 0.0, 1), ("MS:CanBlue", 835.0, 560.0, 30.0, 1)],
                                   shots=(210.0,), power=[(450.0, 470.0)],
                                   furnish=[("SM_R4_Footlocker", 800.0, 566.0, "S", 0, 0.0), ("SM_R4_FoldingChair", 500.0, 465.0, "N", 0, 0.0),
                                            ("SM_R4_FoldingChair", 845.0, 350.0, "W", 1, 0.0), ("SM_R4_Footlocker", 585.0, 568.0, "S", 1, 0.0)],
                                   wall_items=[("SM_R4_Extinguisher", 870.0, 345.0, "W", 0), ("SM_R4_MapBoard", 745.0, 30.0, "N", 1)])
        for k, u in enumerate((210.0, 460.0, 710.0)):
            x, y = f.p(u, 520.0)
            cover_point("A_Tower_%s_Up%d" % (side, k), x, y, floors[1])
        x, y = f.p(450.0, 350.0)
        roam_point("A_Tower_%s_GF" % side, x, y, floors[0])
        x, y = f.p(450.0, 330.0)
        roam_point("A_Tower_%s_UF" % side, x, y, floors[1])
    folder("R4_10_LaneA_Quarry/Dressing")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # camouflage net over the corner nest of the quarry face, crates in it
        spawn_pivot("A_Net_%s" % side, "SM_R4_CamoNet", -6335.0, -985.0 * sy, ground(-6335.0, -985.0 * sy) - 10.0, 15.0 * sy, collide=False)
        crates("A_NestCrates_%s" % side, -6480.0, -1120.0 * sy, 30.0 * sy, (2, 1))
        post_sign("A_Danger_%s" % side, "Danger", -6560.0, -1750.0 * sy, 0.0, 80.0, 80.0, 180.0)
        for k, (x, y, yaw) in enumerate(((-5520.0, -780.0, 20.0), (-5650.0, -850.0, 75.0))):
            kit_on_ground("A_Reel_%s_%d" % (side, k), "SM_R4_CableReel", x, y * sy, yaw * sy)
        lamp_post("A_Lamp_%s" % side, -5100.0, -3120.0 * sy, 135.0 * sy, 90.0)
    folder("R4_10_LaneA_Quarry/Scatter")
    # flat rocks (39 to 43 cm at these scales: a character steps over 45 cm), rocky patches and stones strewn at the foot of the quarry face and along the rim
    scatter = random.Random(41)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        for k, (x, y, yaw, sc) in enumerate(((-5560, -2330, 30, 1.05), (-6620, -1500, 110, 1.1), (-4560, -2900, 60, 1.0), (-4600, -1250, 10, 1.1), (-4580, -480, 80, 1.0))):
            place("A_RockFlat_%s_%d" % (side, k), "MS:RockFlat", x, y * sy, yaw * sy, scale=sc, zoff=-6.0)
        for k in range(14):
            x, y = scatter.uniform(-6750.0, -4450.0), scatter.uniform(-3150.0, -150.0)
            place("A_Patch_%s_%d" % (side, k), "MS:RockPatch", x, y * sy, scatter.uniform(0, 360), scale=scatter.uniform(1.0, 1.8), zoff=-2.0, collide=False, shadow=False)
        for k in range(24):
            x, y = scatter.uniform(-6800.0, -4400.0), scatter.uniform(-3200.0, -100.0)
            place("A_Stone_%s_%d" % (side, k), "MS:Stones", x, y * sy, scatter.uniform(0, 360), scale=scatter.uniform(1.6, 3.4), zoff=-4.0, collide=False, shadow=False)
    folder("R4_10_LaneA_Quarry/Ground")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        ground_decal("A_Sand_%s" % side, "Sand", -5800, -1800 * sy, 2600, 2000, 10)
        ground_decal("A_Gravel_%s" % side, "MudGravel", -5300, -600 * sy, 1600, 1200, 30)
        for k, (x, y) in enumerate(((-6900, -1900), (-5600, -3000), (-4700, -700))):
            place("A_Stones_%s_%d" % (side, k), "SM_Stones_2", x, y * sy, k * 70.0, scale=3.0, collide=False)
            place("A_DryGrass_%s_%d" % (side, k), "SM_Plant_%d" % (1 + k % 4), x + 200, y * sy + 150, k * 40.0, scale=1.5, collide=False, shadow=False)


def build_rim():
    """The rim of the plateau (X -43 m): T-walls and sandbags, passages at Y -20, 0, +20 m"""
    folder("R4_15_Rim")
    xr = -4330.0
    # rows between the passages (each passage 4.5 m wide)
    for (ya, yb) in ((-3250, -2250), (-1750, -230), (230, 1750), (2250, 3250)):
        twall_run("Rim_%d" % ya, xr, ya, xr, yb, low=True)
    for label, bottom, via, top in (("Rim_Passage_S", (-3450.0, -1500.0), [(-3850.0, -2000.0)], (-4700.0, -2000.0)),
                                    ("Rim_Passage_Mid", (-3300.0, 1150.0), [(-3950.0, 800.0), (-4080.0, 120.0)], (-4480.0, 0.0)),
                                    ("Rim_Passage_N", (-3450.0, 1500.0), [(-3850.0, 2000.0)], (-4700.0, 2000.0))):
        checks["stairs"].append({"name": label, "top": [top[0], top[1], ground(*top)], "bottom": [bottom[0], bottom[1], ground(*bottom)],
                                 "via": [[wx, wy, ground(wx, wy)] for (wx, wy) in via], "scale": 1.0})
    for side, sy in (("S", 1.0), ("N", -1.0)):
        sandbags("Rim_Nest_%s" % side, "Wall", xr - 160.0, -1000.0 * sy, 90.0)
        spawn_pivot("Rim_Net_%s" % side, "SM_R4_CamoNet", xr - 330.0, -1000.0 * sy, ground(xr - 330.0, -1000.0 * sy) - 10.0, 0.0, collide=False)
        ground_decal("Rim_Path_%s" % side, "MudGravel", xr, -2000 * sy, 1400, 700)
    ground_decal("Rim_Path_C", "MudGravel", xr, 0, 1400, 700)


def build_lane_b():
    folder("R4_20_LaneB_Crusher")
    # middle: the tank wagon along the lane (splits it: a narrow flank along the rim, the main yard east), a container
    # across further east, the conveyor overhead
    place("B_TankWagon", "SM_FuelTank", -3550, 0, 0)
    container("B_Mid_Container", -2200, 0, 90.0, "Red")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        place("B_Silo_%s" % side, "SM_Silo_3", -1450, -2600 * sy, 0, collide=True)
        # Lot 22: the strip between the silo and the wall of the base (1.8 m, narrower than a player between the legs of
        # the silo) is closed with sandbags on both sides of the exit: the paths went through it and the player stayed held
        for k, x in enumerate((-1930.0, -1725.0, -1205.0)):
            sandbags("B_SiloStrip_%s_%d" % (side, k), "Wall", x, -3148.0 * sy, 90.0)
    folder("R4_20_LaneB_Crusher/Covers")
    mirrored(covers, [
        ("B_C1", "tank", -2900, -900, 0),           # in front of the wagon end: lean toward the middle
        ("B_C2", "stillages", -3950, -1600, 90),    # flank strip along the rim, crouch
        ("B_C3", "drums", -2350, -1250, 0),         # crusher north door: first cover leaving it (drum stack, the yard slopes)
        ("B_C4", "hesco2", -1700, -650, 90),        # east edge, toward lane C: a bastion wall
        ("B_C5", "pallets", -3500, -2700, 90),      # west of the crusher, base side
        ("B_C6", "container", -1250, -1500, 90),    # north of the silo: blocks the line along the slope
    ])
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # CRUSHER HOUSE: two storeys on the mid bench (raised floor on the slope); windows to the middle on both floors,
        # doors on the four sides (B west, C east, base south, middle north)
        f = Frame(-3300.0, -2600.0 * sy, 0.0, sy)
        L, D = 1200.0, 800.0
        openings = {(0, "W"): [(320.0, 480.0, "door")], (0, "E"): [(420.0, 580.0, "door")], (0, "N"): [(160.0, 340.0, "window"), (820.0, 980.0, "door")],
                    (0, "S"): [(200.0, 360.0, "door")],
                    (1, "N"): [(130.0, 310.0, "window"), (500.0, 680.0, "window"), (880.0, 1060.0, "window")],
                    (1, "E"): [(300.0, 460.0, "window")], (1, "W"): [(300.0, 460.0, "window")]}
        style = {"wall": "Wall_Gray", "inner": "Wall_Interior", "number": 3 if sy > 0 else 4, "sign": "Crusher", "sign_side": "N", "shutter_paint": "Steel_Rusted",
                 "roof_kit": [("SM_R4_WaterTank", 1030.0, 180.0, 0.0), ("SM_R4_RoofUnit", 420.0, 520.0, 90.0), ("SM_R4_RoofShed_600", 340.0, 400.0, 0.0, (1.0, 1.3, 1.0)),
                              ("SM_R4_RoofVent", 780.0, 300.0, 0.0), ("SM_R4_RoofHatch", 900.0, 430.0, 90.0)],
                 "vents": [(200.0, 200.0), (820.0, 600.0), (980.0, 600.0)]}
        floors = concrete_building("B_Crusher_" + side, f, L, D, 2, openings, style, stair=(440.0, 115.0, 1.0, 0.0),
                                   interior=[("WH:Workbench", 430.0, 723.0, 0.0, 0), ("WH:ShelvingUnit", 650.0, 729.0, 0.0, 0), ("WH:Locker", 1130.0, 150.0, 90.0, 0),
                                             ("MS:Stillage", 1050.0, 650.0, 0.0, 0), ("WH:StorageChest", 120.0, 150.0, 90.0, 1), ("MS:TarpPallet", 960.0, 440.0, 90.0, 1),
                                             ("WH:Workbench", 405.0, 723.0, 0.0, 1),
                                             ("MS:PlasticDrum", 95.0, 710.0, 0.0, 0), ("MS:PlasticDrum", 100.0, 640.0, 40.0, 0), ("MS:GasBottle", 1142.0, 705.0, 0.0, 0),
                                             ("MS:CageLow", 205.0, 250.0, 0.0, 0), ("MS:Propane", 1135.0, 640.0, 0.0, 0), ("MS:Hose", 560.0, 735.0, 0.0, 0),
                                             ("crates", 760.0, 725.0, 0.0, 1, (2, 2, 1)), ("MS:Propane", 1138.0, 620.0, 0.0, 1), ("MS:Bin", 1140.0, 720.0, 0.0, 1),
                                             ("MS:KhakiBox", 250.0, 80.0, 0.0, 1)],
                                   steps=[("W", 400.0), ("E", 500.0), ("N", 900.0), ("S", 280.0)], shots=(220.0, 590.0), power=[(600.0, 600.0)],
                                   furnish=[("SM_R4_Shelving", 1020.0, 53.0, "N", 0, 0.0), ("SM_R4_SteelDesk", 100.0, 75.0, "N", 0, 0.0),
                                            ("SM_R4_FoldingChair", 100.0, 150.0, "S", 0, 0.0),
                                            ("SM_R4_FoldingTable", 290.0, 440.0, "S", 1, 0.0), ("SM_R4_RadioSet", 290.0, 440.0, "S", 1, 74.0),
                                            ("SM_R4_FoldingChair", 240.0, 380.0, "N", 1, 0.0), ("SM_R4_FoldingChair", 340.0, 500.0, "S", 1, 0.0),
                                            ("SM_R4_Footlocker", 1130.0, 520.0, "W", 1, 0.0)],
                                   wall_items=[("SM_R4_Extinguisher", 30.0, 530.0, "E", 0), ("SM_R4_Whiteboard", 30.0, 200.0, "E", 0), ("SM_R4_MapBoard", 30.0, 590.0, "E", 1)])
        for k, u in enumerate((220.0, 590.0, 970.0)):
            x, y = f.p(u, 680.0)
            cover_point("B_Crusher_%s_Up%d" % (side, k), x, y, floors[1])
        x, y = f.p(400.0, 400.0)
        roam_point("B_Crusher_%s_GF" % side, x, y, floors[0])
        x, y = f.p(300.0, 600.0)
        roam_point("B_Crusher_%s_UF" % side, x, y, floors[1])
    folder("R4_20_LaneB_Crusher/Dressing")
    scatter = random.Random(42)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # against the base side wall of the crusher (the strip between the crusher and the silo is a way through: a
        # generator and a reel there stopped a bot for twenty seconds)
        kit_on_ground("B_Generator_%s" % side, "SM_R4_Generator", -2450.0, -2672.0 * sy, 0.0)
        kit_on_ground("B_Reel_%s" % side, "SM_R4_CableReel", -2240.0, -2690.0 * sy, 10.0 * sy)
        lamp_post("B_Lamp_%s" % side, -3080.0, -1450.0 * sy, 0.0 if sy > 0 else 0.0, 100.0)
        crates("B_Crates_%s" % side, -3420.0, -2950.0 * sy, 80.0 * sy, (2, 1))
        # concrete rings stacked by the yard, cages by the flank, bottles by the generator
        for k in range(3):
            place("B_Ring_%s_%d" % (side, k), "MS:ConcreteRing", -3660.0, -1120.0 * sy, 20.0 * k, zoff=k * 15.5)
        place("B_Ring_%s_3" % side, "MS:ConcreteRing", -3560.0, -1060.0 * sy, 50.0)
        for k in range(2):
            place("B_Cage_%s_%d" % (side, k), "MS:CageLow", -4040.0, -1780.0 * sy, 5.0 * k, zoff=k * 43.0)
        place("B_Propane_%s" % side, "MS:Propane", -2610.0, -2640.0 * sy, 0.0)
        place("B_GasBottle_%s" % side, "MS:GasBottle", -2665.0, -2632.0 * sy, 0.0)
        decal_at("B_MudCables_%s" % side, KIT + "Materials/Decals/MI_R4_Decal_MudCables", -2350.0, -2760.0 * sy, ground(-2350.0, -2760.0 * sy) + 80, 240, 120, yaw=80, depth=150)
        for k in range(10):
            x, y = scatter.uniform(-4250.0, -1250.0), scatter.uniform(-3150.0, -250.0)
            place("B_Stone_%s_%d" % (side, k), "MS:Stones", x, y * sy, scatter.uniform(0, 360), scale=scatter.uniform(1.6, 3.0), zoff=-4.0, collide=False, shadow=False)
    folder("R4_20_LaneB_Crusher/Ground")
    ground_decal("B_Gravel_Mid", "MudGravel", -2900, 0, 2600, 2400)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        ground_decal("B_Dirt_%s" % side, "PackedDirt", -2600, -1500 * sy, 2600, 1400, 5)
        decal_at("B_Oil_%s" % side, KIT + "Materials/Decals/MI_R4_Decal_OilPuddle", -3550, -500 * sy, ground(-3550, -500 * sy) + 80, 180, 90, yaw=20, depth=150)
        decal_at("B_Rubble_%s" % side, KIT + "Materials/Decals/MI_R4_Decal_Rubble", -2100, -2700 * sy, ground(-2100, -2700 * sy) + 80, 220, 110, yaw=0, depth=150)


def build_lane_c():
    folder("R4_30_LaneC_Compound")
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # BARRACKS: two storeys, two rooms per floor (inner wall with a doorway), stair along the south wall
        f = Frame(-250.0, -2650.0 * sy, 0.0, sy)
        L, D = 1600.0, 800.0
        openings = {(0, "W"): [(320.0, 480.0, "door")], (0, "E"): [(320.0, 480.0, "door")],
                    (0, "N"): [(220.0, 380.0, "door"), (560.0, 740.0, "window"), (1000.0, 1180.0, "window"), (1300.0, 1460.0, "door")],
                    (0, "S"): [(420.0, 580.0, "door"), (140.0, 300.0, "window")],
                    (1, "N"): [(150.0, 330.0, "window"), (520.0, 700.0, "window"), (930.0, 1110.0, "window"), (1290.0, 1470.0, "window")],
                    (1, "S"): [(250.0, 410.0, "window")], (1, "E"): [(320.0, 480.0, "window")], (1, "W"): [(320.0, 480.0, "window")]}
        style = {"wall": "Wall_Sand", "inner": "Wall_Interior", "number": 5 if sy > 0 else 6, "lamp_color": (1.0, 0.88, 0.70), "sign": "Barracks", "sign_side": "N",
                 "shutter_paint": "Metal_Olive",
                 "roof_kit": [("SM_R4_WaterTank", 1420.0, 620.0, 0.0), ("SM_R4_WaterTank", 1240.0, 630.0, 30.0), ("SM_R4_RoofUnit", 500.0, 300.0, 0.0), ("SM_R4_SatDish", 1500.0, 240.0, 200.0),
                              ("SM_R4_RoofShed_900", 520.0, 400.0, 0.0, (1.0, 1.3, 1.0)), ("SM_R4_SolarPanels", 1300.0, 330.0, 0.0)],
                 "vents": [(900.0, 200.0), (1100.0, 200.0), (300.0, 600.0)]}
        floors = concrete_building("C_Barracks_" + side, f, L, D, 2, openings, style, stair=(800.0, 115.0, 1.0, 0.0),
                                   partitions=[(640.0, 30.0, 640.0, 770.0, [(420.0, 580.0)])],
                                   interior=[("WH:Locker", 60.0, 120.0, 90.0, 0), ("WH:Locker", 60.0, 190.0, 90.0, 0), ("WH:Workbench", 470.0, 723.0, 0.0, 0),
                                             ("WH:StorageChest", 1525.0, 640.0, 90.0, 0), ("MS:TarpPallet", 880.0, 650.0, 0.0, 0), ("WH:ShelvingUnit", 1440.0, 80.0, 0.0, 0),
                                             ("WH:Locker", 1541.0, 545.0, 90.0, 1), ("WH:StorageChest", 120.0, 76.0, 0.0, 1), ("WH:Workbench", 1200.0, 723.0, 0.0, 1),
                                             ("MS:JerryCan", 1400.0, 160.0, 0.0, 0),
                                             ("WH:Locker", 600.0, 250.0, 90.0, 0), ("WH:Locker", 600.0, 322.0, 90.0, 0), ("MS:TrashCan", 692.0, 380.0, 0.0, 0),
                                             ("crates", 1240.0, 720.0, 0.0, 0, (2, 1)), ("MS:CanBlue", 1530.0, 250.0, 0.0, 0), ("MS:KhakiBox", 60.0, 620.0, 0.0, 0),
                                             ("WH:Locker", 682.0, 250.0, 90.0, 1), ("WH:Locker", 682.0, 322.0, 90.0, 1), ("MS:TarpPallet", 300.0, 400.0, 0.0, 1),
                                             ("crates", 440.0, 720.0, 0.0, 1, (2, 1)), ("MS:TrashCan", 1535.0, 660.0, 0.0, 1)],
                                   shots=(240.0, 610.0), power=[(400.0, 650.0), (1150.0, 650.0)],
                                   furnish=[("SM_R4_CampBed", 300.0, 205.0, "N", 0, 0.0), ("SM_R4_CampBed", 300.0, 335.0, "N", 0, 0.0),
                                            ("SM_R4_Footlocker", 425.0, 205.0, "W", 0, 0.0), ("SM_R4_Footlocker", 425.0, 335.0, "W", 0, 0.0),
                                            ("SM_R4_FoldingTable", 1000.0, 270.0, "S", 0, 0.0), ("SM_R4_FoldingChair", 960.0, 345.0, "N", 0, 0.0),
                                            ("SM_R4_FoldingChair", 1040.0, 345.0, "N", 0, 0.0),
                                            ("SM_R4_CampBed", 525.0, 64.0, "N", 1, 0.0), ("SM_R4_CampBed", 64.0, 222.0, "E", 1, 0.0), ("SM_R4_CampBed", 64.0, 580.0, "E", 1, 0.0),
                                            ("SM_R4_Footlocker", 125.0, 165.0, "E", 1, 0.0), ("SM_R4_Footlocker", 525.0, 125.0, "N", 1, 0.0),
                                            ("SM_R4_Footlocker", 125.0, 620.0, "E", 1, 0.0),
                                            ("SM_R4_FoldingTable", 950.0, 480.0, "S", 1, 0.0), ("SM_R4_RadioSet", 950.0, 480.0, "S", 1, 74.0),
                                            ("SM_R4_FoldingChair", 900.0, 555.0, "S", 1, 0.0), ("SM_R4_FoldingChair", 1000.0, 405.0, "N", 1, 0.0),
                                            ("SM_R4_CampBed", 815.0, 736.0, "S", 1, 0.0), ("SM_R4_Footlocker", 815.0, 670.0, "S", 1, 0.0)],
                                   wall_items=[("SM_R4_Whiteboard", 650.0, 250.0, "E", 0), ("SM_R4_Extinguisher", 1570.0, 500.0, "W", 0), ("SM_R4_MapBoard", 650.0, 670.0, "E", 1)])
        for k, u in enumerate((240.0, 610.0, 1020.0, 1380.0)):
            x, y = f.p(u, 680.0)
            cover_point("C_Barracks_%s_Up%d" % (side, k), x, y, floors[1])
        # Lot 22: the point of the west room moved north of the camp beds
        for k, (u, v) in enumerate(((330.0, 470.0), (1100.0, 400.0))):
            x, y = f.p(u, v)
            roam_point("C_Barracks_%s_GF%d" % (side, k), x, y, floors[0])
        x, y = f.p(400.0, 600.0)
        roam_point("C_Barracks_%s_UF" % side, x, y, floors[1])
        # MOTOR POOL GARAGE: one storey, corrugated cladding over a concrete plinth, a bay toward the middle, a door
        # toward the alley, a door to the base; truck and workshop inside
        f = Frame(1950.0, -2450.0 * sy, 0.0, sy)
        L, D = 1150.0, 1050.0
        openings = {(0, "N"): [(300.0, 750.0, "bay")], (0, "W"): [(250.0, 410.0, "door"), (700.0, 860.0, "window")], (0, "S"): [(780.0, 940.0, "door")],
                    (0, "E"): [(450.0, 610.0, "door")]}
        style = {"wall": "WH:Metal_Cladding", "plinth": "Wall_Dark", "band": "Wall_Dark", "inner": "Wall_Interior", "bay_top": 340.0, "leaves": False,
                 "roof": "WH:Metal_PaintedDark", "number": 7 if sy > 0 else 8, "sign": "MotorPool", "sign_side": "N", "shutters": True, "shutter_paint": "Steel_Rusted",
                 "roof_kit": [("SM_R4_RoofUnit", 850.0, 300.0, 0.0), ("SM_R4_RoofVent", 300.0, 420.0, 0.0), ("SM_R4_RoofVent", 620.0, 420.0, 180.0),
                              ("SM_R4_SolarPanels", 860.0, 720.0, 0.0)], "vents": [(300.0, 800.0), (500.0, 800.0)]}
        concrete_building("C_Garage_" + side, f, L, D, 1, openings, style,
                          interior=[("WH:Workbench", 77.0, 942.0, 90.0, 0), ("WH:ShelvingUnit", 1079.0, 250.0, 90.0, 0), ("MS:Stillage", 1040.0, 965.0, 0.0, 0),
                                    ("MS:JerryCan", 930.0, 990.0, 20.0, 0), ("MS:Trestle", 560.0, 820.0, 0.0, 0), ("MS:IBeam", 560.0, 600.0, 0.0, 0),
                                    ("WH:ShelvingUnit", 1079.0, 760.0, 90.0, 0), ("MS:TarpPallet", 150.0, 150.0, 0.0, 0),
                                    ("MS:Tyre", 1058.0, 402.0, 0.0, 0), ("MS:GasBottle", 60.0, 600.0, 0.0, 0), ("MS:GasBottle", 62.0, 652.0, 0.0, 0),
                                    ("MS:TowBar", 480.0, 300.0, 25.0, 0), ("MS:TruckAirTank", 800.0, 250.0, 70.0, 0), ("MS:PlasticDrum", 1062.0, 85.0, 0.0, 0),
                                    ("MS:AirTank", 330.0, 100.0, 0.0, 0), ("MS:DriveShaft", 700.0, 560.0, 110.0, 0), ("MS:Muffler", 860.0, 520.0, 40.0, 0),
                                    ("MS:UProfile", 560.0, 640.0, 4.0, 0), ("MS:IBeamShort", 420.0, 610.0, 80.0, 0)],
                          furnish=[("SM_R4_Shelving", 560.0, 53.0, "N", 0, 0.0), ("SM_R4_Shelving", 690.0, 53.0, "N", 0, 0.0), ("SM_R4_SteelDesk", 70.0, 496.0, "E", 0, 0.0),
                                   ("SM_R4_FoldingChair", 150.0, 496.0, "W", 0, 0.0), ("SM_R4_CableRun", 940.0, 700.0, "E", 0, 0.0)],
                          wall_items=[("SM_R4_Extinguisher", 1120.0, 634.0, "W", 0), ("SM_R4_Whiteboard", 30.0, 496.0, "E", 0)])
        x, y = f.p(560.0, 350.0)
        decal_at("C_Garage_%s_Oil" % side, KIT + "Materials/Decals/MI_R4_Decal_OilPuddle", x, y, ground(x, y) + 120, 200, 100, yaw=90, depth=200)
        x, y = f.p(200.0, 300.0)
        roam_point("C_Garage_%s" % side, x, y)
        # tyres and beams of the workshop against the garage, outside (west)
        x, y = f.p(-180.0, 130.0)
        place("C_Garage_%s_Tyres" % side, "MS:Tyre", x, y, 0)
    folder("R4_30_LaneC_Compound/Center")
    # COMMAND POST: in the middle, four doors, windows on every side; antenna on the roof. Lot 23: two storeys. The
    # upper floor is the high place of lane C, between the two barracks: its windows look at the flag of the lane (east),
    # the street (west) and the upper windows of both barracks, which look back at it (north and south). A stair in the
    # middle of the single room of the ground floor goes up to it
    f = Frame(250.0, -450.0, 0.0, 1.0)
    L, D = 1100.0, 900.0
    openings = {(0, "W"): [(370.0, 530.0, "door")], (0, "E"): [(370.0, 530.0, "door")],
                (0, "S"): [(150.0, 310.0, "door"), (720.0, 900.0, "window")], (0, "N"): [(150.0, 310.0, "door"), (720.0, 900.0, "window")],
                (1, "N"): [(140.0, 320.0, "window"), (770.0, 950.0, "window")], (1, "S"): [(140.0, 320.0, "window"), (770.0, 950.0, "window")],
                (1, "W"): [(150.0, 300.0, "window"), (600.0, 750.0, "window")], (1, "E"): [(150.0, 300.0, "window"), (600.0, 750.0, "window")]}
    style = {"wall": "Wall_Olive", "inner": "Wall_Interior", "number": 0, "lamp_color": (1.0, 0.88, 0.70), "sign": "CommandPost", "sign_side": "S", "shutter_paint": "Metal_Sand",
             "awnings": ("S", "N", "W", "E"),
             "roof_kit": [("SM_R4_AntennaMast", 900.0, 600.0, 0.0), ("SM_R4_SatDish", 250.0, 650.0, 160.0), ("SM_R4_SatDish", 430.0, 700.0, 250.0), ("SM_R4_RoofUnit", 500.0, 250.0, 0.0),
                          ("SM_R4_RoofHatch", 140.0, 220.0, 0.0), ("SM_R4_SolarPanels", 720.0, 400.0, 0.0)],
             "vents": [(850.0, 200.0)]}
    cp_floors = concrete_building("C_CommandPost", f, L, D, 2, openings, style, stair=(300.0, 450.0, 1.0, 0.0),
                      interior=[("WH:ElectricalCabinet", 60.0, 150.0, 90.0, 0), ("WH:Locker", 1040.0, 200.0, 90.0, 0),
                                ("crates", 450.0, 805.0, 0.0, 0, (2, 1)), ("MS:KhakiBox", 62.0, 700.0, 0.0, 0), ("MS:KhakiBox", 60.0, 770.0, 15.0, 0),
                                ("WH:Locker", 1040.0, 275.0, 90.0, 0), ("MS:TrashCan", 610.0, 800.0, 0.0, 0), ("MS:CanBlue", 1040.0, 800.0, 0.0, 0),
                                ("WH:StorageChest", 700.0, 250.0, 0.0, 1), ("MS:KhakiBox", 60.0, 450.0, 0.0, 1)],
                      furnish=[("SM_R4_SteelDesk", 430.0, 71.0, "N", 0, 0.0), ("SM_R4_RadioSet", 430.0, 60.0, "N", 0, 76.0), ("SM_R4_FoldingChair", 430.0, 150.0, "S", 0, 0.0),
                               ("SM_R4_Footlocker", 360.0, 845.0, "S", 0, 0.0),
                               ("SM_R4_CampBed", 1036.0, 660.0, "W", 0, 0.0), ("SM_R4_Footlocker", 955.0, 700.0, "W", 0, 0.0),
                               ("SM_R4_SteelDesk", 560.0, 71.0, "N", 1, 0.0), ("SM_R4_Monitors", 560.0, 71.0, "N", 1, 77.0), ("SM_R4_FoldingChair", 560.0, 150.0, "S", 1, 0.0),
                               ("SM_R4_CampBed", 550.0, 830.0, "S", 1, 0.0)],
                      wall_items=[("SM_R4_Whiteboard", 30.0, 270.0, "E", 0), ("SM_R4_Extinguisher", 1070.0, 700.0, "W", 0), ("SM_R4_MapBoard", 30.0, 450.0, "E", 1)],
                      power=[(700.0, 650.0)])
    x, y = f.p(900.0, 600.0)
    lamp_light("point", "C_CommandPost_Beacon", x + 9.0, y, cp_floors[-1] + STOREY + 665.0, 9.0, lc(1.0, 0.06, 0.03), 700.0, draw_distance=12000.0)
    for k, (u, v) in enumerate(((150.0, 230.0), (900.0, 250.0))):
        x, y = f.p(u, v)
        roam_point("C_CommandPost_%d" % k, x, y, cp_floors[0])
        cover_point("C_CommandPost_%d" % k, x, y, cp_floors[0])
    # Lot 23: the upper floor, a point to go to and its windows to watch from (north, south, east, west)
    x, y = f.p(700.0, 650.0)
    roam_point("C_CommandPost_UF", x, y, cp_floors[1])
    for k, (u, v) in enumerate(((230.0, 820.0), (860.0, 820.0), (230.0, 80.0), (860.0, 80.0), (1020.0, 225.0), (1020.0, 675.0), (80.0, 225.0), (80.0, 675.0))):
        x, y = f.p(u, v)
        cover_point("C_CommandPost_Up%d" % k, x, y, cp_floors[1])
    for side, sy in (("S", 1.0), ("N", -1.0)):
        # a truck parked in front of each garage bay: a long, full cover at the mouth of the motor pool
        place("C_Truck_%s" % side, "SM_OldTruck_1" if sy > 0 else "SM_OldTruck_2", 2070, -1100 * sy, 0)
    folder("R4_30_LaneC_Compound/Covers")
    mirrored(covers, [
        ("C_C1", "container2", 1650.0, -2150.0, 90),   # container alley between the barracks and the garage (west wall)
        ("C_C2", "hesco", 300.0, -1400.0, 0),          # barracks north doors: first cover toward the middle
        ("C_C3", "pallets", 1200.0, -1300.0, 0),       # between barracks and command post, waist high
        ("C_C4", "jersey2", -550.0, -1300.0, 90),      # the west street (slope foot): breaks the long line
        ("C_C5", "drums", 1650.0, -1560.0, 0),         # north end of the container alley
        ("C_C6", "tyres", 2350.0, -650.0, 0),          # checkpoint, east road
        ("C_C7", "hesco", 2600.0, -250.0, 0),          # checkpoint chicane on the east road
        ("C_C8", "stillages", -700.0, -2400.0, 0),     # west of the barracks, base side
        ("C_C9", "container", 3000.0, -650.0, 0),      # east road: closes the line along the east wall, go round by the checkpoint
                                                       # (1 m further from the truck than in Lot 19: the way round was 1.05 m wide, closed for the bots)
        ("C_C10", "container", -800.0, -600.0, 90),    # west street, middle: the container across the long line
        ("C_C11", "sbcorner", 100.0, -700.0, 0),       # south-west corner of the command post
    ])
    folder("R4_30_LaneC_Compound/Ground")
    ground_decal("C_Asphalt_Road", "Asphalt", 2700, 0, 1300, 8400)
    ground_decal("C_Concrete_Yard", "Concrete", 800, 0, 2600, 1500)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        ground_decal("C_Concrete_Barracks_%s" % side, "Concrete", 550, -1650 * sy, 1800, 500)
        ground_decal("C_Dirt_West_%s" % side, "PackedDirt", -700, -1600 * sy, 900, 2600)
        place("C_Manhole_%s" % side, "MS:Manhole", 900, -1000 * sy, 0, collide=False)
        place("C_Grate_%s" % side, "MS:Grate", 2050, -700 * sy, 90, collide=False)
        place("C_SteelPlate_%s" % side, "MS:SteelPlate", 2700, -2000 * sy, 0, collide=False)
        decal_at("C_OilTrail_%s" % side, KIT + "Materials/Decals/MI_R4_Decal_OilTrails", 2650, -1400 * sy, ground(2650, -1400 * sy) + 80, 200, 100, yaw=90, depth=150)
        for k, (x, y) in enumerate(((-200, -1500), (1550, -2700))):
            place("C_Sheet_%s_%d" % (side, k), "MS:SheetRusty" if k else "MS:SheetGalv", x, y * sy, 30.0 * k + 10, collide=False)
        # lamps on poles along the street
        for k, (x, y, yaw) in enumerate(((-930.0, -1750.0, 0.0), (1850.0, -1345.0, 180.0))):
            lamp_post("C_StreetLamp_%s_%d" % (side, k), x, y * sy, yaw, 100.0)
        # checkpoint on the east road: sign, wire across the closed half of the road
        post_sign("C_Checkpoint_%s" % side, "Checkpoint", 2260.0, -330.0 * sy, -90.0 * sy, 200.0, 50.0, 240.0)
        post_sign("C_Speed_%s" % side, "Speed", 3290.0, -2900.0 * sy, 90.0 * sy, 70.0, 70.0, 170.0)
        kit_on_ground("C_Wire_%s" % side, "SM_R4_Concertina", 3080.0, -330.0 * sy, 0.0, sink=3.0, reach=140.0)
        crates("C_Crates_%s" % side, 1420.0, -1120.0 * sy, 10.0 * sy, (2, 2, 1))
        # litter and what a compound leaves lying: bins by the doors, plates and covers on the ground, papers, chips
        place("C_Bin_%s_0" % side, "MS:TrashCan", 185.0, -1812.0 * sy, 0.0)
        place("C_Bin_%s_1" % side, "MS:TrashCan", 1300.0, -2690.0 * sy, 40.0)
        place("C_Drum_%s" % side, "MS:PlasticDrum", 2015.0, -1352.0 * sy, 0.0)
        place("C_PlatePierced_%s" % side, "MS:PlatePierced", 2380.0, -1250.0 * sy, 30.0, collide=False)
        place("C_SteelCover_%s" % side, "MS:SteelCover", 420.0, -1250.0 * sy, 0.0, collide=False)
        place("C_Hose_%s" % side, "MS:Hose", 1900.0, -1340.0 * sy, 0.0, collide=False)
        decal_at("C_Papers_%s" % side, KIT + "Materials/Decals/MI_R4_Decal_Papers", 250.0, -1750.0 * sy, ground(250.0, -1750.0 * sy) + 60, 150, 75, yaw=20, depth=120)
        decal_at("C_Trash_%s" % side, KIT + "Materials/Decals/MI_R4_Decal_Trash", 1500.0, -2620.0 * sy, ground(1500.0, -2620.0 * sy) + 60, 150, 75, yaw=100, depth=120)
        decal_at("C_Chips_%s" % side, KIT + "Materials/Decals/MI_R4_Decal_WoodChips", 2250.0, -1280.0 * sy, ground(2250.0, -1280.0 * sy) + 60, 80, 160, yaw=0, depth=120)
    kit_on_ground("C_Generator", "SM_R4_Generator", 130.0, 210.0, 90.0)
    spawn_pivot("C_Net_CP", "SM_R4_CamoNet", 1620.0, 0.0, ground(1620.0, 0.0) - 10.0, 0.0, collide=False)


# =====================================================================================================================
# Gameplay: roam points, nav bounds, review cameras
# =====================================================================================================================

def cable_between(label, mesh_name, a, b):
    """Wires from a to b: the cable meshes span 10 m along their X and are scaled to the distance"""
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    sm = r1.mesh(mesh_name)
    if sm is None or dist < 50.0:
        return None
    actor = eas.spawn_actor_from_object(sm, unreal.Vector(*a), unreal.Rotator(roll=0, pitch=math.degrees(math.atan2(dz, math.hypot(dx, dy))), yaw=math.degrees(math.atan2(dy, dx))))
    actor.set_actor_scale3d(unreal.Vector(dist / 1000.0, 1.0, 1.0))
    comp = actor.static_mesh_component
    comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("can_ever_affect_navigation", False)
    comp.set_cast_shadow(False)
    finish(actor, label)
    stats["meshes"] += 1
    return actor


def build_site_lines():
    """Lot 21: power lines along the east road and along the quarry face. Tall, thin, and they tie the place together"""
    if not FACADE_KIT:
        return
    folder("R4_60_Site")
    for line, x, ys, transformers in (("East", 3262.0, (-3000.0, -1800.0, -600.0, 600.0, 1800.0, 3000.0), (1, 4)), ("West", -6900.0, (-1900.0, -640.0, 640.0, 1900.0), (0, 3))):
        tops = []
        for k, y in enumerate(ys):
            name = "SM_R4_UtilityPoleTransformer" if k in transformers else "SM_R4_UtilityPole"
            # the crossarm of the mesh runs along its Y: turned across the line
            kit_on_ground("Site_Pole_%s_%d" % (line, k), name, x, y, 90.0, sink=25.0, reach=15.0)
            tops.append((x, y, ground(x, y) - 25.0 + 742.0))
        for k in range(len(tops) - 1):
            cable_between("Site_Cable_%s_%d" % (line, k), "SM_R4_CableSpan", tops[k], tops[k + 1])
        # the line goes on beyond the walls, to poles of the backdrop
        for k, (end, y_out) in enumerate(((tops[0], ys[0] - 2600.0), (tops[-1], ys[-1] + 2600.0))):
            far = (x, y_out, ground(x, max(min(y_out, 7600.0), -7600.0)) + 700.0)
            place("Site_PoleFar_%s_%d" % (line, k), "SM_R4_UtilityPole", x, y_out, 90.0, collide=False, shadow=False)
            cable_between("Site_CableFar_%s_%d" % (line, k), "SM_R4_CableSpan", end, far)
    # a truck left across the widest open ground between the lanes B and C: cover, and the end of a long line of sight
    place("Site_Truck_Mid", "SM_OldTruck_2", -1370.0, 0.0, 90.0)


def build_gameplay():
    folder("R4_50_Gameplay")
    half = [("A_Bench", (-6200, -1700)), ("A_Rim", (-4800, -2100)), ("A_Face", (-6300, -550)), ("B_Yard", (-2700, -1500)), ("B_Flank", (-3950, -1300)),
            ("C_Street", (-700, -1700)), ("C_Alley", (1750, -1400)), ("C_Road", (2850, -1150)), ("Exit_A", (-5500, -3080)), ("Exit_C", (1650, -2950))]
    center = [("A_Crane", (-5200, -600)), ("B_Mid", (-2900, 0)), ("C_West", (-500, 900)), ("C_East", (2500, 400))]
    for name, (x, y) in [(n + "_S", (x, y)) for n, (x, y) in half] + [(n + "_N", (x, -y)) for n, (x, y) in half] + center:
        roam_point(name, x, y)
    # the limits between the three lanes, read by the bots (AShooterAIController::GetLaneOf): the rim of the plateau
    # between A and B, the west front of the compound between B and C. Lot 23: it was the foot of the slope (-1100); the
    # street between the slope and the compound, open to the middle, was then lane C for the bots, which patrolled it
    # and fought there, out of the compound (10 to 14 % of the bots in the east third of the map)
    for name, x in (("A_B", -4330.0), ("B_C", -300.0)):
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, 0.0, ground(x, 0.0) + 60.0), unreal.Rotator())
        finish(point, "BotLaneBoundary_" + name, ("BotLaneBoundary",))
    # Lot 21: the flags of the Domination mode (AShooterGameMode, tag DominationFlag), one in the middle of each lane, at
    # equal distance from the two bases: beside the crane on the plateau, between the tank wagon and the container, at the
    # east door of the command post. The crane lies across the middle of lane A: its flag stands 4 m north of the axis
    for name, (x, y) in (("A", (-5200.0, 380.0)), ("B", (-2900.0, 0.0)), ("C", (1900.0, 0.0))):
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, ground(x, y) + 60.0), unreal.Rotator())
        finish(point, "DominationFlag_" + name, ("DominationFlag",))
        checks["points"].append({"name": "DominationFlag_" + name, "p": [x, y, ground(x, y)]})
    # Lot 24, cycle 40: the bank east of flag B falls 60 cm at 41 to 47 degrees, steeper than the characters walk, across
    # the corridor of the flag and on south of the container. The players walked into it and jumped (the automatic player
    # 30 times in the Lot 24 journals). Hidden ramps, blocking the pawns only, lie on it at 30 to 36 degrees (bank_ramps.py,
    # fixed in place by fix_r4_bank.py)
    bank_report = []
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for i, ramp in enumerate(bank_ramps.plan_bank(world, -2850.0, -2560.0, -1450.0, 750.0, 100.0, report=bank_report)):
        bank_ramps.spawn(eas, ramp, "R4_FlagB_BankRamp_%02d" % i, FOLDER_ROOT + "R4_50_Gameplay", (GEN_TAG, "SF_BankRamp"))
    for line in bank_report:
        log("Bank ramps: " + line)
    # Lot 24, cycle 47: the simple collision of the tank wagon of lane B reaches 50 to 80 cm beyond its visible north end,
    # and the way from the yard to the rim passage and flag A, laid by the navigation along that end, put a standing capsule
    # into the tank at 5 to 8 places (the automatic player held there in ten matches since cycle 36). Hidden boxes for the
    # pawns only stand under that end, each face 20 cm beyond the collision of its 60 cm (tank_end_guard.py, fixed in place by
    # fix_r4_tank_end.py)
    # Cycle 48: the same boxes along the north edge of the rock A_Outcrop near flag A. Its lip of 16 to 18 cm, faced at 43
    # degrees under the 44 of the navigation, took the way east of flag A over it, and the capsule on it met the ridge beside
    # it (fix_r4_tank_end.py, site outcrop)
    tank_report = []
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        if actor.get_actor_label() == "B_TankWagon":
            for i, box in enumerate(tank_end_guard.plan(world, actor, 1.0, tank_report)):
                tank_end_guard.spawn(eas, box, "B_TankWagon_EndGuard_N_%02d" % i, FOLDER_ROOT + "R4_50_Gameplay", (GEN_TAG, "SF_TankEndGuard"))
        elif actor.get_actor_label() == "A_Outcrop":
            for i, box in enumerate(tank_end_guard.plan(world, actor, 1.0, tank_report)):
                tank_end_guard.spawn(eas, box, "A_Outcrop_EdgeGuard_N_%02d" % i, FOLDER_ROOT + "R4_50_Gameplay", (GEN_TAG, "SF_OutcropGuard"))
    for line in tank_report:
        log("Tank end guard: " + line)
    nav = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector((X0 + X1) * 0.5, 0, 900), unreal.Rotator())
    origin, extent = nav.get_actor_bounds(False)
    if extent.x > 1.0:
        nav.set_actor_scale3d(unreal.Vector((X1 - X0) * 0.5 / extent.x, (Y1 - Y0) * 0.5 / extent.y, 1600.0 / extent.z))
    finish(nav, "NavMeshBounds_QuarryOutpostR4")
    folder("R4_60_ReviewCameras")
    cams = [("01_Overview_SW", (-9800, -7600, 4600), (-1600, 0, 300)), ("02_Overview_NE", (5600, 7200, 4200), (-2200, 0, 300)),
            ("03_Spawn_S", (-500, -4250, 230), (300, -1500, 150)), ("04_Lane_A", (-6250, -3200, 1050), (-5600, 1500, 400)),
            ("05_Lane_B", (-1700, -3150, 300), (-3000, 0, 250)), ("06_Lane_C", (2900, -3100, 260), (900, 0, 150)),
            ("07_Center", (-900, 1500, 260), (900, 0, 200)), ("08_Rim", (-5300, -2600, 260), (-4200, -300, 200)),
            ("09_Barracks", (1700, -1000, 240), (300, -2200, 300)), ("10_Garage", (2600, -400, 230), (2500, -1900, 150)),
            ("11_Tower", (-5000, -1300, 260), (-6200, -2700, 450)), ("12_Crusher", (-1600, -900, 240), (-2700, -2200, 350)),
            # Lot 20: eye level views of the fights (165 cm), toward the sun and away from it
            ("16_LaneB_Backlit", (-2550, 1450, 165), (-2950, -1500, 150)), ("17_LaneC_Street", (-650, -2300, 165), (-700, 1500, 160)),
            ("19_LaneA_Eye", (-5700, -2250, 165), (-5600, 1500, 200)), ("20_Base_Exit", (-650, -3530, 165), (-1500, -3380, 150))]
    # inside the buildings: (name, building, storey, local position, local target, eye height, target height)
    inside = [("13_In_Barracks", "C_Barracks_S", 0, (-100, -2470), (420, -1950), 165, 130), ("14_In_TowerUp", "A_Tower_S", 1, (-6230, -2740), (-5950, -1000), 165, 60),
              ("15_In_Garage", "C_Garage_S", 0, (2880, -2230), (2420, -1380), 165, 150), ("18_In_CrusherUp", "B_Crusher_S", 1, (-2750, -2330), (-2650, -1000), 165, 40),
              # Lot 23: the upper floor of the command post, and a ceiling of the barracks seen from below
              ("21_In_CommandPostUp", "C_CommandPost", 1, (330, -380), (1150, 330), 165, 120), ("22_In_BarracksCeiling", "C_Barracks_S", 0, (-100, -2470), (520, -2000), 150, 360)]
    for name, building, storey, loc, target, eye, look in inside:
        z = FLOORS[building][storey]
        cams.append((name, (loc[0], loc[1], z + eye), (target[0], target[1], z + look)))
    for name, loc, target in cams:
        l = unreal.Vector(*loc)
        t = unreal.Vector(*target)
        if not name.startswith(("01", "02", "13", "14", "15", "18", "21", "22")):
            l.z = ground(loc[0], loc[1]) + loc[2]
            t.z = ground(target[0], target[1]) + target[2]
        cam = eas.spawn_actor_from_class(unreal.CameraActor, l, unreal.MathLibrary.find_look_at_rotation(l, t))
        cam.camera_component.set_editor_property("field_of_view", 80.0)
        # the cameras of the level never keep their own aspect ratio (black bars in the captures)
        cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
        finish(cam, "ReviewCam_" + name, ("SF_ReviewCamera", name))
    # first person views for the in-game captures (the player is put there, weapon and HUD on screen): feet position, yaw, pitch
    # Lot 22: p1 moved 70 cm east and 90 cm north, out of the sandbags that close the strip behind the silo
    views = [("p1_lane_b_from_base", (-1830, -2960), None, 80.0, 0.0), ("p2_lane_c_yard", (250, -1500), None, 70.0, 2.0),
             ("p3_lane_a_plateau", (-5600, -2300), None, 92.0, 1.0), ("p4_barracks_window", (360, -1975), FLOORS["C_Barracks_S"][1], 92.0, -8.0),
             ("p5_rim_overlook", (-4400, 0), None, -8.0, -5.0), ("p6_lane_b_backlit", (-2500, 1700), None, -98.0, 0.0),
             ("p7_barracks_room", (-80, -2150), FLOORS["C_Barracks_S"][0], 35.0, 0.0), ("p8_command_post_door", (700, -900), None, 80.0, 0.0)]
    for name, (x, y), z, yaw, pitch in views:
        checks["views"].append({"name": name, "p": [x, y, ground(x, y) if z is None else z], "yaw": yaw, "pitch": pitch})


# =====================================================================================================================
# Lot 22: the sound of the place. Beds per zone (the same level everywhere in their box, fading around it), point
# sources where something hums, and events now and then (the cues were made for Industrial in Lot 9)
# =====================================================================================================================

AMBIENCE = "/Game/Audio/Ambience/"


def ambient_sound(label, cue_name, location, volume, box=None, falloff=0.0):
    cue = unreal.load_asset(AMBIENCE + cue_name)
    if not cue:
        log("WARNING missing cue %s" % cue_name)
        return None
    actor = eas.spawn_actor_from_class(unreal.AmbientSound, unreal.Vector(*location), unreal.Rotator())
    component = actor.get_editor_property("audio_component")
    component.set_editor_property("sound", cue)
    component.set_editor_property("volume_multiplier", volume)
    if box:
        component.set_editor_property("override_attenuation", True)
        settings = component.get_editor_property("attenuation_overrides")
        settings.set_editor_property("attenuate", True)
        settings.set_editor_property("spatialize", False)
        settings.set_editor_property("attenuation_shape", unreal.AttenuationShape.BOX)
        settings.set_editor_property("attenuation_shape_extents", unreal.Vector(*box))
        settings.set_editor_property("falloff_distance", falloff)
        settings.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.LINEAR)
        component.set_editor_property("attenuation_overrides", settings)
    finish(actor, label)
    counts["sounds"] = counts.get("sounds", 0) + 1
    return actor


def build_audio():
    folder("R4_70_Audio")
    # the wind of the quarry: stronger on the plateau of lane A, lower between the buildings of lane C
    ambient_sound("Bed_LaneA_Wind", "SCUE_Amb_OutdoorA", (-5650, 0, ground(-5650, 0) + 300), 0.34, (1350, 4400, 800), 600)
    ambient_sound("Bed_LaneB_Yard", "SCUE_Amb_OutdoorC", (-2700, 0, ground(-2700, 0) + 300), 0.28, (1600, 4400, 800), 500)
    ambient_sound("Bed_LaneC_Compound", "SCUE_Amb_OutdoorA", (1150, 0, ground(1150, 0) + 300), 0.24, (2250, 4400, 700), 500)
    # rooms: the tone of a closed place, over the wind that fades at the doors
    ambient_sound("Bed_CommandPost", "SCUE_Amb_Office", (800, 0, ground(800, 0) + 170), 0.32, (520, 420, 170), 150)
    for side, sy in (("S", 1.0), ("N", -1.0)):
        ambient_sound("Bed_Barracks_" + side, "SCUE_Amb_Office", (550, -2250 * sy, ground(550, -2250 * sy) + 330), 0.3, (770, 370, 340), 150)
        ambient_sound("Bed_Garage_" + side, "SCUE_Amb_Warehouse", (2525, -1925 * sy, ground(2525, -1925 * sy) + 170), 0.3, (545, 495, 180), 180)
        ambient_sound("Bed_Crusher_" + side, "SCUE_Amb_Warehouse", (-2700, -2300 * sy, ground(-2700, -2300 * sy) + 330), 0.26, (480, 380, 340), 180)
        # what hums and what bangs
        ambient_sound("Emitter_BaseGenerator_" + side, "SCUE_Amb_Generator", (1050, -4290 * sy, ground(1050, -4290 * sy) + 90), 0.5)
        ambient_sound("Event_Silo_" + side, "SCUE_Evt_MetalBangs", (-1900, -2350 * sy, ground(-1900, -2350 * sy) + 700), 0.32)
        ambient_sound("Event_Containers_" + side, "SCUE_Evt_MetalDrag", (1650, -2150 * sy, ground(1650, -2150 * sy) + 150), 0.28)
    ambient_sound("Emitter_Generator", "SCUE_Amb_Generator", (130, 210, ground(130, 210) + 90), 0.5)
    ambient_sound("Emitter_Cabinet", "SCUE_Amb_ElectricHum", (310, -300, ground(310, -300) + 150), 0.3)
    ambient_sound("Event_Crane", "SCUE_Evt_Crane", (-5200, -600, ground(-5200, -600) + 700), 0.42)


# =====================================================================================================================
# Checks (editor world, after the navigation is built)
# =====================================================================================================================

# Lot 22: what run_checks measures on this map. Another map built with these helpers (SF_R4_LIBRARY=1) gives its own:
# a start per team, the routes that must exist (from the start of a team to a point or to the other start), the passages
# that must stay open in each half, and whether the quarry face and the layout sheet of the ground are part of the map
CHECK_STARTS = {0: (-400.0, -3950.0), 1: (-400.0, 3950.0)}
CHECK_ROUTES = [("T0 -> T1 spawn", 0, 1), ("T0 -> crane", 0, (-5200, -600, 90)), ("T0 -> lane B middle", 0, (-2900, 0, 90)),
                ("T0 -> command post", 0, (650, 250, 110)), ("T0 -> east alley N", 0, (3200, 2000, 90)), ("T1 -> tower S", 1, (-6200, -2200, 90)),
                ("T0 -> rim passage N", 0, (-4330, 2000, 90)), ("T1 -> garage S", 1, (2500, -2000, 110))]
CHECK_PASSAGES = [("crusher - silo strip", (-1950, -2950), (-1950, -1650)), ("alley west of the containers", (1435, -2850), (1435, -1750)),
                  ("alley east of the containers", (1865, -2850), (1865, -1700)), ("east road", (3220, -2900), (2900, -200)),
                  ("rim flank strip", (-4050, -2700), (-4050, -700)), ("quarry face", (-6400, -2200), (-6500, -300))]
CHECK_QUARRY_FACE = True
EXPORT_LAYOUT = True


def run_checks(world):
    results = {"stairs": [], "openings": [], "floors": [], "nav": [], "spawn_los": None}
    nav = unreal.NavigationSystemV1
    starts = {team: unreal.Vector(x, y, ground(x, y) + 100) for team, (x, y) in CHECK_STARTS.items()}

    def path_to(a, b):
        path = nav.find_path_to_location_synchronously(world, a, b)
        if path is None or not path.is_valid():
            return False, None
        pts = path.get_editor_property("path_points")
        last = pts[-1]
        good = (not path.is_partial()) and math.hypot(last.x - b.x, last.y - b.y) < 150 and abs(last.z - b.z) < 130
        if not good:
            log("   path to (%.0f, %.0f, %.0f) ends at (%.0f, %.0f, %.0f), partial %s" % (b.x, b.y, b.z, last.x, last.y, last.z, path.is_partial()))
        return good, path.get_path_length() / 100.0

    def trace(a, b):
        hit = unreal.SystemLibrary.line_trace_single(world, a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
        return hit.to_tuple() if hit else None

    def floor_under(x, y, z):
        t = trace(unreal.Vector(x, y, z + 80.0), unreal.Vector(x, y, z - 120.0))
        return t[4].z if t and t[0] else None

    ok_all = True
    for s in checks["stairs"]:
        tx, ty, tz = s["top"]
        z = floor_under(tx, ty, tz)
        good_floor = z is not None and abs(z - tz) < 30.0
        bx, by, bz = s["bottom"]
        good_path, length = path_to(unreal.Vector(bx, by, bz + 90), unreal.Vector(tx, ty, tz + 90))
        good = good_floor and good_path
        ok_all = ok_all and good
        results["stairs"].append({"name": s["name"], "floor_at_top": z, "expected": tz, "path": good_path, "ok": good})
        log("STAIR %s %-34s floor at top %s (expected %.0f), path %s" % ("OK  " if good else "FAIL", s["name"], "none" if z is None else "%.0f" % z, tz, good_path))
    blocked = 0
    for o in checks["openings"]:
        hit = trace(unreal.Vector(*o["inside"]), unreal.Vector(*o["outside"]))
        clear = not (hit and hit[0])
        blocked += 0 if clear else 1
        ok_all = ok_all and clear
        results["openings"].append({"name": o["name"], "kind": o["kind"], "clear": clear})
        if not clear:
            log("OPENING FAIL %s blocked" % o["name"])
    log("OPENINGS: %d checked, %d blocked" % (len(checks["openings"]), blocked))
    for fl in checks["floors"]:
        x, y, z = fl["point"]
        zf = floor_under(x, y, z)
        for team in (0, 1):
            good, length = path_to(starts[team], unreal.Vector(x, y, z + 90))
            results["floors"].append({"name": fl["name"], "team": team, "floor": zf, "path": good, "length_m": length})
            ok_all = ok_all and good
            log("FLOOR %s %-28s team %d floor %s path %s %s" % ("OK  " if good else "FAIL", fl["name"], team, "none" if zf is None else "%.0f" % zf, good, "" if length is None else "%.0f m" % length))
    # bot points (covers, roam points) and player starts: nothing stands on them (a standing capsule fits) and the
    # navigation reaches them
    blocked_points = []
    for pt in checks["points"] + [{"name": "PlayerStart_%d_%d" % (team, i), "p": [px, py * sy, ground(px, py * sy)]}
                                  for team, sy in ((0, 1.0), (1, -1.0)) for i, (px, py) in enumerate(SPAWN_POINTS)]:
        x, y, z = pt["p"]
        free, what = True, ""
        for (ox, oy) in ((0.0, 0.0), (30.0, 0.0), (-30.0, 0.0), (0.0, 30.0), (0.0, -30.0)):
            t = trace(unreal.Vector(x + ox, y + oy, z + 185.0), unreal.Vector(x + ox, y + oy, z + 30.0))
            if t and t[0]:
                free, what = False, "%s at +%.0f cm" % (t[9].get_actor_label() if t[9] else "?", t[4].z - z)
        on_nav = unreal.NavigationSystemV1.project_point_to_navigation(world, unreal.Vector(x, y, z + 20.0), None, None, unreal.Vector(60.0, 60.0, 80.0))
        if not free or not on_nav:
            blocked_points.append(pt["name"])
            log("POINT FAIL %-34s %s%s" % (pt["name"], "" if free else "under or in %s " % what, "" if on_nav else "off the navigation"))
    results["blocked_points"] = blocked_points
    ok_all = ok_all and not blocked_points
    log("POINTS: %d bot points and starts checked, %d blocked or off the navigation" % (len(checks["points"]) + 2 * len(SPAWN_POINTS), len(blocked_points)))
    # rocks of the quarry face against what the layout needs free: towers, bot points, starts
    rock_clashes = []
    for rock in checks["rocks"]:
        x0, x1, y0, y1 = rock["box"]
        for pt in checks["points"]:
            if x0 - 60.0 < pt["p"][0] < x1 + 60.0 and y0 - 60.0 < pt["p"][1] < y1 + 60.0:
                rock_clashes.append((rock["name"], pt["name"]))
        for sy in ((1.0, -1.0) if CHECK_QUARRY_FACE else ()):
            ty0, ty1 = sorted((-3000.0 * sy, -2380.0 * sy))
            if x1 > -6650.0 - 10.0 and y1 > ty0 and y0 < ty1:
                rock_clashes.append((rock["name"], "control tower"))
    for name, what in rock_clashes:
        log("ROCK CLASH %s reaches %s" % (name, what))
    results["rock_clashes"] = len(rock_clashes)
    ok_all = ok_all and not rock_clashes
    clashes = checks["clashes"]
    ok_all = ok_all and not clashes
    results["interior_clashes"] = len(clashes)
    log("INTERIOR: %d furniture clashes with doors, windows, stairs or walls" % len(clashes))
    # covers, measured as they are used: a player behind the cluster (at its bot point, 1.6 m from its middle) and an enemy
    # 6 m beyond it on the other side, eye at 160 cm. "crouch": the top of the crouched player (120 cm tall, measured in
    # game) is hidden from both sides; "full": so is a standing one (192 cm); "one side": hidden from one side only (a
    # cover on a slope hides nothing from the enemy uphill); "low": neither. Three lines 45 cm apart, two must be stopped
    # (by the cluster or by what stands behind it: a cover against a wall is not exposed on that side).
    def hides(c, sign, height):
        nx, ny = rot(0.0, 1.0, c["yaw"])
        lx, ly = rot(1.0, 0.0, c["yaw"])
        stopped = 0
        for off in (-45.0, 0.0, 45.0):
            if c["kind"] == "sbcorner":
                # the player in the elbow (arms +X and -Y); enemies beyond the +X arm (sign 1) and beyond the -Y arm (-1)
                px, py = rot(85.0 + (off if sign > 0 else 0.0), -85.0 + (off if sign < 0 else 0.0), c["yaw"])
                ex, ey = rot(85.0 + off, 600.0, c["yaw"]) if sign > 0 else rot(-600.0, -85.0 + off, c["yaw"])
                px, py, ex, ey = c["x"] + px, c["y"] + py, c["x"] + ex, c["y"] + ey
            else:
                px, py = c["x"] + nx * c["reach"] * sign + lx * off, c["y"] + ny * c["reach"] * sign + ly * off
                ex, ey = c["x"] - nx * 600.0 * sign + lx * off, c["y"] - ny * 600.0 * sign + ly * off
            t = trace(unreal.Vector(ex, ey, ground(ex, ey) + 160.0), unreal.Vector(px, py, ground(px, py) + height))
            if t and t[0]:
                stopped += 1
        return stopped >= 2

    results["covers"] = []
    low = 0
    for c in checks["covers"]:
        crouch = [hides(c, 1.0, 115.0), hides(c, -1.0, 115.0)]
        stand = [hides(c, 1.0, 187.0), hides(c, -1.0, 187.0)]
        cls = "full" if all(stand) else ("crouch" if all(crouch) else ("one side" if any(crouch) else "low"))
        low += 1 if cls == "low" else 0
        results["covers"].append({"name": c["name"], "kind": c["kind"], "class": cls, "crouch_hidden": crouch, "standing_hidden": stand})
        if cls in ("low", "one side"):
            log("COVER %-8s %-14s %-10s crouched player hidden from each side: %s" % (cls.upper(), c["name"], c["kind"], crouch))
    ok_all = ok_all and low == 0
    kinds = {}
    for r in results["covers"]:
        kinds.setdefault(r["kind"], {}).setdefault(r["class"], 0)
        kinds[r["kind"]][r["class"]] += 1
    log("COVERS: %d clusters, %d hide a crouched player from neither side; by kind: %s" % (len(checks["covers"]), low, {k: v for k, v in sorted(kinds.items())}))
    lanes = [(name, starts[team], starts[to] if isinstance(to, int) else unreal.Vector(to[0], to[1], ground(to[0], to[1]) + to[2])) for name, team, to in CHECK_ROUTES]
    for name, a, b in lanes:
        good, length = path_to(a, b)
        ok_all = ok_all and good
        results["nav"].append({"name": name, "path": good, "length_m": length})
        log("NAV %s %-24s %s" % ("OK  " if good else "FAIL", name, "" if length is None else "%.0f m" % length))
    # passages that must stay open (a prop set in one of them closes a route without failing any other check): the
    # path between their two ends is at most 1.35 times the straight line
    for sy_ in (1.0, -1.0):
        for name, (ax, ay), (bx, by) in CHECK_PASSAGES:
            a = unreal.Vector(ax, ay * sy_, ground(ax, ay * sy_) + 90)
            b = unreal.Vector(bx, by * sy_, ground(bx, by * sy_) + 90)
            good, length = path_to(a, b)
            straight = math.hypot(bx - ax, by - ay) / 100.0
            good = good and length is not None and length <= straight * 1.35
            ok_all = ok_all and good
            results["nav"].append({"name": "%s %s" % (name, "S" if sy_ > 0 else "N"), "path": good, "length_m": length})
            log("PASSAGE %s %-30s %s %s m for %.0f m straight" % ("OK  " if good else "FAIL", name, "S" if sy_ > 0 else "N", "none" if length is None else "%.0f" % length, straight))
    if os.environ.get("SF_NAV_DEBUG"):
        # text map of the navigation in a box "x0,x1,y0,y1" (100 cm cells): # reachable from the first corner, o on the
        # navigation but not reachable from it, . off the navigation
        bx0, bx1, by0, by1 = [float(v) for v in os.environ["SF_NAV_DEBUG"].split(",")]
        origin = unreal.Vector(bx0, by0, ground(bx0, by0) + 90)
        yy = by1
        while yy >= by0:
            row = ""
            xx = bx0
            while xx <= bx1:
                pt = nav.project_point_to_navigation(world, unreal.Vector(xx, yy, ground(xx, yy) + 30), None, None, unreal.Vector(25, 25, 120))
                if not pt:
                    row += "."
                else:
                    path = nav.find_path_to_location_synchronously(world, origin, pt)
                    row += "#" if (path and path.is_valid() and not path.is_partial()) else "o"
                xx += 100.0
            log("NAVMAP y %6.0f %s" % (yy, row))
            yy -= 100.0
    # no line of sight between the two spawn areas (every pair of starts, at 0.6, 1.1 and 1.7 m)
    pts = {0: [], 1: []}
    for team, sy in ((0, 1.0), (1, -1.0)):
        for (px, py) in SPAWN_POINTS:
            for h in (60.0, 110.0, 170.0):
                pts[team].append(unreal.Vector(px, py * sy, ground(px, py * sy) + h))
    seen = sum(1 for a in pts[0] for b in pts[1] if trace(a, b) is None)
    results["spawn_los"] = seen
    ok_all = ok_all and seen == 0
    log("SPAWN LOS %s: %d clear lines out of %d pairs" % ("OK  " if seen == 0 else "FAIL", seen, len(pts[0]) * len(pts[1])))
    # Lot 24: the view from each start toward the other side, at the eyes (1.6 m), straight ahead and 15 degrees to each
    # side. The review matches began half the lives of Dockside and Varnovo on a T-wall a meter away: the player turned
    # from the open side it spawned facing to its way out, into the baffle of its base. Reported, not a failure (LOW under
    # 2.8 m, the distance under which the journal of the automatic player counts a wall in the middle of the view)
    results["spawn_view"] = []
    low = 0
    for team, sy, yaw in ((0, 1.0, 90.0), (1, -1.0, -90.0)):
        for (px, py) in SPAWN_POINTS:
            eye = unreal.Vector(px, py * sy, ground(px, py * sy) + 160.0)
            free = []
            for off in (0.0, -15.0, 15.0):
                a = math.radians(yaw + off)
                far = unreal.Vector(eye.x + 800.0 * math.cos(a), eye.y + 800.0 * math.sin(a), eye.z)
                t = trace(eye, far)
                free.append(800.0 if not (t and t[0]) else math.hypot(t[4].x - eye.x, t[4].y - eye.y))
            ahead = min(free)
            low += 1 if ahead < 280.0 else 0
            results["spawn_view"].append({"team": team, "x": px, "y": py * sy, "ahead_cm": round(ahead)})
            log("SPAWN VIEW %s team %d (%.0f, %.0f) free ahead %.0f cm (%s)" % ("OK  " if ahead >= 280.0 else "LOW ", team, px, py * sy, ahead,
                                                                             ", ".join("%.0f" % f for f in free)))
    log("SPAWN VIEW summary: %d of %d starts with a wall closer than 2.8 m ahead" % (low, 2 * len(SPAWN_POINTS)))
    results["ok"] = ok_all
    results["raw"] = checks
    with open(CHECKS_JSON, "w") as fjson:
        json.dump(results, fjson, indent=1)
    try:
        if EXPORT_LAYOUT:
            export_layout(world, nav, starts)
    except Exception:
        log("EXCEPTION in export_layout\n" + traceback.format_exc())
    return ok_all


def site_pass(world):
    """Lot 21: what leans against the buildings and what grows on the ground, placed where traces find the room for it.
    Runs after the map is built and before its navigation: the scaffolds have a collision."""
    if not FACADE_KIT:
        return
    folder("R4_60_Site")
    rng = random.Random(2104)
    placed = {"scaffolds": 0, "heaps": 0, "grass": 0, "bushes": 0}

    def trace(a, b):
        hit = unreal.SystemLibrary.line_trace_single(world, a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        return hit.to_tuple() if hit else None

    def clear_box(x, y, out, z, half_width, depth):
        """No obstacle in a box against a wall: lines along the wall at several depths and heights, lines outward"""
        ox, oy = out
        ax, ay = -oy, ox
        for d in (25.0, depth * 0.5, depth):
            for h in (40.0, 150.0):
                a = unreal.Vector(x + ox * d - ax * half_width, y + oy * d - ay * half_width, z + h)
                b = unreal.Vector(x + ox * d + ax * half_width, y + oy * d + ay * half_width, z + h)
                if trace(a, b):
                    return False
        for k in (-1.0, 0.0, 1.0):
            a = unreal.Vector(x + ox * 12.0 + ax * half_width * k, y + oy * 12.0 + ay * half_width * k, z + 90.0)
            b = unreal.Vector(x + ox * depth + ax * half_width * k, y + oy * depth + ay * half_width * k, z + 90.0)
            if trace(a, b):
                return False
        return True

    def level(x, y, out, z, depth):
        """The ground stays within 35 cm of the floor of the building over the depth"""
        return all(abs(ground(x + out[0] * d, y + out[1] * d) - z) < 35.0 for d in (30.0, depth * 0.5, depth))

    # scaffolds: two bays against a long blind stretch, with 1.8 m of free ground left in front (the passage stays open)
    for c in SITE["scaffolds"]:
        if placed["scaffolds"] >= 4:
            SITE["heaps"].append(c)
            continue
        if clear_box(c["x"], c["y"], c["out"], c["z"], 225.0, 135.0 + 180.0) and level(c["x"], c["y"], c["out"], c["z"], 135.0):
            yaw = math.degrees(math.atan2(c["out"][1], c["out"][0])) + 90.0
            spawn_pivot("Site_Scaffold_" + c["name"], "SM_R4_Scaffold", c["x"] + c["out"][0] * 6.0, c["y"] + c["out"][1] * 6.0, min(ground(c["x"] + c["out"][0] * 70.0, c["y"] + c["out"][1] * 70.0), c["z"]) - 2.0, yaw)
            placed["scaffolds"] += 1
        else:
            SITE["heaps"].append(c)
    # heaps: bin bags or rubble against the wall, no collision
    for k, c in enumerate(SITE["heaps"]):
        if not clear_box(c["x"], c["y"], c["out"], c["z"], 120.0, 190.0) or not level(c["x"], c["y"], c["out"], c["z"], 150.0):
            continue
        yaw = math.degrees(math.atan2(c["out"][1], c["out"][0])) + 90.0
        rubble = (k + len(c["name"])) % 2 == 0
        offset = 85.0 if rubble else 4.0
        x, y = c["x"] + c["out"][0] * offset, c["y"] + c["out"][1] * offset
        spawn_pivot("Site_Heap_" + c["name"], "SM_R4_RubblePile" if rubble else "SM_R4_TrashHeap", x, y, ground(x, y) - 3.0, yaw + (rng.uniform(-15.0, 15.0) if rubble else 0.0), collide=False)
        placed["heaps"] += 1

    # dry grass and dead bushes: on the bare ground, mostly at the foot of what stands on it, never on the hard surfaces
    # nor where the combatants walk (paths of the previous build of the map)
    paths = []
    try:
        paths = [p_["points"] for p_ in json.load(open(LAYOUT_JSON)).get("paths", [])]
    except Exception:
        pass
    hard = [p_ for p_ in GROUND["patches"] if p_["kind"] in ("Asphalt", "Concrete")]

    def on_hard(x, y):
        for p_ in hard:
            c_, s_ = math.cos(math.radians(-p_["yaw"])), math.sin(math.radians(-p_["yaw"]))
            lx, ly = (x - p_["x"]) * c_ - (y - p_["y"]) * s_, (x - p_["x"]) * s_ + (y - p_["y"]) * c_
            if abs(lx) < p_["w"] * 0.5 + 40.0 and abs(ly) < p_["h"] * 0.5 + 40.0:
                return True
        return False

    def on_path(x, y):
        for pts in paths:
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                dx, dy = bx - ax, by - ay
                t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1.0)))
                if math.hypot(x - ax - dx * t, y - ay - dy * t) < 115.0:
                    return True
        return False

    def bare_ground(x, y):
        hit = trace(unreal.Vector(x, y, ground(x, y) + 900.0), unreal.Vector(x, y, ground(x, y) - 60.0))
        return hit is not None and hit[9] is not None and hit[9].get_actor_label() == "Quarry_Ground" and abs(hit[4].z - ground(x, y)) < 25.0

    def near_something(x, y):
        z = ground(x, y) + 45.0
        for k in range(8):
            a = math.radians(k * 45.0)
            if trace(unreal.Vector(x, y, z), unreal.Vector(x + math.cos(a) * 170.0, y + math.sin(a) * 170.0, z)):
                return True
        return False

    grass = ("SM_R4_DryGrass_A", "SM_R4_DryGrass_A", "SM_R4_DryGrass_B", "SM_R4_DryGrass_B", "SM_R4_DryGrass_C")
    for i in range(1500):
        x, y = rng.uniform(X0 + 150.0, X1 - 150.0), rng.uniform(Y0 + 150.0, -60.0)
        # the same clump on both halves of the map, where the ground is free on both
        for sy in (1.0, -1.0):
            yy = y * sy
            if on_hard(x, yy) or on_path(x, yy) or not bare_ground(x, yy):
                continue
            near = near_something(x, yy)
            if rng.random() > (0.8 if near else 0.10):
                continue
            bush = near and rng.random() < 0.12
            name = "SM_R4_DeadBush" if bush else grass[i % len(grass)]
            scale = rng.uniform(0.85, 1.4)
            actor = spawn_pivot("Site_%s_%d_%s" % ("Bush" if bush else "Grass", i, "S" if sy > 0 else "N"), name, x, yy, ground(x, yy) - 3.0, rng.uniform(0.0, 360.0),
                                (scale, scale, scale * rng.uniform(0.8, 1.2)), collide=False, shadow=bush)
            if actor:
                actor.static_mesh_component.set_editor_property("ld_max_draw_distance", 6500.0 if bush else 4200.0)
                placed["bushes" if bush else "grass"] += 1
    log("Site pass: %s" % placed)


# where the combatants walk: from each base to the middle of each lane and across the rim, along the navigation. The
# ground is worn along these paths
WORN_ROUTES = [("lane A", (-5200, -600)), ("lane A middle", (-5600, 0)), ("lane B", (-2900, 0)), ("lane B crusher", (-1950, -1650)),
               ("lane C command post", (650, 250)), ("lane C road", (2900, -200)), ("lane C garage", (2500, -2000)), ("rim passage", (-4330, -2000)),
               ("rim middle", (-4330, 0)), ("quarry face", (-6400, -2200)), ("container alley", (1435, -1750))]


def export_layout(world, nav, starts):
    """Plan of the ground for the masks of the terrain material: boxes of what stands on the ground, painted patches,
    paths of the combatants"""
    layout = {"bounds": [X0, X1, Y0, Y1], "obstacles": [], "patches": GROUND["patches"], "paths": []}
    for actor in eas.get_all_level_actors():
        if unreal.Name(GEN_TAG) not in actor.tags or not isinstance(actor, unreal.StaticMeshActor):
            continue
        comp = actor.static_mesh_component
        label = actor.get_actor_label()
        if comp.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION or label.startswith(("Quarry_Ground", "Backdrop", "SkyDome", "Plain", "Limit")):
            continue
        low, high = comp.get_local_bounds()
        t = actor.get_actor_transform()
        sx, sy_, sz = abs(t.scale3d.x), abs(t.scale3d.y), abs(t.scale3d.z)
        hx, hy = (high.x - low.x) * 0.5 * sx, (high.y - low.y) * 0.5 * sy_
        if max(hx, hy) > 2500.0 or min(hx, hy) < 4.0:
            continue
        center = unreal.MathLibrary.transform_location(t, unreal.Vector((low.x + high.x) * 0.5, (low.y + high.y) * 0.5, low.z))
        if not (X0 - 300 <= center.x <= X1 + 300 and Y0 - 300 <= center.y <= Y1 + 300):
            continue
        rot = t.rotation.rotator()
        if abs(rot.pitch) > 20.0 or abs(rot.roll) > 20.0:
            continue
        # standing on the ground: its underside within 70 cm of the terrain
        if center.z - ground(center.x, center.y) > 70.0:
            continue
        layout["obstacles"].append({"label": label, "x": round(center.x, 1), "y": round(center.y, 1), "yaw": round(rot.yaw, 1), "hx": round(hx, 1), "hy": round(hy, 1)})
    for name, (tx, ty) in WORN_ROUTES:
        for team, sy in ((0, 1.0), (1, -1.0)):
            for mirror in (1.0, -1.0):
                target = unreal.Vector(tx, ty * mirror, ground(tx, ty * mirror) + 90)
                path = nav.find_path_to_location_synchronously(world, starts[team], target)
                if path is None or not path.is_valid() or path.is_partial():
                    continue
                pts = [[round(v.x, 1), round(v.y, 1)] for v in path.get_editor_property("path_points")]
                if len(pts) >= 2:
                    layout["paths"].append({"name": "%s T%d %s" % (name, team, "S" if mirror > 0 else "N"), "points": pts})
    with open(LAYOUT_JSON, "w") as fjson:
        json.dump(layout, fjson, indent=1)
    log("Layout of the ground: %d obstacles, %d patches, %d paths -> %s" % (len(layout["obstacles"]), len(layout["patches"]), len(layout["paths"]), LAYOUT_JSON))


# =====================================================================================================================
# Main and editor runner
# =====================================================================================================================

def main():
    register_meshes()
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
    if LOOK_BEFORE:
        r1.build_environment()
    else:
        build_environment_r4()
    for step in (build_perimeter, build_bases, build_lane_a, build_rim, build_lane_b, build_lane_c, build_site_lines, build_audio, build_gameplay):
        try:
            step()
        except Exception:
            log("EXCEPTION in %s\n%s" % (step.__name__, traceback.format_exc()))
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
    ("02_topdown", (-1800, 0, 14500), (-1800, 1, 0)),
    ("03_lane_a", g3(-6200, -2540, 515), g3(-5600, 1500, 250)),
    ("04_lane_b", g3(-1700, -3150, 300), g3(-3000, 0, 250)),
    ("05_lane_c", g3(2900, -3100, 260), g3(900, 0, 150)),
    ("06_center", g3(-900, 1500, 260), g3(900, 0, 200)),
    ("07_barracks", g3(1700, -1000, 240), g3(300, -2200, 300)),
    ("08_crusher", g3(-1600, -900, 240), g3(-2700, -2200, 350)),
    ("09_tower", g3(-5000, -1300, 260), g3(-6200, -2700, 450)),
    ("10_spawn_s", g3(-500, -4250, 230), g3(300, -1500, 150)),
    ("11_barracks_upper", g3(150, -2250, 540), g3(400, -300, 300)),
    ("12_lane_a_ground", g3(-6100, -2000, 170), g3(-5700, 1500, 170)),
    ("13_crusher_inside", g3(-3100, -2300, 610), g3(-2300, -1900, 520)),
    ("14_rim", g3(-5300, -2600, 260), g3(-4200, -300, 200)),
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
                runner["phase"] = "site"
                runner["wait"] = 0
        elif runner["phase"] == "site":
            # Lot 21: the collisions of what was just spawned answer the traces after a couple of hundred ticks
            runner["wait"] += 1
            if runner["wait"] >= 220:
                try:
                    site_pass(runner["world"])
                except Exception:
                    log("EXCEPTION in site_pass\n" + traceback.format_exc())
                unreal.SystemLibrary.execute_console_command(runner["world"], "RebuildNavigation")
                runner["phase"] = "nav"
                runner["wait"] = 0
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            if (runner["wait"] >= 120 and not unreal.NavigationSystemV1.is_navigation_being_built(runner["world"])) or runner["wait"] > 6000:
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


if os.environ.get("SF_R4_LIBRARY", "0") != "1":
    log("R4 report file: " + REPORT)
    runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
