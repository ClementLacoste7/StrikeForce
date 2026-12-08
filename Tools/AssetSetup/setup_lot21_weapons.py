# Strike Force - Lot 21: presentation of the weapons in first person. Run in the full editor (Tools/Automation/run_editor.ps1).
#
#   pose        per weapon: place of the weapon at the hip (further from the eye, lower, to the right, slightly canted),
#               share of that place kept while sprinting, field of view of the first person primitives
#   materials   SMG and SR-S96: the pack materials tuned so that black polymer and metal read under the lights of the weapon;
#               M_SF_ScopeBody, the material of the scope with a dark coated glass where its color map has red discs
#               M_SF_ScopeView, the post process material of the scope view (the view around the lens blurred and darkened);
#               darker, smoother finishes for the rifle and the pistol of the template
#   arms        M_SF_FPArms, material of the first person arms: cloth sleeves in the color of the outfit, dark gloves, a cuff
#               at the wrist (found in the reference pose of the mesh); the instances of the six outfits use it
#
# Environment: SF_REPORT (report file), SF_STAGES (stages to run, default all), SF_LOT21_TEXTURES (folder of the PNG files
# written by make_lot21_textures.py)
import math
import os
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["SF_IMPORT_LIBRARY"] = "1"
from setup_weapon_feel_assets import Graph, lc, load_or_create, weapon_cdo, set_feel

REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "Lot21", "weapons_setup.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "pose,materials,arms").split(",") if s]
TEX_SRC = os.environ.get("SF_LOT21_TEXTURES", "D:/StrikeForce_Storage/Work/Lot21/textures")

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
WEAPONS = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
SHARED = "/Game/Characters/Operators/Shared"
SR96_PACK = "/Game/Weapons/SR96/Pack"
SR96_MATERIALS = "/Game/Weapons/SR96/Materials"
MANNY_TEXTURES = "/Game/Characters/Mannequins/Textures/Manny"
SAMPLER = unreal.MaterialSamplerType
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot21Weapons] " + str(text))


def find_asset(name, class_name):
    """Package path of the asset of that name (the packs keep their own folders)"""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    for data in registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", class_name), True):
        if str(data.asset_name) == name:
            return str(data.package_name)
    return None


# =====================================================================================================================
# Place of the weapon at the hip
# =====================================================================================================================

# hip: forward, right, up in cm (camera space), then pitch, yaw, roll in degrees; fov: field of view of the arms and of the
# weapon (0 keeps the one of the camera, 70). Measured in game with the part "wvtune" of Tools/Tests/lot19_probe.py: the
# weapons of the template hold the left arm level 14 cm under the eye, the whole rig goes down by 11 cm to take it out of
# the view; the weapons animated by their pack are already held low. sprint: share of that place kept while sprinting (the
# sprint pose of the template weapons lowers them on its own: with the whole hip place on top they left the screen)
POSES = {
    "Rifle": {"hip": (16.0, 4.0, -11.0), "turn": (2.0, -2.0, -3.0), "fov": 0.0, "sprint": 0.25},
    # sprint_lift: the sprint animation of the arms carries these two weapons under the screen; 8 cm up, they lie across the
    # bottom of the view like the rifle (5 cm showed a sliver, 14 cm filled the right half of the screen)
    "AK47": {"hip": (10.0, 3.0, -10.0), "turn": (0.0, -1.0, -3.0), "fov": 0.0, "sprint": 0.25, "sprint_lift": (0.0, 0.0, 8.0)},
    "AKS": {"hip": (10.0, 3.0, -10.0), "turn": (0.0, -1.0, -3.0), "fov": 0.0, "sprint": 0.25, "sprint_lift": (0.0, 0.0, 8.0)},
    "Pistol": {"hip": (12.0, 4.0, -8.0), "turn": (2.0, -2.0, -3.0), "fov": 0.0, "sprint": 0.5},
    "SMG": {"hip": (10.0, 4.0, -5.0), "turn": (1.5, -2.0, -3.0), "fov": 75.0, "sprint": 1.0},
    "SR96": {"hip": (22.0, 5.0, -8.5), "turn": (2.0, -2.0, -3.0), "fov": 70.0, "sprint": 1.0},
}


