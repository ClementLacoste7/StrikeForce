# Strike Force - Industrial visual pass (Lot 12, visual overhaul)
#
# Runs after build_industrial.py and art_pass_industrial.py, on /Game/Maps/Industrial. The level design, the collisions
# that block the players, the spawns and the navigation stay those of the previous lots. The pass:
#   1. lighting and atmosphere: late afternoon sun, haze, warehouse air (local fog volume), lamp colors per zone
#      (cool metal halide in the warehouse, sodium in lane A, cool fluorescent in lane C), post process grading.
#      The values it changes on existing actors are saved once, before the first change, in
#      data/industrial_lighting_lot11.json: every run starts from them, SF_VISUAL_REVERT=1 only restores them
#   2. wear and signage with the Megascans decals (rust plates and streaks on the containers, steel plates and
#      painted lines on the floors, stencilled lot numbers on the olive cargo crates: read as military supply crates)
#   3. infrastructure on the bare perimeter walls (cable trays, junction boxes), out of reach and without collision.
#      No prop with collision is added: the routes, the covers and the navigation stay those of Lot 6
#   4. rebuilds the navigation and runs the navigation checks of the art pass, then saves the map
#
# Generated actors are tagged SF_IndustrialVisual and sorted in the "Visual" folder of the World Outliner: running the
# pass again removes them first. Run it in the full editor (the navigation rebuild needs it):
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin -unattended -nosplash
#                    -ExecCmds="py <path>/visual_pass_industrial.py"
# Environment: SF_VISUAL_REPORT (report file), SF_VISUAL_REVERT=1 (restore the Lot 11 lighting and remove the actors of
# the pass, nothing else), SF_QUIT_EDITOR=1 (closes the editor at the end).

