"""
Lot 17: selective migration of Advanced Locomotion System V4 into Strike Force.

Runs in the DISPOSABLE work copy D:/StrikeForce_Storage/Work/ALS_V4_Work (a copy of the Content and Config of
"Documents/Unreal Projects/AdvancedLocomotionSystemV", whose assets are saved with UE 4.24; the source project is never
opened nor modified). Commandlet:

    UnrealEditor-Cmd.exe D:/StrikeForce_Storage/Work/ALS_V4_Work/ALS_V4_Work.uproject -run=pythonscript
        -script=C:/Dev/Projects/StrikeForce/Tools/AssetSetup/migrate_lot17_als.py

Only the traversal and crouch material of ALS goes to Strike Force (/Game/AdvancedLocomotionV4, kept as in ALS):
mantle 1 m (both hands) and 2 m, crouch pose and crouched walk in four directions, stance transitions, the mantle curves.
Their dependencies follow (ALS mannequin skeleton, its mesh and materials: the source of the retarget to the UE5
mannequin, done in Strike Force by setup_lot17_als.py). Nothing of the ALS character, controller or Anim Blueprint.
"""
import os, json
import unreal

DEST = os.environ.get("SF_PROJECT_CONTENT", "C:/Dev/Projects/StrikeForce/Content/")
ROOT = "/Game/AdvancedLocomotionV4/CharacterAssets/MannequinSkeleton/AnimationExamples"
ar = unreal.AssetRegistryHelpers.get_asset_registry()
ar.search_all_assets(True)
WANTED = ["ALS_N_Mantle_1m_RH", "ALS_N_Mantle_1m_LH", "ALS_N_Mantle_2m", "ALS_CLF_Pose", "ALS_CLF_Walk_F", "ALS_CLF_Walk_B",
          "ALS_CLF_Walk_L", "ALS_CLF_Walk_R", "ALS_N_to_CLF", "ALS_CLF_to_N", "Mantle_1m", "Mantle_2m"]
found = {}
for a in ar.get_assets_by_path("/Game/AdvancedLocomotionV4", recursive=True):
    name = str(a.asset_name)
    if name in WANTED and str(a.asset_class_path.asset_name) in ("AnimSequence", "CurveVector"):
        found[name] = str(a.package_name)
missing = [w for w in WANTED if w not in found]
options = unreal.MigrationOptions()
options.set_editor_property("prompt", False)
tools = unreal.AssetToolsHelpers.get_asset_tools()
tools.migrate_packages(list(found.values()), DEST, options)
json.dump({"migrated": found, "missing": missing, "dest": DEST},
          open("C:/Dev/Projects/StrikeForce/Saved/Lot17/als_migration.json", "w"), indent=1)
unreal.log_warning("[migrate_lot17_als] migrated %d, missing %s" % (len(found), missing))
