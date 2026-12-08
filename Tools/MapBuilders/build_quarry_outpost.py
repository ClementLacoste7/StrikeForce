# Strike Force - Quarry Outpost map builder (Lot 15)
#
# Builds /Game/Maps/L_QuarryOutpost.umap, a new match level, from the Quarry Environment pack (migrated to
# /Game/Environment/Quarry) and the Megascans Warehouse props (/Game/Environment/Warehouse). Industrial is not touched.
# Every generated actor is tagged SF_QuarryOutpost: running the script again rebuilds them, actors added by hand are kept.
#
# Runs in the full editor (volumes, navigation). With the editor closed:
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin -ExecCmds="py <path>/build_quarry_outpost.py"
#                    -unattended -nosplash
# Environment variables: SF_BUILD_REPORT (report file), SF_SCREENSHOTS (folder, enables the review screenshots),
# SF_QUIT_EDITOR=1 (closes the editor at the end), SF_OPTIMIZE_ASSETS=1 (texture sizes of the Quarry props, saved).
#
# Ground: SM_Base_Quarry (171 x 171 m) at the origin, sunk so its lower plateau is at Z = 0. Its top surface is known from
# data/quarry_base_height.json (rasterized from the mesh), so every prop sits on the real terrain.
#   X < -42 m        upper plateau (+6 m): ZONE A, quarry benches (open, long lines of sight)
#   -40 < X < -12 m  terrace and mid bench (+3.5 m): ZONE B, processing plant (towers, conveyors, mixed ranges)
#   X > -8 m         lower plateau (0 m): ZONE C, logistics yard and sheds (close quarters)
#   center (Y ~ 0)   ZONE D, maintenance and operations tower, link between the lanes
# Attack axis Y: team 0 spawns south (-Y), team 1 north (+Y). The layout is mirrored on Y = 0 (fair spawns, same routes),
# the dressing differs between the halves.

import json
import math
import os
import traceback
import unreal

MAP_PATH = "/Game/Maps/L_QuarryOutpost"
GEN_TAG = "SF_QuarryOutpost"
Q = "/Game/Environment/Quarry/Meshes/"
HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get("SF_BUILD_REPORT", os.path.join(HERE, "build_quarry_outpost_report.txt"))
open(REPORT, "w", encoding="utf-8").close()

# playable bounds (cm)
X0, X1, Y0, Y1 = -7600.0, 4000.0, -4600.0, 4600.0
BASE_Z = -1003.7

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
eal = unreal.EditorAssetLibrary
stats = {"meshes": 0, "lights": 0, "shadow_lights": 0, "colliders": 0, "decals": 0, "signs": 0}
ctx = {"folder": ""}


def log(text):
    unreal.log("[QuarryOutpost] " + str(text))
    with open(REPORT, "a", encoding="utf-8") as report:
        report.write(str(text) + "\n")


# =====================================================================================================================
# Terrain
# =====================================================================================================================

with open(os.path.join(HERE, "data", "quarry_base_height.json")) as _f:
    _HM = json.load(_f)


def ground(x, y):
    """Height of the quarry ground at (x, y), world cm (bilinear)."""
    fx = (x - _HM["x0"]) / _HM["step"]
    fy = (y - _HM["y0"]) / _HM["step"]
    i = max(0, min(_HM["nx"] - 2, int(math.floor(fx))))
    j = max(0, min(_HM["ny"] - 2, int(math.floor(fy))))
    tx, ty = min(max(fx - i, 0.0), 1.0), min(max(fy - j, 0.0), 1.0)
    z = _HM["z"]
    n = _HM["nx"]
    a = z[j * n + i] * (1 - tx) + z[j * n + i + 1] * tx
    b = z[(j + 1) * n + i] * (1 - tx) + z[(j + 1) * n + i + 1] * tx
    return a * (1 - ty) + b * ty + BASE_Z


# =====================================================================================================================
# Placement helpers
# =====================================================================================================================

_meshes = {}


def mesh(name):
    """Quarry mesh by name (SM_...), or Megascans Warehouse prop (WH:Name)."""
    if name in _meshes:
        return _meshes[name]
    if name.startswith("WH:"):
        found = None
        for path in eal.list_assets("/Game/Environment/Warehouse/Meshes", recursive=True, include_folder=False):
            if path.split("/")[-1].split(".")[0] == "SM_WH_" + name[3:]:
                found = eal.load_asset(path)
                break
    else:
        found = eal.load_asset(Q + name)
    if found is None:
        log("WARNING missing mesh %s" % name)
    _meshes[name] = found
    return found


def folder(name):
    ctx["folder"] = "QuarryOutpost/" + name


def finish(actor, label, extra_tags=()):
    actor.set_actor_label(label)
    actor.set_folder_path(ctx["folder"])
    actor.set_editor_property("tags", [unreal.Name(GEN_TAG)] + [unreal.Name(t) for t in extra_tags])
    return actor


