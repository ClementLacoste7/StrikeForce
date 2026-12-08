"""
Lot 14: in-game probe of the player flow: main menu -> match setup -> match -> results -> replay / main menu.
Runs in one launch of the game, on the MainMenu level, through the real widgets (their buttons are clicked by broadcasting
their OnClicked event) and the real level loads:

    UnrealEditor.exe StrikeForce.uproject /Game/Maps/MainMenu -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot14_flow_probe.py"

Test A  start: menu first, no match, no bot, menu music, cursor, navigation (settings tabs; no credits since Lot 15)
Test B  setup of a deathmatch through the buttons (mode, bots, difficulty, limits), launch, rules really applied
Test D1 deathmatch won by the player (real damage events, the player as instigator), result screen, replay: reset
Test D2 deathmatch lost (a bot reaches the limit), back to the main menu: music back, one single music component
Test C  setup of a team deathmatch, teams and bots, friendly fire ignored, HUD with the four weapons, scoreboard, victory

The bots are frozen (controller removed) only for the captures and the scripted eliminations; the first seconds of each
match run with the real AI. Writes Saved/Lot14/probe_<SF_PROBE_TAG>.json; captures go to Saved/Screenshots in the order of
its "shots" list. SF_PROBE_PARTS=<a,b,dm,dm2,tdm> runs only some parts.
"""
import json, os, time, math
import unreal

TAG = os.environ.get("SF_PROBE_TAG", "run")
OUT = unreal.Paths.project_saved_dir() + "Lot14/probe_%s.json" % TAG
os.makedirs(os.path.dirname(OUT), exist_ok=True)
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
ONLY = [p for p in os.environ.get("SF_PROBE_PARTS", "").split(",") if p]
state = {"world": None, "pc": None}


def save():
    json.dump(log, open(OUT, "w", encoding="utf-8"), indent=1)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[lot14_probe] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:700]})
    unreal.log_warning("[lot14_probe] %s %s %s" % ("PASS" if ok else "FAIL", name, str(detail)[:240]))
    save()


def measure(key, value):
    log["measures"][key] = value
    save()


def wait(seconds):
    end = time.time() + seconds
    while time.time() < end:
        yield


def frames(n):
    for _ in range(n):
        yield


