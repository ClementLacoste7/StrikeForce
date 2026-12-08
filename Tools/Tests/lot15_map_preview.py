"""
Lot 15: captures the preview picture of Quarry Outpost (setup screen, loading screen, scoreboard) from the review camera
"Preview" of the level: nobody in view, no UI. Run on a quick match of the level:

    UnrealEditor.exe StrikeForce.uproject "/Game/Maps/L_QuarryOutpost?QuickMatch?Bots=1?NoAllies" -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot15_map_preview.py"

Writes a HighresScreenshot in Saved/Screenshots, then quits. It is resized to 1920 x 1080, saved as
Tools/AssetSetup/data/menu/T_UI_Map_QuarryOutpost.png and imported by import_lot15_map_preview.py.
"""
import time
import unreal

state = {"world": None, "pc": None}


def wait(seconds):
    end = time.time() + seconds
    while time.time() < end:
        yield


def runner():
    t0 = time.time()
    while time.time() - t0 < 90 and not state["world"]:
        for pc in unreal.ObjectIterator(unreal.PlayerController):
            if "Default__" not in pc.get_name() and pc.get_world() and pc.get_world().get_name().startswith("L_QuarryOutpost") and pc.get_controlled_pawn():
                state.update(world=pc.get_world(), pc=pc)
        yield
    world, pc = state["world"], state["pc"]
    yield from wait(3.0)
    for bot in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ShooterNPC):
        c = bot.get_controller()
        if c:
            c.un_possess()
        bot.get_component_by_class(unreal.CharacterMovementComponent).set_component_tick_enabled(False)
        bot.set_actor_hidden_in_game(True)
    pc.get_controlled_pawn().set_actor_hidden_in_game(True)
    for weapon in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ShooterWeapon):
        weapon.set_actor_hidden_in_game(True)
    cams = [a for a in unreal.GameplayStatics.get_all_actors_with_tag(world, "SF_ReviewCamera") if "Preview" in [str(t) for t in a.tags]]
    pc.set_view_target_with_blend(cams[0], 0.0)
    unreal.SystemLibrary.execute_console_command(world, "DisableAllScreenMessages", pc)
    yield from wait(4.0)
    unreal.SystemLibrary.execute_console_command(world, "HighResShot 2", pc)
    unreal.log_warning("[lot15_preview] shot")
    yield from wait(2.0)
    unreal.SystemLibrary.quit_game(world, pc, unreal.QuitPreference.QUIT, False)


generator = runner()


def tick(delta):
    try:
        next(generator)
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(handle)
    except Exception:
        import traceback
        unreal.log_error("[lot15_preview] " + traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)


handle = unreal.register_slate_post_tick_callback(tick)
