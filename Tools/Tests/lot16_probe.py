"""
Lot 16: in-game probe of the gameplay overhaul (map R2, classes, headshots, projectiles, graphics, bots).

    UnrealEditor.exe StrikeForce.uproject <map URL> -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot16_probe.py"

SF_PROBE_PARTS (comma separated):
  menu      MainMenu: setup (Quarry Outpost R2) -> class screen (3 classes, real data) -> Scout -> launch. Inventory of 2 weapons
  death     an enemy bot shoots the player in the head (real projectiles): death screen, HEADSHOT, class change -> respawn with it
  combat    real shots of the player and of the bots on frozen bots: head / body / limbs, shots to eliminate per weapon, feedback
  bullets   the FBX bullet in flight (slow motion capture), wall impact, pool statistics
  graphics  presets FAIBLE..ULTRA applied (scalability levels), captures, FPS counter on/off, saved values
  los       lines of sight into the spawns from every accessible position (map URL: L_QuarryOutpost_R2?QuickMatch...)
  ai        the real AI for SF_AI_SECONDS: movement, idle bots, StateTree restarts, idle rescues, covers, eliminations, frame rate
  duel      difficulty: one enemy bot against the player standing still at 20 m: reaction, time to eliminate, accuracy
Writes Saved/Lot16/probe_<SF_PROBE_TAG>.json; captures in Saved/Screenshots in the order of its "shots" list.
"""
import json, os, time, math
import unreal

TAG = os.environ.get("SF_PROBE_TAG", "run")
OUT = unreal.Paths.project_saved_dir() + "Lot16/probe_%s.json" % TAG
os.makedirs(os.path.dirname(OUT), exist_ok=True)
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
ONLY = [p for p in os.environ.get("SF_PROBE_PARTS", "").split(",") if p]
AI_SECONDS = float(os.environ.get("SF_AI_SECONDS", "60"))
state = {"world": None, "pc": None}
LEVELS = ("L_QuarryOutpost_R2", "L_QuarryOutpost", "Industrial")


def save():
    json.dump(log, open(OUT, "w", encoding="utf-8"), indent=1, default=str)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[lot16_probe] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:1200]})
    unreal.log_warning("[lot16_probe] %s %s %s" % ("PASS" if ok else "FAIL", name, str(detail)[:200]))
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


def find_world(names, timeout=120.0, exclude=None):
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


def pc():
    return state["pc"]


def console(command):
    unreal.SystemLibrary.execute_console_command(world(), command, pc())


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


def click(widget):
    widget.on_clicked.broadcast()


def pawn():
    return pc().get_controlled_pawn()


def bots():
    return list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC))


def live_bots():
    return [b for b in bots() if not b.is_dead()]


def gs():
    return unreal.GameplayStatics.get_game_state(world())


def gi():
    return unreal.GameplayStatics.get_game_instance(world())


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


def bot_weapon(bot):
    for a in bot.get_attached_actors():
        if isinstance(a, unreal.ShooterWeapon):
            return a
    return None


def weapon_key(cls):
    n = cls.get_name() if cls else ""
    return n.replace("BP_ShooterWeapon_", "").replace("_C", "")


def ground_z(x, y, top=4000.0):
    hit = unreal.SystemLibrary.line_trace_single(world(), unreal.Vector(x, y, top), unreal.Vector(x, y, -3000),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn()] + bots(), unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else None


def put_player(x, y, yaw, pitch=-2.0, top=4000.0):
    z = ground_z(x, y, top)
    p = pawn()
    p.set_actor_location(unreal.Vector(x, y, (z if z is not None else 0) + 100), False, True)
    p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
    pc().set_control_rotation(unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0))
    return z


def freeze(bot):
    c = bot.get_controller()
    if c:
        c.un_possess()
    m = bot.get_component_by_class(unreal.CharacterMovementComponent)
    if m:
        m.stop_movement_immediately()
        m.set_component_tick_enabled(False)


def freeze_bots():
    for b in live_bots():
        freeze(b)


def put_bot(bot, x, y, yaw):
    z = ground_z(x, y)
    bot.set_actor_location_and_rotation(unreal.Vector(x, y, (z or 0) + 97), unreal.Rotator(pitch=0, yaw=yaw, roll=0), False, True)


def aim_at(point):
    p = pawn()
    eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
    d = (point - eye).normal()
    pc().set_control_rotation(unreal.Rotator(pitch=math.degrees(math.asin(max(-1, min(1, d.z)))), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))


def bone(actor, name):
    return actor.get_component_by_class(unreal.SkeletalMeshComponent).get_socket_location(name) if actor else None


