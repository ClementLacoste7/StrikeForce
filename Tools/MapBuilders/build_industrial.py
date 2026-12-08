# Strike Force - Industrial map builder
#
# Builds /Game/Maps/Industrial.umap from the project's existing prototyping meshes, then builds its navigation
# and checks the bot paths. Every generated actor is tagged SF_Industrial: running the script again rebuilds
# them, actors added by hand in the editor are kept.
#
# Runs in the full editor (volumes can't be spawned from a commandlet). With the editor closed:
#   UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin
#                    -ExecutePythonScript="<path>/build_industrial.py" -unattended -nosplash
# See Docs/Maps/Industrial.md. Environment variables: SF_BUILD_REPORT (report file),
# SF_SCREENSHOTS (folder, enables the review screenshots), SF_QUIT_EDITOR=1 (closes the editor at the end).
#
# Layout (X = attack axis, team 0 spawns at -X, team 1 at +X, the map is mirrored on X = 0):
#   Y < -1520         : left lane, container yard and offices (close quarters)
#   -1500 < Y < 1500  : center lane, main warehouse
#   Y > 1520          : right lane, pipe yard with catwalks (verticality, flank)

import math
import os
import traceback
import unreal

MAP_PATH = "/Game/Maps/Industrial"
MAT_DIR = "/Game/Environment/Industrial/Materials"
GEN_TAG = "SF_Industrial"
REPORT = os.environ.get("SF_BUILD_REPORT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_industrial_report.txt"))

report_lines = []
with open(REPORT, "w", encoding="utf-8") as _report:
    _report.write("")


def log(text):
    report_lines.append(str(text))
    unreal.log("[Industrial] " + str(text))
    # written line by line so the report survives an editor crash
    with open(REPORT, "a", encoding="utf-8") as report:
        report.write(str(text) + "\n")


asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

stats = {"actors": 0, "meshes": 0, "lights": 0, "shadow_lights": 0, "colliders": 0}

# =====================================================================================================================
# Materials
# =====================================================================================================================

GRID_PARENT = unreal.load_asset("/Game/LevelPrototyping/Materials/M_PrototypeGrid")
FLAT_PARENT = unreal.load_asset("/Game/LevelPrototyping/Materials/M_FlatCol")


def get_or_create_asset(name, cls, factory):
    path = MAT_DIR + "/" + name
    if eal.does_asset_exist(path):
        return eal.load_asset(path)
    return asset_tools.create_asset(name, MAT_DIR, cls, factory)


def create_master_material(name):
    """
    Returns (material, True) when the material is new and its graph has to be built.
    An existing master material is kept as is: editing a material graph in a commandlet goes through the
    asset editor subsystem, which does not exist there. Delete the asset to rebuild its graph.
    """
    path = MAT_DIR + "/" + name
    if eal.does_asset_exist(path):
        return eal.load_asset(path), False
    return asset_tools.create_asset(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew()), True


def lc(r, g, b, a=1.0):
    return unreal.LinearColor(r, g, b, a)


def make_grid_mi(name, surface, grid, subgrid, grid_size, roughness):
    log("  material " + name)
    mi = get_or_create_asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, GRID_PARENT)
    mel.set_material_instance_vector_parameter_value(mi, "SurfaceColor", surface)
    mel.set_material_instance_vector_parameter_value(mi, "GridColor", grid)
    mel.set_material_instance_vector_parameter_value(mi, "SubGridColor", subgrid)
    mel.set_material_instance_scalar_parameter_value(mi, "Grid Size", grid_size)
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", roughness)
    mel.update_material_instance(mi)
    return mi


def make_flat_mi(name, color, metallic, roughness):
    log("  material " + name)
    mi = get_or_create_asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, FLAT_PARENT)
    mel.set_material_instance_vector_parameter_value(mi, "Base Color", color)
    mel.set_material_instance_scalar_parameter_value(mi, "Metallic", metallic)
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", roughness)
    mel.update_material_instance(mi)
    return mi


def make_emissive_master():
    """Unlit emissive material for lamps, signs and team markers: Color x Intensity."""
    mat, is_new = create_master_material("M_IND_Emissive")
    if not is_new:
        return mat
    color = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -500, 0)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", lc(1.0, 0.85, 0.65))
    intensity = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -500, 250)
    intensity.set_editor_property("parameter_name", "Intensity")
    intensity.set_editor_property("default_value", 10.0)
    multiply = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, 100)
    mel.connect_material_expressions(color, "", multiply, "A")
    mel.connect_material_expressions(intensity, "", multiply, "B")
    mel.connect_material_property(multiply, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mel.recompile_material(mat)
    return mat


def make_hazard_master():
    """World aligned diagonal safety stripes: lerp(ColorA, ColorB, round(frac((x + y + z) / StripePeriod)))."""
    mat, is_new = create_master_material("M_IND_HazardStripes")
    if not is_new:
        return mat
    world_pos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1400, 0)
    masks = []
    for index, channel in enumerate(("r", "g", "b")):
        mask = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1150, -150 + index * 150)
        for flag in ("r", "g", "b", "a"):
            mask.set_editor_property(flag, flag == channel)
        mel.connect_material_expressions(world_pos, "", mask, "")
        masks.append(mask)
    add_xy = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -950, -50)
    mel.connect_material_expressions(masks[0], "", add_xy, "A")
    mel.connect_material_expressions(masks[1], "", add_xy, "B")
    add_xyz = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -800, 0)
    mel.connect_material_expressions(add_xy, "", add_xyz, "A")
    mel.connect_material_expressions(masks[2], "", add_xyz, "B")
    period = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -950, 200)
    period.set_editor_property("parameter_name", "StripePeriod")
    period.set_editor_property("default_value", 50.0)
    divide = mel.create_material_expression(mat, unreal.MaterialExpressionDivide, -650, 50)
    mel.connect_material_expressions(add_xyz, "", divide, "A")
    mel.connect_material_expressions(period, "", divide, "B")
    frac = mel.create_material_expression(mat, unreal.MaterialExpressionFrac, -500, 50)
    mel.connect_material_expressions(divide, "", frac, "")
    rnd = mel.create_material_expression(mat, unreal.MaterialExpressionRound, -380, 50)
    mel.connect_material_expressions(frac, "", rnd, "")
    color_a = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -500, -300)
    color_a.set_editor_property("parameter_name", "ColorA")
    color_a.set_editor_property("default_value", lc(0.012, 0.012, 0.012))
    color_b = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -500, -150)
    color_b.set_editor_property("parameter_name", "ColorB")
    color_b.set_editor_property("default_value", lc(0.62, 0.40, 0.02))
    lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -200, -100)
    mel.connect_material_expressions(color_a, "", lerp, "A")
    mel.connect_material_expressions(color_b, "", lerp, "B")
    mel.connect_material_expressions(rnd, "", lerp, "Alpha")
    mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_BASE_COLOR)
    roughness = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -200, 150)
    roughness.set_editor_property("parameter_name", "Roughness")
    roughness.set_editor_property("default_value", 0.6)
    mel.connect_material_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    return mat


def make_emissive_mi(parent, name, color, intensity):
    mi = get_or_create_asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    mel.set_material_instance_vector_parameter_value(mi, "Color", color)
    mel.set_material_instance_scalar_parameter_value(mi, "Intensity", intensity)
    mel.update_material_instance(mi)
    return mi


