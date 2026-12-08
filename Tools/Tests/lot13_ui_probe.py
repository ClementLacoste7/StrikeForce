"""
Lot 13: in-game probe of the user interface. Takes the captures of every screen and checks that the UI shows the real game
values. Run before and after the UI overhaul, on the main menu level and on the Industrial level:

    UnrealEditor.exe StrikeForce.uproject /Game/Maps/MainMenu -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot13_ui_probe.py"
    (same with /Game/Maps/Industrial)

Nothing is saved: the settings screen is closed with "discard". Captures go to Saved/Screenshots in the order of the "shots"
list of Saved/Lot13/probe_<SF_PROBE_TAG>.json. SF_PROBE_PARTS=<names> runs only some parts.
In the game level the bots are frozen (no controller, no movement): the probe kills one with a real damage event
(GameplayStatics.ApplyDamage) to show the score and kill feed, and damages the player the same way.
"""
import json, os, time, math
import unreal

TAG = os.environ.get("SF_PROBE_TAG", "run")
OUT = unreal.Paths.project_saved_dir() + "Lot13/probe_%s.json" % TAG
os.makedirs(os.path.dirname(OUT), exist_ok=True)
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
ONLY = [p for p in os.environ.get("SF_PROBE_PARTS", "").split(",") if p]
state = {"world": None, "pc": None, "pawn": None, "bots": []}


def save():
    json.dump(log, open(OUT, "w", encoding="utf-8"), indent=1)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[lot13_probe] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:600]})
    unreal.log_warning("[lot13_probe] %s %s %s" % ("PASS" if ok else "FAIL", name, str(detail)[:200]))
    save()


def measure(key, value):
    log["measures"][key] = value
    save()


def world():
    return state["world"]


def now():
    return unreal.GameplayStatics.get_real_time_seconds(world())


def wait(seconds):
    end = now() + seconds
    while now() < end:
        yield


def frames(n):
    for _ in range(n):
        yield


def console(command):
    unreal.SystemLibrary.execute_console_command(world(), command, state["pc"])


def shot(name):
    console("shot showui")
    log["shots"].append(name)
    save()
    yield from frames(8)


def find_widget(cls):
    for w in unreal.ObjectIterator(cls):
        if "Default__" in w.get_name():
            continue
        try:
            if w.get_world() == world() and w.is_in_viewport() or (w.get_parent() is not None):
                return w
        except Exception:
            pass
    return None


def text_of(widget, name):
    try:
        w = widget.find_named_widget(name) if hasattr(widget, "find_named_widget") else widget.get_widget_from_name(name)
        return str(w.get_text()) if w else None
    except Exception:
        return None


def pawn():
    p = state["pc"].get_controlled_pawn()
    if p:
        state["pawn"] = p
    return state["pawn"]


# =====================================================================================================================

def setup():
    t0 = time.time()
    while time.time() - t0 < 60:
        for pc in unreal.ObjectIterator(unreal.PlayerController):
            if "Default__" in pc.get_name():
                continue
            w = pc.get_world()
            if w and w.get_name() in ("MainMenu", "Industrial"):
                state.update(world=w, pc=pc)
                break
        if state["world"]:
            break
        yield
    if not state["world"]:
        raise RuntimeError("no world")
    yield from wait(2.5)
    note("world %s, pawn %s" % (world().get_name(), pawn().get_name() if pawn() else None))


