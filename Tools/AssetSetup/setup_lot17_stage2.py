"""
Lot 17, stages of setup_lot17_assets.py that need the C++ of the lot (imported by it, not run alone):
- abp     : team marker and hidden slot materials, colors of the Quantum variants and of the first person arms, the Anim
            Blueprints that retarget the mannequin onto each skin, the third person traversal layer (ALS), LODs and
            texture limits of the Quantum pack;
- weapons : BP_ShooterWeapon_AKS / _AK47 (children of the rifle: its first person animations and its sockets), the new
            gunshot of the SR96 once checked;
- data    : the balance asset (AK47 / AKS damage, weapon choices of the classes, Elite) and the operators asset, rebuilt
            from the defaults of the C++ classes.
"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
OPS = "/Game/Characters/Operators"
SHARED = OPS + "/Shared"
RIGS = OPS + "/Rigs"
QMAT = OPS + "/Quantum/Materials"
QTEX = "/Game/QuantumCharacter/Textures/"
WEAPONS_BP = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons"


def get_or_create(name, folder, cls, factory):
    path = folder + "/" + name
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    return tools.create_asset(name, folder, cls, factory)


# =====================================================================================================================
# Materials
# =====================================================================================================================

def master_material(name, masked):
    """Same master as setup_lot17_assets.py, plus a desaturation of the base color (recolored variants)"""
    mat = get_or_create(name, SHARED, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)

    def tex(param, path, sampler, x, y):
        n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
        n.set_editor_property("parameter_name", param)
        n.set_editor_property("texture", unreal.load_asset(path))
        n.set_editor_property("sampler_type", sampler)
        return n

    def param(cls, name_, value, x, y):
        n = mel.create_material_expression(mat, cls, x, y)
        n.set_editor_property("parameter_name", name_)
        n.set_editor_property("default_value", value)
        return n

    def op(cls, a, a_out, b, b_out, x, y):
        n = mel.create_material_expression(mat, cls, x, y)
        mel.connect_material_expressions(a, a_out, n, "A")
        mel.connect_material_expressions(b, b_out, n, "B")
        return n

    bc = tex("BaseColorMap", "/Engine/EngineResources/WhiteSquareTexture", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -1000, -300)
    nm = tex("NormalMap", "/Engine/EngineMaterials/DefaultNormal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -800, 500)
    # Lot 22: a masks sampler needs a masks texture as its default, or the masked variant does not compile
    orm = tex("ORMMap", SHARED + "/Textures/T_SF_White_Masks" if unreal.EditorAssetLibrary.does_asset_exist(SHARED + "/Textures/T_SF_White_Masks")
              else "/Engine/EngineResources/WhiteSquareTexture", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -800, 150)
    em = tex("EmissiveMap", "/Engine/EngineResources/Black", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -800, 800)
    tint = param(unreal.MaterialExpressionVectorParameter, "Tint", unreal.LinearColor(1, 1, 1, 1), -700, -100)
    desat_amount = param(unreal.MaterialExpressionScalarParameter, "Desaturate", 0.0, -900, -100)
    desat = mel.create_material_expression(mat, unreal.MaterialExpressionDesaturation, -700, -300)
    mel.connect_material_expressions(bc, "RGB", desat, "")
    mel.connect_material_expressions(desat_amount, "", desat, "Fraction")
    rough_scale = param(unreal.MaterialExpressionScalarParameter, "RoughnessScale", 1.0, -500, 300)
    em_strength = param(unreal.MaterialExpressionScalarParameter, "EmissiveStrength", 0.0, -500, 900)
    base = op(unreal.MaterialExpressionMultiply, desat, "", tint, "", -400, -200)
    rough = op(unreal.MaterialExpressionMultiply, orm, "G", rough_scale, "", -300, 250)
    emis = op(unreal.MaterialExpressionMultiply, em, "RGB", em_strength, "", -300, 850)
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


def team_marker_material():
    """Armbands: flat color, a little emissive so they read in the shade. Parameter Color"""
    mat = get_or_create("M_SF_TeamMarker", SHARED, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    color = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -600, 0)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", unreal.LinearColor(0.35, 0.72, 0.94, 1))
    strength = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -600, 200)
    strength.set_editor_property("parameter_name", "EmissiveStrength")
    strength.set_editor_property("default_value", 0.8)
    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, 150)
    mel.connect_material_expressions(color, "", mul, "A")
    mel.connect_material_expressions(strength, "", mul, "B")
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 300)
    rough.set_editor_property("r", 0.7)
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mel.recompile_material(mat)
    EAL.save_loaded_asset(mat)


def hidden_slot_material():
    """A module the variant doesn't wear: masked out entirely"""
    mat = get_or_create("M_SF_HiddenSlot", SHARED, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    zero = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 0)
    zero.set_editor_property("r", 0.0)
    mel.connect_material_property(zero, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mel.recompile_material(mat)
    EAL.save_loaded_asset(mat)


def mi(name, folder, parent, textures, tint=None, desaturate=0.0):
    m = get_or_create(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(m, parent)
    for p, t in textures.items():
        mel.set_material_instance_texture_parameter_value(m, p, unreal.load_asset(t))
    if tint:
        mel.set_material_instance_vector_parameter_value(m, "Tint", unreal.LinearColor(*tint))
    mel.set_material_instance_scalar_parameter_value(m, "Desaturate", desaturate)
    mel.update_material_instance(m)
    EAL.save_loaded_asset(m)
    return m


def quantum_variants(log):
    pbr = unreal.load_asset(SHARED + "/M_SF_PackedPBR")
    sets = {
        "Vest": {"BaseColorMap": QTEX + "Bulletproof/T_Bulletproof_Bege_BC", "NormalMap": QTEX + "Bulletproof/T_Bulletproof_N", "ORMMap": QTEX + "Bulletproof/T_Bulletproof_ORM"},
        "Cap": {"BaseColorMap": QTEX + "Cap/T_Cap_Bege_BC", "NormalMap": QTEX + "Cap/T_Cap_N", "ORMMap": QTEX + "Cap/T_Cap_ORM"},
        "Shirt": {"BaseColorMap": QTEX + "Shirt_RolledUp/T_Shirt_RolledUp_Blue_BaseColor", "NormalMap": QTEX + "Shirt_RolledUp/T_Shirt_RolledUp_Normal",
                  "ORMMap": QTEX + "Shirt_RolledUp/T_Shirt_RolledUp_OcclusionRoughnessMetallic"},
        "Pants": {"BaseColorMap": QTEX + "Jeans/T_Jeans_Beje_BaseColor", "NormalMap": QTEX + "Jeans/T_Jeans_Normal", "ORMMap": QTEX + "Jeans/T_Jeans_OcclusionRoughnessMetallic"},
        "Drops": {"BaseColorMap": QTEX + "Drops/T_Drops_Tactical_Bege_BC", "NormalMap": QTEX + "Drops/T_Drops_Tactical_N", "ORMMap": QTEX + "Drops/T_Drops_Tactical_ORM"},
        "Holster": {"BaseColorMap": QTEX + "Holster_Hard/T_Holster_Hard_Bege_BC", "NormalMap": QTEX + "Holster_Hard/T_Holster_Hard_N", "ORMMap": QTEX + "Holster_Hard/T_Holster_Hard_ORM"},
    }
    missing = [t for s in sets.values() for t in s.values() if not EAL.does_asset_exist(t)]
    if missing:
        log("quantum textures missing: %s" % missing)
    # recolors: the texture desaturated, then tinted (x2 brightness: the tint of a grey texture darkens it)
    variants = [("Vest_Olive", "Vest", (0.55, 0.6, 0.36)), ("Cap_Olive", "Cap", (0.5, 0.56, 0.33)), ("Shirt_Dark", "Shirt", (0.32, 0.36, 0.3)),
                ("Pants_Khaki", "Pants", (0.95, 0.85, 0.62)), ("Drops_Olive", "Drops", (0.5, 0.56, 0.33)), ("Holster_Olive", "Holster", (0.45, 0.5, 0.3)),
                ("Vest_Grey", "Vest", (0.36, 0.37, 0.39)), ("Shirt_Black", "Shirt", (0.18, 0.18, 0.2)), ("Pants_Dark", "Pants", (0.3, 0.31, 0.34)),
                ("Drops_Grey", "Drops", (0.34, 0.35, 0.37)), ("Holster_Grey", "Holster", (0.3, 0.31, 0.33)), ("Shirt_Sand", "Shirt", (1.0, 0.86, 0.62))]
    for name, base, tint in variants:
        mi("MI_SF_Q_" + name, QMAT, pbr, sets[base], tint=tint + (1.0,), desaturate=1.0)
    log("quantum variants: %d" % len(variants))


def first_person_arms(log):
    """The arms of the first person view take the color of the sleeves and gloves of the outfit (mannequin paint tint)"""
    colors = {"SWAT": (0.02, 0.02, 0.022), "FSB": (0.09, 0.09, 0.07), "Contractor": (0.2, 0.16, 0.1),
              "Recon": (0.11, 0.12, 0.065), "Urban": (0.04, 0.04, 0.045), "Light": (0.24, 0.2, 0.13)}
    body = unreal.load_asset("/Game/Characters/Operators/Materials/MI_SF_Op_Player_Body")
    torso = unreal.load_asset("/Game/Characters/Operators/Materials/MI_SF_Op_Player_Torso")
    for skin, color in colors.items():
        for part, source in (("Body", body), ("Torso", torso)):
            name = "MI_SF_FPArms_%s_%s" % (skin, part)
            path = SHARED + "/" + name
            if not EAL.does_asset_exist(path):
                EAL.duplicate_asset(source.get_path_name().split(".")[0], path)
            m = unreal.load_asset(path)
            mel.set_material_instance_vector_parameter_value(m, "Paint Tint", unreal.LinearColor(*(color + (1.0,))))
            mel.update_material_instance(m)
            EAL.save_loaded_asset(m)
    log("first person arms: %d colors" % len(colors))


# =====================================================================================================================
# Anim Blueprints
# =====================================================================================================================

def anim_blueprint(name, folder, skeleton, parent_class):
    path = folder + "/" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    factory = unreal.AnimBlueprintFactory()
    factory.set_editor_property("target_skeleton", skeleton)
    factory.set_editor_property("parent_class", parent_class)
    return tools.create_asset(name, folder, unreal.AnimBlueprint, factory)


def retarget_blueprints(log, out):
    for key, mesh in (("SWAT", OPS + "/SWAT/SKM_SF_SWAT"), ("FSB", OPS + "/FSB/SKM_SF_FSB"), ("Quantum", "/Game/QuantumCharacter/Mesh/SKM_QuantumCharacter")):
        skeleton = unreal.load_asset(mesh).skeleton
        abp = anim_blueprint("ABP_SF_Retarget_" + key, RIGS, skeleton, unreal.AnimInstance)
        ok = unreal.ShooterAnimationEditorLibrary.setup_retarget_anim_blueprint(abp, unreal.load_asset(RIGS + "/RTG_SF_Manny_To_" + key))
        EAL.save_loaded_asset(abp)
        out["ABP_SF_Retarget_" + key] = ok
        log("ABP_SF_Retarget_%s: %s" % (key, ok))

    manny = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple").skeleton
    abp = anim_blueprint("ABP_SF_TP_Traversal", "/Game/Characters/Traversal", manny, unreal.ShooterTPTraversalAnimInstance)
    ok = unreal.ShooterAnimationEditorLibrary.setup_input_pose_anim_blueprint(abp)
    EAL.save_loaded_asset(abp)
    out["ABP_SF_TP_Traversal"] = ok
    log("ABP_SF_TP_Traversal: %s" % ok)


def optimize_quantum(log, out):
    """The pack has 4K textures and a single LOD: capped to 2K (VRAM of an 8 GB card with ten characters), 3 LODs"""
    capped = 0
    for a in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path("/Game/QuantumCharacter/Textures", recursive=True):
        if str(a.asset_class_path.asset_name) != "Texture2D":
            continue
        t = unreal.load_asset(str(a.package_name))
        if t.get_editor_property("max_texture_size") in (0,) or t.get_editor_property("max_texture_size") > 2048:
            t.set_editor_property("max_texture_size", 2048)
            EAL.save_loaded_asset(t)
            capped += 1
    mesh = unreal.load_asset("/Game/QuantumCharacter/Mesh/SKM_QuantumCharacter")
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    lods = sub.get_lod_count(mesh)
    if lods < 3:
        sub.regenerate_lod(mesh, 3, False, False)
        EAL.save_loaded_asset(mesh)
    out["quantum"] = {"textures_capped": capped, "lods": sub.get_lod_count(mesh)}
    log("quantum: %s" % out["quantum"])


# =====================================================================================================================
# Weapons
# =====================================================================================================================

def timed(ratio, cue, volume=1.0, stop=False):
    e = unreal.ShooterTimedSound()
    e.set_editor_property("time_ratio", ratio)
    e.set_editor_property("sound", cue)
    e.set_editor_property("volume", volume)
    e.set_editor_property("stop_when_interrupted", stop)
    return e


def weapons(log, out):
    rifle_bp = unreal.load_asset(WEAPONS_BP + "/BP_ShooterWeapon_Rifle")
    rifle_class = rifle_bp.generated_class()
    rifle_cdo = unreal.get_default_object(rifle_class)
    rifle_feel = rifle_cdo.get_editor_property("feel_settings")
    out["rifle_feel"] = {k: str(rifle_feel.get_editor_property(k)) for k in ("align_sights_when_aiming", "sight_rear", "sight_front")}

    specs = {
        "AK47": dict(name="AK-47", mag=30, reserve=4, reload=2.6, refire=0.11, equip=0.45, base=0.6, maxs=4.8, per=0.32,
                     rv=0.78, rh=0.34, bias=0.25, aim_rec=0.8, rear=(0.0, 21.0, 13.1), front=(0.0, 59.0, 13.2), kick=(0.95, 1.05)),
        "AKS": dict(name="AKS-74", mag=30, reserve=4, reload=2.4, refire=0.092, equip=0.4, base=0.65, maxs=4.5, per=0.24,
                    rv=0.52, rh=0.3, bias=0.2, aim_rec=0.78, rear=(0.0, 21.0, 13.2), front=(0.0, 60.0, 13.1), kick=(0.8, 0.85)),
    }
    for weapon, spec in specs.items():
        path = WEAPONS_BP + "/BP_ShooterWeapon_" + weapon
        if not EAL.does_asset_exist(path):
            factory = unreal.BlueprintFactory()
            factory.set_editor_property("parent_class", rifle_class)
            tools.create_asset("BP_ShooterWeapon_" + weapon, WEAPONS_BP, unreal.Blueprint, factory)
        bp = unreal.load_asset(path)
        cdo = unreal.get_default_object(bp.generated_class())
        mesh = unreal.load_asset("/Game/Weapons/%s/SKM_SF_%s" % (weapon, weapon))
        for comp in ("first_person_mesh", "third_person_mesh"):
            cdo.get_editor_property(comp).set_editor_property("skeletal_mesh_asset", mesh)
        audio = "/Game/Weapons/%s/Audio/" % weapon
        values = dict(weapon_name=unreal.Text(spec["name"]), magazine_size=spec["mag"], reserve_magazines=spec["reserve"],
                      reload_time=spec["reload"], full_auto=True, refire_rate=spec["refire"], equip_time=spec["equip"],
                      base_spread=spec["base"], max_spread=spec["maxs"], spread_per_shot=spec["per"],
                      recoil_vertical=spec["rv"], recoil_horizontal=spec["rh"], recoil_horizontal_bias=spec["bias"],
                      aiming_recoil_multiplier=spec["aim_rec"], max_range=15000.0,
                      muzzle_socket_name="Muzzle", shell_eject_socket_name="ShellEject",
                      fire_sound=unreal.load_asset(audio + "SCUE_%s_Fire_3P" % weapon),
                      fire_sound_first_person=unreal.load_asset(audio + "SCUE_%s_Fire_FP" % weapon),
                      fire_sound_volume=1.0, fire_sound_attenuation=unreal.load_asset("/Game/Weapons/Shared/Audio/ATT_SF_Gunshot"))
        for key, value in values.items():
            try:
                cdo.set_editor_property(key, value)
            except Exception as e:
                log("%s: %s not set (%s)" % (weapon, key, e))
        feel = cdo.get_editor_property("feel_settings")
        feel.set_editor_property("sight_rear", unreal.Vector(*spec["rear"]))
        feel.set_editor_property("sight_front", unreal.Vector(*spec["front"]))
        try:
            feel.set_editor_property("kick_back", feel.get_editor_property("kick_back") * spec["kick"][0])
            feel.set_editor_property("kick_pitch", feel.get_editor_property("kick_pitch") * spec["kick"][1])
        except Exception:
            pass
        cdo.set_editor_property("feel_settings", feel)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        EAL.save_loaded_asset(bp)
        out[weapon] = {"mesh": mesh.get_path_name(), "fire_fp": values["fire_sound_first_person"].get_path_name() if values["fire_sound_first_person"] else None}
        log("BP_ShooterWeapon_%s ready" % weapon)

    # SR96: the new gunshot, only once its cues are checked (wave imported, length, both cues built)
    wave = unreal.load_asset("/Game/Weapons/SR96/Audio/SW_SF_SR96_Fire_Mono")
    fp = unreal.load_asset("/Game/Weapons/SR96/Audio/SCUE_SR96_Fire_FP_New")
    tp = unreal.load_asset("/Game/Weapons/SR96/Audio/SCUE_SR96_Fire_3P_New")
    checks = {"wave": bool(wave), "duration": round(wave.get_editor_property("duration"), 3) if wave else 0.0,
              "cue_fp": bool(fp) and fp.get_editor_property("duration") > 0.5, "cue_3p": bool(tp) and tp.get_editor_property("duration") > 0.5}
    out["sr96_checks"] = checks
    if all([checks["wave"], checks["duration"] > 0.5, checks["cue_fp"], checks["cue_3p"]]):
        sr = unreal.load_asset(WEAPONS_BP + "/BP_ShooterWeapon_SR96")
        sr_cdo = unreal.get_default_object(sr.generated_class())
        out["sr96_previous"] = [sr_cdo.get_editor_property("fire_sound").get_path_name(), sr_cdo.get_editor_property("fire_sound_first_person").get_path_name()]
        sr_cdo.set_editor_property("fire_sound", tp)
        sr_cdo.set_editor_property("fire_sound_first_person", fp)
        EAL.save_loaded_asset(sr)
        log("SR96: new gunshot in place (previous cues kept: %s)" % out["sr96_previous"])
    else:
        log("SR96: new gunshot NOT applied, checks %s" % checks)


# =====================================================================================================================
# Data
# =====================================================================================================================

def data_assets(log, out):
    for name, cls in (("DA_SF_Balance", unreal.ShooterBalanceData), ("DA_SF_Operators", unreal.ShooterOperatorData)):
        path = "/Game/Variant_Shooter/Data/" + name
        # rebuilt from the defaults of the C++ (new fields: weapon choices, Elite, skins)
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", cls)
        asset = tools.create_asset(name, "/Game/Variant_Shooter/Data", cls, factory)
        EAL.save_loaded_asset(asset)
    bal = unreal.load_asset("/Game/Variant_Shooter/Data/DA_SF_Balance")
    ops = unreal.load_asset("/Game/Variant_Shooter/Data/DA_SF_Operators")
    out["data"] = {"weapons": len(bal.get_editor_property("weapons")), "classes": [len(c.get_editor_property("primary_options")) for c in bal.get_editor_property("classes")],
                   "elite_spot": bal.get_editor_property("elite_bots").get_editor_property("spot_rate"),
                   "skins": [str(s.get_editor_property("id")) for s in ops.get_editor_property("skins")]}
    log("data: %s" % out["data"])


def weapon_icons(log, out):
    """Silhouettes of the AK47 and the AKS (blender_lot17_weapon_icons.py), imported like the Lot 13 icons"""
    data = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ui")
    done = []
    for name in ("T_UI_Weapon_AK47", "T_UI_Weapon_AKS"):
        task = unreal.AssetImportTask()
        task.filename = os.path.join(data, name + ".png")
        task.destination_path = "/Game/UI/Textures/Weapons"
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        tools.import_asset_tasks([task])
        t = EAL.load_asset("/Game/UI/Textures/Weapons/" + name)
        if not t:
            continue
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        t.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        t.set_editor_property("never_stream", True)
        t.set_editor_property("srgb", True)
        EAL.save_loaded_asset(t, only_if_is_dirty=False)
        done.append(name)
    out["icons"] = done
    log("weapon icons: %s" % done)


def run(stage, report, log):
    out = report.setdefault("stage2", {})
    if stage == "abp":
        master_material("M_SF_PackedPBR", False)
        master_material("M_SF_PackedPBR_Masked", True)
        team_marker_material()
        hidden_slot_material()
        quantum_variants(log)
        first_person_arms(log)
        retarget_blueprints(log, out)
        optimize_quantum(log, out)
    elif stage == "weapons":
        weapons(log, out)
    elif stage == "data":
        data_assets(log, out)
    elif stage == "ui":
        weapon_icons(log, out)
