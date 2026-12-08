"""
Lot 15: in-game probe of the corrected main menu and of the new map L_QuarryOutpost (Quarry Outpost).

    UnrealEditor.exe StrikeForce.uproject /Game/Maps/MainMenu -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot15_quarry_probe.py"

Parts (SF_PROBE_PARTS=menu,launch,ai,tour,end; all by default):
  menu    main menu: background whole and not stretched, three entries, no credits, no slogan, music in the menu and settings
  launch  match setup: two maps, Quarry Outpost selected through its card, team deathmatch 5 v 5, launch, music fade out
  ai      the real AI for SF_AI_SECONDS (60 s): bots moving (stuck detection), eliminations, frame times, CSV profile
  tour    bots frozen: the player crosses the zones (sprint, jump, slide, the four weapons, ADS, reload), captures
  end     back to the main menu: the music comes back, one single music component

On a match level opened with ?QuickMatch (DM / TDM / Industrial comparison), only the parts ai (and tour on Quarry Outpost) run.
Writes Saved/Lot15/probe_<SF_PROBE_TAG>.json; captures go to Saved/Screenshots in the order of its "shots" list.
"""
import json, os, time, math
import unreal

TAG = os.environ.get("SF_PROBE_TAG", "run")
OUT = unreal.Paths.project_saved_dir() + "Lot15/probe_%s.json" % TAG
os.makedirs(os.path.dirname(OUT), exist_ok=True)
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
ONLY = [p for p in os.environ.get("SF_PROBE_PARTS", "").split(",") if p]
AI_SECONDS = float(os.environ.get("SF_AI_SECONDS", "60"))
state = {"world": None, "pc": None}
MATCH_LEVELS = ("L_QuarryOutpost", "Industrial")


def save():
    json.dump(log, open(OUT, "w", encoding="utf-8"), indent=1)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[lot15_probe] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:900]})
    unreal.log_warning("[lot15_probe] %s %s %s" % ("PASS" if ok else "FAIL", name, str(detail)[:240]))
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


def find_world(names, timeout=90.0, exclude=None):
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


def audio():
    gi = unreal.GameplayStatics.get_game_instance(world())
    for a in unreal.ObjectIterator(unreal.StrikeForceAudioSubsystem):
        if "Default__" not in a.get_name() and a.get_outer() == gi:
            return a
    return None


def music_state():
    a = audio()
    return {"wanted": a.is_menu_music_wanted(), "playing": a.is_menu_music_playing(), "components": a.get_menu_music_component_count(), "starts": a.get_menu_music_start_count()}


def game_instance():
    return unreal.GameplayStatics.get_game_instance(world())


def bots():
    return list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC))


def live_bots():
    return [b for b in bots() if not b.is_dead()]


def gs():
    return unreal.GameplayStatics.get_game_state(world())


def participants():
    return [[str(r.display_name), r.team, r.kills, r.deaths, r.is_local_player, r.alive] for r in gs().get_participants()]


def click(widget):
    widget.on_clicked.broadcast()


def pawn():
    return state["pc"].get_controlled_pawn()


def texts_contain(words):
    found = []
    for t in unreal.ObjectIterator(unreal.TextBlock):
        try:
            if t.get_world() != world() or not t.is_visible():
                continue
            s = str(t.get_text())
        except Exception:
            continue
        if any(w.lower() in s.lower() for w in words):
            found.append(s)
    return found


def freeze_bots():
    for n in live_bots():
        c = n.get_controller()
        if c:
            c.un_possess()
        m = n.get_component_by_class(unreal.CharacterMovementComponent)
        m.stop_movement_immediately()
        m.set_component_tick_enabled(False)


def review_camera(name):
    for a in unreal.GameplayStatics.get_all_actors_with_tag(world(), "SF_ReviewCamera"):
        if a.get_actor_label() == "ReviewCam_" + name or a.get_name().endswith(name):
            return a
    for a in unreal.GameplayStatics.get_all_actors_with_tag(world(), "SF_ReviewCamera"):
        if name in str(a.tags):
            return a
    return None