def rot(x, y, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return x * c - y * s, x * s + y * c


def footprint(sm, scale, yaw):
    b = sm.get_bounding_box()
    sx, sy, sz = scale
    cx, cy = (b.min.x + b.max.x) * 0.5 * sx, (b.min.y + b.max.y) * 0.5 * sy
    hx, hy = (b.max.x - b.min.x) * 0.5 * sx, (b.max.y - b.min.y) * 0.5 * sy
    corners = [rot(cx + ax * hx, cy + ay * hy, yaw) for ax in (-1, 1) for ay in (-1, 1)] + [rot(cx, cy, yaw)]
    return rot(cx, cy, yaw), corners, b.min.z * sz, b.max.z * sz


def place(label, name, x, y, yaw=0.0, scale=1.0, z=None, zoff=0.0, ground_mode="min", collide=True, shadow=True, visible=True):
    """Places a mesh with the center of its (rotated, scaled) bounds on (x, y) in cm.
    z: absolute height of the bottom of its bounds; otherwise it rests on the ground (ground_mode min/center/max over its
    footprint) plus zoff. Returns the actor."""
    sm = mesh(name)
    if sm is None:
        return None
    scale3 = (scale, scale, scale) if not isinstance(scale, (tuple, list)) else tuple(scale)
    (ox, oy), corners, zmin, zmax = footprint(sm, scale3, yaw)
    px, py = x - ox, y - oy
    if z is None:
        samples = [ground(px + cx, py + cy) for cx, cy in corners]
        base = {"min": min(samples), "max": max(samples), "center": samples[-1]}[ground_mode]
        z = base + zoff
    pz = z - zmin
    actor = eas.spawn_actor_from_object(sm, unreal.Vector(px, py, pz), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    actor.set_actor_scale3d(unreal.Vector(*scale3))
    comp = actor.static_mesh_component
    if not collide:
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("can_ever_affect_navigation", False)
    comp.set_cast_shadow(shadow)
    # draw distance: small props (Megascans, stones, dry grass) are culled far away, where they are a few pixels
    size = max(zmax - zmin, max(abs(c[0] - corners[-1][0]) for c in corners[:4]) * 2.0)
    if name.startswith("WH:") or name.startswith(("SM_Stones", "SM_Plant")):
        comp.set_editor_property("ld_max_draw_distance", 4500.0 if size < 150.0 else 7000.0)
    if not visible:
        comp.set_visibility(False, True)
        actor.set_actor_hidden_in_game(True)
    finish(actor, label)
    stats["meshes"] += 1
    return actor


def mirrored(label, name, x, y, yaw=0.0, north=None, **kw):
    """Places a mesh in the south half at (x, y) and its mirror in the north half at (x, -y), yaw -> -yaw.
    north: optional dict overriding the arguments of the north copy (other mesh, scale...) to vary the dressing."""
    a = place(label + "_S", name, x, y, yaw, **kw)
    nkw = dict(kw)
    nname, nx, nyaw = name, x, -yaw
    if north:
        nname = north.get("name", name)
        nx = north.get("x", x)
        nyaw = north.get("yaw", -yaw)
        for k, v in north.items():
            if k not in ("name", "x", "yaw", "y"):
                nkw[k] = v
    b = place(label + "_N", nname, nx, -north.get("y", y) if north and "y" in north else -y, nyaw, **nkw)
    return a, b


def building(label, wname, iname, cx, cy, yaw, floor_off, interior_off):
    """Quarry shed and its interior (as the pack assembles them): the shed's lower part is a foundation sunk under the
    ground so its floor (floor_off above its pivot) is at ground level; the interior sits on that floor."""
    sm = mesh(wname)
    (ox, oy), corners, zmin, zmax = footprint(sm, (1, 1, 1), yaw)
    px, py = cx - ox, cy - oy
    floor = max(ground(px + c[0], py + c[1]) for c in corners[:4]) * 0.35 + ground(cx, cy) * 0.65 + 4.0
    pz = floor - floor_off
    actor = eas.spawn_actor_from_object(sm, unreal.Vector(px, py, pz), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    finish(actor, label)
    stats["meshes"] += 1
    if iname:
        ix, iy = rot(interior_off[0], interior_off[1], yaw)
        inner = eas.spawn_actor_from_object(mesh(iname), unreal.Vector(px + ix, py + iy, pz + interior_off[2]), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
        finish(inner, label + "_Interior")
        stats["meshes"] += 1
    log("Building %s: pivot (%.0f, %.0f, %.0f), floor %.0f" % (label, px, py, pz, floor))
    return actor


def collider(label, x0, x1, y0, y1, z0, z1):
    """Invisible blocking box (perimeter, gaps): never rendered, blocks players, bots and the navigation."""
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    actor = eas.spawn_actor_from_object(cube, unreal.Vector((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), unreal.Rotator())
    actor.set_actor_scale3d(unreal.Vector((x1 - x0) / 100.0, (y1 - y0) / 100.0, (z1 - z0) / 100.0))
    comp = actor.static_mesh_component
    comp.set_visibility(False, True)
    comp.set_cast_shadow(False)
    actor.set_actor_hidden_in_game(True)
    comp.set_collision_profile_name("BlockAll")
    finish(actor, label)
    stats["colliders"] += 1
    return actor


def lc(r, g, b, a=1.0):
    return unreal.LinearColor(r, g, b, a)


def light(kind, label, x, y, z, intensity, color, radius, shadows, pitch=-90.0, yaw=0.0, cone=(30.0, 60.0)):
    cls = {"point": unreal.PointLight, "spot": unreal.SpotLight, "rect": unreal.RectLight}[kind]
    actor = eas.spawn_actor_from_class(cls, unreal.Vector(x, y, z), unreal.Rotator(roll=0, pitch=pitch, yaw=yaw))
    comp = actor.get_component_by_class(unreal.LightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_intensity(intensity)
    comp.set_light_color(color)
    comp.set_editor_property("attenuation_radius", radius)
    comp.set_cast_shadows(shadows)
    if kind == "spot":
        comp.set_editor_property("inner_cone_angle", cone[0])
        comp.set_editor_property("outer_cone_angle", cone[1])
    finish(actor, label)
    stats["lights"] += 1
    if shadows:
        stats["shadow_lights"] += 1
    return actor


def lamp(label, x, y, z_mount, intensity=60.0, shadows=False, color=None, radius=1600.0, fixture="WH:BulkheadLamp", yaw=0.0):
    """Industrial lamp: the Megascans fixture plus its light just under it."""
    place(label + "_Fixture", fixture, x, y, yaw, z=z_mount, collide=False, shadow=False)
    return light("point", label, x, y, z_mount - 40.0, intensity, color or lc(1.0, 0.82, 0.62), radius, shadows)


def sign(label, text, x, y, z, yaw, size=120.0, color=None):
    """Sector sign (orientation): painted lettering on a wall or a block, read from the direction yaw faces."""
    actor = eas.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(x, y, z), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    comp = actor.get_component_by_class(unreal.TextRenderComponent)
    comp.set_text(text)
    comp.set_world_size(size)
    comp.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    comp.set_text_render_color(color or unreal.Color(r=226, g=222, b=210, a=255))
    finish(actor, label)
    stats["signs"] += 1
    return actor


def decal(label, material, x, y, size, yaw=0.0, z=None, depth=60.0):
    mat = eal.load_asset("/Game/Environment/Warehouse/MaterialInstances/Decals/" + material)
    if mat is None:
        return None
    zz = ground(x, y) if z is None else z
    actor = eas.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(x, y, zz), unreal.Rotator(roll=0, pitch=-90, yaw=yaw))
    actor.set_decal_material(mat)
    comp = actor.get_component_by_class(unreal.DecalComponent)
    comp.set_editor_property("decal_size", unreal.Vector(depth, size, size))
    finish(actor, label)
    stats["decals"] += 1
    return actor


M = 100.0  # the layout below is written in meters


# =====================================================================================================================
# Environment: sun, sky, fog, post process
# =====================================================================================================================

def build_environment():
    folder("00_Lighting")
    # late afternoon sun from the south west, warm but high enough to keep the quarry floor readable
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 3000), unreal.Rotator(roll=0, pitch=-36, yaw=58))
    comp = sun.get_component_by_class(unreal.DirectionalLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_intensity(4.6)
    comp.set_light_color(lc(1.0, 0.86, 0.70))
    comp.set_editor_property("atmosphere_sun_light", True)
    comp.set_editor_property("light_source_angle", 1.2)
    comp.set_editor_property("dynamic_shadow_distance_movable_light", 9000.0)
    finish(sun, "Sun")
    stats["lights"] += 1
    stats["shadow_lights"] += 1
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 2500), unreal.Rotator())
    comp = sky.get_component_by_class(unreal.SkyLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_editor_property("real_time_capture", True)
    comp.set_intensity(1.15)
    finish(sky, "SkyLight")
    finish(eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator()), "SkyAtmosphere")
    clouds = eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0), unreal.Rotator())
    if clouds:
        finish(clouds, "VolumetricCloud")
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, -200), unreal.Rotator())
    comp = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    # dust haze of a quarry: light, starts 40 m away, so the lines of sight stay clear; it only softens the far horizon
    for prop, value in (("fog_density", 0.0035), ("fog_height_falloff", 0.1), ("start_distance", 4000.0),
                        ("fog_inscattering_luminance", lc(0.62, 0.58, 0.52)), ("directional_inscattering_luminance", lc(0.9, 0.62, 0.38)),
                        ("enable_volumetric_fog", False)):
        try:
            comp.set_editor_property(prop, value)
        except Exception as error:
            log("WARNING fog %s: %s" % (prop, error))
    finish(fog, "HeightFog")
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 500), unreal.Rotator())
    ppv.set_editor_property("unbound", True)
    settings = ppv.get_editor_property("settings")
    for prop, value in (("bloom_intensity", 0.5), ("vignette_intensity", 0.38),
                        ("color_saturation", unreal.Vector4(0.95, 0.95, 0.95, 1.0)),
                        ("color_contrast", unreal.Vector4(1.08, 1.08, 1.08, 1.0)),
                        ("color_gain_shadows", unreal.Vector4(0.95, 1.0, 1.07, 1.0)),
                        ("color_gain_highlights", unreal.Vector4(1.04, 1.0, 0.95, 1.0)),
                        ("local_exposure_highlight_contrast_scale", 0.75), ("local_exposure_shadow_contrast_scale", 0.85),
                        ("film_grain_intensity", 0.05), ("scene_fringe_intensity", 0.12)):
        try:
            settings.set_editor_property("override_" + prop, True)
            settings.set_editor_property(prop, value)
        except Exception as error:
            log("WARNING post process %s: %s" % (prop, error))
    ppv.set_editor_property("settings", settings)
    finish(ppv, "PostProcess_Global")