import json
import math
import os
import random
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get("SF_VISUAL_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "visual_pass_industrial_report.txt"))
REVERT = os.environ.get("SF_VISUAL_REVERT", "0") == "1"
QUIT_EDITOR = os.environ.get("SF_QUIT_EDITOR", "0") == "1"
SNAPSHOT = os.path.join(HERE, "data", "industrial_lighting_lot11.json")

# the art pass as a library: placement helpers (keep-out zones, blockers, decals) and navigation checks
os.environ["SF_ART_PASS_LIBRARY"] = "1"
os.environ["SF_ART_REPORT"] = REPORT
sys.path.insert(0, HERE)
import art_pass_industrial as art  # noqa: E402

VIS_TAG = "SF_IndustrialVisual"
MAP_PATH = art.MAP_PATH
eas = art.eas
rng = random.Random(12)
counts = {"props": 0, "decals": 0, "lights": 0, "fog_volumes": 0, "changed_properties": 0, "skipped": 0}


def log(text):
    art.log("[Visual] " + str(text))


def lc(r, g, b, a=1.0):
    return unreal.LinearColor(r, g, b, a)


def retag(actor, folder):
    actor.set_editor_property("tags", [unreal.Name(VIS_TAG)])
    actor.set_folder_path(folder)
    return actor


def vplace(folder, label, name, x, y, z=0.0, **kwargs):
    skipped = art.stats["skipped"]
    actor = art.place(label, name, x, y, z, **kwargs)
    if actor is None:
        counts["skipped"] += art.stats["skipped"] - skipped
        return None
    counts["props"] += 1
    return retag(actor, folder)


def vdecal(folder, label, name, x, y, z, width, height=None, **kwargs):
    """
    Decal of width x height cm (height = width when omitted). Width runs along the texture U axis: horizontal on a wall,
    along the yaw on the floor. The decal shader maps U to the local Z axis of the decal box and V to its local Y axis
    (art.decal sizes Y with "size" and Z with "size * aspect"): size = height, aspect = width / height.
    """
    height = width if height is None else height
    actor = art.decal(label, name, x, y, z, height, aspect=width / height, **kwargs)
    counts["decals"] += 1
    return retag(actor, folder)


# =====================================================================================================================
# 0. Snapshot of the Lot 11 lighting, restore
# =====================================================================================================================

LIGHT_PROPS = ["intensity", "light_color", "attenuation_radius", "cast_shadows", "volumetric_scattering_intensity", "source_radius",
               "use_temperature", "temperature", "indirect_lighting_intensity", "specular_scale"]
SUN_PROPS = ["intensity", "light_color", "light_source_angle", "volumetric_scattering_intensity", "cast_shadows"]
SKY_PROPS = ["intensity", "light_color", "volumetric_scattering_intensity"]
FOG_PROPS = ["fog_density", "fog_height_falloff", "fog_inscattering_luminance", "fog_max_opacity", "start_distance", "enable_volumetric_fog",
             "volumetric_fog_scattering_distribution", "volumetric_fog_albedo", "volumetric_fog_extinction_scale", "volumetric_fog_distance",
             "directional_inscattering_luminance", "directional_inscattering_exponent"]
ATMOSPHERE_PROPS = ["mie_scattering_scale", "mie_absorption_scale", "mie_anisotropy", "aerial_pespective_view_distance_scale",
                    "multi_scattering_factor", "rayleigh_scattering_scale"]
PP_PROPS = ["bloom_intensity", "vignette_intensity", "color_saturation", "color_contrast", "color_gain_shadows", "color_gain_highlights",
            "color_gamma", "auto_exposure_bias", "local_exposure_shadow_contrast_scale", "local_exposure_highlight_contrast_scale",
            "film_grain_intensity", "scene_fringe_intensity", "white_temp", "ambient_occlusion_intensity"]


def to_json(value):
    if isinstance(value, (bool, int, float, str)) or value is None:
        return value
    if isinstance(value, unreal.EnumBase):
        return {"__enum__": type(value).__name__, "name": value.name}
    if isinstance(value, unreal.StructBase):
        return {"__struct__": type(value).__name__, "text": value.export_text()}
    return {"__str__": str(value)}


def from_json(value):
    if isinstance(value, dict):
        if "__enum__" in value:
            return getattr(getattr(unreal, value["__enum__"]), value["name"])
        if "__struct__" in value:
            struct = getattr(unreal, value["__struct__"])()
            struct.import_text(value["text"])
            return struct
        return None
    return value


def read_props(obj, props):
    values = {}
    for prop in props:
        try:
            values[prop] = to_json(obj.get_editor_property(prop))
        except Exception:
            pass
    return values


def write_props(obj, values):
    for prop, value in values.items():
        value = from_json(value)
        if value is None:
            continue
        try:
            obj.set_editor_property(prop, value)
        except Exception as error:
            log("WARNING restore %s.%s: %s" % (obj.get_name(), prop, str(error)[:120]))


def find_actors():
    found = {"lights": {}, "sun": None, "sky": None, "fog": None, "atmosphere": None, "ppv": None}
    for actor in eas.get_all_level_actors():
        if VIS_TAG in art.tags_of(actor):
            continue
        if isinstance(actor, unreal.DirectionalLight):
            found["sun"] = actor
        elif isinstance(actor, unreal.SkyLight):
            found["sky"] = actor
        elif isinstance(actor, unreal.ExponentialHeightFog):
            found["fog"] = actor
        elif isinstance(actor, unreal.SkyAtmosphere):
            found["atmosphere"] = actor
        elif isinstance(actor, unreal.PostProcessVolume) and actor.get_actor_label() == "PostProcess_Global":
            found["ppv"] = actor
        elif isinstance(actor, (unreal.PointLight, unreal.SpotLight)):
            found["lights"][actor.get_actor_label()] = actor
    return found


def light_comp(actor):
    return actor.get_component_by_class(unreal.LightComponent)


def take_snapshot(found):
    snap = {"lights": {}, "light_transforms": {}}
    for label, actor in found["lights"].items():
        snap["lights"][label] = read_props(light_comp(actor), LIGHT_PROPS)
        loc = actor.get_actor_location()
        snap["light_transforms"][label] = [loc.x, loc.y, loc.z]
    sun = found["sun"]
    snap["sun"] = read_props(light_comp(sun), SUN_PROPS)
    rot = sun.get_actor_rotation()
    snap["sun_rotation"] = [rot.roll, rot.pitch, rot.yaw]
    snap["sky"] = read_props(found["sky"].light_component, SKY_PROPS)
    snap["fog"] = read_props(found["fog"].component, FOG_PROPS)
    snap["atmosphere"] = read_props(found["atmosphere"].get_component_by_class(unreal.SkyAtmosphereComponent), ATMOSPHERE_PROPS)
    settings = found["ppv"].settings
    snap["post_process"] = {}
    for prop in PP_PROPS:
        try:
            snap["post_process"][prop] = [settings.get_editor_property("override_" + prop), to_json(settings.get_editor_property(prop))]
        except Exception:
            pass
    os.makedirs(os.path.dirname(SNAPSHOT), exist_ok=True)
    with open(SNAPSHOT, "w", encoding="utf-8") as handle:
        json.dump(snap, handle, indent=1)
    log("Snapshot of the Lot 11 lighting written: %s" % SNAPSHOT)
    return snap


def restore_snapshot(found, snap):
    for label, values in snap["lights"].items():
        actor = found["lights"].get(label)
        if actor is None:
            log("WARNING light %s of the snapshot not found" % label)
            continue
        write_props(light_comp(actor), values)
        x, y, z = snap["light_transforms"][label]
        actor.set_actor_location(unreal.Vector(x, y, z), False, False)
    write_props(light_comp(found["sun"]), snap["sun"])
    roll, pitch, yaw = snap["sun_rotation"]
    found["sun"].set_actor_rotation(unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), False)
    write_props(found["sky"].light_component, snap["sky"])
    write_props(found["fog"].component, snap["fog"])
    write_props(found["atmosphere"].get_component_by_class(unreal.SkyAtmosphereComponent), snap["atmosphere"])
    settings = found["ppv"].settings
    for prop, (override, value) in snap["post_process"].items():
        try:
            settings.set_editor_property("override_" + prop, override)
            value = from_json(value)
            if value is not None:
                settings.set_editor_property(prop, value)
        except Exception as error:
            log("WARNING restore post process %s: %s" % (prop, str(error)[:120]))
    found["ppv"].set_editor_property("settings", settings)