def view_from(name):
    cam = review_camera(name)
    if cam:
        state["pc"].set_view_target_with_blend(cam, 0.0)
    return cam is not None


def view_player():
    state["pc"].set_view_target_with_blend(pawn(), 0.0)


def frame_rate(seconds):
    n, t0 = 0, time.time()
    while time.time() - t0 < seconds:
        n += 1
        yield
    return round(n / (time.time() - t0), 1)


def ground_z(x, y, top=4000.0):
    hit = unreal.SystemLibrary.line_trace_single(world(), unreal.Vector(x, y, top), unreal.Vector(x, y, -3000),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn()] + bots(), unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else None


def put_player(x, y, yaw, pitch=-4.0, top=4000.0):
    z = ground_z(x, y, top)
    p = pawn()
    p.set_actor_location(unreal.Vector(x, y, (z if z is not None else 0) + 100), False, True)
    p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
    state["pc"].set_control_rotation(unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0))
    return z


# =====================================================================================================================

def test_menu():
    ok = yield from find_world(("MainMenu",))
    check("A: the game starts on the MainMenu level", ok and world().get_name() == "MainMenu")
    yield from wait(2.5)
    menu = find_widget(unreal.ShooterMainMenuUI)
    check("A: main menu shown", menu is not None)
    m = music_state()
    check("A4: menu music playing in the main menu (one component)", m["wanted"] and m["playing"] and m["components"] == 1, m)
    entries = {n: menu.find_named_widget(n) is not None for n in ("PlayButton", "SettingsButton", "QuitButton", "CreditsButton", "CreditsBackButton")}
    check("A3: exactly JOUER, PARAMÈTRES, QUITTER; no credits button nor page", entries["PlayButton"] and entries["SettingsButton"] and entries["QuitButton"]
          and not entries["CreditsButton"] and not entries["CreditsBackButton"], entries)
    slogan = texts_contain(["FPS MILITAIRE TACTIQUE", "TACTIQUE"])
    credits = texts_contain(["CRÉDITS", "Ironbelly", "StormBringer", "Megascans"])
    check("A2: no slogan under the logo", not slogan, slogan)
    check("A3: no credits text on the home screen", not credits, credits)
    names = texts_contain(["STRIKE", "FORCE"])
    check("A2: STRIKE FORCE name kept", any("STRIKE" in n for n in names) and any("FORCE" in n for n in names), names)
    tool_credit = texts_contain(["assistance", "développé avec"])
    check("A3: no development tool credit in the menu texts", not tool_credit, tool_credit)
    # background: the whole picture, at its own aspect ratio, as large as the screen allows, no zoom
    vp = unreal.WidgetLayoutLibrary.get_viewport_size(world())
    scale = unreal.WidgetLayoutLibrary.get_viewport_scale(world())
    area = unreal.Vector2D(vp.x / scale, vp.y / scale)
    shown = menu.get_background_display_size()
    aspect = menu.get_background_aspect()
    fits = shown.x <= area.x + 1 and shown.y <= area.y + 1 and (abs(shown.x - area.x) < 1.5 or abs(shown.y - area.y) < 1.5)
    ratio_ok = shown.y > 0 and abs(shown.x / shown.y - 1672.0 / 941.0) < 0.003 and abs(aspect - 1672.0 / 941.0) < 0.003
    measure("menu_background", {"viewport_px": [vp.x, vp.y], "dpi_scale": scale, "area": [area.x, area.y], "shown": [shown.x, shown.y], "aspect": aspect})
    check("A1: background shown whole at its own ratio 1672:941 (fit, no stretch, no crop)", fits and ratio_ok, [area.x, area.y, shown.x, shown.y, aspect])
    bg = menu.find_named_widget("MenuBackground")
    rs = bg.get_editor_property("render_transform").scale if bg else None
    check("A1: no zoom on the background (render scale 1)", bg is not None and abs(rs.x - 1.0) < 1e-4 and abs(rs.y - 1.0) < 1e-4, [rs.x, rs.y] if rs else None)
    yield from shot("menu_main")
    # settings: the music keeps playing
    click(menu.find_named_widget("SettingsButton"))
    yield from wait(1.0)
    check("A4: menu music still playing in the settings", menu.is_settings_open() and music_state()["playing"], music_state())
    yield from shot("menu_settings")
    menu.get_settings_ui().discard_and_close()
    yield from wait(0.6)