def build_materials():
    m = {}
    # concrete and ground: world aligned grid kept on purpose, it gives the scale while the map is a blockout
    m["floor"] = make_grid_mi("MI_IND_Concrete_Floor", lc(0.150, 0.148, 0.140), lc(0.095, 0.094, 0.090), lc(0.130, 0.128, 0.122), 400.0, 0.85)
    m["wall"] = make_grid_mi("MI_IND_Concrete_Wall", lc(0.210, 0.205, 0.190), lc(0.150, 0.146, 0.135), lc(0.190, 0.185, 0.172), 400.0, 0.90)
    m["asphalt"] = make_grid_mi("MI_IND_Asphalt", lc(0.060, 0.060, 0.064), lc(0.040, 0.040, 0.043), lc(0.052, 0.052, 0.056), 800.0, 0.92)
    m["concrete_dark"] = make_grid_mi("MI_IND_Concrete_Dark", lc(0.090, 0.089, 0.085), lc(0.060, 0.060, 0.058), lc(0.080, 0.079, 0.075), 200.0, 0.90)
    # painted and bare metals
    m["steel_dark"] = make_flat_mi("MI_IND_Steel_Dark", lc(0.030, 0.033, 0.037), 0.85, 0.45)
    m["steel"] = make_flat_mi("MI_IND_Steel_Worn", lc(0.110, 0.110, 0.108), 0.75, 0.55)
    m["cladding"] = make_flat_mi("MI_IND_Cladding", lc(0.075, 0.085, 0.090), 0.45, 0.60)
    m["yellow"] = make_flat_mi("MI_IND_Paint_Yellow", lc(0.600, 0.380, 0.015), 0.0, 0.55)
    m["red"] = make_flat_mi("MI_IND_Paint_Red", lc(0.360, 0.025, 0.018), 0.0, 0.50)
    m["machine"] = make_flat_mi("MI_IND_Machine", lc(0.075, 0.105, 0.090), 0.30, 0.50)
    m["cont_blue"] = make_flat_mi("MI_IND_Container_Blue", lc(0.025, 0.070, 0.160), 0.35, 0.65)
    m["cont_green"] = make_flat_mi("MI_IND_Container_Green", lc(0.050, 0.110, 0.055), 0.35, 0.65)
    m["cont_rust"] = make_flat_mi("MI_IND_Container_Rust", lc(0.200, 0.055, 0.025), 0.35, 0.70)
    m["cont_gray"] = make_flat_mi("MI_IND_Container_Gray", lc(0.160, 0.160, 0.155), 0.35, 0.65)
    m["wood"] = make_flat_mi("MI_IND_Wood_Pallet", lc(0.240, 0.150, 0.075), 0.0, 0.85)
    m["cardboard"] = make_flat_mi("MI_IND_Cargo_Wrapped", lc(0.300, 0.230, 0.140), 0.0, 0.75)
    m["rubber"] = make_flat_mi("MI_IND_Rubber", lc(0.018, 0.018, 0.018), 0.0, 0.90)
    m["office"] = make_flat_mi("MI_IND_Office_Wall", lc(0.330, 0.320, 0.290), 0.0, 0.80)
    m["blue_paint"] = make_flat_mi("MI_IND_Paint_Blue", lc(0.020, 0.090, 0.260), 0.0, 0.55)
    # procedural materials
    hazard = make_hazard_master()
    m["hazard"] = hazard
    m["hazard_red"] = get_or_create_asset("MI_IND_Hazard_RedWhite", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(m["hazard_red"], hazard)
    mel.set_material_instance_vector_parameter_value(m["hazard_red"], "ColorA", lc(0.40, 0.02, 0.015))
    mel.set_material_instance_vector_parameter_value(m["hazard_red"], "ColorB", lc(0.55, 0.55, 0.52))
    mel.update_material_instance(m["hazard_red"])
    emissive = make_emissive_master()
    m["lamp_warm"] = make_emissive_mi(emissive, "MI_IND_Lamp_Warm", lc(1.0, 0.78, 0.52), 25.0)
    m["lamp_cool"] = make_emissive_mi(emissive, "MI_IND_Lamp_Cool", lc(0.78, 0.88, 1.0), 25.0)
    m["lamp_sodium"] = make_emissive_mi(emissive, "MI_IND_Lamp_Sodium", lc(1.0, 0.55, 0.20), 25.0)
    m["sign_green"] = make_emissive_mi(emissive, "MI_IND_Sign_Exit", lc(0.10, 1.0, 0.25), 8.0)
    m["team0"] = make_emissive_mi(emissive, "MI_IND_Team0_Marker", lc(0.10, 0.40, 1.0), 6.0)
    m["team1"] = make_emissive_mi(emissive, "MI_IND_Team1_Marker", lc(1.0, 0.18, 0.06), 6.0)
    m["warning_red"] = make_emissive_mi(emissive, "MI_IND_Warning_Red", lc(1.0, 0.08, 0.03), 12.0)
    eal.save_directory(MAT_DIR, only_if_is_dirty=False, recursive=True)
    return m


# =====================================================================================================================
# Placement helpers
# =====================================================================================================================

CUBE = unreal.load_asset("/Game/LevelPrototyping/Meshes/SM_Cube")           # 100 cm, pivot on the min corner
CYLINDER = unreal.load_asset("/Game/LevelPrototyping/Meshes/SM_Cylinder")   # radius 50, height 100, pivot at the base center
CENTER_CUBE = unreal.load_asset("/Engine/BasicShapes/Cube")                  # 100 cm, centered pivot, for slanted beams

M = {}
current_folder = ["Industrial"]


def folder(name):
    current_folder[0] = "Industrial/" + name


def finish_actor(actor, label):
    actor.set_actor_label(label)
    actor.set_folder_path(current_folder[0])
    actor.set_editor_property("tags", [unreal.Name(GEN_TAG)])
    stats["actors"] += 1
    return actor


def place_mesh(label, mesh, location, rotation, scale, material, collide=True, nav=True, shadow=True, visible=True):
    actor = eas.spawn_actor_from_object(mesh, location, rotation)
    actor.set_actor_scale3d(scale)
    smc = actor.static_mesh_component
    if material is not None:
        smc.set_material(0, material)
    if not collide:
        smc.set_collision_profile_name("NoCollision")
        smc.set_editor_property("can_ever_affect_navigation", False)
    elif not nav:
        smc.set_editor_property("can_ever_affect_navigation", False)
    if not shadow:
        smc.set_cast_shadow(False)
    if not visible:
        smc.set_visibility(False)
        smc.set_cast_shadow(False)
        actor.set_actor_hidden_in_game(True)
        stats["colliders"] += 1
    else:
        stats["meshes"] += 1
    return finish_actor(actor, label)


def box(label, x0, x1, y0, y1, z0, z1, mat, **kw):
    """Axis aligned box from its min / max coordinates, in cm."""
    xa, xb = min(x0, x1), max(x0, x1)
    ya, yb = min(y0, y1), max(y0, y1)
    za, zb = min(z0, z1), max(z0, z1)
    if xb - xa < 0.1 or yb - ya < 0.1 or zb - za < 0.1:
        return None
    return place_mesh(label, CUBE, unreal.Vector(xa, ya, za), unreal.Rotator(roll=0, pitch=0, yaw=0),
                      unreal.Vector((xb - xa) / 100.0, (yb - ya) / 100.0, (zb - za) / 100.0), mat, **kw)


def box_yaw(label, cx, cy, z0, sx, sy, sz, yaw, mat, **kw):
    """Box of size (sx, sy, sz) centered on (cx, cy), rotated around Z. The cube pivot is on its min corner."""
    rad = math.radians(yaw)
    hx, hy = -sx / 2.0, -sy / 2.0
    ox = hx * math.cos(rad) - hy * math.sin(rad)
    oy = hx * math.sin(rad) + hy * math.cos(rad)
    return place_mesh(label, CUBE, unreal.Vector(cx + ox, cy + oy, z0), unreal.Rotator(roll=0, pitch=0, yaw=yaw),
                      unreal.Vector(sx / 100.0, sy / 100.0, sz / 100.0), mat, **kw)


def collider(label, x0, x1, y0, y1, z0, z1):
    """Invisible blocking box: simple collision for round props, also seen by the navigation."""
    return box(label, x0, x1, y0, y1, z0, z1, None, visible=False)


def cylinder(label, cx, cy, z0, diameter, height, mat, **kw):
    """Vertical cylinder. Visual only by default: pair it with a collider when it has to block."""
    kw.setdefault("collide", False)
    return place_mesh(label, CYLINDER, unreal.Vector(cx, cy, z0), unreal.Rotator(roll=0, pitch=0, yaw=0),
                      unreal.Vector(diameter / 100.0, diameter / 100.0, height / 100.0), mat, **kw)


def pipe_x(label, x0, x1, y, z, diameter, mat, **kw):
    """Horizontal cylinder along X, its axis at (y, z). Pitch -90 turns the cylinder local Z into +X."""
    kw.setdefault("collide", False)
    xa, xb = min(x0, x1), max(x0, x1)
    return place_mesh(label, CYLINDER, unreal.Vector(xa, y, z), unreal.Rotator(roll=0, pitch=-90, yaw=0),
                      unreal.Vector(diameter / 100.0, diameter / 100.0, (xb - xa) / 100.0), mat, **kw)


def pipe_y(label, y0, y1, x, z, diameter, mat, **kw):
    """Horizontal cylinder along Y, its axis at (x, z). Pitch -90 then yaw 90 turns the local Z into +Y."""
    kw.setdefault("collide", False)
    ya, yb = min(y0, y1), max(y0, y1)
    return place_mesh(label, CYLINDER, unreal.Vector(x, ya, z), unreal.Rotator(roll=0, pitch=-90, yaw=90),
                      unreal.Vector(diameter / 100.0, diameter / 100.0, (yb - ya) / 100.0), mat, **kw)


def beam(label, p0, p1, width, height, mat, **kw):
    """Slanted beam between two points (handrails, braces). Visual only by default."""
    kw.setdefault("collide", False)
    start = unreal.Vector(*p0)
    end = unreal.Vector(*p1)
    center = unreal.Vector((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0, (p0[2] + p1[2]) / 2.0)
    length = math.sqrt(sum((p1[i] - p0[i]) ** 2 for i in range(3)))
    rotation = unreal.MathLibrary.find_look_at_rotation(start, end)
    return place_mesh(label, CENTER_CUBE, center, rotation, unreal.Vector(length / 100.0, width / 100.0, height / 100.0), mat, **kw)


def mx(x0, x1, sign):
    """Mirrors an X range on X = 0 for the east half (sign = 1 keeps it, sign = -1 mirrors it)."""
    return (x0 * sign, x1 * sign) if sign > 0 else (-x1, -x0)


def wall(label, axis, line, thickness, a0, a1, z0, z1, mat, openings=(), **kw):
    """
    Wall along an axis ('x' or 'y') centered on 'line', from a0 to a1 along that axis, from z0 to z1.
    openings: (b0, b1, oz0, oz1) rectangles cut in the wall, in the same axis coordinates.
    """
    pieces = []
    t0, t1 = line - thickness / 2.0, line + thickness / 2.0

    def add(b0, b1, c0, c1):
        if b1 - b0 > 0.1 and c1 - c0 > 0.1:
            pieces.append((b0, b1, c0, c1))

    cursor = a0
    for (b0, b1, oz0, oz1) in sorted(openings):
        b0, b1 = max(b0, a0), min(b1, a1)
        if b1 <= b0:
            continue
        add(cursor, b0, z0, z1)
        add(b0, b1, z0, min(oz0, z1))
        add(b0, b1, max(oz1, z0), z1)
        cursor = b1
    add(cursor, a1, z0, z1)
    for index, (b0, b1, c0, c1) in enumerate(pieces):
        name = "%s_%02d" % (label, index)
        if axis == "x":
            box(name, b0, b1, t0, t1, c0, c1, mat, **kw)
        else:
            box(name, t0, t1, b0, b1, c0, c1, mat, **kw)


def stairs(label, axis, start, direction, w0, w1, z0, height, mat, run=30.0, rise_max=20.0):
    """
    Solid steps climbing 'height' from z0. They start at 'start' along 'axis' and climb toward 'direction' (+1 / -1).
    w0 / w1 is the stair width range on the other axis. Rise <= 20 cm and run 30 cm: walkable by players and bots.
    """
    count = int(math.ceil(height / rise_max))
    rise = height / count
    for index in range(count):
        a0 = start + direction * index * run
        a1 = start + direction * (index + 1) * run
        top = z0 + rise * (index + 1)
        if axis == "x":
            box("%s_Step%02d" % (label, index), a0, a1, w0, w1, z0, top, mat)
        else:
            box("%s_Step%02d" % (label, index), w0, w1, a0, a1, z0, top, mat)
    return start + direction * count * run


def railing(label, axis, line, a0, a1, z0, mat_rail, mat_post, post_step=150.0):
    """Safety railing: kick plate, mid rail and top rail block the players, posts are visual."""
    def rail_box(name, b0, b1, c0, c1, half, **kw):
        if axis == "x":
            box(name, b0, b1, line - half, line + half, c0, c1, mat_rail, **kw)
        else:
            box(name, line - half, line + half, b0, b1, c0, c1, mat_rail, **kw)

    rail_box(label + "_Kick", a0, a1, z0, z0 + 15, 1.5, shadow=False)
    rail_box(label + "_Mid", a0, a1, z0 + 52, z0 + 57, 2.5, shadow=False)
    rail_box(label + "_Top", a0, a1, z0 + 105, z0 + 110, 3.0)
    count = max(1, int(round((a1 - a0) / post_step)))
    for index in range(count + 1):
        pos = a0 + (a1 - a0) * index / count
        if axis == "x":
            box("%s_Post%02d" % (label, index), pos - 3, pos + 3, line - 3, line + 3, z0, z0 + 105, mat_post, collide=False)
        else:
            box("%s_Post%02d" % (label, index), line - 3, line + 3, pos - 3, pos + 3, z0, z0 + 105, mat_post, collide=False)


def light(kind, label, location, rotation, intensity, color, radius, shadows, cone=(30.0, 60.0), source_radius=10.0):
    """Movable light. Intensities are in candelas, for the project's fixed exposure."""
    cls = {"spot": unreal.SpotLight, "point": unreal.PointLight}[kind]
    actor = eas.spawn_actor_from_class(cls, location, rotation)
    comp = actor.get_component_by_class(unreal.LocalLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    comp.set_intensity(intensity)
    comp.set_light_color(color)
    comp.set_attenuation_radius(radius)
    comp.set_cast_shadows(shadows)
    comp.set_editor_property("source_radius", source_radius)
    # shadowless lights would leak through the volumetric fog
    comp.set_volumetric_scattering_intensity(1.0 if shadows else 0.0)
    if kind == "spot":
        comp.set_inner_cone_angle(cone[0])
        comp.set_outer_cone_angle(cone[1])
    stats["lights"] += 1
    if shadows:
        stats["shadow_lights"] += 1
    return finish_actor(actor, label)


DOWN = unreal.Rotator(roll=0, pitch=-90, yaw=0)


def hanging_lamp(label, x, y, mount_z, lamp_z, shadows, intensity=90.0, radius=1500.0, color=lc(1.0, 0.86, 0.70), mat_key="lamp_warm"):
    box(label + "_Cable", x - 1, x + 1, y - 1, y + 1, lamp_z + 25, mount_z, M["steel_dark"], collide=False, shadow=False)
    cylinder(label + "_Shade", x, y, lamp_z, 70, 25, M["steel_dark"], shadow=False)
    cylinder(label + "_Bulb", x, y, lamp_z - 2, 50, 3, M[mat_key], shadow=False)
    light("spot", label + "_Light", unreal.Vector(x, y, lamp_z - 10), DOWN, intensity, color, radius, shadows, cone=(25.0, 65.0))


def text_sign(label, text, location, yaw, size, color):
    actor = eas.spawn_actor_from_class(unreal.TextRenderActor, location, unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    comp = actor.get_component_by_class(unreal.TextRenderComponent)
    try:
        comp.set_text(text)
        comp.set_world_size(size)
        comp.set_text_render_color(color)
        comp.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
        comp.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
    except Exception as error:
        log("WARNING text sign %s: %s" % (label, error))
    return finish_actor(actor, label)


# =====================================================================================================================
# Props
# =====================================================================================================================

CONTAINER_W = 244.0
CONTAINER_H = 259.0


def container(label, x0, y0, length, along_x, z0, mat):
    """Shipping container: blocking body, darker end frames and side ribs (visual)."""
    if along_x:
        x1, y1 = x0 + length, y0 + CONTAINER_W
    else:
        x1, y1 = x0 + CONTAINER_W, y0 + length
    z1 = z0 + CONTAINER_H
    box(label + "_Body", x0, x1, y0, y1, z0, z1, mat)
    frame = M["steel_dark"]
    if along_x:
        box(label + "_EndA", x0 - 2, x0 + 10, y0 - 2, y1 + 2, z0, z1 + 2, frame, collide=False)
        box(label + "_EndB", x1 - 10, x1 + 2, y0 - 2, y1 + 2, z0, z1 + 2, frame, collide=False)
        for index in range(1, 4):
            rib = x0 + length * index / 4.0
            box("%s_RibS%d" % (label, index), rib - 6, rib + 6, y0 - 3, y0, z0 + 10, z1 - 10, mat, collide=False, shadow=False)
            box("%s_RibN%d" % (label, index), rib - 6, rib + 6, y1, y1 + 3, z0 + 10, z1 - 10, mat, collide=False, shadow=False)
    else:
        box(label + "_EndA", x0 - 2, x1 + 2, y0 - 2, y0 + 10, z0, z1 + 2, frame, collide=False)
        box(label + "_EndB", x0 - 2, x1 + 2, y1 - 10, y1 + 2, z0, z1 + 2, frame, collide=False)
        for index in range(1, 4):
            rib = y0 + length * index / 4.0
            box("%s_RibW%d" % (label, index), x0 - 3, x0, rib - 6, rib + 6, z0 + 10, z1 - 10, mat, collide=False, shadow=False)
            box("%s_RibE%d" % (label, index), x1, x1 + 3, rib - 6, rib + 6, z0 + 10, z1 - 10, mat, collide=False, shadow=False)
    return z1


def pallet_stack(label, x0, x1, y0, y1, height, cargo="cardboard"):
    """Wooden pallet with wrapped cargo: low cover. The cargo block carries the collision."""
    box(label + "_Pallet", x0, x1, y0, y1, 0, 14, M["wood"])
    box(label + "_Cargo", x0 + 5, x1 - 5, y0 + 5, y1 - 5, 14, height, M[cargo])


def crate(label, cx, cy, size, height, yaw=0.0):
    box_yaw(label, cx, cy, 0, size, size, height, yaw, M["wood"])


def barrel_group(label, cx, cy, mat, count=3):
    offsets = [(0, 0), (65, 15), (25, 62), (-45, 50)][:count]
    for index, (ox, oy) in enumerate(offsets):
        cylinder("%s_%d" % (label, index), cx + ox, cy + oy, 0, 58, 88, mat)
    xs = [cx + o[0] for o in offsets]
    ys = [cy + o[1] for o in offsets]
    collider(label + "_Col", min(xs) - 29, max(xs) + 29, min(ys) - 29, max(ys) + 29, 0, 88)


def jersey_barrier(label, x0, x1, y0, y1, height=85.0):
    box(label, x0, x1, y0, y1, 0, height, M["concrete_dark"])
    if abs(x1 - x0) > abs(y1 - y0):
        box(label + "_Stripe", x0, x1, y0 - 1, y1 + 1, height - 18, height - 8, M["hazard_red"], collide=False, shadow=False)
    else:
        box(label + "_Stripe", x0 - 1, x1 + 1, y0, y1, height - 18, height - 8, M["hazard_red"], collide=False, shadow=False)


def floor_line(label, x0, x1, y0, y1, mat_key="yellow"):
    """Painted floor marking, 1 cm high, no collision."""
    box(label, x0, x1, y0, y1, 2, 3, M[mat_key], collide=False, shadow=False)


# =====================================================================================================================
# Map sections
# =====================================================================================================================

# Main dimensions
MAP_X = 4600.0           # inner perimeter wall on X
MAP_Y = 3200.0           # inner perimeter wall on Y
WH_X = 2600.0            # warehouse half length
WH_Y = 1500.0            # warehouse half width (wall axis)
WH_WALL = 40.0
WH_ROOF = 1100.0
SPAWN_WALL_X = 3200.0    # spawn wall axis
CATWALK_Z = 400.0


def build_ground_and_perimeter():
    folder("01_Ground")
    box("Ground_Asphalt", -MAP_X - 100, MAP_X + 100, -MAP_Y - 100, MAP_Y + 100, -50, 0, M["asphalt"])
    # surroundings, out of reach: the map must not float in the sky
    box("Ground_Surroundings", -30000, 30000, -30000, 30000, -80, -3, M["concrete_dark"], collide=False, shadow=False)
    box("Warehouse_Floor", -WH_X + 20, WH_X - 20, -WH_Y + 20, WH_Y - 20, 0, 2, M["floor"])
    folder("02_Perimeter")
    box("Perimeter_S", -MAP_X - 100, MAP_X + 100, -MAP_Y - 100, -MAP_Y, 0, 700, M["wall"])
    box("Perimeter_N", -MAP_X - 100, MAP_X + 100, MAP_Y, MAP_Y + 100, 0, 700, M["wall"])
    box("Perimeter_W", -MAP_X - 100, -MAP_X, -MAP_Y, MAP_Y, 0, 700, M["wall"])
    box("Perimeter_E", MAP_X, MAP_X + 100, -MAP_Y, MAP_Y, 0, 700, M["wall"])
    # dark caps and pilasters give the walls some rhythm
    box("PerimeterCap_S", -MAP_X - 100, MAP_X + 100, -MAP_Y - 110, -MAP_Y + 10, 700, 720, M["steel_dark"], collide=False)
    box("PerimeterCap_N", -MAP_X - 100, MAP_X + 100, MAP_Y - 10, MAP_Y + 110, 700, 720, M["steel_dark"], collide=False)
    box("PerimeterCap_W", -MAP_X - 110, -MAP_X + 10, -MAP_Y, MAP_Y, 700, 720, M["steel_dark"], collide=False)
    box("PerimeterCap_E", MAP_X - 10, MAP_X + 110, -MAP_Y, MAP_Y, 700, 720, M["steel_dark"], collide=False)
    for index, x in enumerate(range(-4200, 4201, 1200)):
        box("Pilaster_S%02d" % index, x - 40, x + 40, -MAP_Y, -MAP_Y + 25, 0, 700, M["concrete_dark"], nav=True)
        box("Pilaster_N%02d" % index, x - 40, x + 40, MAP_Y - 25, MAP_Y, 0, 700, M["concrete_dark"], nav=True)
    # distant industrial silhouettes, out of reach
    folder("09_Skyline")
    for index, (x, y, d, h) in enumerate([(-6200, 4600, 900, 2600), (-5200, 4900, 900, 2300), (5600, -4800, 1100, 2000),
                                          (6400, 3600, 500, 4200), (-6600, -4200, 1400, 1500)]):
        cylinder("Silo_%d" % index, x, y, -50, d, h, M["cont_gray"] if index != 3 else M["concrete_dark"], collide=False)
    box("Skyline_Block_A", 5200, 7600, 4200, 6400, -50, 1600, M["wall"], collide=False)
    box("Skyline_Block_B", -7800, -5400, -6600, -4300, -50, 1200, M["wall"], collide=False)
    box("Skyline_Block_C", -1500, 1800, 4400, 6000, -50, 1000, M["cladding"], collide=False)
    box("Skyline_Block_D", -2200, 1200, -6200, -4300, -50, 1400, M["cladding"], collide=False)


def build_warehouse():
    folder("03_Warehouse/Shell")
    t = WH_WALL
    door_s = [(-2150, -1850, 0, 300), (1850, 2150, 0, 300), (-200, 200, 0, 320)]
    door_n = [(-1650, -1350, 0, 300), (1350, 1650, 0, 300), (-110, 110, CATWALK_Z, CATWALK_Z + 230)]
    windows = [(xc - 200, xc + 200, 760, 940) for xc in (-2250, -1350, -450, 450, 1350, 2250)]
    door_w = [(-400, 400, 0, 550), (-1350, -1150, 0, 250)]
    door_e = [(-400, 400, 0, 550), (-1350, -1150, 0, 250)]
    for band, (z0, z1, mat) in enumerate([(0, 300, M["wall"]), (300, WH_ROOF, M["cladding"])]):
        wall("WH_WallS_B%d" % band, "x", -WH_Y, t, -WH_X - t / 2, WH_X + t / 2, z0, z1, mat, door_s + windows)
        wall("WH_WallN_B%d" % band, "x", WH_Y, t, -WH_X - t / 2, WH_X + t / 2, z0, z1, mat, door_n + windows)
        wall("WH_WallW_B%d" % band, "y", -WH_X, t, -WH_Y + t / 2, WH_Y - t / 2, z0, z1, mat, door_w)
        wall("WH_WallE_B%d" % band, "y", WH_X, t, -WH_Y + t / 2, WH_Y - t / 2, z0, z1, mat, door_e)
    # door and window trims (visual), threshold of the upper door
    for (x0, x1, z0, z1) in door_s:
        for side, y in (("S", -WH_Y), ):
            box("WH_DoorTrimS_%d_L" % x0, x0 - 12, x0, y - 30, y + 30, 0, z1, M["hazard"], collide=False)
            box("WH_DoorTrimS_%d_R" % x0, x1, x1 + 12, y - 30, y + 30, 0, z1, M["hazard"], collide=False)
            box("WH_DoorTrimS_%d_T" % x0, x0 - 12, x1 + 12, y - 30, y + 30, z1, z1 + 15, M["steel_dark"], collide=False)
    for (x0, x1, z0, z1) in door_n[:2]:
        box("WH_DoorTrimN_%d_L" % x0, x0 - 12, x0, WH_Y - 30, WH_Y + 30, 0, z1, M["hazard"], collide=False)
        box("WH_DoorTrimN_%d_R" % x0, x1, x1 + 12, WH_Y - 30, WH_Y + 30, 0, z1, M["hazard"], collide=False)
        box("WH_DoorTrimN_%d_T" % x0, x0 - 12, x1 + 12, WH_Y - 30, WH_Y + 30, z1, z1 + 15, M["steel_dark"], collide=False)
    box("WH_UpperDoor_Threshold", -110, 110, WH_Y - 25, WH_Y + 25, CATWALK_Z - 20, CATWALK_Z, M["steel"])
    for sign in (-1, 1):
        x = sign * WH_X
        box("WH_LoadingDoorTrim_%d_L" % sign, x - 30, x + 30, -412, -400, 0, 550, M["hazard"], collide=False)
        box("WH_LoadingDoorTrim_%d_R" % sign, x - 30, x + 30, 400, 412, 0, 550, M["hazard"], collide=False)
        # roller shutter rolled up above the opening
        pipe_y("WH_LoadingShutter_%d" % sign, -420, 420, x + sign * 45, 600, 70, M["steel"])
        box("WH_LoadingShutterHood_%d" % sign, x + sign * 20, x + sign * 85, -430, 430, 560, 650, M["steel_dark"], collide=False)
        # half closed shutter on the center south door
    box("WH_SouthShutter", -205, 205, -WH_Y - 25, -WH_Y - 15, 230, 320, M["steel"], collide=False)
    pipe_x("WH_SouthShutterRoll", -210, 210, -WH_Y - 45, 345, 55, M["steel"])

    # roof with three skylight strips crossed by mullions
    folder("03_Warehouse/Roof")
    roof_ranges = [(-WH_X - 20, -1650), (-1350, -150), (150, 1350), (1650, WH_X + 20)]
    for index, (x0, x1) in enumerate(roof_ranges):
        box("WH_Roof_%d" % index, x0, x1, -WH_Y - 20, WH_Y + 20, WH_ROOF, WH_ROOF + 30, M["steel_dark"], nav=False)
    for (x0, x1) in ((-1650, -1350), (-150, 150), (1350, 1650)):
        box("WH_SkylightFrame_%d_S" % x0, x0, x1, -WH_Y - 20, -WH_Y + 20, WH_ROOF, WH_ROOF + 30, M["steel_dark"], collide=False)
        box("WH_SkylightFrame_%d_N" % x0, x0, x1, WH_Y - 20, WH_Y + 20, WH_ROOF, WH_ROOF + 30, M["steel_dark"], collide=False)
        for y in range(-1200, 1201, 300):
            box("WH_Mullion_%d_%d" % (x0, y), x0, x1, y - 10, y + 10, WH_ROOF, WH_ROOF + 30, M["steel_dark"], collide=False)

    # structure: wall columns, roof trusses, crane rails
    folder("03_Warehouse/Structure")
    truss_x = list(range(-2400, 2401, 600))
    for x in truss_x:
        if x != 0:
            for sign in (-1, 1):
                y = sign * (WH_Y - 40)
                box("WH_Column_%d_%d" % (x, sign), x - 20, x + 20, y - 20, y + 20, 0, WH_ROOF, M["steel_dark"])
                box("WH_ColumnBase_%d_%d" % (x, sign), x - 28, x + 28, y - 28, y + 28, 0, 40, M["hazard"], collide=False)
        box("WH_Truss_%d_Bottom" % x, x - 15, x + 15, -WH_Y + 20, WH_Y - 20, 950, 975, M["steel_dark"], collide=False)
        box("WH_Truss_%d_Top" % x, x - 15, x + 15, -WH_Y + 20, WH_Y - 20, 1075, 1100, M["steel_dark"], collide=False)
        for y in (-1200, -600, 0, 600, 1200):
            box("WH_Truss_%d_Post%d" % (x, y), x - 8, x + 8, y - 8, y + 8, 975, 1075, M["steel_dark"], collide=False, shadow=False)
        for (ya, yb) in ((-1450, -1200), (-600, -1200), (-600, 0), (600, 0), (600, 1200), (1450, 1200)):
            beam("WH_Truss_%d_Brace%d_%d" % (x, ya, yb), (x, ya, 975), (x, yb, 1075), 10, 10, M["steel_dark"], shadow=False)
    for sign in (-1, 1):
        y = sign * 1380
        box("WH_CraneRail_%d" % sign, -WH_X + 20, WH_X - 20, y - 20, y + 20, 790, 830, M["yellow"], collide=False)
    # gantry crane parked west of the center, with its hook above the machine area
    box("WH_Crane_Bridge", -960, -840, -1380, 1380, 830, 930, M["yellow"], collide=False)
    box("WH_Crane_Trolley", -1010, -790, 100, 300, 760, 830, M["steel_dark"], collide=False)
    box("WH_Crane_Cable", -903, -897, 197, 203, 420, 760, M["steel_dark"], collide=False, shadow=False)
    box("WH_Crane_Hook", -925, -875, 175, 225, 360, 420, M["yellow"], collide=False)
    text_sign("WH_Crane_Sign", "10 T", unreal.Vector(-835, 0, 880), 0, 60, unreal.Color(r=10, g=10, b=10, a=255))


def build_warehouse_interior():
    folder("03_Warehouse/Machine")
    # center piece: hydraulic press splitting the warehouse in two routes
    box("Machine_Plinth", -450, 450, -150, 350, 0, 40, M["concrete_dark"])
    box("Machine_Body", -300, 300, -80, 280, 40, 420, M["machine"])
    box("Machine_Head", -220, 220, -40, 240, 420, 560, M["machine"])
    box("Machine_Panel_W", -450, -320, -130, 20, 40, 220, M["red"])
    box("Machine_Panel_E", 320, 450, -130, 20, 40, 220, M["red"])
    box("Machine_Warning_W", -455, -450, -110, 0, 170, 200, M["warning_red"], collide=False, shadow=False)
    box("Machine_Warning_E", 450, 455, -110, 0, 170, 200, M["warning_red"], collide=False, shadow=False)
    for sign in (-1, 1):
        cylinder("Machine_Ram_%d" % sign, sign * 150, 120, 560, 55, 140, M["steel"])
        box("Machine_Guard_%d" % sign, sign * 300 - 5, sign * 300 + 5, -100, 300, 40, 300, M["hazard"], collide=False, shadow=False)
    cylinder("Machine_Duct", 0, 100, 560, 45, 540, M["steel_dark"])
    for (x0, x1, y0, y1) in ((-520, 520, -230, -215), (-520, 520, 415, 430), (-520, -505, -230, 430), (505, 520, -230, 430)):
        box("Machine_FloorHazard_%d_%d" % (x0, y0), x0, x1, y0, y1, 2, 3, M["hazard"], collide=False, shadow=False)

    # mezzanine above the center north wall: overlooks the floor, reached from both stairs and the catwalk door
    folder("03_Warehouse/Mezzanine")
    mz_y0, mz_y1 = 1180.0, WH_Y - WH_WALL / 2
    box("Mezz_Floor", -500, 500, mz_y0, mz_y1, CATWALK_Z - 20, CATWALK_Z, M["steel"])
    box("Mezz_Beam", -500, 500, mz_y0, mz_y0 + 25, CATWALK_Z - 50, CATWALK_Z - 20, M["steel_dark"], collide=False)
    for x in (-480, 0, 480):
        box("Mezz_Post_%d" % x, x - 12, x + 12, mz_y0, mz_y0 + 24, 0, CATWALK_Z - 20, M["steel_dark"])
    # chest high steel parapet: cover, but the head stays exposed to the floor
    box("Mezz_Parapet", -500, 500, mz_y0, mz_y0 + 8, CATWALK_Z, CATWALK_Z + 95, M["yellow"])
    box("Mezz_ParapetRail", -500, 500, mz_y0 - 2, mz_y0 + 10, CATWALK_Z + 95, CATWALK_Z + 105, M["steel_dark"])
    light("point", "Mezz_Light", unreal.Vector(0, 1380, CATWALK_Z + 260), unreal.Rotator(), 18.0, lc(0.80, 0.90, 1.0), 700, False)
    box("Mezz_LightPanel", -60, 60, 1440, 1475, CATWALK_Z + 250, CATWALK_Z + 270, M["lamp_cool"], collide=False, shadow=False)
    for sign in (-1, 1):
        # stairs from the floor, along the north wall, climbing toward the mezzanine
        x_start = sign * 1100.0
        stairs("Mezz_Stairs_%d" % sign, "x", x_start, -sign, mz_y0, 1420, 0, CATWALK_Z, M["steel"])
        beam("Mezz_StairRail_%d" % sign, (x_start, mz_y0 + 3, 100), (sign * 500, mz_y0 + 3, CATWALK_Z + 100), 6, 6, M["yellow"])
        beam("Mezz_StairStringer_%d" % sign, (x_start, mz_y0 - 3, 0), (sign * 500, mz_y0 - 3, CATWALK_Z), 6, 30, M["hazard"])
        # lockers and a workbench under the mezzanine
        box("Mezz_Lockers_%d" % sign, sign * 200 - 70, sign * 200 + 70, 1400, 1470, 0, 200, M["blue_paint"])
        box("Mezz_Bench_%d" % sign, sign * 400 - 70, sign * 400 + 70, 1250, 1330, 0, 95, M["steel"])

    for sign in (-1, 1):
        folder("03_Warehouse/Props_%s" % ("West" if sign < 0 else "East"))
        s = "W" if sign < 0 else "E"
        # receiving area near the loading door: forklift and pallets
        fx0, fx1 = mx(-2100, -1880, sign)
        box("Forklift_%s_Body" % s, fx0, fx1, 190, 310, 0, 140, M["yellow"])
        gx0, gx1 = mx(-2070, -1910, sign)
        box("Forklift_%s_Guard" % s, gx0, gx1, 190, 310, 205, 215, M["steel_dark"], collide=False)
        for gx in (gx0, gx1 - 8):
            for gy in (190, 302):
                box("Forklift_%s_GuardPost_%d_%d" % (s, gx, gy), gx, gx + 8, gy, gy + 8, 140, 205, M["steel_dark"], collide=False, shadow=False)
        mx0, mx1 = mx(-1880, -1860, sign)
        box("Forklift_%s_Mast" % s, mx0, mx1, 200, 300, 0, 240, M["steel_dark"])
        kx0, kx1 = mx(-1860, -1760, sign)
        box("Forklift_%s_ForkA" % s, kx0, kx1, 210, 228, 4, 12, M["steel_dark"], collide=False)
        box("Forklift_%s_ForkB" % s, kx0, kx1, 272, 290, 4, 12, M["steel_dark"], collide=False)
        px0, px1 = mx(-2250, -2010, sign)
        pallet_stack("Pallets_%s_A" % s, px0, px1, -900, -780, 115)
        px0, px1 = mx(-2250, -2130, sign)
        pallet_stack("Pallets_%s_B" % s, px0, px1, 700, 940, 150)
        px0, px1 = mx(-2400, -2280, sign)
        pallet_stack("Pallets_%s_C" % s, px0, px1, -1400, -1180, 180)
        # containers: the main mid range cover of the warehouse
        cx0, _ = mx(-1750, -1150, sign)
        container("Cont_%s_A" % s, cx0, -772, 600, True, 0, M["cont_blue"] if sign < 0 else M["cont_rust"])
        cx0, _ = mx(-1500, -900, sign)
        container("Cont_%s_B" % s, cx0, 600, 600, True, 0, M["cont_rust"] if sign < 0 else M["cont_green"])
        # pallet rack: tall shelving cutting the long sight lines, you can shoot through the shelves
        rx0, rx1 = mx(-850, -700, sign)
        for y in (-1400, -1025, -650):
            for x in (rx0, rx1 - 8):
                box("Rack_%s_Upright_%d_%d" % (s, x, y), x, x + 8, y - 4, y + 4, 0, 460, M["blue_paint"])
        for z in (100, 250, 400):
            box("Rack_%s_BeamW_%d" % (s, z), rx0, rx0 + 8, -1400, -650, z - 12, z, M["yellow"], collide=False)
            box("Rack_%s_BeamE_%d" % (s, z), rx1 - 8, rx1, -1400, -650, z - 12, z, M["yellow"], collide=False)
            box("Rack_%s_Shelf_%d" % (s, z), rx0, rx1, -1400, -650, z - 4, z, M["steel"])
        for index, (y0, y1, z0, h) in enumerate([(-1390, -1270, 0, 85), (-1010, -890, 0, 80), (-780, -660, 0, 85),
                                                 (-1390, -1150, 100, 120), (-900, -660, 100, 90), (-1250, -1030, 250, 120),
                                                 (-1000, -780, 250, 100), (-1390, -1150, 400, 60)]):
            box("Rack_%s_Load%d_Pallet" % (s, index), rx0 + 10, rx1 - 10, y0, y1, z0, z0 + 14, M["wood"], nav=(z0 == 0))
            box("Rack_%s_Load%d_Cargo" % (s, index), rx0 + 15, rx1 - 15, y0 + 5, y1 - 5, z0 + 14, z0 + h, M["cardboard"], nav=(z0 == 0))
        # low covers to cross the open floor
        bx0, bx1 = mx(-1350, -1290, sign)
        jersey_barrier("Barrier_%s_A" % s, bx0, bx1, -420, -170)
        crate("Crate_%s_A" % s, sign * 1075, -25, 140, 120, yaw=sign * 8)
        crate("Crate_%s_B" % s, sign * 930, 450, 130, 130)
        crate("Crate_%s_C" % s, sign * 540, 760, 120, 110, yaw=sign * -12)
        crate("Crate_%s_D" % s, sign * 2240, -140, 110, 100)
        barrel_group("Barrels_%s" % s, sign * 2380, 1250, M["red"], 3)
        # forklift lanes painted on the floor
        lx0, lx1 = mx(-2560, -1950, sign)
        floor_line("FloorLine_%s_N" % s, lx0, lx1, 440, 450)
        floor_line("FloorLine_%s_S" % s, lx0, lx1, -450, -440)

    # hanging lamps on the trusses. Every other lamp casts shadows to keep the cost down
    folder("03_Warehouse/Lights")
    lamps = [(x, y) for x in (-1800, -1200, -600, 600, 1200, 1800) for y in (-700, 700)]
    lamps += [(-2400, 0), (2400, 0), (0, -700), (0, 700)]
    for index, (x, y) in enumerate(lamps):
        shadows = x in (-1800, -600, 600, 1800)
        hanging_lamp("WH_Lamp_%02d" % index, x, y, 950, 860, shadows)


def build_left_lane():
    """Close quarters: container yard and a two-room office. Three parallel routes with short angles."""
    row_y0, row_y1 = -2422.0, -2178.0
    for sign in (-1, 1):
        s = "W" if sign < 0 else "E"
        folder("04_LeftLane_CQ/Containers_%s" % s)
        x0, _ = mx(-2550, -1950, sign)
        container("LL_Cont_%s_A" % s, x0, row_y0, 600, True, 0, M["cont_green"])
        x0, _ = mx(-1700, -1100, sign)
        top = container("LL_Cont_%s_B" % s, x0, row_y0, 600, True, 0, M["cont_gray"])
        container("LL_Cont_%s_BTop" % s, x0, row_y0, 600, True, top, M["cont_rust"] if sign < 0 else M["cont_blue"])
        # container against the perimeter narrows the outer route
        x0, _ = mx(-2250, -1650, sign)
        container("LL_Cont_%s_Wall" % s, x0, -MAP_Y + 30, 600, True, 0, M["cont_blue"] if sign < 0 else M["cont_green"])
        # diesel generator with its exhaust, outer route
        gx0, gx1 = mx(-1300, -1020, sign)
        box("LL_Generator_%s" % s, gx0, gx1, -3150, -2960, 0, 175, M["machine"])
        box("LL_Generator_%s_Tank" % s, gx0 - 10, gx1 + 10, -3160, -2950, 0, 30, M["steel_dark"])
        cylinder("LL_Generator_%s_Exhaust" % s, (gx0 + gx1) / 2.0, -3110, 175, 22, 240, M["steel_dark"])
        box("LL_Generator_%s_Warning" % s, gx0 + 20, gx1 - 20, -2962, -2959, 120, 150, M["hazard"], collide=False, shadow=False)
        # covers on the routes
        bx0, bx1 = mx(-1360, -1300, sign)
        jersey_barrier("LL_Barrier_%s_Inner" % s, bx0, bx1, -2080, -1830)
        px0, px1 = mx(-2350, -2230, sign)
        pallet_stack("LL_Pallets_%s_Inner" % s, px0, px1, -1820, -1700, 130)
        crate("LL_Crate_%s_Gap" % s, sign * 850, -2300, 130, 120, yaw=sign * 15)
        crate("LL_Crate_%s_Outer" % s, sign * 880, -2880, 120, 115)
        crate("LL_Crate_%s_OuterB" % s, sign * 2500, -2700, 120, 110, yaw=sign * -10)
        barrel_group("LL_Barrels_%s" % s, sign * 750, -3080, M["blue_paint"], 3)
        barrel_group("LL_Barrels_%s_Inner" % s, sign * 2050, -1640, M["red"], 2)

    folder("04_LeftLane_CQ/Office")
    oy0, oy1, oh = -2700.0, -1900.0, 330.0
    door = 180.0
    # outer walls
    wall("Office_WallN", "x", oy1 - 10, 20, -600, 600, 0, oh, M["office"], [(-400, -220, 0, 230), (220, 400, 0, 230), (-90, 90, 100, 210)])
    wall("Office_WallS", "x", oy0 + 10, 20, -600, 600, 0, oh, M["office"], [(-450, -250, 100, 210), (250, 450, 100, 210)])
    wall("Office_WallW", "y", -590, 20, oy0, oy1, 0, oh, M["office"], [(-2300 - door / 2, -2300 + door / 2, 0, 230)])
    wall("Office_WallE", "y", 590, 20, oy0, oy1, 0, oh, M["office"], [(-2300 - door / 2, -2300 + door / 2, 0, 230)])
    wall("Office_WallMid", "y", 0, 20, oy0 + 20, oy1 - 20, 0, oh, M["office"], [(-2300 - door / 2, -2300 + door / 2, 0, 230)])
    box("Office_Roof", -620, 620, oy0 - 20, oy1 + 20, oh, oh + 25, M["concrete_dark"], nav=False)
    box("Office_Plinth", -610, 610, oy0 - 10, oy1 + 10, 0, 18, M["concrete_dark"], collide=False, shadow=False)
    box("Office_Floor", -580, 580, oy0 + 20, oy1 - 20, 0, 2, M["floor"])
    for sign in (-1, 1):
        s = "W" if sign < 0 else "E"
        # furniture: desks, lockers, filing cabinets
        box("Office_%s_DeskA" % s, sign * 420 - 80, sign * 420 + 80, -2560, -2480, 0, 75, M["steel"])
        box("Office_%s_DeskB" % s, sign * 200 - 40, sign * 200 + 40, -2150, -2010, 0, 75, M["steel"])
        lx0, lx1 = mx(-570, -510, sign)
        box("Office_%s_Lockers" % s, lx0, lx1, -2680, -2480, 0, 195, M["blue_paint"])
        box("Office_%s_Cabinet" % s, sign * 120 - 30, sign * 120 + 30, -2675, -2615, 0, 130, M["steel_dark"])
        light("point", "Office_%s_Light" % s, unreal.Vector(sign * 300, -2300, oh - 40), unreal.Rotator(), 22.0, lc(0.82, 0.92, 1.0), 900, sign < 0)
        box("Office_%s_LightPanel" % s, sign * 300 - 60, sign * 300 + 60, -2320, -2280, oh - 6, oh, M["lamp_cool"], collide=False, shadow=False)
        box("Office_%s_ExitSign" % s, sign * 590 - 15 * sign - 2, sign * 590 - 15 * sign + 2, -2330, -2270, 240, 260, M["sign_green"], collide=False, shadow=False)
    text_sign("Office_Sign", "OFFICE  B2", unreal.Vector(0, oy1 + 2, 280), 90, 45, unreal.Color(r=230, g=230, b=220, a=255))

    folder("04_LeftLane_CQ/Lights")
    for index, x in enumerate((-1800, -600, 600, 1800)):
        light("spot", "LL_Flood_%d" % index, unreal.Vector(x, -MAP_Y + 40, 560), unreal.Rotator(roll=0, pitch=-48, yaw=90), 70.0,
              lc(1.0, 0.68, 0.38), 1800, index in (0, 3), cone=(30.0, 60.0))
        box("LL_FloodHousing_%d" % index, x - 30, x + 30, -MAP_Y, -MAP_Y + 35, 545, 580, M["steel_dark"], collide=False)
        box("LL_FloodLens_%d" % index, x - 25, x + 25, -MAP_Y + 35, -MAP_Y + 37, 550, 575, M["lamp_sodium"], collide=False, shadow=False)
    text_sign("LL_Sign_W", "A", unreal.Vector(-2553, -2300, 140), 180, 160, unreal.Color(r=230, g=170, b=20, a=255))
    text_sign("LL_Sign_E", "A", unreal.Vector(2553, -2300, 140), 0, 160, unreal.Color(r=230, g=170, b=20, a=255))


def build_right_lane():
    """Pipe yard with a catwalk network: main catwalk, bridge, tank platform, five ways up on each side."""
    cw_y0, cw_y1 = WH_Y + WH_WALL / 2, 1770.0
    folder("05_RightLane_Catwalk/Catwalk")
    box("CW_Main_Floor", -2300, 2300, cw_y0, cw_y1, CATWALK_Z - 20, CATWALK_Z, M["steel"])
    box("CW_Main_Edge", -2300, 2300, cw_y1 - 6, cw_y1, CATWALK_Z - 45, CATWALK_Z - 20, M["hazard"], collide=False)
    for x in (-2100, -1300, -900, -300, 300, 900, 1300, 2100):
        box("CW_Post_%d" % x, x - 10, x + 10, cw_y1 - 25, cw_y1 - 5, 0, CATWALK_Z - 20, M["steel_dark"])
        beam("CW_Bracket_%d" % x, (x, cw_y0, CATWALK_Z - 160), (x, cw_y1 - 20, CATWALK_Z - 25), 8, 8, M["steel_dark"])
    for (x0, x1) in ((-2300, -1450), (-1200, -150), (150, 1200), (1450, 2300)):
        railing("CW_Rail_%d" % x0, "x", cw_y1 - 3, x0, x1, CATWALK_Z, M["yellow"], M["steel_dark"])

    folder("05_RightLane_Catwalk/Bridge")
    br_y1 = 2700.0
    box("CW_Bridge_Floor", -150, 150, cw_y1, br_y1, CATWALK_Z - 20, CATWALK_Z, M["steel"])
    box("CW_Bridge_Girder_W", -150, -135, cw_y1, br_y1, CATWALK_Z - 60, CATWALK_Z - 20, M["steel_dark"], collide=False)
    box("CW_Bridge_Girder_E", 135, 150, cw_y1, br_y1, CATWALK_Z - 60, CATWALK_Z - 20, M["steel_dark"], collide=False)
    railing("CW_Bridge_Rail_W", "y", -147, cw_y1, br_y1, CATWALK_Z, M["yellow"], M["steel_dark"])
    railing("CW_Bridge_Rail_E", "y", 147, cw_y1, br_y1, CATWALK_Z, M["yellow"], M["steel_dark"])

    folder("05_RightLane_Catwalk/TankPlatform")
    tp_y1 = MAP_Y - 50
    box("CW_Tank_Floor", -650, 650, br_y1, tp_y1, CATWALK_Z - 20, CATWALK_Z, M["steel"])
    for (x, y) in ((-630, br_y1 + 20), (630, br_y1 + 20), (-630, tp_y1 - 20), (630, tp_y1 - 20), (0, tp_y1 - 20)):
        box("CW_Tank_Post_%d_%d" % (x, y), x - 12, x + 12, y - 12, y + 12, 0, CATWALK_Z - 20, M["steel_dark"])
    railing("CW_Tank_Rail_SW", "x", br_y1 + 3, -650, -150, CATWALK_Z, M["yellow"], M["steel_dark"])
    railing("CW_Tank_Rail_SE", "x", br_y1 + 3, 150, 650, CATWALK_Z, M["yellow"], M["steel_dark"])
    # vertical tanks under the platform: cover for the ground route
    for sign in (-1, 1):
        cylinder("CW_UnderTank_%d" % sign, sign * 350, 2935, 0, 210, 300, M["cont_gray"])
        collider("CW_UnderTank_%d_Col" % sign, sign * 350 - 95, sign * 350 + 95, 2840, 3030, 0, 300)
        cylinder("CW_UnderTank_%d_Band" % sign, sign * 350, 2935, 200, 222, 15, M["yellow"], shadow=False)

    for sign in (-1, 1):
        s = "W" if sign < 0 else "E"
        folder("05_RightLane_Catwalk/Access_%s" % s)
        # 1. end stairs from the spawn side, along the warehouse wall
        stairs("CW_EndStairs_%s" % s, "x", sign * 2900, -sign, cw_y0, cw_y1, 0, CATWALK_Z, M["steel"])
        beam("CW_EndStairRail_%s" % s, (sign * 2900, cw_y1 - 3, 100), (sign * 2300, cw_y1 - 3, CATWALK_Z + 100), 6, 6, M["yellow"])
        beam("CW_EndStairStringer_%s" % s, (sign * 2900, cw_y1 + 2, 0), (sign * 2300, cw_y1 + 2, CATWALK_Z), 6, 30, M["hazard"])
        # 2. mid stairs from the pipe yard
        sx0, sx1 = mx(-1450, -1200, sign)
        stairs("CW_MidStairs_%s" % s, "y", 2370, -1, sx0, sx1, 0, CATWALK_Z, M["steel"])
        for x in (sx0 + 3, sx1 - 3):
            beam("CW_MidStairRail_%s_%d" % (s, x), (x, 2370, 100), (x, cw_y1, CATWALK_Z + 100), 6, 6, M["yellow"])
        # 3. tank platform stairs, along the perimeter wall
        stairs("CW_TankStairs_%s" % s, "x", sign * 1250, -sign, 2900, tp_y1, 0, CATWALK_Z, M["steel"])
        beam("CW_TankStairRail_%s" % s, (sign * 1250, 2903, 100), (sign * 650, 2903, CATWALK_Z + 100), 6, 6, M["yellow"])
        railing("CW_Tank_Rail_End%s" % s, "y", sign * 647, br_y1, 2900, CATWALK_Z, M["yellow"], M["steel_dark"])

        folder("05_RightLane_Catwalk/Yard_%s" % s)
        # big storage tank: splits the yard, with a flank pocket behind it
        tx = sign * 1950
        cylinder("RL_StorageTank_%s" % s, tx, 2780, 0, 320, 720, M["cont_gray"])
        cylinder("RL_StorageTank_%s_Roof" % s, tx, 2780, 720, 280, 25, M["steel_dark"])
        cylinder("RL_StorageTank_%s_Band" % s, tx, 2780, 300, 334, 18, M["yellow"], shadow=False)
        collider("RL_StorageTank_%s_Col" % s, tx - 150, tx + 150, 2630, 2930, 0, 720)
        # ground pipe manifold: waist high cover
        px0, px1 = mx(-1050, -550, sign)
        box("RL_Manifold_%s_Sleepers" % s, px0, px1, 2270, 2390, 0, 25, M["concrete_dark"])
        for index, (y, z) in enumerate(((2300, 25), (2360, 25), (2330, 70))):
            pipe_x("RL_Manifold_%s_Pipe%d" % (s, index), px0, px1, y, z + 22, 44, M["steel"] if index != 2 else M["red"])
        collider("RL_Manifold_%s_Col" % s, px0, px1, 2276, 2384, 25, 115)
        cylinder("RL_Manifold_%s_Valve" % s, (px0 + px1) / 2.0, 2330, 115, 40, 30, M["red"])
        # overhead pipe rack along the yard (not above the stairs)
        for (x0, x1) in ((-2550, -1500), (-1150, -200)):
            ox0, ox1 = mx(x0, x1, sign)
            for index, (y, d) in enumerate(((2170, 36), (2215, 28), (2255, 36))):
                pipe_x("RL_PipeRack_%s_%d_%d" % (s, x0, index), ox0, ox1, y, 280, d, M["steel"] if index != 1 else M["yellow"], shadow=True)
            for x in range(int(ox0) + 50, int(ox1), 500):
                box("RL_PipeRack_%s_Support_%d" % (s, x), x - 8, x + 8, 2140, 2160, 0, 300, M["steel_dark"])
                box("RL_PipeRack_%s_Arm_%d" % (s, x), x - 6, x + 6, 2140, 2290, 290, 300, M["steel_dark"], collide=False)
        bx0, bx1 = mx(-2500, -2200, sign)
        jersey_barrier("RL_Barrier_%s" % s, bx0, bx1, 2450, 2510)
        barrel_group("RL_Barrels_%s_Under" % s, sign * 1800, 1640, M["yellow"], 3)
        barrel_group("RL_Barrels_%s_Pocket" % s, sign * 1950, 3080, M["red"], 2)
        crate("RL_Crate_%s" % s, sign * 400, 2050, 120, 115, yaw=sign * 10)

    folder("05_RightLane_Catwalk/Lights")
    for index, x in enumerate((-1800, -600, 600, 1800)):
        light("point", "RL_UnderCatwalk_%d" % index, unreal.Vector(x, 1640, CATWALK_Z - 45), unreal.Rotator(), 16.0, lc(0.75, 0.88, 1.0), 650, False)
        box("RL_UnderCatwalkTube_%d" % index, x - 60, x + 60, 1630, 1650, CATWALK_Z - 32, CATWALK_Z - 24, M["lamp_cool"], collide=False, shadow=False)
    for index, x in enumerate((-2400, -1200, 1200, 2400)):
        light("spot", "RL_WallLamp_%d" % index, unreal.Vector(x, MAP_Y - 40, 620), unreal.Rotator(roll=0, pitch=-55, yaw=-90), 70.0,
              lc(0.78, 0.88, 1.0), 1700, index in (1, 2), cone=(30.0, 62.0))
        box("RL_WallLampHousing_%d" % index, x - 30, x + 30, MAP_Y - 35, MAP_Y, 605, 640, M["steel_dark"], collide=False)
        box("RL_WallLampLens_%d" % index, x - 25, x + 25, MAP_Y - 37, MAP_Y - 35, 610, 635, M["lamp_cool"], collide=False, shadow=False)
    light("point", "RL_TankPlatform_Light", unreal.Vector(0, 3000, CATWALK_Z + 300), unreal.Rotator(), 25.0, lc(1.0, 0.70, 0.40), 900, False)
    box("RL_TankPlatform_LightBox", -40, 40, MAP_Y - 30, MAP_Y, CATWALK_Z + 290, CATWALK_Z + 320, M["lamp_sodium"], collide=False, shadow=False)
    text_sign("RL_Sign_W", "C", unreal.Vector(-2700, MAP_Y - 3, 450), -90, 160, unreal.Color(r=230, g=170, b=20, a=255))
    text_sign("RL_Sign_E", "C", unreal.Vector(2700, MAP_Y - 3, 450), -90, 160, unreal.Color(r=230, g=170, b=20, a=255))
    text_sign("WH_Sign_B_W", "B", unreal.Vector(-WH_X - 25, 650, 420), 180, 160, unreal.Color(r=230, g=170, b=20, a=255))
    text_sign("WH_Sign_B_E", "B", unreal.Vector(WH_X + 25, -650, 420), 0, 160, unreal.Color(r=230, g=170, b=20, a=255))
    text_sign("WH_Sign_Name_S", "WAREHOUSE 03", unreal.Vector(0, -WH_Y - 25, 620), -90, 120, unreal.Color(r=210, g=205, b=190, a=255))
    text_sign("WH_Sign_Name_N", "WAREHOUSE 03", unreal.Vector(-1000, WH_Y + 25, 760), 90, 100, unreal.Color(r=210, g=205, b=190, a=255))


SPAWN_POINTS = [(-4250, -1700), (-4250, -600), (-4250, 600), (-4100, 1600), (-3900, -1200), (-3900, 0), (-3900, 1200), (-4400, 0)]


def build_spawns(npc_class):
    for team, sign in ((0, -1), (1, 1)):
        s = "Team%d" % team
        folder("06_Spawn_%s" % s)
        x = sign * SPAWN_WALL_X
        gates = [(-2750, -2150, 0, 400), (-900, -500, 0, 400), (500, 900, 0, 400), (2150, 2750, 0, 400)]
        wall("Spawn_%s_Wall" % s, "y", x, 40, -MAP_Y, MAP_Y, 0, 350, M["wall"], gates)
        box("Spawn_%s_WallCap" % s, x - 25, x + 25, -MAP_Y, MAP_Y, 350, 362, M["hazard_red"] if team else M["hazard"], collide=False)
        # baffles behind the gates: no direct line of sight into the spawn
        bx0, bx1 = (-3700, -3460) if sign < 0 else (3460, 3700)
        for index, (y0, y1) in enumerate(((-2850, -2050), (-1000, -400), (400, 1000), (2050, 2850))):
            if index in (0, 3):
                container("Spawn_%s_Baffle%d" % (s, index), bx0 - 2, y0, y1 - y0, False, 0, M["cont_gray"] if team == 0 else M["cont_rust"])
            else:
                box("Spawn_%s_Baffle%d" % (s, index), bx0 + 40, bx1 - 40, y0, y1, 0, 300, M["concrete_dark"])
                box("Spawn_%s_Baffle%d_Mark" % (s, index), bx0 + 38, bx1 - 38, y0, y1, 240, 260, M["team1" if team else "team0"], collide=False, shadow=False)
        # loading canopy and parked truck
        cx0, cx1 = (-MAP_X, -4000) if sign < 0 else (4000, MAP_X)
        box("Spawn_%s_Canopy" % s, cx0, cx1, -1500, 1500, 500, 520, M["steel_dark"], nav=False)
        for y in (-1450, 1450):
            cxp = cx1 - 30 if sign < 0 else cx0 + 30
            box("Spawn_%s_CanopyPost_%d" % (s, y), cxp - 15, cxp + 15, y - 15, y + 15, 0, 500, M["yellow"])
        tx0, tx1 = (-4560, -4316) if sign < 0 else (4316, 4560)
        box("Spawn_%s_Trailer" % s, tx0, tx1, 2050, 3100, 110, 400, M["cont_blue"] if team == 0 else M["cont_rust"])
        box("Spawn_%s_TrailerChassis" % s, tx0 + 20, tx1 - 20, 2050, 3100, 40, 110, M["steel_dark"])
        box("Spawn_%s_TruckCab" % s, tx0 + 5, tx1 - 5, 1780, 2030, 40, 330, M["red"] if team == 0 else M["cont_gray"])
        for y in (1850, 2300, 2900):
            for xw in (tx0 + 5, tx1 - 35):
                pipe_x("Spawn_%s_Wheel_%d_%d" % (s, y, xw), xw, xw + 30, y, 50, 100, M["rubber"])
        px0, px1 = (-4560, -4440) if sign < 0 else (4440, 4560)
        pallet_stack("Spawn_%s_Pallets" % s, px0, px1, -2900, -2650, 140)
        barrel_group("Spawn_%s_Barrels" % s, sign * 4450, -2350, M["blue_paint"] if team == 0 else M["red"], 3)
        # team colored floor band and lights under the canopy
        fx0, fx1 = (-4560, -4500) if sign < 0 else (4500, 4560)
        floor_line("Spawn_%s_Band" % s, fx0, fx1, -1500, 1500, "team1" if team else "team0")
        for index, y in enumerate((-1000, 0, 1000)):
            lx = sign * 4300
            light("spot", "Spawn_%s_Light%d" % (s, index), unreal.Vector(lx, y, 490), DOWN, 70.0, lc(1.0, 0.88, 0.72), 1300, index == 1, cone=(30.0, 70.0))
            box("Spawn_%s_LightBox%d" % (s, index), lx - 50, lx + 50, y - 20, y + 20, 485, 500, M["lamp_warm"], collide=False, shadow=False)
        text_sign("Spawn_%s_Sign" % s, "BAY 0%d" % (1 + team), unreal.Vector(sign * (MAP_X - 5), 0, 380), 0 if sign < 0 else 180, 120,
                  unreal.Color(r=230, g=230, b=220, a=255))
        # player starts reserved to the team
        for index, (px, py) in enumerate(SPAWN_POINTS):
            start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px if sign < 0 else -px, py, 100),
                                               unreal.Rotator(roll=0, pitch=0, yaw=0 if sign < 0 else 180))
            start.set_editor_property("player_start_tag", unreal.Name(s))
            finish_actor(start, "PlayerStart_%s_%d" % (s, index))

    # approach corridors: trucks in front of the loading doors block the long line through the warehouse
    for sign in (-1, 1):
        s = "W" if sign < 0 else "E"
        folder("07_Approach_%s" % s)
        tx0, tx1 = mx(-2990, -2770, sign)
        box("Approach_%s_Trailer" % s, tx0, tx1, -650, 550, 110, 390, M["cont_green"] if sign < 0 else M["cont_blue"])
        box("Approach_%s_TrailerChassis" % s, tx0 + 20, tx1 - 20, -650, 550, 40, 110, M["steel_dark"])
        box("Approach_%s_TrailerSkirt" % s, tx0 + 5, tx1 - 5, -600, 500, 0, 40, M["steel_dark"])
        box("Approach_%s_Cab" % s, tx0 + 5, tx1 - 5, 570, 830, 40, 330, M["red"] if sign < 0 else M["cont_gray"])
        for y in (-560, -300, 650):
            for xw in (tx0 + 5, tx1 - 35):
                pipe_x("Approach_%s_Wheel_%d_%d" % (s, y, xw), xw, xw + 30, y, 50, 100, M["rubber"])
        box("Approach_%s_DockLight" % s, sign * (WH_X + 45) - 15, sign * (WH_X + 45) + 15, -480, -440, 580, 600, M["warning_red"], collide=False, shadow=False)
        light("spot", "Approach_%s_DockLamp" % s, unreal.Vector(sign * (WH_X + 60), 0, 700), unreal.Rotator(roll=0, pitch=-60, yaw=0 if sign > 0 else 180),
              60.0, lc(1.0, 0.75, 0.45), 1400, True, cone=(30.0, 65.0))

    # bots of team 1, inside their spawn
    folder("08_Gameplay")
    for index, (px, py) in enumerate(((4150, -1500), (4150, 1500), (4500, -600))):
        npc = eas.spawn_actor_from_class(npc_class, unreal.Vector(px, py, 100), unreal.Rotator(roll=0, pitch=0, yaw=180))
        finish_actor(npc, "Bot_Team1_%d" % index)


def build_gameplay():
    folder("08_Gameplay")
    pickup_class = unreal.load_class(None, "/Game/Variant_Shooter/Blueprints/Pickups/BP_ShooterPickup.BP_ShooterPickup_C")
    data_table = unreal.load_asset("/Game/Variant_Shooter/Blueprints/Pickups/DT_WeaponData")
    rows = [str(name) for name in unreal.DataTableFunctionLibrary.get_data_table_row_names(data_table)]
    log("Weapon data rows: %s" % rows)

    def row(keyword):
        for name in rows:
            if keyword.lower() in name.lower():
                return name
        return rows[0] if rows else None

    pickups = [("Pickup_GrenadeLauncher_Mezzanine", (0, 1330, CATWALK_Z + 2), row("grenade")),
               ("Pickup_Rifle_OfficeW", (-300, -2560, 2), row("rifle")),
               ("Pickup_Rifle_OfficeE", (300, -2560, 2), row("rifle")),
               ("Pickup_Pistol_Yard", (0, 2450, 0), row("pistol"))]
    for (label, (x, y, z), row_name) in pickups:
        pickup = eas.spawn_actor_from_class(pickup_class, unreal.Vector(x, y, z), unreal.Rotator())
        try:
            pickup.set_editor_property("weapon_type", unreal.DataTableRowHandle(data_table=data_table, row_name=row_name))
            log("Pickup %s -> %s" % (label, row_name))
        except Exception as error:
            log("WARNING pickup %s keeps its default weapon: %s" % (label, error))
        finish_actor(pickup, label)

    # bot roam points (AShooterAIController::RoamPointTag): the bots travel between them through the three lanes.
    # None inside the spawns, so the bots don't camp there
    folder("08_Gameplay/BotRoamPoints")
    roam_points = [
        ("A_Outer", (2200, -2800, 0)), ("A_Inner", (1400, -1750, 0)), ("A_Gap", (850, -2050, 0)),
        ("B_Entrance", (1900, 0, 0)), ("B_South", (1000, -300, 0)), ("B_Rack", (500, -1000, 0)), ("B_North", (700, 1000, 0)),
        ("C_Catwalk", (1800, 1645, CATWALK_Z)), ("C_Yard", (1900, 2300, 0)), ("C_Pocket", (2250, 3080, 0)),
    ]
    centre_points = [("A_OuterMid", (0, -2950, 0)), ("A_Office", (0, -2300, 0)), ("B_MidSouth", (0, -900, 0)),
                     ("B_MidNorth", (0, 900, 0)), ("B_Mezzanine", (0, 1330, CATWALK_Z)), ("C_Bridge", (0, 2200, CATWALK_Z)),
                     ("C_TankPlatform", (0, 2925, CATWALK_Z)), ("C_YardMid", (0, 2450, 0))]
    placements = [(name + "_W", (-x, y, z)) for name, (x, y, z) in roam_points]
    placements += [(name + "_E", (x, y, z)) for name, (x, y, z) in roam_points]
    placements += centre_points
    for name, (x, y, z) in placements:
        point = eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(x, y, z + 50), unreal.Rotator())
        finish_actor(point, "BotRoamPoint_" + name)
        point.set_editor_property("tags", [unreal.Name(GEN_TAG), unreal.Name("BotRoamPoint")])
    log("Bot roam points: %d" % len(placements))

    # navigation bounds: the whole playable area, up to the catwalks
    folder("08_Gameplay")
    nav = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector(0, 0, 300), unreal.Rotator())
    origin, extent = nav.get_actor_bounds(False)
    log("NavMeshBoundsVolume default extent: %s" % extent)
    if extent.x > 1.0:
        nav.set_actor_scale3d(unreal.Vector((MAP_X + 50) / extent.x, (MAP_Y + 50) / extent.y, 400.0 / extent.z))
    finish_actor(nav, "NavMeshBounds_Industrial")
    origin, extent = nav.get_actor_bounds(False)
    log("NavMeshBoundsVolume extent: %s" % extent)