def menu():
    menu_ui = None
    t0 = time.time()
    while menu_ui is None and time.time() - t0 < 20:
        menu_ui = find_widget(unreal.ShooterMainMenuUI)
        yield
    check("main menu shown", menu_ui is not None)
    if not menu_ui:
        return
    yield from wait(1.5)
    yield from shot("menu_main")
    names = ["PlayButton", "SettingsButton", "CreditsButton", "ProfileButton", "QuitButton"]
    present = {n: menu_ui.find_named_widget(n) is not None for n in names}
    measure("menu_buttons", present)
    # credits page, when the menu has one
    credits = menu_ui.find_named_widget("CreditsButton")
    if credits:
        credits.on_clicked.broadcast()
        yield from wait(0.8)
        yield from shot("menu_credits")
        back = menu_ui.find_named_widget("CreditsBackButton")
        if back:
            back.on_clicked.broadcast()
        yield from wait(0.6)
    # settings from the main menu, every tab
    menu_ui.find_named_widget("SettingsButton").on_clicked.broadcast()
    yield from wait(0.8)
    settings = menu_ui.get_settings_ui()
    check("settings open from the main menu", settings is not None)
    if settings:
        for tab in range(6):
            settings.show_tab(tab)
            yield from wait(0.35)
            yield from shot("menu_settings_tab_%d" % tab)
        # graphics (Lot 13): a change is pending, the revert brings the saved value back. Nothing is applied
        if hasattr(settings, "step_graphics_option"):
            us = unreal.GameUserSettings.get_game_user_settings()
            option = unreal.StrikeForceGraphicsOption.TEXTURE_QUALITY
            before = str(us.get_graphics_option_text(option))
            settings.show_tab(2)
            delta = -1 if us.get_graphics_option_index(option) > 0 else 1
            settings.step_graphics_option(option, delta)
            yield from wait(0.4)
            changed = str(us.get_graphics_option_text(option))
            pending = us.has_unapplied_player_settings()
            yield from shot("menu_settings_graphics_pending")
            settings.revert_changes()
            yield from wait(0.3)
            after = str(us.get_graphics_option_text(option))
            check("graphics: a change is pending, the revert restores it", pending and changed != before and after == before and not us.has_unapplied_player_settings(), [before, changed, after, pending])
            options = {}
            for name in ("RESOLUTION", "WINDOW_MODE", "OVERALL_QUALITY", "TEXTURE_QUALITY", "SHADOW_QUALITY", "EFFECTS_QUALITY", "POST_PROCESS_QUALITY", "VIEW_DISTANCE", "ANTI_ALIASING", "V_SYNC", "FRAME_RATE_LIMIT"):
                o = getattr(unreal.StrikeForceGraphicsOption, name, None)
                if o is not None:
                    options[name] = [str(us.get_graphics_option_text(o)), us.get_graphics_option_index(o), us.get_graphics_option_count(o)]
            measure("graphics_options", options)
            # Tab is a fixed control since Lot 13: a rebind onto it is refused
            settings.show_tab(0)
            settings.start_rebind(unreal.StrikeForceKeyAction.RELOAD)
            yield from frames(3)
            key = unreal.Key()
            key.import_text("Tab")
            result = settings.submit_rebind_key(key)
            settings.cancel_rebind()
            check("controls: a rebind onto Tab (scoreboard) is refused", "CONFLICT" in str(result).upper(), result)
        settings.discard_and_close()
        yield from wait(0.6)
    check("settings closed, menu back", not menu_ui.is_settings_open())
    yield from shot("menu_back_from_settings")


def freeze_bots():
    state["bots"] = list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC))
    for n in state["bots"]:
        c = n.get_controller()
        if c:
            c.un_possess()
        m = n.get_component_by_class(unreal.CharacterMovementComponent)
        m.stop_movement_immediately()
        m.set_component_tick_enabled(False)


def pose_bot(bot, x, y, face_x, face_y):
    bot.set_actor_location(unreal.Vector(x, y, 100.0), False, True)
    bot.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=math.degrees(math.atan2(face_y - y, face_x - x)), roll=0.0), True)


def hud():
    freeze_bots()
    p = pawn()
    try:
        p.set_editor_property("can_be_damaged", True)
    except Exception:
        pass
    # warehouse north aisle: the player looks east, two bots ahead
    p.set_actor_location(unreal.Vector(-2000.0, 1050.0, 120.0), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=0.0, roll=0.0))
    for i, n in enumerate(state["bots"][:2]):
        pose_bot(n, -1000.0 + 500 * i, 1000.0 + 120 * i, -2000.0, 1050.0)
    for i, n in enumerate(state["bots"][2:]):
        pose_bot(n, 4400.0, -1200.0 + 600 * i, 5000.0, 0.0)
    yield from wait(1.5)
    for slot, label in ((0, "rifle"), (1, "pistol"), (2, "smg"), (3, "sr96")):
        p.do_equip_weapon_slot(slot)
        yield from wait(1.8)
        w = p.get_current_weapon()
        measure("weapon_%s" % label, {"name": str(w.get_weapon_name()), "magazine": w.get_bullet_count() if hasattr(w, "get_bullet_count") else None})
        yield from shot("hud_%s" % label)
    # weapon switch transition, mid way
    p.do_equip_weapon_slot(2)
    yield from wait(0.12)
    yield from shot("hud_switch_mid")
    yield from wait(1.6)
    # reload, mid way
    p.do_start_firing()
    yield from wait(0.5)
    p.do_stop_firing()
    yield from wait(0.2)
    p.do_reload()
    yield from wait(0.7)
    yield from shot("hud_smg_reload")
    yield from wait(2.0)
    # SR96 scope
    p.do_equip_weapon_slot(3)
    yield from wait(1.8)
    p.do_start_aiming()
    yield from wait(1.2)
    yield from shot("hud_sr96_scope")
    p.do_stop_aiming()
    yield from wait(0.6)
    p.do_equip_weapon_slot(0)
    yield from wait(1.6)
    # damage taken: real damage event, from a bot
    bot = state["bots"][0] if state["bots"] else None
    def hp():
        return p.get_current_hp() if hasattr(p, "get_current_hp") else None
    hp0 = hp()
    unreal.GameplayStatics.apply_damage(p, 180.0, None, bot, None)
    yield from wait(0.15)
    yield from shot("hud_damage")
    hp1 = hp()
    measure("player_hp", [hp0, hp1])
    yield from wait(1.5)
    unreal.GameplayStatics.apply_damage(p, 200.0, None, bot, None)
    yield from wait(0.8)
    yield from shot("hud_critical_health")
    measure("player_hp_critical", hp())
    # elimination of a bot by the player: score and kill feed
    if len(state["bots"]) > 1:
        target = state["bots"][1]
        unreal.GameplayStatics.apply_damage(target, 1000.0, state["pc"], p, None)
        yield from wait(0.6)
        yield from shot("hud_kill_feed")
    gs = unreal.GameplayStatics.get_game_state(world())
    measure("team_scores", [gs.get_team_score(0), gs.get_team_score(1)])
    # scoreboard (Lot 13), while held
    if hasattr(state["pc"], "set_scoreboard_visible"):
        state["pc"].set_scoreboard_visible(True)
        yield from wait(0.5)
        yield from shot("hud_scoreboard")
        state["pc"].set_scoreboard_visible(False)
        yield from wait(0.3)
        check("scoreboard hidden, game input kept", not state["pc"].is_scoreboard_visible())
    if hasattr(gs, "get_participants"):
        rows = [[str(r.display_name), r.team, r.kills, r.deaths, r.is_local_player] for r in gs.get_participants()]
        measure("participants", rows)
    yield from wait(4.0)
    yield from shot("hud_after_notifications")