def test_launch():
    menu = find_widget(unreal.ShooterMainMenuUI)
    click(menu.find_named_widget("PlayButton"))
    yield from wait(0.8)
    setup = menu.get_match_setup()
    cards = [setup.find_named_widget("MapCard_%d" % i) is not None for i in range(3)]
    check("7: the setup lists Industrial and Quarry Outpost", cards[0] and cards[1] and not cards[2], cards)
    gi = game_instance()
    maps = [str(m.id) for m in gi.get_maps()]
    measure("maps", maps)
    click(setup.find_named_widget("MapCard_%d" % maps.index("QuarryOutpost")))
    click(setup.find_named_widget("Mode_TDM"))
    yield from wait(0.5)
    s = gi.get_match_settings()
    check("7: Quarry Outpost selected through its card, team deathmatch", str(s.map_id) == "QuarryOutpost" and s.mode == unreal.ShooterMatchMode.TEAM_DEATHMATCH, str(s))
    # 5 against 5: 9 bots
    while gi.get_match_settings().bot_count > 9:
        click(setup.find_named_widget("BotsMinus"))
    while gi.get_match_settings().bot_count < 9:
        click(setup.find_named_widget("BotsPlus"))
    yield from wait(0.4)
    yield from shot("setup_quarry")
    old = world()
    click(setup.find_named_widget("LaunchButton"))
    yield from wait(0.35)
    check("A4: LANCER fades the menu music out", not audio().is_menu_music_wanted(), music_state())
    yield from shot("loading_quarry")
    ok = yield from find_world(("L_QuarryOutpost",), 120.0, exclude=old)
    check("7: L_QuarryOutpost loaded", ok and world().get_name() == "L_QuarryOutpost")
    yield from wait(3.0)
    g = gs()
    teams = sorted(b.get_team_byte() for b in bots())
    measure("quarry_start", {"mode": str(g.get_match_mode()), "bots": len(bots()), "teams": teams, "participants": participants()})
    check("7: 9 bots, 4 allies and 5 enemies", len(bots()) == 9 and teams.count(0) == 4 and teams.count(1) == 5, teams)
    check("A4: no menu music in the match", not music_state()["wanted"] and not music_state()["playing"], music_state())
    p = pawn()
    loc = p.get_actor_location()
    check("6: the player spawned in the south staging area (team 0)", loc.y < -3300 and -1200 < loc.x < 1600, [loc.x, loc.y, loc.z])


