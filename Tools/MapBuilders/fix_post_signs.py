# Strike Force - Lot 24, cycle 36: the signs on two posts of Dockside and Quarry Outpost R4, fixed in place in the maps.
# Full editor (Tools/Automation/run_editor.ps1). The same change is in the builders (post_sign of build_quarry_outpost_r4.py
# and the heights of the checkpoint signs in both builders), for the next full build.
#
# The plates of the signs had no collision and neither had their posts: the player walked through the posts, and the plate
# of the checkpoint sign, 200 cm wide from 165 to 215 cm over the ground, crossed the view at eye height a few centimetres
# from the camera (film_dock_s, 149.6 to 149.9 s). The posts now block (the player stays a capsule away from the plates of the
# narrow signs, too narrow to go between their posts) and the wide checkpoint plates are 50 cm higher, over the head.
# Then the navigation is built again and the map saved.
#
# Environment:
#   SF_SIGN_MAPS    maps, comma separated (default the two)
#   SF_SIGN_REPORT  text report (default Saved/Lot24/fix_post_signs.txt)
import os

import unreal

MAPS = os.environ.get("SF_SIGN_MAPS", "/Game/Maps/L_Dockside,/Game/Maps/L_QuarryOutpost_R4").split(",")
REPORT = os.environ.get("SF_SIGN_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_post_signs.txt"))
RAISE = 50.0
# the signs of the builders: label, raised (the wide ones a player walks under)
SIGNS = {
    "/Game/Maps/L_Dockside": [("C_Checkpoint_S", True), ("C_Checkpoint_N", True)],
    "/Game/Maps/L_QuarryOutpost_R4": [("C_Checkpoint_S", True), ("C_Checkpoint_N", True), ("Base_S_FuelSign", False), ("Base_N_FuelSign", False),
                                      ("A_Danger_S", False), ("A_Danger_N", False), ("C_Speed_S", False), ("C_Speed_N", False)],
}
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False}
lines = []


def log(text):
    lines.append(text)
    unreal.log("[FixSigns] " + text)


def fix(world, path):
    by_label = {}
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor):
        by_label.setdefault(actor.get_actor_label(), []).append(actor)
    for label, raised in SIGNS.get(path, []):
        found = 0
        for k in (0, 1):
            for post in by_label.get("%s_Post%d" % (label, k), []):
                comp = post.get_component_by_class(unreal.StaticMeshComponent)
                comp.set_collision_profile_name("BlockAll")
                comp.set_editor_property("can_ever_affect_navigation", True)
                if raised:
                    scale = post.get_actor_scale3d()
                    height = scale.z * 100.0
                    post.set_actor_scale3d(unreal.Vector(scale.x, scale.y, (height + RAISE) / 100.0))
                    post.set_actor_location(post.get_actor_location() + unreal.Vector(0.0, 0.0, RAISE * 0.5), False, False)
                found += 1
        if raised:
            for name in ("%s_Plate" % label, label):
                for actor in by_label.get(name, []):
                    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(0.0, 0.0, RAISE), False, False)
                    found += 1
        log("%s %s: %d actors changed%s" % (path, label, found, " (raised %.0f cm)" % RAISE if raised else ""))


def on_tick(delta_time):
    # saving a map ticks the editor: without this guard the save ran again from inside itself (Dockside saved twice, the
    # first time refused, and the index of the maps moved on twice, R4 left out)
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
                fix(world, path)
                unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
                runner["phase"] = "nav"
                runner["wait"] = 0
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
            if (runner["wait"] >= 120 and not unreal.NavigationSystemV1.is_navigation_being_built(world)) or runner["wait"] > 6000:
                saved = unreal.EditorLoadingAndSavingUtils.save_map(world, path)
                log("%s saved %s after %d ticks of navigation" % (path, saved, runner["wait"]))
                runner["map"] += 1
                runner["phase"] = "load"
                runner["tick"] = 0
    except Exception as error:
        log("EXCEPTION %s: %s" % (path, error))
        runner["map"] = len(MAPS)
    if runner["map"] >= len(MAPS):
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
            unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