def setup_pose():
    for name, pose in POSES.items():
        path = WEAPONS + name
        cdo = weapon_cdo(path + ".BP_ShooterWeapon_" + name + "_C")
        x, y, z = pose["hip"]
        pitch, yaw, roll = pose["turn"]
        lift = pose.get("sprint_lift", (0.0, 0.0, 0.0))
        set_feel(cdo, {"hip_location": unreal.Vector(x, y, z), "hip_rotation": unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll),
                       "hip_sprint_share": pose["sprint"], "animated_sprint_location": unreal.Vector(*lift)})
        cdo.set_editor_property("first_person_field_of_view", pose["fov"])
        eal.save_asset(path, False)
        log("weapon %s: hip %s, turn %s, field of view %.0f, sprint share %.2f, sprint lift %s" % (name, pose["hip"], pose["turn"], pose["fov"], pose["sprint"], lift))


# =====================================================================================================================
# Material graph helpers
# =====================================================================================================================

def sat(g, a):
    return g.single(unreal.MaterialExpressionSaturate, a)


def lerp(g, a, b, alpha):
    node = g.node(unreal.MaterialExpressionLinearInterpolate)
    g.link(a, node, "A")
    g.link(b, node, "B")
    g.link(alpha, node, "Alpha")
    return node


def lerp_c(g, a, b, alpha):
    """Blend between two constants"""
    node = g.node(unreal.MaterialExpressionLinearInterpolate, const_a=a, const_b=b)
    g.link(alpha, node, "Alpha")
    return node


def maximum(g, a, b):
    return g.op(unreal.MaterialExpressionMax, a, b)


def texture(g, name, asset, sampler):
    return g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name=name, texture=asset, sampler_type=sampler)


