"""
Lot 12: in-game visual probe of the Industrial map, run before and after the visual overhaul so that both sets of
captures and measures come from the same viewpoints, in the same conditions. Read only: nothing is saved in the game.

    UnrealEditor.exe StrikeForce.uproject /Game/Maps/Industrial -game -windowed -ResX=1920 -ResY=1080
        -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot12_visual_probe.py"

- The bots are frozen at the start (their AI controller unpossesses them, before they see anything) so that they can be
  posed: they keep their mesh, animation Blueprint and weapon.
- "views": a free camera (an ambient sound actor used as view target: AActor::CalcCamera then uses its location and
  rotation) visits fixed viewpoints, waits for Lumen to settle, measures the frame time and takes a capture without UI.
- "characters": the bots posed at 8, 15 and 25 m in front of the player in three lighting contexts (gameplay view, with the
  weapon and the HUD), then close-ups of a bot and of the player's own third person body from the free camera.
- "perf": tour of eight zones from the player's view with the three bots in sight, frame times and CSV profile (draw calls).

Writes Saved/Lot12/probe_<SF_PROBE_TAG>.json and the captures (Saved/Screenshots, in the order of the "shots" list).
SF_PROBE_PARTS=<comma separated part names> runs only some parts.
"""
import unreal, json, os, time, math

TAG = os.environ.get("SF_PROBE_TAG", "run")
OUT = unreal.Paths.project_saved_dir() + "Lot12/probe_%s.json" % TAG
os.makedirs(os.path.dirname(OUT), exist_ok=True)
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
ONLY = [p for p in os.environ.get("SF_PROBE_PARTS", "").split(",") if p]

# (name, camera location, look at): the 18 viewpoints of the Lot 6 art pass review, plus a few
VIEWS = [
    ("01_warehouse_from_west_door", (-2450, -250, 165), (0, 0, 120)),
    ("02_warehouse_south_aisle", (-2300, -1100, 165), (2000, -900, 120)),
    ("03_warehouse_racks", (-1500, -900, 165), (-1500, -1480, 120)),
    ("04_warehouse_northwest", (-1400, 800, 165), (-2400, 1450, 100)),
    ("05_under_mezzanine", (-250, 850, 165), (150, 1450, 100)),
    ("06_from_mezzanine", (0, 1250, 565), (0, -600, 0)),
    ("07_office_interior", (-450, -2250, 165), (-150, -2600, 90)),
    ("08_left_lane_inner", (-2450, -1750, 165), (0, -1800, 120)),
    ("09_left_lane_outer", (-2450, -2800, 165), (0, -2800, 120)),
    ("10_right_lane_yard", (-2450, 2350, 165), (0, 2450, 120)),
    ("11_catwalk", (-2250, 1645, 565), (0, 1700, 450)),
    ("12_pipe_yard_corner", (2200, 2500, 165), (3100, 3100, 60)),
    ("13_spawn_team0", (-4300, 0, 165), (-3200, 0, 120)),
    ("14_warehouse_east_half", (2450, 250, 165), (0, 0, 120)),
    ("15_overview", (-7200, -6200, 4300), (0, 0, 0)),
    ("16_wall_leaks", (-1000, -900, 170), (-1000, -1480, 170)),
    ("17_perimeter_leak", (-450, -2760, 170), (-450, -3200, 330)),
    ("18_cover_cargo", (-2500, -400, 165), (-2130, -840, 60)),
    ("19_spawn_team1", (4300, 0, 165), (3200, 0, 120)),
    ("20_approach_west", (-2900, -2400, 165), (-2900, 2400, 120)),
    ("21_right_lane_from_east", (2450, 2350, 165), (0, 2450, 120)),
    ("22_left_lane_from_east", (2450, -2800, 165), (0, -2800, 120)),
]

