# Strike Force - weapon feel assets (Lot 5)
#
# Creates or updates, in Content/Weapons/Shared:
#   Materials/  M_SF_MuzzleFlash (additive star), M_SF_ImpactPuff (dust / sparks quad animated by its custom primitive data),
#               M_SF_BulletHole (deferred decal) + MI_SF_BulletHole_Concrete / _Metal / _Wood, MI_SF_Brass (casings)
#   Audio/      SW_* imported from the synthesized WAV files (Tools/Audio/synth_weapon_foley.py), ATT_SF_* attenuations
#   Physics/    PM_SF_Concrete / _Metal / _Wood (surface types 1, 2, 3, named in DefaultEngine.ini)
# Assigns the physical materials to the Industrial materials, and sets the assault rifle and pistol Blueprints
# (reload and dry fire animations, sight line, feel, reload sound timings).
#
# Run with the editor closed:
#   UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<path>/setup_weapon_feel_assets.py"
#                        -EnablePlugins=PythonScriptPlugin -unattended -nopause -nullrhi
# Environment: SF_AUDIO_DIR (folder of the WAV files), SF_REPORT (report file).
# A material graph is only built when the material is created: delete the material to rebuild its graph.

import math
import os
import traceback

import unreal

ROOT = "/Game/Weapons/Shared"
MAT_DIR = ROOT + "/Materials"
AUDIO_DIR = ROOT + "/Audio"
PHYS_DIR = ROOT + "/Physics"
WAV_DIR = os.environ.get("SF_AUDIO_DIR", "")
REPORT = os.environ.get("SF_REPORT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "setup_weapon_feel_report.txt"))

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[WeaponFeel] " + str(text))


def lc(r, g, b, a=1.0):
    return unreal.LinearColor(r, g, b, a)


def load_or_create(folder, name, cls, factory):
    """Returns (asset, created)."""
    path = folder + "/" + name
    if eal.does_asset_exist(path):
        return eal.load_asset(path), False
    return tools.create_asset(name, folder, cls, factory), True


# =====================================================================================================================
# Material graph helpers
# =====================================================================================================================

class Graph:
    def __init__(self, material):
        self.m = material
        self.x = -1600

    def node(self, cls, **props):
        self.x += 40
        expr = mel.create_material_expression(self.m, cls, self.x, 0)
        for key, value in props.items():
            expr.set_editor_property(key, value)
        return expr

    def link(self, src, dst, dst_input="", src_output=""):
        mel.connect_material_expressions(src, src_output, dst, dst_input)
        return dst

    def op(self, cls, a, b=None, a_out="", b_out="", **props):
        expr = self.node(cls, **props)
        if b is None:
            self.link(a, expr, "", a_out)
        else:
            self.link(a, expr, "A", a_out)
            self.link(b, expr, "B", b_out)
        return expr

    def const(self, value):
        return self.node(unreal.MaterialExpressionConstant, r=value)

    def scalar(self, name, value, cpd_index=None):
        expr = self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=value)
        if cpd_index is not None:
            expr.set_editor_property("use_custom_primitive_data", True)
            expr.set_editor_property("primitive_data_index", cpd_index)
        return expr

    def vector(self, name, color, cpd_index=None):
        expr = self.node(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=color)
        if cpd_index is not None:
            expr.set_editor_property("use_custom_primitive_data", True)
            expr.set_editor_property("primitive_data_index", cpd_index)
        return expr

    def mul(self, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionMultiply, a, b, a_out, b_out)

    def add(self, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionAdd, a, b, a_out, b_out)

    def sub(self, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionSubtract, a, b, a_out, b_out)

    def mul_c(self, a, value, a_out=""):
        return self.op(unreal.MaterialExpressionMultiply, a, None, a_out, const_b=value)

    def add_c(self, a, value, a_out=""):
        return self.op(unreal.MaterialExpressionAdd, a, None, a_out, const_b=value)

    def sub_c(self, a, value, a_out=""):
        return self.op(unreal.MaterialExpressionSubtract, a, None, a_out, const_b=value)

    def pow_c(self, a, exponent):
        expr = self.node(unreal.MaterialExpressionPower, const_exponent=exponent)
        self.link(a, expr, "Base")
        return expr

    def single(self, cls, src, src_out="", **props):
        expr = self.node(cls, **props)
        self.link(src, expr, "", src_out)
        return expr

    def mask(self, a, channel):
        props = {c: (c == channel) for c in ("r", "g", "b", "a")}
        return self.single(unreal.MaterialExpressionComponentMask, a, **props)

    def centered_uv(self):
        """(uv - 0.5) * 2: -1..1 across the quad. Returns (vector, radius, angle in radians)."""
        uv = self.node(unreal.MaterialExpressionTextureCoordinate)
        centered = self.mul_c(self.sub_c(uv, 0.5), 2.0)
        radius = self.single(unreal.MaterialExpressionLength, centered)
        angle = self.node(unreal.MaterialExpressionArctangent2)
        self.link(self.mask(centered, "g"), angle, "Y")
        self.link(self.mask(centered, "r"), angle, "X")
        return centered, radius, angle

    def wave(self, angle, lobes, phase=None):
        """sin(angle * lobes [+ phase]): the Sine node has a period of 1, so the angle is divided by 2 pi."""
        scaled = self.mul_c(angle, lobes / (2.0 * math.pi))
        if phase is not None:
            scaled = self.add(scaled, phase)
        return self.single(unreal.MaterialExpressionSine, scaled)

    def output(self, expr, prop, out=""):
        mel.connect_material_property(expr, out, prop)


