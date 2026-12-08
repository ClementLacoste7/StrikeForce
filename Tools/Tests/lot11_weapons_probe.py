"""
Lot 11: in-game probe of the four weapons (rifle, pistol, SMG, SR96) on the Industrial map, without keyboard or mouse
(the player can keep working): the actions go through the BlueprintCallable functions of the character (DoEquipWeaponSlot,
DoStartFiring, DoStartAiming, DoReload, DoAdjustAimZoom, sprint, slide...), the movement through AddMovementInput.

    UnrealEditor.exe StrikeForce.uproject /Game/Maps/Industrial -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot11_weapons_probe.py"
        "-ini:Engine:[Audio]:UnfocusedVolumeMultiplier=1.0"

Writes Saved/Lot11/probe.json (measures, pass/fail of each check) and screenshots (Saved/Screenshots), then quits.
SF_PROBE_PARTS=<comma separated part names> runs only some parts (see PARTS at the end).
"""
import unreal, json, os, time, math

OUT = unreal.Paths.project_saved_dir() + "Lot11/probe.json"
os.makedirs(os.path.dirname(OUT), exist_ok=True)
log = {"checks": [], "steps": [], "measures": {}, "sounds": {}, "errors": []}
ONLY = [p for p in os.environ.get("SF_PROBE_PARTS", "").split(",") if p]