def build_environment():
    folder("00_Lighting")
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2000), unreal.Rotator(roll=0, pitch=-38, yaw=58))
    comp = sun.get_component_by_class(unreal.DirectionalLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_intensity(4.0)
    comp.set_light_color(lc(1.0, 0.88, 0.74))
    comp.set_editor_property("atmosphere_sun_light", True)
    comp.set_editor_property("light_source_angle", 1.0)
    finish_actor(sun, "Sun")
    stats["lights"] += 1
    stats["shadow_lights"] += 1
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1800), unreal.Rotator())
    comp = sky.get_component_by_class(unreal.SkyLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_editor_property("real_time_capture", True)
    comp.set_intensity(1.0)
    finish_actor(sky, "SkyLight")
    finish_actor(eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator()), "SkyAtmosphere")
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, -100), unreal.Rotator())
    comp = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    for prop, value in (("fog_density", 0.012), ("fog_height_falloff", 0.15), ("enable_volumetric_fog", True),
                        ("volumetric_fog_extinction_scale", 0.6), ("volumetric_fog_scattering_distribution", 0.4)):
        try:
            comp.set_editor_property(prop, value)
        except Exception as error:
            log("WARNING fog %s: %s" % (prop, error))
    finish_actor(fog, "HeightFog")
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 300), unreal.Rotator())
    ppv.set_editor_property("unbound", True)
    settings = ppv.get_editor_property("settings")
    for prop, value in (("override_bloom_intensity", True), ("bloom_intensity", 0.45),
                        ("override_vignette_intensity", True), ("vignette_intensity", 0.35),
                        ("override_color_saturation", True), ("color_saturation", unreal.Vector4(0.92, 0.92, 0.92, 1.0)),
                        ("override_color_contrast", True), ("color_contrast", unreal.Vector4(1.06, 1.06, 1.06, 1.0)),
                        ("override_color_gain_shadows", True), ("color_gain_shadows", unreal.Vector4(0.96, 1.0, 1.06, 1.0)),
                        ("override_scene_fringe_intensity", True), ("scene_fringe_intensity", 0.15)):
        try:
            settings.set_editor_property(prop, value)
        except Exception as error:
            log("WARNING post process %s: %s" % (prop, error))
    ppv.set_editor_property("settings", settings)
    finish_actor(ppv, "PostProcess_Global")


