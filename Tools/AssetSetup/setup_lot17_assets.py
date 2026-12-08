"""
Lot 17: operators, AKS / AK47, new gunshots, Unreal side. Run in the full editor (the IK retarget asks for it):

    UnrealEditor.exe StrikeForce.uproject -ExecCmds="py Tools/AssetSetup/setup_lot17_assets.py" (SF_LOT17_STAGE)

Inputs: the working copies of blender_prepare_lot17.py, prepare_lot17_textures.py and blender_prepare_lot17_audio.py
(D:/StrikeForce_Storage/Work/Lot17_Prepared, SF_LOT17_PREPARED). The sources of Docs/ArtDirection are never touched.

Stages (SF_LOT17_STAGE, comma separated, default "import,rig"):
- import : master material M_SF_PackedPBR (+ masked), textures, material instances, the SWAT and FSB skeletal meshes,
           the AKS and AK47 meshes (skeletal, one bone, sockets Muzzle and ShellEject), the gunshot waves and cues;
- rig    : IK Rigs of the SWAT, FSB and Quantum skeletons, IK Retargeters from the UE5 mannequin (the hidden animated
           body of every character) to each of them;
- abp    : (needs the C++ of the lot) the small Anim Blueprints that retarget the mannequin pose onto each skin;
- weapons: the Blueprints BP_ShooterWeapon_AKS / _AK47 (children of the rifle), the new SR96 gunshot;
- data   : the balance asset (weapons, classes with weapon choices, Elite difficulty) and the operators asset.
Writes Saved/Lot17/setup_report.json
"""
import json, os, math, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal

PREP = os.environ.get("SF_LOT17_PREPARED", "D:/StrikeForce_Storage/Work/Lot17_Prepared")
STAGES = [s for s in os.environ.get("SF_LOT17_STAGE", "import,rig").split(",") if s]
EAL = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
REPORT_PATH = unreal.Paths.project_saved_dir() + "Lot17/setup_report.json"
os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
report = json.load(open(REPORT_PATH)) if os.path.isfile(REPORT_PATH) else {}
report["log"] = []

OPS = "/Game/Characters/Operators"
SHARED = OPS + "/Shared"
RIGS = OPS + "/Rigs"
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
QUANTUM = "/Game/QuantumCharacter/Mesh/SKM_QuantumCharacter"


def log(text):
    report["log"].append(str(text))
    unreal.log_warning("[setup_lot17] " + str(text))


def save_report():
    json.dump(report, open(REPORT_PATH, "w"), indent=1, default=str)


def get_or_create(name, folder, cls, factory):
    path = folder + "/" + name
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    return tools.create_asset(name, folder, cls, factory)


# =====================================================================================================================
# Materials
# =====================================================================================================================