def remove_previous_pass():
    removed = 0
    for actor in eas.get_all_level_actors():
        if VIS_TAG in art.tags_of(actor):
            eas.destroy_actor(actor)
            removed += 1
    log("Previous visual pass: %d actors removed" % removed)


# =====================================================================================================================
# 1. Lighting and atmosphere
# =====================================================================================================================

def setp(obj, prop, value):
    try:
        if prop == "light_color":
            # FColor property: set through the component function, which takes a linear color
            obj.set_light_color(value)
        else:
            obj.set_editor_property(prop, value)
        counts["changed_properties"] += 1
    except Exception as error:
        log("WARNING %s.%s: %s" % (obj.get_name(), prop, str(error)[:160]))


def tune_lights(found):
    lights = found["lights"]

    def each(prefix, **values):
        n = 0
        for label, actor in sorted(lights.items()):
            if label.startswith(prefix):
                comp = light_comp(actor)
                for prop, value in values.items():
                    if prop == "scale_intensity":
                        setp(comp, "intensity", comp.get_editor_property("intensity") * value)
                    elif prop == "volumetric_if_shadowed":
                        if comp.get_editor_property("cast_shadows"):
                            setp(comp, "volumetric_scattering_intensity", value)
                    else:
                        setp(comp, prop, value)
                n += 1
        if n == 0:
            log("WARNING no light %s*" % prefix)
        return n

    # sun: lower and warmer (late afternoon), softer shadow edges, stronger shafts in the warehouse air
    sun = found["sun"]
    # (same direction as Lot 6: its patches of sun through the skylights shape the warehouse floor)
    comp = light_comp(sun)
    setp(comp, "intensity", 4.3)
    setp(comp, "light_color", lc(1.0, 0.83, 0.64))
    setp(comp, "light_source_angle", 1.5)
    setp(comp, "volumetric_scattering_intensity", 2.5)
    # sky light: lifts the black shade of the outdoor lanes a little (readability)
    setp(found["sky"].light_component, "intensity", 1.1)

    # warehouse high bays: warm white, brighter pools under the lamps; the shadowed ones draw their cone in the air
    each("WH_Lamp_", light_color=lc(1.0, 0.90, 0.76), scale_intensity=1.5, volumetric_if_shadowed=1.8)
    # lane A: sodium floodlights on the perimeter wall and wall lamps on the facade
    each("LL_Flood_", light_color=lc(1.0, 0.62, 0.30), scale_intensity=1.25)
    each("LL_W_WallLampLight", light_color=lc(1.0, 0.66, 0.36), scale_intensity=1.3)
    each("LL_E_WallLampLight", light_color=lc(1.0, 0.66, 0.36), scale_intensity=1.3)
    # office: cool fluorescent
    each("Office_", light_color=lc(0.80, 0.92, 1.0))
    # lane C: cold fluorescent tubes under the catwalk, cool LED on the north wall, the sodium lamp of the tank platform
    each("RL_UnderCatwalk_", light_color=lc(0.70, 0.88, 1.0), scale_intensity=1.35)
    each("RL_WallLamp_", light_color=lc(0.78, 0.90, 1.0), scale_intensity=1.15)
    each("RL_TankPlatform_Light", light_color=lc(1.0, 0.60, 0.28), scale_intensity=1.2)
    # spawns: a hint of the team color in the canopy light (team 0 blue in the west, team 1 red in the east)
    each("Spawn_Team0_Light", light_color=lc(0.84, 0.92, 1.0))
    each("Spawn_Team1_Light", light_color=lc(1.0, 0.86, 0.80))
    # loading dock lamps: sodium
    each("Approach_", light_color=lc(1.0, 0.70, 0.40))
    # under the mezzanine (Lot 6 fill lights): 80 cm under the slab they burnt the ceiling. Lower, softer
    for label in ("Mezz_Under_Fill_-1", "Mezz_Under_Fill_1"):
        actor = lights.get(label)
        if actor is not None:
            loc = actor.get_actor_location()
            actor.set_actor_location(unreal.Vector(loc.x, loc.y, 240.0), False, False)
            comp = light_comp(actor)
            setp(comp, "intensity", 8.0)
            setp(comp, "source_radius", 40.0)
            setp(comp, "light_color", lc(0.88, 0.94, 1.0))