def build_muzzle_flash():
    mat, created = load_or_create(MAT_DIR, "M_SF_MuzzleFlash", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        return mat
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    g = Graph(mat)
    _, radius, angle = g.centered_uv()
    radial = g.single(unreal.MaterialExpressionSaturate, g.single(unreal.MaterialExpressionOneMinus, radius))
    core = g.mul_c(g.pow_c(radial, 5.0), 2.0)
    spikes = g.pow_c(g.single(unreal.MaterialExpressionAbs, g.wave(angle, 3.0)), 6.0)
    star = g.mul(g.pow_c(radial, 1.6), g.add_c(g.mul_c(spikes, 0.7), 0.3))
    shape = g.op(unreal.MaterialExpressionMax, core, star)
    color = g.vector("Color", lc(1.0, 0.55, 0.22))
    intensity = g.scalar("Intensity", 14.0)
    g.output(g.mul(g.mul(color, intensity), shape), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    log("created M_SF_MuzzleFlash")
    return mat


def build_impact_puff():
    mat, created = load_or_create(MAT_DIR, "M_SF_ImpactPuff", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        return mat
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    g = Graph(mat)
    # custom primitive data, written by AShooterImpactFX::StartPuff
    spawn = g.scalar("SpawnTime", 0.0, 0)
    duration = g.scalar("Duration", 0.4, 1)
    growth = g.scalar("Growth", 1.5, 2)
    color = g.vector("Color", lc(0.35, 0.33, 0.3, 0.6), 3)
    age = g.single(unreal.MaterialExpressionSaturate, g.op(unreal.MaterialExpressionDivide, g.sub(g.node(unreal.MaterialExpressionTime), spawn), duration))
    _, radius, angle = g.centered_uv()
    soft = g.pow_c(g.single(unreal.MaterialExpressionSaturate, g.single(unreal.MaterialExpressionOneMinus, radius)), 1.8)
    breakup = g.add_c(g.mul_c(g.wave(angle, 5.0, g.mul_c(spawn, 2.1)), 0.22), 0.78)
    fade = g.pow_c(g.single(unreal.MaterialExpressionOneMinus, age), 1.6)
    opacity = g.mul(g.mul(g.mul(soft, breakup), fade), color, "", "A")
    g.output(opacity, unreal.MaterialProperty.MP_OPACITY)
    g.output(color, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    # growth: vertices pushed away from the quad center over its life
    local = g.sub(g.node(unreal.MaterialExpressionWorldPosition), g.node(unreal.MaterialExpressionObjectPositionWS))
    g.output(g.mul(g.mul(local, age), growth), unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    mel.recompile_material(mat)
    log("created M_SF_ImpactPuff")
    return mat


def build_bullet_hole():
    mat, created = load_or_create(MAT_DIR, "M_SF_BulletHole", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        return mat
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    g = Graph(mat)
    _, radius, angle = g.centered_uv()
    # jagged outline
    jag = g.add_c(g.add(g.mul_c(g.wave(angle, 7.0), 0.12), g.mul_c(g.wave(angle, 13.0), 0.06)), 1.0)
    r = g.mul(radius, jag)
    hole_radius = g.scalar("HoleRadius", 0.22)
    hole = g.single(unreal.MaterialExpressionSaturate, g.mul_c(g.sub(hole_radius, r), 25.0))
    rim_radius = g.scalar("RimRadius", 0.45)
    rim_width = g.scalar("RimSharpness", 4.0)
    rim = g.single(unreal.MaterialExpressionSaturate, g.single(unreal.MaterialExpressionOneMinus, g.mul(g.single(unreal.MaterialExpressionAbs, g.sub(r, rim_radius)), rim_width)))
    rim_opacity = g.scalar("RimOpacity", 0.6)
    edge = g.single(unreal.MaterialExpressionSaturate, g.mul_c(g.single(unreal.MaterialExpressionOneMinus, r), 4.0))
    opacity = g.mul(g.op(unreal.MaterialExpressionMax, hole, g.mul(rim, rim_opacity)), edge)
    hole_color = g.vector("HoleColor", lc(0.015, 0.015, 0.015))
    rim_color = g.vector("RimColor", lc(0.45, 0.43, 0.4))
    lerp = g.node(unreal.MaterialExpressionLinearInterpolate)
    g.link(rim_color, lerp, "A")
    g.link(hole_color, lerp, "B")
    g.link(hole, lerp, "Alpha")
    g.output(lerp, unreal.MaterialProperty.MP_BASE_COLOR)
    g.output(opacity, unreal.MaterialProperty.MP_OPACITY)
    g.output(g.scalar("Roughness", 0.85), unreal.MaterialProperty.MP_ROUGHNESS)
    g.output(g.scalar("Metallic", 0.0), unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    log("created M_SF_BulletHole")
    return mat


def make_mi(name, parent, vectors=None, scalars=None):
    mi, _ = load_or_create(MAT_DIR, name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for key, value in (vectors or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, key, value)
    for key, value in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, key, value)
    mel.update_material_instance(mi)
    return mi


def build_materials():
    build_muzzle_flash()
    build_impact_puff()
    hole = build_bullet_hole()
    make_mi("MI_SF_BulletHole_Concrete", hole, {"HoleColor": lc(0.012, 0.012, 0.012), "RimColor": lc(0.5, 0.48, 0.44)},
            {"HoleRadius": 0.2, "RimRadius": 0.46, "RimOpacity": 0.65, "Roughness": 0.9})
    make_mi("MI_SF_BulletHole_Metal", hole, {"HoleColor": lc(0.02, 0.02, 0.022), "RimColor": lc(0.55, 0.55, 0.56)},
            {"HoleRadius": 0.26, "RimRadius": 0.4, "RimSharpness": 6.0, "RimOpacity": 0.8, "Roughness": 0.35, "Metallic": 1.0})
    make_mi("MI_SF_BulletHole_Wood", hole, {"HoleColor": lc(0.02, 0.012, 0.006), "RimColor": lc(0.42, 0.28, 0.14)},
            {"HoleRadius": 0.2, "RimRadius": 0.48, "RimOpacity": 0.7, "Roughness": 0.85})
    flat = unreal.load_asset("/Game/LevelPrototyping/Materials/M_FlatCol")
    make_mi("MI_SF_Brass", flat, {"Base Color": lc(0.75, 0.48, 0.14)}, {"Metallic": 0.6, "Roughness": 0.4})
    log("materials ready")


# =====================================================================================================================
# Audio
# =====================================================================================================================

def build_audio():
    if WAV_DIR and os.path.isdir(WAV_DIR):
        tasks = []
        for file_name in sorted(os.listdir(WAV_DIR)):
            if not file_name.lower().endswith(".wav"):
                continue
            task = unreal.AssetImportTask()
            task.set_editor_property("filename", os.path.join(WAV_DIR, file_name))
            task.set_editor_property("destination_path", AUDIO_DIR)
            task.set_editor_property("automated", True)
            task.set_editor_property("replace_existing", True)
            task.set_editor_property("save", True)
            tasks.append(task)
        tools.import_asset_tasks(tasks)
        log("imported %d sounds: %s" % (len(tasks), [list(t.get_editor_property("imported_object_paths")) for t in tasks]))
    else:
        log("WARNING no WAV folder (SF_AUDIO_DIR): sounds not imported")

    for name, inner, falloff in (("ATT_SF_Gunshot", 600.0, 9000.0), ("ATT_SF_Foley", 150.0, 1500.0), ("ATT_SF_Impact", 200.0, 3000.0)):
        att, _ = load_or_create(AUDIO_DIR, name, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
        settings = att.get_editor_property("attenuation")
        for prop, value in (("attenuate", True), ("spatialize", True), ("attenuation_shape", unreal.AttenuationShape.SPHERE),
                            ("attenuation_shape_extents", unreal.Vector(inner, 0.0, 0.0)), ("falloff_distance", falloff),
                            ("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)):
            try:
                settings.set_editor_property(prop, value)
            except Exception as error:
                log("WARNING attenuation %s.%s: %s" % (name, prop, error))
        att.set_editor_property("attenuation", settings)
        log("attenuation %s: inner %.0f cm, falloff %.0f cm" % (name, inner, falloff))


# =====================================================================================================================
# Physical materials
# =====================================================================================================================

SURFACES = {"Concrete": unreal.PhysicalSurface.SURFACE_TYPE1, "Metal": unreal.PhysicalSurface.SURFACE_TYPE2, "Wood": unreal.PhysicalSurface.SURFACE_TYPE3}

INDUSTRIAL = "/Game/Environment/Industrial/Materials/"
SURFACE_OF_MATERIAL = {
    "Concrete": ["MI_IND_Concrete_Floor", "MI_IND_Concrete_Wall", "MI_IND_Concrete_Dark", "MI_IND_Asphalt", "MI_IND_Office_Wall", "MI_IND_Rubber"],
    "Metal": ["MI_IND_Steel_Dark", "MI_IND_Steel_Worn", "MI_IND_Cladding", "MI_IND_Machine", "MI_IND_Paint_Yellow", "MI_IND_Paint_Red",
              "MI_IND_Paint_Blue", "MI_IND_Container_Blue", "MI_IND_Container_Green", "MI_IND_Container_Rust", "MI_IND_Container_Gray",
              "MI_IND_Hazard_RedWhite", "M_IND_HazardStripes"],
    "Wood": ["MI_IND_Wood_Pallet", "MI_IND_Cargo_Wrapped"],
}


def build_physics():
    physical = {}
    for name, surface in SURFACES.items():
        pm, _ = load_or_create(PHYS_DIR, "PM_SF_" + name, unreal.PhysicalMaterial, unreal.PhysicalMaterialFactoryNew())
        pm.set_editor_property("surface_type", surface)
        physical[name] = pm
    for name, materials in SURFACE_OF_MATERIAL.items():
        for material_name in materials:
            material = unreal.load_asset(INDUSTRIAL + material_name)
            if not material:
                log("WARNING missing material %s" % material_name)
                continue
            material.set_editor_property("phys_material", physical[name])
            eal.save_loaded_asset(material, False)
    log("physical materials assigned to the Industrial materials")


# =====================================================================================================================
# Weapons
# =====================================================================================================================

def weapon_cdo(path):
    cls = unreal.load_class(None, path)
    return unreal.get_default_object(cls)


def set_feel(cdo, values):
    feel = cdo.get_editor_property("feel_settings")
    for key, value in values.items():
        feel.set_editor_property(key, value)
    cdo.set_editor_property("feel_settings", feel)


def timed(ratio, sound_name, volume):
    entry = unreal.ShooterTimedSound()
    entry.set_editor_property("time_ratio", ratio)
    entry.set_editor_property("sound", unreal.load_asset(AUDIO_DIR + "/" + sound_name))
    entry.set_editor_property("volume", volume)
    return entry


def setup_weapons():
    rifle_bp = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle"
    rifle = weapon_cdo(rifle_bp + ".BP_ShooterWeapon_Rifle_C")
    rifle.set_editor_property("reload_animation", unreal.load_asset("/Game/Characters/Mannequins/Anims/Rifle/MM_Rifle_Reload"))
    rifle.set_editor_property("dry_fire_animation", unreal.load_asset("/Game/Characters/Mannequins/Anims/Rifle/MM_Rifle_DryFire"))
    rifle.set_editor_property("hide_crosshair_while_aiming", True)
    # iron sights of SKM_Rifle: rear notch at Y 3, front post at Y 33.5, both tops at Z 17 (measured on the mesh)
    set_feel(rifle, {"align_sights_when_aiming": True, "sight_rear": unreal.Vector(0.0, 3.0, 17.0), "sight_front": unreal.Vector(0.0, 33.5, 17.0),
                     "aim_eye_distance": 20.0, "aim_transition_time": 0.22, "aim_transition_dip": 1.4})
    eal.save_asset(rifle_bp, False)
    log("rifle Blueprint set")

    pistol_bp = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Pistol"
    pistol = weapon_cdo(pistol_bp + ".BP_ShooterWeapon_Pistol_C")
    pistol.set_editor_property("reload_animation", unreal.load_asset("/Game/Characters/Mannequins/Anims/Pistol/MM_Pistol_Reload"))
    pistol.set_editor_property("dry_fire_animation", unreal.load_asset("/Game/Characters/Mannequins/Anims/Pistol/MM_Pistol_DryFire"))
    pistol.set_editor_property("hide_crosshair_while_aiming", True)
    # magazine out, magazine in, slide release: timed on the left hand of MM_Pistol_Reload
    pistol.set_editor_property("reload_sounds", [timed(0.12, "SW_Weapon_MagOut", 0.8), timed(0.51, "SW_Weapon_MagIn", 0.9), timed(0.74, "SW_Weapon_BoltRelease", 0.8)])
    # rear notch at Y -0.5, front post at Y 17, tops at Z 12.45 (measured on the mesh). Lighter kick, more muzzle flip
    set_feel(pistol, {"align_sights_when_aiming": True, "sight_rear": unreal.Vector(0.0, -0.5, 12.45), "sight_front": unreal.Vector(0.0, 17.0, 12.5),
                      "aim_eye_distance": 34.0, "aim_transition_time": 0.16, "aim_transition_dip": 0.8,
                      "kick_back": 1.0, "kick_pitch": 3.5, "kick_roll": 1.5, "kick_stiffness": 230.0, "kick_damping": 17.0,
                      "equip_drop": 14.0, "equip_pitch": 25.0})
    eal.save_asset(pistol_bp, False)
    log("pistol Blueprint set")


def check():
    """Reads back what was saved."""
    rifle = weapon_cdo("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle.BP_ShooterWeapon_Rifle_C")
    feel = rifle.get_editor_property("feel_settings")
    log("CHECK rifle reload=%s dryfire=%s sight_rear=%s eye=%s reload_sounds=%d empty=%s attenuation=%s" % (
        rifle.get_editor_property("reload_animation"), rifle.get_editor_property("dry_fire_animation"), feel.get_editor_property("sight_rear"),
        feel.get_editor_property("aim_eye_distance"), len(rifle.get_editor_property("reload_sounds")), rifle.get_editor_property("empty_sound"),
        rifle.get_editor_property("fire_sound_attenuation")))
    for name in ("M_SF_MuzzleFlash", "M_SF_ImpactPuff", "M_SF_BulletHole", "MI_SF_BulletHole_Concrete", "MI_SF_Brass"):
        log("CHECK %s exists=%s" % (name, eal.does_asset_exist(MAT_DIR + "/" + name)))
    for name in ("SW_Weapon_DryFire", "SW_Impact_Metal", "ATT_SF_Gunshot"):
        log("CHECK %s exists=%s" % (name, eal.does_asset_exist(AUDIO_DIR + "/" + name)))
    floor = unreal.load_asset(INDUSTRIAL + "MI_IND_Steel_Dark")
    log("CHECK MI_IND_Steel_Dark phys=%s" % floor.get_editor_property("phys_material"))


def main():
    try:
        build_materials()
        build_audio()
        build_physics()
        eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
        setup_weapons()
        check()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


# SF_IMPORT_LIBRARY=1: the helpers (material graph, instances, weapon defaults) are used by another script, nothing is run
if os.environ.get("SF_IMPORT_LIBRARY") != "1":
    main()