def save():
    json.dump(log, open(OUT, "w", encoding="utf-8"), indent=1)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[lot11_probe] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
    unreal.log_warning("[lot11_probe] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    save()


def measure(key, value):
    log["measures"][key] = value
    save()


state = {"world": None, "pawn": None, "pc": None, "sounds": [], "dead": False}


def world():
    return state["world"]


def now():
    return unreal.GameplayStatics.get_time_seconds(world())


def wait(seconds):
    """Waits game seconds (slomo slows them)"""
    end = now() + seconds
    while now() < end:
        yield


def frames(count):
    for _ in range(count):
        yield


def console(command):
    unreal.SystemLibrary.execute_console_command(world(), command, state["pc"])


def shot(name):
    """One screenshot with the HUD, at slow motion so the frame is the one asked for"""
    console("shot showui")
    log.setdefault("shots", []).append([name, round(now(), 3)])
    save()
    yield from frames(6)


def pawn():
    # Lot 14: follows a respawn of the test pawn (bots can eliminate it), the probe goes on with the new one
    current = state["pc"].get_controlled_pawn() if state.get("pc") else None
    if current and isinstance(current, unreal.ShooterCharacter):
        state["pawn"] = current
    return state["pawn"]


def camera():
    return pawn().get_component_by_class(unreal.CameraComponent)


def weapon():
    return pawn().get_current_weapon()


def weapon_name():
    w = weapon()
    return str(w.get_weapon_name()) if w else "None"


def arms_mesh():
    for component in pawn().get_components_by_class(unreal.SkeletalMeshComponent):
        if component.get_name() == "First Person Mesh":
            return component
    return None


def arms_layer():
    mesh = arms_mesh()
    return mesh.get_post_process_instance() if mesh else None


def equip(slot, settle=1.5):
    pawn().do_equip_weapon_slot(slot)
    yield from wait(settle)


def sounds_since(start_index):
    """Sounds started since an index of the log the tick fills every frame"""
    return state["sounds"][start_index:], len(state["sounds"])


def sound_mark():
    return len(state["sounds"])


def sound_count(lines, needle):
    return sum(1 for l in lines if needle in l)


# =====================================================================================================================

def setup():
    # the game world, its player and pawn
    t0 = time.time()
    while time.time() - t0 < 60:
        for pc in unreal.ObjectIterator(unreal.PlayerController):
            w = pc.get_world()
            if w and pc.get_controlled_pawn() and "Default__" not in pc.get_name():
                state.update(world=w, pc=pc, pawn=pc.get_controlled_pawn())
                break
        if state["pawn"]:
            break
        yield
    if not state["pawn"]:
        raise RuntimeError("no player pawn")
    yield from wait(3.0)
    note("pawn %s on %s" % (pawn().get_name(), world().get_name()))
    # the bots shoot at the player during the probe: the test pawn takes no damage (ApplyDamage checks it). Nothing is
    # changed in the game itself
    try:
        pawn().set_editor_property("can_be_damaged", False)
        log["measures"]["test_pawn_can_be_damaged"] = pawn().get_editor_property("can_be_damaged")
    except Exception as error:
        log["errors"].append("can_be_damaged: " + str(error)[:200])
        console("EnableCheats")
        console("God")
    unreal.StrikeForceAudioTestLibrary.start_sound_log(world())
    # straight clear lane of the Industrial map (Lot 10 notes): x -2450..2400 at y 1050, facing +X
    pawn().set_actor_location(unreal.Vector(-2000.0, 1050.0, 120.0), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    yield from wait(1.0)
    owned = []
    for i in range(6):
        pawn().do_equip_weapon_slot(i)
        yield from wait(1.6)
        owned.append(weapon_name())
    measure("weapons_by_slot", owned)
    check("inventory: 4 weapons on slots 1-4", len(set(owned[:4])) == 4, owned)
    pawn().do_equip_weapon_slot(0)
    yield from wait(1.5)


def mappings():
    """Keys of the weapon actions in the live mapping contexts"""
    subsystem = None
    for s in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem):
        if "Default__" not in s.get_name():
            subsystem = s
    keys = {}
    for action in ["IA_EquipPrimary_Default", "IA_EquipSecondary_Default", "IA_EquipThird_Default", "IA_EquipFourth_Default", "IA_ZoomIn_Default",
                   "IA_ZoomOut_Default", "IA_Reload_Default", "IA_NextWeapon_Default"]:
        obj = unreal.find_object(None, pawn().get_path_name() + "." + action)
        if obj and subsystem:
            keys[action] = [k.export_text() for k in subsystem.query_keys_mapped_to_action(obj)]
        else:
            keys[action] = "not found"
    measure("key_mappings", keys)
    third = keys.get("IA_EquipThird_Default", [])
    fourth = keys.get("IA_EquipFourth_Default", [])
    check("keys: slot 3 on 3 and \" (AZERTY)", isinstance(third, list) and any("Three" in k for k in third) and any("Quote" in k for k in third), third)
    check("keys: slot 4 on 4 and ' (AZERTY)", isinstance(fourth, list) and any("Four" in k for k in fourth) and any("Apostrophe" in k for k in fourth), fourth)
    check("keys: reload still on the player's key", isinstance(keys.get("IA_Reload_Default"), list) and len(keys["IA_Reload_Default"]) >= 1, keys.get("IA_Reload_Default"))
    yield


def fire_for(seconds):
    pawn().do_start_firing()
    yield from wait(seconds)
    pawn().do_stop_firing()


def regression_rifle_pistol():
    yield from equip(0, 1.0)
    w = weapon()
    a0 = w.get_bullet_count()
    yield from fire_for(1.0)
    a1 = w.get_bullet_count()
    measure("rifle_shots_in_1s", a0 - a1)
    check("rifle: full auto about 10 shots per second", 8 <= a0 - a1 <= 12, a0 - a1)
    layer = arms_layer()
    check("rifle: arms not on the view animations", layer is not None and not layer.is_using_view_animations(), "")
    pawn().do_reload()
    yield from wait(0.2)
    check("rifle: reload started", w.is_reloading(), "")
    yield from wait(2.2)
    check("rifle: reload complete", w.get_bullet_count() == w.get_magazine_size(), w.get_bullet_count())
    yield from shot("rifle_idle")
    pawn().do_start_aiming()
    yield from wait(0.5)
    yield from shot("rifle_ads")
    pawn().do_stop_aiming()
    yield from wait(0.4)
    # pistol: semi auto
    yield from equip(1, 1.0)
    w = weapon()
    a0 = w.get_bullet_count()
    for _ in range(3):
        pawn().do_start_firing()
        yield from wait(0.05)
        pawn().do_stop_firing()
        yield from wait(0.3)
    check("pistol: 3 single shots", a0 - w.get_bullet_count() == 3, a0 - w.get_bullet_count())
    yield from shot("pistol_idle")
    mesh = w.get_first_person_mesh()
    pawn().do_reload()
    yield from wait(0.8)
    mid_mode = str(mesh.get_animation_mode())
    yield from shot("pistol_reload_mid")
    yield from wait(1.6)
    end_mode = str(mesh.get_animation_mode())
    check("pistol: reload with its weapon animation (single node during, back after), magazine full", "SINGLE_NODE" in mid_mode and "BLUEPRINT" in end_mode and w.get_bullet_count() == w.get_magazine_size(), [mid_mode, end_mode, w.get_bullet_count()])


def full_magazine():
    w = weapon()
    while w.needs_cycle():
        yield
    if w.get_bullet_count() < w.get_magazine_size():
        state["reloads"] = state.get("reloads", 0) + 1
        pawn().do_reload()
        while w.is_reloading():
            yield
    yield from wait(0.2)


def smg():
    start = sound_mark()
    state["reloads"] = 0
    pawn().set_actor_location(unreal.Vector(-2000.0, 1050.0, 120.0), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    pawn().do_equip_weapon_slot(2)
    yield from frames(2)
    w = weapon()
    check("smg: equipping after the switch", w.is_equipping(), weapon_name())
    yield from wait(0.15)
    console("slomo 0.25")
    yield from shot("smg_raise_mid")
    console("slomo 1")
    yield from wait(0.6)
    yield from full_magazine()
    layer = arms_layer()
    check("smg: arms on the view animations", layer is not None and layer.is_using_view_animations(), "")
    measure("smg_shoulder_gap_cm", round(layer.get_view_shoulder_gap(), 2) if layer else None)
    try:
        measure("smg_first_person_fov", camera().get_editor_property("first_person_field_of_view"))
    except Exception as error:
        measure("smg_first_person_fov", "not readable: " + str(error)[:80])
    yield from shot("smg_hip_idle")
    # hip fire, full auto
    a0 = w.get_bullet_count()
    t0 = now()
    pawn().do_start_firing()
    yield from wait(0.25)
    console("slomo 0.25")
    yield from shot("smg_hip_fire")
    console("slomo 1")
    yield from wait(0.75)
    pawn().do_stop_firing()
    shots = a0 - w.get_bullet_count()
    measure("smg_shots_in_1s", shots)
    check("smg: full auto, about 15 shots per second (0.065 s)", 13 <= shots <= 17, shots)
    yield from wait(0.5)
    # aim down sights: the sights on the view axis
    pawn().do_start_aiming()
    yield from wait(0.6)
    yield from shot("smg_ads")
    cam = camera()
    mesh = w.get_first_person_mesh()
    forward = cam.get_forward_vector()
    origin = cam.get_world_location()
    offsets = {}
    for bone in ["sight_b_joint", "sight_f_joint"]:
        p = mesh.get_socket_location(bone) - origin
        along = p.dot(forward)
        offsets[bone] = round((p - forward * along).length(), 2)
    measure("smg_ads_sight_offsets_from_axis_cm", offsets)
    # aimed fire
    a0 = w.get_bullet_count()
    pawn().do_start_firing()
    yield from wait(0.2)
    console("slomo 0.25")
    yield from shot("smg_ads_fire")
    console("slomo 1")
    yield from wait(0.3)
    pawn().do_stop_firing()
    check("smg: aimed fire", a0 - w.get_bullet_count() >= 5, a0 - w.get_bullet_count())
    pawn().do_stop_aiming()
    yield from wait(0.5)
    # reload, at its pace (3.72 s)
    b0, r0 = w.get_bullet_count(), w.get_reserve_ammo()
    pawn().do_reload()
    yield from wait(1.2)
    console("slomo 0.25")
    yield from shot("smg_reload_1_2s")
    console("slomo 1")
    yield from wait(1.0)
    console("slomo 0.25")
    yield from shot("smg_reload_2_2s")
    console("slomo 1")
    yield from wait(1.8)
    check("smg: reload complete, ammo moved from the reserve", w.get_bullet_count() == 40 and w.get_reserve_ammo() == r0 - (40 - b0), [b0, r0, w.get_bullet_count(), w.get_reserve_ammo()])
    # sprint
    pawn().do_start_sprint()
    for _ in range(int(1.2 * 60)):
        pawn().add_movement_input(unreal.Vector(1, 0, 0), 1.0, False)
        yield
    console("slomo 0.25")
    yield from shot("smg_sprint")
    console("slomo 1")
    measure("smg_sprint_alpha", round(pawn().get_sprint_alpha(), 2))
    pawn().do_stop_sprint()
    yield from wait(0.8)
    # reload interrupted by a sprint: no ammo lost. From the start of the clear lane
    pawn().set_actor_location(unreal.Vector(-2300.0, 1050.0, 120.0), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    yield from wait(0.5)
    yield from fire_for(0.3)
    b0, r0 = w.get_bullet_count(), w.get_reserve_ammo()
    pawn().do_reload()
    yield from wait(0.8)
    pawn().do_start_sprint()
    sprinted = False
    for _ in range(60):
        pawn().add_movement_input(unreal.Vector(1, 0, 0), 1.0, False)
        sprinted = sprinted or pawn().is_sprinting()
        yield
    pawn().do_stop_sprint()
    measure("smg_reload_interrupt_sprinted", sprinted)
    check("smg: reload interrupted by the sprint, no ammo lost", not w.is_reloading() and w.get_bullet_count() == b0 and w.get_reserve_ammo() == r0, [b0, w.get_bullet_count(), r0, w.get_reserve_ammo()])
    yield from wait(0.6)
    lines, _ = sounds_since(start)
    log["sounds"]["smg"] = lines[:200]
    check("smg sounds: own shot cue played, pack fire waves never played on their own", sound_count(lines, "SCUE_SMG_Fire_FP") > 0 and sound_count(lines, "SC_GermanSMG") == 0, sound_count(lines, "SCUE_SMG_Fire_FP"))
    reloads = sound_count(lines, "SCUE_SMG_Reload")
    started = 2 + state.get("reloads", 0)
    check("smg sounds: one reload sound per reload started", reloads == started, [reloads, started])


def sr96():
    start = sound_mark()
    smg_shots = weapon().get_shot_count()
    t_switch = now()
    pawn().do_equip_weapon_slot(3)
    yield from frames(2)
    previous = weapon()
    check("switch from the SMG: it is put away first", previous.is_holstering(), weapon_name())
    pawn().do_start_firing()
    yield from frames(3)
    pawn().do_stop_firing()
    check("no shot while putting the weapon away", previous.get_shot_count() == smg_shots, [smg_shots, previous.get_shot_count()])
    yield from wait(0.2)
    console("slomo 0.25")
    yield from shot("smg_lower_mid")
    console("slomo 1")
    while weapon_name() != "SR-S96" and now() - t_switch < 3:
        yield
    measure("smg_to_sr96_switch_s", round(now() - t_switch, 2))
    yield from wait(0.3)
    console("slomo 0.25")
    yield from shot("sr96_equip_mid")
    console("slomo 1")
    yield from wait(0.8)
    w = weapon()
    check("sr96: equipped", weapon_name() == "SR-S96" and not w.is_equipping(), weapon_name())
    measure("sr96_shoulder_gap_cm", round(arms_layer().get_view_shoulder_gap(), 2))
    # a cycle left pending by an earlier part plays first (it widens the zoom meanwhile), then a full magazine
    yield from full_magazine()
    yield from wait(0.5)
    yield from shot("sr96_hip_idle")
    # scope
    pawn().do_start_aiming()
    yield from wait(0.12)
    console("slomo 0.25")
    yield from shot("sr96_aim_in_mid")
    console("slomo 1")
    yield from wait(0.6)
    check("sr96: scope view once aimed", pawn().is_scope_view_active(), "")
    fovs = [round(camera().field_of_view, 2)]
    yield from shot("sr96_scope_x4")
    for direction in (1, 1, 1, -1):
        pawn().do_adjust_aim_zoom(direction)
        yield from wait(0.5)
        fovs.append(round(camera().field_of_view, 2))
    measure("sr96_zoom_fovs", fovs)
    check("sr96: zoom levels x4 x7 x10, stops at x10, back to x7", abs(fovs[0] - 28.07) < 0.3 and abs(fovs[1] - 16.26) < 0.3 and abs(fovs[2] - 11.42) < 0.3 and abs(fovs[3] - 11.42) < 0.3 and abs(fovs[4] - 16.26) < 0.3, fovs)
    yield from shot("sr96_scope_x7")
    # shot, then the bolt: no second shot before the cycle is done
    a0, s0 = w.get_bullet_count(), w.get_shot_count()
    t_shot = now()
    pawn().do_start_firing()
    yield from frames(2)
    pawn().do_stop_firing()
    check("sr96: one shot", w.get_shot_count() == s0 + 1 and w.get_bullet_count() == a0 - 1, [s0, w.get_shot_count()])
    timeline = []
    blocked = True
    clicked = False
    while now() - t_shot < 2.2:
        timeline.append([round(now() - t_shot, 2), w.needs_cycle(), w.is_cycling(), round(w.get_cycle_progress(), 2), pawn().is_scope_view_active(),
                         round(camera().field_of_view, 1)])
        if 0.5 < now() - t_shot < 0.6 and not clicked:
            clicked = True
            pawn().do_start_firing()
            yield
            pawn().do_stop_firing()
            blocked = w.get_shot_count() == s0 + 1
        if 0.9 < now() - t_shot < 0.95 and "sr96_bolt" not in str(log.get("shots", [])):
            console("slomo 0.25")
            yield from shot("sr96_bolt")
            console("slomo 1")
        yield
    log["measures"]["sr96_cycle_timeline"] = timeline[::3]
    check("sr96: trigger during the bolt cycle fires nothing", blocked, "")
    starts = [t[0] for t in timeline if t[2]]
    ends = [t[0] for t in timeline if t[1]]
    measure("sr96_cycle_start_end_s", [starts[0] if starts else None, ends[-1] if ends else None])
    check("sr96: cycle from 0.3 s to 1.77 s after the shot", starts and abs(starts[0] - 0.3) < 0.08 and abs(ends[-1] - 1.767) < 0.1, [starts[:1], ends[-1:]])
    check("sr96: scope view hidden during the cycle, back after it", any(not t[4] for t in timeline if t[2]) and pawn().is_scope_view_active(), "")
    # fire the magazine: the last shot's cycle is followed by the reload
    while w.get_bullet_count() > 0:
        while not w.get_shot_count() or w.needs_cycle():
            yield
        pawn().do_start_firing()
        yield from frames(2)
        pawn().do_stop_firing()
        yield from wait(0.1)
    t_last = now()
    while not w.is_reloading() and now() - t_last < 3:
        yield
    measure("sr96_reload_after_last_shot_s", round(now() - t_last, 2))
    check("sr96: automatic reload after the last cycle", w.is_reloading(), "")
    yield from wait(0.7)
    console("slomo 0.25")
    yield from shot("sr96_reload")
    console("slomo 1")
    yield from wait(1.5)
    check("sr96: reload complete", w.get_bullet_count() == 5, w.get_bullet_count())
    pawn().do_stop_aiming()
    yield from wait(0.5)
    # switch away during the cycle, come back: the cycle starts again before any shot
    pawn().do_start_firing()
    yield from frames(2)
    pawn().do_stop_firing()
    yield from wait(0.6)
    in_cycle = w.is_cycling()
    pawn().do_equip_weapon_slot(2)
    yield from wait(1.5)
    pawn().do_equip_weapon_slot(3)
    yield from wait(0.7)
    check("sr96: cycle interrupted by a switch, kept pending", in_cycle and w.needs_cycle(), [in_cycle, w.needs_cycle()])
    yield from wait(0.5)
    t1 = now()
    while w.needs_cycle() and now() - t1 < 2.5:
        yield
    check("sr96: the pending cycle plays once the weapon is up", not w.needs_cycle(), round(now() - t1, 2))
    lines, _ = sounds_since(start)
    log["sounds"]["sr96"] = lines[:200]
    opens, closes = sound_count(lines, "SCUE_SR96_BoltOpen"), sound_count(lines, "SCUE_SR96_BoltClose")
    measure("sr96_sound_counts", {"fire_fp": sound_count(lines, "SCUE_SR96_Fire_FP"), "bolt_open": opens, "bolt_close": closes,
                                  "mag_out": sound_count(lines, "SCUE_SR96_MagOut"), "mag_in": sound_count(lines, "SCUE_SR96_MagIn"),
                                  "aim_in": sound_count(lines, "SCUE_SR96_AimIn"), "pack_cues": sound_count(lines, "Cue_SR")})
    check("sr96 sounds: no pack cue played by an animation notify", sound_count(lines, "Cue_SR") == 0, sound_count(lines, "Cue_SR"))


def movement():
    """Regressions with the new weapons: jump, slide"""
    yield from equip(2, 1.2)
    z0 = pawn().get_actor_location().z
    pawn().jump()
    top = z0
    for _ in range(80):
        top = max(top, pawn().get_actor_location().z)
        yield
    measure("jump_height_smg_cm", round(top - z0, 1))
    check("jump with the SMG (about 50 cm)", 40 < top - z0 < 70, round(top - z0, 1))
    yield from wait(0.5)
    pawn().set_actor_location(unreal.Vector(-2300.0, 1050.0, 120.0), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    yield from wait(0.5)
    pawn().do_start_sprint()
    slid = False
    for i in range(150):
        pawn().add_movement_input(unreal.Vector(1, 0, 0), 1.0, False)
        if i == 70:
            pawn().do_slide()
        if pawn().is_sliding():
            slid = True
            if "smg_slide" not in str(log.get("shots", [])):
                console("slomo 0.25")
                yield from shot("smg_slide")
                console("slomo 1")
        yield
    pawn().do_stop_sprint()
    check("slide with the SMG", slid, "")
    yield from wait(1.0)


def bot_hp(npc):
    try:
        return npc.get_editor_property("current_hp")
    except Exception:
        return None


def bots():
    npcs = unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC)
    info = []
    for n in npcs:
        w = None
        for actor in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterWeapon):
            if actor.get_owner() == n:
                w = actor
        info.append({"name": n.get_name(), "hp": bot_hp(n), "weapon": str(w.get_weapon_name()) if w else None, "shots": w.get_shot_count() if w else None})
    measure("bots", info)
    check("bots present and armed", len(info) > 0 and all(b["weapon"] for b in info), [(b["weapon"], b["shots"]) for b in info])
    fired = 0
    t0 = now()
    while fired == 0 and now() - t0 < 20.0:
        yield from wait(0.5)
        fired = 0
        for n in npcs:
            for actor in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterWeapon):
                if actor.get_owner() == n:
                    fired += actor.get_shot_count()
    check("bots fire at the player (within 20 s)", fired > 0, [fired, round(now() - t0, 1)])

    # real damage: the SR96 aimed at a bot in sight, then the SMG
    def target_in_sight():
        eye = camera().get_world_location()
        for n in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC):
            hp = bot_hp(n)
            if not hp or hp <= 0:
                continue
            chest = n.get_actor_location() + unreal.Vector(0, 0, 30)
            hit = unreal.SystemLibrary.line_trace_single(world(), eye, chest, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn()], unreal.DrawDebugTrace.NONE, True)
            actor = next((x for x in hit.to_tuple() if isinstance(x, unreal.Actor)), None) if hit else None
            if actor == n or hit is None:
                return n
        return None

    def look_at(n):
        eye = camera().get_world_location()
        direction = (n.get_actor_location() + unreal.Vector(0, 0, 30) - eye).normal()
        state["pc"].set_control_rotation(unreal.Rotator(pitch=math.degrees(math.asin(direction.z)), yaw=math.degrees(math.atan2(direction.y, direction.x)), roll=0.0))

    for slot, label in ((3, "sr96"), (2, "smg")):
        yield from equip(slot, 1.6)
        n = None
        t0 = now()
        while n is None and now() - t0 < 10:
            n = target_in_sight()
            yield
        if n is None:
            check("%s damage on a bot" % label, False, "no bot in sight: not verified")
            continue
        hp0 = bot_hp(n)
        pawn().do_start_aiming()
        attempts = 0
        hp1 = hp0
        while attempts < 4 and hp1 == hp0:
            attempts += 1
            # bolt action: wait for the cycle before the next try
            while weapon().needs_cycle():
                yield
            look_at(n)
            yield from wait(0.5)
            look_at(n)
            pawn().do_start_firing()
            track = []
            t_fire = now()
            while now() - t_fire < (0.05 if label == "sr96" else 0.4):
                yield
            pawn().do_stop_firing()
            # where the projectiles go (first try only)
            while now() - t_fire < 0.45:
                if attempts == 1:
                    for projectile in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile):
                        l = projectile.get_actor_location()
                        track.append([round(now() - t_fire, 3), projectile.get_name(), round(l.x), round(l.y), round(l.z)])
                yield
            if attempts == 1:
                eye = camera().get_world_location()
                b = n.get_actor_location()
                measure("%s_first_try" % label, {"eye": [round(eye.x), round(eye.y), round(eye.z)], "bot": [round(b.x), round(b.y), round(b.z)],
                                                 "muzzle": str(weapon().get_first_person_mesh().get_socket_location(weapon().get_editor_property("muzzle_socket_name")) if False else ""),
                                                 "projectiles": track[:40], "impacts": [l for l in state["sounds"][-30:] if "Impact" in l]})
            hp1 = bot_hp(n)
        pawn().do_stop_aiming()
        measure("%s_bot_hp_before_after" % label, [hp0, hp1, n.get_name(), "tries", attempts])
        if label == "sr96":
            check("sr96: one hit takes a bot from 100 HP to 0 or less (110 damage)", hp0 == 100.0 and (hp1 is None or hp1 <= 0), [hp0, hp1, attempts])
        else:
            check("smg: a burst kills or wounds a bot (19 per hit; other bots can hit it too)", hp1 is not None and hp1 < hp0, [hp0, hp1])
        yield from wait(1.0)

    # the bots shoot the player: the following parts run without them (AShooterCharacter::TakeDamage doesn't check
    # CanBeDamaged, the test can't make the pawn invulnerable without changing the game)
    for n in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC):
        n.destroy_actor()
    state["remove_bots"] = True
    note("bots removed for the next parts")
    yield from wait(0.5)