def find_world(names, timeout=60.0, exclude=None):
    """Waits for a player controller in a world of the given names (after a level load) and keeps it"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        for pc in unreal.ObjectIterator(unreal.PlayerController):
            if "Default__" in pc.get_name():
                continue
            try:
                w = pc.get_world()
            except Exception:
                continue
            if w and w.get_name() in names and w != exclude and pc.get_editor_property("player_camera_manager"):
                state.update(world=w, pc=pc)
                return True
        yield
    return False


def world():
    return state["world"]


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
            if w.get_world() == world() and (w.is_in_viewport() or w.get_parent() is not None):
                return w
        except Exception:
            pass
    return None


def count_widgets(cls):
    n = 0
    for w in unreal.ObjectIterator(cls):
        if "Default__" in w.get_name():
            continue
        try:
            if w.get_world() == world() and w.is_in_viewport():
                n += 1
        except Exception:
            pass
    return n


def audio():
    # the audio subsystem of the game instance (one per game instance, kept across level loads)
    gi = unreal.GameplayStatics.get_game_instance(world())
    for a in unreal.ObjectIterator(unreal.StrikeForceAudioSubsystem):
        if "Default__" not in a.get_name() and a.get_outer() == gi:
            return a
    return None


def game_instance():
    return unreal.GameplayStatics.get_game_instance(world())


def bots():
    return [b for b in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC)]


def live_bots():
    return [b for b in bots() if not b.is_dead()]


def gs():
    return unreal.GameplayStatics.get_game_state(world())


def participants():
    return [[str(r.display_name), r.team, r.kills, r.deaths, r.is_local_player, r.alive] for r in gs().get_participants()]


def click(widget):
    widget.on_clicked.broadcast()


def music_state():
    a = audio()
    return {"wanted": a.is_menu_music_wanted(), "playing": a.is_menu_music_playing(), "components": a.get_menu_music_component_count(), "starts": a.get_menu_music_start_count()}


def freeze_bots():
    for n in live_bots():
        c = n.get_controller()
        if c:
            c.un_possess()
        m = n.get_component_by_class(unreal.CharacterMovementComponent)
        m.stop_movement_immediately()
        m.set_component_tick_enabled(False)


def pawn():
    return state["pc"].get_controlled_pawn()


def texts_contain(words):
    """Texts of the text blocks on screen that contain one of the words (case insensitive)"""
    found = []
    for t in unreal.ObjectIterator(unreal.TextBlock):
        try:
            if t.get_world() != world():
                continue
            s = str(t.get_text())
        except Exception:
            continue
        if any(w.lower() in s.lower() for w in words):
            found.append(s)
    return found


# =====================================================================================================================

def test_a():
    """Start of the game: the main menu first"""
    ok = yield from find_world(("MainMenu",))
    check("A: the game starts on the MainMenu level", ok and world().get_name() == "MainMenu", world().get_name() if world() else None)
    yield from wait(2.5)
    menu = find_widget(unreal.ShooterMainMenuUI)
    check("A: main menu shown", menu is not None)
    p = pawn()
    check("A: no match, no character, no bot", not isinstance(p, unreal.ShooterCharacter) and len(bots()) == 0, [p.get_class().get_name() if p else None, len(bots())])
    check("A: mouse cursor shown", state["pc"].get_editor_property("show_mouse_cursor"))
    m = music_state()
    check("A: menu music started (one component)", m["wanted"] and m["playing"] and m["components"] == 1, m)
    yield from shot("a_menu_main")
    entries = {n: menu.find_named_widget(n) is not None for n in ("PlayButton", "SettingsButton", "QuitButton", "CreditsButton", "ProfileButton")}
    # since Lot 15 the credits live in Docs/CREDITS.md: no credits button nor page in the menu
    check("A: three main entries (JOUER, PARAMÈTRES, QUITTER), no credits", entries["PlayButton"] and entries["SettingsButton"] and entries["QuitButton"] and not entries["ProfileButton"] and not entries["CreditsButton"], entries)
    tool_credit = texts_contain(["assistance", "développé avec"])
    check("A: no development tool credit in the menu texts", not tool_credit, tool_credit)
    # settings: graphics, audio, controls
    click(menu.find_named_widget("SettingsButton"))
    yield from wait(0.8)
    settings = menu.get_settings_ui()
    check("A: settings open from the main menu", settings is not None)
    if settings:
        for tab, name in ((2, "graphics"), (3, "audio"), (0, "controls"), (1, "gameplay")):
            settings.show_tab(tab)
            yield from wait(0.45)
            yield from shot("a_settings_" + name)
        # the music volume follows the settings: preview a change, then discard it
        us = unreal.GameUserSettings.get_game_user_settings()
        before = us.get_volume_percent(unreal.StrikeForceVolume.MUSIC)
        us.set_volume_percent(unreal.StrikeForceVolume.MUSIC, 40)
        yield from wait(0.3)
        applied = audio().get_applied_volume(unreal.StrikeForceVolume.MUSIC)
        settings.discard_and_close()
        yield from wait(0.6)
        after = audio().get_applied_volume(unreal.StrikeForceVolume.MUSIC)
        check("A: the music volume setting drives the music class (preview, then discard)", abs(applied - 0.4) < 0.01 and abs(after - before / 100.0) < 0.01, [before, applied, after])
    check("A: settings closed, menu back, music still playing", not menu.is_settings_open() and music_state()["playing"], music_state())


def setup_screen():
    menu = find_widget(unreal.ShooterMainMenuUI)
    click(menu.find_named_widget("PlayButton"))
    yield from wait(0.8)
    setup = menu.get_match_setup()
    return menu, setup


def test_b():
    """Deathmatch set up through the buttons, then launched"""
    menu, setup = yield from setup_screen()
    check("B: JOUER opens the match setup, not the match", menu.is_setup_shown() and world().get_name() == "MainMenu")
    yield from shot("b_setup_default")
    gi = game_instance()
    start = gi.get_match_settings()
    measure("setup_default", str(start))
    # mode, bots, difficulty, limits: by the buttons
    click(setup.find_named_widget("Mode_DM"))
    for _ in range(start.bot_count - 5):
        click(setup.find_named_widget("BotsMinus"))
    click(setup.find_named_widget("Difficulty_0"))
    if not start.use_score_limit:
        click(setup.find_named_widget("ScoreToggle"))
    for _ in range((start.score_limit - 5) // 5):
        click(setup.find_named_widget("ScoreMinus"))
    if not start.use_time_limit:
        click(setup.find_named_widget("TimeToggle"))
    for _ in range(start.time_limit_minutes - 3):
        click(setup.find_named_widget("TimeMinus"))
    yield from wait(0.5)
    s = gi.get_match_settings()
    expected = (s.mode == unreal.ShooterMatchMode.DEATHMATCH and s.bot_count == 5 and s.difficulty == unreal.ShooterBotDifficulty.EASY
                and s.use_score_limit and s.score_limit == 5 and s.use_time_limit and s.time_limit_minutes == 3)
    measure("setup_dm", str(s))
    check("B: the setup buttons change the settings kept by the game instance", expected, str(s))
    yield from shot("b_setup_deathmatch")
    # back keeps the choices
    click(setup.find_named_widget("SetupBackButton"))
    yield from wait(0.6)
    check("B: RETOUR shows the menu again, the choices are kept", not menu.is_setup_shown() and gi.get_match_settings().bot_count == 5)
    yield from shot("b_menu_next_match")
    menu, setup = yield from setup_screen()
    check("B: the setup shows the kept choices", setup.get_shown_settings().bot_count == 5 and setup.get_shown_settings().mode == unreal.ShooterMatchMode.DEATHMATCH)
    # launch, twice: one single level load
    old_world = world()
    click(setup.find_named_widget("LaunchButton"))
    click(setup.find_named_widget("LaunchButton"))
    # Lot 16: the class screen comes between the setup and the launch
    yield from wait(0.5)
    if menu.is_class_select_shown():
        click(menu.get_class_select().find_named_widget("ClassConfirmButton"))
        click(menu.get_class_select().find_named_widget("ClassConfirmButton"))
    yield from wait(0.35)
    check("B: LANCER shows the loading screen and fades the music out", menu.is_launching() and not audio().is_menu_music_wanted(), music_state())
    yield from shot("b_loading")
    ok = yield from find_world(("Industrial",), 90.0, exclude=old_world)
    check("B: the match level is loaded", ok and world().get_name() == "Industrial")
    yield from wait(3.0)
    g = gs()
    bot_list = bots()
    teams = sorted(b.get_team_byte() for b in bot_list)
    diffs = [round(b.get_difficulty().aim_variance_scale, 2) for b in bot_list]
    measure("dm_start", {"mode": str(g.get_match_mode()), "target": g.get_target_score(), "remaining": g.get_remaining_match_time(), "bots": len(bot_list), "teams": teams, "aim_scales": diffs, "participants": participants()})
    check("B: deathmatch rules applied (mode, limit 5, 3 minutes)", g.get_match_mode() == unreal.ShooterMatchMode.DEATHMATCH and g.get_target_score() == 5 and 170 < g.get_remaining_match_time() <= 180, [str(g.get_match_mode()), g.get_target_score(), g.get_remaining_match_time()])
    check("B: 5 bots spawned, all opponents, difficulty Easy (aim x1.7)", len(bot_list) == 5 and all(abs(d - 1.7) < 0.01 for d in diffs), [len(bot_list), teams, diffs])
    check("B: the player and the 5 bots are participants", len(g.get_participants()) == 6, participants())
    yield from wait(1.5)
    check("B: no menu music during the match", not music_state()["wanted"] and not music_state()["playing"], music_state())
    check("B: one match HUD, one weapon HUD", count_widgets(unreal.ShooterMatchHUD) == 1 and count_widgets(unreal.ShooterWeaponHUD) == 1, [count_widgets(unreal.ShooterMatchHUD), count_widgets(unreal.ShooterWeaponHUD)])


def kill_by(victim, killer_pawn):
    controller = killer_pawn.get_controller() if killer_pawn else None
    unreal.GameplayStatics.apply_damage(victim, 1000.0, controller, killer_pawn, None)


def test_dm():
    """Deathmatch: the real AI first, then a victory of the player, the result screen and the replay"""
    # real AI: wait (40 s at most) for a bot to eliminate another bot
    t0 = time.time()
    while time.time() - t0 < 40:
        rows = participants()
        bot_kills = sum(r[2] for r in rows if not r[4])
        player_deaths = sum(r[3] for r in rows if r[4])
        if bot_kills > player_deaths:
            break
        yield from wait(0.5)
    measure("dm_bot_fight_seconds", round(time.time() - t0, 1))
    measure("dm_after_ai", rows)
    check("B: deathmatch, the bots fight each other too (bot eliminations beyond the player's deaths)", bot_kills > player_deaths, [bot_kills, player_deaths, rows])
    p = pawn()
    p.set_actor_location(unreal.Vector(-2000.0, 1050.0, 120.0), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=0.0, roll=0.0))
    freeze_bots()
    yield from wait(1.0)
    yield from shot("dm_hud")
    state["pc"].set_scoreboard_visible(True)
    yield from wait(0.6)
    yield from shot("dm_scoreboard")
    state["pc"].set_scoreboard_visible(False)
    # the player eliminates bots up to the limit
    t0 = time.time()
    while not gs().has_match_result() and time.time() - t0 < 40:
        targets = live_bots()
        if targets:
            kill_by(targets[0], pawn())
        yield from wait(0.4)
    g = gs()
    local = g.get_local_participant_index()
    measure("dm_end", {"winner": g.get_winning_participant(), "local": local, "participants": participants()})
    check("D: the match ends at the score limit, the player wins", g.has_match_result() and g.get_winning_participant() == local, [g.get_winning_participant(), local, participants()])
    yield from wait(1.2)
    end_ui = state["pc"].get_match_end_ui()
    title = str(end_ui.get_outcome_title()) if end_ui else None
    check("D: result screen VICTOIRE, game paused, music back", title == "VICTOIRE" and unreal.GameplayStatics.is_game_paused(world()) and music_state()["wanted"], [title, music_state()])
    yield from wait(1.0)
    yield from shot("dm_match_end_victory")
    # replay
    old_world = world()
    starts_before = music_state()["starts"]
    click(end_ui.find_named_widget("ReplayButton"))
    click(end_ui.find_named_widget("ReplayButton"))
    ok = yield from find_world(("Industrial",), 90.0, exclude=old_world)
    yield from wait(3.0)
    g = gs()
    rows = participants()
    check("D: REJOUER reloads the match with the same rules, statistics reset", ok and g.get_match_mode() == unreal.ShooterMatchMode.DEATHMATCH and g.get_target_score() == 5
          and len(bots()) == 5 and len(rows) == 6 and all(r[2] == 0 and r[3] == 0 for r in rows) and not g.has_match_result(), rows)
    check("D: after the replay, one HUD of each, no result screen, no music", count_widgets(unreal.ShooterMatchHUD) == 1 and count_widgets(unreal.ShooterMatchEndUI) == 0 and not music_state()["wanted"],
          [count_widgets(unreal.ShooterMatchHUD), count_widgets(unreal.ShooterMatchEndUI), music_state()])
    measure("music_after_replay", [starts_before, music_state()])


def test_dm2():
    """Deathmatch lost: a bot reaches the limit; then back to the main menu"""
    yield from wait(1.0)
    # one bot, with its AI controller, eliminates the others (real damage events, the bot as instigator)
    t0 = time.time()
    killer = None
    while not gs().has_match_result() and time.time() - t0 < 60:
        alive = [b for b in live_bots() if b.get_controller()]
        if killer is None or killer.is_dead() or not killer.get_controller():
            killer = alive[0] if alive else None
        victims = [b for b in alive if b != killer]
        if killer and victims:
            kill_by(victims[0], killer)
        yield from wait(0.3)
    g = gs()
    measure("dm2_end", participants())
    yield from wait(1.2)
    end_ui = state["pc"].get_match_end_ui()
    title = str(end_ui.get_outcome_title()) if end_ui else None
    check("D: a bot reaches the limit first: DÉFAITE", g.has_match_result() and title == "DÉFAITE", [title, participants()])
    yield from shot("dm_match_end_defeat")
    old_world = world()
    click(end_ui.find_named_widget("MenuButton"))
    ok = yield from find_world(("MainMenu",), 90.0, exclude=old_world)
    yield from wait(3.0)
    m = music_state()
    check("D: RETOUR AU MENU loads the main menu, the music plays, one single component", ok and find_widget(unreal.ShooterMainMenuUI) is not None and m["wanted"] and m["playing"] and m["components"] == 1, m)
    check("D: no match after the return (no bot, no match HUD)", len(bots()) == 0 and count_widgets(unreal.ShooterMatchHUD) == 0)
    yield from shot("d_menu_after_defeat")


def test_tdm():
    """Team deathmatch: teams, friendly fire, the HUD with the four weapons, scoreboard, victory"""
    menu, setup = yield from setup_screen()
    gi = game_instance()
    click(setup.find_named_widget("Mode_TDM"))
    for _ in range(gi.get_match_settings().bot_count, 7):
        click(setup.find_named_widget("BotsPlus"))
    for _ in range(7, gi.get_match_settings().bot_count):
        click(setup.find_named_widget("BotsMinus"))
    click(setup.find_named_widget("Difficulty_2"))
    yield from wait(0.5)
    yield from shot("c_setup_team_deathmatch")
    s = gi.get_match_settings()
    check("C: team deathmatch, 7 bots (3 allies, 4 enemies), Hard", s.mode == unreal.ShooterMatchMode.TEAM_DEATHMATCH and s.bot_count == 7 and s.difficulty == unreal.ShooterBotDifficulty.HARD, str(s))
    old_world = world()
    click(setup.find_named_widget("LaunchButton"))
    # Lot 16: the class screen comes between the setup and the launch
    yield from wait(0.5)
    if menu.is_class_select_shown():
        click(menu.get_class_select().find_named_widget("ClassConfirmButton"))
    ok = yield from find_world(("Industrial",), 90.0, exclude=old_world)
    yield from wait(3.0)
    g = gs()
    teams = [b.get_team_byte() for b in bots()]
    measure("tdm_start", {"teams": teams, "participants": participants(), "aim": [round(b.get_difficulty().aim_variance_scale, 2) for b in bots()]})
    check("C: 3 ally bots (team of the player) and 4 enemy bots", ok and g.is_team_mode() and teams.count(0) == 3 and teams.count(1) == 4, teams)
    check("C: Hard difficulty applied (aim x0.55)", all(abs(b.get_difficulty().aim_variance_scale - 0.55) < 0.01 for b in bots()))
    # frame rate with the 7 bots and the real AI
    n = 0
    t0 = time.time()
    while time.time() - t0 < 4.0:
        n += 1
        yield
    measure("tdm_fps_7_bots", round(n / (time.time() - t0), 1))
    # targets of the bots, sampled for 12 s: an ally never targets the player nor another ally, an enemy never targets an enemy
    samples = []
    wrong = []
    t0 = time.time()
    while time.time() - t0 < 12.0:
        for b in live_bots():
            c = b.get_controller()
            t = c.get_current_target() if c else None
            if t:
                samples.append([b.get_team_byte(), t.get_name()])
                target_team = t.get_team_byte() if isinstance(t, unreal.ShooterNPC) else (0 if t == pawn() else -1)
                if target_team == b.get_team_byte():
                    wrong.append([b.get_name(), b.get_team_byte(), t.get_name()])
        yield from wait(0.5)
    measure("tdm_target_samples", samples[:40])
    check("C: the bots only target the other team (allies never the player)", samples and not wrong, [len(samples), wrong[:6]])
    # friendly fire: the player hits a living ally bot, nothing happens
    t0 = time.time()
    allies = []
    while not allies and time.time() - t0 < 10:
        allies = [b for b in live_bots() if b.get_team_byte() == 0]
        yield
    if allies:
        hp0 = allies[0].get_editor_property("current_hp")
        unreal.GameplayStatics.apply_damage(allies[0], 50.0, state["pc"], pawn(), None)
        yield from frames(2)
        hp1 = allies[0].get_editor_property("current_hp")
        check("C: no damage between team mates", hp0 == hp1, [hp0, hp1])
    else:
        check("C: no damage between team mates", False, "no living ally bot to test")
    measure("tdm_after_ai", participants())
    freeze_bots()
    p = pawn()
    p.set_actor_location(unreal.Vector(-2000.0, 1050.0, 120.0), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=0.0, roll=0.0))
    # one enemy and one ally in view
    enemies = [b for b in live_bots() if b.get_team_byte() == 1]
    allies = [b for b in live_bots() if b.get_team_byte() == 0]
    if enemies:
        enemies[0].set_actor_location(unreal.Vector(-700.0, 1000.0, 100.0), False, True)
    if allies:
        allies[0].set_actor_location(unreal.Vector(-1300.0, 700.0, 100.0), False, True)
    yield from wait(1.0)
    for slot, label in ((0, "rifle"), (1, "pistol"), (2, "smg"), (3, "sr96")):
        p.do_equip_weapon_slot(slot)
        yield from wait(1.8)
        w = p.get_current_weapon()
        measure("weapon_" + label, {"name": str(w.get_weapon_name()), "magazine": w.get_bullet_count()})
        yield from shot("c_hud_" + label)
    p.do_start_aiming()
    yield from wait(1.2)
    yield from shot("c_hud_sr96_scope")
    # real projectiles of the player's weapons on a still enemy (deterministic damage check: SR96, then SMG)
    def aim_at(bot):
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        d = (bot.get_actor_location() + unreal.Vector(0, 0, 30) - eye).normal()
        state["pc"].set_control_rotation(unreal.Rotator(pitch=math.degrees(math.asin(d.z)), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))
    still = [b for b in live_bots() if b.get_team_byte() == 1]
    if still:
        target = still[0]
        target.set_actor_location(unreal.Vector(-1000.0, 1050.0, 100.0), False, True)
        yield from wait(0.3)
        for slot, label, burst in ((3, "sr96", 0.06), (2, "smg", 0.3)):
            if slot != 3:
                p.do_stop_aiming()
                p.do_equip_weapon_slot(slot)
                yield from wait(1.8)
                p.do_start_aiming()
                yield from wait(0.8)
            if target.is_dead():
                others = [b for b in live_bots() if b.get_team_byte() == 1]
                if not others:
                    break
                target = others[0]
                target.set_actor_location(unreal.Vector(-1000.0, 1050.0, 100.0), False, True)
                yield from wait(0.3)
            aim_at(target)
            yield from wait(0.4)
            aim_at(target)
            hp0 = target.get_editor_property("current_hp")
            p.do_start_firing()
            yield from wait(burst)
            p.do_stop_firing()
            yield from wait(0.8)
            hp1 = target.get_editor_property("current_hp") if not target.is_dead() else 0.0
            check("E: %s, real shots of the player on a still enemy: damage taken" % label, hp1 < hp0, [hp0, hp1, target.is_dead()])
    p.do_stop_aiming()
    yield from wait(0.5)
    p.do_equip_weapon_slot(0)
    yield from wait(1.5)
    state["pc"].set_scoreboard_visible(True)
    yield from wait(0.6)
    yield from shot("c_scoreboard")
    state["pc"].set_scoreboard_visible(False)
    # the allies score: the player eliminates enemies up to the limit
    t0 = time.time()
    while not gs().has_match_result() and time.time() - t0 < 80:
        enemies = [b for b in live_bots() if b.get_team_byte() == 1]
        if enemies:
            kill_by(enemies[0], pawn())
        yield from wait(0.4)
    g = gs()
    measure("tdm_end", {"scores": [g.get_team_score(0), g.get_team_score(1)], "participants": participants()})
    yield from wait(1.2)
    end_ui = state["pc"].get_match_end_ui()
    title = str(end_ui.get_outcome_title()) if end_ui else None
    check("C: the allies reach the limit: VICTOIRE", g.has_match_result() and g.get_winning_team() == 0 and title == "VICTOIRE", [title, g.get_team_score(0), g.get_team_score(1)])
    yield from wait(0.8)
    yield from shot("c_match_end_victory")


PARTS = [("a", test_a), ("b", test_b), ("dm", test_dm), ("dm2", test_dm2), ("tdm", test_tdm)]


def runner():
    try:
        # a run of some parts only starts on the main menu too
        yield from find_world(("MainMenu", "Industrial"))
        for name, part in PARTS:
            if ONLY and name not in ONLY:
                continue
            note("part " + name)
            try:
                yield from part()
            except Exception:
                import traceback
                log["errors"].append(name + ": " + traceback.format_exc()[-1500:])
                save()
                break
    except Exception:
        import traceback
        log["errors"].append(traceback.format_exc()[-1500:])
    note("done")
    yield from frames(10)
    if world():
        unreal.SystemLibrary.quit_game(world(), state["pc"], unreal.QuitPreference.QUIT, False)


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