# =====================================================================================================================
# Navigation checks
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


def check_navigation(world):
    navmeshes = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.RecastNavMesh)]
    log("NAV: navmesh actors: %s" % [a.get_name() for a in navmeshes])
    all_ok = True
    for (name, start, end) in NAV_CHECKS:
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, unreal.Vector(*start), unreal.Vector(*end))
        if path is None or not path.is_valid():
            log("NAV FAIL  %-34s no path" % name)
            all_ok = False
            continue
        points = path.get_editor_property("path_points")
        last = points[-1] if points else None
        miss = (last - unreal.Vector(end[0], end[1], last.z)).length() if last else -1
        partial = path.is_partial()
        status = "OK  " if (not partial and miss < 150) else "FAIL"
        if status == "FAIL":
            all_ok = False
        log("NAV %s %-34s length %5.0f m, %2d points, end %s, partial=%s" % (status, name, path.get_path_length() / 100.0, len(points), last, partial))
    return all_ok


# =====================================================================================================================
# Main
# =====================================================================================================================

def main():
    global M
    log("Building materials")
    M = build_materials()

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

    world_settings = world.get_world_settings()
    world_settings.set_editor_property("default_game_mode", unreal.load_class(None, "/Game/Variant_Shooter/Blueprints/BP_ShooterGameMode.BP_ShooterGameMode_C"))
    try:
        log("World partition: %s" % world_settings.get_editor_property("world_partition"))
    except Exception:
        log("World partition: none")

    npc_class = unreal.load_class(None, "/Game/Variant_Shooter/Blueprints/AI/BP_ShooterNPC.BP_ShooterNPC_C")
    build_environment()
    build_ground_and_perimeter()
    build_warehouse()
    build_warehouse_interior()
    build_left_lane()
    build_right_lane()
    build_spawns(npc_class)
    build_gameplay()
    log("Generated: %s" % stats)

    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        log("ERROR: could not save %s" % MAP_PATH)
        return
    log("Saved %s" % MAP_PATH)
    return world


