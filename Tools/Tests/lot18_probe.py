"""
Lot 18: in-game probe (Lot 17 tests kept: menu, persist, skins, weapons, spawn, duel, aimatch, loco) plus the Lot 18 parts:
  weapons18 materials, sight lines on screen, hip/ADS/fire/reload/sprint captures of the six weapons
  hits      hit reactions by zone and impact sounds; surfaces: wood / metal / concrete impacts on R3
  map       R3: every staircase walked, doors crossed, windows looked through, limits pushed; los18: spawn exposure
  perf      frame rate at the high and ultra presets; aimatch: + Lot 18 behaviors and lanes
Original Lot 17 description:
Lot 17: in-game probe (operators, AKS / AK47, sounds, dynamic spawns, tactical bots, crouch and traversal).

    UnrealEditor.exe StrikeForce.uproject <map URL> -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot18_probe.py"

SF_PROBE_PARTS (comma separated):
  menu     MainMenu: operator screen (every skin in the studio preview), FSB confirmed and saved, class screen with the weapon
           choices, Assault + AK47 chosen, launch; the player wears FSB and holds the AK47
  persist  MainMenu, a later launch: the profile is read back (skin, weapon of the class)
  skins    match: skins of the player and of the bots, team markers, lineup capture, player in third person
  weapons  match (Assault): AK47 shots, recoil, sound, reload, headshot; death, class Scout + AKS, respawn; SR96 new gunshot;
           rifle and pistol unchanged
  spawn    match: spawn records, camping of the enemy base, deaths of the player (TDM or DM by the URL)
  duel     Bots=1 NoAllies: one enemy bot against the invulnerable player (still, then moving): spotting and accuracy
  aimatch  9 bots, the player invulnerable in his base: brain statistics for SF_AI_SECONDS
  loco     crouch, sprint, slide, traversal scan on the level and real vaults / mantles / climbs
Writes Saved/Lot17/probe_<SF_PROBE_TAG>.json; captures in Saved/Screenshots in the order of its "shots" list.
"""
import json, os, time, math, random
import unreal

TAG = os.environ.get("SF_PROBE_TAG", "run")
OUT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "Lot18/probe_%s.json" % TAG
os.makedirs(os.path.dirname(OUT), exist_ok=True)
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
ONLY = [p for p in os.environ.get("SF_PROBE_PARTS", "").split(",") if p]
AI_SECONDS = float(os.environ.get("SF_AI_SECONDS", "90"))
state = {"world": None, "pc": None}
LEVELS = ("L_QuarryOutpost_R3", "L_QuarryOutpost_R2", "Industrial", "L_QuarryOutpost")
WEAPONS = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/"


def save():
    json.dump(log, open(OUT, "w", encoding="utf-8"), indent=1, default=str)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[lot18_probe] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:1500]})
    unreal.log_warning("[lot18_probe] %s %s %s" % ("PASS" if ok else "FAIL", name, str(detail)[:200]))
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
        for pc_ in unreal.ObjectIterator(unreal.PlayerController):
            if "Default__" in pc_.get_name():
                continue
            try:
                w = pc_.get_world()
            except Exception:
                continue
            if w and w.get_name() in names and w != exclude and pc_.get_editor_property("player_camera_manager"):
                state.update(world=w, pc=pc_)
                return True
        yield
    return False


def world():
    return state["world"]


def pc():
    return state["pc"]


def console(command):
    unreal.SystemLibrary.execute_console_command(world(), command, pc())


def shot(name, hide_ui=False):
    console("shot" if hide_ui else "shot showui")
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


def gm():
    return unreal.GameplayStatics.get_game_mode(world())


def ground_z(x, y, top=4000.0, ignore=None):
    hit = unreal.SystemLibrary.line_trace_single(world(), unreal.Vector(x, y, top), unreal.Vector(x, y, -3000),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore or ([pawn()] + bots()), unreal.DrawDebugTrace.NONE, True)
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


def put_actor(actor, x, y, yaw, height=97.0):
    z = ground_z(x, y)
    actor.set_actor_location_and_rotation(unreal.Vector(x, y, (z or 0) + height), unreal.Rotator(pitch=0, yaw=yaw, roll=0), False, True)


def aim_at(point):
    p = pawn()
    eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
    d = (point - eye).normal()
    pc().set_control_rotation(unreal.Rotator(pitch=math.degrees(math.asin(max(-1, min(1, d.z)))), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))


def bone(actor, name):
    """A bone of the animated mannequin of a combatant (its Mesh: hit zones), not of its skin or first person arms"""
    if not actor:
        return None
    mesh = actor.get_editor_property("mesh") if isinstance(actor, unreal.Character) else actor.get_component_by_class(unreal.SkeletalMeshComponent)
    return mesh.get_socket_location(name)


def weapon_key(cls):
    n = cls.get_name() if cls else ""
    return n.replace("BP_ShooterWeapon_", "").replace("_C", "")


def camera_actor():
    """A free camera: an actor of the level made movable (AActor::CalcCamera = its location and rotation)"""
    cam = state.get("cam")
    if cam is not None:
        try:
            cam.get_actor_location()
            return cam
        except Exception:
            pass
    pool_ = list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.TargetPoint)) + list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.PlayerStart))
    cam = pool_[0]
    cam.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    state["cam"] = cam
    return cam


def view_from(location, target):
    cam = camera_actor()
    d = target - location
    rot = unreal.Rotator(pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0)
    cam.set_actor_location_and_rotation(location, rot, False, True)
    pc().set_view_target_with_blend(cam, 0.0)
    return cam


def view_player():
    pc().set_view_target_with_blend(pawn(), 0.0)


def drain_sounds(seconds):
    """Reads the sound log every frame for a while (it only returns what was played since the last read)"""
    out = []
    end = time.time() + seconds
    while time.time() < end:
        out += list(unreal.StrikeForceAudioTestLibrary.read_sound_log(world()))
        yield
    state["sounds"] = out


def sound_log_has(entries, name):
    return [e for e in entries if name.lower() in e.lower()]


def operator_of(actor):
    return actor.get_operator_component() if actor else None


# =====================================================================================================================
# Menu: operator screen, weapon choices
# =====================================================================================================================

def test_menu():
    yield from find_world(("MainMenu",))
    yield from wait(3.0)
    menu = find_widget(unreal.ShooterMainMenuUI)
    check("17.8: the main menu keeps its three entries", all(menu.find_named_widget(n) for n in ("PlayButton", "SettingsButton", "QuitButton")))
    check("17.8: an operator card on the main menu (PERSONNALISER)", menu.find_named_widget("OperatorButton") is not None)
    yield from shot("menu_home_operator_card")
    click(menu.find_named_widget("OperatorButton"))
    yield from wait(1.5)
    screen = menu.get_operator_select()
    check("17.8: the operator screen opens", menu.is_operator_select_shown())
    previews = [a for a in unreal.ObjectIterator(unreal.ShooterOperatorPreview) if "Default__" not in a.get_name()]
    stage = previews[0] if previews else None
    skins = []
    for _ in range(8):
        sid = str(screen.get_shown_skin())
        if sid in skins:
            break
        skins.append(sid)
        yield from wait(1.6)
        comp = stage.get_component_by_class(unreal.ShooterOperatorComponent) if stage else None
        active = comp.is_skin_active() if comp else False
        check("17.4: preview of the skin %s (real skeletal mesh, retargeted)" % sid, active and str(comp.get_skin_id()) == sid, sid)
        yield from shot("operator_%s" % sid)
        screen.browse(1)
    measure("skins_in_menu", skins)
    check("17.4: SWAT, FSB and Quantum variants in the menu", "SWAT" in skins and "FSB" in skins and len(skins) >= 4, skins)
    # choose FSB and confirm
    while str(screen.get_shown_skin()) != "FSB":
        screen.browse(1)
        yield
    yield from wait(1.2)
    yield from shot("operator_screen_fsb")
    click(screen.find_named_widget("OperatorConfirmButton"))
    yield from wait(1.0)
    saved = unreal.GameplayStatics.does_save_game_exist(gi().get_profile_slot_name(), 0)
    check("17.9: FSB confirmed and saved in the profile (SaveGame)", str(gi().get_selected_skin_id()) == "FSB" and saved, (gi().get_selected_skin_id(), saved))
    check("17.8: back on the home, the card shows the operator", not menu.is_operator_select_shown())
    yield from shot("menu_home_fsb")
    # class screen with the weapon choices
    click(menu.find_named_widget("PlayButton"))
    yield from wait(0.8)
    setup = menu.get_match_setup()
    maps = [str(m.id) for m in gi().get_maps()]
    click(setup.find_named_widget("MapCard_%d" % maps.index("QuarryOutpost")))
    click(setup.find_named_widget("Mode_TDM"))
    click(setup.find_named_widget("Difficulty_3"))
    yield from wait(0.4)
    check("17.2: ÉLITE in the difficulties of the setup screen", "ELITE" in str(gi().get_match_settings().difficulty), gi().get_match_settings().difficulty)
    yield from shot("setup_elite")
    click(setup.find_named_widget("Difficulty_1"))
    click(setup.find_named_widget("LaunchButton"))
    yield from wait(0.8)
    cs = menu.get_class_select()
    opts = {n: cs.find_named_widget(n) is not None for n in ("WeaponOption_0_0", "WeaponOption_0_1", "WeaponOption_1_0", "WeaponOption_1_1", "WeaponOption_2_0")}
    check("17.5: weapon choices: Assault rifle / AK47, Scout SMG / AKS, Sniper SR96 only", opts["WeaponOption_0_1"] and opts["WeaponOption_1_1"] and not opts["WeaponOption_2_0"], opts)
    click(cs.find_named_widget("WeaponOption_1_1"))
    yield from wait(0.6)
    check("17.5: AKS chosen for the Scout", gi().get_selected_primary_index("Scout") == 1 and str(gi().get_selected_class_id()) == "Scout")
    yield from shot("class_select_scout_aks")
    click(cs.find_named_widget("WeaponOption_0_1"))
    yield from wait(0.6)
    check("17.5: AK47 chosen for the Assault", gi().get_selected_primary_index("Assault") == 1 and str(gi().get_selected_class_id()) == "Assault")
    yield from shot("class_select_assault_ak47")
    old = world()
    click(cs.find_named_widget("ClassConfirmButton"))
    yield from find_world(LEVELS, exclude=old)
    yield from wait(4.0)
    p = pawn()
    w0 = weapon_key(p.get_weapon_class_in_slot(0))
    w1 = weapon_key(p.get_weapon_class_in_slot(1))
    check("17.5: in the match: AK47 + pistol", w0 == "AK47" and w1 == "Pistol" and p.get_owned_weapon_count() == 2, (w0, w1))
    op = operator_of(p)
    check("17.4: the player wears FSB in the match", op.is_skin_active() and str(op.get_skin_id()) == "FSB", op.get_skin_id())
    fp_mesh = [c for c in p.get_components_by_class(unreal.SkeletalMeshComponent) if "First" in c.get_name()]
    arms = fp_mesh[0].get_material(0) if fp_mesh else None
    check("17.4: first person arms in the colors of the outfit", arms and "FPArms_FSB" in arms.get_name(), arms.get_name() if arms else None)
    yield from shot("ingame_ak47_fsb")