def master_material(name, masked):
    """BaseColor x Tint, Normal, ORM (R occlusion, G roughness, B metallic), Emissive x strength. Skeletal and static meshes"""
    mat = get_or_create(name, SHARED, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    white = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    flat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
    black = unreal.load_asset("/Engine/EngineResources/Black")

    def tex(param, texture, sampler, x, y):
        n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
        n.set_editor_property("parameter_name", param)
        n.set_editor_property("texture", texture)
        n.set_editor_property("sampler_type", sampler)
        return n

    def vec(param, value, x, y):
        n = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
        n.set_editor_property("parameter_name", param)
        n.set_editor_property("default_value", value)
        return n

    def scalar(param, value, x, y):
        n = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", param)
        n.set_editor_property("default_value", value)
        return n

    def mul(a, a_out, b, b_out, x, y):
        n = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, x, y)
        mel.connect_material_expressions(a, a_out, n, "A")
        mel.connect_material_expressions(b, b_out, n, "B")
        return n

    bc = tex("BaseColorMap", white, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -800, -300)
    tint = vec("Tint", unreal.LinearColor(1, 1, 1, 1), -800, -100)
    nm = tex("NormalMap", flat, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -800, 500)
    # Lot 22: a masks sampler needs a masks texture as its default, or the masked variant does not compile
    orm = tex("ORMMap", unreal.load_asset(SHARED + "/Textures/T_SF_White_Masks") or white, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -800, 150)
    em = tex("EmissiveMap", black, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -800, 800)
    rough_scale = scalar("RoughnessScale", 1.0, -500, 300)
    em_strength = scalar("EmissiveStrength", 0.0, -500, 900)
    base = mul(bc, "RGB", tint, "", -400, -200)
    rough = mul(orm, "G", rough_scale, "", -300, 250)
    emis = mul(em, "RGB", em_strength, "", -300, 850)
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(nm, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(emis, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if masked:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        mat.set_editor_property("two_sided", True)
        mel.connect_material_property(bc, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mel.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


TEX_INFO = {}


def import_texture(name, folder):
    role = TEX_INFO.get(name, "bc")
    path = folder + "/" + name
    task = unreal.AssetImportTask()
    task.filename = os.path.join(PREP, "textures", name + ".png")
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    t = EAL.load_asset(path)
    if role == "normal":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("srgb", False)
    elif role == "orm":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
    else:
        t.set_editor_property("srgb", True)
    t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER if folder.startswith(OPS) else unreal.TextureGroup.TEXTUREGROUP_WEAPON)
    t.set_editor_property("max_texture_size", 2048)
    EAL.save_loaded_asset(t)
    return t


def material_instance(name, folder, parent, textures, tint=None, emissive=0.0, rough_scale=1.0):
    mi = get_or_create(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for param, t in textures.items():
        if t:
            mel.set_material_instance_texture_parameter_value(mi, param, t)
    if tint:
        mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint))
    mel.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", emissive)
    mel.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", rough_scale)
    mel.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


def texture_set(prefix, folder):
    """{BaseColorMap, NormalMap, ORMMap} of a prepared set, None where missing"""
    out = {}
    for suffix, param in (("BC", "BaseColorMap"), ("N", "NormalMap"), ("ORM", "ORMMap"), ("E", "EmissiveMap")):
        name = "%s_%s" % (prefix, suffix)
        out[param] = import_texture(name, folder) if name in TEX_INFO else None
    return out


# =====================================================================================================================
# Meshes
# =====================================================================================================================

def import_skeletal(fbx, folder, name, rigid=False, uniform_scale=100.0):
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    existing = folder + "/" + name
    if EAL.does_asset_exist(existing):
        # a fresh import: a reimport keeps the options of the first one (scale) and its skeleton
        old = EAL.load_asset(existing)
        skeleton = old.skeleton.get_path_name().split(".")[0] if isinstance(old, unreal.SkeletalMesh) and old.skeleton else None
        old = None
        EAL.delete_asset(existing)
        if skeleton and EAL.does_asset_exist(skeleton):
            EAL.delete_asset(skeleton)
    task = unreal.AssetImportTask()
    task.filename = fbx
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = True
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    ui.import_materials = False
    ui.import_textures = False
    ui.import_animations = False
    ui.create_physics_asset = False
    data = ui.skeletal_mesh_import_data
    # the FBX of Blender (meters, unit scale 1) arrive at 1/100 of their size: scaled back to centimeters
    data.set_editor_property("import_uniform_scale", uniform_scale)
    for prop, value in (("import_morph_targets", False), ("import_meshes_in_bone_hierarchy", True), ("use_t0_as_ref_pose", False)):
        try:
            data.set_editor_property(prop, value)
        except Exception as e:
            log("import option %s: %s" % (prop, e))
    task.options = ui
    tools.import_asset_tasks([task])
    paths = [str(p) for p in task.get_editor_property("imported_object_paths")]
    mesh = EAL.load_asset(folder + "/" + name)
    # the skeleton is a package of its own: the import task only saves the mesh
    if mesh and mesh.skeleton:
        EAL.save_loaded_asset(mesh.skeleton)
    log("imported %s: %s, skeleton %s" % (name, paths, mesh.skeleton.get_path_name() if mesh and mesh.skeleton else None))
    return mesh


def bone_names(mesh):
    pose = unreal.AnimPoseExtensions.get_reference_pose(mesh.skeleton)
    return [str(n) for n in unreal.AnimPoseExtensions.get_bone_names(pose)]


def root_info(mesh):
    pose = unreal.AnimPoseExtensions.get_reference_pose(mesh.skeleton)
    names = unreal.AnimPoseExtensions.get_bone_names(pose)
    out = []
    for n in names[:3]:
        t = unreal.AnimPoseExtensions.get_ref_bone_pose(pose, n, unreal.AnimPoseSpaces.LOCAL)
        out.append([str(n), [round(t.translation.x, 2), round(t.translation.y, 2), round(t.translation.z, 2)], [round(t.scale3d.x, 4), round(t.scale3d.y, 4), round(t.scale3d.z, 4)]])
    return out


def set_slots(mesh, by_slot):
    mats = mesh.materials
    changed = []
    for i, m in enumerate(mats):
        slot = str(m.material_slot_name)
        for key, mi in by_slot.items():
            if slot.lower().startswith(key.lower()):
                m.material_interface = mi
                changed.append(slot)
                break
        mats[i] = m
    mesh.materials = mats
    EAL.save_loaded_asset(mesh)
    return changed


def make_lods(mesh, count):
    try:
        sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
        ok = sub.regenerate_lod(mesh, count, False, False)
        EAL.save_loaded_asset(mesh)
        return "%s (%s)" % (sub.get_lod_count(mesh), ok)
    except Exception as e:
        return "LOD generation failed: %s" % e


def import_operators():
    swat = OPS + "/SWAT"
    fsb = OPS + "/FSB"
    pbr = unreal.load_asset(SHARED + "/M_SF_PackedPBR")
    pbr_masked = unreal.load_asset(SHARED + "/M_SF_PackedPBR_Masked")

    # SWAT: body (black uniform, armor), head gear (helmet, NVG: weak emissive of the tubes), eyelashes
    t_body = texture_set("T_SF_SWAT_Body", swat + "/Textures")
    t_head = texture_set("T_SF_SWAT_HeadGear", swat + "/Textures")
    t_lash = texture_set("T_SF_SWAT_Eyelashes", swat + "/Textures")
    mi = {
        "Body": material_instance("MI_SF_SWAT_Body", swat + "/Materials", pbr, t_body),
        "HeadGear": material_instance("MI_SF_SWAT_HeadGear", swat + "/Materials", pbr, t_head, emissive=0.4),
        "Eyelashes": material_instance("MI_SF_SWAT_Eyelashes", swat + "/Materials", pbr_masked, t_lash),
    }
    mesh = import_skeletal(os.path.join(PREP, "SF_SWAT_Operator.fbx"), swat, "SKM_SF_SWAT", uniform_scale=1.0)
    report["swat"] = {"slots": set_slots(mesh, mi), "bones": len(bone_names(mesh)), "lods": make_lods(mesh, 3), "root": root_info(mesh),
                      "bounds": str(mesh.get_bounds().box_extent)}

    # FSB
    sets = {}
    for short in ("Boots", "Face", "Gloves", "Helmet", "Mask", "NVG", "Pouch", "Uniform", "Patch"):
        sets[short] = texture_set("T_SF_FSB_" + short, fsb + "/Textures")
    eyes = texture_set("T_SF_FSB_Eyes", fsb + "/Textures")
    eyes["ORMMap"] = sets["Face"]["ORMMap"]
    slot_of = {"boots": "Boots", "face": "Face", "gloves": "Gloves", "helmet": "Helmet", "mask": "Mask",
               "night_vis_goggles": "NVG", "pouch": "Pouch", "uniform": "Uniform", "fsb_patch": "Patch"}
    mi = {slot: material_instance("MI_SF_FSB_" + short, fsb + "/Materials", pbr, sets[short]) for slot, short in slot_of.items()}
    mi["eyes"] = material_instance("MI_SF_FSB_Eyes", fsb + "/Materials", pbr, eyes)
    mesh = import_skeletal(os.path.join(PREP, "SF_FSB_Operator.fbx"), fsb, "SKM_SF_FSB", uniform_scale=1.0)
    report["fsb"] = {"slots": set_slots(mesh, mi), "bones": len(bone_names(mesh)), "lods": make_lods(mesh, 3), "root": root_info(mesh),
                     "bounds": str(mesh.get_bounds().box_extent)}


def add_socket(mesh, socket, bone, location, rotation):
    ok = unreal.ShooterAnimationEditorLibrary.add_mesh_socket(mesh, socket, bone, location, rotation)
    EAL.save_loaded_asset(mesh)
    return ok


def import_weapons():
    pbr = unreal.load_asset(SHARED + "/M_SF_PackedPBR")
    prep = json.load(open(os.path.join(PREP, "prepare_report.json")))
    for key, folder, sets, slots in [("SM_SF_AKS", "/Game/Weapons/AKS", {"AKS": "T_SF_AKS_Receiver", "magazine": "T_SF_AKS_Magazine"}, None),
                                     ("SM_SF_AK47", "/Game/Weapons/AK47", {"AK": "T_SF_AK47"}, None)]:
        weapon = key.split("_")[-1]
        mis = {}
        for slot, prefix in sets.items():
            mis[slot] = material_instance("MI_SF_%s_%s" % (weapon, slot.capitalize()), folder + "/Materials", pbr, texture_set(prefix, folder + "/Textures"))
        mesh = import_skeletal(os.path.join(PREP, key + ".fbx"), folder, "SKM_SF_" + weapon, rigid=True, uniform_scale=1.0)
        bones = bone_names(mesh)
        info = prep[key]
        muzzle_y = info["muzzle_y"] * 100.0
        bore = info["bore_above_grip"] * 100.0
        # sockets in the frame of the template rifle: Muzzle on the bore axis at the tip (rotation of the rifle's socket),
        # ShellEject on the right of the receiver above the grip
        add_socket(mesh, "Muzzle", bones[0], unreal.Vector(0.0, muzzle_y, bore), unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0))
        add_socket(mesh, "ShellEject", bones[0], unreal.Vector(1.5, 6.0, bore + 1.0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
        report[weapon] = {"slots": set_slots(mesh, mis), "bones": bones, "bounds": str(mesh.get_bounds().box_extent), "root": root_info(mesh),
                          "muzzle": [0, muzzle_y, bore]}


# =====================================================================================================================
# Sounds
# =====================================================================================================================

CLASS_WEAPONS = "/Game/Audio/Mixes/SC_SF_Weapons"
ATT = "/Game/Audio/Attenuation/"


def import_wave(name, folder):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(PREP, "audio", name + ".wav")
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    wave = EAL.load_asset(folder + "/" + name)
    return wave


def make_cue(folder, name, waves, family, gain=1.0):
    cue = get_or_create(name, folder, unreal.SoundCue, unreal.SoundCueFactoryNew())
    entry = unreal.StrikeForceCueLayer()
    entry.set_editor_property("waves", waves)
    entry.set_editor_property("volume", 1.0)
    volume, pitch = (0.92, 1.0), (0.97, 1.03)
    if family == "other_shot":
        pitch = (0.96, 1.04)
    unreal.StrikeForceAudioEditorLibrary.build_sound_cue(cue, [entry], volume[0], volume[1], pitch[0], pitch[1], False, 0.0, 0.0)
    cue.set_editor_property("sound_class_object", unreal.load_asset(CLASS_WEAPONS))
    cue.set_editor_property("attenuation_settings", unreal.load_asset(ATT + "ATT_SF_Gunshot") if family == "other_shot" else None)
    concurrency = {"own_shot": "CON_SF_GunshotOwn", "other_shot": "CON_SF_GunshotOthers"}[family]
    cue.set_editor_property("concurrency_set", [unreal.load_asset(ATT + concurrency)])
    cue.set_editor_property("volume_multiplier", gain)
    EAL.save_loaded_asset(cue)
    return cue


def import_sounds():
    out = {}
    for weapon, folder in (("AKS", "/Game/Weapons/AKS/Audio"), ("AK47", "/Game/Weapons/AK47/Audio"), ("SR96", "/Game/Weapons/SR96/Audio")):
        stereo = import_wave("SW_SF_%s_Fire_Stereo" % weapon, folder)
        mono = import_wave("SW_SF_%s_Fire_Mono" % weapon, folder)
        out[weapon] = {"stereo": stereo.get_path_name() if stereo else None, "mono": mono.get_path_name() if mono else None,
                       "duration": round(stereo.get_editor_property("duration"), 3) if stereo else None,
                       "channels": [stereo.get_editor_property("num_channels") if stereo else None, mono.get_editor_property("num_channels") if mono else None]}
        if not stereo or not mono:
            log("sound import FAILED for %s" % weapon)
            continue
        # the gains bring the three sources to the loudness of the existing gunshots (Lot 9 mix): FP 0.5 like the SMG/SR96
        # attack loudness of the sources (RMS of the first 150 ms): AKS 0.75 (very compressed), SR96 0.32, AK47 0.15 after
        # normalization: the gains bring them near the existing gunshots (SMG, SR96 at 0.5 in first person)
        gain_fp = {"AKS": 0.42, "AK47": 1.6, "SR96": 0.55}[weapon]
        gain_3p = {"AKS": 0.8, "AK47": 1.5, "SR96": 0.9}[weapon]
        # the SR96 keeps its current cues until the weapons stage swaps them (checked first)
        suffix = "_New" if weapon == "SR96" else ""
        make_cue(folder, "SCUE_%s_Fire_FP%s" % (weapon, suffix), [stereo], "own_shot", gain_fp)
        make_cue(folder, "SCUE_%s_Fire_3P%s" % (weapon, suffix), [mono], "other_shot", gain_3p)
    report["sounds"] = out


# =====================================================================================================================
# Retargeting: the hidden mannequin body animates, each skin follows it
# =====================================================================================================================

def make_rig(name, mesh_path):
    path = "%s/%s" % (RIGS, name)
    rig = unreal.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, RIGS, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    controller = unreal.IKRigController.get_controller(rig)
    controller.set_skeletal_mesh(unreal.load_asset(mesh_path))
    controller.apply_auto_generated_retarget_definition()
    if controller.get_num_solvers() == 0:
        controller.apply_auto_fbik()
    EAL.save_loaded_asset(rig)
    chains = []
    try:
        chains = [str(c.chain_name) for c in controller.get_retarget_chains()]
    except Exception:
        pass
    return rig, chains


def make_retargeter(name, source_rig, target_rig):
    path = "%s/%s" % (RIGS, name)
    retargeter = unreal.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, RIGS, unreal.IKRetargeter, unreal.IKRetargetFactory())
    controller = unreal.IKRetargeterController.get_controller(retargeter)
    controller.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, source_rig)
    controller.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, target_rig)
    controller.remove_all_ops()
    controller.add_default_ops()
    controller.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    # the rest poses differ (mannequin A pose, operators holding a rifle): the target retarget pose is aligned on the source
    controller.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET)
    ops = []
    for index in range(controller.get_num_retarget_ops()):
        settings = controller.get_op_controller(index).get_settings()
        ops.append(type(settings).__name__)
    EAL.save_loaded_asset(retargeter)
    return retargeter, ops