# =====================================================================================================================
# Ground, perimeter and backdrop
# =====================================================================================================================

def build_ground_and_perimeter():
    folder("01_Ground")
    base = eas.spawn_actor_from_object(mesh("SM_Base_Quarry"), unreal.Vector(0, 0, BASE_Z), unreal.Rotator())
    finish(base, "Quarry_Ground")
    stats["meshes"] += 1

    folder("02_Perimeter")
    # invisible limits of the playable area, 18 m high
    collider("Limit_West", X0 - 200, X0, Y0 - 200, Y1 + 200, -500, 2400)
    collider("Limit_East", X1, X1 + 200, Y0 - 200, Y1 + 200, -500, 2400)
    collider("Limit_South", X0 - 200, X1 + 200, Y0 - 200, Y0, -500, 2400)
    collider("Limit_North", X0 - 200, X1 + 200, Y1, Y1 + 200, -500, 2400)

    # visible limits: heavy concrete barriers of the quarry along the west rim and the outer corners
    for k, y in enumerate(range(-3900, 3901, 1400)):
        place("Rim_West_Block_%d" % k, "SM_ConcreteBlock_2", X0 + 60, y, 0, zoff=-10)
    for side, sy in (("S", -1), ("N", 1)):
        for k, x in enumerate((-6900, -5500, -4100)):
            place("Rim_%s_Block_%d" % (side, k), "SM_ConcreteBlock_2", x, sy * (Y1 - 60), 90, zoff=-10)
        place("Rim_%s_Block_East" % side, "SM_ConcreteBlock_1", 3500, sy * (Y1 - 60), 90, zoff=-10)

    folder("03_Backdrop")
    # behind the spawns: the long loading sheds of the outpost (out of bounds)
    building("Backdrop_Shed_S", "SM_Warehouse_1", None, 100, -5100, 90, 380, None)
    building("Backdrop_Shed_N", "SM_Warehouse_1", None, 100, 5100, -90, 380, None)
    # east: the maintenance hall and the yard wall
    building("Backdrop_Hall_E", "SM_Warehouse_3", None, 4900, 0, 180, 601, None)
    # west, beyond the rim: stockpiles, the old rail trestle and parked haulers
    for k, (x, y, s, name) in enumerate(((-8500, -3600, 2.2, "SM_Peak_1"), (-8800, -800, 2.6, "SM_Peak_2"), (-8400, 2600, 2.0, "SM_Peak_1"),
                                         (-9200, 4800, 2.4, "SM_Peak_2"), (-9000, -5600, 2.2, "SM_Peak_2"))):
        place("Backdrop_Stockpile_%d" % k, name, x, y, k * 47.0, scale=s, zoff=-30, collide=False)
    place("Backdrop_RailTrestle", "SM_RailroadBridge", -8300, 1200, 90, zoff=-40, collide=False)
    place("Backdrop_Hauler_0", "SM_OldTruck_2", -8100, -2200, 100, collide=False)
    place("Backdrop_Crane", "SM_Crane_1", 6600, -3600, 220, zoff=0, collide=False)
    place("Backdrop_Silo_SE", "SM_Silo_3", 6200, 3800, 30, collide=False)

    # the walls of the old quarry: a ring of spoil heaps around the site closes the horizon (out of bounds, no collision)
    for k in range(26):
        ang = math.radians(k * (360.0 / 26) + 8.0)
        r = 11000.0 + (k % 3) * 1400.0
        x, y = -900.0 + math.cos(ang) * r * 1.05, math.sin(ang) * r
        name = "SM_Peak_2" if k % 2 else "SM_Peak_1"
        place("Backdrop_QuarryWall_%02d" % k, name, x, y, math.degrees(ang) + 90.0, scale=(6.5, 5.5, 3.2 + (k % 4) * 0.6),
              z=ground(max(min(x, 7600), -9300), max(min(y, 7800), -9200)) - 250.0, collide=False, shadow=False)