def test_persist():
    yield from find_world(("MainMenu",))
    yield from wait(2.0)
    check("17.9: after a restart, the skin of the profile (FSB)", str(gi().get_selected_skin_id()) == "FSB", gi().get_selected_skin_id())
    check("17.9: after a restart, the weapon of the class (Assault: AK47) and the class", gi().get_selected_primary_index("Assault") == 1, (gi().get_selected_class_id(), gi().get_selected_primary_index("Assault"), gi().get_selected_primary_index("Scout")))
    menu = find_widget(unreal.ShooterMainMenuUI)
    yield from shot("menu_after_restart")


# =====================================================================================================================
# Skins of the match
# =====================================================================================================================

def test_skins():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(4.0)
    p = pawn()
    op = operator_of(p)
    check("17.4: player skin active (profile)", op.is_skin_active(), op.get_skin_id())
    rows = []
    for b in live_bots():
        o = operator_of(b)
        c = o.get_marker_color()
        rows.append((b.get_team_byte(), str(b.get_operator_skin()), o.is_skin_active(), round(c.r, 2), round(c.g, 2), round(c.b, 2)))
    measure("bot_skins", rows)
    # where the skin is drawn: its head against the head of the animated mannequin
    diag = {}
    for b in live_bots():
        sid = str(b.get_operator_skin())
        if sid in diag:
            continue
        o = operator_of(b)
        sk = o.get_skin_mesh()
        base_head = bone(b, "head")
        head_name = "Head" if sid in ("SWAT", "FSB") else "head"
        skin_head = sk.get_socket_location(head_name) if sk else None
        origin, extent = (sk.get_local_bounds() if sk and hasattr(sk, "get_local_bounds") else (None, None))
        diag[sid] = {"base_head": [round(base_head.x), round(base_head.y), round(base_head.z)] if base_head else None,
                     "skin_head": [round(skin_head.x), round(skin_head.y), round(skin_head.z)] if skin_head else None,
                     "skin_comp": str(sk.get_world_location()) if sk else None, "visible": sk.is_visible() if sk else None,
                     "anim": sk.get_anim_instance().get_name() if sk and sk.get_anim_instance() else None,
                     "bounds": str(sk.bounds.box_extent) if sk and hasattr(sk, "bounds") else None}
    measure("skin_placement", diag)
    distinct = sorted(set(r[1] for r in rows))
    check("17.4: the bots wear several skins (>= 3)", len(distinct) >= 3, distinct)
    check("17.4: every bot skin active (retarget running)", all(r[2] for r in rows), rows)
    mode_tdm = "TEAM" in str(gi().get_match_settings().mode).upper()
    if mode_tdm:
        ally = [r[3:] for r in rows if r[0] == p.get_team_byte()]
        enemy = [r[3:] for r in rows if r[0] != p.get_team_byte()]
        check("17.4: team markers: allies blue, enemies red", all(a[2] > a[0] for a in ally) and all(e[0] > e[2] for e in enemy), (ally[:2], enemy[:2]))
    # lineup: one bot of each skin, in the open, facing the camera
    by_skin = {}
    for b in live_bots():
        by_skin.setdefault(str(b.get_operator_skin()), b)
    line = list(by_skin.values())[:6]
    x0, y0 = -200.0, -3950.0
    for i, b in enumerate(line):
        freeze(b)
        put_actor(b, x0 - 160 * (len(line) - 1) / 2.0 + 160 * i, y0, 90.0)
    yield from wait(1.0)
    gz = ground_z(x0, y0) or 0
    view_from(unreal.Vector(x0, y0 + 560, gz + 150), unreal.Vector(x0, y0, gz + 95))
    yield from wait(1.0)
    yield from shot("bots_lineup_skins", hide_ui=True)
    view_from(unreal.Vector(x0 + 230, y0 + 240, gz + 130), unreal.Vector(x0 + 80, y0, gz + 120))
    yield from wait(0.6)
    yield from shot("bots_lineup_close", hide_ui=True)
    # the player in third person
    put_player(x0 + 1000, y0, 90.0)
    yield from wait(1.5)
    pl = p.get_actor_location()
    view_from(unreal.Vector(pl.x + 90, pl.y + 330, pl.z + 40), unreal.Vector(pl.x, pl.y, pl.z))
    yield from wait(0.8)
    yield from shot("player_third_person", hide_ui=True)
    view_player()


# =====================================================================================================================
# Weapons and sounds
# =====================================================================================================================

def fire_burst(seconds):
    p = pawn()
    p.do_start_firing()
    yield from wait(seconds)
    p.do_stop_firing()


