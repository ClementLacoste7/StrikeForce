"""
Lot 17: retarget of the migrated ALS V4 traversal animations (UE4 mannequin skeleton of ALS) to the UE5 mannequin of
Strike Force. Full editor (the batch retarget asks for it):

    UnrealEditor.exe StrikeForce.uproject -ExecCmds="py Tools/AssetSetup/setup_lot17_als.py"

Output: /Game/Characters/Traversal/A_SF_* (UE5 mannequin skeleton), read by UShooterTraversalComponent and the third
person traversal anim instance. Report: Saved/Lot17/als_retarget.json
"""
import json, os
import unreal

EAL = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
RIGS = "/Game/Characters/Operators/Rigs"
OUT = "/Game/Characters/Traversal"
ANIMS = "/Game/AdvancedLocomotionV4/CharacterAssets/MannequinSkeleton/AnimationExamples/"
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
report = {"log": []}
NAMES = {
    "Actions/ALS_N_Mantle_1m_RH": "A_SF_Mantle_1m_RH",
    "Actions/ALS_N_Mantle_1m_LH": "A_SF_Mantle_1m_LH",
    "Actions/ALS_N_Mantle_2m": "A_SF_Mantle_2m",
    "Base/BasePoses/ALS_CLF_Pose": "A_SF_Crouch_Pose",
    "Base/Locomotion/ALS_CLF_Walk_F": "A_SF_Crouch_Walk_F",
    "Base/Locomotion/ALS_CLF_Walk_B": "A_SF_Crouch_Walk_B",
    "Base/Locomotion/ALS_CLF_Walk_L": "A_SF_Crouch_Walk_L",
    "Base/Locomotion/ALS_CLF_Walk_R": "A_SF_Crouch_Walk_R",
    "Base/Transitions/ALS_N_to_CLF": "A_SF_Stand_To_Crouch",
    "Base/Transitions/ALS_CLF_to_N": "A_SF_Crouch_To_Stand",
}


def log(t):
    report["log"].append(str(t))
    unreal.log_warning("[setup_lot17_als] " + str(t))


def make_rig(name, mesh):
    path = RIGS + "/" + name
    rig = unreal.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, RIGS, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(mesh)
    c.apply_auto_generated_retarget_definition()
    EAL.save_loaded_asset(rig)
    return rig, [str(x.chain_name) for x in c.get_retarget_chains()]


def run():
    seq = unreal.load_asset(ANIMS + "Actions/ALS_N_Mantle_2m")
    als_skeleton = seq.get_editor_property("skeleton")
    als_mesh = None
    if True:
        for a in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path("/Game/AdvancedLocomotionV4", recursive=True):
            if str(a.asset_class_path.asset_name) == "SkeletalMesh":
                m = unreal.load_asset(str(a.package_name))
                if m.skeleton == als_skeleton:
                    als_mesh = m
                    break
    log("ALS mesh %s" % (als_mesh.get_path_name() if als_mesh else None))
    manny = unreal.load_asset(MANNY)
    src_rig, src_chains = make_rig("IK_SF_ALS_Mannequin", als_mesh)
    tgt_rig = unreal.load_asset(RIGS + "/IK_SF_Manny_TP")
    report["chains"] = src_chains
    path = RIGS + "/RTG_SF_ALS_To_Manny"
    rtg = unreal.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset("RTG_SF_ALS_To_Manny", RIGS, unreal.IKRetargeter, unreal.IKRetargetFactory())
    c = unreal.IKRetargeterController.get_controller(rtg)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, tgt_rig)
    c.remove_all_ops()
    c.add_default_ops()
    c.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    c.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET)
    EAL.save_loaded_asset(rtg)
    if not EAL.does_directory_exist(OUT):
        EAL.make_directory(OUT)
    report["anims"] = {}
    for src, name in NAMES.items():
        dest = OUT + "/" + name
        if EAL.does_asset_exist(dest):
            EAL.delete_asset(dest)
        data = EAL.find_asset_data(ANIMS + src)
        created = "/Game/" + src.split("/")[-1] + "_SFRT"
        try:
            res = unreal.IKRetargetBatchOperation.duplicate_and_retarget([data], als_mesh, manny, rtg, "", "", "", "_SFRT", False)
            if res:
                created = str(res[0].package_name)
        except Exception as e:
            log("%s reported %s" % (name, str(e)[:160]))
        if not EAL.does_asset_exist(created) or not EAL.rename_asset(created, dest):
            log("%s: retarget FAILED (%s)" % (name, created))
            continue
        s = unreal.load_asset(dest)
        report["anims"][name] = round(s.get_play_length(), 3)
    log("done")


try:
    run()
except Exception:
    import traceback
    log(traceback.format_exc())
json.dump(report, open(unreal.Paths.project_saved_dir() + "Lot17/als_retarget.json", "w"), indent=1)
if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
    unreal.SystemLibrary.quit_editor()