# =====================================================================================================================
# Spawns
# =====================================================================================================================

SPAWN_POINTS = [(-900, -4100), (-300, -4100), (300, -4100), (900, -4100), (-600, -3800), (0, -3800), (600, -3800), (1200, -3800)]


def build_spawns():
    folder("04_Spawns")
    # site office on the west side, parked trucks on the east: the staging area of each team
    mirrored("Spawn_Office", "SM_Container_1", -1700, -4050, 0, north={"name": "SM_Container_2"})
    mirrored("Spawn_Truck", "SM_OldTruck_2", 1400, -4420, 0, north={"name": "SM_OldTruck_1"})
    # front of the spawn: two barrier lines with offset gaps, no straight line of sight into the spawn
    mirrored("Spawn_Barrier_W", "SM_ConcreteBlock_1", -300, -3350, 90)
    mirrored("Spawn_Barrier_E", "SM_ConcreteBlock_1", 1300, -3350, 90)
    mirrored("Spawn_Baffle", "SM_ConcreteBlock_1", 500, -2850, 90)
    mirrored("Spawn_Pallets_A", "WH:Pallet_Euro", -1250, -3450, 12)
    mirrored("Spawn_Crates_A", "WH:TarpCargo_A", 1750, -3750, 0, north={"name": "WH:TarpCargo_B"})
    mirrored("Spawn_Drums", "WH:Barrel_Blue", 1550, -4050, 0, north={"name": "WH:Barrel_Green"})
    mirrored("Spawn_Gas", "WH:GasBottle", -1250, -3800, 0)
    # floodlights over the staging area
    for k, (x, y) in enumerate(((-300, -4300), (1200, -4300))):
        for side, sy in (("S", 1), ("N", -1)):
            light("spot", "Spawn_%s_Flood_%d" % (side, k), x, sy * y, ground(x, sy * y) + 900, 55.0, lc(1.0, 0.84, 0.66), 1800, k == 0, pitch=-80, cone=(35, 70))
    # name of the staging area on the office (orientation)
    sign("Spawn_S_Sign", "STAGING SOUTH", -1700, -3640, ground(-1700, -3640) + 360, 90, 70)
    sign("Spawn_N_Sign", "STAGING NORTH", -1700, 3640, ground(-1700, 3640) + 360, -90, 70)
    for team, sy, yaw in ((0, -1, 90), (1, 1, -90)):
        for index, (px, py) in enumerate(SPAWN_POINTS):
            y = py if sy < 0 else -py
            start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px, y, ground(px, y) + 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
            start.set_editor_property("player_start_tag", unreal.Name("Team%d" % team))
            finish(start, "PlayerStart_Team%d_%d" % (team, index))


# =====================================================================================================================
# ZONE A - quarry benches (upper plateau, west lane: open, long lines of sight broken by stockpiles and machines)
# =====================================================================================================================