def tune_atmosphere(found):
    fog = found["fog"].component
    # outdoor haze: a little denser, with a warm in-scattering (the fog was black: it only darkened the distance)
    setp(fog, "fog_density", 0.015)
    setp(fog, "fog_height_falloff", 0.2)
    setp(fog, "fog_inscattering_luminance", lc(0.10, 0.09, 0.075))
    setp(fog, "fog_max_opacity", 0.85)
    setp(fog, "start_distance", 1000.0)
    # the volumetric fog (sun shafts through the skylights, lamp cones) is denser than the height fog
    setp(fog, "volumetric_fog_extinction_scale", 1.6)
    setp(fog, "volumetric_fog_scattering_distribution", 0.6)
    atmosphere = found["atmosphere"].get_component_by_class(unreal.SkyAtmosphereComponent)
    # late afternoon haze: a few more aerosols, a softer horizon
    setp(atmosphere, "mie_scattering_scale", 0.0055)
    setp(atmosphere, "aerial_pespective_view_distance_scale", 1.2)

    # warehouse air: dust in suspension, visible in the sun shafts and the lamp cones. A local fog volume (cheap, rendered
    # with the volumetric fog), inside the shell only
    volume = eas.spawn_actor_from_class(unreal.LocalFogVolume, unreal.Vector(0.0, 0.0, 520.0), unreal.Rotator())
    if volume is None:
        log("WARNING local fog volume not spawned")
        return
    comp = volume.get_component_by_class(unreal.LocalFogVolumeComponent)
    # densities are per unit of the volume sphere (500 cm x scale: 25 m along the warehouse, 14 m across), the falloff
    # is x0.01 per unit: about 0.004 per meter at eye height, 15 % of haze over 40 m (enemies stay readable)
    for prop, value in (("radial_fog_extinction", 0.0), ("height_fog_extinction", 0.05), ("height_fog_falloff", 100.0), ("height_fog_offset", 0.0),
                        ("fog_phase_g", 0.45), ("fog_albedo", lc(0.62, 0.58, 0.52)), ("fog_emissive", lc(0.0, 0.0, 0.0))):
        setp(comp, prop, value)
    # unit sphere of the component: scaled to the warehouse (52 x 30 x 11 m) minus a margin
    volume.set_actor_scale3d(unreal.Vector(5.0, 2.85, 1.1))
    volume.set_actor_label("WH_Air_LocalFog")
    retag(volume, "Visual/Atmosphere")
    origin, extent = volume.get_actor_bounds(False)
    log("Local fog volume bounds: center %s extent %s" % (origin, extent))
    counts["fog_volumes"] += 1


