# Strike Force - Industrial art pass (Lot 6)
#
# Dresses /Game/Maps/Industrial, built by build_industrial.py, with the Megascans "Warehouse" assets
# (Tools/AssetSetup/import_warehouse.py). The level design is kept: no blockout actor that blocks the players
# is moved or removed. The pass:
#   1. replaces the blockout materials by the Warehouse surface materials (world aligned, scanned textures)
#   2. swaps the visuals of some blockout props for real meshes (barrels, lamps, desks, lockers, pallets...).
#      The blockout actor stays as an invisible collider, refitted to the new mesh when the sizes differ
#   3. adds set dressing out of the routes: racks and shelving against the walls, wall equipment, cable trays,
#      floor and wall decals, a few shadowless lights in the darkest passages
#   4. rebuilds the navigation and checks the bot paths, the roam points and the player starts
#
# Every prop is tested before being placed: it must not overlap a door, a stair, a spawn, a roam point or the
# collision of the existing level (logged and skipped otherwise).
# Generated actors are tagged SF_IndustrialArt, the hidden blockout actors SF_ArtHidden: running the pass again
# restores the blockout then dresses it again. Run it after build_industrial.py, in the full editor:
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin -unattended -nosplash
#                    -ExecCmds="py <path>/art_pass_industrial.py"
# Environment: SF_ART_REPORT (report file), SF_SCREENSHOTS (folder, enables the review screenshots),
# SF_QUIT_EDITOR=1 (closes the editor at the end).

import math
import os
import random
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "AssetSetup"))
import warehouse_catalog as catalog  # noqa: E402

