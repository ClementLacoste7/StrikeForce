# Strike Force - Lot 24, improvement loop, cycle 28: the names of the rifle and the pistol of the template (full editor,
# Tools/Automation/run_editor.ps1).
#
# Their Blueprints had no weapon name: AShooterWeapon::GetWeaponName derived one from the class, and the weapon panel of the
# HUD, the armory, the choice of class and the killcam wrote RIFLE and PISTOL in English, under the names of the other
# weapons (AK-47, AKS-74, PA-12, MLR-46). The demo clip of Dockside showed RIFLE in every frame.
#   BP_ShooterWeapon_Rifle    FA-556, an assault rifle in 5.56
#   BP_ShooterWeapon_Pistol   PS-9, a 9 mm pistol
# The children of the rifle (PA-12, MLR-46) keep their own names; the report lists the name of every weapon after the change.
# Environment: SF_REPORT
import os
import traceback

import unreal

REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "c28_names.txt"))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
BP_DIR = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons"
NAMES = {"Rifle": "FA-556", "Pistol": "PS-9"}
ALL = ["Rifle", "Pistol", "AK47", "AKS", "SMG", "SR96", "Shotgun", "LMG", "GrenadeLauncher"]
eal = unreal.EditorAssetLibrary
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[C28Names] " + str(text))


def main():
    try:
        for weapon, name in NAMES.items():
            bp = eal.load_asset(BP_DIR + "/BP_ShooterWeapon_" + weapon)
            if bp is None:
                log("ERROR missing Blueprint %s" % weapon)
                continue
            cdo = unreal.get_default_object(bp.generated_class())
            before = str(cdo.get_editor_property("weapon_name"))
            cdo.set_editor_property("weapon_name", unreal.Text(name))
            unreal.BlueprintEditorLibrary.compile_blueprint(bp)
            eal.save_loaded_asset(bp, False)
            log("%s: weapon name '%s' -> '%s'" % (weapon, before, name))
        for weapon in ALL:
            bp = eal.load_asset(BP_DIR + "/BP_ShooterWeapon_" + weapon)
            if bp is None:
                continue
            cdo = unreal.get_default_object(bp.generated_class())
            log("name %s = '%s'" % (weapon, cdo.get_editor_property("weapon_name")))
    except Exception:
        log("ERROR " + traceback.format_exc())
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


runner = {"tick": 0}


def on_tick(delta):
    runner["tick"] += 1
    if runner["tick"] != 60:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
