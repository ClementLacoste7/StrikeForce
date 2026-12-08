"""
Lot 25: the content of doubtful origin out of the distributed game. Editor commandlet:

    powershell -File Tools/Automation/run_commandlet.ps1 -Script "<absolute path>/Tools/AssetSetup/setup_lot25_assets.py" -Lot Lot25

Environment: SF_LOT25_AUDIO (folder of Tools/Audio/synth_lot25_sounds.py, default D:/StrikeForce_Storage/Work/Lot25/audio),
SF_LOT25_STAGES (comma list, default all), SF_LOT25_REPORT (JSON report, default Saved/Lot25/setup_lot25.json).

Stages:
    waves     the synthesized waves imported next to the waves they replace (sound class, loop, volume, pitch, attenuation
              and submix copied from them), the radio signals of the announcer (/Game/Audio/Announcer/SW_SF_Radio_<Line>),
              the menu music (/Game/Audio/Music/SW_SF_Music_Menu) and the two shots of the SR96 (/Game/Weapons/SR96/Audio)
    cues      every sound cue of /Game: its waves of doubtful origin swapped in place for the new ones
              (UStrikeForceAudioEditorLibrary::ReplaceCueWaves keeps the layers, the crossfades and the volumes)
    purge     every sound cue of /Game: the wave players left inside it by an earlier graph moved out of the package
              (UStrikeForceAudioEditorLibrary::PurgeOrphanCueNodes): they played nothing but kept the old waves referenced
    bullet    SM_SF_Bullet, the round of the projectiles, made with Geometry Script at the size of the 9mm Luger bullet it
              replaces (tip toward +X, centered), in MI_SF_Brass
    data      DA_SF_Balance without the AK47 and the AKS, DA_SF_Operators without the SWAT skin (default skin Recon)
    label     PAL_SF_Excluded (/Game/Publish), a primary asset label with the NeverCook rule on every asset of category 4 of
              Docs/licenses/assets.csv and on the assets that only serve them: the cooker leaves them out of the package even
              in the folders that are always cooked
    verify    no cue left with a wave of the label, the data assets and the projectile Blueprints checked
"""
import csv
import json
import os
import traceback

import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
AUDIO = os.environ.get("SF_LOT25_AUDIO", "D:/StrikeForce_Storage/Work/Lot25/audio")
STAGES = [s.strip() for s in os.environ.get("SF_LOT25_STAGES", "waves,cues,purge,bullet,data,label,verify").split(",") if s.strip()]
REPORT = os.environ.get("SF_LOT25_REPORT", os.path.join(PROJECT, "Saved", "Lot25", "setup_lot25.json"))
CATALOG = os.path.join(PROJECT, "Docs", "licenses", "assets.csv")

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
registry = unreal.AssetRegistryHelpers.get_asset_registry()
audio_lib = unreal.StrikeForceAudioEditorLibrary
report = {"stages": STAGES, "errors": []}

LABEL = "/Game/Publish/PAL_SF_Excluded"

# assets of category 1 or 2 that only serve the withdrawn content (SWAT skin, AK47, AKS)
DEPENDENTS = [
    "/Game/Characters/Operators/Rigs/ABP_SF_Retarget_SWAT",
    "/Game/Characters/Operators/Rigs/IK_SF_SWAT",
    "/Game/Characters/Operators/Rigs/RTG_SF_Manny_To_SWAT",
    "/Game/Characters/Operators/Shared/MI_SF_FPArms_SWAT_Body",
    "/Game/Characters/Operators/Shared/MI_SF_FPArms_SWAT_Torso",
    "/Game/Weapons/AK47/Audio/SCUE_AK47_Fire_3P",
    "/Game/Weapons/AK47/Audio/SCUE_AK47_Fire_FP",
    "/Game/Weapons/AKS/Audio/SCUE_AKS_Fire_3P",
    "/Game/Weapons/AKS/Audio/SCUE_AKS_Fire_FP",
    "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_AK47",
    "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_AKS",
]

SR96 = {
    "/Game/Weapons/SR96/Audio/SW_SF_SR96_Fire_Stereo": "SW_SF_SR96_Shot_FP",
    "/Game/Weapons/SR96/Audio/SW_SF_SR96_Fire_Mono": "SW_SF_SR96_Shot_3P",
}

COPIED = ("sound_class_object", "looping", "volume", "pitch", "attenuation_settings", "sound_submix_object")


def log(text):
    unreal.log_warning("[setup_lot25] " + str(text))


def error(text):
    log("ERROR " + str(text))
    report["errors"].append(str(text))


def package_of(asset_path):
    return asset_path.split(".")[0]