MAP_PATH = "/Game/Maps/Industrial"
GEN_TAG = "SF_Industrial"
ART_TAG = "SF_IndustrialArt"
HIDDEN_TAG = "SF_ArtHidden"
ORIG_PREFIX = "SF_ArtOrig:"
WH = catalog.CONTENT_ROOT
REPORT = os.environ.get("SF_ART_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "art_pass_industrial_report.txt"))
SCREENSHOT_DIR = os.environ.get("SF_SCREENSHOTS", "")
QUIT_EDITOR = os.environ.get("SF_QUIT_EDITOR", "0") == "1"

# Layout constants, same values as build_industrial.py
MAP_X, MAP_Y = 4600.0, 3200.0
WH_X, WH_Y, WH_WALL = 2600.0, 1500.0, 40.0
CATWALK_Z = 400.0
SPAWN_WALL_X = 3200.0

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
eal = unreal.EditorAssetLibrary
rng = random.Random(6)
stats = {"materials_swapped": 0, "visual_swaps": 0, "props": 0, "decals": 0, "lights": 0, "skipped": 0, "colliders_refit": 0}

with open(REPORT, "w", encoding="utf-8") as _handle:
    _handle.write("")


def log(text):
    unreal.log("[IndustrialArt] " + str(text))
    with open(REPORT, "a", encoding="utf-8") as handle:
        handle.write(str(text) + "\n")


def lc(r, g, b, a=1.0):
    return unreal.LinearColor(r, g, b, a)


_cache = {}


def asset(path):
    if path not in _cache:
        _cache[path] = unreal.load_asset(path)
        if _cache[path] is None:
            log("ERROR missing asset " + path)
    return _cache[path]


def mesh(name):
    for entry in catalog.MESHES:
        base = entry["name"]
        if name == base or (entry.get("variants") and name.startswith(base + "_")):
            return asset("%s/Meshes/%s/SM_WH_%s" % (WH, entry["category"], name))
    raise KeyError(name)


def mesh_entry(name):
    for entry in catalog.MESHES:
        if name == entry["name"] or (entry.get("variants") and name.startswith(entry["name"] + "_")):
            return entry
    raise KeyError(name)


def surface(name):
    return asset("%s/MaterialInstances/Surfaces/MI_WH_%s" % (WH, name))


def decal_material(name):
    return asset("%s/MaterialInstances/Decals/MI_WH_Decal_%s" % (WH, name))


def tags_of(actor):
    return [str(tag) for tag in actor.tags]


# =====================================================================================================================
# 1. Restore a previous pass
# =====================================================================================================================

def restore_previous_pass():
    removed, restored = 0, 0
    for actor in eas.get_all_level_actors():
        tags = tags_of(actor)
        if ART_TAG in tags:
            eas.destroy_actor(actor)
            removed += 1
        elif HIDDEN_TAG in tags:
            orig = next((t[len(ORIG_PREFIX):] for t in tags if t.startswith(ORIG_PREFIX)), "")
            values = dict(item.split("=", 1) for item in orig.split(";") if "=" in item)
            comp = actor.get_component_by_class(unreal.StaticMeshComponent)
            if comp is not None:
                comp.set_visibility(values.get("visible", "1") == "1", True)
                comp.set_cast_shadow(values.get("shadow", "1") == "1")
                comp.set_collision_profile_name(values.get("collision", "BlockAll"))
                comp.set_editor_property("can_ever_affect_navigation", values.get("nav", "1") == "1")
            actor.set_actor_hidden_in_game(values.get("hidden", "0") == "1")
            if "loc" in values:
                actor.set_actor_location(unreal.Vector(*[float(v) for v in values["loc"].split(",")]), False, False)
                actor.set_actor_scale3d(unreal.Vector(*[float(v) for v in values["scale"].split(",")]))
            actor.set_editor_property("tags", [unreal.Name(t) for t in tags if t != HIDDEN_TAG and not t.startswith(ORIG_PREFIX)])
            restored += 1
    log("Previous pass: %d art actors removed, %d blockout actors restored" % (removed, restored))


# =====================================================================================================================
# 2. Materials
# =====================================================================================================================

MATERIAL_MAP = {
    "MI_IND_Concrete_Floor": "Concrete_Floor",
    "MI_IND_Concrete_Wall": "Concrete_Wall",
    "MI_IND_Asphalt": "Concrete_Yard",
    "MI_IND_Concrete_Dark": "Concrete_Dark",
    "MI_IND_Steel_Dark": "Metal_PaintedDark",
    "MI_IND_Steel_Worn": "Metal_Steel",
    "MI_IND_Cladding": "Metal_Cladding",
    "MI_IND_Paint_Yellow": "Paint_Yellow",
    "MI_IND_Paint_Red": "Paint_Red",
    "MI_IND_Paint_Blue": "Paint_Blue",
    "MI_IND_Machine": "Metal_Machine",
    "MI_IND_Container_Blue": "Container_Blue",
    "MI_IND_Container_Green": "Container_Green",
    "MI_IND_Container_Rust": "Container_Rust",
    "MI_IND_Container_Gray": "Container_Gray",
    "MI_IND_Wood_Pallet": "Wood_Dark",
    "MI_IND_Cargo_Wrapped": "Canvas_Olive",
    "MI_IND_Office_Wall": "Concrete_Office",
}


def swap_materials(generated):
    for label, actor in generated.items():
        comp = actor.get_component_by_class(unreal.StaticMeshComponent)
        if comp is None:
            continue
        for index in range(comp.get_num_materials()):
            current = comp.get_material(index)
            if current is None:
                continue
            target = MATERIAL_MAP.get(current.get_name())
            # the ground around the map, seen from far: the large tile hides the repetition
            if label == "Ground_Surroundings":
                target = "Concrete_Yard"
            if target is None:
                continue
            # wooden crates read as painted military crates; the pallets stay bare wood
            if target == "Wood_Dark" and "Crate" in label:
                target = "Crate_Olive"
            comp.set_material(index, surface(target))
            stats["materials_swapped"] += 1


# =====================================================================================================================
# Placement checks
# =====================================================================================================================

class Box:
    def __init__(self, x0, x1, y0, y1, z0, z1, name=""):
        self.x0, self.x1 = min(x0, x1), max(x0, x1)
        self.y0, self.y1 = min(y0, y1), max(y0, y1)
        self.z0, self.z1 = min(z0, z1), max(z0, z1)
        self.name = name

    def overlaps(self, other, margin=0.0):
        return (self.x0 < other.x1 - margin and self.x1 > other.x0 + margin and self.y0 < other.y1 - margin and self.y1 > other.y0 + margin
                and self.z0 < other.z1 - margin and self.z1 > other.z0 + margin)

    def __repr__(self):
        return "%s[%d..%d, %d..%d, %d..%d]" % (self.name, self.x0, self.x1, self.y0, self.y1, self.z0, self.z1)


def mirror_x(x0, x1, sign):
    return (x0, x1) if sign < 0 else (-x1, -x0)


def build_keep_out(generated):
    """Volumes where no prop may stand: doorways, stairs and their landings, spawns, gameplay points."""
    zones = []

    def zone(name, x0, x1, y0, y1, z0=0.0, z1=300.0):
        zones.append(Box(x0, x1, y0, y1, z0, z1, name))

    margin = 150.0
    # warehouse doors (both sides of the wall)
    for (x0, x1) in ((-2150, -1850), (1850, 2150), (-200, 200)):
        zone("door_S", x0 - margin, x1 + margin, -WH_Y - 250, -WH_Y + 250)
    for (x0, x1) in ((-1650, -1350), (1350, 1650)):
        zone("door_N", x0 - margin, x1 + margin, WH_Y - 250, WH_Y + 250)
    zone("door_N_upper", -260, 260, WH_Y - 250, WH_Y + 250, CATWALK_Z - 20, CATWALK_Z + 300)
    for sign in (-1, 1):
        x = sign * WH_X
        zone("loading_door", x - 300, x + 300, -550, 550)
        zone("service_door", x - 250, x + 250, -1500, -1000)
        # spawn gates
        x = sign * SPAWN_WALL_X
        for (y0, y1) in ((-2750, -2150), (-900, -500), (500, 900), (2150, 2750)):
            zone("spawn_gate", x - 300, x + 300, y0 - margin, y1 + margin)
        # stairs and landings
        a0, a1 = mirror_x(-1250, -500, sign)
        zone("mezz_stairs", a0, a1, 1180, 1430, 0, 500)
        a0, a1 = mirror_x(-3050, -2300, sign)
        zone("end_stairs", a0, a1, 1500, 1790, 0, 500)
        a0, a1 = mirror_x(-1460, -1190, sign)
        zone("mid_stairs", a0, a1, 1760, 2540, 0, 500)
        a0, a1 = mirror_x(-1400, -650, sign)
        zone("tank_stairs", a0, a1, 2890, 3160, 0, 500)
        # office doors
        zone("office_side_door", sign * 590 - 200, sign * 590 + 200, -2420, -2180)
        a0, a1 = mirror_x(-420, -200, sign)
        zone("office_north_door", a0, a1, -2050, -1750)
    zone("office_mid_door", -150, 150, -2420, -2180)
    # player starts, roam points, pickups and the navigation check targets
    for label, actor in generated.items():
        if isinstance(actor, unreal.PlayerStart) or label.startswith("BotRoamPoint_") or label.startswith("Pickup_"):
            loc = actor.get_actor_location()
            radius = 160.0 if isinstance(actor, unreal.PlayerStart) else 140.0
            zones.append(Box(loc.x - radius, loc.x + radius, loc.y - radius, loc.y + radius, loc.z - 150, loc.z + 200, label))
    zone("spawn_area_W", -MAP_X, -SPAWN_WALL_X - 300, -1700, 1700)
    zone("spawn_area_E", SPAWN_WALL_X + 300, MAP_X, -1700, 1700)
    return zones


FLOOR_LABELS = ("Ground_", "Warehouse_Floor", "Office_Floor")


def build_blockers(generated):
    """Axis aligned boxes of the existing collision, floors excluded."""
    blockers = []
    for label, actor in generated.items():
        if label.startswith(FLOOR_LABELS):
            continue
        comp = actor.get_component_by_class(unreal.StaticMeshComponent)
        if comp is None or str(comp.get_collision_profile_name()) == "NoCollision":
            continue
        origin, extent = actor.get_actor_bounds(False)
        blockers.append(Box(origin.x - extent.x, origin.x + extent.x, origin.y - extent.y, origin.y + extent.y,
                            origin.z - extent.z, origin.z + extent.z, label))
    return blockers


# =====================================================================================================================
# Prop placement
# =====================================================================================================================

ctx = {"generated": {}, "keep_out": [], "blockers": [], "folder": "Art"}


def mesh_box(static_mesh, x, y, z, yaw, scale, anchor):
    """World AABB of the mesh and the actor location that puts its bounds center at (x, y) and its bottom (or top) at z."""
    box = static_mesh.get_bounding_box()
    sx, sy, sz = scale
    corners = [(cx * sx, cy * sy) for cx in (box.min.x, box.max.x) for cy in (box.min.y, box.max.y)]
    rad = math.radians(yaw)
    rotated = [(px * math.cos(rad) - py * math.sin(rad), px * math.sin(rad) + py * math.cos(rad)) for px, py in corners]
    rx0, rx1 = min(p[0] for p in rotated), max(p[0] for p in rotated)
    ry0, ry1 = min(p[1] for p in rotated), max(p[1] for p in rotated)
    loc_x = x - (rx0 + rx1) / 2.0
    loc_y = y - (ry0 + ry1) / 2.0
    if anchor == "bottom":
        loc_z = z - box.min.z * sz
    elif anchor == "top":
        loc_z = z - box.max.z * sz
    else:
        loc_z = z
    world = Box(loc_x + rx0, loc_x + rx1, loc_y + ry0, loc_y + ry1, loc_z + box.min.z * sz, loc_z + box.max.z * sz)
    return unreal.Vector(loc_x, loc_y, loc_z), world


def tag_art(actor, label):
    actor.set_actor_label(label)
    actor.set_folder_path(ctx["folder"])
    actor.set_editor_property("tags", [unreal.Name(ART_TAG)])
    return actor


def place(label, name, x, y, z=0.0, yaw=0.0, scale=1.0, anchor="bottom", collide=None, shadow=True,
          check_blockers=None, check_keep_out=True, ignore=()):
    """
    Places SM_WH_<name> with its bounds centered on (x, y), resting on z (anchor "bottom") or hanging from it ("top").
    collide: None = the catalog collision. Returns the actor, or None when the prop would overlap the level.
    """
    static_mesh = mesh(name)
    if static_mesh is None:
        return None
    scale3 = (scale, scale, scale) if not isinstance(scale, (tuple, list)) else tuple(scale)
    if collide is None:
        collide = mesh_entry(name)["collision"] == "box"
    location, world = mesh_box(static_mesh, x, y, z, yaw, scale3, anchor)
    world.name = label
    if check_blockers is None:
        check_blockers = collide
    test = Box(world.x0, world.x1, world.y0, world.y1, max(world.z0, 3.0), world.z1)
    if check_keep_out and (collide or world.z1 - world.z0 > 15.0):
        for zone in ctx["keep_out"]:
            if test.overlaps(zone):
                log("SKIP %-34s overlaps keep-out %s" % (label, zone))
                stats["skipped"] += 1
                return None
    if check_blockers:
        for blocker in ctx["blockers"]:
            if blocker.name in ignore:
                continue
            if test.overlaps(blocker, margin=1.0):
                log("SKIP %-34s overlaps %s" % (label, blocker))
                stats["skipped"] += 1
                return None
    actor = eas.spawn_actor_from_object(static_mesh, location, unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    actor.set_actor_scale3d(unreal.Vector(*scale3))
    comp = actor.static_mesh_component
    if not collide:
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("can_ever_affect_navigation", False)
    else:
        ctx["blockers"].append(world)
    comp.set_cast_shadow(shadow)
    tag_art(actor, label)
    stats["props"] += 1
    return actor


def hide_blockout(actor, keep_collision=True):
    """Hides a blockout actor replaced by a real mesh. It keeps blocking (invisible collider) unless keep_collision is False."""
    comp = actor.get_component_by_class(unreal.StaticMeshComponent)
    loc, scale = actor.get_actor_location(), actor.get_actor_scale3d()
    orig = "visible=%d;shadow=%d;collision=%s;nav=%d;hidden=%d;loc=%f,%f,%f;scale=%f,%f,%f" % (
        1 if comp.is_visible() else 0, 1 if comp.get_editor_property("cast_shadow") else 0, comp.get_collision_profile_name(),
        1 if comp.get_editor_property("can_ever_affect_navigation") else 0, 1 if actor.is_hidden_ed() or actor.get_editor_property("hidden") else 0,
        loc.x, loc.y, loc.z, scale.x, scale.y, scale.z)
    comp.set_visibility(False, True)
    comp.set_cast_shadow(False)
    actor.set_actor_hidden_in_game(True)
    if not keep_collision:
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("can_ever_affect_navigation", False)
    actor.set_editor_property("tags", list(actor.tags) + [unreal.Name(HIDDEN_TAG), unreal.Name(ORIG_PREFIX + orig)])
    stats["visual_swaps"] += 1


def refit_collider(actor, box):
    """The blockout cube has its pivot on its min corner and a 100 cm size: moves and scales it onto box."""
    actor.set_actor_location(unreal.Vector(box.x0, box.y0, box.z0), False, False)
    actor.set_actor_scale3d(unreal.Vector((box.x1 - box.x0) / 100.0, (box.y1 - box.y0) / 100.0, (box.z1 - box.z0) / 100.0))
    stats["colliders_refit"] += 1


def actor_box(actor):
    origin, extent = actor.get_actor_bounds(False)
    return Box(origin.x - extent.x, origin.x + extent.x, origin.y - extent.y, origin.y + extent.y, origin.z - extent.z, origin.z + extent.z)


def decal(label, name, x, y, z, size, yaw=0.0, wall_normal=None, depth=40.0, aspect=1.0):
    """
    Floor decal (wall_normal None): projected downward, rotated by yaw. Wall decal: wall_normal is the direction the
    wall faces ((1, 0), (-1, 0), (0, 1), (0, -1)), the decal is centered on (x, y, z) at the wall surface.
    size: width in cm, aspect: height / width.
    """
    if wall_normal is None:
        rotation = unreal.Rotator(roll=0, pitch=-90, yaw=yaw)
    else:
        facing = math.degrees(math.atan2(-wall_normal[1], -wall_normal[0]))
        # roll 90: the top of the texture (where the leaks start) faces up
        rotation = unreal.Rotator(roll=90, pitch=0, yaw=facing)
    actor = eas.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(x, y, z), rotation)
    comp = actor.decal
    comp.set_decal_material(decal_material(name))
    comp.set_editor_property("decal_size", unreal.Vector(depth, size / 2.0, size * aspect / 2.0))
    comp.set_editor_property("fade_screen_size", 0.002)
    tag_art(actor, label)
    stats["decals"] += 1
    return actor


def point_light(label, x, y, z, intensity, radius, color):
    actor = eas.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, z), unreal.Rotator())
    comp = actor.get_component_by_class(unreal.LocalLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    comp.set_intensity(intensity)
    comp.set_light_color(color)
    comp.set_attenuation_radius(radius)
    # shadowless fill light: cheap, and kept out of the volumetric fog (it would leak through the walls)
    comp.set_cast_shadows(False)
    comp.set_volumetric_scattering_intensity(0.0)
    comp.set_editor_property("source_radius", 15.0)
    tag_art(actor, label)
    stats["lights"] += 1
    return actor


# =====================================================================================================================
# 3. Visual swaps of blockout props
# =====================================================================================================================

BARRELS = ["Barrel_Blue", "Barrel_Green", "Barrel_Gray", "Barrel_GrayDented", "Barrel_OpenA", "Barrel_OpenB"]


def swap_barrels(generated):
    """Barrel groups: visual cylinders (no collision) + one collider box. The cylinders become scanned drums."""
    ctx["folder"] = "Art/Swaps/Barrels"
    for label, actor in sorted(generated.items()):
        if "Barrels" not in label or label.endswith("_Col"):
            continue
        loc = actor.get_actor_location()
        name = BARRELS[rng.randrange(len(BARRELS))]
        hide_blockout(actor, keep_collision=False)
        place(label + "_Art", name, loc.x, loc.y, 0.0, yaw=rng.uniform(0, 360), collide=False, check_keep_out=False)


def swap_hanging_lamps(generated):
    """Truss lamps: the shade cylinder becomes an enamel pendant lamp, the bulb disc moves under it."""
    ctx["folder"] = "Art/Swaps/Lamps"
    for label, actor in sorted(generated.items()):
        if not (label.startswith("WH_Lamp_") and label.endswith("_Shade")):
            continue
        base = label[:-len("_Shade")]
        loc = actor.get_actor_location()
        top = loc.z + 25.0
        hide_blockout(actor, keep_collision=False)
        lamp = place(base + "_Pendant", "PendantLamp", loc.x, loc.y, top, scale=2.2, anchor="top", collide=False, shadow=False,
                     check_keep_out=False)
        bulb = generated.get(base + "_Bulb")
        if lamp is not None and bulb is not None:
            bottom = actor_box(lamp).z0
            bulb.set_actor_location(unreal.Vector(bulb.get_actor_location().x, bulb.get_actor_location().y, bottom + 4.0), False, False)


def swap_catwalk_tubes(generated):
    """Fluorescent tubes under the catwalk get their fixture."""
    ctx["folder"] = "Art/Swaps/Lamps"
    for label, actor in sorted(generated.items()):
        if label.startswith("RL_UnderCatwalkTube_"):
            box = actor_box(actor)
            place(label + "_Fixture", "FluorescentFixture", (box.x0 + box.x1) / 2.0, (box.y0 + box.y1) / 2.0, CATWALK_Z - 20.0,
                  anchor="top", collide=False, shadow=False, check_keep_out=False)


def swap_with_mesh(generated, label, name, yaw=0.0, scale=1.0, refit=True):
    """Hides a blockout box and places a real mesh in its footprint. The box stays as the collider, refitted to the mesh."""
    actor = generated.get(label)
    if actor is None:
        log("WARNING %s not found" % label)
        return None
    box = actor_box(actor)
    hide_blockout(actor, keep_collision=True)
    prop = place(label + "_Art", name, (box.x0 + box.x1) / 2.0, (box.y0 + box.y1) / 2.0, 0.0, yaw=yaw, scale=scale,
                 collide=False, check_keep_out=False)
    if prop is not None and refit:
        refit_collider(actor, actor_box(prop))
    return prop


def swap_furniture(generated):
    ctx["folder"] = "Art/Swaps/Furniture"
    for s in ("W", "E"):
        sign = -1 if s == "W" else 1
        # office desks and the workbenches under the mezzanine
        swap_with_mesh(generated, "Office_%s_DeskA" % s, "Workbench", yaw=0.0 if sign < 0 else 180.0)
        swap_with_mesh(generated, "Office_%s_DeskB" % s, "Workbench", yaw=90.0 if sign < 0 else 270.0)
        swap_with_mesh(generated, "Mezz_Bench_%d" % sign, "Workbench", yaw=180.0)
        # lockers: a row of scanned lockers in the footprint of the blockout block
        for label, along_x, yaw in (("Mezz_Lockers_%d" % sign, True, 180.0), ("Office_%s_Lockers" % s, False, 90.0 if sign < 0 else 270.0)):
            actor = generated.get(label)
            if actor is None:
                continue
            box = actor_box(actor)
            hide_blockout(actor, keep_collision=True)
            length = (box.x1 - box.x0) if along_x else (box.y1 - box.y0)
            count = max(1, int(length // 66.0))
            placed = []
            for index in range(count):
                t = (index + 0.5) / count
                if along_x:
                    x, y = box.x0 + t * (box.x1 - box.x0), box.y1 - 27.0
                else:
                    x, y = (box.x0 + 27.0 if sign < 0 else box.x1 - 27.0), box.y0 + t * (box.y1 - box.y0)
                prop = place("%s_Art%d" % (label, index), "Locker", x, y, 0.0, yaw=yaw, collide=False, check_keep_out=False)
                if prop is not None:
                    placed.append(actor_box(prop))
            if placed:
                refit_collider(actor, Box(min(b.x0 for b in placed), max(b.x1 for b in placed), min(b.y0 for b in placed),
                                          max(b.y1 for b in placed), 0.0, max(b.z1 for b in placed)))


def swap_pallets(generated):
    """Blockout pallet slabs (14 cm, collision kept) get scanned pallets laid over their footprint."""
    ctx["folder"] = "Art/Swaps/Pallets"
    for label, actor in sorted(generated.items()):
        if not label.endswith("_Pallet"):
            continue
        box = actor_box(actor)
        hide_blockout(actor, keep_collision=True)
        size_x, size_y = box.x1 - box.x0, box.y1 - box.y0
        # Euro pallet 124 x 118: as many as fit, slightly scaled to cover the slab exactly
        nx, ny = max(1, int(round(size_x / 120.0))), max(1, int(round(size_y / 120.0)))
        sx, sy = size_x / nx / 123.6, size_y / ny / 118.3
        for ix in range(nx):
            for iy in range(ny):
                cx = box.x0 + (ix + 0.5) * size_x / nx
                cy = box.y0 + (iy + 0.5) * size_y / ny
                place("%s_Art%d%d" % (label, ix, iy), "Pallet_Euro", cx, cy, box.z0, scale=(sx, sy, box.z1 - box.z0 > 0 and (box.z1 - box.z0) / 14.4 or 1.0),
                      collide=False, check_keep_out=False)


def swap_cargo(generated):
    """
    Cargo blocks on the pallets (low covers, collision kept as is) get covered cargo meshes fitted to their volume:
    the block is split along its long side into roughly square pieces, each filled by a scaled tarp covered load.
    """
    ctx["folder"] = "Art/Swaps/Cargo"
    for label, actor in sorted(generated.items()):
        if not label.endswith("_Cargo"):
            continue
        box = actor_box(actor)
        hide_blockout(actor, keep_collision=True)
        size_x, size_y, size_z = box.x1 - box.x0, box.y1 - box.y0, box.z1 - box.z0
        along_x = size_x >= size_y
        long_side, short_side = (size_x, size_y) if along_x else (size_y, size_x)
        count = max(1, int(round(long_side / short_side)))
        piece = long_side / count
        for index in range(count):
            name = ("TarpCargo_B", "TarpCargo_A")[(index + len(label)) % 2]
            static_mesh = mesh(name)
            dims = static_mesh.get_bounding_box().max - static_mesh.get_bounding_box().min
            # the mesh X axis goes along the piece's long side when it is the longer one
            px, py = (piece, short_side) if along_x else (short_side, piece)
            scale = (px / dims.x, py / dims.y, size_z / dims.z)
            if along_x:
                cx, cy = box.x0 + (index + 0.5) * piece, (box.y0 + box.y1) / 2.0
            else:
                cx, cy = (box.x0 + box.x1) / 2.0, box.y0 + (index + 0.5) * piece
            place("%s_Art%d" % (label, index), name, cx, cy, box.z0, scale=scale, collide=False, check_keep_out=False)


# =====================================================================================================================
# 4. Set dressing
# =====================================================================================================================

def rack_with_cargo(label, x, y, yaw):
    """Pallet rack (beam tops at 37, 131 and 235 cm) with pallets and covered cargo, against a wall."""
    rack = place(label, "PalletRack", x, y, 0.0, yaw=yaw)
    if rack is None:
        return
    loads = [("TarpCargo_B", 1.0), ("TarpCargo_A", 0.95), ("Cardboard", 1.0)]
    for level, z in enumerate((37.0, 131.0, 235.0)):
        if rng.random() < 0.15:
            continue  # an empty slot now and then
        place("%s_L%d_Pallet" % (label, level), "Pallet_Euro", x, y, z, yaw=yaw, collide=False, check_keep_out=False, check_blockers=False)
        kind, scale = loads[rng.randrange(len(loads))] if level < 2 else ("Cardboard", 1.0)
        if kind == "Cardboard":
            # a few boxes on the pallet
            for index in range(rng.randint(3, 5)):
                name = "Cardboard_A_%02d" % rng.randrange(5)
                ox, oy = rng.uniform(-40, 40), rng.uniform(-35, 35)
                place("%s_L%d_Box%d" % (label, level, index), name, x + ox, y + oy, z + 14.0 + (index // 3) * 21.0, yaw=yaw + rng.uniform(-12, 12),
                      collide=False, check_keep_out=False, check_blockers=False)
        else:
            place("%s_L%d_Cargo" % (label, level), kind, x, y, z + 14.0, yaw=yaw + rng.choice((0.0, 180.0)), scale=scale,
                  collide=False, check_keep_out=False, check_blockers=False)


def shelving_with_items(label, x, y, yaw):
    """Shelving unit (shelves at 21, 61, 101, 141 and 177 cm) with crates, boxes and cans."""
    unit = place(label, "ShelvingUnit", x, y, 0.0, yaw=yaw)
    if unit is None:
        return
    small = ["PlasticCrate_A", "PlasticCrate_B", "PlasticCrate_C", "Cardboard_B_03", "Cardboard_B_04", "Cardboard_A_04", "JerryCan", "SmallBox_01", "FlatCase"]
    rad = math.radians(yaw)
    along = (math.cos(rad), math.sin(rad))
    for level, z in enumerate((21.0, 61.0, 101.0, 141.0)):
        for slot in range(3):
            if rng.random() < 0.3:
                continue
            offset = (slot - 1) * 62.0 + rng.uniform(-8, 8)
            place("%s_S%d_%d" % (label, level, slot), small[rng.randrange(len(small))], x + along[0] * offset, y + along[1] * offset, z,
                  yaw=yaw + rng.uniform(-10, 10), collide=False, shadow=False, check_keep_out=False, check_blockers=False)


def dress_warehouse():
    ctx["folder"] = "Art/LaneB_Warehouse"
    wall_s = -WH_Y + WH_WALL / 2.0   # inner face of the south wall
    wall_n = WH_Y - WH_WALL / 2.0
    wall_x = WH_X - WH_WALL / 2.0    # inner face of the loading walls (x = -wall_x and +wall_x)
    for sign in (-1, 1):
        s = "W" if sign < 0 else "E"
        # pallet racks along the south wall, between the columns, out of the door approaches
        for index, x in enumerate((-1580.0, -1421.0, -470.0)):
            rack_with_cargo("WH_%s_Rack%d" % (s, index), sign * x, wall_s + 56.0, 0.0)
        # shelving in the north corner, behind the barrels
        for index, x in enumerate((-2262.0, -2056.0)):
            shelving_with_items("WH_%s_Shelving%d" % (s, index), sign * x, wall_n - 42.0, 180.0)
        # receiving area along the loading wall
        x_wall = sign * wall_x
        place("WH_%s_Recv_Pallet" % s, "Pallet_Euro", x_wall - sign * 66.0, 700.0, 0.0, yaw=90.0)
        place("WH_%s_Recv_Cargo" % s, "TarpCargo_B", x_wall - sign * 66.0, 700.0, 14.0, yaw=90.0)
        place("WH_%s_Recv_Chest" % s, "StorageChest", x_wall - sign * 46.0, 900.0, 0.0, yaw=90.0)
        for index in range(3):
            place("WH_%s_Recv_Gas%d" % (s, index), "GasBottle", x_wall - sign * (26.0 + 46.0 * (index % 2)), 1030.0 + index * 46.0, 0.0,
                  yaw=rng.uniform(0, 360))
        place("WH_%s_Recv_HandTruck" % s, "HandTruck", x_wall - sign * 40.0, 1140.0, 0.0, yaw=rng.uniform(-20, 20) + (0 if sign < 0 else 180))
        # electrical gear on the walls under the mezzanine
        if sign < 0:
            place("WH_FuseBoard", "FuseBoard", 0.0, wall_n - 17.0, 0.0, yaw=180.0, collide=False, check_blockers=False)
        place("WH_%s_Breaker" % s, "BreakerSwitch", sign * 600.0, wall_n - 22.0, 140.0, yaw=180.0, collide=False, check_blockers=False)
        place("WH_%s_Cabinet" % s, "ElectricalCabinet", sign * 1000.0, wall_s + 18.0, 0.0, yaw=0.0)
        # tarps on the container roofs, seen from the mezzanine
        place("WH_%s_ContainerTarp" % s, "TarpSheet", sign * 1450.0, -650.0, 259.0, yaw=rng.uniform(-10, 10), collide=False,
              check_keep_out=False, check_blockers=False)
        # power cables and cardboard on the floor along the walls
        place("WH_%s_Cable" % s, "PowerCable", sign * 1150.0, wall_s + 40.0, 0.0, yaw=rng.uniform(0, 360), collide=False)
        place("WH_%s_Flat0" % s, "CardboardFlat_B", sign * 1950.0, -1200.0, 0.0, yaw=rng.uniform(0, 360), collide=False, check_keep_out=False)
        place("WH_%s_Flat1" % s, "CardboardFlat_C", sign * 1000.0, 1350.0, 0.0, yaw=rng.uniform(0, 360), collide=False, check_keep_out=False)
        # cable trays along both long walls, in front of the columns
        for wall_y, side in ((wall_s + 60.0, "S"), (wall_n - 60.0, "N")):
            x = 0.0
            index = 0
            while x < WH_X - 300.0:
                place("WH_%s_CableTray_%s%02d" % (s, side, index), "CableTray", sign * (x + 129.0), wall_y, 640.0, collide=False, shadow=False,
                      check_keep_out=False, check_blockers=False)
                x += 258.0
                index += 1
        # stools at the workbenches
        place("WH_%s_Stool" % s, "Stool", sign * 400.0, 1200.0, 0.0, yaw=rng.uniform(0, 360), collide=False)
    # floor markings: bay numbers in front of the loading doors
    decal("WH_Stencil_W", "Stencil_1", -2250.0, -60.0, 5.0, 190.0, yaw=90.0, depth=6.0)
    decal("WH_Stencil_E", "Stencil_2", 2250.0, 60.0, 5.0, 190.0, yaw=-90.0, depth=6.0)


def dress_office():
    ctx["folder"] = "Art/LaneA_Office"
    for sign in (-1, 1):
        s = "W" if sign < 0 else "E"
        # boxes and binders on the desks (workbench top at 77 cm)
        place("Office_%s_DeskBox" % s, "Cardboard_A_04", sign * 470.0, -2525.0, 77.0, yaw=rng.uniform(-20, 20), collide=False, check_keep_out=False,
              check_blockers=False)
        place("Office_%s_DeskCase" % s, "FlatCase", sign * 200.0, -2040.0, 77.0, yaw=rng.uniform(-20, 20), collide=False, check_keep_out=False,
              check_blockers=False)
        place("Office_%s_Junction" % s, "JunctionBox", sign * 300.0, -2690.0 + 24.0, 170.0, yaw=0.0, collide=False, check_blockers=False,
              check_keep_out=False)
        decal("Office_%s_Papers" % s, "Papers", sign * 330.0, -2200.0, 5.0, 120.0, yaw=rng.uniform(0, 360), depth=6.0)
        decal("Office_%s_Grime" % s, "Grime", sign * 300.0, -2400.0, 5.0, 350.0, yaw=rng.uniform(0, 360), depth=6.0)


def dress_left_lane():
    ctx["folder"] = "Art/LaneA_Yard"
    outer_wall = -MAP_Y
    wh_south_outer = -WH_Y - WH_WALL / 2.0
    for sign in (-1, 1):
        s = "W" if sign < 0 else "E"
        # perimeter wall, outer route: shallow equipment only (keeps the route width)
        place("LL_%s_Cabinet" % s, "ElectricalCabinet", sign * 250.0, outer_wall + 18.0, 0.0)
        for index in range(3):
            place("LL_%s_Gas%d" % (s, index), "GasBottle", sign * (430.0 + index * 46.0), outer_wall + 26.0, 0.0, yaw=rng.uniform(0, 360))
        place("LL_%s_JerryCan" % s, "JerryCan", sign * 560.0, outer_wall + 20.0, 0.0, yaw=rng.uniform(-30, 30), collide=False)
        # covered pallet between the generator and the container against the wall
        place("LL_%s_WallPallet" % s, "Pallet_Euro", sign * 1475.0, outer_wall + 64.0, 0.0, yaw=rng.uniform(-3, 3))
        place("LL_%s_WallCargo" % s, "TarpCargo_B", sign * 1475.0, outer_wall + 64.0, 14.0, yaw=rng.uniform(-6, 6))
        # warehouse south facade, inner route: fuse board, cabinet, wall lamps lighting the corridor
        place("LL_%s_FuseBoard" % s, "FuseBoard", sign * 1000.0, wh_south_outer - 17.0, 0.0, yaw=0.0, collide=False, check_blockers=False)
        place("LL_%s_FacadeCabinet" % s, "ElectricalCabinet", sign * 2450.0, wh_south_outer - 18.0, 0.0, yaw=180.0)
        for index, x in enumerate((1000.0, 2450.0)):
            lamp = place("LL_%s_WallLamp%d" % (s, index), "BulkheadLamp", sign * x, wh_south_outer - 8.0, 300.0, scale=2.2, collide=False,
                         check_keep_out=False, check_blockers=False)
            if lamp is not None:
                point_light("LL_%s_WallLampLight%d" % (s, index), sign * x, wh_south_outer - 60.0, 290.0, 14.0, 750.0, lc(1.0, 0.78, 0.55))
        # cardboard and debris in the container gaps
        place("LL_%s_Flat" % s, "CardboardFlat_A", sign * 820.0, -2060.0, 0.0, yaw=rng.uniform(0, 360), collide=False)
        place("LL_%s_Spool" % s, "PlasticCrate_Bulk", sign * 2380.0, -1580.0, 0.0, yaw=rng.uniform(0, 360), collide=False)


def dress_right_lane():
    ctx["folder"] = "Art/LaneC_PipeYard"
    wh_north_outer = WH_Y + WH_WALL / 2.0
    for sign in (-1, 1):
        s = "W" if sign < 0 else "E"
        # under the catwalk: electrical gear on the warehouse facade
        place("RL_%s_FuseBoard" % s, "FuseBoard", sign * 700.0, wh_north_outer + 17.0, 0.0, yaw=180.0, collide=False, check_blockers=False)
        place("RL_%s_Junction" % s, "JunctionBox", sign * 2050.0, wh_north_outer + 22.0, 180.0, yaw=180.0, collide=False, check_blockers=False)
        # gas bottles against the perimeter wall, next to the storage tank pocket
        for index in range(3):
            place("RL_%s_Gas%d" % (s, index), "GasBottle", sign * (1540.0 + index * 46.0), MAP_Y - 30.0, 0.0, yaw=rng.uniform(0, 360))
        # dead corner near the spawn gate: steel beams on sleepers, pallets with covered cargo
        cx = sign * 2880.0
        for layer in range(2):
            for index in range(4 - layer):
                place("RL_%s_Beam%d_%d" % (s, layer, index), "IBeam", cx, 3010.0 + index * 16.0 + layer * 8.0, layer * 14.0,
                      yaw=0.0, check_keep_out=True)
        place("RL_%s_CornerPallet" % s, "Pallet_Euro", sign * 2580.0, 3080.0, 0.0, yaw=rng.uniform(-4, 4))
        place("RL_%s_CornerCargo" % s, "TarpCargo_A", sign * 2580.0, 3080.0, 14.0, yaw=rng.uniform(-4, 4))
        place("RL_%s_Drum" % s, "Drum_PlasticA", sign * 2440.0, 3150.0, 0.0, yaw=rng.uniform(0, 360))
        place("RL_%s_Canister" % s, "Canister_Plastic", sign * 2450.0, 3070.0, 0.0, yaw=rng.uniform(0, 360))
        place("RL_%s_Ladder" % s, "StepLadder", sign * 3120.0, 2990.0, 0.0, yaw=90.0, collide=False)
        # yard: hand truck and drums near the tank platform posts
        place("RL_%s_HandTruck" % s, "HandTruck", sign * 760.0, 2760.0, 0.0, yaw=rng.uniform(0, 360), collide=False)


def dress_spawns():
    ctx["folder"] = "Art/Spawns"
    for sign in (-1, 1):
        s = "Team0" if sign < 0 else "Team1"
        place("Spawn_%s_Chest" % s, "StorageChest", sign * 4510.0, -3100.0, 0.0, yaw=90.0)
        place("Spawn_%s_Cargo" % s, "TarpCargo_B", sign * 4495.0, -2985.0, 0.0, yaw=rng.uniform(-5, 5))
        place("Spawn_%s_Drum" % s, "Drum_PlasticB", sign * 4300.0, -3140.0, 0.0, yaw=rng.uniform(0, 360))


def dress_decals():
    """Wear on the floors and walls. Fixed seed: same result on every run."""
    ctx["folder"] = "Art/Decals"
    floor = [
        # warehouse: oil and patches around the machine and the forklift paths, cracks in the open floor
        ("ConcretePatch", -620, -380, 260), ("ConcretePatch", 640, 520, 240), ("ConcretePatch", -1990, 120, 300), ("ConcretePatch", 2010, -160, 280),
        ("ConcretePatch", -1100, -1150, 220), ("ConcretePatch", 1150, 1080, 230),
        ("Crack", -1650, 200, 260), ("Crack", 1500, -250, 240), ("Crack", -300, -950, 220), ("Crack", 400, 980, 260),
        ("Debris_A", -2380, -700, 220), ("Debris_B", 2350, 650, 240), ("Debris_A", -900, 1320, 200), ("Debris_B", 1050, -1320, 220),
        ("Grime", 0, -150, 600), ("Grime", -2000, 250, 450), ("Grime", 2000, -250, 450),
        # container yard and office approach
        ("ConcretePatch", -1600, -2050, 260), ("ConcretePatch", 1550, -2800, 280), ("Crack", -500, -2950, 260), ("Crack", 2100, -1950, 240),
        ("Debris_A", -2200, -3050, 260), ("Debris_B", 2300, -2650, 220), ("Grime", -1180, -3060, 350), ("Grime", 1160, -3060, 350),
        # pipe yard
        ("ConcretePatch", -800, 2330, 280), ("ConcretePatch", 820, 2330, 260), ("Crack", -1700, 2450, 260), ("Crack", 1650, 2050, 240),
        ("Debris_A", -2450, 3000, 240), ("Debris_B", 2450, 3050, 240), ("Grime", -1950, 2780, 500), ("Grime", 1950, 2780, 500),
        # spawns and approach corridors
        ("Crack", -2900, -1300, 260), ("Crack", 2900, 1300, 260), ("ConcretePatch", -3900, -2300, 260), ("ConcretePatch", 3900, 2300, 260),
    ]
    for index, (name, x, y, size) in enumerate(floor):
        # thin projection volume: the decal stays on the floor, not on the props standing on it
        decal("Floor_%02d_%s" % (index, name), name, x, y, 3.0, size, yaw=rng.uniform(0, 360), depth=6.0)
    # leaks on the concrete band of the warehouse walls (between the racks and the stairs) and on the perimeter walls
    walls = []
    for x in (-2450, -1000, 1000, 2450):
        walls.append(("Leak_A", x + rng.uniform(-60, 60), -WH_Y + WH_WALL / 2.0, 190.0, (0, 1), 230))
    for x in (-2480, 2480):
        walls.append(("Leak_B", x, WH_Y - WH_WALL / 2.0, 190.0, (0, -1), 230))
    for x in (-2250, -1350, -450, 450, 1350, 2250):
        # top of the decal on the top of the 7 m wall: the leaks start from the coping
        walls.append(("Leak_A", x + rng.uniform(-150, 150), -MAP_Y, 550.0, (0, 1), 300))
        walls.append(("Leak_B", x + rng.uniform(-150, 150), MAP_Y, 550.0, (0, -1), 300))
    for index, (name, x, y, z, normal, size) in enumerate(walls):
        decal("Wall_%02d_%s" % (index, name), name, x, y, z, size, wall_normal=normal, depth=30.0)


def add_fill_lights():
    ctx["folder"] = "Art/Lights"
    # under the mezzanine: the floor below the 4 m slab was the darkest spot of the warehouse
    for sign in (-1, 1):
        point_light("Mezz_Under_Fill_%d" % sign, sign * 280.0, 1330.0, 320.0, 10.0, 650.0, lc(1.0, 0.85, 0.65))


# =====================================================================================================================
# Navigation checks (same paths as build_industrial.py, plus every roam point and player start)
# =====================================================================================================================

NAV_CHECKS = [
    ("T0 spawn -> T1 spawn", (-4300, 0, 100), (4300, 0, 100)),
    ("Left lane, outer route", (-4300, 0, 100), (0, -2950, 100)),
    ("Left lane, inner route", (-4300, 0, 100), (0, -1700, 100)),
    ("Left lane, office west room", (-4300, 0, 100), (-300, -2300, 100)),
    ("Left lane, office east room", (-4300, 0, 100), (300, -2300, 100)),
    ("Center, south of the machine", (-4300, 0, 100), (0, -800, 100)),
    ("Center, north of the machine", (-4300, 0, 100), (0, 900, 100)),
    ("Center, under the mezzanine", (-4300, 0, 100), (0, 1300, 100)),
    ("Mezzanine (upper)", (-4300, 0, 100), (0, 1330, CATWALK_Z + 100)),
    ("Catwalk west (upper)", (-4300, 0, 100), (-1800, 1645, CATWALK_Z + 100)),
    ("Catwalk east (upper)", (4300, 0, 100), (1800, 1645, CATWALK_Z + 100)),
    ("Bridge (upper)", (-4300, 0, 100), (0, 2200, CATWALK_Z + 100)),
    ("Tank platform (upper)", (-4300, 0, 100), (0, 2925, CATWALK_Z + 100)),
    ("Pipe yard ground", (-4300, 0, 100), (0, 2450, 100)),
    ("Behind the west storage tank", (-4300, 0, 100), (-2200, 3080, 100)),
    ("T1 spawn -> left lane outer", (4300, 0, 100), (0, -2950, 100)),
    ("T1 spawn -> mezzanine", (4300, 0, 100), (0, 1330, CATWALK_Z + 100)),
]


def path_ok(world, start, end):
    path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, start, end)
    if path is None or not path.is_valid() or path.is_partial():
        return False, 0.0
    points = path.get_editor_property("path_points")
    if not points:
        return False, 0.0
    last = points[-1]
    miss = math.hypot(last.x - end.x, last.y - end.y)
    return miss < 150.0, path.get_path_length() / 100.0


def check_navigation(world):
    all_ok = True
    for (name, start, end) in NAV_CHECKS:
        ok, length = path_ok(world, unreal.Vector(*start), unreal.Vector(*end))
        all_ok &= ok
        log("NAV %s %-34s %5.0f m" % ("OK  " if ok else "FAIL", name, length))
    roam_fail, start_fail = [], []
    for actor in eas.get_all_level_actors():
        label = actor.get_actor_label()
        loc = actor.get_actor_location()
        if label.startswith("BotRoamPoint_"):
            origin = unreal.Vector(-4300 if loc.x <= 0 else 4300, 0, 100)
            ok, _ = path_ok(world, origin, loc)
            if not ok:
                roam_fail.append(label)
        elif isinstance(actor, unreal.PlayerStart):
            # (0, 0) is inside the central press: the open floor south of it
            target = unreal.Vector(0, -800, 100)
            ok, _ = path_ok(world, loc, target)
            if not ok:
                start_fail.append(label)
    log("NAV roam points unreachable: %s" % (roam_fail or "none"))
    log("NAV player starts without a path to the center: %s" % (start_fail or "none"))
    return all_ok and not roam_fail and not start_fail


# =====================================================================================================================
# Main
# =====================================================================================================================

def main():
    world = unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    restore_previous_pass()
    generated = {}
    for actor in eas.get_all_level_actors():
        if GEN_TAG in tags_of(actor):
            generated[actor.get_actor_label()] = actor
    log("Generated blockout actors: %d" % len(generated))
    ctx["generated"] = generated

    swap_materials(generated)
    log("Materials swapped: %d" % stats["materials_swapped"])

    ctx["keep_out"] = build_keep_out(generated)
    ctx["blockers"] = build_blockers(generated)
    log("Keep-out zones: %d, blockers: %d" % (len(ctx["keep_out"]), len(ctx["blockers"])))

    swap_barrels(generated)
    swap_hanging_lamps(generated)
    swap_catwalk_tubes(generated)
    swap_furniture(generated)
    swap_pallets(generated)
    swap_cargo(generated)
    # the refitted colliders changed: rebuild the blocker list before dressing
    ctx["blockers"] = build_blockers(generated)
    dress_warehouse()
    dress_office()
    dress_left_lane()
    dress_right_lane()
    dress_spawns()
    dress_decals()
    add_fill_lights()
    log("Art pass: %s" % stats)
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        log("ERROR: could not save %s" % MAP_PATH)
        return None
    log("Saved %s" % MAP_PATH)
    return world


# =====================================================================================================================
# Editor runner: dresses, rebuilds the navigation, checks it, takes the review screenshots
# =====================================================================================================================

SHOTS = [
    ("01_warehouse_from_west_door", (-2450, -250, 165), (0, 0, 120)),
    ("02_warehouse_south_aisle", (-2300, -1100, 165), (2000, -900, 120)),
    ("03_warehouse_racks", (-1500, -900, 165), (-1500, -1480, 120)),
    ("04_warehouse_northwest", (-1400, 800, 165), (-2400, 1450, 100)),
    ("05_under_mezzanine", (-250, 850, 165), (150, 1450, 100)),
    ("06_from_mezzanine", (0, 1250, 565), (0, -600, 0)),
    ("07_office_interior", (-450, -2250, 165), (-150, -2600, 90)),
    ("08_left_lane_inner", (-2450, -1750, 165), (0, -1800, 120)),
    ("09_left_lane_outer", (-2450, -2800, 165), (0, -2800, 120)),
    ("10_right_lane_yard", (-2450, 2350, 165), (0, 2450, 120)),
    ("11_catwalk", (-2250, 1645, 565), (0, 1700, 450)),
    ("12_pipe_yard_corner", (2200, 2500, 165), (3100, 3100, 60)),
    ("13_spawn_team0", (-4300, 0, 165), (-3200, 0, 120)),
    ("14_warehouse_east_half", (2450, 250, 165), (0, 0, 120)),
    ("15_overview", (-7200, -6200, 4300), (0, 0, 0)),
    ("16_wall_leaks", (-1000, -900, 170), (-1000, -1480, 170)),
    ("17_perimeter_leak", (-450, -2760, 170), (-450, -3200, 330)),
    ("18_cover_cargo", (-2500, -400, 165), (-2130, -840, 60)),
]

# SF_SHOTS="03,16": only the shots whose name starts with one of these prefixes
if os.environ.get("SF_SHOTS"):
    SHOTS = [shot for shot in SHOTS if shot[0].split("_")[0] in os.environ["SF_SHOTS"].split(",")]

runner = {"tick": 0, "phase": "wait", "shot": 0, "wait": 0, "handle": None, "busy": False, "world": None}


def finish():
    log("Done")
    if runner["handle"] is not None:
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        runner["handle"] = None
    if QUIT_EDITOR:
        unreal.SystemLibrary.quit_editor()


def aim_viewport(index):
    _, location, target = SHOTS[index]
    loc = unreal.Vector(*location)
    rot = unreal.MathLibrary.find_look_at_rotation(loc, unreal.Vector(*target))
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(loc, rot)


def on_tick(delta_time):
    # saving shows a progress dialog that ticks Slate: never run a step from inside another one
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        step()
    except Exception:
        log("EXCEPTION " + traceback.format_exc())
        runner["phase"] = "failed"
        finish()
    finally:
        runner["busy"] = False


def step():
    runner["tick"] += 1
    phase = runner["phase"]
    if phase == "wait":
        if runner["tick"] >= 60:
            runner["phase"] = "build"
    elif phase == "build":
        runner["world"] = main()
        if runner["world"] is None:
            runner["phase"] = "done"
        else:
            unreal.SystemLibrary.execute_console_command(runner["world"], "RebuildNavigation")
            runner["phase"], runner["wait"] = "nav", 0
    elif phase == "nav":
        runner["wait"] += 1
        if (runner["wait"] >= 30 and not unreal.NavigationSystemV1.is_navigation_being_built(runner["world"])) or runner["wait"] > 3000:
            ok = check_navigation(runner["world"])
            log("NAV summary: %s" % ("all paths found" if ok else "SOME PATHS FAILED"))
            unreal.EditorLoadingAndSavingUtils.save_map(runner["world"], MAP_PATH)
            log("Saved %s with its navigation data" % MAP_PATH)
            if SCREENSHOT_DIR:
                os.makedirs(SCREENSHOT_DIR, exist_ok=True)
                runner["phase"], runner["shot"], runner["wait"] = "shots", 0, 0
                aim_viewport(0)
            else:
                runner["phase"] = "done"
    elif phase == "shots":
        runner["wait"] += 1
        # Lumen and the texture streaming need a few seconds to settle after a camera cut
        if runner["wait"] == 240:
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, os.path.join(SCREENSHOT_DIR, SHOTS[runner["shot"]][0] + ".png"))
        elif runner["wait"] >= 290:
            runner["shot"] += 1
            runner["wait"] = 0
            if runner["shot"] >= len(SHOTS):
                log("Screenshots saved in %s" % SCREENSHOT_DIR)
                runner["phase"] = "done"
            else:
                aim_viewport(runner["shot"])
    if runner["phase"] == "done":
        runner["phase"] = "finished"
        finish()


# SF_ART_PASS_LIBRARY=1: imported by another builder (visual_pass_industrial.py, Lot 12) for its placement helpers and
# navigation checks only, the pass itself does not run
if os.environ.get("SF_ART_PASS_LIBRARY", "0") != "1":
    unreal.log("[IndustrialArt] Report file: " + REPORT)
    runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