def tune_post_process(found):
    ppv = found["ppv"]
    settings = ppv.settings
    # exposure unchanged (fixed exposure of the project); the local exposure keeps the sunlit floor and the sky in check
    for prop, value in (("color_saturation", unreal.Vector4(1.0, 1.0, 1.0, 1.0)),
                        ("color_contrast", unreal.Vector4(1.1, 1.1, 1.1, 1.0)),
                        ("color_gain_shadows", unreal.Vector4(0.94, 1.0, 1.08, 1.0)),
                        ("color_gain_highlights", unreal.Vector4(1.04, 1.0, 0.95, 1.0)),
                        ("bloom_intensity", 0.55),
                        ("vignette_intensity", 0.42),
                        ("local_exposure_highlight_contrast_scale", 0.8),
                        ("film_grain_intensity", 0.06)):
        try:
            settings.set_editor_property("override_" + prop, True)
            settings.set_editor_property(prop, value)
            counts["changed_properties"] += 1
        except Exception as error:
            log("WARNING post process %s: %s" % (prop, str(error)[:160]))
    ppv.set_editor_property("settings", settings)


# =====================================================================================================================
# 2. Wear and signage (decals)
# =====================================================================================================================

def container_bodies(generated):
    bodies = []
    for label, actor in sorted(generated.items()):
        if not label.endswith("_Body") or "Cont" not in label or art.HIDDEN_TAG in art.tags_of(actor):
            continue
        box = art.actor_box(actor)
        box.name = label
        bodies.append(box)
    return bodies


def dress_containers(generated):
    """Rust plates, streaks and peeling paint on the long sides, a stencilled number on the doors' side"""
    folder = "Visual/Decals/Containers"
    plates = ["RustPlate_A", "RustPlate_C", "RustPlate_D"]
    bodies = container_bodies(generated)
    for index, box in enumerate(bodies):
        long_x = (box.x1 - box.x0) >= (box.y1 - box.y0)
        faces = [((0, -1), box.y0), ((0, 1), box.y1)] if long_x else [((-1, 0), box.x0), ((1, 0), box.x1)]
        length = (box.x1 - box.x0) if long_x else (box.y1 - box.y0)
        start = box.x0 if long_x else box.y0
        for face_index, (normal, coord) in enumerate(faces):
            # streaks from the roof
            t = start + length * rng.uniform(0.25, 0.75)
            x, y = (t, coord) if long_x else (coord, t)
            vdecal(folder, "Cont_%02d_%d_Streak" % (index, face_index), "Leak_B", x, y, box.z1 - 70.0, 150.0, wall_normal=normal, depth=12.0)
            # a rusty repair plate low on the side, one face out of two
            if (index + face_index) % 2 == 0:
                t = start + length * rng.choice((0.18, 0.82))
                x, y = (t, coord) if long_x else (coord, t)
                # the plates of the pack are 4:1 strips: a rusty rail low on the side
                vdecal(folder, "Cont_%02d_%d_Plate" % (index, face_index), plates[(index + face_index) % len(plates)], x, y, box.z0 + 32.0, 170.0, 42.0,
                       wall_normal=normal, depth=12.0)
            else:
                t = start + length * rng.uniform(0.3, 0.7)
                x, y = (t, coord) if long_x else (coord, t)
                vdecal(folder, "Cont_%02d_%d_Peel" % (index, face_index), "PaintPeel", x, y, box.z0 + 55.0, 130.0, 65.0, wall_normal=normal, depth=12.0)
        # container number on one end
        end_normal, end_coord = ((-1, 0), box.x0) if long_x else ((0, -1), box.y0)
        cx, cy = (end_coord, (box.y0 + box.y1) / 2.0) if long_x else ((box.x0 + box.x1) / 2.0, end_coord)
        digit = ["Stencil_4", "Stencil_5", "Stencil_0", "Stencil_3", "Stencil_1", "Stencil_2"][index % 6]
        vdecal(folder, "Cont_%02d_Number" % index, digit, cx, cy, box.z0 + 175.0, 120.0, wall_normal=end_normal, depth=12.0)
    log("Containers dressed: %d" % len(bodies))


