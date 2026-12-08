# Strike Force - Lot 24, cycle 40: the hidden boxes that should block the pawns only (the climb guards of the tyre walls
# of R4, Dockside and Varnovo, cycle 36, and the ramps of the bank of flag B of R4, cycle 40) blocked everything.
# Full editor (Tools/Automation/run_editor.ps1).
#
# A static mesh actor uses the default collision of its mesh, and while it does, the collision of the mesh (BlockAll for
# the engine cube) replaces the responses of its component at each load. The scripts that placed the boxes set the
# responses (ignore all, block the pawns) without turning that off: in the saved maps the boxes blocked the shots, the
# sight of the bots, the camera and the traces of the flags, 1 cm around the tyres and up to 14 cm over the bank.
# The default collision is turned off and the responses set again; the navigation, which reads the pawn response, does
# not change. Then the maps are saved. The builders and the placing scripts now turn it off too.
#
# Environment:
#   SF_HIDDEN_MAPS    maps, comma separated (default R4, Dockside, Varnovo)
#   SF_HIDDEN_REPORT  text report (default Saved/Lot24/fix_hidden_boxes.txt)
import os

import unreal

MAPS = os.environ.get("SF_HIDDEN_MAPS", "/Game/Maps/L_QuarryOutpost_R4,/Game/Maps/L_Dockside,/Game/Maps/L_Varnovo").split(",")
REPORT = os.environ.get("SF_HIDDEN_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_hidden_boxes.txt"))
TAGS = ("SF_ClimbGuard", "SF_BankRamp")
runner = {"tick": 0, "map": 0, "phase": "load", "wait": 0, "handle": None, "busy": False}
lines = []


def log(text):
    lines.append(text)
    unreal.log("[FixHidden] " + text)


def trace_down(world, x, y, z):
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, z + 400.0), unreal.Vector(x, y, z - 400.0),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    if not t or not t[0]:
        return "none"
    actor = t[9]
    return actor.get_actor_label() if actor is not None and hasattr(actor, "get_actor_label") else str(actor)


def fix(world, path):
    done = 0
    hits_before = hits_after = 0
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        tags = [str(t) for t in actor.tags]
        if not any(t in tags for t in TAGS):
            continue
        comp = actor.static_mesh_component
        origin, extent = actor.get_actor_bounds(False)
        label = actor.get_actor_label()
        hits_before += 1 if trace_down(world, origin.x, origin.y, origin.z) == label else 0
        comp.set_editor_property("use_default_collision", False)
        comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
        comp.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_STATIC)
        comp.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
        comp.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
        actor.modify()
        hits_after += 1 if trace_down(world, origin.x, origin.y, origin.z) == label else 0
        done += 1
    log("%s: %d hidden boxes, a visibility trace down through them hit %d before and %d after" % (path, done, hits_before, hits_after))
    return done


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
                if fix(world, path) > 0:
                    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, path)
                    log("%s saved %s" % (path, saved))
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