def visual():
    """Sequences of frames at slow motion, for the review of the animations; the view up and down (shoulders)"""
    pc = state["pc"]
    distances = {}
    for slot, label in ((0, "rifle"), (2, "smg"), (3, "sr96")):
        yield from equip(slot, 1.6)
        while weapon().needs_cycle():
            yield
        for pitch, name in ((0.0, "level"), (-70.0, "look_down"), (60.0, "look_up")):
            pc.set_control_rotation(unreal.Rotator(pitch=pitch, yaw=0.0, roll=0.0))
            yield from wait(0.4)
            if label != "rifle":
                distances["%s_%s" % (label, name)] = [round(arms_layer().get_view_arm_eye_distance(), 1), round(arms_layer().get_view_shoulder_gap(), 1)]
            if name != "level":
                yield from shot("%s_%s" % (label, name))
        pc.set_control_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
        yield from wait(0.4)
    measure("view_arm_eye_distance_and_waist_seam_cm", distances)
    check("view animations: upper arms at least 22 cm from the eye (head cutout 16.4 cm), level, down, up", all(v[0] >= 22.0 for v in distances.values()), distances)
    # SR96 bolt from the hip
    w = weapon()
    pawn().do_start_firing()
    yield from frames(2)
    pawn().do_stop_firing()
    console("slomo 0.25")
    for target in (0.1, 0.3, 0.5, 0.7, 0.9):
        while w.is_cycling() is False or w.get_cycle_progress() < target:
            if not w.needs_cycle():
                break
            yield
        yield from shot("sr96_bolt_hip_%02d" % int(target * 100))
    console("slomo 1")
    while w.needs_cycle():
        yield
    # SR96 reload from the hip
    pawn().do_reload()
    console("slomo 0.25")
    for target in (0.15, 0.35, 0.55, 0.75, 0.95):
        while w.is_reloading() and w.get_reload_progress() < target:
            yield
        yield from shot("sr96_reload_%02d" % int(target * 100))
    console("slomo 1")
    yield from wait(1.0)
    # SR96 scope transition
    pawn().do_start_aiming()
    console("slomo 0.25")
    for _ in range(3):
        yield from wait(0.08)
        yield from shot("sr96_aim_in")
    console("slomo 1")
    yield from wait(0.5)
    pawn().do_stop_aiming()
    yield from wait(0.5)
    # SMG: reload sequence, then put away and brought up
    yield from equip(2, 1.0)
    w = weapon()
    yield from fire_for(0.3)
    pawn().do_reload()
    console("slomo 0.25")
    for target in (0.1, 0.25, 0.4, 0.55, 0.7, 0.85):
        while w.is_reloading() and w.get_reload_progress() < target:
            yield
        yield from shot("smg_reload_%02d" % int(target * 100))
    console("slomo 1")
    yield from wait(1.5)
    pawn().do_equip_weapon_slot(0)
    console("slomo 0.25")
    yield from wait(0.15)
    yield from shot("smg_holster_mid")
    yield from wait(0.5)
    console("slomo 1")
    yield from wait(1.0)
    pawn().do_equip_weapon_slot(2)
    console("slomo 0.25")
    yield from wait(0.1)
    yield from shot("smg_raise_a")
    yield from wait(0.1)
    yield from shot("smg_raise_b")
    console("slomo 1")
    yield from wait(1.0)