def dress_crates(generated):
    """Blockout cargo crates (olive): stencilled lot numbers and scuffed paint, read as military supply crates"""
    folder = "Visual/Decals/Crates"
    n = 0
    digits = ["Stencil_1", "Stencil_2", "Stencil_3", "Stencil_4", "Stencil_5", "Stencil_0"]
    for label, actor in sorted(generated.items()):
        if "Crate" not in label or art.HIDDEN_TAG in art.tags_of(actor):
            continue
        comp = actor.get_component_by_class(unreal.StaticMeshComponent)
        material = comp.get_material(0) if comp else None
        if material is None or "Crate_Olive" not in material.get_name():
            continue
        box = art.actor_box(actor)
        # the face toward the map center (most seen)
        cx, cy = (box.x0 + box.x1) / 2.0, (box.y0 + box.y1) / 2.0
        if abs(cx) > abs(cy) * 1.5:
            normal = (-1, 0) if cx > 0 else (1, 0)
            fx, fy = (box.x0 if cx > 0 else box.x1), cy
        else:
            normal = (0, -1) if cy > 0 else (0, 1)
            fx, fy = cx, (box.y0 if cy > 0 else box.y1)
        height = box.z1 - box.z0
        vdecal(folder, "Crate_%s_Number" % label, digits[n % len(digits)], fx, fy, box.z0 + height * 0.55, min(90.0, height * 0.9),
               wall_normal=normal, depth=6.0)
        vdecal(folder, "Crate_%s_Wear" % label, "PaintWorn_Yellow" if n % 3 == 0 else "Grime", fx, fy, box.z0 + height * 0.25, 70.0, 45.0,
               wall_normal=normal, depth=6.0)
        n += 1
    log("Crates dressed: %d" % n)


def floor_line(folder, label, x0, y0, x1, y1, width_cm=12.0, name="FloorLine_Yellow"):
    """Painted floor line from (x0, y0) to (x1, y1), in pieces of 8 m at most"""
    length = math.hypot(x1 - x0, y1 - y0)
    pieces = max(1, int(math.ceil(length / 800.0)))
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
    # the painted line fills about half of the cropped band (FloorLine texture): the band is stretched to twice the width
    size = length / pieces
    for i in range(pieces):
        t = (i + 0.5) / pieces
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        # decal width along the line, its height (aspect) across: the band of the texture
        vdecal(folder, label + "_%02d" % i, name, x, y, 3.0, size + 4.0, width_cm * 2.0, yaw=yaw, depth=6.0)