def fresh_material(name, folder):
    """The material, emptied when it already exists: its graph is rebuilt on every run"""
    mat, created = load_or_create(folder, name, unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        # one call leaves part of a large graph behind: repeated until the graph is empty
        for _ in range(12):
            if mel.get_num_material_expressions(mat) == 0:
                break
            mel.delete_all_material_expressions(mat)
    return mat


def finish_material(mat, skeletal=True):
    # without this usage the engine draws the default material on a skeletal mesh in game
    if skeletal:
        mel.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material %s built" % mat.get_name())
    return mat


def instance(folder, name, parent, scalars=None, vectors=None, textures=None, clear=False):
    mi, created = load_or_create(folder, name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    if clear and not created:
        mel.clear_all_material_instance_parameters(mi)
    mel.set_material_instance_parent(mi, parent)
    for key, value in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, key, value)
    for key, value in (vectors or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, key, value)
    for key, value in (textures or {}).items():
        mel.set_material_instance_texture_parameter_value(mi, key, value)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
    return mi


# =====================================================================================================================
# Materials of the SMG and of the SR-S96
# =====================================================================================================================

# pack instances of the SMG: the black polymer is lifted to charcoal and made a little smoother, so that the key light of
# the weapon draws its faces (values compared in game, part "wvlook" of the probe)
SMG_TUNING = {"Colour Brightness": 1.6, "Roughness Brightness": 0.85}

# SR-S96: a matte anodized finish (the pack value blew the top of the turrets out under the key light)
SR96_ROUGHNESS = 1.3


def build_scope_material():
    """The material of the pack for the scope, with a glass: the color map marks both lenses with red discs"""
    bc_map = unreal.load_asset(find_asset("T_Sight_4_BC", "Texture2D"))
    orm_map = unreal.load_asset(find_asset("T_Sight_4_AO_MT_R", "Texture2D"))
    normal_map = unreal.load_asset(find_asset("T_Sight_4_N", "Texture2D"))
    mat = fresh_material("M_SF_ScopeBody", SR96_MATERIALS)
    g = Graph(mat)
    bc = texture(g, "BC", bc_map, SAMPLER.SAMPLERTYPE_COLOR)
    orm = texture(g, "AO_MT_R", orm_map, SAMPLER.SAMPLERTYPE_LINEAR_COLOR)
    nrm = texture(g, "Normal", normal_map, SAMPLER.SAMPLERTYPE_NORMAL)
    # glass: where red stands out of the grey of the body
    lens = sat(g, g.mul_c(g.sub(g.mask(bc, "r"), g.mask(bc, "g")), 4.0))
    # a coated lens seen from outside: nearly black facing the eye, a violet sheen at grazing angles
    fresnel = g.node(unreal.MaterialExpressionFresnel, exponent=2.5, base_reflect_fraction=0.02)
    glass = lerp(g, g.vector("LensColor", lc(0.010, 0.012, 0.018)), g.vector("LensCoating", lc(0.20, 0.10, 0.32)), fresnel)
    # body: the light markings of the color map (caps of the turrets) are brought down, a white cap drew the eye
    body = g.node(unreal.MaterialExpressionPower)
    g.link(bc, body, "Base")
    g.link(g.scalar("BodyGamma", 1.5), body, "Exp")
    g.output(lerp(g, body, glass, lens), unreal.MaterialProperty.MP_BASE_COLOR)
    g.output(lerp(g, g.mul(g.scalar("Metalness_Power", 1.0), g.mask(orm, "g")), g.scalar("LensMetallic", 1.0), lens), unreal.MaterialProperty.MP_METALLIC)
    g.output(lerp(g, g.mul(g.scalar("Roughness_Power", 1.0), g.mask(orm, "b")), g.scalar("LensRoughness", 0.07), lens), unreal.MaterialProperty.MP_ROUGHNESS)
    g.output(lerp(g, nrm, g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(0.0, 0.0, 1.0)), lens), unreal.MaterialProperty.MP_NORMAL)
    g.output(g.mask(orm, "r"), unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finish_material(mat), {"BC": bc_map, "AO_MT_R": orm_map, "Normal": normal_map}


def build_scope_view_material():
    """Post process of the scope view: sharp inside the lens (a disc at the center of the screen), blurred and darkened around"""
    mat = fresh_material("M_SF_ScopeView", "/Game/Weapons/Shared/Materials")
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    for name in ("BL_SCENE_COLOR_AFTER_TONEMAPPING", "BL_AFTER_TONEMAPPING"):
        if hasattr(unreal.BlendableLocation, name):
            mat.set_editor_property("blendable_location", getattr(unreal.BlendableLocation, name))
            break
    g = Graph(mat)
    uv = g.node(unreal.MaterialExpressionScreenPosition)
    size = g.node(unreal.MaterialExpressionViewSize)
    aspect = g.op(unreal.MaterialExpressionDivide, g.mask(size, "r"), g.mask(size, "g"))
    centered = g.sub_c(uv, 0.5)

    def pair(x, y):
        node = g.node(unreal.MaterialExpressionAppendVector)
        g.link(x, node, "A")
        g.link(y, node, "B")
        return node

    # distance to the center of the screen, in screen heights
    radius = g.single(unreal.MaterialExpressionLength, pair(g.mul(g.mask(centered, "r"), aspect), g.mask(centered, "g")))
    outside = sat(g, g.op(unreal.MaterialExpressionDivide, g.sub(radius, g.scalar("LensRadius", 0.48)), g.scalar("Feather", 0.012)))
    blur = g.scalar("BlurRadius", 0.012)

    def tap(dx, dy):
        node = g.node(unreal.MaterialExpressionSceneTexture, scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
        if dx or dy:
            # the offset is given in screen heights: the horizontal one is brought back to a share of the width
            offset = pair(g.op(unreal.MaterialExpressionDivide, g.mul_c(blur, dx), aspect), g.mul_c(blur, dy))
            g.link(g.add(uv, offset), node, "UVs")
        return g.single(unreal.MaterialExpressionComponentMask, node, r=True, g=True, b=True, a=False)

    sharp = tap(0.0, 0.0)
    total = sharp
    count = 1
    for ring, steps, shift in ((1.0, 8, 0.0), (0.5, 8, 22.5)):
        for index in range(steps):
            angle = math.radians(shift + index * 360.0 / steps)
            total = g.add(total, tap(ring * math.cos(angle), ring * math.sin(angle)))
            count += 1
    blurred = g.mul(g.mul_c(total, 1.0 / count), g.scalar("Darken", 0.32))
    g.output(lerp(g, sharp, blurred, outside), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish_material(mat, skeletal=False)


# finishes of the two weapons of the template (compared in game, part "wvlook" of the probe): dark gunmetal instead of the
# light grey of their textures
RIFLE_FINISH = {"scalars": {"RoughOnLight": 0.5, "RoughOnDark": 0.3, "MetalOnDark": 0.85}, "vectors": {"Tint": (0.032, 0.032, 0.036)}}
PISTOL_FINISH = {"scalars": {"Roughness_Min": 0.3, "Roughness_Max": 0.7}, "vectors": {"Team.WeaponTint": (0.02, 0.02, 0.023)}}


def setup_materials():
    build_scope_view_material()
    for name, finish in (("MI_SF_Rifle_Finish", RIFLE_FINISH), ("MI_Weapon_Pistol", PISTOL_FINISH)):
        mi = unreal.load_asset(find_asset(name, "MaterialInstanceConstant"))
        for key, value in finish["scalars"].items():
            mel.set_material_instance_scalar_parameter_value(mi, key, value)
        for key, value in finish["vectors"].items():
            mel.set_material_instance_vector_parameter_value(mi, key, lc(*value))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi, False)
        log("%s: %s" % (name, finish))

    # SMG: both instances of the pack, and the iron sights, which used the master directly
    tuned = []
    for name in ("MI_MP7A1_A", "MI_MP7A1_B"):
        mi = unreal.load_asset(find_asset(name, "MaterialInstanceConstant"))
        for key, value in SMG_TUNING.items():
            mel.set_material_instance_scalar_parameter_value(mi, key, value)
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi, False)
        tuned.append(mi)
    sights = unreal.load_asset(find_asset("GermanSMG_Ironsights", "StaticMesh"))
    if sights:
        sights.set_material(0, tuned[0])
        eal.save_loaded_asset(sights, False)
    log("SMG: %s on MI_MP7A1_A, MI_MP7A1_B and the iron sights" % SMG_TUNING)

    # SR-S96: matte body, scope with a glass
    body = unreal.load_asset(find_asset("MI_SR_S96_P", "MaterialInstanceConstant"))
    mel.set_material_instance_scalar_parameter_value(body, "Roughness_Power", SR96_ROUGHNESS)
    mel.update_material_instance(body)
    eal.save_loaded_asset(body, False)
    scope_master, maps = build_scope_material()
    scope = instance(SR96_MATERIALS, "MI_SF_SR96_Scope", scope_master, scalars={"Roughness_Power": SR96_ROUGHNESS, "Metalness_Power": 1.0}, textures=maps)
    mesh = unreal.load_asset(find_asset("SK_SR_96", "SkeletalMesh"))
    # the slots are read as copies: the changed one is written back into the list
    slots = list(mesh.get_editor_property("materials"))
    changed = []
    for index, slot in enumerate(slots):
        if str(slot.get_editor_property("material_slot_name")) == "sightattachment":
            slot.set_editor_property("material_interface", scope)
            slots[index] = slot
            changed.append(str(slot.get_editor_property("material_slot_name")))
    mesh.set_editor_property("materials", slots)
    eal.save_loaded_asset(mesh, False)
    after = [m.get_editor_property("material_interface").get_name() for m in mesh.get_editor_property("materials")]
    log("SR96 mesh materials now: %s" % after)
    log("SR96: roughness x%.1f, scope material on slots %s of %s" % (SR96_ROUGHNESS, changed, mesh.get_name()))


# =====================================================================================================================
# First person arms
# =====================================================================================================================

# sleeves keep the color of each outfit (Lot 17); gloves are plain and dark, their plates a shade apart
ARMS = {
    "SWAT": {"sleeve": (0.020, 0.020, 0.022), "glove": (0.012, 0.012, 0.013), "plate": (0.022, 0.022, 0.024)},
    "FSB": {"sleeve": (0.090, 0.090, 0.070), "glove": (0.016, 0.016, 0.015), "plate": (0.030, 0.030, 0.027)},
    "Contractor": {"sleeve": (0.200, 0.160, 0.100), "glove": (0.045, 0.036, 0.026), "plate": (0.070, 0.056, 0.040)},
    "Recon": {"sleeve": (0.110, 0.120, 0.065), "glove": (0.022, 0.024, 0.018), "plate": (0.038, 0.042, 0.030)},
    "Urban": {"sleeve": (0.040, 0.040, 0.045), "glove": (0.013, 0.013, 0.014), "plate": (0.026, 0.026, 0.028)},
    "Light": {"sleeve": (0.240, 0.200, 0.130), "glove": (0.050, 0.040, 0.028), "plate": (0.075, 0.060, 0.042)},
}


def import_texture(name, srgb, compression):
    path = "/Game/Characters/Operators/Shared/Textures/" + name
    source = os.path.join(TEX_SRC, name + ".png")
    if not os.path.exists(source):
        log("ERROR missing texture file %s (run make_lot21_textures.py)" % source)
        return None
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", source)
    task.set_editor_property("destination_path", "/Game/Characters/Operators/Shared/Textures")
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    tools.import_asset_tasks([task])
    tex = eal.load_asset(path)
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER_NORMAL_MAP if not srgb else unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
    eal.save_loaded_asset(tex, False)
    return tex


def reference_wrists():
    """Wrist and direction of each forearm in the reference pose of the mannequin, in the space of its mesh"""
    mesh = unreal.load_asset(find_asset("SKM_Manny_Simple", "SkeletalMesh"))
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    out = {}
    try:
        comp = actor.skeletal_mesh_component
        comp.set_skinned_asset_and_update(mesh)
        for side in ("l", "r"):
            hand = comp.get_socket_transform("hand_" + side, unreal.RelativeTransformSpace.RTS_COMPONENT).translation
            elbow = comp.get_socket_transform("lowerarm_" + side, unreal.RelativeTransformSpace.RTS_COMPONENT).translation
            d = hand - elbow
            length = d.length()
            out[side] = ((hand.x, hand.y, hand.z), (d.x / length, d.y / length, d.z / length), length)
    finally:
        actor.destroy_actor()
    return out


def build_arms_material(fabric, wrists):
    base_map = unreal.load_asset(MANNY_TEXTURES + "/T_Manny_01_D")
    normal_map = unreal.load_asset(MANNY_TEXTURES + "/T_Manny_01_BN")
    mat = fresh_material("M_SF_FPArms", SHARED)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    g = Graph(mat)
    base = texture(g, "Base Texture", base_map, SAMPLER.SAMPLERTYPE_COLOR)
    baked = texture(g, "BNormal", normal_map, SAMPLER.SAMPLERTYPE_NORMAL)
    # plates: the light shells of the mannequin texture (1), its dark weave between them (0)
    plate = sat(g, g.mul_c(g.sub_c(g.mask(base, "g"), 0.3), 4.0))

    # hands: what lies past the wrist in the reference pose of the mesh, found per vertex
    position = g.node(unreal.MaterialExpressionPreSkinnedPosition)
    hands, cuffs = None, None
    for side, name in (("l", "Left"), ("r", "Right")):
        wrist, direction, _ = wrists[side]
        relative = g.sub(position, g.vector("Wrist" + name, lc(*wrist)))
        along = g.node(unreal.MaterialExpressionDotProduct)
        g.link(relative, along, "A")
        g.link(g.vector("Forearm" + name, lc(*direction)), along, "B")
        # within 32 cm of the wrist only: the plane of the wrist also cuts the legs
        near = sat(g, g.mul_c(g.sub(g.const(32.0), g.single(unreal.MaterialExpressionLength, relative)), 0.25))
        hand = g.mul(sat(g, g.add_c(g.mul_c(along, 0.5), 0.5)), near)
        # cuff: a band of 4 cm ending at the wrist
        cuff = g.mul(sat(g, g.sub(g.const(1.0), g.mul_c(g.single(unreal.MaterialExpressionAbs, g.add_c(along, 2.5)), 0.4))), near)
        hands = hand if hands is None else maximum(g, hands, hand)
        cuffs = cuff if cuffs is None else maximum(g, cuffs, cuff)
    hand = g.single(unreal.MaterialExpressionVertexInterpolator, hands)
    cuff = g.single(unreal.MaterialExpressionVertexInterpolator, cuffs)

    # colors: the sleeve a little darker in the seams and at the cuff, the glove with its plates a shade apart
    sleeve = g.mul(g.mul(g.vector("SleeveColor", lc(0.055, 0.07, 0.05)), lerp_c(g, 0.8, 1.0, plate)), lerp_c(g, 1.0, 0.6, cuff))
    glove = lerp(g, g.vector("GloveColor", lc(0.02, 0.02, 0.021)), g.vector("GlovePlateColor", lc(0.035, 0.035, 0.036)), plate)
    g.output(lerp(g, sleeve, glove, hand), unreal.MaterialProperty.MP_BASE_COLOR)
    # cloth: rough, with little specular; the plates of the glove a little smoother
    glove_rough = lerp(g, g.scalar("GloveRoughness", 0.82), g.scalar("GlovePlateRoughness", 0.6), plate)
    g.output(lerp(g, g.scalar("SleeveRoughness", 0.9), glove_rough, hand), unreal.MaterialProperty.MP_ROUGHNESS)
    g.output(lerp_c(g, 0.25, 0.4, g.mul(hand, plate)), unreal.MaterialProperty.MP_SPECULAR)
    # normal: the baked plates of the mannequin are flattened on the sleeves, the weave of the cloth is added everywhere but
    # on the plates of the glove
    flat = g.node(unreal.MaterialExpressionConstant3Vector, constant=lc(0.0, 0.0, 1.0))
    flatten = lerp(g, g.scalar("SleeveFlatten", 0.65), g.const(0.0), hand)
    shape = lerp(g, baked, flat, flatten)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, u_tiling=1.0, v_tiling=1.0)
    weave_uv = g.mul(uv, g.scalar("WeaveTiling", 28.0))
    weave = g.node(unreal.MaterialExpressionTextureSample, texture=fabric, sampler_type=SAMPLER.SAMPLERTYPE_NORMAL)
    g.link(weave_uv, weave, "UVs")
    strength = g.mul(g.scalar("WeaveStrength", 0.8), lerp(g, g.const(1.0), lerp_c(g, 0.8, 0.12, plate), hand))
    detail = g.mul(g.sub(weave, flat), strength)
    g.output(g.single(unreal.MaterialExpressionNormalize, g.add(shape, detail)), unreal.MaterialProperty.MP_NORMAL)
    # cutout around the camera in first person, as the mannequin material does: nothing of the body near the eye is drawn
    camera_relative = g.node(unreal.MaterialExpressionWorldPosition, world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)
    outside = g.single(unreal.MaterialExpressionSign, g.sub(g.single(unreal.MaterialExpressionLength, camera_relative), g.scalar("Head Cutout", 16.407)))
    mask = g.node(unreal.MaterialExpressionLinearInterpolate, const_a=1.0)
    g.link(outside, mask, "B")
    g.link(g.node(unreal.MaterialExpressionIsFirstPerson), mask, "Alpha")
    g.output(mask, unreal.MaterialProperty.MP_OPACITY_MASK)
    return finish_material(mat)


