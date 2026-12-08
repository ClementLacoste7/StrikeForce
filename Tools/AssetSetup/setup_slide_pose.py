"""
Lot 10: slide pose of the first person arms, per weapon (First Person Anim Set of each weapon). Rerunnable.
    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<StrikeForce>/Tools/AssetSetup/setup_slide_pose.py"
Procedural pose: there is no slide animation in the project (Manny or Lyra). The weapon is lowered, pulled in and canted,
both arms follow by IK. The pistol, held further out with straight arms, moves less than the rifle. The rifle is
only pulled in by 1 cm: more brought the left upper arm under 22 cm from the eye (21.4 cm with 3 cm, Lot 10 test).
A dedicated slide animation (additive, made like the locomotion ones) can later go in Slide Animation of the same assets.
"""
import unreal

POSES = {
    "/Game/Variant_Shooter/Anims/FirstPerson/Rifle/DA_FP_Rifle": dict(
        offset=unreal.Vector(-1.0, 1.0, -7.0), pivot=unreal.Vector(14.0, 0.0, 6.0), rotation=unreal.Rotator(roll=-18.0, pitch=-9.0, yaw=-7.0)),
    "/Game/Variant_Shooter/Anims/FirstPerson/Pistol/DA_FP_Pistol": dict(
        offset=unreal.Vector(-4.0, 0.5, -5.0), pivot=unreal.Vector(6.0, 0.0, 4.0), rotation=unreal.Rotator(roll=-15.0, pitch=-7.0, yaw=-5.0)),
}

for path, pose in POSES.items():
    asset = unreal.load_asset(path)
    asset.set_editor_property("slide_weapon_offset", pose["offset"])
    asset.set_editor_property("slide_pivot", pose["pivot"])
    asset.set_editor_property("slide_weapon_rotation", pose["rotation"])
    unreal.EditorAssetLibrary.save_loaded_asset(asset)
    unreal.log_warning("[setup_slide_pose] %s: offset %s, rotation %s" % (path.rsplit("/", 1)[1], pose["offset"], pose["rotation"]))