def dress_floors():
    folder = "Visual/Decals/Floor"
    # warehouse: pedestrian walkway along the south racks (two yellow lines), interrupted at the doors
    for (xa, xb) in ((-2450, -2250), (-1750, -350), (350, 1750), (2250, 2450)):
        floor_line(folder, "WH_Walkway_S_%d" % xa, xa, -1250.0, xb, -1250.0)
    # loading bays: white bay lines in front of the loading doors (truck lanes of the spawns)
    for sign in (-1, 1):
        x = sign * 3900.0
        for y in (-1500.0, 1500.0):
            floor_line(folder, "Spawn_BayLine_%d_%d" % (sign, y), x - 500.0, y, x + 500.0, y, name="FloorLine")
    # steel plates on the floor: trench covers along the routes
    plates = [(-1800, -300), (1800, 300), (-600, 1000), (600, -1000), (-1500, -2200 + 0), (1500, -2800), (-900, 2450), (900, 2450),
              (-2900, 1200), (2900, -1200), (-2900, -2400), (2900, 2400)]
    for index, (x, y) in enumerate(plates):
        vdecal(folder, "SteelPlate_%02d" % index, "RustPlate_B", x, y, 3.0, 220.0, 55.0, yaw=rng.choice((0.0, 90.0)) + rng.uniform(-2, 2), depth=6.0)
    # oil and rust stains under the parked machines and at the container doors
    stains = [(-2010, 250), (2010, -250), (-1950, -2300), (1950, -2300), (-1650, 720), (1650, -720), (-4430, 2580), (4430, -2580)]
    for index, (x, y) in enumerate(stains):
        vdecal(folder, "Stain_%02d" % index, "Leak_A", x, y, 3.0, 220.0, yaw=rng.uniform(0, 360), depth=6.0)


def dress_walls():
    """Peeling paint and rust on the lower concrete band of the warehouse, around the doors (where it is knocked)"""
    folder = "Visual/Decals/Walls"
    wall_s_out = -art.WH_Y - art.WH_WALL / 2.0
    wall_n_out = art.WH_Y + art.WH_WALL / 2.0
    for sign in (-1, 1):
        for index, x in enumerate((1550.0, 2280.0, 620.0)):
            vdecal(folder, "Facade_S_%d_%d" % (sign, index), "PaintPeel", sign * x, wall_s_out, 60.0, 160.0, 80.0, wall_normal=(0, -1), depth=10.0)
            vdecal(folder, "Facade_N_%d_%d" % (sign, index), "PaintPeel", sign * (x + 150.0), wall_n_out, 60.0, 160.0, 80.0, wall_normal=(0, 1), depth=10.0)
        # spawn walls, approach side
        x = sign * (art.SPAWN_WALL_X + art.WH_WALL / 2.0 - 20.0)
        for index, y in enumerate((-1500.0, 1500.0)):
            vdecal(folder, "SpawnWall_%d_%d" % (sign, index), "Leak_A", x, y, 230.0, 220.0, wall_normal=(sign, 0), depth=10.0)


# =====================================================================================================================
# 3. Infrastructure on the bare walls
# =====================================================================================================================

def cable_run(folder, label, x0, x1, y, z, yaw, lamps_every=0, wall_normal_y=1):
    """Cable tray along a wall from x0 to x1 at height z, junction boxes and bulkhead lamps under it"""
    tray = art.mesh("CableTray")
    length = tray.get_bounding_box().max.x - tray.get_bounding_box().min.x if tray else 258.0
    x = x0
    index = 0
    while x + length <= x1 + 1.0:
        vplace(folder, "%s_Tray%02d" % (label, index), "CableTray", x + length / 2.0, y, z, yaw=yaw, collide=False, shadow=False,
               check_keep_out=False, check_blockers=False)
        # junction boxes every fourth tray, never over the lane signs painted at x = +/-2700
        if index % 4 == 1 and abs(abs(x + length / 2.0) - 2700.0) > 400.0:
            vplace(folder, "%s_Junction%02d" % (label, index), "JunctionBox", x + length / 2.0, y + wall_normal_y * 12.0, z - 70.0,
                   yaw=0.0 if wall_normal_y > 0 else 180.0, collide=False, shadow=False, check_keep_out=False, check_blockers=False)
        if lamps_every and index % lamps_every == 0:
            vplace(folder, "%s_Lamp%02d" % (label, index), "BulkheadLamp", x + length / 2.0, y + wall_normal_y * 6.0, z - 140.0, scale=1.8,
                   yaw=0.0 if wall_normal_y > 0 else 180.0, collide=False, shadow=False, check_keep_out=False, check_blockers=False)
        x += length
        index += 1