def setup_arms():
    fabric = import_texture("T_SF_Fabric_N", False, unreal.TextureCompressionSettings.TC_NORMALMAP)
    if fabric is None:
        return
    wrists = reference_wrists()
    for side, (wrist, direction, length) in wrists.items():
        log("reference pose, %s wrist at (%.1f, %.1f, %.1f), forearm along (%.2f, %.2f, %.2f), %.1f cm long" % ((side,) + wrist + direction + (length,)))
    master = build_arms_material(fabric, wrists)
    slots = {"Body": ("T_Manny_01_D", "T_Manny_01_BN"), "Torso": ("T_Manny_02_D", "T_Manny_02_BN")}
    for skin, colors in ARMS.items():
        for part, (base_name, normal_name) in slots.items():
            instance(SHARED, "MI_SF_FPArms_%s_%s" % (skin, part), master, clear=True,
                     vectors={"SleeveColor": lc(*colors["sleeve"]), "GloveColor": lc(*colors["glove"]), "GlovePlateColor": lc(*colors["plate"])},
                     textures={"Base Texture": unreal.load_asset(MANNY_TEXTURES + "/" + base_name), "BNormal": unreal.load_asset(MANNY_TEXTURES + "/" + normal_name)})
    log("first person arms: %d outfits on M_SF_FPArms" % len(ARMS))