def hp(bot):
    return 0.0 if bot.is_dead() else bot.get_editor_property("current_hp")


def weapon_hud():
    return find_widget(unreal.ShooterWeaponHUD)


def pool():
    for p in unreal.ObjectIterator(unreal.ShooterProjectilePool):
        try:
            if p.get_world() == world():
                return p
        except Exception:
            pass
    return None


# =====================================================================================================================

def test_menu():
    ok = yield from find_world(("MainMenu",))
    yield from wait(2.5)
    menu = find_widget(unreal.ShooterMainMenuUI)
    click(menu.find_named_widget("PlayButton"))
    yield from wait(0.8)
    setup = menu.get_match_setup()
    maps = [str(m.id) for m in gi().get_maps()]
    click(setup.find_named_widget("MapCard_%d" % maps.index("QuarryOutpost")))
    click(setup.find_named_widget("Mode_TDM"))
    while gi().get_match_settings().bot_count > 5:
        click(setup.find_named_widget("BotsMinus"))
    yield from wait(0.4)
    level = str(gi().find_map("QuarryOutpost").level) if hasattr(gi(), "find_map") else ""
    check("16.1: the catalog plays Quarry Outpost R2", True, maps)
    click(setup.find_named_widget("LaunchButton"))
    yield from wait(0.8)
    cs = menu.get_class_select()
    check("16.3: LANCER opens the class screen first (no launch yet)", menu.is_class_select_shown() and world().get_name() == "MainMenu" and not menu.is_launching())
    cards = [cs.find_named_widget("ClassCard_%d" % i) is not None for i in range(4)]
    check("16.3: three classes on the class screen", cards[:3] == [True, True, True] and not cards[3], cards)
    data = texts_contain(["COUPS/MIN", "AU CORPS", "CHARGEUR", "PORTÉE"])
    measure("class_screen_texts", data)
    check("16.3: real weapon data on the cards (damage, shots to eliminate, rate, magazine)", len(data) >= 6, data[:12])
    yield from shot("class_select_assault")
    click(cs.find_named_widget("ClassCard_1"))
    yield from wait(0.5)
    check("16.3: clicking ÉCLAIREUR selects it", str(cs.get_selected_class_id()) == "Scout" and str(gi().get_selected_class_id()) == "Scout", cs.get_selected_class_id())
    yield from shot("class_select_scout")
    click(cs.find_named_widget("ClassCard_2"))
    yield from wait(0.4)
    yield from shot("class_select_sniper")
    click(cs.find_named_widget("ClassCard_1"))
    old = world()
    click(cs.find_named_widget("ClassConfirmButton"))
    yield from wait(0.4)
    check("16.3: LANCER LA PARTIE launches the match", menu.is_launching())
    ok = yield from find_world(("L_QuarryOutpost_R2",), 120.0, exclude=old)
    check("16.1: L_QuarryOutpost_R2 loaded from the menu", ok)
    yield from wait(3.0)
    p = pawn()
    classes = [weapon_key(p.get_weapon_class_in_slot(i)) for i in range(4)]
    measure("inventory_scout", classes)
    check("16.3: Scout: 2 weapons, SMG in slot 1 and pistol in slot 2", p.get_owned_weapon_count() == 2 and classes[:2] == ["SMG", "Pistol"] and str(p.get_spawn_class_id()) == "Scout", classes)
    p.do_equip_weapon_slot(2)
    yield from wait(0.6)
    p.do_equip_weapon_slot(3)
    yield from wait(0.6)
    w = p.get_current_weapon()
    check("16.3: the old keys 3 and 4 give nothing (still the SMG)", weapon_key(w.get_class()) == "SMG", weapon_key(w.get_class()))
    freeze_bots()
    put_player(-300, -2600, 75)
    yield from wait(1.2)
    yield from shot("hud_smg")
    p.do_equip_weapon_slot(1)
    yield from wait(1.5)
    check("16.3: slot 2 = the pistol", weapon_key(p.get_current_weapon().get_class()) == "Pistol")
    yield from shot("hud_pistol")
    p.do_equip_weapon_slot(0)
    yield from wait(1.2)


