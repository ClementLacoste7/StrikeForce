"""
Strike Force - the project opened in the editor, with or without the third-party packs (full editor).

    UnrealEditor.exe <project>.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities
                     -ExecCmds="py <path>/Tools/Publish/public_editor_check.py" -unattended

(Tools/Publish/run_public_smoke.ps1 -Mode editor launches it.)

Once the editor has drawn a few frames, it notes the packs the project misses (UStrikeForceContentCheck), the map the
editor opened on, then opens L_PublicDemo and the main menu map and counts what they hold: actors, static meshes, static
meshes whose mesh is missing. Writes SF_PROBE_DIR/probe_<SF_PROBE_TAG>.json and quits when SF_QUIT_EDITOR=1.
"""
import json
import os
import traceback

import unreal

OUT = os.path.join(os.environ.get("SF_PROBE_DIR", unreal.Paths.project_saved_dir()), "probe_%s.json" % os.environ.get("SF_PROBE_TAG", "editor"))
MAPS = ["/Game/Maps/L_PublicDemo", "/Game/Maps/MainMenu"]
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
state = {"tick": 0, "handle": None}
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
    unreal.log_warning("[public_editor_check] %s %s | %s" % ("PASS" if ok else "FAIL", name, detail))


def count_level():
    actors = eas.get_all_level_actors()
    meshes = [a for a in actors if isinstance(a, unreal.StaticMeshActor)]
    empty = [a.get_actor_label() for a in meshes if not a.get_component_by_class(unreal.StaticMeshComponent).static_mesh]
    return {"actors": len(actors), "static_meshes": len(meshes), "without_mesh": len(empty), "first_without_mesh": empty[:5]}


def run():
    missing = list(unreal.StrikeForceContentCheck.get_missing_packs())
    log["measures"]["missing_packs"] = missing
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    log["measures"]["startup_map"] = world.get_name() if world else None
    check("the editor is open on a map", world is not None, log["measures"]["startup_map"])
    for path in MAPS:
        opened = unreal.EditorLoadingAndSavingUtils.load_map(path)
        counts = count_level() if opened else {}
        log["measures"][path] = counts
        if path.endswith("L_PublicDemo"):
            check("L_PublicDemo opens with every mesh", opened is not None and counts["static_meshes"] >= 30 and counts["without_mesh"] == 0, counts)
        else:
            check("%s opens" % path, opened is not None, counts)


def tick(_delta):
    state["tick"] += 1
    if state["tick"] < 60:
        return
    unreal.unregister_slate_post_tick_callback(state["handle"])
    try:
        run()
    except Exception:
        log["errors"].append(traceback.format_exc())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(log, fh, indent=1, default=str)
    unreal.log_warning("[public_editor_check] [SF_EDITOR_CHECK_DONE] %d checks, %d failed, %d errors"
                       % (len(log["checks"]), sum(1 for c in log["checks"] if not c["ok"]), len(log["errors"])))
    if os.environ.get("SF_QUIT_EDITOR") == "1":
        unreal.SystemLibrary.quit_editor()


state["handle"] = unreal.register_slate_post_tick_callback(tick)