# =====================================================================================================================

def check():
    for name in POSES:
        cdo = weapon_cdo(WEAPONS + name + ".BP_ShooterWeapon_" + name + "_C")
        fs = cdo.get_editor_property("feel_settings")
        loc = fs.get_editor_property("hip_location")
        rot = fs.get_editor_property("hip_rotation")
        log("CHECK %s hip (%.1f, %.1f, %.1f) turn (%.1f, %.1f, %.1f) fov %.0f sprint share %.2f" % (
            name, loc.x, loc.y, loc.z, rot.pitch, rot.yaw, rot.roll, cdo.get_editor_property("first_person_field_of_view"), fs.get_editor_property("hip_sprint_share")))
    for path in ("/Game/Weapons/Shared/Materials/M_SF_ScopeView", SR96_MATERIALS + "/M_SF_ScopeBody", SR96_MATERIALS + "/MI_SF_SR96_Scope", SHARED + "/M_SF_FPArms", SHARED + "/Textures/T_SF_Fabric_N"):
        log("CHECK %s exists=%s" % (path, eal.does_asset_exist(path)))
    for skin in ARMS:
        mi = eal.load_asset(SHARED + "/MI_SF_FPArms_%s_Body" % skin)
        parent = mi.get_editor_property("parent") if mi else None
        log("CHECK MI_SF_FPArms_%s_Body parent=%s" % (skin, parent.get_name() if parent else None))


def main():
    try:
        if "pose" in STAGES:
            setup_pose()
        if "materials" in STAGES:
            setup_materials()
        if "arms" in STAGES:
            setup_arms()
        check()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


# run once the editor ticks, then quit when asked to
runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