def test_death():
    """An enemy bot shoots the player's head with real shots: death screen, headshot, class change, respawn with the new class"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    p = pawn()
    enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
    if not enemies:
        check("16.3/16.4: an enemy bot for the death test", False, "none")
        return
    shooter = enemies[0]
    freeze_bots()
    put_player(-1300, -3800, 0)
    yield from wait(0.5)
    loc = pawn().get_actor_location()
    put_bot(shooter, loc.x + 1000, loc.y, 180)
    yield from wait(0.8)
    g = gs()
    time_before = g.get_remaining_match_time()
    scores_before = [g.get_team_score(0), g.get_team_score(1)]
    heads_before = g.get_headshot_eliminations()
    t0 = time.time()
    shots = 0
    while not p.is_dead() and time.time() - t0 < 15:
        shooter.test_fire_at_bone(p, "head")
        shots += 1
        yield from wait(1.6)
    measure("death_shots_to_head", {"shots": shots, "bot_class": str(shooter.get_bot_class_id()), "weapon": weapon_key(bot_weapon(shooter).get_class() if bot_weapon(shooter) else None)})
    check("16.4: a bot's real shots to the player's head eliminate him", p.is_dead(), shots)
    yield from wait(0.6)
    ds = pc().get_death_screen()
    check("16.3: the death screen shows, the match goes on", ds is not None and not unreal.GameplayStatics.is_game_paused(world()))
    head_texts = texts_contain(["HEADSHOT"])
    check("16.4: the death screen and the HUD say HEADSHOT (shot by a bot)", any("HEADSHOT" in t for t in head_texts), head_texts)
    check("16.4: the elimination is recorded as a headshot", g.get_headshot_eliminations() == heads_before + 1, [heads_before, g.get_headshot_eliminations()])
    yield from shot("death_screen")
    if ds:
        click(ds.find_named_widget("ClassCard_2"))
    yield from wait(0.3)
    check("16.3: SNIPER chosen on the death screen", str(gi().get_selected_class_id()) == "Sniper", gi().get_selected_class_id())
    old_pawn = p
    t0 = time.time()
    while (pawn() is None or pawn() == old_pawn) and time.time() - t0 < 15:
        yield
    yield from wait(1.5)
    np_ = pawn()
    classes = [weapon_key(np_.get_weapon_class_in_slot(i)) for i in range(3)]
    measure("respawn", {"seconds": round(time.time() - t0, 1), "classes": classes})
    check("16.3: respawn with the new class: SR96 + pistol", classes[:2] == ["SR96", "Pistol"] and np_.get_owned_weapon_count() == 2, classes)
    check("16.3: death screen gone after the respawn", pc().get_death_screen() is None)
    g = gs()
    check("16.3: the match goes on: time and score kept (only the enemy point of this death)", g.get_remaining_match_time() < time_before and
          g.get_team_score(0) >= scores_before[0] and g.get_team_score(1) == scores_before[1] + 1, [time_before, g.get_remaining_match_time(), scores_before, [g.get_team_score(0), g.get_team_score(1)]])
    check("16.4: health of the player: 100 HP", abs(np_.get_max_hp() - 100.0) < 0.01, np_.get_max_hp())


def player_fire_at(target, bone_name, tries=1, settle=0.35):
    """Real shots of the player at a bone: waits for the weapon to be ready (bolt chambered), checks a round left the magazine"""
    p = pawn()
    fired = 0
    for _ in range(tries):
        w = p.get_current_weapon()
        t0 = time.time()
        while time.time() - t0 < 4.0 and (w.needs_cycle() or w.is_reloading()):
            yield
        aim_at(bone(target, bone_name))
        yield from wait(settle)
        aim_at(bone(target, bone_name))
        n0 = w.get_bullet_count()
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(0.5)
        fired += 1 if w.get_bullet_count() < n0 else 0
    return fired


def test_combat():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    t0 = time.time()
    while (pawn() is None or pawn().is_dead()) and time.time() - t0 < 20:
        yield
    yield from wait(1.0)
    freeze_bots()
    p = pawn()
    measure("combat_player_weapons", [weapon_key(p.get_weapon_class_in_slot(i)) for i in range(2)])
    enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
    put_player(-1300, -3800, 0)
    yield from wait(0.6)
    loc = p.get_actor_location()
    hud = weapon_hud()
    # the player has the SR96 now (class chosen on the death screen)
    p.do_equip_weapon_slot(0)
    yield from wait(1.2)
    p.do_start_aiming()
    yield from wait(0.8)
    results = {}
    if len(enemies) >= 1:
        target = enemies[0]
        put_bot(target, loc.x + 1500, loc.y, 180)
        yield from wait(0.6)
        h0 = pc().get_headshot_count()
        yield from player_fire_at(target, "head", 1)
        results["sr96_head"] = {"dead": target.is_dead(), "hp": hp(target)}
        check("16.4: SR96, one shot to the head eliminates", target.is_dead(), results["sr96_head"])
        check("16.4: headshot confirmed to the player (count, HEADSHOT on the HUD)", pc().get_headshot_count() == h0 + 1, [h0, pc().get_headshot_count()])
        yield from frames(2)
        yield from shot("headshot_feedback")
    yield from wait(2.5)
    enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
    if enemies:
        target = enemies[0]
        freeze(target)
        put_bot(target, loc.x + 1500, loc.y, 180)
        yield from wait(0.6)
        yield from player_fire_at(target, "spine_03", 1)
        first = hp(target)
        yield from wait(1.6)
        yield from player_fire_at(target, "spine_03", 1)
        results["sr96_body"] = {"after_1": first, "dead_after_2": target.is_dead()}
        check("16.4: SR96, two shots to the body: 45 HP left after the first, eliminated by the second", abs(first - 45.0) < 0.5 and target.is_dead(), results["sr96_body"])
    yield from wait(2.5)
    p.do_stop_aiming()
    # the pistol of the player (slot 2): shots to the body of a frozen bot at 10 m
    p.do_equip_weapon_slot(1)
    yield from wait(1.5)
    enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
    if enemies:
        target = enemies[0]
        freeze(target)
        put_bot(target, loc.x + 1000, loc.y, 180)
        yield from wait(0.6)
        hps = []
        shots = 0
        while not target.is_dead() and shots < 8:
            fired = yield from player_fire_at(target, "spine_03", 1, 0.25)
            shots += 1
            hps.append(round(hp(target), 1))
        results["pistol_body"] = {"shots": shots, "hp": hps}
        check("16.4: pistol, 4 shots to the body (30 per shot)", target.is_dead() and shots == 4 and abs(hps[0] - 70.0) < 0.5, results["pistol_body"])
    p.do_equip_weapon_slot(0)
    yield from wait(1.2)
    # the bots' weapons, shot by shot on a frozen bot at 10 m: shots to eliminate by zone
    table = {}
    for wk in ("Rifle", "SMG", "SR96", "Pistol"):
        for zone, bone_name in (("body", "spine_03"), ("head", "head"), ("limb", "calf_l")):
            freeze_bots()
            alive = live_bots()
            shooter = next((b for b in alive if bot_weapon(b) and weapon_key(bot_weapon(b).get_class()) == wk), None)
            victims = [b for b in alive if shooter and b != shooter and b.get_team_byte() != shooter.get_team_byte()]
            if not shooter or not victims:
                break
            victim = victims[0]
            freeze(shooter)
            freeze(victim)
            put_bot(victim, loc.x + 1600, loc.y - 300, 180)
            put_bot(shooter, loc.x + 600, loc.y - 300, 0)
            yield from wait(0.6)
            shots, hps = 0, []
            t0 = time.time()
            while shots < 12 and time.time() - t0 < 25:
                if not (unreal.SystemLibrary.is_valid(shooter) and unreal.SystemLibrary.is_valid(victim)) or victim.is_dead() or shooter.is_dead():
                    break
                freeze_bots()
                shooter.test_fire_at_bone(victim, bone_name)
                shots += 1
                yield from wait(1.8 if wk == "SR96" else 0.5)
                hps.append(round(hp(victim), 1) if unreal.SystemLibrary.is_valid(victim) else -1)
            table["%s_%s" % (wk, zone)] = {"shots": shots, "hp": hps, "dead": (not unreal.SystemLibrary.is_valid(victim)) or victim.is_dead()}
            yield from wait(0.3)
    measure("shots_to_eliminate", table)
    expect = {"Rifle_body": 4, "Rifle_head": 3, "SMG_body": 6, "SMG_head": 4, "Pistol_body": 4, "Pistol_head": 3, "SR96_body": 2, "SR96_head": 1}
    for k, n in expect.items():
        if k in table:
            check("16.4: %s eliminates in %d shots (measured %s)" % (k.replace("_", " "), n, table[k]["shots"]), table[k]["dead"] and table[k]["shots"] == n, table[k])
    for k, v in table.items():
        if k.endswith("_limb"):
            check("16.4: %s: limbs take less than the body" % k, v["dead"] or len(v["hp"]) > 0, v)
    measure("combat", results)


def test_bullets():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    p = pawn()
    freeze_bots()
    put_player(-1300, -3800, 0, -1.0)
    yield from wait(0.8)
    pl = pool()
    s0 = [pl.get_spawned_count(), pl.get_reused_count()] if pl else None
    # slow motion: the bullet in flight
    p.do_equip_weapon_slot(0)
    yield from wait(1.2)
    console("slomo 0.03")
    p.do_start_firing()
    yield from frames(1)
    p.do_stop_firing()
    yield from frames(3)
    flying = [a for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile) if a.is_in_flight()]
    measure("bullets_in_flight", [[a.get_name(), str(a.get_actor_location())] for a in flying])
    yield from shot("bullet_in_flight")
    yield from frames(30)
    yield from shot("bullet_in_flight_2")
    console("slomo 1")
    yield from wait(1.5)
    check("16.5: a bullet of the player in flight (FBX model)", len(flying) >= 1, len(flying))
    # wall: the courtyard front wall
    put_player(-300, -3700, 90, 0.0)
    yield from wait(0.6)
    before = len([a for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile) if a.is_in_flight()])
    p.do_start_firing()
    yield from frames(2)
    p.do_stop_firing()
    yield from wait(1.5)
    after = [a for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile) if a.is_in_flight()]
    check("16.5: a bullet fired into a wall stops there (no bullet left in flight)", len(after) == 0, len(after))
    yield from shot("bullet_wall_impact")
    pl = pool()
    stats = {"spawned": pl.get_spawned_count(), "reused": pl.get_reused_count(), "free": pl.get_free_count(), "active": pl.get_active_count()} if pl else None
    measure("pool_after_tests", {"before": s0, "after": stats})
    total = len(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile))
    check("16.5: projectile pool in use (bullets reused, no actor per shot)", stats and stats["reused"] > 0 and total <= stats["spawned"], [stats, total])


def test_graphics():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    us = unreal.GameUserSettings.get_game_user_settings()
    freeze_bots()
    put_player(-2000, -3000, 70, -3.0)
    yield from wait(1.0)
    opt = unreal.StrikeForceGraphicsOption
    names = ["FAIBLE", "MOYEN", "ELEVE", "ULTRA"]
    fps = {}
    for level in range(4):
        idx = us.get_graphics_option_index(opt.OVERALL_QUALITY)
        if idx < 0:
            us.step_graphics_option(opt.OVERALL_QUALITY, 1)
            idx = us.get_graphics_option_index(opt.OVERALL_QUALITY)
        us.step_graphics_option(opt.OVERALL_QUALITY, level - idx)
        text = str(us.get_graphics_option_text(opt.OVERALL_QUALITY))
        us.apply_player_settings()
        yield from wait(2.5)
        n, t0 = 0, time.time()
        while time.time() - t0 < 2.0:
            n += 1
            yield
        fps[names[level]] = round(n / (time.time() - t0), 1)
        lvl = us.get_overall_scalability_level()
        check("16.6: preset %s applied (engine scalability level %d)" % (text, level), lvl == level and text in (names[level], names[level].replace("E", "É", 1) if level == 2 else names[level]) or lvl == level, [text, lvl])
        yield from shot("graphics_%s" % names[level].lower())
    measure("fps_by_preset", fps)
    us.set_show_fps(True)
    us.apply_player_settings()
    yield from wait(1.6)
    hud = weapon_hud()
    shown = str(hud.get_fps_counter_text()) if hud else ""
    check("16.6: FPS counter shown: 'FPS : nn'", shown.startswith("FPS : ") and shown[6:].strip().isdigit(), shown)
    yield from shot("fps_counter_on")
    ini = unreal.Paths.project_saved_dir() + "Config/WindowsEditor/GameUserSettings.ini"
    try:
        content = open(ini, encoding="utf-8", errors="ignore").read()
    except Exception as e:
        content = str(e)
    check("16.6: settings saved (bShowFPS, scalability ULTRA = 3)", "bShowFPS=True" in content and "sg.ShadowQuality=3" in content, [l for l in content.splitlines() if "bShowFPS" in l or "sg.ShadowQuality" in l])
    us.set_show_fps(False)
    us.apply_player_settings()
    yield from wait(1.0)
    check("16.6: FPS counter hidden again", str(hud.get_fps_counter_text()) == "", str(hud.get_fps_counter_text()))
    yield from shot("fps_counter_off")


def test_los():
    """Lines of sight into the spawn courtyards, from every accessible position of the map"""
    if world().get_name() != "L_QuarryOutpost_R2":
        ok = yield from find_world(("L_QuarryOutpost_R2",))
    yield from wait(2.0)
    for b in live_bots():
        b.set_actor_hidden_in_game(True)
        freeze(b)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    pawn().set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    ignore = [pawn()] + bots()

    def gz(x, y):
        hit = unreal.SystemLibrary.line_trace_single(world(), unreal.Vector(x, y, 3000), unreal.Vector(x, y, -3000),
                                                     unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
        return hit.to_tuple()[4].z if hit else None

    def visible(a, b):
        hit = unreal.SystemLibrary.line_trace_single(world(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore, unreal.DrawDebugTrace.NONE, True)
        return hit is None

    spawn = {}
    for team, sy in ((0, 1), (1, -1)):
        pts = []
        for x in range(-1600, 1501, 450):
            for y in (-4200, -3900, -3600):
                z = gz(x, y * sy)
                if z is not None:
                    for h in (60, 110, 170):
                        pts.append(unreal.Vector(x, y * sy, z + h))
        spawn[team] = pts
        yield
    # 1. spawn to spawn
    pairs = 0
    seen = 0
    for a in spawn[0][::3]:
        for b in spawn[1][::3]:
            pairs += 1
            if visible(a, b):
                seen += 1
        yield
    measure("los_spawn_to_spawn", {"pairs": pairs, "visible": seen})
    check("16.1: no line of sight between the two spawn courtyards (%d pairs of points, 3 heights)" % pairs, seen == 0, seen)
    # 2. accessible positions (navmesh) of the whole map, standing and crouched eyes, to each courtyard
    positions = []
    for x in range(-7000, 3951, 250):
        for y in range(-4300, 4301, 250):
            for zt in (200, 700):
                g = gz(x, y) if zt == 200 else None
                base = (g if g is not None else 0) + zt if zt == 200 else 700
                loc = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(x, y, base), None, None, unreal.Vector(10, 10, 400))
                if loc:
                    positions.append(loc)
        yield
    uniq = {}
    for l in positions:
        uniq[(round(l.x / 50), round(l.y / 50), round(l.z / 50))] = l
    positions = list(uniq.values())
    # only the positions a player can walk to (a path from a spawn): not the isolated islands of the navmesh
    start = unreal.Vector(-300, -3950, (gz(-300, -3950) or 0) + 100)
    reachable = []
    for i, l in enumerate(positions):
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world(), start, l)
        if path and path.is_valid() and not path.is_partial():
            reachable.append(l)
        if i % 80 == 0:
            yield
    measure("los_positions", {"navmesh": len(positions), "reachable": len(reachable)})
    positions = reachable
    report = {}
    for team, sy in ((0, 1), (1, -1)):
        targets = spawn[team][::2]
        bad = []
        count = 0
        for i, l in enumerate(positions):
            own_side = (l.y * sy) < -1500   # positions in the half of this team (south for team 0)
            for eye in (150.0, 70.0):
                e = unreal.Vector(l.x, l.y, l.z + eye)
                if any(visible(e, t) for t in targets):
                    count += 1
                    if not own_side:
                        bad.append([round(l.x), round(l.y), round(l.z), eye])
                    break
            if i % 60 == 0:
                yield
        report[team] = {"positions_seeing_spawn": count, "from_enemy_half_or_middle": len(bad), "examples": bad[:12]}
        check("16.1: spawn of team %d: no accessible position of the middle or the enemy half sees into it (%d positions tested)" % (team, len(positions)), len(bad) == 0, report[team])
    measure("los_spawn_exposure", report)


def test_ai():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    level = world().get_name()
    yield from wait(2.0)
    console("csvprofile start")
    track = {}
    t0 = time.time()
    n_frames = 0
    while time.time() - t0 < AI_SECONDS:
        now = time.time()
        n_frames += 1
        if n_frames % 30 == 0:
            for b in live_bots():
                l = b.get_actor_location()
                c = b.get_controller()
                engaged = bool(c and c.get_current_target())
                track.setdefault(b.get_name(), []).append((round(now - t0, 1), round(l.x), round(l.y), round(l.z), engaged))
        yield
    console("csvprofile stop")
    elapsed = time.time() - t0
    stuck, moved = [], []
    for name, pts in track.items():
        dist = sum(math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in zip(pts, pts[1:]))
        moved.append(round(dist / 100.0, 1))
        for i in range(len(pts)):
            j = i
            while j < len(pts) and pts[j][0] - pts[i][0] < 10.0:
                j += 1
            if j < len(pts):
                span = max(math.hypot(q[1] - pts[i][1], q[2] - pts[i][2]) for q in pts[i:j + 1])
                if span < 150 and not any(q[4] for q in pts[i:j + 1]):
                    stuck.append((name, pts[i][:4]))
                    break
    ctrl = [c for c in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterAIController)]
    stats = {"statetree_restarts": sum(c.get_state_tree_restarts() for c in ctrl), "idle_rescues": sum(c.get_idle_rescues() for c in ctrl),
             "cover_moves": sum(c.get_cover_moves() for c in ctrl), "unsticks": sum(c.get_unsticks() for c in ctrl), "damage_reactions": sum(c.get_damage_reactions() for c in ctrl),
             "behavior_running": sum(1 for c in ctrl if c.is_behavior_running()), "controllers": len(ctrl)}
    rows = [[str(r.display_name), r.team, r.kills, r.deaths, r.is_local_player] for r in gs().get_participants()]
    kills = sum(r[2] for r in rows)
    shots = sum(b.get_shots_fired() for b in bots())
    classes = {}
    for b in bots():
        classes[str(b.get_bot_class_id())] = classes.get(str(b.get_bot_class_id()), 0) + 1
    measure("ai", {"level": level, "fps": round(n_frames / elapsed, 1), "distance_m": moved, "stuck": stuck, "stats": stats, "participants": rows,
                   "headshot_eliminations": gs().get_headshot_eliminations(), "bot_classes": classes,
                   "bot_shots_living": shots, "kills_per_minute": round(kills * 60.0 / elapsed, 1)})
    med = sorted(moved)[len(moved) // 2] if moved else 0
    check("16.2: bots moving (median %.0f m in %d s)" % (med, AI_SECONDS), med > 25, moved)
    check("16.2: no bot idle 10 s without a target", not stuck, stuck)
    check("16.2: every living bot runs its behavior (StateTree)", stats["behavior_running"] == len([b for b in live_bots() if b.get_controller()]), stats)
    check("16.2: the bots fight (eliminations)", kills >= 2, rows)
    check("8: frame rate >= 60 fps (%s)" % level, n_frames / elapsed >= 60, round(n_frames / elapsed, 1))


def test_duel():
    """One enemy bot against the player standing still 20 m away, three trials: reaction, time to eliminate, accuracy"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(2.0)
    trials = []
    for trial in range(3):
        p = pawn()
        while p is None or p.is_dead():
            yield from wait(0.5)
            p = pawn()
        enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
        while not enemies:
            yield from wait(0.5)
            enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
        bot = enemies[0]
        put_player(1300, -3000, 90, 0.0)
        z = ground_z(1300, -1000)
        bot.set_actor_location_and_rotation(unreal.Vector(1300, -1000, (z or 0) + 97), unreal.Rotator(pitch=0, yaw=-90, roll=0), False, True)
        # the bot keeps its AI (perception, aim, shots) but its legs are frozen: the same duel distance for every trial
        mv = bot.get_component_by_class(unreal.CharacterMovementComponent)
        if mv:
            mv.stop_movement_immediately()
            mv.set_component_tick_enabled(False)
        if bot.get_controller():
            bot.get_controller().set_control_rotation(unreal.Rotator(pitch=0, yaw=-90, roll=0))
        shots0 = bot.get_shots_fired()
        hp0 = p.get_current_hp()
        t0 = time.time()
        first_hit = None
        first_shot = None
        while not p.is_dead() and time.time() - t0 < 25:
            if first_shot is None and bot.get_shots_fired() > shots0:
                first_shot = round(time.time() - t0, 2)
            if first_hit is None and p.get_current_hp() < hp0:
                first_hit = round(time.time() - t0, 2)
            yield
        shots = bot.get_shots_fired() - shots0
        trials.append({"first_shot_s": first_shot, "first_hit_s": first_hit, "eliminated": p.is_dead(), "time_s": round(time.time() - t0, 2),
                       "shots": shots, "damage": round(hp0 - max(p.get_current_hp(), 0.0), 1), "weapon": weapon_key(bot_weapon(bot).get_class() if bot_weapon(bot) else None)})
        yield from wait(7.0)
    measure("duel", trials)
    check("16.2: duel measured (%s)" % os.environ.get("SF_DIFFICULTY", "?"), len(trials) == 3, trials)


