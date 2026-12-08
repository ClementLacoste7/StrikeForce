# Strike Force - Lot 24, cycle 41: the walls in the rain (full editor, Tools/Automation/run_editor.ps1)
#
#   MPC_SF_Wind   gets the scalar Wetness (0 by default: the editor and the maps without rain). AShooterWeather sets it
#                 from the amount of the rain of the map at the start of a match (PushWorldWind)
#   M_R4_Wall     built again by import_lot20_assets.build_r4_wall, which now reads Wetness: the concrete darkens and
#                 shines in the rain, more on the tops and the streaks under them. Every R4 kit wall, T-wall and barrier
#                 of the three maps uses it; without rain the result is the same as before
#
# Environment: SF_STAGES (mpc,wall: both by default), SF_REPORT, SF_QUIT_EDITOR=1
import os
import sys
import traceback

import unreal

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:/Dev/Projects/StrikeForce/Tools/AssetSetup"
sys.path.insert(0, HERE)
SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
REPORT = os.environ.get("SF_REPORT", os.path.join(SAVED, "Lot24", "setup_lot24_wet_walls.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "mpc,wall").split(",") if s]
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
# the Lot 20 script is used as a library: nothing of it runs, its wall master is built again in place
os.environ["SF_LOT20_LIBRARY"] = "1"
os.environ["SF_REBUILD_MATERIALS"] = "1"
os.environ["SF_REPORT"] = REPORT
import import_lot20_assets as L20  # noqa: E402

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MPC_PATH = "/Game/Environment/Shared/MPC_SF_Wind"
lines = []


def log(text):
    lines.append(text)
    unreal.log("[wetwalls] " + text)


def stage_mpc():
    mpc = eal.load_asset(MPC_PATH)
    if mpc is None:
        log("ERROR %s missing" % MPC_PATH)
        return
    names = [str(p.get_editor_property("parameter_name")) for p in mpc.get_editor_property("scalar_parameters")]
    if "Wetness" not in names:
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", "Wetness")
        p.set_editor_property("default_value", 0.0)
        mpc.set_editor_property("scalar_parameters", list(mpc.get_editor_property("scalar_parameters")) + [p])
    eal.save_loaded_asset(mpc, False)
    log("wetness: %s, scalar parameters %s" % (MPC_PATH, [str(p.get_editor_property("parameter_name")) for p in mpc.get_editor_property("scalar_parameters")]))


def stage_wall():
    masks = eal.load_asset(L20.TEX_DIR + "/T_R4_Masks")
    if masks is None:
        log("ERROR T_R4_Masks missing")
        return
    mat = L20.build_r4_wall(masks)
    eal.save_loaded_asset(mat, False)
    log("wall: %s, %d expressions" % (mat.get_name(), mel.get_num_material_expressions(mat)))


def main():
    try:
        if "mpc" in STAGES:
            stage_mpc()
        if "wall" in STAGES:
            stage_wall()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        with open(REPORT, "a", encoding="utf-8") as report:
            report.write("\n".join(lines) + "\n")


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