def build_zone_a():
    folder("10_ZoneA_Quarry")
    # center of the lane: the crawler crane over a big stockpile, the landmark of the quarry
    place("A_Crane", "SM_Crane_1", -5900, 0, 90)
    place("A_Stockpile_Center", "SM_Peak_1", -4550, 200, 0)
    place("A_TruckBed_Center", "SM_OldTruck_Bed", -6900, -350, 80)
    # feeder hoppers fed by conveyors: cover blocks of the lane, 12 m from the middle
    mirrored("A_Hopper", "SM_Silo_2", -6800, -1500, 0, north={"name": "SM_Silo_1"})
    mirrored("A_Conveyor", "SM_Structure_3", -6950, -2850, 0, north={"name": "SM_Structure_4"})
    # stockpiles and haulers along the benches
    mirrored("A_Stockpile_Rim", "SM_Peak_2", -5550, -3000, 20, scale=0.9, north={"name": "SM_Peak_1", "yaw": 160})
    mirrored("A_Hauler", "SM_OldTruck_2", -4550, -3200, 70, north={"name": "SM_OldTruck_1", "yaw": -110})
    mirrored("A_Barrier_Bench", "SM_ConcreteBlock_1", -5400, -1100, 90)
    mirrored("A_Barrier_Rim", "SM_ConcreteBlock_2", -4500, -1650, 0)
    mirrored("A_Fuel", "SM_FuelTank", -5400, -4050, 90)
    # small cover on the open bench: pallets, drums, stones
    mirrored("A_Drums", "WH:Barrel_GrayDented", -5300, -1350, 0, north={"name": "WH:Barrel_RedCrushed"})
    mirrored("A_Crate", "WH:TarpCargo_B", -6450, -3700, 30)
    mirrored("A_Pallets", "WH:Pallet_Board", -4250, -4250, 0)
    for k, (x, y) in enumerate(((-6200, -2050), (-5200, -900), (-7300, -3350), (-4600, -2900))):
        mirrored("A_Stones_%d" % k, "SM_Stones_2", x, y, k * 70.0, scale=3.0, collide=False)
    for k, (x, y) in enumerate(((-7300, -2200), (-6600, -4200), (-4700, -600), (-5800, -3950))):
        mirrored("A_DryGrass_%d" % k, "SM_Plant_%d" % (1 + k % 4), x, y, k * 40.0, scale=1.6, collide=False, shadow=False)
    # work lights on the crane and the hoppers
    light("spot", "A_Crane_Flood", -5900, 0, ground(-5900, 0) + 1100, 45.0, lc(1.0, 0.80, 0.58), 2400, True, pitch=-70, yaw=0, cone=(30, 70))
    sign("A_Sign_S", "QUARRY PIT", -4440, -1650, ground(-4500, -1650) + 230, 0, 80)
    sign("A_Sign_N", "QUARRY PIT", -4440, 1650, ground(-4500, 1650) + 230, 0, 80)


# =====================================================================================================================
# ZONE B - processing plant (terrace and mid bench: towers, conveyors, platforms, mixed ranges)
# =====================================================================================================================

def build_zone_b():
    folder("11_ZoneB_Processing")
    # the main conveyor crosses the middle of the plant, from the lower yard up to the bench
    place("B_MainConveyor", "SM_Structure_1", -2400, 0, 90)
    # screening towers on the mid bench, one per half
    mirrored("B_Tower", "SM_Silo_4", -2750, -1700, 0, north={"yaw": 180})
    # secondary conveyors from the towers down to the yard
    mirrored("B_Conveyor_Yard", "SM_Structure_2", -1350, -1250, 90)
    # tank wagons on the terrace: cover of the lower path of the plant
    mirrored("B_TankWagon", "SM_FuelTank", -1750, -2700, 0)
    # wooden work platform of the plant (stairs and decks), against the bench
    mirrored("B_Gantry", "SM_Interior_4", -3650, -3000, 0, north={"yaw": 180})
    mirrored("B_Barrier", "SM_ConcreteBlock_1", -3700, -1500, 0)
    mirrored("B_Drums_A", "WH:Drum_PlasticA", -2100, -800, 0, north={"name": "WH:Drum_PlasticB"})
    mirrored("B_Crate", "WH:TarpCargo_A", -1550, -3550, 90)
    mirrored("B_Pallets", "WH:Pallet_Euro", -3000, -3800, 20)
    mirrored("B_Cabinet", "WH:ElectricalCabinet", -2300, -2950, 90)
    mirrored("B_Bin", "WH:MetalBin", -3400, -2300, 0)
    for k, (x, y) in enumerate(((-2450, -1700), (-3050, -1700))):
        for side, sy in (("S", 1), ("N", -1)):
            light("spot", "B_Tower_Light_%s_%d" % (side, k), x, sy * y, ground(x, sy * y) + 1300, 40.0, lc(1.0, 0.78, 0.55), 2000, k == 0, pitch=-75, cone=(30, 70))
    sign("B_Sign_S", "PROCESSING", -3640, -1500, ground(-3640, -1500) + 150, 0, 60)
    sign("B_Sign_N", "PROCESSING", -3640, 1500, ground(-3640, 1500) + 150, 0, 60)


# =====================================================================================================================
# ZONE C - logistics yard and sheds (lower plateau, east lane: close quarters, interiors)
# =====================================================================================================================