def test_weapons():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
    put_player(-1300, -2400, 60, -2.0)
    yield from wait(1.0)
    w = p.get_current_weapon()
    check("17.5: AK47 equipped (class Assault, choice of the profile)", weapon_key(w.get_class()) == "AK47", weapon_key(w.get_class()))
    yield from wait(1.5)
    # Lot 18: warm-up shot. The first shot of a weapon in a fresh game hitches (shaders): it would eat the measured burst
    p.do_start_firing()
    yield from frames(2)
    p.do_stop_firing()
    yield from wait(1.5)
    pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=60.0, roll=0.0))
    yield from wait(0.3)
    unreal.StrikeForceAudioTestLibrary.start_sound_log(world())
    before = w.get_bullet_count()
    pitch0 = pc().get_control_rotation().pitch
    p.do_start_firing()
    yield from drain_sounds(0.55)
    p.do_stop_firing()
    pitch1 = pc().get_control_rotation().pitch
    after = w.get_bullet_count()
    snd = state["sounds"]
    yield from drain_sounds(0.4)
    entries = snd + state["sounds"]
    fired = before - after
    check("17.5: AK47 fires (ammo used, 545 rounds/min)", 3 <= fired <= 7, (before, after))
    check("17.5: AK47 recoil climbs the view", pitch1 - pitch0 > 0.5, round(pitch1 - pitch0, 2))
    ak_sound = sound_log_has(entries, "SCUE_AK47_Fire_FP")
    check("17.6: the AK47 gunshot of the pack is played (FP cue for the holder, one per shot)", 1 <= len(ak_sound) <= fired + 1 and not sound_log_has(entries, "SCUE_AKS_Fire_FP"), (len(ak_sound), fired, ak_sound[:2]))
    measure("sound_log_ak47", entries[:30])
    p.do_start_firing()
    yield from wait(0.25)
    yield from shot("ak47_firing")
    p.do_stop_firing()
    p.do_start_aiming()
    yield from wait(0.6)
    yield from shot("ak47_aiming")
    p.do_stop_aiming()
    p.do_reload()
    yield from wait(3.1)
    check("17.5: AK47 reload to 30", w.get_bullet_count() == 30, w.get_bullet_count())
    # damage: body and head of a frozen enemy bot at 8 m
    enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
    if enemies:
        b = enemies[0]
        if world().get_name() == "L_QuarryOutpost_R3":
            # the open line of the yard (the hits test uses it too)
            put_player(500, -1100, 0.0, 0.0)
            put_actor(b, 1300, -1100, 90)
        else:
            put_player(1300, -3000, 90, 0.0)
            put_actor(b, 1300, -2200, 270)
        yield from wait(0.8)
        hp0 = b.get_editor_property("current_hp")
        # Lot 18: both shots aimed down the sights, repeated until one lands (a spread miss is not a damage error)
        p.do_start_aiming()
        yield from wait(0.8)
        hp1 = hp0
        for _ in range(3):
            aim_at(bone(b, "spine_03"))
            yield from frames(2)
            p.do_start_firing()
            yield from frames(2)
            p.do_stop_firing()
            yield from wait(0.8)
            hp1 = b.get_editor_property("current_hp")
            if hp1 < hp0:
                break
        hp2 = hp1
        for _ in range(3):
            aim_at(bone(b, "head"))
            yield from frames(2)
            p.do_start_firing()
            yield from frames(2)
            p.do_stop_firing()
            yield from wait(0.8)
            hp2 = 0.0 if b.is_dead() else b.get_editor_property("current_hp")
            if hp2 < hp1:
                break
        p.do_stop_aiming()
        measure("ak47_damage", [hp0, hp1, hp2])
        check("17.5: AK47 damage: 34 body, 58 head (balance data)", abs((hp0 - hp1) - 34) < 1.5 and (b.is_dead() or abs((hp1 - hp2) - 58) < 1.5), (hp0, hp1, hp2))
    # death, class Scout with the AKS, respawn
    gi().set_selected_primary_index("Scout", 1)
    gi().set_selected_class("Scout")
    p.test_set_invulnerable(False)
    yield from wait(2.0)
    unreal.GameplayStatics.apply_damage(p, 1000.0, None, None, None)
    yield from wait(1.0)
    yield from shot("death_screen_class")
    t0 = time.time()
    while time.time() - t0 < 12.0 and (pawn() is None or pawn() == p or pawn().is_dead()):
        yield
    yield from wait(2.0)
    p = pawn()
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
    w = p.get_current_weapon()
    check("17.5: after death and class change: AKS + pistol", weapon_key(p.get_weapon_class_in_slot(0)) == "AKS" and weapon_key(p.get_weapon_class_in_slot(1)) == "Pistol", (weapon_key(p.get_weapon_class_in_slot(0)), weapon_key(p.get_weapon_class_in_slot(1))))
    check("17.4: skin kept after the death", operator_of(p).is_skin_active() and str(operator_of(p).get_skin_id()) == str(gi().get_selected_skin_id()), operator_of(p).get_skin_id())
    put_player(-1300, -2400, 60, -2.0)
    yield from wait(1.5)
    unreal.StrikeForceAudioTestLibrary.start_sound_log(world())
    before = w.get_bullet_count()
    pitch0 = pc().get_control_rotation().pitch
    p.do_start_firing()
    yield from drain_sounds(0.55)
    p.do_stop_firing()
    pitch1 = pc().get_control_rotation().pitch
    snd = state["sounds"]
    yield from drain_sounds(0.4)
    entries = snd + state["sounds"]
    check("17.5: AKS fires and climbs", before - w.get_bullet_count() >= 4 and pitch1 - pitch0 > 0.3, (before, w.get_bullet_count(), round(pitch1 - pitch0, 2)))
    check("17.6: the AKS gunshot of the pack in first person, not the AK47 one", len(sound_log_has(entries, "SCUE_AKS_Fire_FP")) >= 1 and not sound_log_has(entries, "SCUE_AK47_Fire_FP"), sound_log_has(entries, "Fire_FP")[:3])
    p.do_start_firing()
    yield from wait(0.2)
    yield from shot("aks_firing")
    p.do_stop_firing()
    p.do_start_aiming()
    yield from wait(0.6)
    yield from shot("aks_aiming")
    p.do_stop_aiming()
    p.do_reload()
    yield from wait(2.9)
    check("17.5: AKS reload to 30", w.get_bullet_count() == 30, w.get_bullet_count())
    # sniper: the new gunshot
    gi().set_selected_class("Sniper")
    p.test_set_invulnerable(False)
    unreal.GameplayStatics.apply_damage(p, 1000.0, None, None, None)
    t0 = time.time()
    while time.time() - t0 < 12.0 and (pawn() is None or pawn() == p or pawn().is_dead()):
        yield
    yield from wait(2.5)
    p = pawn()
    p.test_set_invulnerable(True)
    put_player(-1300, -2400, 60, -2.0)
    yield from wait(1.0)
    unreal.StrikeForceAudioTestLibrary.start_sound_log(world())
    p.do_start_firing()
    yield from drain_sounds(0.1)
    p.do_stop_firing()
    snd = state["sounds"]
    yield from drain_sounds(1.6)
    entries = snd + state["sounds"]
    check("17.6: SR96 plays the new gunshot (SCUE_SR96_Fire_FP_New), the bolt sounds stay", len(sound_log_has(entries, "SCUE_SR96_Fire_FP_New")) >= 1, sound_log_has(entries, "SR96")[:4])
    measure("sound_log_sr96", entries[:20])
    # rifle and pistol unchanged (values of Lot 16)
    rc = unreal.load_class(None, WEAPONS + "BP_ShooterWeapon_Rifle.BP_ShooterWeapon_Rifle_C")
    pcl = unreal.load_class(None, WEAPONS + "BP_ShooterWeapon_Pistol.BP_ShooterWeapon_Pistol_C")
    r = unreal.get_default_object(rc)
    pi = unreal.get_default_object(pcl)
    vals = (r.get_magazine_size(), round(r.get_refire_rate(), 3), pi.get_magazine_size(), round(pi.get_refire_rate(), 3))
    check("17.5: rifle and pistol unchanged (magazine 40 / 10, rate 0.1 / 0.25)", vals == (40, 0.1, 10, 0.25), vals)


# =====================================================================================================================
# Dynamic spawns
# =====================================================================================================================

def records():
    g = gm()
    out = []
    for i in range(g.get_spawn_record_count()):
        r = g.get_spawn_record(i)
        out.append({"t": round(r.time, 1), "x": round(r.location.x), "y": round(r.location.y), "score": round(r.score), "near": round(r.nearest_enemy),
                    "seen": r.enemy_in_sight, "dyn": r.dynamic_point, "team": r.team, "player": r.player, "point": r.point_index})
    return out


def test_spawn():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    g = gm()
    tdm = "TEAM" in str(gi().get_match_settings().mode).upper()
    measure("dynamic_points", g.get_dynamic_spawn_point_count())
    check("17.3: spawn points generated on the navigation of %s" % world().get_name(), g.get_dynamic_spawn_point_count() >= 10, g.get_dynamic_spawn_point_count())
    p = pawn()
    p.test_set_invulnerable(True)
    yield from wait(float(os.environ.get("SF_SPAWN_FREE", "45")))
    free = records()
    # camping: the player stands where the enemies spawn most and eliminates every enemy around
    starts = list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.PlayerStart))
    enemy_tag = "Team1" if p.get_team_byte() == 0 else "Team0"
    base = [s.get_actor_location() for s in starts if str(s.get_editor_property("player_start_tag")) == enemy_tag and not s.actor_has_tag("SF_DynamicSpawn")]
    if not tdm or not base:
        used = {}
        for r in free:
            used[(r["x"] // 1000, r["y"] // 1000)] = used.get((r["x"] // 1000, r["y"] // 1000), 0) + 1
        cell = max(used, key=used.get) if used else (0, 0)
        camp = unreal.Vector(cell[0] * 1000 + 500, cell[1] * 1000 + 500, 0)
    else:
        camp = unreal.Vector(sum(v.x for v in base) / len(base), sum(v.y for v in base) / len(base), 0)
    put_player(camp.x, camp.y, 0.0)
    n0 = len(records())
    t0 = time.time()
    kills = 0
    shots_taken = 0
    while time.time() - t0 < float(os.environ.get("SF_SPAWN_CAMP", "60")):
        loc = p.get_actor_location()
        if (loc - camp).length() > 400:
            put_player(camp.x, camp.y, pc().get_control_rotation().yaw)
        for b in live_bots():
            if (b.get_team_byte() != p.get_team_byte() or not tdm) and (b.get_actor_location() - loc).length() < 3000:
                unreal.GameplayStatics.apply_damage(b, 500.0, pc(), p, None)
                kills += 1
        pc().set_control_rotation(unreal.Rotator(pitch=0, yaw=(time.time() * 40.0) % 360.0, roll=0))
        yield from wait(0.5)
    camp_records = [r for r in records()[n0:] if not r["player"] and (not tdm or r["team"] != p.get_team_byte())]
    measure("spawn_free", free)
    measure("spawn_camp", {"camp": [round(camp.x), round(camp.y)], "kills": kills, "records": camp_records})
    if camp_records:
        far = [r for r in camp_records if math.hypot(r["x"] - camp.x, r["y"] - camp.y) > 1500]
        unseen = [r for r in camp_records if not r["seen"]]
        check("17.3: camping the spawn: the enemies respawn elsewhere (> 15 m from the camper)", len(far) >= 0.9 * len(camp_records), "%d / %d" % (len(far), len(camp_records)))
        check("17.3: camping the spawn: no respawn in sight of an enemy", len(unseen) >= 0.9 * len(camp_records), "%d / %d" % (len(unseen), len(camp_records)))
        check("17.3: the respawns rotate (several points)", len(set(r["point"] for r in camp_records)) >= min(4, len(camp_records)), sorted(set(r["point"] for r in camp_records)))
    else:
        check("17.3: camping the spawn: respawns recorded", False, kills)
    # deaths of the player
    p.test_set_invulnerable(False)
    pspawns = []
    for i in range(4):
        yield from wait(2.0)
        cur = pawn()
        # Lot 18: the new pawn was made invulnerable for the measure: vulnerable again, or it never dies (Lot 17 test bug)
        cur.test_set_invulnerable(False)
        unreal.GameplayStatics.apply_damage(cur, 1000.0, None, None, None)
        t0 = time.time()
        while time.time() - t0 < 12.0 and (pawn() is None or pawn() == cur or pawn().is_dead()):
            yield
        yield from wait(0.5)
        pawn().test_set_invulnerable(True)
        loc = pawn().get_actor_location()
        pspawns.append((round(loc.x), round(loc.y)))
    prec = [r for r in records() if r["player"]]
    measure("player_spawns", {"locations": pspawns, "records": prec})
    check("17.3: the player's respawns rotate", len(set(pspawns)) >= 3, pspawns)
    check("17.3: the player never respawns in sight of an enemy", not any(r["seen"] for r in prec[-4:]), prec[-4:])
    allr = records()
    seen = [r for r in allr if r["seen"]]
    close = [r for r in allr if 0 < r["near"] < 1200]
    measure("spawn_summary", {"total": len(allr), "seen": len(seen), "closer_12m": len(close), "dynamic": sum(1 for r in allr if r["dyn"]),
                              "points": len(set(r["point"] for r in allr))})


# =====================================================================================================================
# Bots: duel and match statistics
# =====================================================================================================================

def controllers():
    return list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterAIController))


