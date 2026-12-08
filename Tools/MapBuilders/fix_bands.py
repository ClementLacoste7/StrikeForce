# Strike Force - Lot 24, cycle 41: the plinth bands at the foot of the walls of the buildings of R4, Varnovo and Dockside
# no longer let the characters step up onto them, in place in the maps. Full editor (Tools/Automation/run_editor.ps1).
# The builder (concrete_building in build_quarry_outpost_r4.py, which Dockside and Varnovo use) sets it for the next
# full build.
#
# The band is a box 45 cm high, 3 cm proud of the wall on both sides, with collision. The character movement steps up
# onto anything up to 45 cm it bumps into: a player or a bot pushing into a wall, inside or out, climbed onto the 3 cm
# edge and stood there 25 cm up (capsule at 131 cm instead of 106 inside the gatehouse of Dockside, by its west door,
# C41e_dockdom and C41g_dockdom_a), the view rising and falling as it went along the wall. Each band component gets
# CanCharacterStepUpOn = No: the band still blocks and the navigation does not change, it is just not a step any more.
#
# Environment:
#   SF_BAND_MAPS    maps, comma separated (default the three)
#   SF_BAND_APPLY   1 to set it and save the maps, else a report only (default 0)
#   SF_BAND_REPORT  text report (default Saved/Lot24/fix_bands.txt)
import os
import re

import unreal

MAPS = os.environ.get("SF_BAND_MAPS", "/Game/Maps/L_QuarryOutpost_R4,/Game/Maps/L_Varnovo,/Game/Maps/L_Dockside").split(",")
APPLY = os.environ.get("SF_BAND_APPLY", "0") == "1"
REPORT = os.environ.get("SF_BAND_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_bands.txt"))
LABEL = re.compile(r"_Band[SNWE]_-?\d+$")
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False}
lines = []
totals = {"bands": 0, "set": 0, "already": 0, "no_component": 0}


def log(text):
    lines.append(text)
    unreal.log("[FixBands] " + text)


def fix(world, path):
    bands = [a for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor) if LABEL.search(a.get_actor_label())]
    heights = {}
    count = 0
    for band in bands:
        totals["bands"] += 1
        comp = band.static_mesh_component
        if comp is None:
            totals["no_component"] += 1
            continue
        origin, extent = band.get_actor_bounds(False)
        key = int(round(extent.z * 2.0))
        heights[key] = heights.get(key, 0) + 1
        if comp.get_editor_property("can_character_step_up_on") == unreal.CanBeCharacterBase.ECB_NO:
            totals["already"] += 1
            continue
        count += 1
        if APPLY:
            comp.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
    totals["set"] += count
    log("%s: %d bands, heights in cm %s, set %d" % (path, len(bands), sorted(heights.items()), count))
    return count


def on_tick(delta_time):
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        step()
    finally:
        runner["busy"] = False


def step():
    runner["tick"] += 1
    if runner["map"] >= len(MAPS):
        return
    path = MAPS[runner["map"]]
    try:
        if runner["phase"] == "load":
            if runner["tick"] >= 60:
                unreal.EditorLoadingAndSavingUtils.load_map(path)
                runner["phase"] = "settle"
                runner["wait"] = 0
        elif runner["phase"] == "settle":
            runner["wait"] += 1
            if runner["wait"] >= 200:
                world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
                changed = fix(world, path)
                if APPLY and changed:
                    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, path)
                    log("%s saved %s" % (path, saved))
                runner["map"] += 1
                runner["phase"] = "load"
                runner["tick"] = 0
    except Exception as error:
        # never save a map left half done
        log("EXCEPTION %s: %s" % (path, error))
        runner["map"] = len(MAPS)
    if runner["map"] >= len(MAPS):
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        log("totals %s apply %s" % (totals, APPLY))
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
            unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