def build_zone_c():
    folder("12_ZoneC_Logistics")
    # the two loading sheds of the yard, with their wooden mezzanines
    building("C_Shed_S", "SM_Warehouse_2", "SM_Interior_2", 2950, -2400, 0, 498, (-585, -619, 498))
    building("C_Shed_N", "SM_Warehouse_2", "SM_Interior_2", 2950, 2400, 180, 498, (-585, -619, 498))
    # yard: site offices, pallet racks, cargo, trucks
    mirrored("C_Office", "SM_Container_2", 650, -2150, 90, north={"name": "SM_Container_1"})
    mirrored("C_Rack_A", "WH:PalletRack", 1550, -2950, 0)
    mirrored("C_Rack_B", "WH:PalletRack", 1550, -2500, 0, north={"name": "WH:ShelvingUnit"})
    mirrored("C_Truck", "SM_OldTruck_1", 300, -1350, -20, north={"name": "SM_OldTruck_2", "yaw": 20})
    mirrored("C_Cargo_A", "WH:TarpCargo_A", 1450, -1650, 0)
    mirrored("C_Cargo_B", "WH:TarpCargo_B", 300, -3300, 90)
    mirrored("C_Pallets_A", "WH:Pallet_Euro", -500, -2600, 40)
    mirrored("C_Pallets_B", "WH:Pallet_Half", 1750, -2150, 0)
    mirrored("C_Cardboard", "WH:Cardboard_B_03", 900, -2750, 0)
    mirrored("C_HandTruck", "WH:HandTruck", 1700, -1100, 60)
    mirrored("C_Barrels", "WH:Barrel_Gray", -1300, -2600, 0)
    # lights of the yard and the sheds
    for side, sy in (("S", 1), ("N", -1)):
        lamp("C_Shed_%s_Lamp_A" % side, 2950, sy * -1500, ground(2950, sy * -1500) + 760, 70.0, True, fixture="WH:PendantLamp")
        lamp("C_Shed_%s_Lamp_B" % side, 2950, sy * -3300, ground(2950, sy * -3300) + 760, 70.0, False, fixture="WH:PendantLamp")
        lamp("C_Office_%s_Lamp" % side, 650, sy * -1830, ground(650, sy * -1830) + 330, 30.0, False)
        light("spot", "C_Yard_%s_Flood" % side, 800, sy * -2600, ground(800, sy * -2600) + 1000, 45.0, lc(1.0, 0.86, 0.68), 2000, False, pitch=-75, cone=(35, 70))
    sign("C_Sign_S", "LOGISTICS", 1970, -2400, ground(1950, -2400) + 330, 180, 70)
    sign("C_Sign_N", "LOGISTICS", 1970, 2400, ground(1950, 2400) + 330, 180, 70)


# =====================================================================================================================
# ZONE D - maintenance and operations (center: the operations tower and its workshop, link between the lanes)
# =====================================================================================================================

def build_zone_d():
    folder("13_ZoneD_Maintenance")
    building("D_OpsTower", "SM_Warehouse_4", "SM_Interior_4", 900, 0, 90, 406, (15, -146, 406))
    # workshop around the tower
    place("D_Workbench_W", "WH:Workbench", 250, -650, 90)
    place("D_Workbench_E", "WH:Workbench", 1550, 650, -90)
    place("D_Lockers", "WH:Locker", 1650, -700, 180)
    place("D_Cabinet_A", "WH:ElectricalCabinet", 200, 700, 0)
    place("D_FuseBoard", "WH:FuseBoard", 1700, 300, 180, collide=False)
    place("D_Ladder", "WH:StepLadder", 450, 900, 30)
    place("D_Chest", "WH:StorageChest", 1300, -1000, 0)
    place("D_GasBottles", "WH:GasBottle", -150, 450, 0)
    place("D_JerryCans", "WH:JerryCan", 1450, 1000, 40)
    place("D_Crates", "WH:PlasticCrate_A", -350, -350, 20)
    place("D_Bin", "WH:MetalBin", 2050, 0, 90)
    # alley between the sheds, east of the tower: a tight link from one side of the yard to the other
    place("D_Alley_Cargo", "WH:TarpCargo_B", 2900, 250, 90)
    place("D_Alley_Pallets", "WH:Pallet_Euro", 3500, -350, 0)
    place("D_Alley_Drums", "WH:Barrel_Blue", 2400, -500, 0)
    lamp("D_Tower_Lamp_W", 300, 0, ground(300, 0) + 380, 40.0, True)
    lamp("D_Tower_Lamp_E", 1500, 0, ground(1500, 0) + 380, 40.0, False)
    lamp("D_Alley_Lamp", 3000, 0, ground(3000, 0) + 420, 40.0, False)
    sign("D_Sign", "MAINTENANCE", 900, -465, ground(900, -465) + 420, -90, 60)


# =====================================================================================================================
# Wear: decals on the yard and the bench
# =====================================================================================================================

def build_decals():
    folder("14_Decals")
    spots = [("MI_WH_Decal_Grime", 500, -2500, 900), ("MI_WH_Decal_Leak_A", -1750, -2700, 500), ("MI_WH_Decal_Debris_A", -5900, -800, 700),
             ("MI_WH_Decal_Crack", 1200, -1200, 500), ("MI_WH_Decal_ConcretePatch", 0, -4000, 800), ("MI_WH_Decal_Debris_B", -2600, -3400, 600),
             ("MI_WH_Decal_Leak_B", 900, -300, 400), ("MI_WH_Decal_Papers", 1200, -2450, 300)]
    for k, (mat, x, y, size) in enumerate(spots):
        decal("Decal_S_%d" % k, mat, x, y, size, yaw=k * 37.0)
        decal("Decal_N_%d" % k, mat, x, -y, size, yaw=-k * 37.0 + 15)


# =====================================================================================================================
# Gameplay: pickups, bot roam points, navigation bounds
# =====================================================================================================================