def excluded_packages():
    """Category 4 of the licence catalog, as /Game package names, and the dependents"""
    packages = []
    with open(CATALOG, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["category"] == "4" and row["path"].startswith("Content/") and row["path"].endswith(".uasset"):
                packages.append("/Game/" + row["path"][len("Content/"):-len(".uasset")])
    return sorted(set(packages + DEPENDENTS))


def wave_index():
    """Name of every sound wave of /Game -> its package"""
    index = {}
    for data in registry.get_assets_by_path("/Game", recursive=True):
        if str(data.asset_class_path.asset_name) == "SoundWave":
            index.setdefault(str(data.asset_name), []).append(str(data.package_name))
    return index


def import_wave(source, folder, name, like=None, looping=None):
    if not os.path.exists(source):
        error("missing file %s" % source)
        return None
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    wave = eal.load_asset(folder + "/" + name)
    if not wave:
        error("not imported %s" % name)
        return None
    if like is not None:
        for prop in COPIED:
            try:
                wave.set_editor_property(prop, like.get_editor_property(prop))
            except Exception as exc:  # a property the old wave does not carry
                log("  %s not copied on %s (%s)" % (prop, name, exc))
    if looping is not None:
        wave.set_editor_property("looping", looping)
    eal.save_loaded_asset(wave, False)
    return wave


def load_mapping():
    with open(os.path.join(AUDIO, "mapping.json"), encoding="utf-8") as fh:
        return json.load(fh)


# =====================================================================================================================

def stage_waves():
    mapping = load_mapping()
    index = wave_index()
    done = {}
    for old_name, new_name in sorted(mapping.items()):
        packages = index.get(old_name, [])
        if len(packages) != 1:
            error("wave %s found %d times" % (old_name, len(packages)))
            continue
        old_package = packages[0]
        folder = old_package.rsplit("/", 1)[0]
        old = eal.load_asset(old_package)
        wave = import_wave(os.path.join(AUDIO, new_name + ".wav"), folder, new_name, like=old)
        if wave:
            done[old_package] = folder + "/" + new_name
    report["waves"] = len(done)
    log("waves: %d of %d imported" % (len(done), len(mapping)))

    # radio signals: the sound class of the old lines of the announcer
    radio = 0
    for file_name in sorted(os.listdir(AUDIO)):
        if file_name.startswith("SW_SF_Radio_") and file_name.endswith(".wav"):
            name = file_name[:-4]
            line = name[len("SW_SF_Radio_"):]
            like = eal.load_asset("/Game/Audio/Announcer/SW_SF_VO_" + line) if eal.does_asset_exist("/Game/Audio/Announcer/SW_SF_VO_" + line) else None
            if like is None:
                like = eal.load_asset("/Game/Audio/Announcer/SW_SF_VO_MatchStartTeam")
            if import_wave(os.path.join(AUDIO, file_name), "/Game/Audio/Announcer", name, like=like, looping=False):
                radio += 1
    report["radio"] = radio
    log("radio: %d signals" % radio)

    music_like = eal.load_asset("/Game/Audio/Music/MusiqueMenu2")
    music = import_wave(os.path.join(AUDIO, "SW_SF_Music_Menu.wav"), "/Game/Audio/Music", "SW_SF_Music_Menu", like=music_like, looping=True)
    report["music"] = bool(music) and music.get_editor_property("duration")
    log("music: %s" % report["music"])

    for old_package, new_name in SR96.items():
        like = eal.load_asset(old_package)
        if import_wave(os.path.join(AUDIO, new_name + ".wav"), "/Game/Weapons/SR96/Audio", new_name, like=like):
            done[old_package] = "/Game/Weapons/SR96/Audio/" + new_name
    report["replacements"] = done
    return done


def replacements():
    """Old wave package -> new wave package, from the mapping and the folders of the old waves"""
    done = report.get("replacements")
    if done:
        return done
    done = {}
    index = wave_index()
    for old_name, new_name in load_mapping().items():
        packages = index.get(old_name, [])
        if len(packages) == 1:
            done[packages[0]] = packages[0].rsplit("/", 1)[0] + "/" + new_name
    for old_package, new_name in SR96.items():
        done[old_package] = "/Game/Weapons/SR96/Audio/" + new_name
    return done


def all_cues():
    return sorted(str(d.package_name) for d in registry.get_assets_by_path("/Game", recursive=True)
                  if str(d.asset_class_path.asset_name) == "SoundCue")


def stage_cues():
    done = replacements()
    swapped, cues = 0, {}
    for cue_package in all_cues():
        cue = eal.load_asset(cue_package)
        if not cue:
            continue
        waves = [w for w in audio_lib.get_cue_waves(cue) if w]
        old, new = [], []
        for wave in waves:
            target = done.get(package_of(wave.get_path_name()))
            if target and wave not in old:
                replacement = eal.load_asset(target)
                if replacement:
                    old.append(wave)
                    new.append(replacement)
                else:
                    error("replacement %s missing for %s" % (target, cue_package))
        if old:
            count = audio_lib.replace_cue_waves(cue, old, new)
            eal.save_loaded_asset(cue, False)
            swapped += count
            cues[cue_package] = count
    report["cues"] = cues
    log("cues: %d wave players changed in %d cues" % (swapped, len(cues)))


def stage_bullet():
    old = eal.load_asset("/Game/Weapons/Shared/Projectile/SM_SF_Bullet_9mm")
    box = old.get_bounding_box()
    length = box.max.x - box.min.x
    radius = max(box.max.y - box.min.y, box.max.z - box.min.z) * 0.5
    log("bullet: the 9mm bullet is %.3f long, %.3f in radius" % (length, radius))

    # a jacketed round: a straight body, then an ogive in two cones and a small flat tip, built along +Z from its base
    body = length * 0.5
    ogive1 = length * 0.3
    ogive2 = length - body - ogive1
    prims = unreal.GeometryScript_Primitives
    options = unreal.GeometryScriptPrimitiveOptions()
    dm = unreal.DynamicMesh()
    base = unreal.GeometryScriptPrimitiveOriginMode.BASE
    prims.append_cylinder(dm, options, unreal.Transform(), radius, body, 16, 0, True, base)
    prims.append_cone(dm, options, unreal.Transform(unreal.Vector(0, 0, body), unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, 1)),
                      radius, radius * 0.68, ogive1, 16, 1, False, base)
    prims.append_cone(dm, options, unreal.Transform(unreal.Vector(0, 0, body + ogive1), unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, 1)),
                      radius * 0.68, radius * 0.18, ogive2, 16, 1, True, base)
    transforms = unreal.GeometryScript_MeshTransforms
    # base at the origin, then centered on the length, then the tip (+Z) turned toward +X (pitch -90 takes +Z to +X)
    transforms.translate_mesh(dm, unreal.Vector(0, 0, -length * 0.5))
    transforms.transform_mesh(dm, unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=-90.0, yaw=0.0), unreal.Vector(1, 1, 1)))
    unreal.GeometryScript_Normals.compute_split_normals(dm, unreal.GeometryScriptSplitNormalsOptions(), unreal.GeometryScriptCalculateNormalsOptions())

    path = "/Game/Weapons/Shared/Projectile/SM_SF_Bullet"
    if not eal.does_asset_exist(path):
        eal.duplicate_asset("/Engine/BasicShapes/Cylinder", path)
    target = eal.load_asset(path)
    copy_options = unreal.GeometryScriptCopyMeshToAssetOptions()
    copy_options.set_editor_property("enable_recompute_normals", False)
    copy_options.set_editor_property("enable_recompute_tangents", True)
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, target, copy_options, unreal.GeometryScriptMeshWriteLOD())
    brass = eal.load_asset("/Game/Weapons/Shared/Materials/MI_SF_Brass")
    for i in range(len(target.static_materials)):
        target.set_material(i, brass)
    target.set_editor_property("light_map_resolution", 4)
    eal.save_loaded_asset(target, False)
    nb = target.get_bounding_box()
    report["bullet"] = {"old": [length, radius], "new": [nb.max.x - nb.min.x, (nb.max.y - nb.min.y) * 0.5],
                        "tip_x": nb.max.x, "materials": len(target.static_materials)}
    log("bullet: %s" % report["bullet"])

    # the projectile Blueprints take the mesh of the C++ default unless they set their own
    for name in ("BP_ShooterProjectile_Bullet", "BP_ShooterProjectile_SniperBullet"):
        bp_path = "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/" + name
        cls = unreal.load_class(None, bp_path + "." + name + "_C")
        if not cls:
            error("projectile %s missing" % name)
            continue
        cdo = unreal.get_default_object(cls)
        mesh = cdo.get_editor_property("bullet_mesh_asset")
        log("projectile %s: bullet mesh %s" % (name, mesh))
        if "SM_SF_Bullet_9mm" in str(mesh):
            cdo.set_editor_property("bullet_mesh_asset", target)
            bp = eal.load_asset(bp_path)
            unreal.BlueprintEditorLibrary.compile_blueprint(bp)
            eal.save_loaded_asset(bp, False)
            log("projectile %s: bullet mesh set to SM_SF_Bullet" % name)


