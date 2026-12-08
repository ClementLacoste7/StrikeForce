"""
Strike Force - smoke test of a project with or without the third-party packs (in game, -game).

    UnrealEditor.exe <project>.uproject /Game/Maps/L_PublicDemo -game -EnablePlugins=PythonScriptPlugin
                     -ExecCmds="py <path>/Tools/Publish/public_smoke.py"

(Tools/Publish/run_public_smoke.ps1 launches it and gathers the screenshots; Tools/Automation/run_probe.ps1 -Probe
Tools/Publish/public_smoke.py does the same on the main project.)

Writes SF_PROBE_DIR/probe_<SF_PROBE_TAG>.json: checks, steps, measures, errors and the names of the screenshots taken,
in the order they were taken. What it looks at depends on the map the game starts on:
- L_PublicDemo: the free camera of the engine is there, the models of the yard are drawn (static meshes with a mesh),
  three views (from the camera start, from above, close to the first row);
- MainMenu: the menu, its music, the credits screen; with SF_SMOKE_MATCH=1 it then opens a quick match on Quarry
  Outpost R4 and plays SF_SMOKE_SECONDS seconds of it (25 by default): without the packs the game must keep running;
- any other map: SF_SMOKE_SECONDS seconds, one view.
On every map: the packs the project misses (UStrikeForceContentCheck) and the game mode, pawn and controller in use.
"""
import json
import os
import time
import traceback

import unreal

OUT = os.path.join(os.environ.get("SF_PROBE_DIR", unreal.Paths.project_saved_dir()), "probe_%s.json" % os.environ.get("SF_PROBE_TAG", "smoke"))
SECONDS = float(os.environ.get("SF_SMOKE_SECONDS", "25"))
MATCH = os.environ.get("SF_SMOKE_MATCH", "0") == "1"
MATCH_URL = "/Game/Maps/L_QuarryOutpost_R4?QuickMatch?Score=50?Time=10?Mode=TDM?Bots=5?Difficulty=Normal?Class=Assault"
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
state = {"handle": None, "gen": None, "pc": None}


def save():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(log, fh, indent=1, default=str)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[public_smoke] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
    unreal.log_warning("[public_smoke] %s %s | %s" % ("PASS" if ok else "FAIL", name, detail))
    save()


def measure(key, value):
    log["measures"][key] = value
    save()


def find_pc(name=None):
    """The player controller of the game world (with its camera manager: the one that plays), of the map name if given"""
    for obj in unreal.ObjectIterator(unreal.PlayerController):
        if "Default__" in obj.get_name():
            continue
        try:
            w = obj.get_world()
        except Exception:
            continue
        if w and obj.get_editor_property("player_camera_manager") and (name is None or w.get_name() == name):
            return obj
    return None


def pc():
    return state.get("pc")


def world():
    controller = pc()
    try:
        return controller.get_world() if controller else None
    except Exception:
        return None


def wait(seconds):
    end = time.time() + seconds
    while time.time() < end:
        yield


def frames(n):
    for _ in range(n):
        yield


def shot(name):
    unreal.SystemLibrary.execute_console_command(world(), "shot showui", pc())
    log["shots"].append(name)
    save()
    yield from frames(10)