def dress_infrastructure():
    folder = "Visual/Infrastructure"
    # perimeter walls of lanes A (south) and C (north), above the heads (no collision, no navigation effect)
    cable_run(folder, "Perim_S", -2850.0, 2850.0, -art.MAP_Y + 22.0, 470.0, 0.0, lamps_every=0, wall_normal_y=1)
    # north wall: above the lane C sign (z 370 to 530), under the wall lamps (605 to 640)
    cable_run(folder, "Perim_N", -2850.0, 2850.0, art.MAP_Y - 22.0, 570.0, 180.0, lamps_every=0, wall_normal_y=-1)


# =====================================================================================================================
# Main
# =====================================================================================================================

def main():
    world = unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    remove_previous_pass()
    found = find_actors()
    log("Lights found: %d (sun %s, sky %s, fog %s, atmosphere %s, post process %s)" % (
        len(found["lights"]), found["sun"] is not None, found["sky"] is not None, found["fog"] is not None, found["atmosphere"] is not None,
        found["ppv"] is not None))
    if os.path.exists(SNAPSHOT):
        restore_snapshot(found, json.load(open(SNAPSHOT, encoding="utf-8")))
        log("Lot 11 lighting restored from the snapshot")
    else:
        take_snapshot(found)
    if REVERT:
        log("SF_VISUAL_REVERT=1: Lot 11 lighting restored, visual pass actors removed")
    else:
        generated = {}
        for actor in eas.get_all_level_actors():
            if art.GEN_TAG in art.tags_of(actor):
                generated[actor.get_actor_label()] = actor
        art.ctx["generated"] = generated
        art.ctx["keep_out"] = art.build_keep_out(generated)
        blockers = art.build_blockers(generated)
        for actor in eas.get_all_level_actors():
            if art.ART_TAG in art.tags_of(actor):
                comp = actor.get_component_by_class(unreal.StaticMeshComponent)
                if comp is not None and str(comp.get_collision_profile_name()) != "NoCollision":
                    box = art.actor_box(actor)
                    box.name = actor.get_actor_label()
                    blockers.append(box)
        art.ctx["blockers"] = blockers
        log("Keep-out zones: %d, blockers: %d" % (len(art.ctx["keep_out"]), len(blockers)))

        tune_lights(found)
        tune_atmosphere(found)
        tune_post_process(found)
        dress_containers(generated)
        dress_crates(generated)
        dress_floors()
        dress_walls()
        dress_infrastructure()
        log("Visual pass: %s" % counts)
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        log("ERROR: could not save %s" % MAP_PATH)
        return None
    log("Saved %s" % MAP_PATH)
    return world


runner = {"tick": 0, "phase": "wait", "wait": 0, "handle": None, "busy": False, "world": None}


def finish():
    log("Done")
    if runner["handle"] is not None:
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        runner["handle"] = None
    if QUIT_EDITOR:
        unreal.SystemLibrary.quit_editor()


def step():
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
            runner["phase"], runner["wait"] = "nav", 0
    elif runner["phase"] == "nav":
        runner["wait"] += 1
        if (runner["wait"] >= 30 and not unreal.NavigationSystemV1.is_navigation_being_built(runner["world"])) or runner["wait"] > 3000:
            ok = art.check_navigation(runner["world"])
            log("NAV summary: %s" % ("all paths found" if ok else "SOME PATHS FAILED"))
            unreal.EditorLoadingAndSavingUtils.save_map(runner["world"], MAP_PATH)
            log("Saved %s with its navigation data" % MAP_PATH)
            runner["phase"] = "done"
    if runner["phase"] == "done":
        runner["phase"] = "finished"
        finish()


def on_tick(delta_time):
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


log("Report file: " + REPORT)
runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