def build_gameplay():
    folder("20_Gameplay")
    pickup_class = unreal.load_class(None, "/Game/Variant_Shooter/Blueprints/Pickups/BP_ShooterPickup.BP_ShooterPickup_C")
    data_table = unreal.load_asset("/Game/Variant_Shooter/Blueprints/Pickups/DT_WeaponData")
    rows = [str(n) for n in unreal.DataTableFunctionLibrary.get_data_table_row_names(data_table)]

    def row(keyword):
        for n in rows:
            if keyword.lower() in n.lower():
                return n
        return rows[0] if rows else None

    for label, (x, y), keyword in (("Pickup_Grenade_Crane", (-5600, 900), "grenade"), ("Pickup_Rifle_Tower", (900, -350), "rifle"),
                                   ("Pickup_Pistol_PlantS", (-2100, -1900), "pistol"), ("Pickup_Pistol_PlantN", (-2100, 1900), "pistol")):
        pickup = eas.spawn_actor_from_class(pickup_class, unreal.Vector(x, y, ground(x, y) + 5), unreal.Rotator())
        try:
            pickup.set_editor_property("weapon_type", unreal.DataTableRowHandle(data_table=data_table, row_name=row(keyword)))
        except Exception as error:
            log("WARNING pickup %s: %s" % (label, error))
        finish(pickup, label)

    folder("20_Gameplay/BotRoamPoints")
    half = [("A_Hopper", (-6300, -1500)), ("A_Bench", (-5300, -2300)), ("A_Rim", (-4400, -3000)), ("A_West", (-7100, -2600)),
            ("B_Tower", (-2500, -2500)), ("B_Terrace", (-1700, -1700)), ("B_Gantry", (-3500, -2200)),
            ("C_Yard", (700, -2800)), ("C_ShedIn", (2300, -1500)), ("C_ShedOut", (1800, -1700)), ("C_Racks", (1200, -3100))]
    center = [("A_Crane", (-5600, 900)), ("B_Under", (-2000, 0)), ("D_Tower", (900, -800)), ("D_Alley", (3000, 0)), ("D_West", (-400, 0))]
    points = [(n + "_S", (x, y)) for n, (x, y) in half] + [(n + "_N", (x, -y)) for n, (x, y) in half] + center
    for name, (x, y) in points:
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, ground(x, y) + 60), unreal.Rotator())
        finish(point, "BotRoamPoint_" + name, ("BotRoamPoint",))
    log("Bot roam points: %d" % len(points))

    folder("20_Gameplay")
    nav = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector((X0 + X1) * 0.5, 0, 900), unreal.Rotator())
    origin, extent = nav.get_actor_bounds(False)
    if extent.x > 1.0:
        nav.set_actor_scale3d(unreal.Vector((X1 - X0) * 0.5 / extent.x, (Y1 - Y0) * 0.5 / extent.y, 1400.0 / extent.z))
    finish(nav, "NavMeshBounds_QuarryOutpost")
    origin, extent = nav.get_actor_bounds(False)
    log("NavMeshBoundsVolume center %s extent %s" % (origin, extent))


REVIEW_CAMERAS = [
    # name, location, look at: fixed points of view for the review captures of the probe (never used by the game)
    ("Overview_SW", (-9800, -7600, 4600), (-1600, 0, 300)),
    ("Overview_NE", (5600, 7200, 4200), (-2200, 0, 300)),
    ("Interior_Shed", (2250, -1100, 170), (3400, -3900, 150)),
    ("Exterior_Plant", (-600, -4300, 900), (-2800, -500, 600)),
    ("Preview", (900, -3300, 650), (-3300, 300, 700)),
]


def build_review_cameras():
    folder("30_ReviewCameras")
    for name, loc, target in REVIEW_CAMERAS:
        l = unreal.Vector(*loc)
        if name.startswith("Interior"):
            l.z = ground(loc[0], loc[1]) + loc[2]
        t = unreal.Vector(*target)
        if name.startswith("Interior"):
            t.z = ground(target[0], target[1]) + target[2]
        cam = eas.spawn_actor_from_class(unreal.CameraActor, l, unreal.MathLibrary.find_look_at_rotation(l, t))
        cam.camera_component.set_editor_property("field_of_view", 80.0)
        finish(cam, "ReviewCam_" + name, ("SF_ReviewCamera", name))


# =====================================================================================================================
# Asset optimization (optional, SF_OPTIMIZE_ASSETS=1): texture sizes of the Quarry pack
# =====================================================================================================================

KEEP_4K = ("T_Base", "T_StoneGround", "T_Soil", "T_Concrete_Quarry", "T_Asphalt_Quarry", "T_Dust")


def optimize_assets():
    changed = 0
    for path in eal.list_assets("/Game/Environment/Quarry/Textures", recursive=True, include_folder=False):
        tex = eal.load_asset(path)
        if not isinstance(tex, unreal.Texture2D):
            continue
        name = tex.get_name()
        # 4K kept for the ground and the large tiling surfaces seen up close everywhere; 2K for props and buildings
        target = 0 if name.startswith(KEEP_4K) else 2048
        if tex.get_editor_property("max_texture_size") != target:
            tex.set_editor_property("max_texture_size", target)
            eal.save_loaded_asset(tex)
            changed += 1
    log("Texture max size changed on %d Quarry textures" % changed)


# =====================================================================================================================
# Navigation checks
# =====================================================================================================================

