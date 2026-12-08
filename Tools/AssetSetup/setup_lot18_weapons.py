# Strike Force - Lot 18: first person aim settings of the weapons, measured on their real geometry and checked in game
# (Tools/Tests/lot18_probe.py, part weapons18: ADS captures with the center of the screen marked).
#
#   UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script=<abs>/setup_lot18_weapons.py
#       -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
#
# - AK47: its sights are 1.3 cm off the mesh axis (X = +1.30): the sight line moves there, onto the notch of the rear sight
#   leaf (Y 22.3, Z 13.1) and the tip of the front post (Y 60.8, Z 13.45); the eye 36 cm behind the leaf (the eye relief
#   of an AK): the sight line runs only 1 cm above the dust cover, and with the near clip plane (5 cm) and the first person
#   scale (0.6) any part of the weapon closer than about 8.4 cm in front of the eye was sliced (big flat faces in ADS).
# - AKS: notch (Y 20.8, Z 13.2) and post tip (Y 61.0, Z 13.3), eye 28 cm.
# - SMG: aimed by its pack animation, whose sight picture is 0.95 deg low: AimViewCorrection pitch +0.95.
# - SR96: first person field of view 90 -> 100: the rifle and its scope take less of the screen at the hip.
# - Pistol: the template pistol is light grey and white: its own texture darkened by the tint of its material
#   (Team.WeaponTint), a gunmetal finish that keeps every detail of the texture.

import unreal

eal = unreal.EditorAssetLibrary
BP = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"


def log(text):
    unreal.log("[Lot18Weapons] " + text)


def set_feel(name, **values):
    bp = eal.load_asset(BP + name)
    cdo = unreal.get_default_object(bp.generated_class())
    fs = cdo.get_editor_property("feel_settings")
    for key, value in values.items():
        before = fs.get_editor_property(key)
        fs.set_editor_property(key, value)
        log("%s %s: %s -> %s" % (name, key, before, value))
    cdo.set_editor_property("feel_settings", fs)
    eal.save_loaded_asset(bp)


def set_prop(name, key, value):
    bp = eal.load_asset(BP + name)
    cdo = unreal.get_default_object(bp.generated_class())
    log("%s %s: %s -> %s" % (name, key, cdo.get_editor_property(key), value))
    cdo.set_editor_property(key, value)
    eal.save_loaded_asset(bp)


set_feel("AK47", sight_rear=unreal.Vector(1.30, 22.3, 13.1), sight_front=unreal.Vector(1.30, 60.8, 13.45), aim_eye_distance=36.0)
set_feel("AKS", sight_rear=unreal.Vector(0.0, 20.8, 13.2), sight_front=unreal.Vector(0.0, 61.0, 13.3), aim_eye_distance=28.0)
set_feel("SMG", aim_view_correction=unreal.Rotator(pitch=0.95, yaw=0.0, roll=0.0))
set_prop("SR96", "first_person_field_of_view", 100.0)

mi = eal.load_asset("/Game/Weapons/Pistol/Materials/MI_Weapon_Pistol")
mel = unreal.MaterialEditingLibrary
log("Pistol Text_Color_01: %s" % mel.get_material_instance_vector_parameter_value(mi, "Text_Color_01"))
# Text_Color_01 is the color of the engraved text only (Lot 18 first try): back to the template value
mel.set_material_instance_vector_parameter_value(mi, "Text_Color_01", unreal.LinearColor(0.92, 0.879661, 0.793184, 1.0))
mel.set_material_instance_vector_parameter_value(mi, "Team.WeaponTint", unreal.LinearColor(0.17, 0.17, 0.18, 1.0))
mel.update_material_instance(mi)
eal.save_loaded_asset(mi)
log("Pistol Team.WeaponTint -> 0.17 (dark gunmetal), Text_Color_01 restored")

for name in ("AK47", "AKS", "SMG", "SR96"):
    cdo = unreal.get_default_object(eal.load_asset(BP + name).generated_class())
    fs = cdo.get_editor_property("feel_settings")
    log("CHECK %s rear %s front %s eye %s corr %s fpfov %s" % (name, fs.get_editor_property("sight_rear"), fs.get_editor_property("sight_front"),
                                                             fs.get_editor_property("aim_eye_distance"), fs.get_editor_property("aim_view_correction"),
                                                             cdo.get_editor_property("first_person_field_of_view")))