def test_duel():
    """Lot 18 protocol. One enemy bot (its full brain: perception, decisions, aim) against the invulnerable player, 20 m
    away in the open, the player 25 deg off the bot's view (in the field of view of every difficulty). Between two trials
    the bot is taken away until it has forgotten the player, so every trial measures a real first sight. Trials 1-2: the
    player stands still; 3-4: he strafes left and right."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    trials = []
    r3 = world().get_name() == "L_QuarryOutpost_R3"
    # comparable duels: an assault rifle bot (the class of a bot is drawn at random: a sniper would fire 5 bolt shots)
    weapon_name = None
    for _ in range(6):
        bots_ = live_bots()
        while not bots_:
            yield from wait(0.5)
            bots_ = live_bots()
        held = [weapon_key(a_.get_class()) for a_ in bots_[0].get_attached_actors() if isinstance(a_, unreal.ShooterWeapon)]
        primaries = [n_ for n_ in held if n_ != "Pistol"]
        weapon_name = primaries[0] if primaries else (held[0] if held else None)
        if weapon_name in ("Rifle", "AK47"):
            break
        unreal.GameplayStatics.apply_damage(bots_[0], 1000.0, None, None, None)
        yield from wait(1.0)
    measure("duel_bot_weapon", weapon_name)
    for trial in range(4):
        moving = trial >= 2
        bots_ = live_bots()
        while not bots_:
            yield from wait(0.5)
            bots_ = live_bots()
        bot = bots_[0]
        c = bot.get_controller()
        # a bot that just respawned is not possessed yet: wait for its AI controller
        t_possess = time.time()
        while c is None and time.time() - t_possess < 6.0:
            yield
            c = bot.get_controller()
        # forget: far away and out of sight, until the awareness is gone (15 s at most)
        put_player(-6500, 3800, 0.0, 0.0) if r3 else None
        put_actor(bot, 3600, -3800, 0.0) if r3 else None
        t_forget = time.time()
        while c and time.time() - t_forget < 15.0 and (c.get_awareness_of(p) > 0.02 or c.knows_about(p)):
            yield
        forgot = round(time.time() - t_forget, 1)
        if r3:
            put_player(-1900, 150, 0.0, 0.0)
            put_actor(bot, 150, 150, 155.0)
        else:
            put_player(1300, -3000, 90, 0.0)
            put_actor(bot, 1300, -500, 245.0)
        yield from wait(0.1)
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        hit = unreal.SystemLibrary.line_trace_single(world(), eye, bone(bot, "head"), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [p, bot] + [a_ for a_ in bots()], unreal.DrawDebugTrace.NONE, True)
        p.test_reset_hits()
        shots0 = bot.get_shots_fired()
        t0 = time.time()
        first_hit = first_spot = first_shot = None
        while time.time() - t0 < 8.0:
            if moving:
                side = 1.0 if int((time.time() - t0) / 1.2) % 2 == 0 else -1.0
                p.add_movement_input(unreal.Vector(0.0, side, 0.0), 1.0, False)
            now = round(time.time() - t0, 2)
            if first_spot is None and c and c.knows_about(p):
                first_spot = now
            if first_shot is None and bot.get_shots_fired() > shots0:
                first_shot = now
            if first_hit is None and p.get_test_hits_taken() > 0:
                first_hit = now
            yield
        shots = bot.get_shots_fired() - shots0
        hits = p.get_test_hits_taken()
        trials.append({"moving": moving, "line_clear": hit is None, "forgot_s": forgot, "spotted_at": first_spot, "first_shot": first_shot, "first_hit": first_hit,
                       "shots": shots, "hits": hits, "accuracy": round(hits / shots, 2) if shots else None})
        if trial == 1:
            yield from shot("duel_view", hide_ui=False)
    measure("duel", trials)
    diff = str(gi().get_match_settings().difficulty)
    check("18.2: duel %s: the bot spots the player in view and shoots in every trial" % diff, all(t["spotted_at"] is not None and t["shots"] > 0 for t in trials), trials)
    check("18.2: duel %s: no instant acquisition (spotted after >= 0.15 s)" % diff, all((t["spotted_at"] or 1) >= 0.15 for t in trials), [t["spotted_at"] for t in trials])
    check("18.2: duel %s: never 100%% accurate" % diff, all((t["accuracy"] or 0) < 1.0 for t in trials if t["shots"] >= 5), [t["accuracy"] for t in trials])


def test_aimatch():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(2.0)
    p = pawn()
    p.test_set_invulnerable(True)
    level = world().get_name()
    track = {}
    t0 = time.time()
    n_frames = 0
    captured = set()
    while time.time() - t0 < AI_SECONDS:
        now = time.time()
        n_frames += 1
        if n_frames % 30 == 0:
            for b in live_bots():
                l = b.get_actor_location()
                c = b.get_controller()
                engaged = bool(c and (c.get_current_target() or c.get_intent_name() in ("Investigate",)))
                track.setdefault(b.get_name(), []).append((round(now - t0, 1), round(l.x), round(l.y), round(l.z), engaged))
            # captures: a bot taking cover / crouched, and a fight
            if "cover" not in captured and now - t0 > 15:
                for b in live_bots():
                    c = b.get_controller()
                    if c and (b.is_cover_crouching() or c.get_intent_name() in ("TakeCover", "Retreat")) and c.get_current_target() is None:
                        l = b.get_actor_location()
                        f = b.get_actor_forward_vector()
                        view_from(unreal.Vector(l.x - f.x * 380 + 120, l.y - f.y * 380 + 120, l.z + 120), l)
                        captured.add("cover")
                        yield from frames(4)
                        yield from shot("bots_cover_%s" % TAG, hide_ui=True)
                        view_player()
                        break
            if "fight" not in captured and now - t0 > 25:
                for b in live_bots():
                    c = b.get_controller()
                    if c and c.get_current_target():
                        l = b.get_actor_location()
                        tl = c.get_current_target().get_actor_location()
                        mid = (l + tl) * 0.5
                        side = unreal.Vector(-(tl.y - l.y), tl.x - l.x, 0).normal()
                        view_from(unreal.Vector(l.x + side.x * 500 - (tl.x - l.x) * 0.15, l.y + side.y * 500 - (tl.y - l.y) * 0.15, l.z + 220), l)
                        captured.add("fight")
                        yield from frames(4)
                        yield from shot("bots_fight_%s" % TAG, hide_ui=True)
                        view_player()
                        break
        yield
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
    ctrl = controllers()

    def total(f):
        return sum(f(c) for c in ctrl)
    spot_n = total(lambda c: c.get_spot_count())
    stats = {"spots": spot_n, "mean_spot_time": round(sum(c.get_mean_spot_time() * c.get_spot_count() for c in ctrl) / spot_n, 2) if spot_n else None,
             "flanks": total(lambda c: c.get_flanks()), "repositions": total(lambda c: c.get_repositions()), "retreats": total(lambda c: c.get_retreats()),
             "supports": total(lambda c: c.get_supports()), "investigations": total(lambda c: c.get_investigations()), "cover_takes": total(lambda c: c.get_cover_takes()),
             "target_switches": total(lambda c: c.get_target_switches()), "time_with_threat": round(total(lambda c: c.get_time_with_threat())),
             "time_out_of_sight": round(total(lambda c: c.get_time_out_of_sight())), "time_crouched": round(total(lambda c: c.get_time_crouched())),
             "idle_rescues": total(lambda c: c.get_idle_rescues()), "unsticks": total(lambda c: c.get_unsticks()),
             "behavior_running": sum(1 for c in ctrl if c.is_behavior_running()), "controllers": len(ctrl),
             "intents": [str(c.get_intent_name()) for c in ctrl]}
    rows = [[str(r.display_name), r.team, r.kills, r.deaths, r.is_local_player] for r in gs().get_participants()]
    kills = sum(r[2] for r in rows if not r[4])
    shots = sum(b.get_shots_fired() for b in bots())
    measure("aimatch", {"level": level, "difficulty": str(gi().get_match_settings().difficulty), "fps": round(n_frames / elapsed, 1), "distance_m": moved,
                        "stuck": stuck, "stats": stats, "participants": rows, "kills_per_minute": round(kills * 60.0 / elapsed, 1), "bot_shots_living": shots,
                        "headshots": gs().get_headshot_eliminations()})
    med = sorted(moved)[len(moved) // 2] if moved else 0
    check("17.2: bots moving (median %.0f m)" % med, med > 25, moved)
    check("17.2: no bot idle 10 s without a reason", not stuck, stuck)
    check("17.2: the tactical brain runs on every bot", stats["behavior_running"] == len([b for b in live_bots() if b.get_controller()]), stats["behavior_running"])
    check("17.2: the bots fight (eliminations)", kills >= 2, rows)
    check("17.10: frame rate >= 60 fps (%s)" % level, n_frames / elapsed >= 60, round(n_frames / elapsed, 1))


# =====================================================================================================================
# Locomotion
# =====================================================================================================================

def traversal_name(t):
    # "<ShooterTraversalType.VAULT: 1>" -> "VAULT" (Lot 18: the enum text kept ": 1>" and no real move was ever tried)
    return str(t).split(".")[-1].split(":")[0].strip(" >")


def test_loco():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    level = world().get_name()
    p = pawn()
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
    cap = p.get_component_by_class(unreal.CapsuleComponent)
    cam = p.get_component_by_class(unreal.CameraComponent)
    nav = unreal.NavigationSystemV1
    # open ground: from a nav point near the player start
    # Lot 18: known open lanes (the spawn point is dynamic now: a slide from it can meet a wall). Industrial: the clear
    # 48 m lane of y = 1050 (Lot 10)
    if level.startswith("L_Quarry"):
        put_player(-1300, -2400, 60.0)
    else:
        # under the roof of the warehouse: the ground is searched from 2.5 m, not from the sky
        put_player(-2300, 1050, 0.0, top=250.0)
    yield from wait(1.0)
    h0 = cap.get_scaled_capsule_half_height()
    z0 = cam.get_world_location().z
    p.do_toggle_crouch()
    yield from wait(0.8)
    h1 = cap.get_scaled_capsule_half_height()
    z1 = cam.get_world_location().z
    check("17.7 %s: crouch: capsule lowered and camera down" % level, p.is_player_crouching() and h1 < h0 - 15 and z0 - z1 > 30, (round(h0), round(h1), round(z0 - z1)))
    yield from shot("crouch_fp_%s" % level)
    if level.startswith("L_Quarry"):
        l = p.get_actor_location()
        f = p.get_actor_forward_vector()
        view_from(unreal.Vector(l.x + f.x * 300 + 100, l.y + f.y * 300 + 60, l.z + 40), l)
        yield from wait(0.5)
        yield from shot("crouch_tp", hide_ui=True)
        view_player()
    p.do_start_sprint()
    yield from wait(0.4)
    check("17.7 %s: sprint stands up (no sprint crouched)" % level, not p.is_player_crouching(), p.is_player_crouching())
    p.do_stop_sprint()
    yield from wait(0.5)
    p.do_toggle_crouch()
    yield from wait(0.5)
    p.do_jump_start()
    yield from wait(0.6)
    check("17.7 %s: the jump control stands up from the crouch" % level, not p.is_player_crouching())
    # slide still works
    p.do_start_sprint()
    t0 = time.time()
    slid = False
    while time.time() - t0 < 2.0:
        p.add_movement_input(p.get_actor_forward_vector(), 1.0, False)
        if time.time() - t0 > 1.0 and not slid:
            p.do_slide()
            slid = True
        if p.is_sliding():
            break
        yield
    check("17.7 %s: the slide still works" % level, p.is_sliding())
    p.do_stop_sprint()
    yield from wait(1.5)
    # traversal scan: points near the covers and random navigable points, 8 directions each
    tc = p.get_traversal_component()
    candidates = [t.get_actor_location() for t in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.TargetPoint) if t.actor_has_tag("BotCover") or t.actor_has_tag("BotRoamPoint")]
    origin = p.get_actor_location()
    for _ in range(80):
        r = nav.get_random_reachable_point_in_radius(world(), origin, 6000.0)
        if r:
            candidates.append(r)
    random.shuffle(candidates)
    found = {}
    tried = 0
    walls = 0
    for c in candidates[:140]:
        put_actor(p, c.x, c.y, 0.0, 100.0)
        yield
        for k in range(8):
            yaw = k * 45.0
            pc().set_control_rotation(unreal.Rotator(pitch=0, yaw=yaw, roll=0))
            res = tc.find_traversal()
            kind = traversal_name(res[0])
            tried += 1
            if kind != "NONE":
                found.setdefault(kind, []).append({"x": round(c.x), "y": round(c.y), "yaw": yaw, "ledge": [round(res[1].x), round(res[1].y), round(res[1].z)], "end": [round(res[2].x), round(res[2].y), round(res[2].z)]})
            else:
                loc = p.get_actor_location()
                f = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
                hit = unreal.SystemLibrary.line_trace_single(world(), loc, loc + f * 110, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [p], unreal.DrawDebugTrace.NONE, True)
                if hit:
                    walls += 1
        if sum(len(v) for v in found.values()) > 40 and all(k in found for k in ("VAULT", "MANTLE", "CLIMB")):
            break
    measure("traversal_scan_%s" % level, {"tried": tried, "walls_refused": walls, "found": {k: len(v) for k, v in found.items()}, "samples": {k: v[:4] for k, v in found.items()}})
    check("17.7 %s: obstacles of the level found for the moves" % level, sum(len(v) for v in found.values()) > 0, {k: len(v) for k, v in found.items()})
    # real moves: one of each type, from the jump control
    results = {}
    for kind in ("VAULT", "MANTLE", "CLIMB"):
        if kind not in found:
            continue
        for attempt in found[kind][:3]:
            put_actor(p, attempt["x"], attempt["y"], 0.0, 100.0)
            pc().set_control_rotation(unreal.Rotator(pitch=-5.0, yaw=attempt["yaw"], roll=0))
            # Lot 18: on the ground first (the jump control only starts a move from the ground)
            yield from wait(0.6)
            start = p.get_actor_location()
            p.do_jump_start()
            yield from frames(2)
            if not p.is_traversing():
                results.setdefault("not_started", []).append(kind)
                continue
            mid_shot = False
            t0 = time.time()
            while p.is_traversing() and time.time() - t0 < 3.0:
                if not mid_shot and tc.get_progress() > 0.42:
                    mid_shot = True
                    yield from shot("%s_fp_%s" % (kind.lower(), level))
                yield
            yield from wait(0.3)
            end = p.get_actor_location()
            e = attempt["end"]
            reached = math.dist((end.x, end.y), (e[0], e[1])) < 60 and end.z > start.z - 40 if kind != "VAULT" else math.dist((end.x, end.y), (e[0], e[1])) < 120
            mv = p.get_component_by_class(unreal.CharacterMovementComponent)
            # "<EMovementMode.MOVE_WALKING: 1>": the enum text (Lot 18: endswith() never matched it)
            mode_text = str(mv.get_editor_property("movement_mode"))
            walking = "WALKING" in mode_text or "FALLING" in mode_text
            # the capsule is free where it ended (no wall crossed, nothing inside geometry)
            free = not unreal.SystemLibrary.capsule_overlap_actors(world(), end, cap.get_scaled_capsule_radius() - 3, cap.get_scaled_capsule_half_height() - 3,
                                                                    [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2], None, [p])
            results[kind] = {"from": [round(start.x), round(start.y), round(start.z)], "to": [round(end.x), round(end.y), round(end.z)], "height": round(tc.get_last_obstacle_height()),
                             "reached": reached, "movement_back": walking, "capsule_free": free, "weapon_ready": p.get_current_weapon() is not None}
            check("17.7 %s: %s over %d cm: end reached, capsule free, movement back" % (level, kind, tc.get_last_obstacle_height()), reached and walking and free, results[kind])
            # third person view of the same move
            if level.startswith("L_Quarry"):
                put_actor(p, attempt["x"], attempt["y"], 0.0, 100.0)
                pc().set_control_rotation(unreal.Rotator(pitch=-5.0, yaw=attempt["yaw"], roll=0))
                yield from frames(3)
                s = p.get_actor_location()
                fwd = unreal.Vector(math.cos(math.radians(attempt["yaw"])), math.sin(math.radians(attempt["yaw"])), 0)
                side = unreal.Vector(-fwd.y, fwd.x, 0)
                p.do_jump_start()
                yield
                t0 = time.time()
                taken = False
                while p.is_traversing() and time.time() - t0 < 3.0:
                    if not taken and tc.get_progress() > 0.45:
                        l = p.get_actor_location()
                        view_from(unreal.Vector(l.x + side.x * 330 - fwd.x * 120, l.y + side.y * 330 - fwd.y * 120, l.z + 60), l)
                        taken = True
                        yield from frames(2)
                        yield from shot("%s_tp" % kind.lower(), hide_ui=True)
                        view_player()
                    yield
            break
    measure("traversal_moves_%s" % level, results)
    check("17.7 %s: real moves performed from the jump control (vault / mantle / climb)" % level, any(k in results for k in ("VAULT", "MANTLE", "CLIMB")), results)
    # a jump where there is nothing: a jump
    put_player(*((-1300, -2400) if level.startswith("L_Quarry") else (origin.x, origin.y)), 60.0)
    yield from wait(0.5)
    p.do_jump_start()
    yield from wait(0.15)
    check("17.7 %s: no obstacle: a normal jump" % level, not p.is_traversing() and p.get_velocity().z > 100, round(p.get_velocity().z))


def test_diag():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(4.0)
    picked = {}
    for b in live_bots():
        sid = str(b.get_operator_skin())
        if sid in ("SWAT", "FSB", "Recon") and sid not in picked:
            picked[sid] = b
    out = {}
    for i, (sid, b) in enumerate(sorted(picked.items())):
        freeze(b)
        put_actor(b, -360 + 160 * i, -3950, 90.0)
    yield from wait(1.5)
    for sid, b in picked.items():
        sk = operator_of(b).get_skin_mesh()
        names = ["Head", "Hips", "LeftFoot", "SF_" + sid] if sid in ("SWAT", "FSB") else ["head", "pelvis", "foot_l", "root"]
        loc = b.get_actor_location()
        out[sid] = {n: [round(v - w) for v, w in zip((sk.get_socket_location(n).x, sk.get_socket_location(n).y, sk.get_socket_location(n).z), (loc.x, loc.y, loc.z))] for n in names}
        out[sid]["manny_head"] = [round(v - w) for v, w in zip((bone(b, "head").x, bone(b, "head").y, bone(b, "head").z), (loc.x, loc.y, loc.z))]
        out[sid]["comp"] = [round(v - w) for v, w in zip((sk.get_world_location().x, sk.get_world_location().y, sk.get_world_location().z), (loc.x, loc.y, loc.z))]
        out[sid]["comp_rot"] = str(sk.get_world_rotation())
    measure("diag_bones", out)
    gz = ground_z(-200, -3950) or 0
    view_from(unreal.Vector(-200, -3480, gz + 140), unreal.Vector(-200, -3950, gz + 95))
    yield from wait(1.0)
    yield from shot("diag_skins", hide_ui=True)
    view_from(unreal.Vector(250, -3700, gz + 160), unreal.Vector(-200, -3950, gz + 80))
    yield from wait(1.0)
    yield from shot("diag_skins_side", hide_ui=True)
    view_player()


def test_dmg():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
    put_player(1300, -3000, 90, 0.0)
    yield from wait(1.0)
    enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
    b = enemies[0]
    put_actor(b, 1300, -2200, 270.0)
    yield from wait(1.0)
    eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
    target = bone(b, "spine_03")
    hit = unreal.SystemLibrary.line_trace_single(world(), eye, target + (target - eye).normal() * 50, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [p], unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    info = {"eye": str(eye), "target": str(target), "bot": str(b.get_actor_location()), "hit_actor": t[9].get_name() if t and t[9] else None,
            "hit_comp": t[10].get_name() if t and t[10] else None, "hit_at": str(t[4]) if t else None, "protected": b.is_spawn_protected()}
    m = b.get_editor_property("mesh")
    try:
        r = m.k2_line_trace_component(eye, target + (target - eye).normal() * 50, False, False, False)
        info["component_trace"] = str(r)[:400]
    except Exception as e:
        info["component_trace"] = "err " + str(e)
    info["mesh_hidden"] = m.get_editor_property("hidden_in_game")
    info["mesh_collision"] = str(m.get_collision_enabled())
    info["mesh_profile"] = str(m.get_collision_profile_name())
    info["phys_asset"] = str(m.get_editor_property("physics_asset_override")) + " / " + str(m.get_skinned_asset().get_editor_property("physics_asset") if m.get_skinned_asset() else None)
    w = p.get_current_weapon()
    hp0 = b.get_editor_property("current_hp")
    ammo0 = w.get_bullet_count()
    aim_at(target)
    yield from frames(2)
    p.do_start_firing()
    track = []
    for i in range(6):
        yield
        for pr in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile):
            if pr.is_in_flight():
                l = pr.get_actor_location()
                track.append((i, round(l.x), round(l.y), round(l.z)))
        if i == 1:
            p.do_stop_firing()
    yield from wait(1.0)
    info["projectiles"] = track[:12]
    info["player_loc"] = str(p.get_actor_location())
    info["weapon_loc"] = str(w.get_actor_location())
    info["weapon_parent"] = w.get_attach_parent_actor().get_name() if w.get_attach_parent_actor() else None
    info["weapon_owner"] = w.get_owner().get_name() if w.get_owner() else None
    info["pawn_name"] = p.get_name()
    for c in w.get_components_by_class(unreal.SkeletalMeshComponent):
        par = c.get_attach_parent()
        info["attach_" + c.get_name()] = (par.get_name() if par else None, par.get_owner().get_name() if par else None, str(c.get_world_location()), str(c.get_skeletal_mesh_asset().get_name() if c.get_skeletal_mesh_asset() else None))
    fpm = [c for c in p.get_components_by_class(unreal.SkeletalMeshComponent) if "First" in c.get_name()]
    info["player_fp_mesh"] = str(fpm[0].get_world_location()) if fpm else None
    info["player_fp_socket"] = str(fpm[0].get_socket_location("HandGrip_R")) if fpm else None
    fp = [c for c in w.get_components_by_class(unreal.SkeletalMeshComponent)]
    info["muzzles"] = [(c.get_name(), str(c.get_socket_location("Muzzle"))) for c in fp]
    info.update({"hp": [hp0, b.get_editor_property("current_hp")], "ammo": [ammo0, w.get_bullet_count()], "weapon": w.get_name()})
    measure("dmg_debug", info)
    yield from shot("dmg_view")
    check("debug damage", info["hp"][1] < info["hp"][0], info)



# =====================================================================================================================
# Lot 18 parts (appended to the helpers and tests of lot18_probe.py by make_lot18_probe.py)
# =====================================================================================================================

R3 = "L_QuarryOutpost_R3"
CHECKS_JSON = os.environ.get("SF_R3_CHECKS", "D:/StrikeForce_Storage/Work/Lot18/r3/build_report_checks.json")
WEAPON_SET = [("Assault", 0, "Rifle"), ("Assault", 1, "AK47"), ("Scout", 0, "SMG"), ("Scout", 1, "AKS"), ("Sniper", 0, "SR96")]
VIEW18 = (700, -1100, 8.0)


def respawn_as(class_id, option):
    gi().set_selected_primary_index(class_id, option)
    gi().set_selected_class(class_id)
    cur = pawn()
    if cur:
        cur.test_set_invulnerable(False)
        unreal.GameplayStatics.apply_damage(cur, 1000.0, None, None, None)
    t0 = time.time()
    while time.time() - t0 < 14.0 and (pawn() is None or pawn() == cur or pawn().is_dead()):
        yield
    yield from wait(2.5)
    p = pawn()
    p.test_set_invulnerable(True)
    return p


def fp_weapon_mesh(w):
    for c in w.get_components_by_class(unreal.SkeletalMeshComponent):
        if "First" in c.get_name():
            return c
    return None


def screen_of(location):
    res = unreal.GameplayStatics.project_world_to_screen(pc(), location, False)
    if isinstance(res, tuple):
        pos = [r for r in res if isinstance(r, unreal.Vector2D)]
        ok = [r for r in res if isinstance(r, bool)]
        return (pos[0] if pos else None) if (not ok or ok[0]) else None
    return res


def viewport():
    v = unreal.WidgetLayoutLibrary.get_viewport_size(world())
    return v.x, v.y


def weapon_screen_report(w, name, aiming):
    """Sight points of the Feel Settings projected on the screen (pixels from the center), screen share of the weapon"""
    comp = fp_weapon_mesh(w)
    # the Feel Settings are editor-only for Python in -game: exported from the Blueprints by Tools/Tests/lot18_read_feel.py
    fs = json.load(open(os.environ.get("SF_FEEL_JSON", "D:/StrikeForce_Storage/Work/Lot18/sights/feel.json"))).get(name, {})
    vx, vy = viewport()
    out = {"weapon": name, "aiming": aiming}
    if comp:
        t = comp.get_world_transform()
        for key in ("sight_rear", "sight_front"):
            if key not in fs:
                continue
            s = screen_of(t.transform_location(unreal.Vector(*fs[key])))
            out[key] = [round(s.x - vx * 0.5, 1), round(s.y - vy * 0.5, 1)] if s else None
        bounds = unreal.SystemLibrary.get_component_bounds(comp)
        origin, extent = bounds[0], bounds[1]
        pts = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    s = screen_of(unreal.Vector(origin.x + sx * extent.x, origin.y + sy * extent.y, origin.z + sz * extent.z))
                    if s:
                        pts.append((min(max(s.x, 0), vx), min(max(s.y, 0), vy)))
        if pts:
            xs, ys = [p_[0] for p_ in pts], [p_[1] for p_ in pts]
            out["screen_box"] = [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))]
            out["screen_share"] = round((max(xs) - min(xs)) * (max(ys) - min(ys)) / (vx * vy), 3)
        mats = []
        for c in w.get_components_by_class(unreal.SkeletalMeshComponent):
            for i in range(c.get_num_materials()):
                m = c.get_material(i)
                mats.append(m.get_path_name() if m else "None")
        out["materials"] = mats
    out["align"] = fs.get("align_sights_when_aiming")
    return out


def test_weapons18():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    pawn().test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
        b.set_actor_location(unreal.Vector(-6500, 3800, 2000), False, True)
    reports = []
    for class_id, option, name in WEAPON_SET:
        p = yield from respawn_as(class_id, option)
        for b in live_bots():
            freeze(b)
            b.set_actor_location(unreal.Vector(-6500, 3800, 2000), False, True)
        put_player(VIEW18[0], VIEW18[1], VIEW18[2], 0.0)
        yield from wait(1.5)
        w = p.get_current_weapon()
        got = weapon_key(w.get_class())
        check("18.3: %s equipped (class %s)" % (name, class_id), got == name, got)
        hip = weapon_screen_report(w, name, False)
        bad = [m for m in hip.get("materials", []) if "WorldGrid" in m or "DefaultMaterial" in m or m == "None"]
        check("18.3.1: %s renders with its own materials (no default grey material)" % name, not bad and hip.get("materials"), hip.get("materials"))
        yield from shot("w18_%s_hip" % name)
        p.do_start_aiming()
        yield from wait(1.0)
        ads = weapon_screen_report(w, name, True)
        reports.append({"hip": hip, "ads": ads})
        yield from shot("w18_%s_ads" % name)
        if ads.get("align") and ads.get("sight_rear") and ads.get("sight_front"):
            err = max(abs(ads["sight_rear"][0]), abs(ads["sight_rear"][1]), abs(ads["sight_front"][0]), abs(ads["sight_front"][1]))
            check("18.3.2: %s: the sight line is on the center of the screen in ADS (rear and front within 3 px)" % name, err <= 3.0, (ads["sight_rear"], ads["sight_front"]))
        p.do_start_firing()
        yield from wait(0.12)
        yield from shot("w18_%s_ads_fire" % name)
        p.do_stop_firing()
        yield from wait(0.6)
        p.do_stop_aiming()
        yield from wait(0.5)
        p.do_start_firing()
        yield from wait(0.25 if name != "SR96" else 0.05)
        p.do_stop_firing()
        yield from wait(1.4)
        before = w.get_bullet_count()
        p.do_reload()
        yield from wait(1.0)
        yield from shot("w18_%s_reload" % name)
        yield from wait(3.5)
        check("18.3: %s reload refills the magazine" % name, w.get_bullet_count() > before, (before, w.get_bullet_count()))
        p.do_start_sprint()
        t0 = time.time()
        while time.time() - t0 < 0.9:
            p.add_movement_input(p.get_actor_forward_vector(), 1.0, False)
            yield
        yield from shot("w18_%s_sprint" % name)
        p.do_stop_sprint()
        yield from wait(0.6)
    # pistol: slot 2 of the last class
    p = pawn()
    p.do_equip_weapon_slot(1)
    yield from wait(1.2)
    w = p.get_current_weapon()
    put_player(VIEW18[0], VIEW18[1], VIEW18[2], 0.0)
    yield from wait(0.8)
    hip = weapon_screen_report(w, "Pistol", False)
    yield from shot("w18_Pistol_hip")
    p.do_start_aiming()
    yield from wait(0.9)
    ads = weapon_screen_report(w, "Pistol", True)
    reports.append({"hip": hip, "ads": ads})
    yield from shot("w18_Pistol_ads")
    p.do_stop_aiming()
    if ads.get("sight_rear") and ads.get("sight_front"):
        err = max(abs(ads["sight_rear"][0]), abs(ads["sight_rear"][1]), abs(ads["sight_front"][0]), abs(ads["sight_front"][1]))
        check("18.3.2: Pistol: the sight line is on the center of the screen in ADS (within 3 px)", err <= 3.0, (ads["sight_rear"], ads["sight_front"]))
    measure("weapons18", reports)


def test_hits():
    """Hit reactions (body, head, arm, leg) on a frozen enemy bot, impact sounds, captures in third person"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    enemies = [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]
    for b in live_bots():
        freeze(b)
        if b not in enemies[:1]:
            b.set_actor_location(unreal.Vector(-6500, 3800, 2000), False, True)
    if not enemies:
        check("18.5: an enemy bot to shoot at", False, "none")
        return
    b = enemies[0]
    put_player(500, -1100, 0.0, 0.0)
    put_actor(b, 1300, -1100, 90.0)
    yield from wait(1.0)
    react =b.get_component_by_class(unreal.ShooterHitReactionComponent)
    check("18.5: the bots have the hit reaction component", react is not None, react)
    results = []
    unreal.StrikeForceAudioTestLibrary.start_sound_log(world())
    p.do_start_aiming()
    yield from wait(0.8)
    for zone, bone_name in (("body", "spine_03"), ("head", "head"), ("arm", "upperarm_l"), ("leg", "calf_r")):
        b.set_editor_property("current_hp", 100.0)
        n0 = react.get_hit_count() if react else 0
        peak = 0.0
        sounds = []
        # up to 3 single shots: the spread of the weapon can miss a head at 8 m (a miss is not a reaction failure)
        for attempt in range(3):
            aim_at(bone(b, bone_name))
            yield from frames(2)
            list(unreal.StrikeForceAudioTestLibrary.read_sound_log(world()))
            p.do_start_firing()
            yield from frames(1)
            p.do_stop_firing()
            t0 = time.time()
            while time.time() - t0 < 0.6:
                sounds += list(unreal.StrikeForceAudioTestLibrary.read_sound_log(world()))
                if react:
                    peak = max(peak, react.get_current_weight())
                yield
            if react and react.get_hit_count() > n0:
                break
            sounds = []
        hits = (react.get_hit_count() - n0) if react else 0
        results.append({"zone": zone, "hits": hits, "peak_weight": round(peak, 2), "sounds": [s for s in sounds if "Impact" in s][:4]})
        yield from wait(0.4)
    p.do_stop_aiming()
    measure("hit_reactions", results)
    for r in results:
        check("18.5: hit %s: a short body reaction plays (weight > 0.2)" % r["zone"], r["hits"] >= 1 and r["peak_weight"] > 0.2, r)
    body = [r for r in results if r["zone"] == "body"]
    head = [r for r in results if r["zone"] == "head"]
    check("18.5: body impact sound on a body hit", body and any("Impact_Body" in s for s in body[0]["sounds"]), body)
    check("18.5: headshot: body impact plus the metallic crack layer", head and any("Impact_Body" in s for s in head[0]["sounds"]) and any("Impact_Metal" in s for s in head[0]["sounds"]), head)
    # captures: the reaction seen from the side, slowed down
    l = b.get_actor_location()
    for zone, bone_name in (("body", "spine_03"), ("head", "head")):
        b.set_editor_property("current_hp", 100.0)
        view_from(unreal.Vector(l.x + 60, l.y - 330, l.z + 40), unreal.Vector(l.x, l.y, l.z + 30))
        yield from frames(3)
        console("slomo 0.15")
        aim_at(bone(b, bone_name))
        yield from frames(2)
        p.do_start_firing()
        yield from frames(1)
        p.do_stop_firing()
        t0 = time.time()
        while time.time() - t0 < 1.5 and (react is None or react.get_current_weight() < 0.3):
            yield
        yield from wait(0.25)
        yield from shot("hit_reaction_%s" % zone, hide_ui=True)
        console("slomo 1")
        view_player()
        yield from wait(0.6)
    # HUD: the damage direction indicator, the bot shooting the player from his right side
    b.set_editor_property("current_hp", 100.0)
    put_player(1900, -1250, 90.0, 0.0)
    # the bot turned toward the player (its weapon must point at him)
    put_actor(b, 1300, -1100, math.degrees(math.atan2(-1250 + 1100, 1900 - 1300)))
    yield from wait(0.6)
    p.test_set_invulnerable(False)
    b.test_fire_at_bone(p, "spine_03")
    yield from wait(0.35)
    hp_after = p.get_current_hp()
    yield from shot("hud_damage_indicator")
    p.test_set_invulnerable(True)
    check("18.7: the player hit by a bot: damage taken, indicator time recorded", hp_after < 100, round(hp_after, 1))


