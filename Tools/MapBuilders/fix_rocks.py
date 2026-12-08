# Strike Force - Lot 24, cycle 45: the rock formations of R4 no longer carry the characters, in place in the maps. Full
# editor (Tools/Automation/run_editor.ps1). The builder (covers in build_quarry_outpost_r4.py) sets it for the next full
# build.
#
# The rock cover A_C4 of lane A of R4 (SM_MS_RockFormation, scaled 1.3 1.5 1.7) has flanks a character walks up: the
# automatic player stood on it 70 to 140 cm over the navigation, off its path, and needed an unblock three times in one
# match (rev53_3 at 102, 146 and 153 s, StaticMeshActor_840, also in C41h and rev47). Each rock component gets
# CanCharacterStepUpOn = No and a walkable slope override Unwalkable: the rock still blocks shots, sight and characters,
# the navigation does not change, it is just no floor any more.
#
# Environment:
#   SF_ROCK_MAPS    maps, comma separated (default the three)
#   SF_ROCK_APPLY   1 to set it and save the maps, else a report only (default 0)
#   SF_ROCK_REPORT  text report (default Saved/Lot24/fix_rocks.txt)
import os

import unreal

MAPS = os.environ.get("SF_ROCK_MAPS", "/Game/Maps/L_QuarryOutpost_R4,/Game/Maps/L_Varnovo,/Game/Maps/L_Dockside").split(",")
APPLY = os.environ.get("SF_ROCK_APPLY", "0") == "1"
REPORT = os.environ.get("SF_ROCK_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_rocks.txt"))
MESH = "SM_MS_RockFormation"
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False}
lines = []
totals = {"rocks": 0, "set": 0, "already": 0, "checked": 0, "failed": 0}


def log(text):
    lines.append(text)
    unreal.log("[FixRocks] " + text)


def is_done(comp):
    slope = comp.get_walkable_slope_override()
    return (comp.get_editor_property("can_character_step_up_on") == unreal.CanBeCharacterBase.ECB_NO
            and slope.get_editor_property("walkable_slope_behavior") == unreal.WalkableSlopeBehavior.WALKABLE_SLOPE_UNWALKABLE)


def fix(world, path):
    count = 0
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        comp = actor.static_mesh_component
        mesh = comp.static_mesh if comp else None
        if mesh is None or MESH not in mesh.get_path_name():
            continue
        totals["rocks"] += 1
        loc = actor.get_actor_location()
        if is_done(comp):
            totals["already"] += 1
            log("  %s at %.0f %.0f %.0f already" % (actor.get_actor_label(), loc.x, loc.y, loc.z))
            continue
        count += 1
        if APPLY:
            actor.modify()
            comp.modify()
            comp.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
            slope = unreal.WalkableSlopeOverride()
            slope.set_editor_property("walkable_slope_behavior", unreal.WalkableSlopeBehavior.WALKABLE_SLOPE_UNWALKABLE)
            slope.set_editor_property("walkable_slope_angle", 0.0)
            comp.set_walkable_slope_override(slope)
            ok = is_done(comp)
            totals["checked" if ok else "failed"] += 1
            log("  %s at %.0f %.0f %.0f set, read back %s" % (actor.get_actor_label(), loc.x, loc.y, loc.z, ok))
        else:
            log("  %s at %.0f %.0f %.0f to set" % (actor.get_actor_label(), loc.x, loc.y, loc.z))
    totals["set"] += count
    log("%s: set %d" % (path, count))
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
                failed_before = totals["failed"]
                changed = fix(world, path)
                # never save a map where a rock did not read back
                if APPLY and changed and totals["failed"] == failed_before:
                    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, path)
                    log("%s saved %s" % (path, saved))
                elif APPLY and changed:
                    log("%s NOT saved, %d rocks did not read back" % (path, totals["failed"] - failed_before))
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