# character readability: player position, facing +X or -X; the bots are posed at these distances on the same line
CONTEXTS = [
    ("warehouse", (-2000, 1050), 1),       # warehouse north aisle, lamps
    ("left_outer", (-2300, -2800), 1),     # left lane, outer corridor, sun and shadow of the wall
    ("pipe_yard", (-2300, 2450), 1),       # right lane, pipe yard, dim
]
BOT_DISTANCES = [800, 1500, 2500]
BOT_SIDE = [-120, 140, -60]

# perf tour: player position, yaw
TOUR = [
    ("spawn_team0", (-4300, 0), 0.0),
    ("warehouse_west", (-2300, 0), 0.0),
    ("warehouse_center", (-600, -300), 0.0),
    ("mezzanine", (0, 1250, 520), -90.0),
    ("left_inner", (-2300, -1800), 0.0),
    ("office", (-450, -2250), -60.0),
    ("pipe_yard", (-2300, 2450), 0.0),
    ("catwalk", (-2250, 1645, 520), 0.0),
]


def save():
    json.dump(log, open(OUT, "w", encoding="utf-8"), indent=1)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[lot12_probe] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
    unreal.log_warning("[lot12_probe] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    save()


def measure(key, value):
    log["measures"][key] = value
    save()


state = {"world": None, "pawn": None, "pc": None, "camera": None, "bots": []}


def world():
    return state["world"]


def now():
    return unreal.GameplayStatics.get_time_seconds(world())


def wait(seconds):
    end = now() + seconds
    while now() < end:
        yield


def frames(count):
    for _ in range(count):
        yield


def console(command):
    unreal.SystemLibrary.execute_console_command(world(), command, state["pc"])


def shot(name, ui=False):
    console("shot showui" if ui else "shot")
    log["shots"].append(name)
    save()
    yield from frames(6)


def pawn():
    p = state["pc"].get_controlled_pawn()
    if p:
        state["pawn"] = p
    return state["pawn"]


def look_rotation(source, target):
    d = (target - source).normal()
    return unreal.Rotator(pitch=math.degrees(math.asin(max(-1.0, min(1.0, d.z)))), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0)


def frame_times(seconds):
    """Real frame times (s) over a duration, measured from the Slate ticks"""
    deltas = []
    t0 = time.time()
    last = t0
    while time.time() - t0 < seconds:
        yield
        current = time.time()
        deltas.append(current - last)
        last = current
    return deltas[2:]


def stats(deltas):
    if not deltas:
        return None
    s = sorted(deltas)
    average = sum(s) / len(s)
    return {"fps": round(1.0 / average, 1), "avg_ms": round(average * 1000, 2), "p99_ms": round(s[min(len(s) - 1, int(len(s) * 0.99))] * 1000, 2),
            "worst_ms": round(s[-1] * 1000, 2), "frames": len(s)}


def set_free_camera(location, target):
    cam = state["camera"]
    loc = unreal.Vector(*location)
    cam.set_actor_location_and_rotation(loc, look_rotation(loc, unreal.Vector(*target)), False, True)
    state["pc"].set_view_target_with_blend(cam, 0.0)


def player_view():
    state["pc"].set_view_target_with_blend(pawn(), 0.0)


def place_player(x, y, z=100.0, yaw=0.0, pitch=0.0):
    pawn().set_actor_location(unreal.Vector(x, y, z), False, True)
    state["pc"].set_control_rotation(unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0))


def freeze(bot):
    """No controller and no movement tick: the bot stays where it is posed, idle (zero velocity for its animation)"""
    movement = bot.get_component_by_class(unreal.CharacterMovementComponent)
    movement.stop_movement_immediately()
    movement.set_component_tick_enabled(False)


def pose_bot(bot, location, face):
    freeze(bot)
    bot.set_actor_location(unreal.Vector(location[0], location[1], 100.0), False, True)
    rot = look_rotation(unreal.Vector(location[0], location[1], 0.0), unreal.Vector(face[0], face[1], 0.0))
    bot.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=rot.yaw, roll=0.0), True)


# =====================================================================================================================