SURFACES = [("Wood", (-250, -2350, 0.0), (150, -2350, 150)), ("Metal", (-2000, -1300, 200.0), (-2800, -1850, 900)), ("Concrete", (0, -2900, 270.0), (0, -3350, 150))]


def test_surfaces():
    if world().get_name() != R3:
        yield from find_world((R3,))
    yield from wait(2.5)
    p = pawn()
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
        b.set_actor_location(unreal.Vector(-6500, 3800, 2000), False, True)
    res = {}
    unreal.StrikeForceAudioTestLibrary.start_sound_log(world())
    for surface, (x, y, yaw), target in SURFACES:
        put_player(x, y, yaw, 0.0)
        yield from wait(0.8)
        gz = ground_z(x, y) or 0.0
        aim_at(unreal.Vector(target[0], target[1], gz + target[2]))
        yield from frames(3)
        list(unreal.StrikeForceAudioTestLibrary.read_sound_log(world()))
        p.do_start_firing()
        yield from frames(1)
        p.do_stop_firing()
        yield from drain_sounds(1.0)
        impacts = [s for s in state["sounds"] if "Impact" in s]
        res[surface] = impacts[:4]
        check("18.5: impact on %s plays the %s sound" % (surface.lower(), surface.lower()), any("Impact_" + surface in s for s in impacts), impacts[:4])
        yield from shot("impact_%s" % surface.lower())
    measure("surface_impacts", res)