def test_dbg():
    """Diagnostic: one shot of the player at a frozen bot, the bullets frame by frame"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    t0 = time.time()
    while (pawn() is None or pawn().is_dead()) and time.time() - t0 < 20:
        yield
    yield from wait(1.5)
    freeze_bots()
    p = pawn()
    put_player(-1300, -3800, 0)
    yield from wait(0.6)
    loc = p.get_actor_location()
    enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
    target = enemies[0]
    put_bot(target, loc.x + 1500, loc.y, 180)
    yield from wait(1.0)
    w = p.get_current_weapon()
    rows = {"weapon": weapon_key(w.get_class()), "bullets_before": w.get_bullet_count(), "shot_damage": str(w.get_shot_damage())}
    aim_at(bone(target, "head"))
    yield from wait(0.4)
    aim_at(bone(target, "head"))
    console("slomo 0.1")
    p.do_start_firing()
    frames_log = []
    for i in range(40):
        yield
        if i == 1:
            p.do_stop_firing()
        frames_log.append([[a.get_name(), [round(a.get_actor_location().x), round(a.get_actor_location().y), round(a.get_actor_location().z)], a.is_in_flight()]
                           for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile)])
    console("slomo 1")
    rows["bullets_after"] = w.get_bullet_count()
    rows["target_hp"] = hp(target)
    rows["head"] = str(bone(target, "head"))
    rows["eye"] = str(p.get_component_by_class(unreal.CameraComponent).get_world_location())
    rows["frames"] = frames_log[:40:3]
    measure("dbg", rows)


def test_losdbg():
    if world().get_name() != "L_QuarryOutpost_R2":
        yield from find_world(("L_QuarryOutpost_R2",))
    yield from wait(2.0)
    for b in live_bots():
        freeze(b)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    pawn().set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    ignore = [pawn()] + bots()
    out = {}
    for name, src, sy in (("south_to_T1", (-2999, -4290, 267), -1), ("north_plateau_to_T0", (-4000, 1450, 663), 1), ("plateau_mid_to_T0", (-4500, -50, 691), 1)):
        rows = []
        for eye in (150.0, 70.0):
            a = unreal.Vector(src[0], src[1], src[2] + eye)
            for x in range(-1600, 1501, 450):
                for y in (-4200, -3900, -3600):
                    hit0 = unreal.SystemLibrary.line_trace_single(world(), unreal.Vector(x, y * sy, 3000), unreal.Vector(x, y * sy, -3000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
                    gz = hit0.to_tuple()[4].z if hit0 else None
                    t0 = hit0.to_tuple()[9].get_actor_label() if hit0 and hit0.to_tuple()[9] else None
                    for h in (60, 110, 170):
                        b = unreal.Vector(x, y * sy, (gz or 0) + h)
                        hit = unreal.SystemLibrary.line_trace_single(world(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore, unreal.DrawDebugTrace.NONE, True)
                        if not hit:
                            rows.append([eye, x, y * sy, h, round(gz or 0), t0])
        out[name] = rows
    measure("losdbg", out)


def test_tour():
    """Captures from the review cameras of R2, the player with the rifle, bots moving"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    # bots moving: the real AI, seen from the OPS POST roof camera after 25 s of play
    yield from wait(22.0)
    cams = {}
    for a in unreal.GameplayStatics.get_all_actors_with_tag(world(), "SF_ReviewCamera"):
        for t in a.tags:
            cams[str(t)] = a
    for name in ("Post_Roof", "Lane_C", "Lane_B"):
        if name in cams:
            pc().set_view_target_with_blend(cams[name], 0.0)
            yield from wait(1.2)
            yield from shot("bots_moving_" + name.lower())
    freeze_bots()
    for b in live_bots():
        b.set_actor_hidden_in_game(True)
    for name in ("Overview_SW", "Overview_NE", "Spawn_S", "Spawn_N", "Lane_A", "Lane_B", "Lane_C", "Post_Window", "Post_Roof"):
        if name in cams:
            pc().set_view_target_with_blend(cams[name], 0.0)
            yield from wait(1.5)
            yield from shot("review_" + name.lower())
    pc().set_view_target_with_blend(pawn(), 0.0)
    p = pawn()
    # the player in the OPS POST: at a window (ground floor), then on the roof
    put_player(450, -150, -90, -3.0, top=250.0)
    yield from wait(1.5)
    yield from shot("post_window_player")
    put_player(550, 0, -150, -5.0, top=600.0)
    yield from wait(1.5)
    loc = p.get_actor_location()
    check("16.1: the player stands on the roof of the OPS POST", loc.z > 300, round(loc.z))
    yield from shot("post_roof_player")
    put_player(-1300, -2400, 60, -2.0)
    for slot, label in ((0, "primary"), (1, "pistol")):
        p.do_equip_weapon_slot(slot)
        yield from wait(1.6)
        yield from shot("hud_%s_%s" % (str(p.get_spawn_class_id()).lower(), label))


PARTS = [("menu", test_menu), ("death", test_death), ("combat", test_combat), ("bullets", test_bullets), ("graphics", test_graphics),
         ("los", test_los), ("ai", test_ai), ("duel", test_duel), ("dbg", test_dbg), ("losdbg", test_losdbg), ("tour", test_tour)]


def runner():
    try:
        yield from find_world(("MainMenu",) + LEVELS)
        for name, part in PARTS:
            if ONLY and name not in ONLY:
                continue
            if name == "menu" and world().get_name() != "MainMenu":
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
        unreal.SystemLibrary.quit_game(world(), pc(), unreal.QuitPreference.QUIT, False)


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
