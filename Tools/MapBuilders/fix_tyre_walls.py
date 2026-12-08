# Strike Force - Lot 24, cycle 36: flat faces around the tyre walls of R4, Dockside and Varnovo, fixed in place in the
# maps. Full editor (Tools/Automation/run_editor.ps1). The same box is in the builder (climb_guard in the "tyres" covers of
# build_quarry_outpost_r4.py, which Dockside and Varnovo use), for the next full build.
#
# A tyre wall is three columns of seven tyres (1.4 m). The rounded sides of the stacked tyres made a ladder of walkable
# ledges: a player walking into the end of the wall of the R4 checkpoint went up it and down the other side
# (C36_walk_r4, 2290 690, z 64 to 204), and another stood 55 cm up on the lowest tyres (C36_walk_r4b). An invisible box
# around each wall, from the ground to its top, blocks the pawns only: the walk up stops, the mantle still takes a
# player onto the top, and the shots, the grenades, the sight and the camera go through it to the tyres.
# Then the navigation is built again and the map saved.
#
# Environment:
#   SF_TYRE_MAPS    maps, comma separated (default the three)
#   SF_TYRE_REPORT  text report (default Saved/Lot24/fix_tyre_walls.txt)
import os
import re

import unreal

MAPS = os.environ.get("SF_TYRE_MAPS", "/Game/Maps/L_QuarryOutpost_R4,/Game/Maps/L_Dockside,/Game/Maps/L_Varnovo").split(",")
REPORT = os.environ.get("SF_TYRE_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_tyre_walls.txt"))
# the tyres of a wall: "<cover>_<side>_00" to "_20" (covers of build_quarry_outpost_r4.py)
TYRE_LABEL = re.compile(r"^(.+_C\d+_[A-Z])_(\d\d)$")
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False}
lines = []


def log(text):
    lines.append(text)
    unreal.log("[FixTyres] " + text)


def climb_guard(label, x0, x1, y0, y1, z0, z1, folder, tags):
    """The box of climb_guard in build_quarry_outpost_r4.py, from world bounds (the walls stand along X or Y)"""
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    actor = eas.spawn_actor_from_object(cube, unreal.Vector((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), unreal.Rotator())
    actor.set_actor_scale3d(unreal.Vector((x1 - x0) / 100.0, (y1 - y0) / 100.0, (z1 - z0) / 100.0))
    comp = actor.static_mesh_component
    # Lot 24, cycle 40: kept only with the default collision of the mesh off (fix_hidden_boxes.py repaired the guards)
    comp.set_editor_property("use_default_collision", False)
    comp.set_visibility(False, True)
    comp.set_cast_shadow(False)
    actor.set_actor_hidden_in_game(True)
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    comp.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_STATIC)
    comp.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
    actor.set_actor_label(label)
    if folder:
        actor.set_folder_path(folder)
    # the tags of the tyres (the tag of the builder of the map, so that a full build removes it with the rest)
    actor.set_editor_property("tags", [t for t in tags if str(t) != "SF_ClimbGuard"] + [unreal.Name("SF_ClimbGuard")])
    return actor


def fix(world, path):
    labels = set()
    walls = {}
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        label = actor.get_actor_label()
        labels.add(label)
        match = TYRE_LABEL.match(label)
        comp = actor.static_mesh_component
        if not match or not comp or not comp.static_mesh or "Tyre" not in comp.static_mesh.get_name():
            continue
        walls.setdefault(match.group(1), []).append(actor)
    for name, tyres in sorted(walls.items()):
        if len(tyres) < 10:
            continue
        guard = name + "_ClimbGuard"
        if guard in labels:
            log("%s %s: guard already there" % (path, name))
            continue
        x0 = y0 = z0 = 1e9
        x1 = y1 = z1 = -1e9
        for tyre in tyres:
            origin, extent = tyre.get_actor_bounds(False)
            x0, x1 = min(x0, origin.x - extent.x), max(x1, origin.x + extent.x)
            y0, y1 = min(y0, origin.y - extent.y), max(y1, origin.y + extent.y)
            z0, z1 = min(z0, origin.z - extent.z), max(z1, origin.z + extent.z)
        climb_guard(guard, x0 - 1.0, x1 + 1.0, y0 - 1.0, y1 + 1.0, z0, z1 + 2.0, str(tyres[0].get_folder_path()), list(tyres[0].tags))
        log("%s %s: %d tyres, guard x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (path, name, len(tyres), x0 - 1.0, x1 + 1.0, y0 - 1.0, y1 + 1.0, z0, z1 + 2.0))


def on_tick(delta_time):
    # saving a map ticks the editor: the guard keeps the save from running again from inside itself (fix_post_signs.py)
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