def walk_to(target, seconds=7.0, sprint=False):
    p = pawn()
    if sprint:
        p.do_start_sprint()
    t0 = time.time()
    while time.time() - t0 < seconds:
        l = p.get_actor_location()
        d = unreal.Vector(target.x - l.x, target.y - l.y, 0.0)
        if d.length() < 45.0:
            break
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))
        p.add_movement_input(d.normal(), 1.0, False)
        yield
    if sprint:
        p.do_stop_sprint()


def test_map():
    """R3: every staircase walked for real, doors crossed, windows looked through, limits pushed"""
    if world().get_name() != R3:
        yield from find_world((R3,))
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
        b.set_actor_location(unreal.Vector(-6500, 3800, 2000), False, True)
    try:
        raw = json.load(open(CHECKS_JSON))["raw"]
    except Exception as error:
        check("18.1: building checks file of the map builder readable", False, error)
        return
    # the staircases of the builder: bottom and top (the edge of the floor they serve)
    stairs = raw["stairs"]
    walked = []
    for s in stairs:
        bx, by, bz = s["bottom"]
        tx, ty, tz = s["top"]
        p.set_actor_location(unreal.Vector(bx, by, bz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        yield from wait(0.4)
        yield from walk_to(unreal.Vector(tx, ty, tz), 8.0)
        yield from wait(0.4)
        l = p.get_actor_location()
        feet = l.z - p.get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_half_height()
        ok = abs(feet - tz) < 45 and math.hypot(l.x - tx, l.y - ty) < 160
        walked.append({"stair": s["name"], "ok": ok, "feet": round(feet), "top": round(tz), "xy_miss": round(math.hypot(l.x - tx, l.y - ty))})
        check("18.1.2: stair %s walked up to its floor" % s["name"], ok, walked[-1])
        if s["name"] in ("C_Workshop_S_Stair", "A_WatchPost_S_StairBack", "C_Operations_Stair"):
            yield from shot("map_stair_top_%s" % s["name"])
    measure("stairs_walked", walked)
    doors = [o for o in raw["openings"] if o["kind"] == "door"]
    crossed = []
    for o in doors:
        ix, iy, iz = o["inside"]
        ox, oy, oz = o["outside"]
        d = unreal.Vector(ix - ox, iy - oy, 0).normal()
        start = unreal.Vector(ox + (ox - ix) * 1.5, oy + (oy - iy) * 1.5, 0)
        gzs = ground_z(start.x, start.y, top=iz + 100)
        if gzs is None:
            continue
        p.set_actor_location(unreal.Vector(start.x, start.y, gzs + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        yield from wait(0.3)
        goal = unreal.Vector(ix + d.x * 150, iy + d.y * 150, iz)
        yield from walk_to(goal, 5.0)
        l = p.get_actor_location()
        ok = math.hypot(l.x - goal.x, l.y - goal.y) < 120
        crossed.append({"door": o["name"], "ok": ok, "miss": round(math.hypot(l.x - goal.x, l.y - goal.y))})
        check("18.1.2: door %s crossed on foot" % o["name"], ok, crossed[-1])
    measure("doors_crossed", crossed)
    # windows of the upper floors: look out (capture) and a clear line through
    wins = [o for o in raw["openings"] if o["kind"] == "window"]
    looked = 0
    for o in wins:
        ix, iy, iz = o["inside"]
        ox, oy, oz = o["outside"]
        d = unreal.Vector(ox - ix, oy - iy, 0).normal()
        start = unreal.Vector(ix - d.x * 40, iy - d.y * 40, iz)
        floor_z = ground_z(start.x, start.y, top=iz + 50)
        p.set_actor_location(unreal.Vector(start.x, start.y, (floor_z or iz - 155) + 100), False, True)
        pc().set_control_rotation(unreal.Rotator(pitch=-4.0, yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))
        yield from wait(0.6)
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        far = unreal.Vector(eye.x + d.x * 1500, eye.y + d.y * 1500, eye.z - 60)
        hit = unreal.SystemLibrary.line_trace_single(world(), eye, far, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [p], unreal.DrawDebugTrace.NONE, True)
        dist = (hit.to_tuple()[4] - eye).length() if hit else 1500
        check("18.1.2: window %s: the player at the window sees out (first obstacle > 2 m)" % o["name"], dist > 200, round(dist))
        if iz > 400 and looked < 3:
            yield from shot("map_window_%s" % o["name"])
            looked += 1
    # limits: push and jump against the walls, the player stays in
    limits = [("west", (-6700, 300), (-1.0, 0.0)), ("south", (-3000, -4050), (0.0, -1.0)), ("north_plateau", (-5800, 4100), (0.0, 1.0)), ("east_alley", (3600, 0), (1.0, 0.0))]
    bounds = (-7000, 3960, -4400, 4400)
    for name, (x, y), (dx, dy) in limits:
        put_player(x, y, math.degrees(math.atan2(dy, dx)), 0.0)
        yield from wait(0.5)
        t0 = time.time()
        maxz = -1e9
        while time.time() - t0 < 4.0:
            p.add_movement_input(unreal.Vector(dx, dy, 0), 1.0, False)
            if int((time.time() - t0) * 2) % 2 == 0:
                p.jump()
            maxz = max(maxz, p.get_actor_location().z)
            yield
        l = p.get_actor_location()
        inside = bounds[0] < l.x < bounds[1] and bounds[2] < l.y < bounds[3]
        check("18.1.5: limit %s: the player can't leave the map (pushed and jumped 4 s)" % name, inside, (round(l.x), round(l.y), round(maxz)))
        yield from shot("map_limit_%s" % name)


def test_los18():
    """R3: lines of sight into the spawn courts from every reachable position (ground, upper floors, decks)"""
    if world().get_name() != R3:
        yield from find_world((R3,))
    yield from wait(2.0)
    for b in live_bots():
        b.set_actor_hidden_in_game(True)
        freeze(b)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    pawn().set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    ignore = [pawn()] + bots()

    def gz(x, y, top=3000):
        hit = unreal.SystemLibrary.line_trace_single(world(), unreal.Vector(x, y, top), unreal.Vector(x, y, -3000),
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
                z = gz(x, y * sy, 400)
                if z is not None:
                    for h in (60, 110, 170):
                        pts.append(unreal.Vector(x, y * sy, z + h))
        spawn[team] = pts
        yield
    pairs, seen = 0, 0
    for a in spawn[0][::3]:
        for b in spawn[1][::3]:
            pairs += 1
            seen += 1 if visible(a, b) else 0
        yield
    check("18.1.4: no line of sight between the two spawn courts (%d pairs)" % pairs, seen == 0, seen)
    positions = []
    for x in range(-6950, 3951, 250):
        for y in range(-4350, 4351, 250):
            for probe_z in (None, 450, 1000):
                base = (gz(x, y) or 0) + 120 if probe_z is None else (gz(x, y, probe_z) or -1e9) + 60
                if base < -1e8:
                    continue
                loc = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(x, y, base), None, None, unreal.Vector(10, 10, 150))
                if loc:
                    positions.append(loc)
        yield
    # the upper floors and decks of the builder (and a grid around them): the power positions are always in the sample
    elevated_keys = set()
    try:
        raw_floors = json.load(open(CHECKS_JSON))["raw"]["floors"]
    except Exception:
        raw_floors = []
    for fl in raw_floors:
        fx, fy, fz = fl["point"]
        if fz - (gz(fx, fy, fz - 60) or fz) < -1000:
            continue
        for dx in range(-450, 451, 150):
            for dy in range(-300, 301, 150):
                loc = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(fx + dx, fy + dy, fz + 40), None, None, unreal.Vector(10, 10, 60))
                if loc and abs(loc.z - fz) < 40 and fz > 150 + (gz(fx + dx, fy + dy, fz - 60) or 0) - 400:
                    positions.append(loc)
                    if "Floor0" not in fl["name"] and "Room" not in fl["name"]:
                        elevated_keys.add((round(loc.x / 50), round(loc.y / 50), round(loc.z / 50)))
        yield
    uniq = {}
    for l in positions:
        uniq[(round(l.x / 50), round(l.y / 50), round(l.z / 50))] = l
    positions = list(uniq.values())
    start = unreal.Vector(-300, -3950, (gz(-300, -3950, 400) or 0) + 100)
    reachable = []
    for i, l in enumerate(positions):
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world(), start, l)
        if path and path.is_valid() and not path.is_partial():
            reachable.append(l)
        if i % 80 == 0:
            yield
    upper = [l for l in reachable if (round(l.x / 50), round(l.y / 50), round(l.z / 50)) in elevated_keys]
    measure("los18_positions", {"navmesh": len(positions), "reachable": len(reachable), "elevated": len(upper)})
    report = {}
    for team, sy in ((0, 1), (1, -1)):
        targets = spawn[team][::2]
        bad, count = [], 0
        for i, l in enumerate(reachable):
            own_side = (l.y * sy) < -1500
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
        check("18.1.4: spawn of team %d: no reachable position of the middle or the enemy half sees into it (%d positions, %d elevated)" % (team, len(reachable), len(upper)), len(bad) == 0, report[team])
    measure("los18_spawn_exposure", report)
    # how much of the map the power positions see (the SR96 must not control everything)
    power = {"watch_post_S": (-5850, -2400, 900), "ops_upper_floor": (850, 300, 335), "workshop_S_upper": (750, -1750, 335), "quarry_crane": (-5200, 0, 700)}
    sample = reachable[::4]
    cover = {}
    for name, (x, y, zt) in power.items():
        z = gz(x, y, zt + 80)
        if z is None:
            continue
        e = unreal.Vector(x, y, z + 160)
        vis = sum(1 for l in sample if visible(e, unreal.Vector(l.x, l.y, l.z + 120)))
        cover[name] = round(vis / max(len(sample), 1), 3)
        yield
    measure("los18_power_positions", cover)
    check("18.1.4: no power position sees more than 35 %% of the reachable map", all(v <= 0.35 for v in cover.values()), cover)


def test_perf():
    """Frame rate during a 9 bot match at the high and ultra presets (scalability 2 / 3), 1080p"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(4.0)
    p = pawn()
    p.test_set_invulnerable(True)
    level = world().get_name()
    res = {}
    for preset, level_id in (("ELEVE", 2), ("ULTRA", 3)):
        console("scalability %d" % level_id)
        yield from wait(3.0)
        console("csvprofile start")
        frames_ = 0
        worst = 0.0
        t0 = time.time()
        last = t0
        while time.time() - t0 < float(os.environ.get("SF_PERF_SECONDS", "25")):
            now = time.time()
            worst = max(worst, now - last)
            last = now
            frames_ += 1
            yield
        console("csvprofile stop")
        el = time.time() - t0
        res[preset] = {"fps": round(frames_ / el, 1), "worst_frame_ms": round(worst * 1000, 1), "bots_alive": len(live_bots())}
        check("18.8: %s %s: 60 fps or more with 9 bots" % (level, preset), frames_ / el >= 60, res[preset])
        yield from shot("perf_%s_%s" % (level, preset))
    measure("perf_" + level, res)


def test_aimatch18():
    """The Lot 17 match statistics plus the Lot 18 behaviors (push, search, strafe, cover under fire, trade, lanes)"""
    yield from test_aimatch()
    ctrl = controllers()
    lanes = {}
    for c in ctrl:
        lanes[c.get_lane_index()] = lanes.get(c.get_lane_index(), 0) + 1
    st = {"pushes": sum(c.get_pushes() for c in ctrl), "searches": sum(c.get_searches() for c in ctrl), "strafes": sum(c.get_strafes() for c in ctrl),
          "suppressed_covers": sum(c.get_suppressed_covers() for c in ctrl), "trades": sum(c.get_trades() for c in ctrl),
          "cover_point_picks": sum(c.get_cover_point_picks() for c in ctrl), "lanes": {str(k): v for k, v in lanes.items()}}
    measure("aimatch18", st)
    diff = str(gi().get_match_settings().difficulty)
    check("18.2: %s: the bots spread over the three lanes" % diff, len([k for k in lanes if k >= 0]) >= 3 or len(ctrl) < 3, lanes)


PARTS = [("dmg", test_dmg), ("diag", test_diag), ("menu", test_menu), ("persist", test_persist), ("skins", test_skins), ("weapons", test_weapons),
         ("weapons18", test_weapons18), ("hits", test_hits), ("surfaces", test_surfaces), ("map", test_map), ("los18", test_los18),
         ("spawn", test_spawn), ("duel", test_duel), ("aimatch", test_aimatch18), ("loco", test_loco), ("perf", test_perf)]


def runner():
    try:
        found = yield from find_world(("MainMenu",) + LEVELS)
        if not found:
            # wrong map URL: leave at once instead of waiting for the caller's timeout
            log["errors"].append("no level found")
            save()
            unreal.SystemLibrary.execute_console_command(None, "quit")
            return
        for name, part in PARTS:
            if ONLY and name not in ONLY:
                continue
            if name in ("menu", "persist") and world().get_name() != "MainMenu":
                continue
            note("part " + name)
            # match parts: the player's pawn can take a few seconds to appear (class mode, loading)
            if world().get_name() != "MainMenu":
                t_wait = time.time()
                while time.time() - t_wait < 20.0 and (pc() is None or pc().get_controlled_pawn() is None):
                    yield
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