def wait_world(name=None, timeout=120.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        controller = find_pc(name)
        if controller:
            state["pc"] = controller
            return
        yield
    note("no world %s after %.0f s" % (name, timeout))


def describe(tag):
    w = world()
    controller = pc()
    pawn = controller.get_controlled_pawn() if controller else None
    mode = unreal.GameplayStatics.get_game_mode(w) if w else None
    out = {"map": w.get_name() if w else None, "game_mode": mode.get_class().get_name() if mode else None,
           "pawn": pawn.get_class().get_name() if pawn else None, "controller": controller.get_class().get_name() if controller else None}
    measure(tag, out)
    return out


def view(name, location, rotation):
    controller = pc()
    pawn = controller.get_controlled_pawn() if controller else None
    if pawn:
        pawn.set_actor_location(unreal.Vector(*location), False, True)
    if controller:
        controller.set_control_rotation(unreal.Rotator(*rotation))
    yield from wait(1.5)
    yield from shot(name)


def demo():
    yield from wait(4.0)
    info = describe("demo")
    check("the demo map runs with the free camera of the engine", info["map"] == "L_PublicDemo" and info["pawn"] == "DefaultPawn", info)
    meshes = [a for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.StaticMeshActor)]
    drawn = [a for a in meshes if a.get_component_by_class(unreal.StaticMeshComponent).static_mesh]
    measure("demo_meshes", {"actors": len(meshes), "with_mesh": len(drawn)})
    check("every model of the yard has its mesh", len(meshes) >= 30 and len(drawn) == len(meshes), "%d of %d" % (len(drawn), len(meshes)))
    # unreal.Rotator(roll, pitch, yaw)
    yield from view("demo_start", (150.0, 0.0, 180.0), (0.0, 0.0, 0.0))
    yield from view("demo_above", (-500.0, 0.0, 1500.0), (0.0, -42.0, 0.0))
    yield from view("demo_row", (380.0, -500.0, 170.0), (0.0, -14.0, 0.0))


def menu():
    yield from wait(5.0)
    describe("menu")
    found = None
    for obj in unreal.ObjectIterator(unreal.ShooterMainMenuUI):
        if "Default__" not in obj.get_name() and obj.get_world() == world():
            found = obj
    audio = None
    for obj in unreal.ObjectIterator(unreal.StrikeForceAudioSubsystem):
        if "Default__" not in obj.get_name():
            audio = obj
    music = {"menu": bool(found), "playing": bool(audio and audio.is_menu_music_playing()),
             "sound": str(audio.get_menu_music_sound_path()) if audio else ""}
    check("the main menu is shown and plays its music", music["menu"] and music["playing"] and "SW_SF_Music_Menu" in music["sound"], music)
    yield from shot("menu_home")
    if found:
        found.show_credits(True)
        yield from wait(1.2)
        credits = found.get_credits()
        lines = credits.get_line_count() if credits else 0
        check("the credits screen shows the credits file", lines >= 30, "%d lines" % lines)
        yield from shot("menu_credits")
        found.show_credits(False)
        yield from wait(0.6)
    if MATCH:
        note("opening a quick match on Quarry Outpost R4")
        unreal.SystemLibrary.execute_console_command(world(), "open " + MATCH_URL, pc())
        yield from wait(2.0)
        yield from wait_world("L_QuarryOutpost_R4")
        yield from wait(SECONDS)
        info = describe("match")
        check("a quick match on Quarry Outpost R4 keeps running for %.0f s" % SECONDS, info["map"] == "L_QuarryOutpost_R4", info)
        yield from shot("match")


def other():
    yield from wait(SECONDS)
    describe("map")
    yield from shot("map")


def run():
    yield from wait_world()
    missing = list(unreal.StrikeForceContentCheck.get_missing_packs())
    measure("missing_packs", missing)
    note("%d of %d third-party packs missing" % (len(missing), unreal.StrikeForceContentCheck.get_pack_count()))
    name = world().get_name()
    if name == "L_PublicDemo":
        yield from demo()
    elif name == "MainMenu":
        yield from menu()
    else:
        yield from other()


def tick(_delta):
    try:
        next(state["gen"])
        return
    except StopIteration:
        note("[SF_SMOKE_DONE]")
    except Exception:
        log["errors"].append(traceback.format_exc())
        note("[SF_SMOKE_DONE] with an exception")
    unreal.unregister_slate_post_tick_callback(state["handle"])
    if world():
        unreal.SystemLibrary.quit_game(world(), pc(), unreal.QuitPreference.QUIT, False)
    else:
        unreal.SystemLibrary.execute_console_command(None, "quit")


state["gen"] = run()
state["handle"] = unreal.register_slate_post_tick_callback(tick)