def pause():
    pc = state["pc"]
    pc.open_pause_menu()
    yield from wait(0.8)
    menu_ui = pc.get_pause_menu_ui()
    check("pause menu open", menu_ui is not None)
    if not menu_ui:
        return
    yield from shot("pause_menu")
    menu_ui.find_named_widget("SettingsButton").on_clicked.broadcast()
    yield from wait(0.8)
    settings = menu_ui.get_settings_ui()
    if settings:
        for tab in range(6):
            settings.show_tab(tab)
            yield from wait(0.35)
            yield from shot("pause_settings_tab_%d" % tab)
        settings.discard_and_close()
        yield from wait(0.5)
    pc.close_pause_menu()
    yield from wait(0.8)
    check("pause closed, game resumed", not pc.is_pause_menu_open() and not unreal.GameplayStatics.is_game_paused(world()))


def match_end():
    gm = unreal.GameplayStatics.get_game_mode(world())
    gm.end_match()
    yield from wait(2.0)
    yield from shot("match_end")


def background():
    """Frames for the main menu background (no UI): the warehouse in the late sun, the squad of operators posed in it"""
    freeze_bots()
    cam = None
    for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.AmbientSound):
        cam = a
        break
    cam.get_editor_property("root_component").set_mobility(unreal.ComponentMobility.MOVABLE)
    pawn().set_actor_location(unreal.Vector(-4300.0, -1000.0, 120.0), False, True)
    bots = state["bots"]
    compositions = [
        # name, camera, look at, bot positions (x, y), bots face, field of view
        ("g", (-2470, -360, 140), (0, 260, 215), [(-2040, -150), (-1880, 30), (-1800, -240)], (-2470, -360), 50.0),
    ]
    for name, loc, target, positions, face, fov in compositions:
        for i, n in enumerate(bots[:3]):
            x, y = positions[i]
            pose_bot(n, x, y, face[0] + 200 * (i - 1), face[1])
        l = unreal.Vector(*loc)
        t = unreal.Vector(*target)
        d = (t - l).normal()
        rot = unreal.Rotator(pitch=math.degrees(math.asin(d.z)), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0)
        cam.set_actor_location_and_rotation(l, rot, False, True)
        state["pc"].set_view_target_with_blend(cam, 0.0)
        try:
            state["pc"].player_camera_manager.set_editor_property("default_fov", fov)
        except Exception as error:
            log["errors"].append("fov: " + str(error)[:120])
        yield from wait(2.5)
        console("HighResShot 2")
        log["shots"].append("background_" + name)
        save()
        yield from frames(8)


PARTS = {"menu": menu, "hud": hud, "pause": pause, "match_end": match_end, "background": background}


def runner():
    try:
        yield from setup()
        level = world().get_name()
        for name, part in PARTS.items():
            if ONLY and name not in ONLY:
                continue
            if (level == "MainMenu") != (name == "menu"):
                continue
            if name == "background" and "background" not in ONLY:
                continue
            note("part " + name)
            try:
                yield from part()
            except Exception:
                import traceback
                log["errors"].append(name + ": " + traceback.format_exc()[-1500:])
                save()
    except Exception:
        import traceback
        log["errors"].append(traceback.format_exc()[-1500:])
    note("done")
    yield from frames(10)
    unreal.SystemLibrary.quit_game(world(), state["pc"], unreal.QuitPreference.QUIT, False) if world() else None


generator = runner()


def tick(delta):
    try:
        next(generator)
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(handle)
    except Exception:
        import traceback
        log["errors"].append(traceback.format_exc()[-1500:])
        save()
        unreal.unregister_slate_post_tick_callback(handle)


handle = unreal.register_slate_post_tick_callback(tick)
