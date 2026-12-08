# Strike Force - Lot 21: assets of the Domination mode. Run in the full editor (Tools/Automation/run_editor.ps1).
#
#   /Game/Characters/Operators/Shared/M_SF_TeamMarker   the flat team color of the armbands, also worn by the flags
#       (AShooterFlag): the line of their zone is an instanced mesh, so the material is flagged for instanced static meshes
#
# Environment: SF_REPORT (report file)
import os
import traceback

import unreal

REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "Lot21", "modes_setup.txt"))
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot21Modes] " + str(text))


def main():
    try:
        marker = eal.load_asset("/Game/Characters/Operators/Shared/M_SF_TeamMarker")
        recompile = mel.set_material_usage(marker, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        mel.recompile_material(marker)
        eal.save_loaded_asset(marker, False)
        log("M_SF_TeamMarker: usage with instanced static meshes %s" % marker.get_editor_property("used_with_instanced_static_meshes"))
        log("set_material_usage returned %s" % (recompile,))
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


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