def nav_checks():
    s0 = (200, -4100)
    s1 = (200, 4100)
    targets = [("T0 -> T1 spawn", s0, s1), ("T0 -> quarry crane", s0, (-5600, 900)), ("T0 -> quarry hopper S", s0, (-6300, -1500)),
               ("T0 -> quarry west rim N", s0, (-6000, 3500)), ("T0 -> plant tower S", s0, (-2500, -2500)), ("T0 -> plant under conveyor", s0, (-2000, 0)),
               ("T0 -> gantry S", s0, (-3500, -2200)), ("T0 -> shed S inside", s0, (2300, -1500)), ("T0 -> shed N inside", s0, (2300, 1500)),
               ("T0 -> ops tower front", s0, (900, -800)), ("T0 -> alley", s0, (3000, 0)), ("T1 -> quarry hopper S", s1, (-6300, -1500)),
               ("T1 -> shed S inside", s1, (2300, -1500)), ("T1 -> plant tower N", s1, (-2000, 2700))]
    return [(name, (a[0], a[1], ground(*a) + 100), (b[0], b[1], ground(*b) + 100)) for name, a, b in targets]


def check_navigation(world):
    ok_all = True
    for name, start, end in nav_checks():
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, unreal.Vector(*start), unreal.Vector(*end))
        if path is None or not path.is_valid():
            log("NAV FAIL  %-30s no path" % name)
            ok_all = False
            continue
        pts = path.get_editor_property("path_points")
        last = pts[-1] if pts else None
        miss = (unreal.Vector(last.x, last.y, 0) - unreal.Vector(end[0], end[1], 0)).length() if last else -1
        good = (not path.is_partial()) and miss < 200
        ok_all = ok_all and good
        log("NAV %s %-30s length %5.0f m, %2d points, end miss %4.0f cm, partial=%s" % ("OK  " if good else "FAIL", name, path.get_path_length() / 100.0, len(pts), miss, path.is_partial()))
    return ok_all


def report_overlaps():
    """Logs the colliding meshes whose bounds overlap (placement review; bounds are boxes, a hit is not always a clash)."""
    boxes = []
    for actor in eas.get_all_level_actors():
        if unreal.Name(GEN_TAG) not in actor.tags or not isinstance(actor, unreal.StaticMeshActor):
            continue
        label = actor.get_actor_label()
        comp = actor.static_mesh_component
        if label.startswith(("Quarry_Ground", "Limit_", "Backdrop_", "Rim_")) or comp.get_collision_profile_name() == "NoCollision":
            continue
        o, e = actor.get_actor_bounds(False)
        boxes.append((label, o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))
    count = 0
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[0].split("_Interior")[0] == b[0].split("_Interior")[0]:
                continue
            ox = min(a[2], b[2]) - max(a[1], b[1])
            oy = min(a[4], b[4]) - max(a[3], b[3])
            oz = min(a[6], b[6]) - max(a[5], b[5])
            if ox > 40 and oy > 40 and oz > 40:
                log("OVERLAP %-28s %-28s %4.0f x %4.0f cm" % (a[0], b[0], ox, oy))
                count += 1
    log("Overlapping pairs: %d" % count)


# =====================================================================================================================
# Main
# =====================================================================================================================

def main():
    if os.environ.get("SF_OPTIMIZE_ASSETS", "0") == "1":
        optimize_assets()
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
    build_environment()
    build_ground_and_perimeter()
    build_spawns()
    build_zone_a()
    build_zone_b()
    build_zone_c()
    build_zone_d()
    build_decals()
    build_gameplay()
    build_review_cameras()
    log("Generated: %s" % stats)
    report_overlaps()
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        log("ERROR: could not save %s" % MAP_PATH)
        return None
    log("Saved %s" % MAP_PATH)
    return world


# =====================================================================================================================
# Editor runner: waits for the editor, builds, navigation, review screenshots
# =====================================================================================================================

SCREENSHOT_DIR = os.environ.get("SF_SCREENSHOTS", "")
QUIT_EDITOR = os.environ.get("SF_QUIT_EDITOR", "0") == "1"


def g3(x, y, dz):
    return (x, y, ground(x, y) + dz)


SHOTS = [
    ("01_overview_sw", (-9500, -8500, 5200), (-1800, 0, 0)),
    ("02_overview_ne", (6500, 8000, 4800), (-1800, 0, 0)),
    ("03_topdown", (-1800, 0, 15000), (-1800, 1, 0)),
    ("04_spawn_t0", g3(200, -4300, 170), g3(200, -1000, 120)),
    ("05_quarry_south", g3(-6000, -4000, 170), g3(-5900, 0, 300)),
    ("06_quarry_crane", g3(-4600, -1200, 170), g3(-6400, 600, 300)),
    ("07_plant_terrace", g3(-1000, -3200, 170), g3(-2700, -800, 600)),
    ("08_plant_under_conveyor", g3(-900, -600, 170), g3(-3800, 400, 300)),
    ("09_yard_south", g3(-300, -3000, 170), g3(2400, -1500, 150)),
    ("10_shed_inside", g3(2400, -3800, 170), g3(3000, -800, 150)),
    ("11_ops_tower", g3(-600, -1200, 170), g3(900, 0, 400)),
    ("12_alley", g3(2400, -1500, 170), g3(3200, 1500, 150)),
    ("13_rim_long_line", g3(-4300, -3500, 170), g3(-4300, 3500, 150)),
    ("14_gantry", g3(-3600, -1500, 170), g3(-3650, -3000, 300)),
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
                log("NAV: build finished after %d frames" % runner["wait"])
                ok = check_navigation(runner["world"])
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
                    log("Screenshots saved in %s" % SCREENSHOT_DIR)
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


# Lot 16: the R2 builder imports this file as a library (SF_QUARRY_LIBRARY=1): no runner then
if os.environ.get("SF_QUARRY_LIBRARY", "0") != "1":
    log("Report file: " + REPORT)
    runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