def stage_data():
    withdrawn_weapons = ("BP_ShooterWeapon_AK47", "BP_ShooterWeapon_AKS")

    def key_of(soft):
        """BP_ShooterWeapon_AK47 from a loaded class, a soft class path or its text"""
        if hasattr(soft, "get_name"):
            name = soft.get_name()
        else:
            name = str(soft).split(".")[-1]
        return name[:-2] if name.endswith("_C") else name

    bal = eal.load_asset("/Game/Variant_Shooter/Data/DA_SF_Balance")
    weapons = [w for w in bal.get_editor_property("weapons") if key_of(w.get_editor_property("weapon")) not in withdrawn_weapons]
    removed = len(bal.get_editor_property("weapons")) - len(weapons)
    bal.set_editor_property("weapons", weapons)
    classes = list(bal.get_editor_property("classes"))
    for c in classes:
        options = [o for o in c.get_editor_property("primary_options") if key_of(o) not in withdrawn_weapons]
        c.set_editor_property("primary_options", options)
    bal.set_editor_property("classes", classes)
    eal.save_loaded_asset(bal, False)

    ops = eal.load_asset("/Game/Variant_Shooter/Data/DA_SF_Operators")
    skins = [s for s in ops.get_editor_property("skins") if str(s.get_editor_property("id")) != "SWAT"]
    removed_skins = len(ops.get_editor_property("skins")) - len(skins)
    ops.set_editor_property("skins", skins)
    ops.set_editor_property("default_skin", "Recon")
    eal.save_loaded_asset(ops, False)

    report["data"] = {"weapons_removed": removed, "weapons": [key_of(w.get_editor_property("weapon")) for w in bal.get_editor_property("weapons")],
                      "classes": {str(c.get_editor_property("id")): [key_of(o) for o in c.get_editor_property("primary_options")] for c in bal.get_editor_property("classes")},
                      "skins_removed": removed_skins, "skins": [str(s.get_editor_property("id")) for s in ops.get_editor_property("skins")],
                      "default_skin": str(ops.get_editor_property("default_skin"))}
    log("data: %s" % report["data"])