def boltdebug():
    """Hand positions relative to the camera along a bolt cycle and a reload of the SR96 (from the hip)"""
    yield from equip(3, 1.6)
    yield from full_magazine()
    w = weapon()
    mesh = arms_mesh()
    rows = []

    def sample(tag):
        cam = camera().get_world_transform()
        row = [tag, round(w.get_cycle_progress(), 2), round(w.get_reload_progress(), 2)]
        for bone in ("hand_l", "hand_r"):
            p = cam.inverse_transform_location(mesh.get_socket_location(bone))
            row.append([round(p.x, 1), round(p.y, 1), round(p.z, 1)])
        rows.append(row)

    for _ in range(10):
        sample("idle")
        yield
    pawn().do_start_firing()
    yield from frames(2)
    pawn().do_stop_firing()
    while w.needs_cycle():
        sample("cycle")
        yield
    measure("bolt_debug", rows[::4])
    rows.clear()
    yield from fire_for(0.05)
    while w.needs_cycle():
        yield
    pawn().do_reload()
    while w.is_reloading():
        sample("reload")
        yield
    measure("reload_debug", rows[::6])



def huddebug():
    yield from equip(3, 1.6)
    yield from full_magazine()
    pawn().do_start_aiming()
    yield from wait(1.0)
    rows = []
    for w in unreal.ObjectIterator(unreal.UserWidget):
        if "Default__" in w.get_name():
            continue
        try:
            rows.append([w.get_class().get_name(), w.is_in_viewport(), str(w.get_visibility()), w.get_render_opacity()])
        except Exception as e:
            rows.append([w.get_name(), "err " + str(e)[:60]])
    measure("widgets_in_scope_view", rows)
    yield from shot("hud_scope")
    pawn().do_stop_aiming()
    yield from wait(0.5)