def setup():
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
    # bots frozen as soon as they exist: their controller unpossesses them (only in this run, nothing is saved)
    t0 = time.time()
    while time.time() - t0 < 10 and not state["bots"]:
        state["bots"] = [n for n in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterNPC)]
        yield
    for n in state["bots"]:
        c = n.get_controller()
        if c:
            c.un_possess()
        freeze(n)
    yield from wait(1.0)
    measure("bots_frozen", [[n.get_name(), str(n.get_controller()), round(n.get_velocity().length(), 1)] for n in state["bots"]])
    console("t.MaxFPS 0")
    # free camera: an ambient sound actor of the map, made movable for the run
    for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.AmbientSound):
        state["camera"] = a
        break
    if state["camera"] is None:
        raise RuntimeError("no ambient sound actor for the free camera")
    root = state["camera"].get_editor_property("root_component")
    root.set_mobility(unreal.ComponentMobility.MOVABLE)
    state["camera"].get_component_by_class(unreal.AudioComponent).stop()
    # the player out of every view during the map views: in its spawn
    place_player(-4300, -1000)
    yield from wait(2.0)
    note("pawn %s, bots %d, camera %s" % (pawn().get_name(), len(state["bots"]), state["camera"].get_name()))


def views():
    # bots out of the way, behind the team 1 spawn wall
    for i, n in enumerate(state["bots"]):
        pose_bot(n, (4400, -1200 + 600 * i), (5000, 0))
    place_player(-4300, -1000)
    results = {}
    for name, location, target in VIEWS:
        set_free_camera(location, target)
        yield from wait(1.6)  # Lumen and the texture streaming settle after a camera cut
        deltas = yield from frame_times(1.5)
        results[name] = stats(deltas)
        yield from shot("view_" + name)
    measure("views_frame_times", results)
    all_ms = [v["avg_ms"] for v in results.values() if v]
    measure("views_average_fps", round(1000.0 / (sum(all_ms) / len(all_ms)), 1) if all_ms else None)
    player_view()
    yield from wait(0.5)