def stage_label():
    packages = excluded_packages()
    assets, missing = [], []
    for package in packages:
        asset = eal.load_asset(package) if eal.does_asset_exist(package) else None
        if asset:
            assets.append(asset)
        else:
            missing.append(package)
    if eal.does_asset_exist(LABEL):
        label = eal.load_asset(LABEL)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.PrimaryAssetLabel)
        label = tools.create_asset(LABEL.rsplit("/", 1)[1], LABEL.rsplit("/", 1)[0], unreal.PrimaryAssetLabel, factory)
    rules = label.get_editor_property("rules")
    rules.set_editor_property("cook_rule", unreal.PrimaryAssetCookRule.NEVER_COOK)
    rules.set_editor_property("priority", 100)
    # only the assets of the list: their dependencies (skeletons, shared materials) stay as the rest of the game decides
    rules.set_editor_property("apply_recursively", False)
    label.set_editor_property("rules", rules)
    label.set_editor_property("label_assets_in_my_directory", False)
    label.set_editor_property("is_runtime_label", False)
    label.set_editor_property("explicit_assets", assets)
    eal.save_loaded_asset(label, False)
    report["label"] = {"assets": len(assets), "missing": missing}
    log("label: %d assets, %d missing %s" % (len(assets), len(missing), missing[:5]))


def stage_purge():
    purged, cues = 0, {}
    excluded = set(excluded_packages())
    for cue_package in all_cues():
        if cue_package in excluded:
            continue
        cue = eal.load_asset(cue_package)
        if not cue:
            continue
        count = audio_lib.purge_orphan_cue_nodes(cue)
        if count:
            eal.save_loaded_asset(cue, False)
            purged += count
            cues[cue_package] = count
    report["purge"] = cues
    log("purge: %d nodes moved out of %d cues" % (purged, len(cues)))


def stage_verify():
    excluded = set(excluded_packages())
    left = {}
    for cue_package in all_cues():
        if cue_package in excluded:
            continue
        cue = eal.load_asset(cue_package)
        bad = [package_of(w.get_path_name()) for w in audio_lib.get_cue_waves(cue) if w and package_of(w.get_path_name()) in excluded]
        if bad:
            left[cue_package] = bad
    report["verify_cues_left"] = left
    log("verify: %d cues still play an excluded wave %s" % (len(left), list(left.items())[:5]))
    if left:
        error("%d cues still play an excluded wave" % len(left))


def main():
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    for stage, fn in (("waves", stage_waves), ("cues", stage_cues), ("purge", stage_purge), ("bullet", stage_bullet), ("data", stage_data),
                      ("label", stage_label), ("verify", stage_verify)):
        if stage not in STAGES:
            continue
        try:
            fn()
        except Exception:
            error("stage %s: %s" % (stage, traceback.format_exc()))
    with open(REPORT, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, default=str)
    log("[SF_LOT25_SETUP_DONE] %d errors, report %s" % (len(report["errors"]), REPORT))


main()