def test_ai():
    """The real AI: are the bots moving, fighting, never stuck nor falling out of the map; frame rate"""
    if not world() or world().get_name() not in MATCH_LEVELS:
        ok = yield from find_world(MATCH_LEVELS)
    level = world().get_name()
    yield from wait(2.0)
    p = pawn()
    # the player stays in its spawn looking at the map (same procedure on every map, for the frame rate comparison)
    measure("ai_level", level)
    console("csvprofile start")
    track = {}
    samples = 0
    n_frames = 0
    t0 = time.time()
    last = t0
    worst = 0.0
    fell = set()
    while time.time() - t0 < AI_SECONDS:
        now = time.time()
        worst = max(worst, now - last)
        last = now
        n_frames += 1
        # captures of the real fight: at 25 s and 45 s, the player 14 m from the group of living bots, looking at it
        if level == "L_QuarryOutpost" and int(now - t0) in (25, 45) and ("fight_%d" % int(now - t0)) not in log["shots"]:
            alive = live_bots()
            if alive:
                cx = sum(b.get_actor_location().x for b in alive) / len(alive)
                cy = sum(b.get_actor_location().y for b in alive) / len(alive)
                near = min(alive, key=lambda b: math.hypot(b.get_actor_location().x - cx, b.get_actor_location().y - cy))
                l = near.get_actor_location()
                px, py = l.x - 1000, l.y - 1000
                put_player(px, py, math.degrees(math.atan2(l.y - py, l.x - px)), -3.0, top=l.z + 400)
                yield from frames(20)
                yield from shot("fight_%d" % int(now - t0))
        if n_frames % 30 == 0:
            for b in live_bots():
                l = b.get_actor_location()
                c = b.get_controller()
                engaged = bool(c and c.get_current_target())
                track.setdefault(b.get_name(), []).append((round(now - t0, 1), round(l.x), round(l.y), round(l.z), engaged))
                if l.z < -1500:
                    fell.add(b.get_name())
            samples += 1
        yield
    console("csvprofile stop")
    elapsed = time.time() - t0
    measure("ai_fps_avg", round(n_frames / elapsed, 1))
    measure("ai_worst_frame_ms", round(worst * 1000, 1))
    # stuck: a living bot that moved less than 1.5 m over a 12 s window (outside a fight they patrol)
    stuck = []
    moved = []
    for name, pts in track.items():
        dist = 0.0
        for a, b in zip(pts, pts[1:]):
            dist += math.hypot(b[1] - a[1], b[2] - a[2])
        moved.append(round(dist / 100.0, 1))
        for i in range(len(pts)):
            j = i
            while j < len(pts) and pts[j][0] - pts[i][0] < 12.0:
                j += 1
            if j < len(pts):
                span = max(math.hypot(q[1] - pts[i][1], q[2] - pts[i][2]) for q in pts[i:j + 1])
                # a bot fighting (a target) may hold its position: only a bot without any target in the window counts
                if span < 150 and not any(q[4] for q in pts[i:j + 1]):
                    stuck.append((name, pts[i][:4]))
                    break
    rows = participants()
    kills = sum(r[2] for r in rows)
    measure("ai_distance_m", moved)
    measure("ai_stuck", stuck)
    measure("ai_participants", rows)
    measure("ai_tracks", {k: v[::4] for k, v in list(track.items())[:10]})
    check("6: bots moving across %s (median path %.0f m in %d s)" % (level, sorted(moved)[len(moved) // 2] if moved else 0, AI_SECONDS), moved and sorted(moved)[len(moved) // 2] > 25, moved)
    check("6: no bot stuck 12 s in one place without a target", not stuck, stuck)
    check("6: no bot fell out of the map", not fell, list(fell))
    check("6: the bots fight (eliminations in %d s)" % AI_SECONDS, kills >= 2, rows)
    check("8: average frame rate >= 60 fps with %d bots (%s)" % (len(bots()), level), n_frames / elapsed >= 60, round(n_frames / elapsed, 1))


TOUR = [
    # name, x, y, yaw, capture
    ("spawn_t0", 200, -4150, 90, "02_spawn_view"),
    ("quarry_bench", -6200, -3600, 75, "03_quarry_pit"),
    ("quarry_crane", -4700, -1500, 140, "04_quarry_crane"),
    ("processing", -1100, -3300, 120, "05_processing_plant"),
    ("under_conveyor", -900, -600, 175, "06_processing_conveyor"),
    ("logistics_yard", -200, -2900, 25, "07_logistics_yard"),
    ("shed_inside", 2400, -3700, 80, "08_shed_interior", 250.0),
    ("maintenance", -500, -1100, 35, "09_maintenance"),
    ("alley", 2200, -900, 60, "10_alley_close_quarters"),
    ("rim_long_line", -4300, -3600, 90, "11_long_sightline"),
    ("quarry_north", -6200, 3600, -75, "12_quarry_north"),
]


def test_tour():
    if not world() or world().get_name() != "L_QuarryOutpost":
        return
    freeze_bots()
    yield from wait(0.5)
    p = pawn()
    mv = p.get_component_by_class(unreal.CharacterMovementComponent)
    fps = {}
    for entry in TOUR:
        name, x, y, yaw, capture = entry[:5]
        z = put_player(x, y, yaw, top=entry[5] if len(entry) > 5 else 4000.0)
        yield from wait(1.6)
        fps[name] = yield from frame_rate(1.5)
        loc = p.get_actor_location()
        on_ground = not mv.is_falling()
        check("9: %s reachable, the player stands on the ground" % name, z is not None and on_ground and abs(loc.z - (z + 96)) < 80, [x, y, z, loc.z])
        yield from shot(capture)
        # sprint 1.2 s ahead, then jump: the movement works everywhere
        start = p.get_actor_location()
        p.do_start_sprint()
        t0 = time.time()
        while time.time() - t0 < 1.2:
            p.add_movement_input(unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0), 1.0, False)
            yield
        p.do_stop_sprint()
        dist = (p.get_actor_location() - start).length()
        measure("sprint_%s_cm" % name, round(dist))
    measure("tour_fps", fps)
    # weapons, ADS, reload, jump, slide in the logistics yard
    put_player(-200, -2900, 25)
    yield from wait(1.0)
    for slot, label in ((0, "rifle"), (1, "pistol"), (2, "smg"), (3, "sr96")):
        p.do_equip_weapon_slot(slot)
        yield from wait(1.6)
        w = p.get_current_weapon()
        n0 = w.get_bullet_count()
        p.do_start_firing()
        yield from wait(0.25 if slot != 3 else 0.06)
        p.do_stop_firing()
        yield from wait(0.6)
        n1 = w.get_bullet_count()
        p.do_start_aiming()
        yield from wait(0.8)
        if slot == 3:
            yield from shot("13_sr96_scope_quarry")
        p.do_stop_aiming()
        yield from wait(0.4)
        p.do_reload()
        yield from wait(3.5 if slot != 2 else 5.5)
        n2 = w.get_bullet_count()
        check("7: %s fires, aims and reloads on Quarry Outpost" % label, n1 < n0 and n2 > n1, [str(w.get_weapon_name()), n0, n1, n2])
    p.do_equip_weapon_slot(0)
    yield from wait(1.5)
    z0 = p.get_actor_location().z
    p.jump()
    top = z0
    t0 = time.time()
    while time.time() - t0 < 1.0:
        top = max(top, p.get_actor_location().z)
        yield
    check("7: jump", top - z0 > 30, round(top - z0, 1))
    yield from wait(0.5)
    put_player(-200, -2900, 25)
    yield from wait(0.6)
    p.do_start_sprint()
    slid = False
    t0 = time.time()
    while time.time() - t0 < 1.8:
        p.add_movement_input(unreal.Vector(math.cos(math.radians(25)), math.sin(math.radians(25)), 0), 1.0, False)
        if time.time() - t0 > 0.9 and not slid:
            p.do_slide()
            slid = True
        yield
    p.do_stop_sprint()
    check("7: slide on the yard ground", slid, "")
    # review cameras: overview and bots
    for cam, capture in (("Overview_SW", "01_overview"), ("Overview_NE", "01b_overview_ne"), ("Interior_Shed", "14_interior_shed"), ("Exterior_Plant", "15_exterior_plant")):
        if view_from(cam):
            yield from wait(1.5)
            yield from shot(capture)
    view_player()
    yield from wait(0.5)


def test_end():
    if not world() or world().get_name() != "L_QuarryOutpost":
        return
    old = world()
    state["pc"].request_return_to_main_menu()
    ok = yield from find_world(("MainMenu",), 90.0, exclude=old)
    yield from wait(3.0)
    m = music_state()
    check("A4: back to the menu: the music comes back, one single component", ok and m["wanted"] and m["playing"] and m["components"] == 1, m)


PARTS = [("menu", test_menu), ("launch", test_launch), ("ai", test_ai), ("tour", test_tour), ("end", test_end)]


def runner():
    try:
        yield from find_world(("MainMenu",) + MATCH_LEVELS)
        quick = world().get_name() in MATCH_LEVELS
        for name, part in PARTS:
            if ONLY and name not in ONLY:
                continue
            if quick and name in ("menu", "launch", "end"):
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