def rigs():
    manny_rig, manny_chains = make_rig("IK_SF_Manny_TP", MANNY)
    out = {"manny_chains": manny_chains}
    for key, mesh in (("SWAT", OPS + "/SWAT/SKM_SF_SWAT"), ("FSB", OPS + "/FSB/SKM_SF_FSB"), ("Quantum", QUANTUM)):
        if not EAL.does_asset_exist(mesh):
            log("rig: missing " + mesh)
            continue
        rig, chains = make_rig("IK_SF_" + key, mesh)
        rtg, ops = make_retargeter("RTG_SF_Manny_To_" + key, manny_rig, rig)
        out[key] = {"chains": chains, "ops": ops}
    report["rigs"] = out


# =====================================================================================================================

def main():
    global TEX_INFO
    tj = os.path.join(PREP, "textures", "textures.json")
    TEX_INFO = json.load(open(tj)) if os.path.isfile(tj) else {}
    for stage in STAGES:
        log("stage " + stage)
        try:
            if stage == "import":
                only = os.environ.get("SF_LOT17_IMPORT", "operators,weapons,sounds").split(",")
                master_material("M_SF_PackedPBR", False)
                master_material("M_SF_PackedPBR_Masked", True)
                if "operators" in only:
                    import_operators()
                if "weapons" in only:
                    import_weapons()
                if "sounds" in only:
                    import_sounds()
            elif stage == "rig":
                rigs()
            elif stage in ("abp", "weapons", "data", "ui"):
                import setup_lot17_stage2
                setup_lot17_stage2.run(stage, report, log)
        except Exception as e:
            import traceback
            log("stage %s FAILED: %s" % (stage, traceback.format_exc()))
        save_report()
    log("done %s" % STAGES)
    save_report()


main()
if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
    unreal.SystemLibrary.quit_editor()