def perf():
    """Average frame time with each weapon, standing on the lane, bots removed (relative comparison, window unfocused)"""
    results = {}
    pawn().set_actor_location(unreal.Vector(-2000.0, 1050.0, 120.0), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    for slot, label in ((0, "rifle"), (1, "pistol"), (2, "smg"), (3, "sr96")):
        yield from equip(slot, 2.0)
        deltas = []
        t0 = time.time()
        last = t0
        while time.time() - t0 < 4.0:
            yield
            current = time.time()
            deltas.append(current - last)
            last = current
        deltas = deltas[5:]
        average = sum(deltas) / max(len(deltas), 1)
        results[label] = {"fps": round(1.0 / average, 1) if average > 0 else None, "worst_ms": round(max(deltas) * 1000.0, 1) if deltas else None}
    measure("fps_by_weapon", results)
    yield



def settings_ui():
    """Controls tab of the settings: the new fixed keys are listed, and a remap onto them is refused. Nothing is saved"""
    pc = state["pc"]
    pc.open_pause_menu()
    yield from frames(30)
    pause = pc.get_pause_menu_ui()
    pause.find_named_widget("SettingsButton").on_clicked.broadcast()
    yield from frames(30)
    settings = None
    for widget in unreal.ObjectIterator(unreal.ShooterSettingsUI):
        if "Default__" not in widget.get_name():
            settings = widget
    if not settings:
        check("settings: controls tab opened", False, "no settings widget")
        pc.close_pause_menu()
        return
    results = {}
    for tab in range(6):
        settings.show_tab(tab)
        yield from frames(10)
        yield from shot("settings_tab_%d" % tab)
    # remap the reload key onto 3, a fixed key since Lot 11: refused
    settings.start_rebind(unreal.StrikeForceKeyAction.RELOAD)
    yield from frames(5)
    key = unreal.Key()
    key.import_text("Three")
    result = settings.submit_rebind_key(key)
    results["reload_on_3"] = str(result)
    settings.cancel_rebind()
    yield from frames(5)
    key4 = unreal.Key()
    key4.import_text("Apostrophe")
    settings.start_rebind(unreal.StrikeForceKeyAction.RELOAD)
    yield from frames(5)
    results["reload_on_apostrophe"] = str(settings.submit_rebind_key(key4))
    settings.cancel_rebind()
    yield from frames(5)
    measure("settings_rebind_results", results)
    check("settings: remapping a key onto 3 or ' (weapon slots) is refused", all("BOUND" not in v.upper() and "SWAPPED" not in v.upper() for v in results.values()), results)
    settings.discard_and_close()
    yield from frames(10)
    pc.close_pause_menu()
    yield from frames(30)



PARTS = {"mappings": mappings, "bots": bots, "regression": regression_rifle_pistol, "smg": smg, "sr96": sr96, "movement": movement, "visual": visual,
         "perf": perf, "settings": settings_ui, "boltdebug": boltdebug, "huddebug": huddebug}
# diagnosis parts, only run when asked with SF_PROBE_PARTS
DIAGNOSIS = ["boltdebug", "huddebug"]


def runner():
    try:
        yield from setup()
        for name, part in PARTS.items():
            if (ONLY and name not in ONLY) or (not ONLY and name in DIAGNOSIS):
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


def watch():
    """Every frame: the sounds started (the log keeps only what started since the last read), deaths of the test pawn"""
    if not world():
        return
    for line in unreal.StrikeForceAudioTestLibrary.read_sound_log(world()):
        state["sounds"].append("%.3f|%s" % (now(), line))
    if state.get("remove_bots"):
        for n in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC):
            log["measures"]["bots_respawned"] = log["measures"].get("bots_respawned", 0) + 1
            n.destroy_actor()
    p = state["pawn"]
    try:
        dead = p.is_dead()
    except Exception:
        dead = None
    if dead != state["dead"]:
        state["dead"] = dead
        try:
            where = str(p.get_actor_location())
        except Exception:
            where = "?"
        log["errors"].append("test pawn dead=%s at %.2f s, %s, last step %s" % (dead, now(), where, log["steps"][-1] if log["steps"] else ""))
        save()


def tick(delta):
    try:
        watch()
        next(generator)
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(handle)
    except Exception:
        import traceback
        log["errors"].append(traceback.format_exc()[-1500:])
        save()
        unreal.unregister_slate_post_tick_callback(handle)


handle = unreal.register_slate_post_tick_callback(tick)