def start_navigation_build(world):
    if unreal.NavigationSystemV1.get_navigation_system(world) is None:
        log("NAV: no navigation system in the editor world")
        return False
    unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
    return True


def navigation_ready(world):
    return not unreal.NavigationSystemV1.is_navigation_being_built(world)


def finish_navigation(world):
    nav_ok = check_navigation(world)
    log("NAV summary: %s" % ("all paths found" if nav_ok else "SOME PATHS FAILED"))
    unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH)
    log("Saved %s with its navigation data" % MAP_PATH)


# =====================================================================================================================
# Editor runner: waits for the editor, builds, takes the review screenshots, optionally quits
# =====================================================================================================================

SCREENSHOT_DIR = os.environ.get("SF_SCREENSHOTS", "")
QUIT_EDITOR = os.environ.get("SF_QUIT_EDITOR", "0") == "1"

# (name, camera location, look at target)
SHOTS = [
    ("01_overview_sw", (-7200, -6200, 4300), (0, 0, 0)),
    ("02_overview_ne", (7200, 6200, 4300), (0, 0, 0)),
    ("03_topdown", (0, -200, 9500), (0, 0, 0)),
    ("04_spawn_team0", (-4300, 0, 165), (-3200, 0, 120)),
    ("05_approach_west", (-2900, -1300, 165), (-2900, 1000, 120)),
    ("06_warehouse_from_west_door", (-2450, -250, 165), (0, 0, 120)),
    ("07_warehouse_south_aisle", (-2300, -1100, 165), (2000, -700, 120)),
    ("08_warehouse_from_mezzanine", (0, 1250, 565), (0, -600, 0)),
    ("09_left_lane_inner", (-2450, -1750, 165), (0, -1800, 120)),
    ("10_left_lane_outer", (-2450, -2800, 165), (0, -2800, 120)),
    ("11_office_interior", (-520, -2620, 165), (0, -2150, 100)),
    ("12_right_lane_yard", (-2450, 2350, 165), (0, 2450, 120)),
    ("13_catwalk", (-2250, 1645, 565), (0, 1700, 450)),
    ("14_tank_platform", (550, 2950, 565), (-2000, 2300, 200)),
    ("15_warehouse_east_half", (2450, 250, 165), (0, 0, 120)),
]

