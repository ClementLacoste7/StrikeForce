"""
Lot 14: captures the preview picture of the Industrial map for the match setup screen, the loading screen and the scoreboard:
no character in view (the bots and the player are hidden), no UI. Run on a quick match of the level:

    UnrealEditor.exe StrikeForce.uproject "/Game/Maps/Industrial?QuickMatch?Bots=1?NoAllies" -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot14_map_preview.py"

Writes HighresScreenshot files in Saved/Screenshots (one per composition), then quits. The chosen one is resized to 1920 x 1080
and saved as Tools/AssetSetup/data/menu/T_UI_Map_Industrial.png, imported by import_lot14_menu_assets.py.
"""
import math, time
import unreal

state = {"world": None, "pc": None}

COMPOSITIONS = [
    # name, camera location, look at, field of view
    ("warehouse", (-2470, -360, 140), (0, 260, 215), 55.0),
    ("central", (-3700, 0, 420), (0, 0, 160), 70.0),
    ("mezzanine", (-1200, 1500, 520), (1500, -600, 120), 70.0),
]


def wait(seconds):
    end = time.time() + seconds
    while time.time() < end:
        yield


def runner():
    t0 = time.time()
    while time.time() - t0 < 60 and not state["world"]:
        for pc in unreal.ObjectIterator(unreal.PlayerController):
            if "Default__" not in pc.get_name() and pc.get_world() and pc.get_world().get_name() == "Industrial" and pc.get_controlled_pawn():
                state.update(world=pc.get_world(), pc=pc)
        yield
    world, pc = state["world"], state["pc"]
    yield from wait(3.0)
    # nobody in view: bots frozen and hidden, the player and the weapons hidden
    for bot in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ShooterNPC):
        c = bot.get_controller()
        if c:
            c.un_possess()
        bot.get_component_by_class(unreal.CharacterMovementComponent).set_component_tick_enabled(False)
        bot.set_actor_hidden_in_game(True)
    pc.get_controlled_pawn().set_actor_hidden_in_game(True)
    for weapon in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ShooterWeapon):
        weapon.set_actor_hidden_in_game(True)
    cam = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.AmbientSound)[0]
    cam.get_editor_property("root_component").set_mobility(unreal.ComponentMobility.MOVABLE)
    for name, loc, target, fov in COMPOSITIONS:
        l = unreal.Vector(*loc)
        d = (unreal.Vector(*target) - l).normal()
        rot = unreal.Rotator(pitch=math.degrees(math.asin(d.z)), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0)
        cam.set_actor_location_and_rotation(l, rot, False, True)
        pc.set_view_target_with_blend(cam, 0.0)
        pc.player_camera_manager.set_editor_property("default_fov", fov)
        yield from wait(2.5)
        unreal.SystemLibrary.execute_console_command(world, "HighResShot 2", pc)
        unreal.log_warning("[lot14_preview] shot " + name)
        yield from wait(1.5)
    unreal.SystemLibrary.quit_game(world, pc, unreal.QuitPreference.QUIT, False)


generator = runner()


def tick(delta):
    try:
        next(generator)
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(handle)
    except Exception:
        import traceback
        unreal.log_error("[lot14_preview] " + traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)


handle = unreal.register_slate_post_tick_callback(tick)