def characters():
    bots = state["bots"]
    if len(bots) < 3:
        check("characters: three bots to pose", False, len(bots))
        return
    # looks: the material of each bot, its appearance index (Lot 12), the capsules (must stay 34 x 96)
    looks = []
    for n in bots:
        mesh = n.get_component_by_class(unreal.CapsuleComponent)
        body = [c for c in n.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "CharacterMesh0"]
        materials = [body[0].get_material(i).get_name() for i in range(body[0].get_num_materials())] if body else []
        index = n.get_appearance_index() if hasattr(n, "get_appearance_index") else None
        looks.append([n.get_name(), index, materials, round(mesh.get_unscaled_capsule_radius(), 1), round(mesh.get_unscaled_capsule_half_height(), 1)])
    player_capsule = pawn().get_component_by_class(unreal.CapsuleComponent)
    player_meshes = {c.get_name(): [c.get_material(i).get_name() for i in range(c.get_num_materials())]
                     for c in pawn().get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() in ("CharacterMesh0", "First Person Mesh")}
    measure("looks", {"bots": looks, "player": player_meshes,
                      "player_capsule": [round(player_capsule.get_unscaled_capsule_radius(), 1), round(player_capsule.get_unscaled_capsule_half_height(), 1)]})
    check("characters: capsules unchanged (34 x 96)", all(l[3] == 34.0 and l[4] == 96.0 for l in looks)
          and [round(player_capsule.get_unscaled_capsule_radius(), 1), round(player_capsule.get_unscaled_capsule_half_height(), 1)] == [34.0, 96.0], looks)
    pawn().do_equip_weapon_slot(0)
    yield from wait(1.5)
    for name, (x, y), direction in CONTEXTS:
        place_player(x, y, 100.0, 0.0 if direction > 0 else 180.0)
        yield from wait(0.3)
        for i, n in enumerate(bots):
            bx = x + direction * BOT_DISTANCES[i]
            pose_bot(n, (bx, y + BOT_SIDE[i]), (x, y))
        yield from wait(0.3)
        # look at the middle bot, slightly down: the gameplay view
        eye = pawn().get_component_by_class(unreal.CameraComponent).get_world_location()
        middle = bots[1].get_actor_location()
        state["pc"].set_control_rotation(look_rotation(eye, middle + unreal.Vector(0, 0, 20)))
        yield from wait(1.6)
        yield from shot("bots_%s" % name, ui=True)
        # aiming the rifle at the far bot
        far = bots[2].get_actor_location()
        state["pc"].set_control_rotation(look_rotation(eye, far + unreal.Vector(0, 0, 40)))
        pawn().do_start_aiming()
        yield from wait(1.0)
        yield from shot("bots_%s_ads_far" % name, ui=True)
        pawn().do_stop_aiming()
        yield from wait(0.4)

    # close-ups from the free camera, warehouse lamps: a bot from the front, three quarters and back, then the three bots
    x, y = -1200, 1050
    place_player(-2600, 1050)
    pose_bot(bots[0], (x, y), (x - 500, y))
    pose_bot(bots[1], (x + 250, y - 150), (x - 500, y - 200))
    pose_bot(bots[2], (x + 250, y + 150), (x - 500, y + 200))
    yield from wait(0.5)
    for label, cam, look in (("front", (x - 300, y, 150), (x, y, 110)), ("three_quarter", (x - 220, y - 220, 160), (x, y, 110)),
                             ("back", (x + 520, y + 60, 160), (x, y, 110)), ("group", (x - 650, y + 40, 170), (x + 150, y, 100)),
                             ("full_body", (x - 380, y, 100), (x, y, 70))):
        set_free_camera(cam, look)
        yield from wait(1.4)
        yield from shot("bot_closeup_" + label)
    # the player's own third person body (hidden to its own camera, visible to the free camera)
    px, py = -1800, 1050
    place_player(px, py, 100.0, 0.0)
    yield from wait(0.6)
    for label, cam, look in (("front", (px + 320, py, 150), (px, py, 100)), ("three_quarter", (px + 230, py + 230, 160), (px, py, 100)),
                             ("back", (px - 320, py - 40, 160), (px, py, 100))):
        set_free_camera(cam, look)
        yield from wait(1.4)
        yield from shot("player_body_" + label)
    player_view()
    yield from wait(0.5)
    # first person: arms and legs looking down, rifle and SMG
    for slot, label in ((0, "rifle"), (2, "smg")):
        pawn().do_equip_weapon_slot(slot)
        yield from wait(1.8)
        state["pc"].set_control_rotation(unreal.Rotator(pitch=-5.0, yaw=0.0, roll=0.0))
        yield from wait(0.6)
        yield from shot("fp_%s" % label, ui=True)
        state["pc"].set_control_rotation(unreal.Rotator(pitch=-65.0, yaw=0.0, roll=0.0))
        yield from wait(0.6)
        yield from shot("fp_%s_look_down" % label, ui=True)
    pawn().do_equip_weapon_slot(0)
    yield from wait(1.0)


def perf():
    bots = state["bots"]
    player_view()
    pawn().do_equip_weapon_slot(0)
    yield from wait(1.0)
    console("csvprofile start")
    results = {}
    every = []
    for name, position, yaw in TOUR:
        z = position[2] if len(position) > 2 else 100.0
        place_player(position[0], position[1], z, yaw)
        # the three bots in sight, 10 to 18 m ahead
        forward = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
        side = unreal.Vector(-forward.y, forward.x, 0.0)
        for i, n in enumerate(bots):
            p = unreal.Vector(position[0], position[1], 0.0) + forward * (1000.0 + 400.0 * i) + side * (150.0 * (i - 1))
            pose_bot(n, (p.x, p.y), (position[0], position[1]))
        yield from wait(1.5)
        deltas = yield from frame_times(5.0)
        results[name] = stats(deltas)
        every += deltas
    console("csvprofile stop")
    measure("perf_tour", results)
    measure("perf_tour_total", stats(every))
    yield from wait(2.0)


PARTS = {"views": views, "characters": characters, "perf": perf}


def runner():
    try:
        yield from setup()
        for name, part in PARTS.items():
            if ONLY and name not in ONLY:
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