runner = {"tick": 0, "phase": "wait", "shot": 0, "wait": 0, "handle": None, "busy": False}


def finish():
    log("Done")
    if runner["handle"] is not None:
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        runner["handle"] = None
    if QUIT_EDITOR:
        unreal.SystemLibrary.quit_editor()


def aim_viewport(index):
    name, location, target = SHOTS[index]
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
    finally:
        runner["busy"] = False


def step():
    try:
        runner["tick"] += 1
        if runner["phase"] == "wait":
            # let the editor finish its startup
            if runner["tick"] >= 60:
                runner["phase"] = "build"
        elif runner["phase"] == "build":
            runner["world"] = main()
            if runner["world"] is None:
                runner["phase"] = "done"
            elif start_navigation_build(runner["world"]):
                runner["phase"] = "nav"
                runner["wait"] = 0
            else:
                runner["phase"] = "after_nav"
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            if runner["wait"] >= 30 and navigation_ready(runner["world"]):
                log("NAV: build finished after %d frames" % runner["wait"])
                finish_navigation(runner["world"])
                runner["phase"] = "after_nav"
            elif runner["wait"] > 3000:
                log("NAV: build still running after 3000 frames, checking anyway")
                finish_navigation(runner["world"])
                runner["phase"] = "after_nav"
        elif runner["phase"] == "after_nav":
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
            # Lumen needs a few dozen frames to converge after a camera cut
            if runner["wait"] == 150:
                name = SHOTS[runner["shot"]][0]
                unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, os.path.join(SCREENSHOT_DIR, name + ".png"))
            elif runner["wait"] >= 190:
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
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
        runner["phase"] = "failed"
        finish()


unreal.log("[Industrial] Report file: " + REPORT)
runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
