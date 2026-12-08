"""
Lot 19: in-game probe of Quarry Outpost R4, and the same measures on R3 for the comparison (one map per run).

    UnrealEditor.exe StrikeForce.uproject "/Game/Maps/L_QuarryOutpost_R4?QuickMatch?Mode=TDM?Bots=9" -game -windowed
        -ResX=1920 -ResY=1080 -EnablePlugins=PythonScriptPlugin -ExecCmds="py <absolute path>/Tools/Tests/lot19_probe.py"

Environment:
  SF_PROBE_PARTS  comma separated parts (below), all when empty
  SF_PROBE_TAG    name of the result file Saved/Lot19/probe_<tag>.json
  SF_CHECKS       checks file of the map builder (stairs, openings, floors, power positions, limits), R4 parts
  SF_BOUNDS       x0,x1,y0,y1 of the playable area (cm), default the R4 bounds
  SF_AI_SECONDS   length of the bot match (aimatch)

Parts:
  analyze  layout measures on a grid of reachable positions: sight distances in 16 directions at eye height, open
           positions (no obstacle within 3 m), longest north-south sight line per lane, top-down capture
  map      every staircase of the builder walked up, every door crossed, every window looked through, every limit pushed
  los      lines of sight between the spawn areas, from reachable positions into each spawn area, share of the map seen
           from the power positions (elevated positions listed by the builder)
  spawn    dynamic spawns: free play, camping of the enemy spawn, deaths of the player
  wvfix       aiming and sprint of chosen weapons with several values tried (SF_WVF_SET)
  inputkeys   keys and gamepad buttons sent at the level of the input, effect read on the game
  savecheck   progression kept across a restart (two launches, SF_SAVE_STEP=write then read)
  autoseries  several automatic matches in one launch: rhythm and balance of the series, team play of the bots
  autoplay    a whole match played by the automatic player: journal, screenshots, measures of rhythm
  domination  a Domination match: flags, HUD, capture by the player, bots on the flags, score, end, announcer (?Mode=DOM)
  setupshot   the match setup screen with its three modes (main menu level)
  audiomix    steps by surface, steps of enemies and allies, a shot near and far, the announcer (SF_AUDIO_RECORD=1 records)
  aimatch  9 bots, the player invulnerable out of the fight: bots moving, stuck, eliminations, lanes, heat map, fps
  perf     frame rate at the high and ultra presets, 9 bots
  tour     captures from the review cameras of the map (CameraActor tagged SF_ReviewCamera), no bot in view
  motion   Lot 23: everything that moves filmed in close frames and measured (Tools/Tests/motion_analyze.py), SF_MOTION
"""
import json, os, time, math, random
import unreal

TAG = os.environ.get("SF_PROBE_TAG", "run")
OUT_DIR = os.environ.get("SF_PROBE_DIR", "") or (unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "Lot19")
OUT = os.path.join(OUT_DIR, "probe_%s.json" % TAG)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
log = {"checks": [], "steps": [], "measures": {}, "errors": [], "shots": []}
ONLY = [p for p in os.environ.get("SF_PROBE_PARTS", "").split(",") if p]
AI_SECONDS = float(os.environ.get("SF_AI_SECONDS", "120"))
CHECKS_JSON = os.environ.get("SF_CHECKS", "")
BOUNDS = [float(v) for v in os.environ.get("SF_BOUNDS", "-7000,3960,-4400,4400").split(",")]
state = {"world": None, "pc": None}
LEVELS = ("L_QuarryOutpost_R4", "L_Dockside", "L_Varnovo", "L_QuarryOutpost_R3", "Industrial")


def save():
    json.dump(log, open(OUT, "w", encoding="utf-8"), indent=1, default=str)


def note(text):
    log["steps"].append(text)
    unreal.log_warning("[lot19_probe] " + text)
    save()


def check(name, ok, detail=""):
    log["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:1500]})
    unreal.log_warning("[lot19_probe] %s %s %s" % ("PASS" if ok else "FAIL", name, str(detail)[:200]))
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


def controllers():
    return list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterAIController))


def ignore_list():
    return [a for a in [pawn()] + bots() if a]


def trace(a, b, ignore=None):
    """First blocking hit on the visibility channel (complex collision), None when clear"""
    hit = unreal.SystemLibrary.line_trace_single(world(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore if ignore is not None else ignore_list(),
                                                 unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple() if hit else None


def ground_z(x, y, top=4000.0, ignore=None):
    hit = unreal.SystemLibrary.line_trace_single(world(), unreal.Vector(x, y, top), unreal.Vector(x, y, -3000),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore if ignore is not None else ignore_list(), unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else None


def put_player(x, y, yaw, pitch=-2.0, top=4000.0, z=None):
    if z is None:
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


def park_bots():
    for b in live_bots():
        b.set_actor_hidden_in_game(True)
        freeze(b)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)


def camera_actor():
    """A free camera: an actor of the level made movable (AActor::CalcCamera = its location and rotation)"""
    cam = state.get("cam")
    if cam is not None:
        try:
            cam.get_actor_location()
            return cam
        except Exception:
            pass
    pool_ = list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.TargetPoint))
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


def builder_checks():
    try:
        return json.load(open(CHECKS_JSON))
    except Exception as error:
        check("19.0: checks file of the map builder readable (%s)" % CHECKS_JSON, False, error)
        return None


def team_starts(team):
    tag = "Team%d" % team
    return [s for s in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.PlayerStart)
            if str(s.get_editor_property("player_start_tag")) == tag and not s.actor_has_tag("SF_DynamicSpawn")]


def nav_positions(step=300.0):
    """Reachable navigation positions on a grid (ground and upper floors), from the first team 0 start"""
    x0, x1, y0, y1 = BOUNDS
    found = {}
    x = x0 + step * 0.5
    while x < x1:
        y = y0 + step * 0.5
        while y < y1:
            for top in (4000.0, 1100.0, 650.0, 380.0):
                z = ground_z(x, y, top)
                if z is None:
                    continue
                loc = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(x, y, z + 50), None, None, unreal.Vector(30, 30, 120))
                if loc:
                    found[(round(loc.x / 60), round(loc.y / 60), round(loc.z / 120))] = loc
            y += step
        x += step
        yield
    starts = team_starts(0)
    origin = starts[0].get_actor_location() if starts else unreal.Vector(0, 0, 0)
    reachable = []
    for i, loc in enumerate(found.values()):
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world(), origin, loc)
        if path and path.is_valid() and not path.is_partial():
            reachable.append(loc)
        if i % 60 == 0:
            yield
    state["positions"] = reachable
    state["positions_navmesh"] = len(found)


# =====================================================================================================================
# analyze: layout measures (the same on R3 and R4)
# =====================================================================================================================

DIRS = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in range(0, 360, 22)][:16]


def test_analyze():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    pawn().test_set_invulnerable(True)
    park_bots()
    pawn().set_actor_location(unreal.Vector(0, 0, -2600), False, True)
    yield from nav_positions(300.0)
    pos = state["positions"]
    level = world().get_name()
    note("analyze: %d reachable positions (%d on the navmesh)" % (len(pos), state["positions_navmesh"]))
    x0, x1, y0, y1 = BOUNDS
    width = x1 - x0
    rows = []
    for i, l in enumerate(pos):
        eye = unreal.Vector(l.x, l.y, l.z + 150.0)
        low = unreal.Vector(l.x, l.y, l.z + 70.0)
        dists = []
        for dx, dy in DIRS:
            h = trace(eye, unreal.Vector(eye.x + dx * 8000, eye.y + dy * 8000, eye.z))
            dists.append(round((h[4] - eye).length() / 100.0, 1) if h else 80.0)
        near = 99.0
        for dx, dy in DIRS[::2]:
            h = trace(low, unreal.Vector(low.x + dx * 400, low.y + dy * 400, low.z))
            if h:
                near = min(near, round((h[4] - low).length() / 100.0, 2))
        # north and south sight at eye height (attack axis)
        lane = min(2, int(3 * (l.x - x0) / width))
        rows.append({"x": round(l.x), "y": round(l.y), "z": round(l.z), "lane": lane, "d": dists, "near": near})
        if i % 12 == 0:
            yield
    exposed = [r for r in rows if sum(1 for d in r["d"] if d >= 30.0) >= 8]
    no_cover = [r for r in rows if r["near"] > 3.0]
    lanes = {}
    for k in range(3):
        lr = [r for r in rows if r["lane"] == k]
        if not lr:
            continue
        # directions 4 (90 deg, +Y) and 12 (270 deg, -Y): sight along the attack axis
        ns = sorted([max(r["d"][4], r["d"][12]) for r in lr], reverse=True)
        mean_sight = sum(sum(r["d"]) / 16.0 for r in lr) / len(lr)
        lanes[k] = {"positions": len(lr), "longest_ns_sight_m": ns[0], "p90_ns_sight_m": ns[len(ns) // 10],
                    "mean_sight_m": round(mean_sight, 1), "exposed_share": round(sum(1 for r in lr if r in exposed) / len(lr), 3),
                    "no_cover_within_3m_share": round(sum(1 for r in lr if r["near"] > 3.0) / len(lr), 3)}
    floors = sorted(set(round(r["z"] / 250.0) for r in rows))
    elevated = [r for r in rows if r["z"] - (ground_z(r["x"], r["y"], 4000.0) or r["z"]) < -150]
    summary = {"level": level, "positions": len(rows), "navmesh_points": state["positions_navmesh"], "area_m2_reachable": round(len(rows) * 9.0),
               "exposed_share": round(len(exposed) / max(1, len(rows)), 3), "no_cover_within_3m_share": round(len(no_cover) / max(1, len(rows)), 3),
               "mean_sight_m": round(sum(sum(r["d"]) / 16.0 for r in rows) / max(1, len(rows)), 1), "lanes": lanes, "under_roof_positions": len(elevated)}
    measure("analysis", summary)
    measure("analysis_rows", rows)
    note("analysis: %s" % json.dumps(summary)[:600])
    # top-down capture over the middle of the map (perspective, FOV 90: 16:9 frame, X up the screen)
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    height = (x1 - x0) * 0.5 / (9.0 / 16.0) * 1.04
    cam = view_from(unreal.Vector(cx, cy, height), unreal.Vector(cx + 1.0, cy, 0))
    cam.set_actor_rotation(unreal.Rotator(pitch=-90.0, yaw=0.0, roll=0.0), False)
    measure("topdown_camera", {"x": cx, "y": cy, "z": height, "fov": 90})
    yield from wait(2.5)
    yield from shot("analyze_topdown_%s" % level, hide_ui=True)
    view_player()


# =====================================================================================================================
# map: stairs, doors, windows, limits (from the checks file of the builder)
# =====================================================================================================================

def walk_to(target, seconds=7.0):
    p = pawn()
    t0 = time.time()
    while time.time() - t0 < seconds:
        l = p.get_actor_location()
        d = unreal.Vector(target.x - l.x, target.y - l.y, 0.0)
        if d.length() < 45.0:
            break
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))
        p.add_movement_input(d.normal(), 1.0, False)
        yield


def test_map():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    park_bots()
    data = builder_checks()
    if not data:
        return
    raw = data["raw"]
    capsule = p.get_component_by_class(unreal.CapsuleComponent)
    walked = []
    for s in raw["stairs"]:
        bx, by, bz = s["bottom"]
        tx, ty, tz = s["top"]
        p.set_actor_location(unreal.Vector(bx, by, bz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        yield from wait(0.4)
        # stairs with a landing: walk to each waypoint in turn
        for wp in s.get("via", []):
            yield from walk_to(unreal.Vector(*wp), 6.0)
        yield from walk_to(unreal.Vector(tx, ty, tz), 9.0)
        yield from wait(0.4)
        l = p.get_actor_location()
        feet = l.z - capsule.get_scaled_capsule_half_height()
        ok = abs(feet - tz) < 45 and math.hypot(l.x - tx, l.y - ty) < 160
        walked.append({"stair": s["name"], "ok": ok, "feet": round(feet), "top": round(tz), "xy_miss": round(math.hypot(l.x - tx, l.y - ty))})
        check("19.5: stair %s walked up to its floor" % s["name"], ok, walked[-1])
        if s.get("shot"):
            yield from shot("map_stair_%s" % s["name"])
    measure("stairs_walked", walked)
    crossed = []
    for o in [o for o in raw["openings"] if o["kind"] == "door"]:
        ix, iy, iz = o["inside"]
        ox, oy, oz = o["outside"]
        d = unreal.Vector(ix - ox, iy - oy, 0).normal()
        # start up to 2.2 m further out than the outside point of the builder, never inside what stands in front of the
        # door (a container 1.7 m from a door of the alley, the wall of the map behind the east door of the garage)
        far = unreal.Vector(ox - d.x * 216.0, oy - d.y * 216.0, oz)
        h = trace(unreal.Vector(ox, oy, oz), far)
        back = 216.0 if not h else max(0.0, (h[4] - unreal.Vector(ox, oy, oz)).length() - 70.0)
        start = unreal.Vector(ox - d.x * back, oy - d.y * back, 0)
        gzs = ground_z(start.x, start.y, top=iz + 60)
        if gzs is None:
            crossed.append({"door": o["name"], "ok": False, "miss": "no floor outside"})
            check("19.6: door %s crossed on foot" % o["name"], False, crossed[-1])
            continue
        p.set_actor_location(unreal.Vector(start.x, start.y, gzs + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        yield from wait(0.3)
        goal = unreal.Vector(ix + d.x * 150, iy + d.y * 150, iz)
        yield from walk_to(goal, 5.0)
        l = p.get_actor_location()
        ok = math.hypot(l.x - goal.x, l.y - goal.y) < 120
        crossed.append({"door": o["name"], "ok": ok, "miss": round(math.hypot(l.x - goal.x, l.y - goal.y))})
        check("19.6: door %s crossed on foot" % o["name"], ok, crossed[-1])
    measure("doors_crossed", crossed)
    looked = 0
    for o in [o for o in raw["openings"] if o["kind"] == "window"]:
        ix, iy, iz = o["inside"]
        ox, oy, oz = o["outside"]
        d = unreal.Vector(ox - ix, oy - iy, 0).normal()
        start = unreal.Vector(ix - d.x * 50, iy - d.y * 50, iz)
        floor_z = ground_z(start.x, start.y, top=iz + 50)
        p.set_actor_location(unreal.Vector(start.x, start.y, (floor_z if floor_z is not None else iz - 155) + 100), False, True)
        pc().set_control_rotation(unreal.Rotator(pitch=-4.0, yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))
        yield from wait(0.5)
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        far = unreal.Vector(eye.x + d.x * 1500, eye.y + d.y * 1500, eye.z - 60)
        h = trace(eye, far)
        dist = (h[4] - eye).length() if h else 1500
        check("19.6: window %s: the player at the window sees out (first obstacle > 2 m)" % o["name"], dist > 200, round(dist))
        if o.get("shot") and looked < 4:
            yield from shot("map_window_%s" % o["name"])
            looked += 1
    for lim in raw.get("limits", []):
        name, (x, y), (dx, dy) = lim["name"], lim["start"], lim["dir"]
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
        inside = BOUNDS[0] < l.x < BOUNDS[1] and BOUNDS[2] < l.y < BOUNDS[3]
        # the player is stopped by something visible: a trace from the eye along the push hits within 2 m
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        h = trace(eye, unreal.Vector(eye.x + dx * 250, eye.y + dy * 250, eye.z - 40))
        check("19.8: limit %s: the player can't leave the map (pushed and jumped 4 s)" % name, inside, (round(l.x), round(l.y), round(maxz)))
        # invisible blockers of the builder carry the tag SF_InvisibleLimit: the first hit must be a visible element
        check("19.8: limit %s: what stops the player is visible in front of him" % name, h is not None and not h[9].actor_has_tag("SF_InvisibleLimit"),
              None if h is None else str(h[9].get_name()))
        if lim.get("shot"):
            yield from shot("map_limit_%s" % name)


# =====================================================================================================================
# los: spawn areas, power positions
# =====================================================================================================================

def spawn_area_points(team):
    pts = []
    for s in team_starts(team):
        l = s.get_actor_location()
        z = ground_z(l.x, l.y, l.z + 100)
        if z is None:
            continue
        for h in (60.0, 110.0, 170.0):
            pts.append(unreal.Vector(l.x, l.y, z + h))
    return pts


def test_los():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(2.0)
    pawn().test_set_invulnerable(True)
    park_bots()
    pawn().set_actor_location(unreal.Vector(0, 0, -2600), False, True)
    ignore = []
    spawn = {0: spawn_area_points(0), 1: spawn_area_points(1)}
    pairs, seen = 0, 0
    for a in spawn[0]:
        for b in spawn[1]:
            pairs += 1
            seen += 0 if trace(a, b, ignore) else 1
        yield
    check("19.9: no line of sight between the two spawn areas (%d pairs of points at 0.6, 1.1, 1.7 m)" % pairs, seen == 0, seen)
    if "positions" not in state:
        yield from nav_positions(250.0)
    pos = state["positions"]
    x0, x1, y0, y1 = BOUNDS
    mid = (y0 + y1) * 0.5
    report = {}
    for team in (0, 1):
        own = [s.get_actor_location() for s in team_starts(team)]
        oy = sum(v.y for v in own) / max(1, len(own))
        sy = 1.0 if oy > mid else -1.0
        targets = spawn[team][::2]
        bad, count = [], 0
        for i, l in enumerate(pos):
            # the own third of the map (toward the own spawn) is excluded: only middle and enemy half positions count
            own_side = (l.y - mid) * sy > (y1 - y0) / 6.0
            for eye in (150.0, 70.0):
                e = unreal.Vector(l.x, l.y, l.z + eye)
                seen_t = [t for t in targets if trace(e, t, ignore) is None]
                if seen_t:
                    count += 1
                    if not own_side:
                        # the position, its eye height, how many spawn points it sees and the first one
                        bad.append([round(l.x), round(l.y), round(l.z), eye, len(seen_t), round(seen_t[0].x), round(seen_t[0].y), round(seen_t[0].z)])
                    break
            if i % 40 == 0:
                yield
        report[team] = {"positions_seeing_spawn": count, "from_middle_or_enemy_side": len(bad), "examples": bad[:40]}
        check("19.9: spawn of team %d: no reachable position of the middle or of the enemy side sees into it (%d positions)" % (team, len(pos)), len(bad) == 0, report[team])
    measure("los_spawn_exposure", report)
    data = builder_checks() or {}
    power = data.get("raw", {}).get("power", [])
    sample = pos[::3]
    cover = {}
    for pw in power:
        x, y, z = pw["point"]
        e = unreal.Vector(x, y, z + 160)
        vis = sum(1 for l in sample if trace(e, unreal.Vector(l.x, l.y, l.z + 120), ignore) is None)
        cover[pw["name"]] = round(vis / max(len(sample), 1), 3)
        yield
    measure("los_power_positions", cover)
    if cover:
        check("19.10: no high position sees more than 30 %% of the reachable map", all(v <= 0.30 for v in cover.values()), cover)
    # the high positions must not see into a spawn area
    seen_spawn = {}
    for pw in power:
        x, y, z = pw["point"]
        e = unreal.Vector(x, y, z + 160)
        team = 1 if pw.get("side") == "S" else 0
        seen_spawn[pw["name"]] = sum(1 for t in spawn[team] if trace(e, t, ignore) is None)
        yield
    measure("los_power_into_enemy_spawn", seen_spawn)
    if seen_spawn:
        check("19.10: no high position sees into the enemy spawn area", all(v == 0 for v in seen_spawn.values()), seen_spawn)


# =====================================================================================================================
# spawn (Lot 17/18 test, kept)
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
    check("19.12: spawn points generated on the navigation of %s" % world().get_name(), g.get_dynamic_spawn_point_count() >= 10, g.get_dynamic_spawn_point_count())
    p = pawn()
    p.test_set_invulnerable(True)
    yield from wait(float(os.environ.get("SF_SPAWN_FREE", "45")))
    free = records()
    enemy_team = 1 if p.get_team_byte() == 0 else 0
    base = [s.get_actor_location() for s in team_starts(enemy_team)]
    if not tdm or not base:
        used = {}
        for r in free:
            used[(r["x"] // 1000, r["y"] // 1000)] = used.get((r["x"] // 1000, r["y"] // 1000), 0) + 1
        cell = max(used, key=used.get) if used else (0, 0)
        camp = unreal.Vector(cell[0] * 1000 + 500, cell[1] * 1000 + 500, 0)
    else:
        camp = unreal.Vector(sum(v.x for v in base) / len(base), sum(v.y for v in base) / len(base), 0)
        # stand on a real start (the centroid can fall into a building)
        best = min(base, key=lambda v: (v.x - camp.x) ** 2 + (v.y - camp.y) ** 2)
        camp = unreal.Vector(best.x, best.y, 0)
    put_player(camp.x, camp.y, 0.0)
    n0 = len(records())
    t0 = time.time()
    kills = 0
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
        check("19.12: camping the spawn: the enemies respawn elsewhere (> 15 m from the camper)", len(far) >= 0.9 * len(camp_records), "%d / %d" % (len(far), len(camp_records)))
        check("19.12: camping the spawn: no respawn in sight of an enemy", len(unseen) >= 0.9 * len(camp_records), "%d / %d" % (len(unseen), len(camp_records)))
        check("19.12: the respawns rotate (several points)", len(set(r["point"] for r in camp_records)) >= min(4, len(camp_records)), sorted(set(r["point"] for r in camp_records)))
    else:
        check("19.12: camping the spawn: respawns recorded", False, kills)
    p.test_set_invulnerable(False)
    pspawns = []
    for i in range(4):
        yield from wait(2.0)
        cur = pawn()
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
    check("19.12: the player's respawns rotate", len(set(pspawns)) >= 3, pspawns)
    check("19.12: the player never respawns in sight of an enemy", not any(r["seen"] for r in prec[-4:]), prec[-4:])
    allr = records()
    seen = [r for r in allr if r["seen"]]
    close = [r for r in allr if 0 < r["near"] < 1200]
    summ = {"total": len(allr), "seen": len(seen), "closer_12m": len(close), "dynamic": sum(1 for r in allr if r["dyn"]),
            "points": len(set(r["point"] for r in allr))}
    measure("spawn_summary", summ)
    check("19.12: no spawn in sight of an enemy, none closer than 12 m from an enemy", not seen and not close, summ)


# =====================================================================================================================
# aimatch: bots in a match (+ heat map, lanes, stuck bots)
# =====================================================================================================================

def test_aimatch():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(2.0)
    p = pawn()
    p.test_set_invulnerable(True)
    # SF_AI_BASELINE=1: the behaviors of Lot 20 switched off (cover at contact, ducks, windows, side lanes first), to measure
    # the same match without them
    if os.environ.get("SF_AI_BASELINE") == "1":
        console("sf.Bots.CoverAndWatch 0")
        note("baseline: sf.Bots.CoverAndWatch 0")
    # the player stays out of the fights, hidden in his spawn area
    level = world().get_name()
    track = {}
    heat = {}
    t0 = time.time()
    n_frames = 0
    captured = 0
    # lives of the bots: first frame seen alive (spawn), last position, death; a death less than 3 s after the spawn is a
    # spawn kill. Deaths counted per lane (the lanes of R4: A west of the rim, B, C east of the slope foot)
    lives = {}
    deaths = []
    off_nav = []
    lane_x = [float(v) for v in os.environ.get("SF_LANE_X", "-4330,-300").split(",")]
    life_stats = {}
    cover_samples = [0, 0]
    focus = []
    focus_squad = [None]
    STAT_GETTERS = (("unsticks", "get_unsticks"), ("idle_rescues", "get_idle_rescues"), ("cover_takes", "get_cover_takes"), ("flanks", "get_flanks"),
                    ("cover_point_picks", "get_cover_point_picks"), ("firing_covers", "get_firing_covers"), ("ducks", "get_ducks"), ("high_holds", "get_high_holds"),
                    ("retreats", "get_retreats"), ("suppressed_covers", "get_suppressed_covers"), ("strafes", "get_strafes"), ("pushes", "get_pushes"),
                    ("high_guards", "get_high_guards"))
    while time.time() - t0 < AI_SECONDS:
        now = time.time()
        n_frames += 1
        if n_frames % 4 == 0:
            alive = {}
            for b in bots():
                try:
                    if not b.is_dead():
                        alive[b.get_name()] = b.get_actor_location()
                except Exception:
                    pass
            for name, l in alive.items():
                if name not in lives:
                    lives[name] = {"spawn": now - t0, "loc": l}
                else:
                    lives[name]["loc"] = l
            for name in [n for n in lives if n not in alive]:
                life = lives.pop(name)
                l = life["loc"]
                deaths.append({"t": round(now - t0, 1), "lived": round(now - t0 - life["spawn"], 1), "x": round(l.x), "y": round(l.y),
                               "lane": 0 if l.x < lane_x[0] else (1 if l.x < lane_x[1] else 2)})
        if n_frames % 20 == 0:
            for b in live_bots():
                l = b.get_actor_location()
                c = b.get_controller()
                # on the navigation: a point of the navmesh within 1 m under or around the feet (not while falling)
                mv = b.get_component_by_class(unreal.CharacterMovementComponent)
                if mv and not mv.is_falling():
                    on_nav = unreal.NavigationSystemV1.project_point_to_navigation(world(), l, None, None, unreal.Vector(100, 100, 200))
                    if not on_nav and len(off_nav) < 40:
                        off_nav.append((round(now - t0, 1), b.get_name(), round(l.x), round(l.y), round(l.z)))
                intent = str(c.get_intent_name()) if c else "none"
                engaged = bool(c and (c.get_current_target() or intent in ("Investigate", "Watch")))
                # in a fight: is the lower body of the bot hidden from its target (a line from the eye of the target to its
                # knees is stopped by the map)?
                target = c.get_current_target() if c else None
                if target:
                    cover_samples[0] += 1
                    eye = target.get_actor_location() + unreal.Vector(0, 0, 60.0)
                    knees = unreal.Vector(l.x, l.y, l.z - 96.0 + 70.0)
                    if unreal.SystemLibrary.line_trace_single(world(), eye, knees, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [b, target], unreal.DrawDebugTrace.NONE, True):
                        cover_samples[1] += 1
                track.setdefault(b.get_name(), []).append((round(now - t0, 1), round(l.x), round(l.y), round(l.z), engaged, intent))
                # the statistics of a bot die with its controller: its last values are kept
                if c:
                    life_stats[b.get_name()] = {key: getattr(c, getter)() for key, getter in STAT_GETTERS if hasattr(c, getter)}
                key = "%d,%d" % (int(math.floor(l.x / 500.0)), int(math.floor(l.y / 500.0)))
                heat[key] = heat.get(key, 0) + 1
            # Lot 23: the lanes of the push and of the flank of each team (team deathmatch), to tell the lane the
            # orders give from the lane the fights take
            if focus_squad[0] is None:
                for obj in unreal.ObjectIterator(unreal.ShooterSquadSubsystem):
                    try:
                        if "Default__" not in obj.get_name() and obj.get_world() == world():
                            focus_squad[0] = obj
                    except Exception:
                        pass
            sq = focus_squad[0]
            if sq is not None and hasattr(sq, "get_focus_lane"):
                focus.append((round(now - t0, 1), sq.get_focus_lane(0), sq.get_focus_lane(1), sq.get_flank_lane(0), sq.get_flank_lane(1)))
            if captured < 3 and now - t0 > 20 + captured * 25:
                for b in live_bots():
                    c = b.get_controller()
                    if c and c.get_current_target():
                        l = b.get_actor_location()
                        tl = c.get_current_target().get_actor_location()
                        side = unreal.Vector(-(tl.y - l.y), tl.x - l.x, 0).normal()
                        view_from(unreal.Vector(l.x + side.x * 450 - (tl.x - l.x) * 0.2, l.y + side.y * 450 - (tl.y - l.y) * 0.2, l.z + 200), (l + tl) * 0.5)
                        yield from frames(4)
                        yield from shot("bots_fight_%s_%d" % (TAG, captured), hide_ui=True)
                        view_player()
                        captured += 1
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
                # Lot 24: a guard on a flag of its team or a bot taking a flag (Domination) stands by design, as a bot at a
                # window; they are not counted as fighting for all that (share of fighting below)
                if span < 150 and not any(q[4] or q[5] in ("Defend", "Capture") for q in pts[i:j + 1]):
                    stuck.append((name, pts[i][:4], sorted(set(q[5] for q in pts[i:j + 1]))))
                    break
    ctrl = controllers()
    lanes = {}
    for c in ctrl:
        lanes[c.get_lane_index()] = lanes.get(c.get_lane_index(), 0) + 1
    rows = [[str(r.display_name), r.team, r.kills, r.deaths, r.is_local_player] for r in gs().get_participants()]
    kills = sum(r[2] for r in rows if not r[4])
    # Lot 20: summed over every life of the match (firing positions behind a low cover, ducks, watches upstairs...)
    st = {key: sum(v.get(key, 0) for v in life_stats.values()) for key, _ in STAT_GETTERS}
    st["lives"] = len(life_stats)
    # share of the bot samples on an upper floor (more than 2.2 m above the ground of the quarry), and share of the fighting
    # samples within reach of a cover of the builder
    covers = [(c["x"], c["y"], c.get("reach", 160.0)) for c in (builder_checks() or {}).get("raw", {}).get("covers", [])]
    n_all = n_up = n_fight = n_fight_cover = 0
    up_bots = set()
    # Lot 24: where the bots are upstairs, by cells of 10 m (which building): share of all the samples of the bots
    up_cells = {}
    # Lot 24: the height field of the quarry is the ground of Quarry Outpost only. Read on Dockside and Varnovo, whose
    # ground is flat at 0, it put the bots under or over a ground that is not theirs (0 % upstairs on Dockside in
    # Domination, a share of Varnovo measured against the slopes of the quarry). Elsewhere the ground is SF_GROUND_Z
    quarry = "Quarry" in level
    flat_z = float(os.environ.get("SF_GROUND_Z", "0"))
    for name, pts in track.items():
        for q in pts:
            n_all += 1
            floor_z = ground(q[1], q[2]) if (quarry and HEIGHTS) else flat_z
            if (HEIGHTS or not quarry) and q[3] - 96.0 - floor_z > 220.0:
                n_up += 1
                up_bots.add(name)
                cell = (int(math.floor(q[1] / 1000.0)) * 10, int(math.floor(q[2] / 1000.0)) * 10)
                up_cells[cell] = up_cells.get(cell, 0) + 1
            if q[4]:
                n_fight += 1
                n_fight_cover += 1 if any(math.hypot(q[1] - cx, q[2] - cy) < r + 120.0 for cx, cy, r in covers) else 0
    usage = {"upper_floor_share": round(n_up / max(1, n_all), 4), "bots_seen_upstairs": len(up_bots), "fighting_share": round(n_fight / max(1, n_all), 3),
             "upper_floor_cells_m": ["%d %d: %.4f" % (cx, cy, n / max(1, n_all)) for (cx, cy), n in sorted(up_cells.items(), key=lambda kv: -kv[1])[:8]],
             "fighting_near_cover_share": round(n_fight_cover / max(1, n_fight), 3),
             "fighting_behind_low_cover_share": round(cover_samples[1] / max(1, cover_samples[0]), 3), "lanes_of_the_bots": lanes,
             "bot_capsule_radius": sorted(set(round(b.get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_radius(), 1) for b in live_bots()))}
    # lanes actually used: share of the bot samples in each third of the map (X)
    x0, x1 = BOUNDS[0], BOUNDS[1]
    thirds = [0, 0, 0]
    for pts in track.values():
        for q in pts:
            thirds[max(0, min(2, int(3 * (q[1] - x0) / (x1 - x0))))] += 1
    total = max(1, sum(thirds))
    # match start excluded (every bot is first seen at 0): only respawns count as spawn kills
    spawn_kills = [d for d in deaths if d["lived"] < 3.0 and d["t"] > 5.0]
    per_lane = [sum(1 for d in deaths if d["lane"] == k) for k in range(3)]
    measure("aimatch_deaths", {"deaths": deaths, "per_lane": per_lane, "spawn_kills": spawn_kills, "off_nav": off_nav})
    measure("aimatch", {"level": level, "difficulty": str(gi().get_match_settings().difficulty), "fps": round(n_frames / elapsed, 1), "distance_m": moved,
                        "stuck": stuck, "stats": st, "deaths_per_lane": per_lane, "spawn_kills": len(spawn_kills), "off_nav_samples": len(off_nav), "participants": rows, "kills_per_minute": round(kills * 60.0 / elapsed, 1), "lanes_ai": {str(k): v for k, v in lanes.items()},
                        "samples_per_third": [round(t / total, 3) for t in thirds], "usage": usage, "heat": heat, "tracks": track, "focus": focus})
    med = sorted(moved)[len(moved) // 2] if moved else 0
    check("19.11: %s: bots moving (median %.0f m)" % (level, med), med > 25, moved)
    check("19.11: %s: no bot idle 10 s without a reason" % level, not stuck, stuck)
    check("19.11: %s: the bots fight (eliminations)" % level, kills >= 2, rows)
    check("19.11: %s: bots present in the three thirds of the map (each > 12 %% of the samples)" % level, min(thirds) / total > 0.12, [round(t / total, 3) for t in thirds])
    check("19.11: %s: frame rate >= 60 fps during the match" % level, n_frames / elapsed >= 60, round(n_frames / elapsed, 1))
    check("20.1: %s: eliminations in the three lanes (A, B, C)" % level, min(per_lane) >= 1, per_lane)
    check("20.1: %s: no bot killed less than 3 s after it spawned" % level, not spawn_kills, spawn_kills[:8])
    check("20.1: %s: no bot off the navigation" % level, not off_nav, off_nav[:8])
    check("20.6: %s: the bots go upstairs and fight from covers" % level, usage["upper_floor_share"] >= 0.02 and usage["fighting_behind_low_cover_share"] >= 0.3,
          dict(usage, stats=st))
    ranges = weapon_ranges()
    measure("weapon_ranges", ranges)
    # Lot 24: the bots use the shotgun close and the machine gun from afar
    if ranges.get("Shotgun", {}).get("kills", 0) >= 3:
        check("24.2: %s: the bots kill with the shotgun up close (median under 12 m)" % level, ranges["Shotgun"]["median_m"] < 12.0, ranges)
    # The range of the machine gun is measured (weapon_ranges above), not checked. In the bot matches of the end of Lot 24
    # every weapon killed at 8 to 12 m in the median on R4 and Dockside, the shotgun, the rifles and the SMG as well as
    # the machine gun: the distance of the fights follows the map, not the weapon. Backing off earlier with a long range
    # weapon changed nothing (8.6 then 8.9 m on R4)


def test_botweapons():
    """Lot 24: what the bots hold and do with it during a bot match (SF_AI_SECONDS): bots and lives per weapon, shots,
    reloads, kills and their distances (log of the game state)"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    p.set_actor_location(unreal.Vector(0, 0, -2000), False, True)
    seen = {}
    t0 = time.time()
    while time.time() - t0 < AI_SECONDS:
        for w in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterWeapon):
            owner = w.get_owner()
            if not owner or owner == p:
                continue
            key = weapon_name(w)
            row = seen.setdefault(key, {"weapons": set(), "shots": {}, "reloads": 0, "reloading_samples": 0, "samples": 0, "firing_samples": 0})
            row["weapons"].add(w.get_name())
            row["shots"][w.get_name()] = w.get_shot_count()
            row["samples"] += 1
            row["firing_samples"] += 1 if w.is_firing() else 0
            row["reloading_samples"] += 1 if w.is_reloading() else 0
        yield from wait(1.0)
    ranges = weapon_ranges()
    out = {k: {"weapons_seen": len(v["weapons"]), "shots": sum(v["shots"].values()), "firing_share": round(v["firing_samples"] / max(v["samples"], 1), 3),
               "reloading_share": round(v["reloading_samples"] / max(v["samples"], 1), 3), "kills": ranges.get(k, {}).get("kills", 0),
               "median_kill_m": ranges.get(k, {}).get("median_m")} for k, v in seen.items()}
    measure("botweapons", out)
    note("botweapons: %s" % json.dumps(out))
    for key in ("Shotgun", "LMG"):
        if key in out and out[key]["weapons_seen"]:
            check("24.2: bots holding the %s fire it (shots over the match)" % key, out[key]["shots"] > 0, out[key])


def test_shotgunhit():
    """Lot 24: the player with the shotgun fires at a bot frozen 5 m and 12 m ahead: projectiles of the shot, where they
    go, what the bot loses"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    cls, opt = os.environ.get("SF_HIT_CLASS", "Scout,2").split(",")
    p = yield from respawn_as(cls, int(opt))
    w = p.get_current_weapon()
    out = {"weapon": weapon_name(w), "pellets": w.get_pellet_count(), "bullets_before": w.get_bullet_count()}
    bots = live_bots()
    target = [b for b in bots if b.get_team_byte() != p.get_team_byte()] if hasattr(bots[0], "get_team_byte") else bots
    target = (target or bots)[0]
    freeze(target)
    for b in bots:
        if b != target:
            freeze(b)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    for distance in (500.0, 1200.0):
        here = p.get_actor_location()
        yaw = pc().get_control_rotation().yaw
        fwd = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
        target.set_actor_location(here + fwd * distance, False, True)
        target.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=yaw + 180.0, roll=0.0), False)
        yield from wait(0.5)
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        aim = target.get_actor_location() + unreal.Vector(0, 0, 20)
        d = aim - eye
        pc().set_control_rotation(unreal.Rotator(pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))
        yield from wait(0.6)
        hp0 = target.get_current_health()
        before = set(a.get_name() for a in projectile_actors())
        # the shot slowed down 50 times: its projectiles are counted and followed while in flight
        set_dilation(0.02)
        p.do_start_firing()
        yield from motion_frames(2)
        p.do_stop_firing()
        mine = [a for a in projectile_actors() if a.get_instigator() == p]
        made = w.get_last_shot_projectile_count()
        start_cam = round((w.get_last_shot_start() - p.get_component_by_class(unreal.CameraComponent).get_world_location()).length(), 1)
        all_proj = [a for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile)]
        mine_any = [a for a in all_proj if a.get_instigator() == p]
        starts = {a.get_name(): motion_vec(a.get_actor_location()) for a in mine}
        cam_fwd = vnorm(motion_vec(pc().player_camera_manager.get_actor_forward_vector()))
        dirs = [round(math.degrees(math.acos(max(-1.0, min(1.0, vdot(vnorm(motion_vec(a.get_actor_forward_vector())), cam_fwd))))), 2) for a in mine]
        yield from motion_frames(6)
        moved = [round(math.dist(starts[a.get_name()], motion_vec(a.get_actor_location())), 1) for a in mine if a.get_name() in starts]
        set_dilation(1.0)
        yield from wait(0.8)
        out["%.0f_m" % (distance / 100.0)] = {"made": made, "start_from_eye_cm": start_cam, "mine_any_state": len(mine_any),
                                             "bullets_after": w.get_bullet_count(), "shots": w.get_shot_count(), "projectiles_in_flight_after_shot": len(mine),
                                             "angles_to_view_deg": dirs, "moved_cm": moved, "new_names": len(set(a.get_name() for a in mine) - before),
                                             "hp_before": round(hp0, 1), "hp_after": round(target.get_current_health(), 1), "bot_dead": bool(target.is_dead()) if hasattr(target, "is_dead") else None}
        yield from wait(1.0)
    measure("shotgunhit", out)
    note("shotgunhit: %s" % json.dumps(out))
    check("24.2: the shotgun hurts a bot 5 m ahead", out.get("5_m", {}).get("hp_after", 100) < out.get("5_m", {}).get("hp_before", 100), out)


def test_spikes():
    """Lot 24: the isolated long frames (153 ms in ULTRA on Dockside at Lot 23). The player stands at a view of the builder
    (SF_SPIKE_VIEW) at a preset (SF_SPIKE_LEVEL, 3 for ULTRA) for SF_AI_SECONDS; every frame is timed with what happened
    around it: a lightning (count and intensity of the flash), the bots alive, deaths. The longest frames are listed
    with that context"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    console("scalability %s" % os.environ.get("SF_SPIKE_LEVEL", "3"))
    data = builder_checks()
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    v = views.get(os.environ.get("SF_SPIKE_VIEW", ""))
    if v:
        x, y, z = v["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        pc().set_control_rotation(unreal.Rotator(pitch=v["pitch"], yaw=v["yaw"], roll=0.0))
    yield from wait(3.0)
    wa = weather_actor()
    rows = []
    t0 = time.time()
    last = t0
    last_count = wa.get_lightning_count() if wa else 0
    last_flash_t = -100.0
    alive_prev = len(live_bots())
    while time.time() - t0 < AI_SECONDS:
        now = time.time()
        dt = now - last
        last = now
        count = wa.get_lightning_count() if wa else 0
        if count != last_count:
            last_flash_t = now - t0
            last_count = count
        alive = len(live_bots())
        rows.append((round(now - t0, 3), round(dt * 1000.0, 1), round(wa.get_flash_intensity(), 2) if wa else 0.0, round(now - t0 - last_flash_t, 2), alive, alive - alive_prev))
        alive_prev = alive
        yield
    times = sorted(r[1] for r in rows)
    worst = sorted(rows, key=lambda r: -r[1])[:12]
    out = {"frames": len(rows), "median_ms": times[len(times) // 2], "p99_ms": times[int(len(times) * 0.99)], "max_ms": times[-1],
           "over_50ms": sum(1 for t in times if t > 50.0), "lightnings": last_count, "worst": [{"t": r[0], "ms": r[1], "flash": r[2], "since_lightning_s": r[3], "bots": r[4], "bots_change": r[5]} for r in worst]}
    measure("spikes", out)
    note("spikes: %s" % json.dumps(out)[:1500])
    console("scalability 3")


def weapon_ranges():
    """Lot 24: kills of each weapon in the match and their distances (the log of the game state)"""
    gs = unreal.GameplayStatics.get_game_state(world())
    out = {}
    if not gs or not hasattr(gs, "get_elimination_log"):
        return out
    for e in gs.get_elimination_log():
        key = str(e.get_editor_property("weapon_key"))
        d = e.get_editor_property("distance")
        if d < 0:
            continue
        out.setdefault(key, []).append(d / 100.0)
    return {k: {"kills": len(v), "median_m": round(sorted(v)[len(v) // 2], 1), "p25_m": round(sorted(v)[len(v) // 4], 1), "p75_m": round(sorted(v)[(3 * len(v)) // 4], 1)}
            for k, v in out.items()}


# =====================================================================================================================
# perf, tour
# =====================================================================================================================

def test_perf():
    """Frame rate at the high and ultra presets with the bots fighting. With the views of the builder (SF_PERF_VIEWS, names
    separated by commas, default three of them) the player is moved from one to the next during each preset: the spawn
    area alone, where little is in view, flatters the measure."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    # warm-up: shaders and effects of a first run compile during the first fights. The player is made invulnerable first,
    # and again whenever his pawn changed (killed before the first frame of the probe, then respawned)
    def safe_pawn():
        current = pawn()
        if current and state.get("perf_pawn") != current.get_name():
            current.test_set_invulnerable(True)
            state["perf_pawn"] = current.get_name()
        return current

    t_warm = time.time()
    while time.time() - t_warm < float(os.environ.get("SF_PERF_WARMUP", "4")):
        safe_pawn()
        yield
    level = world().get_name()
    res = {}
    data = builder_checks() if CHECKS_JSON else None
    wanted = [n for n in os.environ.get("SF_PERF_VIEWS", "p2_lane_c_yard,p6_lane_b_backlit,p5_rim_overlook").split(",") if n]
    views = [v for v in (data or {}).get("raw", {}).get("views", []) if v["name"] in wanted]
    # a map without builder views: SF_PERF_POINTS = "x,y,yaw|x,y,yaw" (the player stands on the ground there)
    for k, item in enumerate([i for i in os.environ.get("SF_PERF_POINTS", "").split("|") if i.strip()]):
        x, y, yaw = [float(v) for v in item.split(",")]
        z = ground_z(x, y)
        views.append({"name": "point_%d" % k, "p": [x, y, z if z is not None else 0.0], "yaw": yaw, "pitch": 0.0})
    seconds = float(os.environ.get("SF_PERF_SECONDS", "30"))
    for preset, level_id in (("ELEVE", 2), ("ULTRA", 3)):
        console("scalability %d" % level_id)
        # commands run on top of the preset (SF_PERF_CONSOLE, separated by |): settings compared before they go in the config
        for command in [c for c in os.environ.get("SF_PERF_CONSOLE", "").split("|") if c.strip()]:
            console(command.strip())
        yield from wait(3.0)
        console("csvprofile start")
        per_view = {}
        frames_ = 0
        worst = 0.0
        t0 = time.time()
        for index, v in enumerate(views or [None]):
            if v:
                x, y, z = v["p"]
                p = safe_pawn()
                while p is None:
                    yield
                    p = safe_pawn()
                p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
                p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
                pc().set_control_rotation(unreal.Rotator(pitch=v["pitch"], yaw=v["yaw"], roll=0.0))
                yield from wait(1.0)
            tv = time.time()
            last = tv
            nv = 0
            while time.time() - tv < seconds / max(1, len(views)):
                now = time.time()
                worst = max(worst, now - last)
                last = now
                nv += 1
                yield
            frames_ += nv
            per_view[v["name"] if v else "spawn"] = round(nv / (time.time() - tv), 1)
            if os.environ.get("SF_PERF_SHOTS", "") == "1" and v:
                yield from shot("perf_%s_%s" % (preset, v["name"]))
        console("csvprofile stop")
        res[preset] = {"fps": round(sum(per_view.values()) / len(per_view), 1), "per_view": per_view, "worst_frame_ms": round(worst * 1000, 1), "bots_alive": len(live_bots())}
        check("19.13: %s %s: 60 fps or more with 9 bots (lowest view %.1f)" % (level, preset, min(per_view.values())), min(per_view.values()) >= 60, res[preset])
    console("scalability 3")
    measure("perf_" + level, res)


def test_tour():
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    pawn().test_set_invulnerable(True)
    park_bots()
    cams = [c for c in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.CameraActor) if c.actor_has_tag("SF_ReviewCamera")]
    cams.sort(key=lambda c: str(c.tags[-1]))
    settle = float(os.environ.get("SF_TOUR_SETTLE", "1.8"))
    # the player's own body is seen by the cameras of the level (third person mesh): hidden during the camera tour
    pawn().set_actor_hidden_in_game(True)
    for c in cams:
        park_bots()
        pc().set_view_target_with_blend(c, 0.0)
        yield from wait(settle)
        yield from shot("tour_%s_%s" % (world().get_name(), str(c.tags[-1])), hide_ui=True)
    pawn().set_actor_hidden_in_game(False)
    view_player()
    # first person views of the builder: the player put there, weapon and HUD on screen
    data = builder_checks() if CHECKS_JSON else None
    for v in (data or {}).get("raw", {}).get("views", []):
        x, y, z = v["p"]
        pawn().set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        pawn().get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=v["pitch"], yaw=v["yaw"], roll=0.0))
        yield from wait(settle)
        yield from shot("view_%s" % v["name"])


def test_body():
    """Real sizes of the player: capsule and eye height, standing and crouched (reference for the cover heights)"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    park_bots()
    starts = team_starts(0)
    l0 = starts[0].get_actor_location()
    put_player(l0.x, l0.y, 90.0, 0.0)
    yield from wait(1.0)
    capsule = p.get_component_by_class(unreal.CapsuleComponent)
    cam = p.get_component_by_class(unreal.CameraComponent)
    res = {}
    for stance in ("standing", "crouched"):
        if stance == "crouched":
            p.do_toggle_crouch()
            yield from wait(1.5)
        l = p.get_actor_location()
        hh = capsule.get_scaled_capsule_half_height()
        feet = l.z - hh
        res[stance] = {"capsule_half_height": round(hh, 1), "capsule_radius": round(capsule.get_scaled_capsule_radius(), 1),
                       "capsule_top_cm": round(hh * 2, 1), "eye_height_cm": round(cam.get_world_location().z - feet, 1)}
    p.do_toggle_crouch()
    yield from wait(0.5)
    measure("body", res)
    check("20.1: the player crouches (capsule lower than standing)", res["crouched"]["capsule_top_cm"] < res["standing"]["capsule_top_cm"] - 20, res)


# heights of the terrain alone (the file of the map builders): tells a player or an enemy standing on a prop from one on
# the ground
HEIGHTS = None
try:
    HEIGHTS = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "MapBuilders", "data", "quarry_base_height.json")))
except Exception:
    HEIGHTS = None


def ground(x, y):
    fx = (x - HEIGHTS["x0"]) / HEIGHTS["step"]
    fy = (y - HEIGHTS["y0"]) / HEIGHTS["step"]
    i = max(0, min(HEIGHTS["nx"] - 2, int(math.floor(fx))))
    j = max(0, min(HEIGHTS["ny"] - 2, int(math.floor(fy))))
    tx, ty = min(max(fx - i, 0.0), 1.0), min(max(fy - j, 0.0), 1.0)
    z, n = HEIGHTS["z"], HEIGHTS["nx"]
    a = z[j * n + i] * (1 - tx) + z[j * n + i + 1] * tx
    b = z[(j + 1) * n + i] * (1 - tx) + z[(j + 1) * n + i + 1] * tx
    return a * (1 - ty) + b * ty - 1003.7


def rot2(x, y, yaw):
    c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return x * c - y * s_, x * s_ + y * c


def test_covers():
    """Every cover cluster of the builder with the real player: crouched behind it at its bot point, an enemy 6 m beyond
    it on the other side, eye at 160 cm, standing where a character can stand (on the navigation). Hidden when the lines
    to the player's eye, to the top of his head and to both sides of his head are all stopped. A side without a place for
    an enemy (a wall, a building) does not count. A bot point the player can't stand on (a prop on it) is reported."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    park_bots()
    data = builder_checks()
    if not data:
        return
    capsule = p.get_component_by_class(unreal.CapsuleComponent)
    cam = p.get_component_by_class(unreal.CameraComponent)
    results = []
    shots_left = 4
    for c in data["raw"].get("covers", []):
        sides = []
        reach = c.get("reach", 160.0)
        for sign in (1.0, -1.0):
            if c["kind"] == "sbcorner":
                px, py = rot2(85.0, -85.0, c["yaw"])
                ex, ey = rot2(85.0, 600.0, c["yaw"]) if sign > 0 else rot2(-600.0, -85.0, c["yaw"])
            else:
                px, py = rot2(0.0, reach * sign, c["yaw"])
                ex, ey = rot2(0.0, -600.0 * sign, c["yaw"])
            px, py, ex, ey = c["x"] + px, c["y"] + py, c["x"] + ex, c["y"] + ey
            gz = ground(px, py)
            # the enemy stands on the navigation near the terrain (not on a roof, not in a wall): else nobody shoots from there
            spot = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(ex, ey, ground(ex, ey) + 40.0), None, None, unreal.Vector(70, 70, 160))
            if p.is_player_crouching():
                p.do_toggle_crouch()
                yield from wait(0.3)
            p.set_actor_location(unreal.Vector(px, py, gz + 100), False, True)
            p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
            pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=math.degrees(math.atan2(ey - py, ex - px)), roll=0.0))
            yield from wait(0.35)
            p.do_toggle_crouch()
            yield from wait(0.75)
            l = p.get_actor_location()
            hh = capsule.get_scaled_capsule_half_height()
            feet = l.z - hh
            side = {"capsule_cm": round(hh * 2), "eye_cm": round(cam.get_world_location().z - feet), "feet_over_ground_cm": round(feet - gz),
                    "moved_cm": round(math.hypot(l.x - px, l.y - py)), "enemy_spot": bool(spot)}
            # the player stands where he was put, on the ground: else a prop occupies the bot point
            side["point_free"] = side["feet_over_ground_cm"] < 30 and side["moved_cm"] < 40
            if spot:
                enemy = unreal.Vector(spot.x, spot.y, spot.z + 160.0)
                eye = cam.get_world_location()
                lat = unreal.Vector(-(ey - py), ex - px, 0).normal()
                targets = [eye, unreal.Vector(l.x, l.y, l.z + hh - 4.0), unreal.Vector(l.x + lat.x * 25, l.y + lat.y * 25, l.z + hh - 12.0),
                           unreal.Vector(l.x - lat.x * 25, l.y - lat.y * 25, l.z + hh - 12.0)]
                side["hidden"] = all(trace(enemy, t) is not None for t in targets)
            else:
                side["hidden"] = True
            sides.append(side)
            if c["kind"] in ("jersey2", "sbchest", "pallets", "drums") and sign > 0 and shots_left > 0 and c["name"].endswith("_S"):
                yield from shot("cover_crouched_%s" % c["name"])
                shots_left -= 1
        results.append({"name": c["name"], "kind": c["kind"], "sides": sides, "hidden_both": all(x["hidden"] for x in sides), "hidden_one": any(x["hidden"] for x in sides),
                        "points_free": all(x["point_free"] for x in sides)})
    if p.is_player_crouching():
        p.do_toggle_crouch()
    measure("covers_in_game", results)
    both = sum(1 for r in results if r["hidden_both"])
    none = [r["name"] for r in results if not r["hidden_one"]]
    one = [r["name"] for r in results if r["hidden_one"] and not r["hidden_both"]]
    blocked = [r["name"] for r in results if not r["points_free"]]
    check("20.1: the player can stand on the bot points of every cover cluster (%d clusters)" % len(results), not blocked, blocked)
    check("20.1: every cover cluster hides the crouched player from at least one side (%d clusters, %d from both sides)" % (len(results), both), not none, none)
    check("20.1: at most 3 clusters hide the crouched player from one side only (uneven ground)", len(one) <= 3, one)


def test_readability():
    """How the combatants read in the light of the map: from some first person views of the builder, the bots of the
    match are frozen 10, 20, 32 and 45 m ahead (in the sun or in the shade, as the place gives it) and captured. Needs a
    team match with bots (the enemies first, then the allies)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    data = builder_checks()
    if not data:
        return
    wanted = [n for n in os.environ.get("SF_READ_VIEWS", "p2_lane_c_yard,p3_lane_a_plateau,p6_lane_b_backlit,p7_barracks_room").split(",") if n]
    everyone = live_bots()
    for b in everyone:
        freeze(b)
    my_team = p.get_team_byte() if hasattr(p, "get_team_byte") else 0
    enemies = [b for b in everyone if b.get_team_byte() != my_team]
    allies = [b for b in everyone if b not in enemies]
    lineup = (enemies + allies)[:5]
    placed = []
    for v in [v for v in data["raw"].get("views", []) if v["name"] in wanted]:
        x, y, z = v["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=v["yaw"], roll=0.0))
        fx, fy = math.cos(math.radians(v["yaw"])), math.sin(math.radians(v["yaw"]))
        spots = [(1000.0, -220.0), (2000.0, 260.0), (3200.0, -380.0), (4500.0, 150.0), (1500.0, 420.0)]
        if "room" in v["name"]:
            spots = [(420.0, -60.0), (650.0, 120.0)]
        for b, (ahead, side) in zip(lineup, spots):
            bx, by = x + fx * ahead - fy * side, y + fy * ahead + fx * side
            spot = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(bx, by, z + 40.0), None, None, unreal.Vector(250, 250, 400))
            if not spot:
                b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
                continue
            b.set_actor_hidden_in_game(False)
            b.set_actor_location(unreal.Vector(spot.x, spot.y, spot.z + 96.0), False, True)
            b.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=math.degrees(math.atan2(y - spot.y, x - spot.x)), roll=0.0), False)
            placed.append((v["name"], b.get_name(), round(math.hypot(spot.x - x, spot.y - y) / 100.0, 1)))
        for b in everyone:
            if b not in lineup:
                b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
        yield from wait(1.6)
        yield from shot("read_%s" % v["name"])
    measure("readability", placed)


# Lot 25: the AK47 and the AKS are out of the roster, the light machine gun and the pump shotgun of Lot 24 take their places
WEAPONS = [("Assault", 0, "Rifle"), ("Scout", 0, "SMG"), ("Sniper", 0, "SR96"), ("Assault", 1, "LMG"), ("Scout", 1, "Shotgun")]


def respawn_as(class_id, option):
    """The player dies and comes back with the primary weapon `option` of the class"""
    # Lot 24: the third weapon of a class comes at level 7 (shotgun) or 8 (machine gun)
    if option > 0:
        need = 6 if option == 1 else 8
        for obj in unreal.ObjectIterator(unreal.ShooterProgression):
            if "Default__" not in obj.get_name() and obj.get_level() < need:
                obj.test_set_total_xp(unreal.ShooterProgression.get_xp_for_level(need))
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
    pawn().test_set_invulnerable(True)
    return pawn()


def weapon_name(w):
    return w.get_class().get_name().replace("BP_ShooterWeapon_", "").replace("_C", "") if w else "none"


def test_gunfeel():
    """Each weapon fired from the same place at a wall 10 m away: captures at the hip, while firing (slowed down to
    catch the muzzle flash, the tracer and the casing), aiming, aiming and firing, and the wall after the burst. Measures
    per weapon: rounds per minute, climb of the view per shot at the hip and aiming, time to aim. SF_GUNFEEL_ONLY: names
    of the weapons to do (default all); SF_GUNFEEL_SPOT: x,y,yaw of the firing place."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    only = [n for n in os.environ.get("SF_GUNFEEL_ONLY", "").split(",") if n]
    sx, sy, syaw = [float(v) for v in os.environ.get("SF_GUNFEEL_SPOT", "250,-1500,70").split(",")]
    results = {}

    def settle(p):
        for b in live_bots():
            freeze(b)
            b.set_actor_hidden_in_game(True)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
        gz = ground(sx, sy) if HEIGHTS else ground_z(sx, sy)
        p.set_actor_location(unreal.Vector(sx, sy, gz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=syaw, roll=0.0))

    def burst(p, w, seconds, aimed):
        """Fires for `seconds`: rounds used, view climb, time of the burst"""
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=syaw, roll=0.0))
        yield from wait(0.4)
        before = w.get_bullet_count()
        pitch0 = pc().get_control_rotation().pitch
        yaw0 = pc().get_control_rotation().yaw
        manager = pc().player_camera_manager
        fov0 = manager.get_fov_angle()
        widest = 0.0
        t0 = time.time()
        p.do_start_firing()
        peak = 0.0
        while time.time() - t0 < seconds:
            r = pc().get_control_rotation()
            peak = max(peak, ((r.pitch - pitch0 + 180.0) % 360.0) - 180.0)
            widest = max(widest, manager.get_fov_angle() - fov0)
            yield
        p.do_stop_firing()
        elapsed = time.time() - t0
        r = pc().get_control_rotation()
        fired = before - w.get_bullet_count()
        return {"fired": fired, "seconds": round(elapsed, 2), "rpm": round(max(0, fired - 1) * 60.0 / elapsed) if fired > 1 else 0,
                "climb_deg": round(peak, 2), "climb_per_shot_deg": round(peak / max(1, fired), 2),
                "drift_yaw_deg": round(((r.yaw - yaw0 + 180.0) % 360.0) - 180.0, 2), "aimed": aimed,
                "fov_deg": round(fov0, 1), "view_punch_fov_deg": round(widest, 2)}

    todo = [(c, o, n) for (c, o, n) in WEAPONS if not only or n in only] + ([("Assault", 0, "Pistol")] if not only or "Pistol" in only else [])
    for class_id, option, name in todo:
        p = yield from respawn_as(class_id, option)
        settle(p)
        yield from wait(1.2)
        if name == "Pistol":
            p.do_equip_weapon_slot(1)
            yield from wait(1.6)
        w = p.get_current_weapon()
        got = weapon_name(w)
        check("20.4: %s in hand" % name, got == name, got)
        # warm-up shot (the first shot of a weapon hitches: shaders), then reload
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(1.0)
        settle(p)
        yield from wait(0.6)
        yield from shot("gun_%s_1_hip" % name)
        hip = yield from burst(p, w, 1.2 if name not in ("SR96", "Pistol") else 2.6, False)
        yield from wait(0.5)
        # the same burst slowed down five times, captured three times while it fires
        settle(p)
        yield from wait(0.5)
        console("slomo 0.2")
        p.do_start_firing()
        for k in range(3):
            yield from frames(3 + k * 5)
            yield from shot("gun_%s_2_fire%d" % (name, k))
        p.do_stop_firing()
        console("slomo 1.0")
        yield from wait(0.6)
        p.do_reload()
        yield from wait(3.6)
        settle(p)
        # time to aim: from the request to the aimed state
        t0 = time.time()
        p.do_start_aiming()
        yield from wait(0.9)
        yield from shot("gun_%s_3_aim" % name)
        ads = yield from burst(p, w, 1.2 if name not in ("SR96", "Pistol") else 2.6, True)
        console("slomo 0.2")
        p.do_start_firing()
        yield from frames(6)
        yield from shot("gun_%s_4_aimfire" % name)
        p.do_stop_firing()
        console("slomo 1.0")
        p.do_stop_aiming()
        yield from wait(0.5)
        # the wall after the bursts, from 2.5 m
        fx, fy = math.cos(math.radians(syaw)), math.sin(math.radians(syaw))
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        h = trace(eye, unreal.Vector(eye.x + fx * 4000, eye.y + fy * 4000, eye.z))
        if h:
            hit = h[4]
            view_from(unreal.Vector(hit.x - fx * 260 + fy * 60, hit.y - fy * 260 - fx * 60, hit.z + 20), hit)
            yield from wait(0.5)
            yield from shot("gun_%s_5_wall" % name, hide_ui=True)
            view_player()
        # the weapon lags behind a fast turn of the view: captured 0.2 s into a turn of 180 degrees per second
        settle(p)
        yield from wait(0.5)
        t0 = last = time.time()
        taken = False
        while time.time() - t0 < 0.5:
            now = time.time()
            r = pc().get_control_rotation()
            pc().set_control_rotation(unreal.Rotator(pitch=r.pitch, yaw=r.yaw + 180.0 * (now - last), roll=0.0))
            last = now
            if not taken and now - t0 > 0.2:
                console("shot showui")
                log["shots"].append("gun_%s_6_turn" % name)
                save()
                taken = True
            yield
        yield from wait(0.4)
        results[name] = {"hip": hip, "aimed": ads, "wall_m": round((h[4] - eye).length() / 100.0, 1) if h else None}
        check("20.4: %s fires at the hip and aiming" % name, hip["fired"] >= 1 and ads["fired"] >= 1, results[name])
    measure("gunfeel", results)


def aim_at(point):
    """Turns the view of the player to a point of the world"""
    eye = pawn().get_component_by_class(unreal.CameraComponent).get_world_location()
    d = point - eye
    pc().set_control_rotation(unreal.Rotator(pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0))


def test_gunfx():
    """Effects of the shots, with the assault rifle:
    - impacts on the surfaces of the map (covers of the builder: concrete, sandbags, rock, wood, bastion, drums, container,
      tyres, and the ground): the physical material found under the aim, then three captures from the side while a burst
      lands (jet, cloud, holes);
    - a tracer seen from the side and from the shooter's eye (game slowed down twenty times);
    - hit and elimination: marker captured as it appears, sounds counted in the sound log;
    - tails: the sound log tells which tail each shot started, outdoors then in a room, and how many ring at once."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    if not data:
        return
    only = [n for n in os.environ.get("SF_GUNFX_ONLY", "").split(",") if n]
    lib = unreal.StrikeForceAudioTestLibrary
    heard = []
    out = {"impacts": {}}

    def drain():
        # "start|sound|waves|owner|x y z|volume|class": the sound and its volume are kept
        for line in lib.read_sound_log(world()):
            parts = str(line).split("|")
            if len(parts) > 5:
                heard.append((parts[1], parts[5]))

    def hold(seconds):
        t0 = time.time()
        while time.time() - t0 < seconds:
            drain()
            yield

    def until(game_time):
        t0 = time.time()
        while unreal.GameplayStatics.get_time_seconds(world()) < game_time and time.time() - t0 < 6.0:
            drain()
            yield

    def snap(name, ui=False):
        console("shot showui" if ui else "shot")
        log["shots"].append(name)
        save()
        for _ in range(8):
            drain()
            yield

    def count(name, since=0):
        return len([h for h in heard[since:] if name in h[0]])

    def simple_material(a, b):
        """Physical material met by a line on the simple collision, as the sweep of a bullet meets it"""
        hit = unreal.SystemLibrary.line_trace_single(world(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore_list(), unreal.DrawDebugTrace.NONE, True)
        t = hit.to_tuple() if hit else None
        return t[8].get_name() if t and t[8] else "none"

    p = yield from respawn_as("Assault", 0)
    w = p.get_current_weapon()
    for b in live_bots():
        freeze(b)
        b.set_actor_hidden_in_game(True)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    lib.start_sound_log(world())
    yield from hold(0.5)
    sx, sy, syaw = [float(v) for v in os.environ.get("SF_GUNFEEL_SPOT", "250,-1500,70").split(",")]
    movement = p.get_component_by_class(unreal.CharacterMovementComponent)

    def stand(x, y, z=None):
        gz = z if z is not None else (ground(x, y) if HEIGHTS else ground_z(x, y))
        p.set_actor_location(unreal.Vector(x, y, gz + 100), False, True)
        movement.stop_movement_immediately()

    def reload_if_low():
        if w.get_bullet_count() < 12:
            p.do_reload()
            yield from hold(3.4)

    # ---------------------------------------------------------------------------------------------------- impacts
    covers = {c["name"]: c for c in data["raw"].get("covers", [])}
    targets = [("concrete", "A_C2_S"), ("sandbags", "A_C3_S"), ("rock", "A_C4_S"), ("tarpaulin", "A_C5_S"), ("bastion", "A_C6_S"), ("drums", "A_C7_S"),
               ("container", "A_C8_S"), ("tyres", "C_C6_S"), ("ground", "A_C5_S")]
    for label, cover in [t for t in targets if not only or t[0] in only]:
        c = covers.get(cover)
        if not c:
            continue
        cx, cy = c["x"], c["y"]
        cz = ground(cx, cy) if HEIGHTS else ground_z(cx, cy)
        found = None
        for k in range(12):
            a = math.radians(k * 30.0)
            spot = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(cx + 560.0 * math.cos(a), cy + 560.0 * math.sin(a), cz + 40.0), None, None,
                                                                         unreal.Vector(150, 150, 300))
            if not spot:
                continue
            eye = unreal.Vector(spot.x, spot.y, spot.z + 160.0)
            aim = unreal.Vector(cx, cy, cz + 70.0)
            if label == "ground":
                # the ground 4 m from the shooter, away from the cover
                aim = unreal.Vector(spot.x + (spot.x - cx) * 0.7, spot.y + (spot.y - cy) * 0.7, spot.z - 30.0)
            h = trace(eye, eye + (aim - eye) * 1.6)
            if not h or h[3] < 220.0:
                continue
            hit = h[5]
            if label == "ground" and (h[7].z < 0.8 or h[3] > 700.0):
                continue
            if label != "ground" and math.hypot(hit.x - cx, hit.y - cy) > c.get("reach", 160.0) + 80.0:
                continue
            found = (spot, hit, h)
            break
        if not found:
            out["impacts"][label] = "no place to shoot from"
            continue
        spot, hit, h = found
        yield from reload_if_low()
        stand(spot.x, spot.y, spot.z)
        yield from hold(0.5)
        aim_at(hit)
        yield from hold(0.3)
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        h = trace(eye, eye + (hit - eye) * 1.5) or h
        hit = h[5]
        normal = h[7]
        material = h[8].get_name() if h[8] else "none"
        material_simple = simple_material(eye, eye + (hit - eye) * 1.5)
        component = h[10].get_name() if h[10] else "none"
        mark = len(heard)
        dx, dy = hit.x - eye.x, hit.y - eye.y
        n = math.hypot(dx, dy) or 1.0
        dx, dy = dx / n, dy / n
        cam = None
        for side in (1.0, -1.0):
            at = unreal.Vector(hit.x - dy * 230.0 * side - dx * 70.0, hit.y + dx * 230.0 * side - dy * 70.0, hit.z + 55.0)
            if not trace(hit + normal * 12.0, at):
                cam = at
                break
        if cam is None:
            cam = unreal.Vector(hit.x - dx * 200.0, hit.y - dy * 200.0, hit.z + 90.0)
        view_from(cam, unreal.Vector(hit.x, hit.y, hit.z + 12.0))
        yield from hold(0.4)
        before = w.get_bullet_count()
        console("slomo 0.2")
        t0 = unreal.GameplayStatics.get_time_seconds(world())
        p.do_start_firing()
        yield from until(t0 + 0.04)
        yield from snap("fx_%s_a" % label)
        yield from until(t0 + 0.13)
        yield from snap("fx_%s_b" % label)
        yield from until(t0 + 0.31)
        p.do_stop_firing()
        yield from snap("fx_%s_c" % label)
        console("slomo 1.0")
        yield from hold(0.6)
        view_player()
        out["impacts"][label] = {"cover": cover, "physical_material": material_simple, "physical_material_complex": material, "component": component,
                                 "shots": before - w.get_bullet_count(), "distance_m": round(h[3] / 100.0, 1), "normal_up": round(normal.z, 2),
                                 "impact_sounds": sorted(set("%s@%s" % (n, v) for n, v in heard[mark:] if "Impact" in n))}
    wanted = {"concrete": "PM_SF_Concrete", "sandbags": "PM_SF_Dirt", "rock": "PM_SF_Concrete", "tarpaulin": "PM_SF_Soft", "bastion": "PM_SF_Dirt", "drums": "PM_SF_Metal",
              "container": "PM_SF_Metal", "tyres": "PM_SF_Soft", "ground": "PM_SF_Dirt"}
    wrong = {k: v.get("physical_material") if isinstance(v, dict) else v for k, v in out["impacts"].items()
             if not isinstance(v, dict) or v.get("physical_material") != wanted.get(k)}
    if not only:
        check("20.4: each surface of the map answers a bullet with its own impact", not wrong and len(out["impacts"]) >= 8, "%d surfaces, unexpected %s" % (len(out["impacts"]), wrong))

    # ------------------------------------------------------------------------------------------------------ tracer
    if not only or "tracer" in only:
        yield from reload_if_low()
        stand(sx, sy)
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=syaw, roll=0.0))
        yield from hold(0.6)
        eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
        fx, fy = math.cos(math.radians(syaw)), math.sin(math.radians(syaw))
        h = trace(eye, unreal.Vector(eye.x + fx * 6000, eye.y + fy * 6000, eye.z))
        reach = h[3] if h else 1500.0
        out["tracer"] = {"wall_m": round(reach / 100.0, 1)}
        for view, name in (("side", "fx_tracer_side"), ("eye", "fx_tracer_eye")):
            if view == "side":
                middle = unreal.Vector(eye.x + fx * reach * 0.55, eye.y + fy * reach * 0.55, eye.z - 12.0)
                view_from(unreal.Vector(middle.x - fy * 380.0, middle.y + fx * 380.0, middle.z + 30.0), middle)
            else:
                view_player()
            yield from hold(0.4)
            console("slomo 0.05")
            p.do_start_firing()
            t0 = time.time()
            seen = None
            while time.time() - t0 < 5.0 and seen is None:
                drain()
                for bullet in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile):
                    if bullet.is_in_flight():
                        flown = (bullet.get_actor_location() - eye).length()
                        if reach * 0.45 < flown < reach * 0.8:
                            seen = flown
                yield
            p.do_stop_firing()
            if seen is not None:
                yield from snap(name, ui=(view == "eye"))
            console("slomo 1.0")
            out["tracer"][view] = round(seen / 100.0, 1) if seen is not None else None
            yield from hold(0.5)
        view_player()
        check("20.4: a bullet in flight is caught on its way, from the side and from the eye", out["tracer"].get("side") and out["tracer"].get("eye"), out["tracer"])

    # ------------------------------------------------------------------------------------------- hit and elimination
    if not only or "hit" in only:
        yield from reload_if_low()
        stand(sx, sy)
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=syaw, roll=0.0))
        yield from hold(0.5)
        my_team = p.get_team_byte()
        enemies = [b for b in bots() if not b.is_dead() and b.get_team_byte() != my_team]
        fx, fy = math.cos(math.radians(syaw)), math.sin(math.radians(syaw))
        spot = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(sx + fx * 700.0, sy + fy * 700.0, p.get_actor_location().z), None, None,
                                                                     unreal.Vector(200, 200, 400))
        if enemies and spot:
            b = enemies[0]
            b.set_actor_hidden_in_game(False)
            b.set_actor_location(unreal.Vector(spot.x, spot.y, spot.z + 96.0), False, True)
            b.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=syaw + 180.0, roll=0.0), False)
            yield from hold(0.8)
            aim_at(b.get_actor_location() + unreal.Vector(0, 0, 25.0))
            yield from hold(0.3)
            mark = len(heard)
            console("slomo 0.2")
            p.do_start_firing()
            t0 = time.time()
            got_hit = got_kill = False
            while time.time() - t0 < 12.0 and not got_kill:
                drain()
                if not got_hit and count("SW_SF_UI_Hit", mark) > 0:
                    got_hit = True
                    yield from snap("fx_hit_marker", ui=True)
                if b.is_dead():
                    got_kill = True
                    yield from snap("fx_kill_marker", ui=True)
                yield
            p.do_stop_firing()
            console("slomo 1.0")
            yield from hold(1.0)
            out["hit"] = {"hit_sounds": count("SW_SF_UI_Hit", mark), "kill_sounds": count("SW_SF_UI_Kill", mark), "headshot_sounds": count("SW_SF_UI_Headshot", mark),
                          "bot_dead": bool(b.is_dead())}
            check("20.4: every hit ticks and the elimination has its own sound", out["hit"]["bot_dead"] and out["hit"]["kill_sounds"] == 1
                  and out["hit"]["hit_sounds"] + out["hit"]["headshot_sounds"] >= 3, out["hit"])
        else:
            check("20.4: every hit ticks and the elimination has its own sound", False, "no enemy bot or no place for it")

    # ------------------------------------------------------------------------------------------------------- tails
    if not only or "tails" in only:
        tails = {}
        room = next((v for v in data["raw"].get("views", []) if v["name"] == "p7_barracks_room"), None)
        places = [("outdoors", sx, sy, None, syaw)] + ([("room", room["p"][0], room["p"][1], room["p"][2], room["yaw"])] if room else [])
        for place, x, y, z, yaw in places:
            yield from reload_if_low()
            stand(x, y, z)
            pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
            yield from hold(1.2)
            mark = len(heard)
            before = w.get_bullet_count()
            p.do_start_firing()
            yield from hold(0.45)
            p.do_stop_firing()
            yield from hold(0.25)
            # the count is made on the audio thread and read a frame later: asked twice
            lib.count_active_sounds(world(), "SCUE_Tail")
            yield from hold(0.1)
            ringing = lib.count_active_sounds(world(), "SCUE_Tail")
            yield from hold(0.8)
            tails[place] = {"shots": before - w.get_bullet_count(), "outdoor_tails": count("SCUE_Tail_Outdoor", mark), "indoor_tails": count("SCUE_Tail_Indoor", mark),
                            "indoors": bool(w.was_last_shot_indoors()), "ringing_after_burst": ringing}
        out["tails"] = tails
        o, r = tails.get("outdoors", {}), tails.get("room", {})
        check("20.4: a shot in the open rings with the outdoor tail, one tail left after the burst", o.get("shots", 0) >= 3 and o.get("outdoor_tails", 0) >= o.get("shots", 9) - 1
              and o.get("indoor_tails") == 0 and not o.get("indoors") and o.get("ringing_after_burst", 9) == 1, o)
        # a tail cut by the next shot before its first sound is not in the sound log: one of a burst may be missing
        check("20.4: a shot in a room rings with the indoor tail, one tail left after the burst", r.get("shots", 0) >= 3 and r.get("indoor_tails", 0) >= r.get("shots", 9) - 1
              and r.get("outdoor_tails") == 0 and r.get("indoors") and r.get("ringing_after_burst") == 1, r)
    measure("gunfx", out)


def test_states():
    """The player seen from his own eyes in each state, one capture each, from a first person view of the builder with a
    clear run ahead (SF_STATES_VIEW, default p1_lane_b_from_base): idle, walk, sprint, slide, jump, landing, crouch,
    crouched walk, aim, aimed walk, reload (two moments), weapon switch, pistol. The speed and the height of the eye are
    noted at each capture. SF_STATES_CLASS and SF_STATES_OPTION choose the weapon (default Assault, 0)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    if not data:
        return
    wanted = os.environ.get("SF_STATES_VIEW", "p1_lane_b_from_base")
    view = next((v for v in data["raw"].get("views", []) if v["name"] == wanted), None)
    if not view:
        check("20.5: a place to capture the states of the player", False, wanted)
        return
    p = yield from respawn_as(os.environ.get("SF_STATES_CLASS", "Assault"), int(os.environ.get("SF_STATES_OPTION", "0")))
    for b in live_bots():
        freeze(b)
        b.set_actor_hidden_in_game(True)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    x, y, z = view["p"]
    yaw = view["yaw"]
    forward = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
    movement = p.get_component_by_class(unreal.CharacterMovementComponent)
    camera = p.get_component_by_class(unreal.CameraComponent)
    w = p.get_current_weapon()
    seen = {}

    def home():
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        movement.stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=-3.0, yaw=yaw, roll=0.0))

    def act(seconds, name=None, at=0.0, push=1.0, each=None):
        """Runs for `seconds`, pushing the player forward on every frame; captures `name` after `at` seconds"""
        t0 = time.time()
        taken = name is None
        while time.time() - t0 < seconds:
            if push:
                p.add_movement_input(forward, push, False)
            if each:
                each()
            if not taken and time.time() - t0 >= at:
                console("shot showui")
                log["shots"].append(name)
                save()
                v = p.get_velocity()
                seen[name] = {"speed": round(math.hypot(v.x, v.y)), "eye_cm": round(camera.get_world_location().z - (p.get_actor_location().z - p.get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_half_height())),
                              "falling": bool(movement.is_falling()), "fov": round(pc().player_camera_manager.get_fov_angle(), 1)}
                taken = True
            yield

    home()
    yield from wait(2.0)
    # the same idle view without the fill light of the arms, for comparison
    fill = p.get_component_by_class(unreal.PointLightComponent)
    if fill:
        fill.set_visibility(False)
        yield from act(0.6, "state_00_idle_no_fill", 0.3, push=0.0)
        fill.set_visibility(True)
        yield from wait(0.3)
    yield from act(0.6, "state_01_idle", 0.3, push=0.0)
    yield from act(1.3, "state_02_walk", 0.9)
    home()
    yield from wait(0.8)
    p.do_start_sprint()
    yield from act(1.5, "state_03_sprint", 1.1)
    p.do_slide()
    yield from act(0.7, "state_04_slide", 0.25)
    p.do_stop_sprint()
    home()
    yield from wait(1.0)
    # jump on the spot: in the air, then the frame after the feet touch the ground again
    p.jump()
    yield from act(0.45, "state_05_jump", 0.25, push=0.0)
    t0 = time.time()
    while movement.is_falling() and time.time() - t0 < 2.0:
        yield
    yield from act(0.4, "state_06_land", 0.03, push=0.0)
    yield from wait(0.6)
    p.do_toggle_crouch()
    yield from act(1.0, "state_07_crouch", 0.7, push=0.0)
    yield from act(1.2, "state_08_crouch_walk", 0.8)
    p.do_toggle_crouch()
    home()
    yield from wait(0.9)
    p.do_start_aiming()
    yield from act(0.9, "state_09_aim", 0.6, push=0.0)
    yield from act(1.2, "state_10_aim_walk", 0.8)
    p.do_stop_aiming()
    home()
    yield from wait(0.8)
    # reload: a few rounds fired first, then two moments of the reload
    p.do_start_firing()
    yield from wait(0.35)
    p.do_stop_firing()
    yield from wait(0.4)
    p.do_reload()
    yield from act(0.9, "state_11_reload_a", 0.6, push=0.0)
    yield from act(1.2, "state_12_reload_b", 0.8, push=0.0)
    yield from wait(1.8)
    p.do_equip_weapon_slot(1)
    yield from act(0.5, "state_13_switch", 0.22, push=0.0)
    yield from act(1.4, "state_14_pistol", 1.0, push=0.0)
    p.do_start_sprint()
    yield from act(1.4, "state_15_pistol_sprint", 1.0)
    p.do_stop_sprint()
    yield from wait(0.5)
    measure("states", seen)
    check("20.5: the player reaches each state (sprint, slide, jump, crouch)", seen.get("state_03_sprint", {}).get("speed", 0) > 700 and seen.get("state_05_jump", {}).get("falling")
          and seen.get("state_07_crouch", {}).get("eye_cm", 999) < 125 and seen.get("state_02_walk", {}).get("speed", 0) > 200, seen)


def test_hud():
    """The HUD in a fight, one capture each: the player under fire from an enemy on his side (direction of the damage, health
    going down), firing back (hit marker), the elimination (marker, notification, kill feed), the magazine nearly empty, the
    reload. The compass is read at four headings: looking along +X it must say 90 (east), along +Y 180, -X 270, -Y 0 (north).
    Needs a team match with at least one enemy bot."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = yield from respawn_as("Assault", 0)
    w = p.get_current_weapon()
    sx, sy, syaw = [float(v) for v in os.environ.get("SF_GUNFEEL_SPOT", "250,-1500,70").split(",")]
    movement = p.get_component_by_class(unreal.CharacterMovementComponent)
    my_team = p.get_team_byte()
    enemies = [b for b in bots() if not b.is_dead() and b.get_team_byte() != my_team]
    if not enemies:
        check("20.7: an enemy bot for the HUD captures", False, "none")
        return
    enemy = enemies[0]
    for b in live_bots():
        if b != enemy:
            freeze(b)
            b.set_actor_hidden_in_game(True)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    gz = ground(sx, sy) if HEIGHTS else ground_z(sx, sy)
    p.set_actor_location(unreal.Vector(sx, sy, gz + 100), False, True)
    movement.stop_movement_immediately()
    pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=syaw, roll=0.0))
    out = {}

    def snap(name):
        console("shot showui")
        log["shots"].append(name)
        save()
        yield from frames(8)

    # compass: the heading shown at four yaws
    hud = pc().get_match_hud() if hasattr(pc(), "get_match_hud") else None
    headings = {}
    for yaw in (0.0, 90.0, 180.0, -90.0):
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
        yield from frames(4)
        headings[str(int(yaw))] = round(hud.get_compass_heading(), 1) if hud else None
    out["compass"] = headings
    check("20.7: the compass reads east along +X, north along -Y and turns with the view", headings == {"0": 90.0, "90": 180.0, "180": 270.0, "-90": 0.0}, headings)
    pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=syaw, roll=0.0))
    yield from wait(0.5)
    yield from snap("hud_0_idle")

    # 1. under fire: the enemy is put 11 m away on the left of the player, free to act; the player can be hurt
    a = math.radians(syaw + 75.0)
    spot = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(sx + 1100.0 * math.cos(a), sy + 1100.0 * math.sin(a), gz + 40.0), None, None,
                                                                 unreal.Vector(300, 300, 400))
    if spot:
        enemy.set_actor_location(unreal.Vector(spot.x, spot.y, spot.z + 96.0), False, True)
        # it faces the player: a bot sees in front of it only
        facing = unreal.Rotator(pitch=0.0, yaw=math.degrees(math.atan2(sy - spot.y, sx - spot.x)), roll=0.0)
        enemy.set_actor_rotation(facing, False)
        if enemy.get_controller():
            enemy.get_controller().stop_movement()
            enemy.get_controller().set_control_rotation(facing)
    hp0 = p.get_current_hp()
    p.test_set_invulnerable(False)
    t0 = time.time()
    while time.time() - t0 < 12.0 and p.get_current_hp() > hp0 - 25.0 and not p.is_dead():
        yield
    out["under_fire"] = {"hp_before": round(hp0), "hp": round(p.get_current_hp()), "seconds": round(time.time() - t0, 1)}
    yield from snap("hud_1_under_fire")
    p.test_set_invulnerable(True)
    check("20.7: the player is hit for the capture under fire", out["under_fire"]["hp"] < hp0 and not p.is_dead(), out["under_fire"])

    # 2 and 3. firing back, to the elimination
    freeze(enemy)
    aim_at(enemy.get_actor_location() + unreal.Vector(0, 0, 25.0))
    yield from wait(0.4)
    console("slomo 0.25")
    p.do_start_firing()
    t0 = time.time()
    hit_shot = False
    before = w.get_bullet_count()
    while time.time() - t0 < 14.0 and not enemy.is_dead():
        aim_at(enemy.get_actor_location() + unreal.Vector(0, 0, 25.0))
        if not hit_shot and before - w.get_bullet_count() >= 2:
            hit_shot = True
            yield from snap("hud_2_hit")
        yield
    yield from snap("hud_3_elimination")
    p.do_stop_firing()
    console("slomo 1.0")
    out["enemy_dead"] = bool(enemy.is_dead())
    yield from wait(1.2)
    yield from snap("hud_4_after_elimination")

    # 4 and 5. magazine nearly empty, then the reload
    pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=syaw, roll=0.0))
    p.do_start_firing()
    t0 = time.time()
    while time.time() - t0 < 6.0 and w.get_bullet_count() > 5:
        yield
    p.do_stop_firing()
    yield from wait(0.5)
    out["bullets_left"] = w.get_bullet_count()
    yield from snap("hud_5_low_ammo")
    p.do_reload()
    yield from wait(0.9)
    yield from snap("hud_6_reload")
    yield from wait(2.5)
    measure("hud", out)
    check("20.7: the enemy is eliminated for the captures", out["enemy_dead"], out)


def test_weaponview():
    """The weapon on screen, one weapon after the other (SF_WV_ONLY: names, default all): at the hip in the sun, aiming,
    sprinting, two moments of the reload, at the hip in a room and at the hip against the light. The places are first person
    views of the builder (SF_WV_SUN, SF_WV_ROOM, SF_WV_BACKLIT). The fields of view of the scene and of the first person
    primitives are noted for each weapon."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    if not data:
        return
    views = {v["name"]: v for v in data["raw"].get("views", [])}
    sun = views.get(os.environ.get("SF_WV_SUN", "p1_lane_b_from_base"))
    room = views.get(os.environ.get("SF_WV_ROOM", "p7_barracks_room"))
    backlit = views.get(os.environ.get("SF_WV_BACKLIT", "p6_lane_b_backlit"))
    only = [n for n in os.environ.get("SF_WV_ONLY", "").split(",") if n]
    seen = {}

    def clear_bots():
        for b in live_bots():
            freeze(b)
            b.set_actor_hidden_in_game(True)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)

    def go(p, v, pitch=None):
        x, y, z = v["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=v["pitch"] if pitch is None else pitch, yaw=v["yaw"], roll=0.0))

    def snap(name):
        console("shot showui")
        log["shots"].append(name)
        save()
        yield from frames(8)

    todo = [(c, o, n) for (c, o, n) in WEAPONS if not only or n in only] + ([("Assault", 0, "Pistol")] if not only or "Pistol" in only else [])
    for class_id, option, name in todo:
        p = yield from respawn_as(class_id, option)
        clear_bots()
        go(p, sun)
        yield from wait(1.0)
        if name == "Pistol":
            p.do_equip_weapon_slot(1)
            yield from wait(1.8)
        w = p.get_current_weapon()
        camera = p.get_component_by_class(unreal.CameraComponent)
        got = weapon_name(w)
        check("21.1: %s in hand" % name, got == name, got)
        # warm-up shot (the first shot of a weapon hitches), then back in place
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(1.2)
        go(p, sun)
        yield from wait(1.0)
        info = {"scene_fov": round(pc().player_camera_manager.get_fov_angle(), 1), "meshes": []}
        for c in w.get_components_by_class(unreal.MeshComponent):
            asset = c.get_editor_property("skeletal_mesh_asset") if isinstance(c, unreal.SkeletalMeshComponent) else (c.static_mesh if isinstance(c, unreal.StaticMeshComponent) else None)
            info["meshes"].append({"component": c.get_name(), "mesh": asset.get_name() if asset else None, "visible": bool(c.is_visible()),
                                   "socket": str(c.get_attach_socket_name()), "materials": [m.get_name() if m else None for m in c.get_materials()]})
        for key in ("first_person_field_of_view", "first_person_scale", "enable_first_person_field_of_view"):
            try:
                info[key] = camera.get_editor_property(key)
            except Exception as error:
                info[key] = "unreadable"
        yield from snap("wv_%s_1_hip_sun" % name)
        # looking 12 degrees down: more of the weapon and of the arms comes into view
        go(p, sun, pitch=-12.0)
        yield from wait(0.5)
        yield from snap("wv_%s_2_hip_down" % name)
        go(p, sun)
        p.do_start_aiming()
        yield from wait(0.9)
        info["aim_fov"] = round(pc().player_camera_manager.get_fov_angle(), 1)
        yield from snap("wv_%s_3_ads" % name)
        p.do_stop_aiming()
        yield from wait(0.6)
        # sprint along the view, captured after 1.1 s
        yaw = sun["yaw"]
        forward = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
        p.do_start_sprint()
        t0 = time.time()
        taken = False
        while time.time() - t0 < 1.5:
            p.add_movement_input(forward, 1.0, False)
            if not taken and time.time() - t0 >= 1.1:
                console("shot showui")
                log["shots"].append("wv_%s_4_sprint" % name)
                save()
                taken = True
            yield
        p.do_stop_sprint()
        go(p, sun)
        yield from wait(0.9)
        # reload after a few rounds, two moments
        p.do_start_firing()
        yield from wait(0.35)
        p.do_stop_firing()
        yield from wait(0.5)
        go(p, sun)
        p.do_reload()
        yield from wait(0.6)
        yield from snap("wv_%s_5_reload_a" % name)
        yield from wait(0.7)
        yield from snap("wv_%s_6_reload_b" % name)
        yield from wait(2.6)
        if room:
            go(p, room)
            yield from wait(1.2)
            yield from snap("wv_%s_7_hip_room" % name)
        if backlit:
            go(p, backlit)
            yield from wait(1.2)
            yield from snap("wv_%s_8_hip_backlit" % name)
        seen[name] = info
    measure("weaponview", seen)


def test_weaponsheet():
    """Lot 22, the sheet of each weapon (SF_WV_ONLY: names, default all): with its attachments mounted, at the hip, aiming,
    in the middle of its reload and at two moments of its inspection; then at the hip and aiming without them. The place is
    the first person view SF_WV_SUN of the builder."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    if not data:
        return
    views = {v["name"]: v for v in data["raw"].get("views", [])}
    sun = views.get(os.environ.get("SF_WV_SUN", "p1_lane_b_from_base"))
    only = [n for n in os.environ.get("SF_WV_ONLY", "").split(",") if n]
    prog = progression()
    prog.test_set_total_xp(unreal.ShooterProgression.get_xp_for_level(8))
    names = ("Grip", "Suppressor", "Sight")
    seen = {}

    def clear_bots():
        for b in live_bots():
            freeze(b)
            b.set_actor_hidden_in_game(True)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)

    def go(p):
        x, y, z = sun["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=sun["pitch"], yaw=sun["yaw"], roll=0.0))

    todo = [(c, o, n) for (c, o, n) in WEAPONS if not only or n in only] + ([("Assault", 0, "Pistol")] if not only or "Pistol" in only else [])
    for class_id, option, name in todo:
        seen[name] = {}
        for dressed in ((True,) if name == "Pistol" else (True, False)):
            if name != "Pistol":
                for a in names:
                    prog.set_attachment_mounted(name, a, dressed)
            p = yield from respawn_as(class_id, option)
            clear_bots()
            go(p)
            yield from wait(1.0)
            if name == "Pistol":
                p.do_equip_weapon_slot(1)
                yield from wait(1.8)
            w = p.get_current_weapon()
            tag = "with" if dressed else "without"
            row = {"weapon": weapon_name(w), "meshes": w.describe_attachment_meshes(), "handling": w.describe_handling()}
            # warm-up shot (the first shot of a weapon hitches), then back in place
            p.do_start_firing()
            yield from frames(2)
            p.do_stop_firing()
            yield from wait(1.2)
            go(p)
            yield from wait(1.0)
            yield from shot("ws_%s_%s_1_hip" % (name, tag))
            p.do_start_aiming()
            yield from wait(0.9)
            row["aim_fov"] = round(pc().player_camera_manager.get_fov_angle(), 1)
            yield from shot("ws_%s_%s_2_ads" % (name, tag))
            p.do_stop_aiming()
            yield from wait(0.7)
            if dressed:
                p.do_start_firing()
                yield from wait(0.3)
                p.do_stop_firing()
                yield from wait(0.5)
                go(p)
                p.do_reload()
                # Lot 24: the shell in the left hand at the loading port, the box of the machine gun in the hand
                yield from wait({"Shotgun": 0.68, "LMG": 1.75}.get(name, 0.9))
                yield from shot("ws_%s_%s_3_reload" % (name, tag))
                yield from wait({"LMG": 3.6}.get(name, 3.2))
                go(p)
                p.do_inspect()
                yield from wait(1.0)
                row["inspecting"] = bool(p.is_inspecting_weapon())
                yield from shot("ws_%s_%s_4_inspect_a" % (name, tag))
                yield from wait(1.25)
                yield from shot("ws_%s_%s_5_inspect_b" % (name, tag))
                yield from wait(1.6)
                row["inspect_over"] = not p.is_inspecting_weapon()
            seen[name][tag] = row
        if name != "Pistol":
            for a in names:
                prog.set_attachment_mounted(name, a, True)
    measure("weaponsheet", seen)
    primary = [n for n in seen if n != "Pistol"]
    # Lot 24: no grip on the pump shotgun (the left hand works the pump)
    ok_with = [n for n in primary if ("grip" in seen[n]["with"]["meshes"] or n == "Shotgun") and "suppressor" in seen[n]["with"]["meshes"]]
    check("22.3: grip and suppressor are on every primary weapon that mounts them (in play, first person)", len(ok_with) == len(primary) and len(primary) > 0,
          {n: seen[n]["with"]["meshes"] for n in primary})
    sights = [n for n in primary if "sight" in seen[n]["with"]["meshes"]]
    # the weapons with their own optic take no reflex sight: the scope of the SR96, the holographic sight of the rifle
    own = ("SR96", "Rifle")
    check("22.3: the reflex sight is on the weapons without their own optic", len(sights) >= len([n for n in primary if n not in own]) and not [n for n in own if n in sights], sights)
    check("22.3: taken off, no attachment is left on the weapon", all(seen[n]["without"]["meshes"] == "" for n in primary), {n: seen[n]["without"]["meshes"] for n in primary})
    check("22.3: every weapon can be inspected, and the inspection ends by itself", all(r["with"].get("inspecting") and r["with"].get("inspect_over") for r in seen.values()),
          {n: [r["with"].get("inspecting"), r["with"].get("inspect_over")] for n, r in seen.items()})


def fp_weapon_mesh(w):
    for c in w.get_components_by_class(unreal.SkeletalMeshComponent):
        if c.get_name().startswith("First Person"):
            return c
    return None


def in_view(camera, point):
    """A point of the world in the space of the camera: x forward, y right, z up (cm)"""
    v = unreal.MathLibrary.inverse_transform_location(camera.get_world_transform(), point)
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def on_screen(view_point, fov, aspect=16.0 / 9.0):
    """Place on the screen (0 to 1, from the top left) of a point of the first person primitives drawn with `fov`"""
    x, y, z = view_point
    if x <= 1.0:
        return None
    t = math.tan(math.radians(fov) * 0.5)
    return [round(0.5 + (y / x) / (2.0 * t), 3), round(0.5 - (z / x) * aspect / (2.0 * t), 3)]


def test_wvtune():
    """Hip poses of the weapons compared in one session. SF_WVT_SET is a JSON file, {weapon: [{"name", "fov", "loc" [forward,
    right, up in cm], "rot" [pitch, yaw, roll]}, ...]}. For each weapon the place of the weapon in the view is measured first
    (grip, muzzle, hands, in camera space and on screen), then each pose is applied and captured from the sun view of the
    builder, looking level and (SF_WVT_DOWN=1) 12 degrees down."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    if not data:
        return
    views = {v["name"]: v for v in data["raw"].get("views", [])}
    sun = views.get(os.environ.get("SF_WV_SUN", "p1_lane_b_from_base"))
    sets = json.load(open(os.environ["SF_WVT_SET"], encoding="utf-8"))
    down = os.environ.get("SF_WVT_DOWN", "") == "1"
    out = {}

    def go(p, pitch=None):
        x, y, z = sun["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=sun["pitch"] if pitch is None else pitch, yaw=sun["yaw"], roll=0.0))

    def snap(name):
        console("shot showui")
        log["shots"].append(name)
        save()
        yield from frames(8)

    def where(p, w, camera, fov):
        mesh = fp_weapon_mesh(w)
        arms = [c for c in p.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().startswith("First Person")]
        got = {}
        if mesh:
            got["grip"] = in_view(camera, mesh.get_world_location())
            for name in ("Muzzle", "muzzle", "MuzzleFlash", "Muzzle_Socket"):
                if mesh.does_socket_exist(name):
                    got["muzzle"] = in_view(camera, mesh.get_socket_location(name))
                    break
            got["sockets"] = [str(n) for n in mesh.get_all_socket_names()][:40]
            origin, extent = unreal.SystemLibrary.get_component_bounds(mesh)[:2]
            got["bounds_center"] = in_view(camera, origin)
            got["bounds_extent"] = [round(extent.x, 1), round(extent.y, 1), round(extent.z, 1)]
        if arms:
            for bone in ("hand_r", "hand_l", "lowerarm_r", "lowerarm_l", "upperarm_r", "upperarm_l", "clavicle_r", "clavicle_l", "head", "spine_05"):
                got[bone] = in_view(camera, arms[0].get_socket_location(bone))
        got["screen"] = {k: on_screen(v, fov) for k, v in got.items() if k in ("grip", "muzzle", "hand_r", "hand_l")}
        return got

    for name, poses in sets.items():
        entry = next(((c, o, n) for (c, o, n) in WEAPONS if n == name), ("Assault", 0, "Pistol") if name == "Pistol" else None)
        if not entry:
            continue
        p = yield from respawn_as(entry[0], entry[1])
        for b in live_bots():
            freeze(b)
            b.set_actor_hidden_in_game(True)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
        go(p)
        yield from wait(1.0)
        if name == "Pistol":
            p.do_equip_weapon_slot(1)
            yield from wait(1.8)
        w = p.get_current_weapon()
        camera = p.get_component_by_class(unreal.CameraComponent)
        feel = p.get_component_by_class(unreal.ShooterWeaponFeelComponent)
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(1.2)
        go(p)
        yield from wait(1.0)
        fov0 = camera.get_editor_property("first_person_field_of_view")
        res = {"fov": fov0, "poses": {}}
        feel.test_set_hip_pose(True, unreal.Vector(0, 0, 0), unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), 1.0)
        yield from wait(0.5)
        res["rest"] = where(p, w, camera, fov0)
        for pose in poses:
            fov = float(pose.get("fov", fov0))
            camera.set_editor_property("first_person_field_of_view", fov)
            loc = pose.get("loc", [0, 0, 0])
            rot = pose.get("rot", [0, 0, 0])
            feel.test_set_hip_pose(True, unreal.Vector(loc[0], loc[1], loc[2]), unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]), float(pose.get("sprint_share", 1.0)))
            go(p)
            yield from wait(0.7)
            res["poses"][pose["name"]] = where(p, w, camera, fov)
            yield from snap("wvt_%s_%s" % (name, pose["name"]))
            if down:
                go(p, pitch=-12.0)
                yield from wait(0.5)
                yield from snap("wvt_%s_%s_down" % (name, pose["name"]))
        feel.test_set_hip_pose(False, unreal.Vector(0, 0, 0), unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), 1.0)
        camera.set_editor_property("first_person_field_of_view", fov0)
        out[name] = res
        measure("wvtune", out)


def test_wvexp():
    """Variants of the first person view compared on the same actions. SF_WVX_SET is a JSON file, {weapon: [{"name",
    "neck" (true hides the neck and the head of the arms mesh), "cutout" (radius of the head cutout of the arms materials),
    "loc", "rot", "sprint_share" (hip pose given by the test instead of the one of the weapon), "fov"}, ...]}. Each variant
    is captured at the hip, sprinting and at two moments of the reload (SF_WVX_SHOTS: hip,sprint,reload,ads)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    if not data:
        return
    views = {v["name"]: v for v in data["raw"].get("views", [])}
    sun = views.get(os.environ.get("SF_WV_SUN", "p1_lane_b_from_base"))
    sets = json.load(open(os.environ["SF_WVX_SET"], encoding="utf-8"))
    wanted = [n for n in os.environ.get("SF_WVX_SHOTS", "hip,sprint,reload").split(",") if n]

    def go(p):
        x, y, z = sun["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=sun["pitch"], yaw=sun["yaw"], roll=0.0))

    def snap(name):
        console("shot showui")
        log["shots"].append(name)
        save()
        yield from frames(8)

    for name, variants in sets.items():
        entry = next(((c, o, n) for (c, o, n) in WEAPONS if n == name), ("Assault", 0, "Pistol") if name == "Pistol" else None)
        if not entry:
            continue
        p = yield from respawn_as(entry[0], entry[1])
        for b in live_bots():
            freeze(b)
            b.set_actor_hidden_in_game(True)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
        go(p)
        yield from wait(1.0)
        if name == "Pistol":
            p.do_equip_weapon_slot(1)
            yield from wait(1.8)
        w = p.get_current_weapon()
        camera = p.get_component_by_class(unreal.CameraComponent)
        feel = p.get_component_by_class(unreal.ShooterWeaponFeelComponent)
        arms = [c for c in p.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().startswith("First Person")][0]
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(1.2)
        fov0 = camera.get_editor_property("first_person_field_of_view")
        dynamic = None
        for variant in variants:
            tag = "wvx_%s_%s" % (name, variant["name"])
            if variant.get("neck"):
                arms.hide_bone_by_name("neck_01", unreal.PhysBodyOp.PBO_NONE)
            else:
                arms.un_hide_bone_by_name("neck_01")
            if variant.get("cutout") is not None:
                if dynamic is None:
                    dynamic = [arms.create_dynamic_material_instance(i) for i in range(arms.get_num_materials())]
                for m in dynamic:
                    if m:
                        m.set_scalar_parameter_value("Head Cutout", float(variant["cutout"]))
            camera.set_editor_property("first_person_field_of_view", float(variant.get("fov", fov0)))
            if "loc" in variant:
                loc, rot = variant["loc"], variant.get("rot", [0, 0, 0])
                feel.test_set_hip_pose(True, unreal.Vector(loc[0], loc[1], loc[2]), unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]), float(variant.get("sprint_share", 1.0)))
            else:
                feel.test_set_hip_pose(False, unreal.Vector(0, 0, 0), unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), 1.0)
            go(p)
            yield from wait(0.8)
            if "hip" in wanted:
                yield from snap(tag + "_1_hip")
            if "ads" in wanted:
                p.do_start_aiming()
                yield from wait(0.9)
                yield from snap(tag + "_2_ads")
                p.do_stop_aiming()
                yield from wait(0.6)
            if "sprint" in wanted:
                yaw = sun["yaw"]
                forward = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
                p.do_start_sprint()
                t0 = time.time()
                taken = False
                while time.time() - t0 < 1.5:
                    p.add_movement_input(forward, 1.0, False)
                    if not taken and time.time() - t0 >= 1.1:
                        console("shot showui")
                        log["shots"].append(tag + "_3_sprint")
                        save()
                        taken = True
                    yield
                p.do_stop_sprint()
                go(p)
                yield from wait(0.9)
            if "reload" in wanted:
                p.do_start_firing()
                yield from wait(0.35)
                p.do_stop_firing()
                yield from wait(0.5)
                go(p)
                p.do_reload()
                yield from wait(0.6)
                yield from snap(tag + "_4_reload_a")
                yield from wait(0.7)
                yield from snap(tag + "_5_reload_b")
                yield from wait(2.8)
        feel.test_set_hip_pose(False, unreal.Vector(0, 0, 0), unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), 1.0)
        camera.set_editor_property("first_person_field_of_view", fov0)


def test_wvlook():
    """Lights and materials of the first person weapon compared in one session. SF_WVL_SET is a JSON file, {weapon: [{"name",
    "lights" [fill, key, rim] in candelas, "key" {"loc", "aim", "width", "height"}, "rim" {"loc", "radius"}, "fill" {"loc"},
    "mats" {parameter: value} given to every material of the weapon and of its parts, "arms" {parameter: value or [r, g, b]}
    given to the materials of the arms, "console" [commands], "fp_cast_shadow" (shadows cast by the arms and the weapon)}, ...]}. Each variant is captured at the hip from the places of SF_WVL_VIEWS (first
    person views of the builder, default sun, room and against the light)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    if not data:
        return
    views = {v["name"]: v for v in data["raw"].get("views", [])}
    places = [views[n] for n in os.environ.get("SF_WVL_VIEWS", "p1_lane_b_from_base,p7_barracks_room,p6_lane_b_backlit").split(",") if n in views]
    sets = json.load(open(os.environ["SF_WVL_SET"], encoding="utf-8"))
    out = {}

    def go(p, v):
        x, y, z = v["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=v["pitch"], yaw=v["yaw"], roll=0.0))

    def snap(name):
        console("shot showui")
        log["shots"].append(name)
        save()
        yield from frames(8)

    def aim_rotation(a, b):
        d = unreal.Vector(b[0] - a[0], b[1] - a[1], b[2] - a[2])
        return unreal.Rotator(pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), yaw=math.degrees(math.atan2(d.y, d.x)), roll=0.0)

    def set_params(materials, values):
        for m in materials:
            if not m:
                continue
            for key, value in values.items():
                if isinstance(value, (list, tuple)):
                    m.set_vector_parameter_value(key, unreal.LinearColor(value[0], value[1], value[2], 1.0))
                else:
                    m.set_scalar_parameter_value(key, float(value))

    for name, variants in sets.items():
        entry = next(((c, o, n) for (c, o, n) in WEAPONS if n == name), ("Assault", 0, "Pistol") if name == "Pistol" else None)
        if not entry:
            continue
        p = yield from respawn_as(entry[0], entry[1])
        for b in live_bots():
            freeze(b)
            b.set_actor_hidden_in_game(True)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
        go(p, places[0])
        yield from wait(1.0)
        if name == "Pistol":
            p.do_equip_weapon_slot(1)
            yield from wait(1.8)
        w = p.get_current_weapon()
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(1.2)
        key = next(iter(p.get_components_by_class(unreal.RectLightComponent)), None)
        points = {c.get_name(): c for c in p.get_components_by_class(unreal.PointLightComponent)}
        fill, rim = points.get("Arms Fill Light"), points.get("Arms Rim Light")
        base = {"fill": fill.intensity if fill else None, "key": key.intensity if key else None, "rim": rim.intensity if rim else None}
        weapon_meshes = [c for c in w.get_components_by_class(unreal.MeshComponent) if not c.get_name().startswith("Third")]
        weapon_materials = None
        arms = [c for c in p.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().startswith("First Person")][0]
        arms_materials = None
        for variant in variants:
            tag = "wvl_%s_%s" % (name, variant["name"])
            if "lights" in variant:
                p.test_set_weapon_lights(*[float(v) for v in variant["lights"]])
            if key and "key" in variant:
                k = variant["key"]
                if "loc" in k:
                    key.set_relative_location(unreal.Vector(*k["loc"]), False, False)
                    key.set_relative_rotation(aim_rotation(k["loc"], k.get("aim", [38, 8, -18])), False, False)
                if "width" in k:
                    key.set_source_width(float(k["width"]))
                if "height" in k:
                    key.set_source_height(float(k["height"]))
            if rim and "rim" in variant:
                r = variant["rim"]
                if "loc" in r:
                    rim.set_relative_location(unreal.Vector(*r["loc"]), False, False)
                if "radius" in r:
                    rim.set_source_radius(float(r["radius"]))
            if fill and "fill" in variant and "loc" in variant["fill"]:
                fill.set_relative_location(unreal.Vector(*variant["fill"]["loc"]), False, False)
            if "mats" in variant:
                if weapon_materials is None:
                    weapon_materials = [c.create_dynamic_material_instance(i) for c in weapon_meshes for i in range(c.get_num_materials())]
                set_params(weapon_materials, variant["mats"])
            if "arms" in variant:
                if arms_materials is None:
                    arms_materials = [arms.create_dynamic_material_instance(i) for i in range(arms.get_num_materials())]
                set_params(arms_materials, variant["arms"])
            for command in variant.get("console", []):
                console(command)
            if "fp_cast_shadow" in variant:
                for c in weapon_meshes + [arms]:
                    c.set_cast_shadow(bool(variant["fp_cast_shadow"]))
            if "tp_cast_shadow" in variant:
                # the body and the weapon seen by the others, which cast the shadow of the player
                others = [c for c in list(p.get_components_by_class(unreal.MeshComponent)) + list(w.get_components_by_class(unreal.MeshComponent))
                          if c != arms and c not in weapon_meshes]
                for c in others:
                    c.set_cast_shadow(bool(variant["tp_cast_shadow"]))
            for index, v in enumerate(places):
                go(p, v)
                yield from wait(1.6)
                yield from snap("%s_%d_%s" % (tag, index, v["name"].split("_", 1)[0]))
            out[tag] = {"scale_at_last_place": round(p.get_weapon_light_scale(), 2)}
        out[name] = {"base": base, "weapon_meshes": [c.get_name() for c in weapon_meshes]}
        measure("wvlook", out)


def test_lookshots():
    """The grade of the image shared by every map, on the map of the run: the view of the player from his spawn and from a
    few reachable places turned toward the middle of the map, each captured without the grade of the camera then with it"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    park_bots()
    level = world().get_name().replace("L_QuarryOutpost_", "").replace("Industrial", "Ind")
    here = p.get_actor_location()
    places = [(here.x, here.y, here.z, pc().get_control_rotation().yaw)]
    yield from nav_positions(900.0)
    spots = state.get("positions") or []
    if spots:
        cx = sum(s_.x for s_ in spots) / len(spots)
        cy = sum(s_.y for s_ in spots) / len(spots)
        step = max(1, len(spots) // 5)
        for s_ in spots[step // 2::step][:5]:
            places.append((s_.x, s_.y, s_.z + 100.0, math.degrees(math.atan2(cy - s_.y, cx - s_.x))))
    for index, (x, y, z, yaw) in enumerate(places):
        p.set_actor_location(unreal.Vector(x, y, z), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw, roll=0.0))
        park_bots()
        for grade in (False, True):
            p.test_set_look_grade(grade)
            yield from wait(1.6)
            yield from shot("look_%s_%d_%s" % (level, index, "grade" if grade else "map"))
    measure("lookshots", {"level": world().get_name(), "places": len(places)})


def progression():
    """The progression of the player (game instance subsystem)"""
    for obj in unreal.ObjectIterator(unreal.ShooterProgression):
        if "Default__" not in obj.get_name():
            return obj
    return None


def test_gameloop():
    """A whole match played through its loop, each element triggered and captured: attachments of the level on the weapon,
    experience for an elimination shot for real, an assist, the kill streak and its drone on the compass, the air strike,
    the death of the player and its killcam, the end of match screen with the best players and the experience, the levels
    and the unlock, and the progression read back from the disk. Needs a team match with allies and enemies (Bots=5)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    prog = progression()
    if not data or not prog:
        check("21.4: progression of the player found", False, "checks %s progression %s" % (bool(data), prog))
        return
    views = {v["name"]: v for v in data["raw"].get("views", [])}
    spot = views.get(os.environ.get("SF_LOOP_VIEW", "p1_lane_b_from_base"))
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    out = {}

    def snap(name, ui=True):
        console("shot showui" if ui else "shot")
        log["shots"].append(name)
        save()
        yield from frames(8)

    def home(p):
        p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw, roll=0.0))

    def enemies(p):
        return [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]

    def allies(p):
        return [b for b in live_bots() if b.get_team_byte() == p.get_team_byte()]

    def stage(bot, ahead, side):
        """A bot frozen in front of the player, on the navigation"""
        freeze(bot)
        target = unreal.Vector(sx + fx * ahead - fy * side, sy + fy * ahead + fx * side, sz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(400, 400, 500))
        where = point if point else target
        bot.set_actor_location(unreal.Vector(where.x, where.y, where.z + 96.0), False, True)
        return bot

    def wait_enemies(p, count, seconds=14.0):
        t0 = time.time()
        while time.time() - t0 < seconds and len(enemies(p)) < count:
            yield
        return enemies(p)

    def kill_one(p):
        """The player eliminates one enemy that can be hurt (a bot that just respawned is protected for a moment)"""
        t0 = time.time()
        while time.time() - t0 < 14.0:
            for foe in enemies(p):
                stage(foe, 1300.0, 0.0)
                unreal.GameplayStatics.apply_damage(foe, 1000.0, pc(), pawn(), None)
                if foe.is_dead():
                    return True
            yield from wait(0.5)
        return False

    # ---- 1. attachments: the same weapon at level 1 and with every attachment unlocked
    prog.test_set_total_xp(0)
    p = yield from respawn_as("Assault", 0)
    bare = p.get_current_weapon().describe_handling()
    prog.test_set_total_xp(unreal.ShooterProgression.get_xp_for_level(6))
    p = yield from respawn_as("Assault", 0)
    full = p.get_current_weapon().describe_handling()
    values = lambda text: {k: float(v) for k, v in (pair.split("=") for pair in text.split())}
    a, b = values(bare), values(full)
    out["handling_level_1"], out["handling_level_6"] = a, b
    check("21.4: the attachments of the level change the weapon (grip: recoil, suppressor: report and noise, sight: aimed view)",
          a["grip"] == 0 and b["grip"] == 1 and b["recoil_v"] < a["recoil_v"] * 0.9 and b["fire_volume"] < a["fire_volume"] * 0.6
          and b["noise_range"] < a["noise_range"] * 0.6 and b["aim_spread"] < a["aim_spread"] * 0.8 and 0 < b["aim_fov"] < 65.0, {"level_1": bare, "level_6": full})
    home(p)
    yield from wait(1.0)
    yield from snap("loop_0_weapon_with_attachments")

    # ---- the match starts here for the progression: level 2, 200 XP short of level 3 (which unlocks the AK-47)
    start_xp = unreal.ShooterProgression.get_xp_for_level(3) - 200
    prog.test_set_total_xp(start_xp)
    p = yield from respawn_as("Assault", 0)
    home(p)
    hud = pc().get_match_hud()
    match_xp0 = prog.get_match_xp()

    # ---- 2. an elimination shot for real: experience on the HUD
    foes = yield from wait_enemies(p, 1)
    target = stage(foes[0], 1300.0, 0.0)
    for other in foes[1:]:
        stage(other, 2600.0 + 300.0 * foes.index(other), 900.0)
    yield from wait(0.5)
    xp_lines0 = hud.get_xp_line_count()
    t0 = time.time()
    p.do_start_firing()
    while time.time() - t0 < 6.0 and not target.is_dead():
        aim_at(target.get_actor_location() + unreal.Vector(0, 0, 62.0))
        yield
    p.do_stop_firing()
    yield from frames(6)
    yield from snap("loop_1_elimination_xp")
    out["shot_kill"] = {"dead": bool(target.is_dead()), "match_xp": prog.get_match_xp() - match_xp0, "streak": pc().get_kill_streak(), "xp_lines": hud.get_xp_line_count() - xp_lines0}
    check("21.4: an elimination shot by the player gives experience, shown on the HUD", target.is_dead() and out["shot_kill"]["match_xp"] >= 100 and out["shot_kill"]["xp_lines"] >= 1
          and pc().get_kill_streak() == 1, out["shot_kill"])

    # ---- 3. assist: the player hurts an enemy, an ally finishes it
    home(p)
    # an enemy with its full health (the bullets of the step before may have wounded another one) and no spawn protection
    target = None
    t0 = time.time()
    while time.time() - t0 < 16.0 and target is None:
        for foe in enemies(p):
            health = foe.get_current_health()
            unreal.GameplayStatics.apply_damage(foe, 1.0, pc(), p, None)
            if health >= 95.0 and foe.get_current_health() < health:
                target = foe
                break
        yield from wait(0.5)
    helpers = [h for h in allies(p) if h.get_controller()]
    if target is None:
        check("21.4: a healthy enemy for the assist", False, [round(f.get_current_health()) for f in enemies(p)])
        return
    stage(target, 1300.0, 0.0)
    yield from wait(0.4)
    before = prog.get_match_xp()
    unreal.GameplayStatics.apply_damage(target, 30.0, pc(), p, None)
    yield from frames(4)
    if helpers:
        unreal.GameplayStatics.apply_damage(target, 1000.0, helpers[0].get_controller(), helpers[0], None)
    yield from frames(6)
    yield from snap("loop_2_assist_xp")
    out["assist"] = {"allies_with_controller": len(helpers), "dead": bool(target.is_dead()), "xp": prog.get_match_xp() - before, "streak": pc().get_kill_streak()}
    check("21.4: an enemy hurt by the player and finished by an ally gives an assist (40), not an elimination", out["assist"]["xp"] == 40 and pc().get_kill_streak() == 1, out["assist"])

    # ---- 4. streak of three: the drone, used: the enemies on the compass
    for k in range(2):
        home(p)
        yield from kill_one(p)
        yield from frames(10)
    yield from wait(0.6)
    yield from snap("loop_3_streak_3_drone_ready")
    out["streak3"] = {"streak": pc().get_kill_streak(), "uav_ready": bool(pc().is_uav_ready())}
    check("21.4: three eliminations in a row give the drone", pc().get_kill_streak() == 3 and pc().is_uav_ready(), out["streak3"])
    foes = yield from wait_enemies(p, 2)
    for i, foe in enumerate(foes[:3]):
        stage(foe, 1500.0 + 500.0 * i, -700.0 + 700.0 * i)
    used = pc().use_streak()
    home(p)
    yield from wait(0.8)
    out["uav"] = {"used": bool(used), "active": bool(pc().is_uav_active()), "marks": hud.get_uav_mark_count(), "enemies_alive": len(enemies(p)), "time_left": round(pc().get_uav_time_left(), 1)}
    yield from snap("loop_4_drone_on_compass")
    check("21.4: the drone marks every living enemy on the compass", used and pc().is_uav_active() and out["uav"]["marks"] == out["uav"]["enemies_alive"] and out["uav"]["marks"] >= 1, out["uav"])

    # ---- 5. streak of five: the air strike on a group of enemies
    for k in range(2):
        home(p)
        yield from kill_one(p)
        yield from frames(10)
    yield from wait(0.6)
    yield from snap("loop_5_streak_5_strike_ready")
    out["streak5"] = {"streak": pc().get_kill_streak(), "strike_ready": bool(pc().is_airstrike_ready())}
    check("21.4: five eliminations in a row give the air strike", pc().get_kill_streak() == 5 and pc().is_airstrike_ready(), out["streak5"])
    foes = yield from wait_enemies(p, 2, 16.0)
    home(p)
    group = [stage(foe, 2300.0, -260.0 + 260.0 * i) for i, foe in enumerate(foes[:3])]
    # the protection of a bot that just respawned is over when the blasts fall
    yield from wait(3.5)
    center = unreal.Vector(sum(g.get_actor_location().x for g in group) / len(group), sum(g.get_actor_location().y for g in group) / len(group),
                           sum(g.get_actor_location().z for g in group) / len(group) - 96.0)
    aim_at(center)
    yield from frames(3)
    kills0 = pc().get_kill_streak()
    called = pc().use_streak()
    strike = pc().get_last_airstrike()
    yield from snap("loop_6_strike_called")
    t0 = time.time()
    shot_done = False
    while time.time() - t0 < 6.0 and strike and (strike.get_blasts_done() < 5):
        if not shot_done and strike.get_blasts_done() >= 2:
            console("shot showui")
            log["shots"].append("loop_7_strike_blasts")
            save()
            shot_done = True
        yield
    yield from wait(0.5)
    yield from snap("loop_8_strike_after")
    out["strike"] = {"called": bool(called), "blasts": strike.get_blasts_done() if strike else 0, "hits": strike.get_hits() if strike else 0, "group": len(group),
                     "dead": sum(1 for g in group if g.is_dead()), "streak_after": pc().get_kill_streak(), "streak_before": kills0}
    check("21.4: the air strike falls where the player aims and its eliminations are his", called and out["strike"]["blasts"] == 5 and out["strike"]["dead"] >= 2
          and out["strike"]["streak_after"] >= kills0 + 2, out["strike"])

    # ---- 6. the player is eliminated: killcam, then the death screen; the streak ends
    home(p)
    # an enemy still driven by its controller (the staged ones were frozen): one that respawned since
    t0 = time.time()
    killer = None
    while time.time() - t0 < 16.0 and killer is None:
        killer = next((f for f in enemies(p) if f.get_controller()), None)
        yield
    if killer:
        p.test_set_invulnerable(False)
        unreal.GameplayStatics.apply_damage(p, 1000.0, killer.get_controller(), killer, None)
        yield from wait(0.9)
        out["killcam"] = {"active": bool(pc().is_killcam_active()), "streak": pc().get_kill_streak(), "killer": killer.get_name()}
        yield from snap("loop_9_killcam")
        t0 = time.time()
        while time.time() - t0 < 4.0 and pc().is_killcam_active():
            yield
        out["killcam"]["seconds"] = round(time.time() - t0 + 0.9, 1)
        yield from wait(0.4)
        out["killcam"]["death_screen"] = pc().get_death_screen() is not None
        yield from snap("loop_10_death_screen")
        check("21.4: the death of the player shows the view of who eliminated him, then the death screen, and ends the streak",
              out["killcam"]["active"] and out["killcam"]["death_screen"] and out["killcam"]["streak"] == 0, out["killcam"])
        t0 = time.time()
        while time.time() - t0 < 9.0 and (pawn() is None or pawn().is_dead()):
            yield
        yield from wait(1.0)
    else:
        check("21.4: an enemy with a controller to eliminate the player", False, len(enemies(p)))

    # ---- 7. end of the match: best players, experience, level, unlock; then what the disk kept
    earned = prog.get_match_xp() - match_xp0
    gm().test_end_match()
    yield from wait(2.0)
    end = pc().get_match_end_ui()
    summary = prog.get_last_match_summary()
    unlocks = [str(u.id) for u in summary.new_unlocks]
    out["end"] = {"screen": end is not None, "shown_xp": end.get_shown_xp() if end else None, "shown_level": end.get_shown_level() if end else None,
                  "best_players": end.get_shown_best_players() if end else None, "earned_before_result": earned, "summary_xp": summary.xp_gained, "won": bool(summary.won),
                  "level_before": summary.level_before, "level_after": summary.level_after, "unlocks": unlocks, "lines": {str(l.label): [l.count, l.xp] for l in summary.lines}}
    yield from snap("loop_11_end_of_match")
    check("21.4: the end of match screen shows the three best players and the experience of the match", end is not None and out["end"]["best_players"] == 3
          and out["end"]["shown_xp"] == summary.xp_gained and summary.xp_gained > earned, out["end"])
    check("21.4: the experience of the match raises the level and unlocks the PA-12 (Lot 25)", summary.level_before == 2 and summary.level_after >= 3 and "Shotgun" in unlocks, out["end"])
    total = prog.get_total_xp()
    on_disk = prog.test_reload_from_disk()
    out["save"] = {"start": start_xp, "total": total, "on_disk": on_disk, "slot": unreal.ShooterProgression.get_save_slot_name()}
    check("21.4: the progression is saved: the disk gives back the experience of before plus the match", on_disk == total == start_xp + summary.xp_gained, out["save"])
    measure("gameloop", out)


def test_tracecheck():
    """Does a visibility line that starts at the eye of a combatant stop on that combatant itself? (the tactical points of
    the bots are judged with such lines, from the eye of the enemy). Eight lines around each of three bots, 6 m long, at eye
    height: what each one hits first, with and without the bot ignored."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(4.0)
    out = []
    for b in live_bots()[:3]:
        eye = b.get_actor_location() + unreal.Vector(0, 0, 60.0)
        for k in range(8):
            a = math.radians(k * 45.0)
            end = unreal.Vector(eye.x + 600.0 * math.cos(a), eye.y + 600.0 * math.sin(a), eye.z)
            rows = []
            for ignore in ([], [b]):
                hit = unreal.SystemLibrary.line_trace_single(world(), eye, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
                t = hit.to_tuple() if hit else None
                rows.append(None if not t else [t[9].get_name() if t[9] else "?", t[10].get_name() if t[10] else "?", round(t[3], 1)])
            out.append({"bot": b.get_name(), "angle": k * 45, "not_ignored": rows[0], "ignored": rows[1]})
    self_hits = [r for r in out if r["not_ignored"] and r["not_ignored"][0] == r["bot"]]
    measure("tracecheck", {"lines": len(out), "stopped_on_the_bot_itself": len(self_hits), "examples": out[:6]})
    check("20.6: a visibility line from the eye of a combatant does not stop on the combatant", not self_hits, "%d of %d lines; %s" % (len(self_hits), len(out), self_hits[:2]))


def announcer():
    """The voice of the match (game instance subsystem)"""
    for obj in unreal.ObjectIterator(unreal.StrikeForceAnnouncer):
        if "Default__" not in obj.get_name():
            return obj
    return None


def test_domination():
    """A Domination match against the bots, from its first second to its result: the three flags on the points of the map,
    the HUD of the flags, a flag taken by the player alone (capture panel, experience, message, voice), an enemy
    eliminated on that flag (defense), then the bots left to play: flags taken by both teams, the score of the flags, the
    end of the match on the score limit and the lines of the announcer. Needs ?Mode=DOM, bots in both teams and a score
    limit (Score=40)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(2.0)
    state_, prog, voice = gs(), progression(), announcer()
    p = pawn()
    p.test_set_invulnerable(True)
    team = p.get_team_byte()
    other = 1 - team
    hud = pc().get_match_hud()
    out = {"team": team}
    t_start = time.time()

    def snap(name):
        console("shot showui")
        log["shots"].append(name)
        save()
        yield from frames(8)

    def owners():
        return [state_.get_flag(i).get_owner_team() for i in range(state_.get_flag_count())]

    # ---- 1. the flags of the match
    flags = [state_.get_flag(i) for i in range(state_.get_flag_count())]
    data = builder_checks() if CHECKS_JSON else None
    points = {pt["name"][-1]: pt["p"] for pt in (data["raw"].get("points", []) if data else []) if pt["name"].startswith("DominationFlag_")}
    placed = []
    for f in flags:
        l = f.get_actor_location()
        letter = str(f.get_letter())
        pt = points.get(letter)
        placed.append({"flag": letter, "at": [round(l.x), round(l.y), round(l.z)], "from_its_point": None if not pt else round(math.hypot(l.x - pt[0], l.y - pt[1])),
                       "above_its_ground": None if not pt else round(l.z - pt[2])})
    out["flags"] = placed
    on_points = all(f["from_its_point"] is not None and f["from_its_point"] < 60 and abs(f["above_its_ground"]) < 40 for f in placed) if points else len(flags) == 3
    check("21.5: Domination match, three flags on the points of the map (A, B, C), nobody holds them at the start",
          state_.is_domination() and len(flags) == 3 and on_points and owners() == [-1, -1, -1], {"flags": placed, "owners": owners(), "points_of_the_map": len(points)})

    # ---- 2. the HUD of the flags, seen from the base: boxes under the score, markers over the flags
    fb = flags[1].get_actor_location()
    here = p.get_actor_location()
    pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=math.degrees(math.atan2(fb.y - here.y, fb.x - here.x)), roll=0.0))
    yield from wait(1.2)
    out["hud_start"] = {"boxes": hud.get_flag_box_count(), "markers_on_screen": hud.get_shown_flag_markers()}
    check("21.5: the HUD shows the three flags under the score and marks the flags in view", hud.get_flag_box_count() == 3 and hud.get_shown_flag_markers() >= 1, out["hud_start"])
    yield from snap("dom_0_start")

    # ---- 3. the player takes flag B alone, before the bots get there
    xp0 = prog.get_match_xp()
    said0 = voice.get_start_count(unreal.StrikeForceAnnouncerLine.FLAG_CAPTURED_B) if voice else 0
    put_player(fb.x + 150.0, fb.y + 60.0, 180.0, pitch=-4.0, z=fb.z)
    t0 = time.time()
    track = []
    panel_texts = set()
    shot_done = False
    while time.time() - t0 < 14.0 and flags[1].get_owner_team() != team:
        track.append(round(flags[1].get_progress(), 2))
        panel_texts.add(str(hud.get_capture_panel_text()))
        if not shot_done and time.time() - t0 > 2.2:
            shot_done = True
            yield from snap("dom_1_capturing")
        yield
    took = time.time() - t0
    captured = flags[1].get_owner_team() == team
    yield from wait(0.6)
    out["player_capture"] = {"captured": captured, "seconds": round(took, 1), "progress_seen": track[::30], "panel_texts": sorted(panel_texts),
                             "xp_gained": prog.get_match_xp() - xp0, "foes_in_zone": flags[1].get_team_count(other)}
    check("21.5: the player alone on a flag takes it (capture panel on the HUD, progress rising)",
          captured and any("CAPTURE" in t for t in panel_texts) and max(track or [0]) > 0.5, out["player_capture"])
    check("21.5: a flag taken gives the player 150 XP", prog.get_match_xp() - xp0 == 150, out["player_capture"])
    yield from snap("dom_2_captured")
    yield from wait(1.6)
    said_capture = voice.get_start_count(unreal.StrikeForceAnnouncerLine.FLAG_CAPTURED_B) - said0 if voice else 0
    out["player_capture"]["voice_lines_for_it"] = said_capture
    out["player_capture"]["panel_after"] = str(hud.get_capture_panel_text())

    # ---- 4. an enemy on the flag of the team, eliminated by the player: a defense
    xp1 = prog.get_match_xp()
    killed = False
    t0 = time.time()
    while time.time() - t0 < 16.0 and not killed:
        for foe in [b for b in live_bots() if b.get_team_byte() != team]:
            freeze(foe)
            foe.set_actor_location(unreal.Vector(fb.x - 220.0, fb.y - 120.0, fb.z + 96.0), False, True)
            yield from frames(3)
            unreal.GameplayStatics.apply_damage(foe, 1000.0, pc(), pawn(), None)
            if foe.is_dead():
                killed = True
                break
        yield from wait(0.5)
    yield from wait(0.5)
    out["defense"] = {"enemy_eliminated_on_the_flag": killed, "xp_gained": prog.get_match_xp() - xp1}
    check("21.5: an enemy eliminated on a flag of the team gives the elimination and a defense (100 + 50 XP)", killed and prog.get_match_xp() - xp1 == 150, out["defense"])

    # ---- 5. the bots play the match: the player goes back to its base, out of the flags
    starts = team_starts(team)
    base = starts[0].get_actor_location() if starts else here
    put_player(base.x, base.y, 90.0 if base.y < 0 else -90.0)
    last = owners()
    events = []
    timeline = []
    integral = [0.0, 0.0]
    intents = {}
    samples = 0
    t_prev = time.time()
    t_view = time.time()
    views = 0
    limit = float(os.environ.get("SF_DOM_SECONDS", "330"))
    while time.time() - t_start < limit and not state_.has_match_result():
        now = time.time()
        if now - t_prev >= 0.5:
            dt = now - t_prev
            t_prev = now
            cur = owners()
            for i, (a, b) in enumerate(zip(last, cur)):
                if a != b:
                    events.append({"t": round(now - t_start, 1), "flag": "ABC"[i], "from": a, "to": b})
            last = cur
            for side in (0, 1):
                integral[side] += cur.count(side) * dt / 5.0
            samples += 1
            for c in controllers():
                try:
                    name = str(c.get_intent_name())
                except Exception:
                    continue
                intents[name] = intents.get(name, 0) + 1
            if samples % 8 == 0:
                timeline.append({"t": round(now - t_start), "owners": cur, "score": [state_.get_team_score(0), state_.get_team_score(1)],
                                 "on_flags": [[f.get_team_count(0), f.get_team_count(1)] for f in flags]})
        # two looks at the match while it runs: the flag with the most fighters on it, seen from 14 m
        if views < 2 and now - t_view > (22.0 if views == 0 else 45.0):
            busiest = max(flags, key=lambda f: f.get_team_count(0) + f.get_team_count(1))
            if busiest.get_team_count(0) + busiest.get_team_count(1) >= 1:
                l = busiest.get_actor_location()
                side = -1.0 if team == 0 else 1.0
                put_player(l.x + 250.0, l.y + side * 1400.0, -90.0 * side, pitch=-3.0)
                yield from wait(0.8)
                yield from snap("dom_3_bots_on_flag_%d" % views)
                put_player(base.x, base.y, 90.0 if base.y < 0 else -90.0)
                views += 1
                t_view = time.time()
        yield
    ended = state_.has_match_result()
    scores = [state_.get_team_score(0), state_.get_team_score(1)]
    by_team = [len([e for e in events if e["to"] == side]) for side in (0, 1)]
    total = max(sum(intents.values()), 1)
    objective_moves = 0
    objective_holds = 0
    rescues = 0
    for c in controllers():
        try:
            objective_moves += c.get_objective_moves()
            objective_holds += c.get_objective_holds()
            rescues += c.get_idle_rescues()
        except Exception:
            pass
    out["match"] = {"seconds": round(time.time() - t_start), "ended": ended, "score": scores, "winning_team": state_.get_winning_team() if ended else None,
                    "flag_changes": len(events), "taken_by_team": by_team, "first_changes": events[:14],
                    "expected_score_from_the_flags_held": [round(v, 1) for v in integral],
                    "intent_share": {k: round(v / total, 3) for k, v in sorted(intents.items(), key=lambda kv: -kv[1])},
                    "living_bots_objective_moves": objective_moves, "living_bots_objective_holds": objective_holds, "living_bots_idle_rescues": rescues,
                    "timeline": timeline}
    check("21.5: the bots of both teams take flags on their own", by_team[0] >= 1 and by_team[1] >= 1 and len(events) >= 3,
          {"taken_by_team": by_team, "changes": len(events), "first": events[:8]})
    share = (intents.get("Capture", 0) + intents.get("Defend", 0)) / total
    check("21.5: the bots go to the flags (share of their time spent taking or guarding one)", share > 0.15, {"share": round(share, 3), "intents": out["match"]["intent_share"]})
    # the score is the count of the flags held: the player's flag gave points before the sampling started, hence the margin
    close = all(abs(scores[side] - integral[side]) <= 4.0 + 0.12 * max(integral[side], 1.0) for side in (0, 1))
    check("21.5: the score of a team follows the flags it holds (one point per flag every 5 s), not the eliminations", close and max(scores) > 0,
          {"score": scores, "expected_from_flags": [round(v, 1) for v in integral], "team_kills": [state_.get_team_kills(0), state_.get_team_kills(1)]})
    target = state_.get_target_score()
    check("21.5: the match ends when a team reaches the score limit, the team with the most points wins",
          ended and max(scores) >= target > 0 and (state_.get_winning_team() == (0 if scores[0] > scores[1] else 1) or scores[0] == scores[1]),
          {"ended": ended, "score": scores, "limit": target, "winner": state_.get_winning_team() if ended else None, "seconds": out["match"]["seconds"]})
    yield from wait(2.0)
    yield from snap("dom_5_end")

    # ---- 6. the announcer over the whole match
    if voice:
        spoken = [s for s in str(voice.get_spoken_log()).split(",") if s]
        out["announcer"] = {"spoken": voice.get_spoken_count(), "dropped": voice.get_dropped_count(), "missing_sounds": voice.get_missing_count(),
                            "most_at_once": voice.get_max_simultaneous(), "lines": spoken, "for_the_player_capture": said_capture}
        flag_lines = [s for s in spoken if s.startswith("FlagCaptured") or s.startswith("FlagLost") or s == "AllFlagsHeld"]
        check("21.5: the announcer speaks at the key moments (start of the match, flags taken and lost, result), one line at a time",
              bool(spoken) and spoken[0] == "MatchStartDomination" and said_capture >= 1 and len(flag_lines) >= 3 and spoken[-1] in ("Victory", "Defeat", "Draw")
              and voice.get_max_simultaneous() == 1 and voice.get_missing_count() == 0, out["announcer"])
    else:
        check("21.5: announcer found", False, "no StrikeForceAnnouncer object")
    measure("domination", out)


def test_audiomix():
    """The mix of Lot 21, measured in a match (the probes run muted: triggers and levels, nothing is listened to):
    steps of the player by surface (dirt outside, the floors of a building), steps of the enemy and ally bots, a shot of
    a bot at 5, 35, 70 and 100 m (heard or not, level kept by the attenuation of the engine), the announcer (its class,
    its queue). SF_AUDIO_RECORD=1 also records the output of the game for each shot distance and for shots with and
    without the announcer speaking (the general volume is set to SF_AUDIO_MASTER percent first, 6 by default; launch with
    -Volume 1.0), into SF_AUDIO_DIR; Tools/Audio/analyze_lot21_mix.py reads the files."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    lib = unreal.StrikeForceAudioTestLibrary
    record = os.environ.get("SF_AUDIO_RECORD") == "1"
    folder = os.environ.get("SF_AUDIO_DIR", os.path.join(OUT_DIR, "audio"))
    master = int(os.environ.get("SF_AUDIO_MASTER", "6"))
    p = pawn()
    p.test_set_invulnerable(True)
    team = p.get_team_byte()
    out = {"recorded": record}

    def logged(seconds):
        rows = []
        end = time.time() + seconds
        while time.time() < end:
            rows += [str(r).split("|") for r in lib.read_sound_log(world())]
            yield
        return rows

    # ---- 1. steps of the bots: the enemies louder than the allies. The match runs a moment first, the bots on the move
    yield from wait(9.0)
    sides = {"enemy": [], "ally": []}
    for b in live_bots():
        steps = b.get_component_by_class(unreal.StrikeForceFootstepComponent)
        if steps:
            sides["ally" if b.get_team_byte() == team else "enemy"].append((round(steps.get_listener_volume(), 2), round(steps.get_last_step_volume(), 3), steps.get_step_count()))
    med = lambda values: sorted(values)[len(values) // 2] if values else None
    out["bot_steps"] = {side: {"bots": len(rows), "listener_volume": sorted(set(r[0] for r in rows)), "median_last_step_volume": med([r[1] for r in rows if r[2] > 0])}
                        for side, rows in sides.items()}
    check("21.5: the steps of an enemy bot are louder for the player than those of an ally (1.25 against 0.7)",
          sides["enemy"] and sides["ally"] and all(r[0] == 1.25 for r in sides["enemy"]) and all(r[0] == 0.7 for r in sides["ally"]), out["bot_steps"])

    # ---- the scene goes quiet: every bot removed but one enemy, kept for the shots (removed, not eliminated: an
    # eliminated bot comes back five seconds later)
    shooter = next((b for b in live_bots() if b.get_team_byte() != team), None)
    for b in bots():
        if b != shooter:
            c = b.get_controller()
            b.destroy_actor()
            if c:
                c.destroy_actor()
    if shooter:
        freeze(shooter)
        shooter.set_actor_location(unreal.Vector(3000.0, 3000.0, (ground_z(3000.0, 3000.0) or 0.0) + 100.0), False, True)
    yield from wait(6.5)
    # the bots that were waiting to come back when the others were removed
    for b in bots():
        if b != shooter:
            c = b.get_controller()
            b.destroy_actor()
            if c:
                c.destroy_actor()
    yield from wait(0.5)
    out["bots_left"] = len(live_bots())
    if record:
        os.makedirs(folder, exist_ok=True)
        settings = unreal.GameUserSettings.get_game_user_settings()
        settings.set_volume_percent(unreal.StrikeForceVolume.MASTER, master)
        out["master_percent"] = master
    lib.start_sound_log(world())
    yield from logged(1.0)

    # ---- 2. steps of the player by surface: a small circle walked on each ground
    spots = [("yard, outside", 250.0, -1500.0, None), ("barracks, ground floor", 550.0, -2250.0, 36.0), ("barracks, upper floor", -100.0, -1970.0, 376.0),
             ("plateau of lane A, outside", -5600.0, -2300.0, None)]
    surfaces = {}
    own = p.get_component_by_class(unreal.StrikeForceFootstepComponent)
    for name, x, y, z in spots:
        put_player(x, y, 0.0, z=z)
        yield from logged(0.6)
        rows = []
        t0 = time.time()
        while time.time() - t0 < 3.2:
            angle = (time.time() - t0) * 2.2
            pawn().add_movement_input(unreal.Vector(math.cos(angle), math.sin(angle), 0.0), 0.55, False)
            rows += [str(r).split("|") for r in lib.read_sound_log(world())]
            yield
        cues = {}
        for r in rows:
            if len(r) >= 7 and "Step" in r[1]:
                cues[r[1]] = cues.get(r[1], 0) + 1
        # the materials under the circle walked (the surface of each step is the physical material of the ground)
        moved = pawn().get_actor_location()
        surfaces[name] = {"cues": cues, "surface_type": int(own.get_last_surface().value) if own else None, "ended_at": [round(moved.x), round(moved.y), round(moved.z)]}
    out["player_steps"] = surfaces
    outside = [s for n, s in surfaces.items() if "outside" in n]
    inside = [s for n, s in surfaces.items() if "outside" not in n]
    check("21.5: the steps follow the surface (gravel on the dirt outside, another sound on the floors of a building)",
          all(s["cues"].get("SCUE_Step_Dirt", 0) >= 3 and len(s["cues"]) == 1 for s in outside)
          and all(s["cues"] and "SCUE_Step_Dirt" not in s["cues"] for s in inside), surfaces)

    # ---- 3. a shot near and far: heard or not, and what the attenuation of the engine keeps of it
    gun = unreal.load_asset("/Game/Audio/Attenuation/ATT_SF_Gunshot")
    feet = unreal.load_asset("/Game/Audio/Attenuation/ATT_SF_Footsteps")
    db = lambda v: round(20.0 * math.log10(max(v, 1e-6)), 1)
    out["attenuation_db"] = {"shot": {str(d // 100) + " m": db(lib.evaluate_attenuation(gun, float(d))) for d in (500, 2000, 3500, 7000, 10000, 13000)},
                             "shot_before_lot21": {str(d // 100) + " m": round(max(-60.0 * (d - 400) / 7000.0, -60.0), 1) if d > 400 else 0.0 for d in (500, 2000, 3500, 7000, 10000, 13000)},
                             "step": {str(d // 100) + " m": db(lib.evaluate_attenuation(feet, float(d))) for d in (200, 1000, 2000, 3000)},
                             "step_before_lot21": {str(d // 100) + " m": round(max(-60.0 * (d - 200) / 2400.0, -60.0), 1) for d in (200, 1000, 2000, 3000)}}
    # the shot cue of each weapon is played where a bot would stand (the weapon does the same at its muzzle): three shots
    # of the rifle per distance, and one of every other weapon at 100 m
    cues = {"Rifle": "/Game/Audio/Weapons/SCUE_Rifle_Fire_3P", "Pistol": "/Game/Audio/Weapons/SCUE_Pistol_Fire_3P",
            "SMG": "/Game/Weapons/SMG/Audio/SCUE_SMG_Fire_3P", "SR96": "/Game/Weapons/SR96/Audio/SCUE_SR96_Fire_3P_New"}
    cues = {k: unreal.load_asset(v) for k, v in cues.items()}
    out["shot_cues_found"] = {k: bool(v) for k, v in cues.items()}
    put_player(3000.0, -1500.0, 180.0)
    yield from wait(0.5)
    here = pawn().get_actor_location()

    def at(distance):
        return unreal.Vector(here.x - distance, here.y, here.z + 40.0)

    def play(cue, distance):
        unreal.GameplayStatics.play_sound_at_location(world(), cue, at(distance), unreal.Rotator())

    def count(rows, cue):
        return len([r for r in rows if len(r) >= 7 and r[1] == cue.get_name()])

    shots = {}
    yield from logged(1.0)
    for d in (500, 3500, 7000, 10000):
        if record:
            lib.start_output_recording(world(), 4.0)
        rows = []
        for k in range(3):
            play(cues["Rifle"], d)
            rows += (yield from logged(0.6))
        rows += (yield from logged(1.4))
        if record:
            lib.stop_output_recording(world(), "shot_%03dm" % (d // 100), folder)
            yield from logged(0.3)
        shots[str(d // 100) + " m"] = {"played": 3, "started": count(rows, cues["Rifle"]), "waves": sorted(set(r[2] for r in rows if len(r) >= 7 and r[1] == cues["Rifle"].get_name()))[:4]}
    far = {}
    for name, cue in cues.items():
        if cue:
            play(cue, 10000)
            far[name] = count((yield from logged(1.2)), cue)
    out["shots"] = shots
    out["every_weapon_at_100_m"] = far
    att = out["attenuation_db"]["shot"]
    check("21.5: a shot is heard near and far, quieter with the distance (35 m: 6 to 12 dB down, 100 m: 20 to 30 dB down, started at every distance, every weapon at 100 m)",
          all(v["started"] == 3 for v in shots.values()) and all(v == 1 for v in far.values()) and len(far) == 6 and -12.0 <= att["35 m"] <= -6.0 and -30.0 <= att["100 m"] <= -20.0 and att["5 m"] == 0.0,
          {"attenuation": out["attenuation_db"], "rifle_shots": shots, "every_weapon_at_100_m": far})

    # ---- 4. the announcer: its class, its place over the shots, its queue
    voice = announcer()
    if voice:
        yield from logged(4.5)
        if record:
            lib.start_output_recording(world(), 5.0)
            for k in range(4):
                play(cues["Rifle"], 500)
                yield from logged(0.5)
            yield from logged(1.5)
            lib.stop_output_recording(world(), "duck_off", folder)
            yield from logged(0.3)
            lib.start_output_recording(world(), 6.0)
        voice.reset_counters()
        unreal.StrikeForceAnnouncer.say(world(), unreal.StrikeForceAnnouncerLine.MATCH_START_DOMINATION, False)
        rows = (yield from logged(0.9))
        for k in range(4):
            play(cues["Rifle"], 500)
            rows += (yield from logged(0.5))
        rows += (yield from logged(1.5))
        if record:
            lib.stop_output_recording(world(), "duck_on", folder)
        spoken = [r for r in rows if len(r) >= 7 and r[1].startswith("SW_SF_VO_")]
        yield from logged(2.0)
        # three lines asked at once: one after the other
        for line in (unreal.StrikeForceAnnouncerLine.FLAG_CAPTURED_A, unreal.StrikeForceAnnouncerLine.FLAG_LOST_B, unreal.StrikeForceAnnouncerLine.LEAD_TAKEN):
            unreal.StrikeForceAnnouncer.say(world(), line, False)
        t0 = time.time()
        starts = []
        while time.time() - t0 < 9.0:
            for r in lib.read_sound_log(world()):
                r = str(r).split("|")
                if len(r) >= 7 and r[1].startswith("SW_SF_VO_"):
                    starts.append((r[1], round(time.time() - t0, 2)))
            yield
        gaps = [round(y[1] - x[1], 2) for x, y in zip(starts, starts[1:])]
        out["announcer"] = {"line_over_shots": [[r[1], r[6], r[5]] for r in spoken], "queue_starts": starts, "gaps_s": gaps, "spoken": voice.get_spoken_count(),
                            "dropped": voice.get_dropped_count(), "most_at_once": voice.get_max_simultaneous()}
        check("21.5: the announcer plays in its own class, and three lines asked at once are said one after the other",
              len(spoken) == 1 and spoken[0][6] == "SC_SF_Announcer" and len(starts) == 3 and all(g > 1.2 for g in gaps) and voice.get_max_simultaneous() == 1
              and voice.get_dropped_count() == 0, out["announcer"])
    else:
        check("21.5: announcer found for the mix test", False, "no StrikeForceAnnouncer object")
    measure("audiomix", out)


def test_setupshot():
    """The match setup screen of the main menu with its three modes: Domination chosen (its score limit in points), then
    team deathmatch again (its limit in eliminations). Runs on the main menu level."""
    if world().get_name() != "MainMenu":
        yield from find_world(("MainMenu",))
    yield from wait(3.0)

    def first(cls):
        for obj in unreal.ObjectIterator(cls):
            if "Default__" not in obj.get_name() and obj.get_world() == world():
                return obj
        return None

    menu = first(unreal.ShooterMainMenuUI)
    if not menu:
        check("21.5: main menu found", False, "no ShooterMainMenuUI")
        return
    menu.show_setup(True)
    yield from wait(1.5)
    setup = first(unreal.ShooterMatchSetupUI)
    out = {}
    if setup:
        setup.select_mode(unreal.ShooterMatchMode.DOMINATION)
        yield from wait(1.0)
        s = gi().get_match_settings()
        out["domination"] = {"mode": str(s.mode), "score_limit": s.score_limit}
        yield from shot("setup_domination")
        setup.select_mode(unreal.ShooterMatchMode.TEAM_DEATHMATCH)
        yield from wait(0.8)
        s = gi().get_match_settings()
        out["team_deathmatch"] = {"mode": str(s.mode), "score_limit": s.score_limit}
        yield from shot("setup_team_deathmatch")
    check("21.5: the setup screen offers Domination, with its own score limit (100 points; 15 eliminations back in team deathmatch)",
          bool(setup) and out.get("domination", {}).get("score_limit") == 100 and "DOMINATION" in out["domination"]["mode"].upper()
          and out.get("team_deathmatch", {}).get("score_limit") == 15, out)
    menu.show_setup(False)
    measure("setupshot", out)


def test_closeups():
    """Lot 22: close views of what the map builder added to the buildings, with a free camera: relief pieces of the walls
    seen from outside, windows with their panes, furniture seen from the room, pieces of the roofs. SF_CLOSE_COUNT: views
    per kind (6). SF_CLOSE_KINDS: kinds to show, among relief, glass, furniture, wall, roof (all)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(4.0)
    for b in live_bots():
        freeze(b)
    count = int(os.environ.get("SF_CLOSE_COUNT", "6"))
    kinds = [k for k in os.environ.get("SF_CLOSE_KINDS", "relief,glass,furniture,wall,roof").split(",") if k]
    found = {k: [] for k in ("relief", "glass", "furniture", "wall", "roof")}
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.StaticMeshActor):
        comp = actor.static_mesh_component
        mesh = comp.static_mesh.get_name() if comp and comp.static_mesh else ""
        if mesh.startswith(("SM_R4_PlasterBreak", "SM_R4_Crack", "SM_R4_Impacts", "SM_R4_BlockedWindow")):
            found["relief"].append((mesh, actor))
        elif mesh in ("SM_R4_MapBoard", "SM_R4_Whiteboard", "SM_R4_Extinguisher"):
            found["wall"].append((mesh, actor))
        elif mesh in ("SM_R4_CampBed", "SM_R4_SteelDesk", "SM_R4_Locker", "SM_R4_Shelving", "SM_R4_FoldingTable", "SM_R4_Footlocker", "SM_R4_RadioSet", "SM_R4_Monitors"):
            found["furniture"].append((mesh, actor))
        elif mesh.startswith(("SM_R4_RoofShed", "SM_R4_RoofHatch", "SM_R4_RoofVent", "SM_R4_SolarPanels", "SM_R4_RoofTarp")):
            found["roof"].append((mesh, actor))
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterGlassPane):
        found["glass"].append(("whole" if not actor.is_broken() else "broken", actor))
    out = {k: len(v) for k, v in found.items()}

    def spread(rows):
        """A few of them, different pieces first, spread over the map"""
        rows = sorted(rows, key=lambda r: (r[0], r[1].get_actor_location().x))
        seen, first, rest = set(), [], []
        for row in rows:
            (first if row[0] not in seen else rest).append(row)
            seen.add(row[0])
        step = max(len(rest) // max(count - len(first), 1), 1)
        return (first + rest[::step])[:count]

    for kind in kinds:
        for index, (mesh, actor) in enumerate(spread(found[kind])):
            origin, extent = actor.get_actor_bounds(False)
            yaw = math.radians(actor.get_actor_rotation().yaw)
            size = max(extent.x, extent.y, extent.z)
            if kind in ("relief", "glass"):
                # facade pieces stand on the outer face of their wall: seen from outside, a little from the side
                out_x, out_y = math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2)
                eye = unreal.Vector(origin.x + out_x * (size * 1.5 + 230.0) + out_y * 110.0, origin.y + out_y * (size * 1.5 + 230.0) - out_x * 110.0, origin.z + 25.0)
            elif kind == "roof":
                eye = unreal.Vector(origin.x + 520.0 + size, origin.y - 420.0 - size, origin.z + 330.0)
            else:
                # furniture and what hangs on the walls: seen from the room, from where the piece faces
                front_x, front_y = math.cos(yaw + math.pi / 2), math.sin(yaw + math.pi / 2)
                eye = unreal.Vector(origin.x + front_x * (size + 200.0) + front_y * 90.0, origin.y + front_y * (size + 200.0) - front_x * 90.0, origin.z + 75.0)
            view_from(eye, origin)
            yield from wait(0.9)
            yield from shot("close_%s_%d_%s" % (kind, index, mesh.replace("SM_R4_", "")), hide_ui=True)
    view_player()
    measure("closeups", out)
    check("22.5: the buildings carry their relief, their panes, their furniture and their roof pieces (%s)" % out,
          out["relief"] >= 15 and out["glass"] >= 40 and out["furniture"] >= 40 and out["wall"] >= 10 and out["roof"] >= 10, out)


def test_replay():
    """The killcam of Lot 22: the player stands in front of an enemy until it is eliminated; the elimination is shown again
    with puppets from over the shoulder of who did it (captures along the replay), the combatants of the present are hidden
    meanwhile and come back, the death screen follows. A second elimination: the replay is skipped."""
    out = {"runs": []}

    def subsystem():
        for obj in unreal.ObjectIterator(unreal.ShooterReplaySubsystem):
            try:
                if "Default__" not in obj.get_name() and obj.get_world() == world():
                    return obj
            except Exception:
                pass
        return None

    def get_eliminated(seconds=70.0):
        """Puts the player nine meters in front of the nearest enemy, again every three seconds, until it falls"""
        t0 = time.time()
        moved = 0.0
        while time.time() - t0 < seconds:
            me = pawn()
            if me is None:
                yield
                continue
            if me.is_dead():
                return True
            if time.time() - moved > 3.0:
                me.test_set_invulnerable(False)
                foes = [b for b in live_bots() if b.get_team_byte() != me.get_team_byte() and b.get_controller()]
                if foes:
                    here = me.get_actor_location()
                    foe = min(foes, key=lambda b: (b.get_actor_location() - here).length())
                    f = foe.get_actor_forward_vector()
                    at = foe.get_actor_location()
                    point = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(at.x + f.x * 900.0, at.y + f.y * 900.0, at.z), None, None, unreal.Vector(300, 300, 400))
                    if point:
                        me.set_actor_location(unreal.Vector(point.x, point.y, point.z + 96.0), False, True)
                        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=math.degrees(math.atan2(-f.y, -f.x)), roll=0.0))
                        moved = time.time()
            yield
        return False

    replay = subsystem()
    if not replay:
        check("22.4: replay subsystem found", False, "no ShooterReplaySubsystem")
        return
    yield from wait(6.0)
    out["tracks"] = replay.get_track_count()
    out["recorded_s"] = round(replay.get_recorded_seconds(pawn()), 1) if pawn() else 0.0
    check("22.4: every combatant is recorded all the time (10 tracks, several seconds each)", out["tracks"] >= 8 and out["recorded_s"] >= 4.0, out)

    # ---- first elimination: the whole replay
    dead = yield from get_eliminated()
    row = {"dead": bool(dead)}
    if dead:
        yield from frames(3)
        row.update(replay=bool(pc().is_killcam_replay()), active=bool(pc().is_killcam_active()), puppets=replay.get_puppet_count(), hidden=replay.get_hidden_count(), times=[])
        t0 = time.time()
        index = 0
        marks = [0.35, 1.2, 2.0, 2.8, 3.5, 3.95]
        while time.time() - t0 < 6.0 and pc().is_killcam_active():
            if index < len(marks) and time.time() - t0 >= marks[index]:
                row["times"].append(round(replay.get_replay_time(), 2))
                yield from shot("replay_%d" % index)
                index += 1
            row["puppets"] = max(row["puppets"], replay.get_puppet_count())
            yield
        row["seconds"] = round(time.time() - t0, 2)
        row["shots"] = replay.get_replayed_shots()
        yield from wait(0.3)
        row.update(after_puppets=replay.get_puppet_count(), after_hidden=replay.get_hidden_count(), death_screen=pc().get_death_screen() is not None, replays=replay.get_replay_count())
        yield from shot("replay_after")
    out["runs"].append(row)
    check("22.4: the killcam shows the elimination again (a replay of three seconds or more, puppets of the combatants, time running)",
          dead and row.get("replay") and row.get("puppets", 0) >= 2 and row.get("seconds", 0) >= 3.0 and len(row.get("times", [])) >= 4 and row["times"][-1] > row["times"][0] + 2.0, row)
    check("22.4: the shots of the elimination are replayed", dead and row.get("shots", 0) >= 1, row)
    check("22.4: the combatants of the present are hidden during the replay and come back after it, the death screen follows",
          dead and row.get("hidden", 0) >= 5 and row.get("after_hidden") == 0 and row.get("after_puppets") == 0 and row.get("death_screen"), row)

    # ---- second elimination: skipped
    t0 = time.time()
    while time.time() - t0 < 12.0 and (pawn() is None or pawn().is_dead()):
        yield
    yield from wait(2.5)
    dead = yield from get_eliminated()
    row = {"dead": bool(dead)}
    if dead:
        yield from wait(0.8)
        row["replay"] = bool(pc().is_killcam_replay())
        pc().skip_killcam()
        yield from frames(4)
        row.update(active_after_skip=bool(pc().is_killcam_active()), after_puppets=replay.get_puppet_count(), after_hidden=replay.get_hidden_count(), death_screen=pc().get_death_screen() is not None)
        yield from shot("replay_skipped")
    out["runs"].append(row)
    check("22.4: the replay can be skipped (death screen at once)", dead and row.get("replay") and not row.get("active_after_skip") and row.get("after_puppets") == 0 and row.get("death_screen"), row)
    measure("replay", out)


def test_armory():
    """The armory of the main menu: its entry, every weapon on its stage, the attachments mounted and taken off, the
    choice kept by the progression. One capture per weapon with its attachments and one without. Runs on the main menu
    level."""
    if world().get_name() != "MainMenu":
        yield from find_world(("MainMenu",))
    yield from wait(3.0)
    menu = None
    for obj in unreal.ObjectIterator(unreal.ShooterMainMenuUI):
        if "Default__" not in obj.get_name() and obj.get_world() == world():
            menu = obj
    if not menu:
        check("22.3: main menu found", False, "no ShooterMainMenuUI")
        return
    yield from shot("armory_menu")
    prog = progression()
    prog.test_set_total_xp(unreal.ShooterProgression.get_xp_for_level(8))
    entry = menu.find_named_widget("ArmoryButton") if hasattr(menu, "find_named_widget") else None
    if entry:
        entry.click()
    else:
        menu.show_armory(True)
    yield from wait(1.5)
    armory = menu.get_armory()
    check("22.3: the ARMURERIE entry of the menu opens the armory", bool(entry) and menu.is_armory_shown(), {"entry": bool(entry), "shown": menu.is_armory_shown()})
    if not menu.is_armory_shown():
        menu.show_armory(True)
        yield from wait(1.0)
    out = {}
    names = ("Grip", "Suppressor", "Sight")
    count = armory.get_weapon_count()
    for _ in range(count):
        key = str(armory.get_shown_weapon())
        # everything mounted, then everything taken off, then mounted again (the state the next match starts with)
        for name in names:
            if not prog.is_attachment_mounted(key, name):
                armory.toggle_attachment(name)
        yield from wait(1.6)
        row = {"with": armory.describe_preview()}
        yield from shot("armory_%s_with" % key)
        for name in names:
            if prog.is_attachment_mounted(key, name):
                armory.toggle_attachment(name)
        yield from wait(1.2)
        row["without"] = armory.describe_preview()
        row["removed_saved"] = [n for n in names if not prog.is_attachment_mounted(key, n)]
        yield from shot("armory_%s_without" % key)
        for name in names:
            armory.toggle_attachment(name)
        row["mounted_again"] = [n for n in names if prog.is_attachment_mounted(key, n)]
        out[key] = row
        armory.browse(1)
        yield from wait(0.6)
    measure("armory", out)
    shown = [k for k, r in out.items() if r["with"]]
    check("22.3: every weapon of the classes is shown on the stage of the armory (%d)" % count, count >= 5 and len(shown) == count, {k: r["with"] for k, r in out.items()})
    dressed = [k for k, r in out.items() if "suppressor" in r["with"] and "grip" in r["with"]]
    # the reflex sight goes on the weapons without their own optic (not on the scope of the SR96 nor on the holographic sight of the rifle)
    own = ("SR96", "Rifle")
    sighted = [k for k, r in out.items() if "sight" in r["with"]]
    check("22.3: the attachments mounted are on the weapon shown (grip and suppressor on every primary weapon, sight on those without their own optic)",
          len(dressed) >= 4 and sorted(sighted) == sorted(k for k in dressed if k not in own), {k: r["with"] for k, r in out.items()})
    check("22.3: an attachment taken off leaves the weapon shown, and the choice is kept by the progression",
          all(not any(w in r["without"] for w in ("grip", "suppressor", "sight")) for r in out.values()) and all(len(r["removed_saved"]) == 3 for k, r in out.items() if k in dressed),
          {k: [r["without"], r["removed_saved"]] for k, r in out.items()})
    back = armory.find_named_widget("ArmoryBackButton")
    if back:
        back.click()
    yield from wait(1.0)
    check("22.3: RETOUR goes back to the menu", not menu.is_armory_shown(), menu.is_armory_shown())


def test_wvfix():
    """Aiming and sprint of chosen weapons with several values tried in one session: SF_WVF_SET is a JSON file
    {weapon: {"ads": [eye distance in cm, ...], "sprint": [{"name", "loc": [x, y, z], "rot": [pitch, yaw, roll]}, ...]}}.
    0 for an eye distance and a sprint entry without loc keep the values of the weapon."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    sets = json.load(open(os.environ["SF_WVF_SET"], encoding="utf-8"))
    views = {v["name"]: v for v in data["raw"].get("views", [])}
    sun = views.get(os.environ.get("SF_WV_SUN", "p1_lane_b_from_base"))
    yaw = sun["yaw"]
    forward = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)

    def go(p):
        x, y, z = sun["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=sun["pitch"], yaw=yaw, roll=0.0))

    for class_id, option, name in [w for w in WEAPONS if w[2] in sets]:
        p = yield from respawn_as(class_id, option)
        for b in live_bots():
            freeze(b)
            b.set_actor_hidden_in_game(True)
            b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
        feel = p.get_component_by_class(unreal.ShooterWeaponFeelComponent)
        go(p)
        yield from wait(1.0)
        check("21.7: %s in hand" % name, weapon_name(p.get_current_weapon()) == name, weapon_name(p.get_current_weapon()))
        for distance in sets[name].get("ads", []):
            feel.test_set_aim_eye_distance(float(distance))
            go(p)
            p.do_start_aiming()
            yield from wait(0.9)
            console("shot showui")
            log["shots"].append("wvf_%s_ads_%02d" % (name, int(distance)))
            save()
            yield from frames(8)
            p.do_stop_aiming()
            yield from wait(0.6)
        feel.test_set_aim_eye_distance(0.0)
        for entry in sets[name].get("sprint", []):
            loc, rot = entry.get("loc"), entry.get("rot", [0, 0, 0])
            feel.test_set_sprint_lift(loc is not None, unreal.Vector(*(loc or [0, 0, 0])), unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]))
            go(p)
            yield from wait(0.5)
            p.do_start_sprint()
            t0 = time.time()
            taken = False
            while time.time() - t0 < 1.5:
                p.add_movement_input(forward, 1.0, False)
                if not taken and time.time() - t0 >= 1.1:
                    console("shot showui")
                    log["shots"].append("wvf_%s_sprint_%s" % (name, entry["name"]))
                    save()
                    taken = True
                yield
            p.do_stop_sprint()
            yield from wait(0.5)
        feel.test_set_sprint_lift(False, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))


def test_autoplay():
    """A whole match played by the automatic player of the game (UShooterAutoPlayComponent): it walks the lanes, fights,
    takes flags, reloads, changes weapon and uses its kill streaks, and keeps a journal of the match. The part waits for
    the result, then reads the journal and gives the measures of rhythm (Tools/Tests/autoplay_metrics.py). The match needs
    a score or a time limit. SF_AUTO_SHOTS: seconds between two screenshots (2, 0 for none), SF_AUTO_SKILL (0.5),
    SF_AUTO_IDLE=1: the player stands still, SF_AUTO_SECONDS: longest wait, SF_AUTO_RECORD=1: the output of the game is
    recorded to SF_AUDIO_DIR/<tag>.wav with the general volume at SF_AUDIO_MASTER percent (launch with -Volume 1.0)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(1.0)
    import sys as sys_
    here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:/Dev/Projects/StrikeForce/Tools/Tests"
    if here not in sys_.path:
        sys_.path.insert(0, here)
    import importlib
    import autoplay_metrics
    importlib.reload(autoplay_metrics)
    shots = float(os.environ.get("SF_AUTO_SHOTS", "2"))
    skill = float(os.environ.get("SF_AUTO_SKILL", "0.5"))
    idle = os.environ.get("SF_AUTO_IDLE", "") == "1"
    limit = float(os.environ.get("SF_AUTO_SECONDS", "420"))
    record = os.environ.get("SF_AUTO_RECORD", "") == "1"
    folder = os.environ.get("SF_AUDIO_DIR", os.path.join(OUT_DIR, "audio"))
    lib = unreal.StrikeForceAudioTestLibrary
    auto = pc().start_auto_play(TAG, shots, False, skill, idle)
    if os.environ.get("SF_AUTO_PROFILE", ""):
        auto.set_profile(os.environ["SF_AUTO_PROFILE"])
    # Lot 24: SF_AUTO_LOOKAHEAD=0, the view along the next point of the path only (as before the Lot 24, to compare)
    auto.set_look_ahead(os.environ.get("SF_AUTO_LOOKAHEAD", "1") != "0")
    # Lot 24: SF_AUTO_WATCH=0, on a flag it holds alone the player keeps the yaw it came in with (as before)
    auto.set_watch(os.environ.get("SF_AUTO_WATCH", "1") != "0")
    if record:
        os.makedirs(folder, exist_ok=True)
        unreal.GameUserSettings.get_game_user_settings().set_volume_percent(unreal.StrikeForceVolume.MASTER, int(os.environ.get("SF_AUDIO_MASTER", "6")))
        lib.start_output_recording(world(), limit + 10.0)
    record_start = unreal.GameplayStatics.get_time_seconds(world())
    voice = announcer()
    if voice:
        voice.reset_counters()
    t0 = time.time()
    frames_ = 0
    worst = 0.0
    last = t0
    while time.time() - t0 < limit and not auto.is_finished():
        now = time.time()
        worst = max(worst, now - last)
        last = now
        frames_ += 1
        yield
    seconds = time.time() - t0
    if record:
        lib.stop_output_recording(world(), TAG, folder)
    yield from wait(1.5)
    path = str(auto.get_journal_path())
    try:
        journal = json.load(open(path, encoding="utf-8"))
    except Exception as error:
        check("22.1: journal of the automatic player written", False, "%s: %s" % (path, error))
        return
    m = autoplay_metrics.metrics(journal)
    m["fps"] = round(frames_ / max(seconds, 0.1), 1)
    m["worst_frame_ms"] = round(worst * 1000.0, 1)
    m["journal"] = path
    m["shot_folder"] = str(auto.get_shot_folder())
    if voice:
        m["announcer_lines"] = [s for s in str(voice.get_spoken_log()).split(",") if s]
        # where each line is in the recording: name, seconds after the start of the recording, length
        m["voice_timeline"] = [[n, round(float(a) - record_start, 2), float(d)] for n, a, d in (s.split("@") for s in str(voice.get_spoken_timeline()).split(",") if s)]
    m["recorded"] = os.path.join(folder, TAG + ".wav") if record else None
    measure("autoplay", m)
    check("22.1: the automatic player played the match to its result", bool(auto.is_finished()) and m["final"], {"seconds": m["seconds"], "final": m["final"]})
    if not idle:
        check("22.1: the automatic player moves, fights and scores (distance, contacts, eliminations)",
              m["distance_m"] > 200 and m["contacts"] >= 3 and m["kills"] >= 1, {k: m[k] for k in ("distance_m", "contacts", "kills", "deaths", "reloads", "switches", "streaks", "flags", "stuck")})
    for name, ok in m["criteria"].items():
        check("22.2 rhythm: " + name, ok, {k: m[k] for k in ("mean_gap_s", "longest_gap_s", "gaps_over_45_s", "mean_life_s", "lives", "score_mine", "score_theirs", "score_gap", "won")})


def test_inputkeys():
    """Keys and gamepad buttons given to the game viewport as the window gives them (UShooterUITestLibrary.SendKey and
    SendAxis): each one goes through the input mappings of the player to its action, and the effect is read on the game.
    Jump, fire, aim, reload, move, sprint, then the key of the kill streaks (G) and its gamepad button after the
    eliminations that earn them. Needs a team match with enemies (Bots=5)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    ui = unreal.ShooterUITestLibrary
    p = pawn()
    p.test_set_invulnerable(True)
    out = {}

    def key(name):
        k = unreal.Key()
        k.import_text(name)
        return k

    def press(name, seconds):
        ui.send_key(world(), key(name), True)
        yield from wait(seconds)

    def release(name):
        ui.send_key(world(), key(name), False)
        yield from frames(3)

    def axis(name, value, seconds):
        t0 = time.time()
        while time.time() - t0 < seconds:
            ui.send_axis(world(), key(name), value)
            yield

    # the keys of each action: the mappings the character makes at run time (weapons, keys chosen by the player) and
    # those of the mapping context assets of the project
    bound = {}
    for pair in [x for x in str(p.describe_input_mappings()).split(";") if "=" in x]:
        action, names = pair.split("=", 1)
        bound.setdefault(action, [])
        bound[action] += [n for n in names.split("|") if n not in bound[action]]
    for asset in ("/Game/Input/IMC_Default", "/Game/Input/IMC_MouseLook", "/Game/Variant_Shooter/Input/IMC_Weapons"):
        try:
            for mapping in unreal.load_asset(asset).get_editor_property("mappings"):
                action = mapping.get_editor_property("action")
                name = str(mapping.get_editor_property("key").export_text())
                if "KeyName=" in name:
                    name = name.split("KeyName=")[1].strip('")( ')
                # the game keeps the mouse and the gamepad of these assets; their keyboard keys are replaced by the keys
                # the player chose (the character maps them)
                if action and (name.startswith("Gamepad") or "Mouse" in name) and name not in bound.setdefault(action.get_name(), []):
                    bound[action.get_name()].append(name)
        except Exception as error:
            out.setdefault("mappings_error", []).append("%s: %s" % (asset, error))
    out["mappings"] = bound

    def keys_of(*words):
        found = []
        for action, names in bound.items():
            if any(w.lower() in action.lower() for w in words):
                found += names
        return found

    # an open place, so that every direction can be walked (the spawn points stand against walls)
    home = p.get_actor_location()
    data = builder_checks() if CHECKS_JSON else None
    for v in (data or {}).get("raw", {}).get("views", []):
        if v["name"] == "p2_lane_c_yard":
            home = unreal.Vector(v["p"][0], v["p"][1] - 250.0, v["p"][2] + 100.0)
    move = p.get_component_by_class(unreal.CharacterMovementComponent)

    def reset():
        cur = pawn()
        cur.set_actor_location(home, False, True)
        cur.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()

    results = {}

    def note_result(action, name, ok, detail=""):
        results.setdefault(action, {})[name] = bool(ok)
        check("22.1 input: %s by %s" % (action, name), ok, detail)

    # jump
    for name in keys_of("jump"):
        reset()
        yield from wait(0.4)
        yield from press(name, 0.12)
        fell = False
        t0 = time.time()
        while time.time() - t0 < 0.5:
            fell = fell or move.is_falling()
            yield
        yield from release(name)
        note_result("jump", name, fell)
        yield from wait(0.8)

    # fire: the magazine goes down
    for name in keys_of("shoot", "fire"):
        reset()
        w = pawn().get_current_weapon()
        before = w.get_bullet_count()
        if "Axis" in name:
            yield from axis(name, 1.0, 0.35)
            yield from axis(name, 0.0, 0.1)
        else:
            yield from press(name, 0.35)
            yield from release(name)
        yield from wait(0.3)
        note_result("fire", name, w.get_bullet_count() < before, "%d then %d rounds" % (before, w.get_bullet_count()))

    # reload, after the shots above
    for name in keys_of("reload"):
        w = pawn().get_current_weapon()
        if w.get_bullet_count() >= w.get_magazine_size():
            pawn().do_start_firing()
            yield from wait(0.3)
            pawn().do_stop_firing()
            yield from wait(0.3)
        yield from press(name, 0.1)
        seen = False
        t0 = time.time()
        while time.time() - t0 < 0.8:
            seen = seen or w.is_reloading()
            yield
        yield from release(name)
        note_result("reload", name, seen)
        yield from wait(3.2)

    # aim
    for name in keys_of("aim"):
        if "Axis" in name:
            t0 = time.time()
            seen = False
            while time.time() - t0 < 0.6:
                ui.send_axis(world(), key(name), 1.0)
                seen = seen or pawn().is_aiming()
                yield
            yield from axis(name, 0.0, 0.1)
        else:
            yield from press(name, 0.5)
            seen = pawn().is_aiming()
            yield from release(name)
        note_result("aim", name, seen)
        yield from wait(0.5)

    # move: keys and sticks
    for name in keys_of("move"):
        reset()
        yield from wait(0.3)
        a = pawn().get_actor_location()
        if name.startswith("Gamepad"):
            yield from axis(name, 1.0, 0.7)
            yield from axis(name, 0.0, 0.1)
        else:
            yield from press(name, 0.7)
            yield from release(name)
        b = pawn().get_actor_location()
        walked = math.hypot(b.x - a.x, b.y - a.y)
        note_result("move", name, walked > 60.0, "%.0f cm" % walked)
        yield from wait(0.3)

    # sprint: forward held, then the sprint key
    forward = next((n for n in keys_of("move") if not n.startswith("Gamepad")), None)
    for name in keys_of("sprint"):
        reset()
        yield from wait(0.3)
        seen = False
        t0 = time.time()
        if forward:
            ui.send_key(world(), key(forward), True)
        while time.time() - t0 < 1.2:
            if name.startswith("Gamepad"):
                ui.send_axis(world(), key("Gamepad_LeftY"), 1.0)
            if time.time() - t0 > 0.3:
                ui.send_key(world(), key(name), True)
            seen = seen or pawn().is_sprinting()
            yield
        ui.send_key(world(), key(name), False)
        if forward:
            ui.send_key(world(), key(forward), False)
        yield from axis("Gamepad_LeftY", 0.0, 0.1)
        note_result("sprint", name, seen)
        yield from wait(0.4)

    # crouch: down, then up again with the same key
    for name in keys_of("crouch"):
        reset()
        yield from wait(0.4)
        yield from press(name, 0.1)
        yield from release(name)
        yield from wait(0.5)
        down = pawn().is_player_crouching()
        yield from press(name, 0.1)
        yield from release(name)
        yield from wait(0.5)
        note_result("crouch", name, down and not pawn().is_player_crouching(), {"down": down, "up_again": not pawn().is_player_crouching()})

    # weapon slots: the sidearm, then the primary again
    for second, first in (("Two", "One"),):
        if "IA_EquipSecondary_Default" in bound:
            yield from press(second, 0.1)
            yield from release(second)
            yield from wait(1.6)
            got = weapon_name(pawn().get_current_weapon())
            yield from press(first, 0.1)
            yield from release(first)
            yield from wait(1.6)
            note_result("weapon slots", second + " then " + first, got == "Pistol" and weapon_name(pawn().get_current_weapon()) != "Pistol",
                        {"after_" + second: got, "after_" + first: weapon_name(pawn().get_current_weapon())})

    # kill streaks: three eliminations earn the drone, the key G uses it; two more earn the strike, the gamepad uses it
    def eliminate(count):
        done = 0
        t0 = time.time()
        while done < count and time.time() - t0 < 40.0:
            me = pawn()
            for foe in [b for b in live_bots() if b.get_team_byte() != me.get_team_byte()]:
                freeze(foe)
                l = me.get_actor_location()
                foe.set_actor_location(unreal.Vector(l.x + 600.0, l.y, l.z + 20.0), False, True)
                yield from frames(3)
                unreal.GameplayStatics.apply_damage(foe, 1000.0, pc(), me, None)
                if foe.is_dead():
                    done += 1
                    if done >= count:
                        break
            yield from wait(0.6)
        return done

    reset()
    yield from eliminate(3)
    yield from wait(0.5)
    ready = pc().is_uav_ready()
    yield from press("G", 0.1)
    yield from release("G")
    yield from wait(0.3)
    note_result("kill streak (drone)", "G", ready and pc().is_uav_active() and not pc().is_uav_ready(), {"ready_before": ready, "drone_on_line": pc().is_uav_active()})
    yield from eliminate(2)
    yield from wait(0.5)
    ready = pc().is_airstrike_ready()
    pc().set_control_rotation(unreal.Rotator(pitch=-8.0, yaw=pc().get_control_rotation().yaw, roll=0.0))
    yield from press("Gamepad_DPad_Right", 0.1)
    yield from release("Gamepad_DPad_Right")
    yield from wait(0.4)
    note_result("kill streak (air strike)", "Gamepad_DPad_Right", ready and not pc().is_airstrike_ready() and pc().get_last_airstrike() is not None,
                {"ready_before": ready, "ready_after": pc().is_airstrike_ready()})
    out["results"] = results
    out["actions_without_a_gamepad_key"] = sorted(a for a, names in bound.items() if not any(n.startswith("Gamepad") for n in names))
    out["actions_without_a_keyboard_or_mouse_key"] = sorted(a for a, names in bound.items() if all(n.startswith("Gamepad") for n in names))
    measure("inputkeys", out)


def test_savecheck():
    """The progression kept across a restart of the game, in two launches. SF_SAVE_STEP=write: the experience is set to
    level 4, the match ends (which saves), and what the game holds is noted in Saved/<lot>/savecheck.json.
    SF_SAVE_STEP=read, in a new launch: the game must hold the same experience, level and unlocks, read from the disk, and
    the unlocked AK-47 can be taken. Launch both with the same -SaveSet of run_probe.ps1 (the saves of the player are put
    back after each launch)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    step = os.environ.get("SF_SAVE_STEP", "write")
    path = os.path.join(OUT_DIR, "savecheck.json")
    prog = progression()
    names = ("Grip", "Shotgun", "Suppressor", "LMG", "Sight")
    slot = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "SaveGames", str(unreal.ShooterProgression.get_save_slot_name()) + ".sav")

    def held():
        return {"xp": prog.get_total_xp(), "level": prog.get_level(), "unlocked": {n: bool(prog.is_unlocked(n)) for n in names}}

    if step == "write":
        # Lot 25: level 5, the MLR-46 (Assault, second weapon) is unlocked, the reflex sight (level 6) is not
        prog.test_set_total_xp(unreal.ShooterProgression.get_xp_for_level(5) + 123)
        before = prog.get_total_xp()
        gm().test_end_match()
        yield from wait(2.5)
        state_ = held()
        state_["file_seconds"] = os.path.getmtime(slot) if os.path.exists(slot) else None
        json.dump(state_, open(path, "w", encoding="utf-8"))
        check("22.1 save: the end of a match adds its experience and writes the progression to the disk",
              state_["xp"] > before and os.path.exists(slot) and time.time() - os.path.getmtime(slot) < 30.0, {"before": before, "held": state_, "file": slot})
    else:
        saved = json.load(open(path, encoding="utf-8"))
        now = held()
        check("22.1 save: experience, level and unlocks are back after the game was closed and launched again",
              now["xp"] == saved["xp"] and now["level"] == saved["level"] and now["unlocked"] == saved["unlocked"] and now["level"] >= 5,
              {"written": {k: saved[k] for k in ("xp", "level", "unlocked")}, "read": now})
        gi().set_selected_class("Assault")
        gi().set_selected_primary_index("Assault", 1)
        cur = pawn()
        unreal.GameplayStatics.apply_damage(cur, 1000.0, None, None, None)
        t0 = time.time()
        while time.time() - t0 < 14.0 and (pawn() is None or pawn() == cur or pawn().is_dead()):
            yield
        yield from wait(2.0)
        got = weapon_name(pawn().get_current_weapon())
        w = pawn().get_current_weapon()
        check("22.1 save: the MLR-46 unlocked before the restart can be taken, with the grip and the suppressor of the level",
              got == "LMG" and w.has_grip() and w.has_suppressor() and not w.has_sight(), {"weapon": got, "grip": w.has_grip(), "suppressor": w.has_suppressor(), "sight": w.has_sight()})
    measure("savecheck_" + step, held())


def test_autoseries():
    """Several matches in a row played by the automatic player, in one launch: the series says whether the rhythm and the
    balance hold (Tools/Tests/autoplay_metrics.py): mean time between two fights, longest time without contact, mean
    life, share of close matches, share of matches won. What the bots did as a team is counted over all their lives
    (callouts heard, suppressive bursts, waits behind cover, exits of cover, escapes from a strike, moves on an order).
    SF_SERIES_COUNT: matches (5). SF_AUTO_SKILL, SF_AUTO_IDLE=1 as for autoplay. SF_SERIES_SHOTS: seconds between two
    screenshots of the first match (0: none). SF_SERIES_SECONDS: longest wait per match (330). SF_SERIES_BALANCE=0 and
    SF_SERIES_ORDERS=0 switch the evening out of the match and the team orders off (comparisons). SF_SERIES_OBJECTS=1:
    a census of the objects at the start of each match after the first."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    # the difficulty the bots really play with (the balance asset), kept with the result
    try:
        balance = unreal.load_asset("/Game/Variant_Shooter/Data/DA_SF_Balance")
        normal = balance.get_editor_property("normal_bots")
        measure("normal_bots", {k: round(float(normal.get_editor_property(k)), 3) for k in
                                ("reaction_time", "initial_aim_error", "settled_aim_error", "aim_settle_time", "player_focus_holders", "unfocused_aim_scale")})
    except Exception as error:
        measure("normal_bots", {"error": str(error)})
    import sys as sys_
    here = "C:/Dev/Projects/StrikeForce/Tools/Tests"
    if here not in sys_.path:
        sys_.path.insert(0, here)
    import importlib
    import autoplay_metrics
    importlib.reload(autoplay_metrics)
    count = int(os.environ.get("SF_SERIES_COUNT", "5"))
    skill = float(os.environ.get("SF_AUTO_SKILL", "0.5"))
    idle = os.environ.get("SF_AUTO_IDLE", "") == "1"
    shots = float(os.environ.get("SF_SERIES_SHOTS", "0"))
    limit = float(os.environ.get("SF_SERIES_SECONDS", "330"))
    COUNTERS = (("callouts_heard", "get_callouts_heard"), ("suppressions", "get_suppressions"), ("cover_heals", "get_cover_heals"), ("peeks", "get_peeks"),
                ("danger_escapes", "get_danger_escapes"), ("buddy_moves", "get_buddy_moves"), ("ordered_moves", "get_ordered_moves"), ("flanks", "get_flanks"),
                ("retreats", "get_retreats"), ("cover_takes", "get_cover_takes"), ("idle_rescues", "get_idle_rescues"), ("unsticks", "get_unsticks"),
                ("wave_waits", "get_wave_waits"), ("orders_kept", "get_orders_kept"))
    rows = []
    totals = {name: 0 for name, _ in COUNTERS}
    roles = {}
    intents = {}
    scales = [1.0, 1.0, 1.0, 1.0]
    respawn_scales = [1.0, 1.0]
    reflex_scales = [1.0, 1.0]
    weather_sight = None
    inactive = 0
    samples = 0
    orders_seen = []

    def squad():
        for obj in unreal.ObjectIterator(unreal.ShooterSquadSubsystem):
            try:
                if "Default__" not in obj.get_name() and obj.get_world() == world():
                    return obj
            except Exception:
                pass
        return None

    for index in range(count):
        yield from wait(1.0)
        t_wait = time.time()
        while time.time() - t_wait < 25.0 and (pc() is None or pc().get_controlled_pawn() is None):
            yield
        tag = "%s_%d" % (TAG, index)
        auto = pc().start_auto_play(tag, shots if index == 0 else 0.0, False, skill, idle)
        # Lot 23: a named level of player (beginner, average, good)
        if os.environ.get("SF_AUTO_PROFILE", ""):
            auto.set_profile(os.environ["SF_AUTO_PROFILE"])
        auto.set_look_ahead(os.environ.get("SF_AUTO_LOOKAHEAD", "1") != "0")
        auto.set_watch(os.environ.get("SF_AUTO_WATCH", "1") != "0")
        team = squad()
        if team:
            team.set_balance_enabled(os.environ.get("SF_SERIES_BALANCE", "1") != "0")
            team.set_orders_enabled(os.environ.get("SF_SERIES_ORDERS", "1") != "0")
        lives = {}
        t0 = time.time()
        last = t0
        while time.time() - t0 < limit and not auto.is_finished():
            now = time.time()
            if now - last >= 0.5:
                last = now
                samples += 1
                for c in controllers():
                    try:
                        name = c.get_name()
                        entry = lives.setdefault(name, {})
                        for key, getter in COUNTERS:
                            entry[key] = max(entry.get(key, 0), getattr(c, getter)())
                        if weather_sight is None and hasattr(c, "get_weather_sight_scale"):
                            weather_sight = round(c.get_weather_sight_scale(), 2)
                        role = str(c.get_squad_role_name())
                        if role:
                            roles[role] = roles.get(role, 0) + 1
                        intent = str(c.get_intent_name())
                        intents[intent] = intents.get(intent, 0) + 1
                    except Exception:
                        pass
                if team:
                    a, b = team.get_aim_error_scale(0), team.get_aim_error_scale(1)
                    scales = [min(scales[0], a), max(scales[1], a), min(scales[2], b), max(scales[3], b)]
                    if hasattr(team, "get_respawn_scale"):
                        ra, rb = team.get_respawn_scale(0), team.get_respawn_scale(1)
                        respawn_scales = [min(respawn_scales[0], ra, rb), max(respawn_scales[1], ra, rb)]
                    if hasattr(team, "get_reflex_scale"):
                        fa, fb = team.get_reflex_scale(0), team.get_reflex_scale(1)
                        reflex_scales = [min(reflex_scales[0], fa, fb), max(reflex_scales[1], fa, fb)]
                    inactive += 1 if team.is_player_inactive() else 0
                    if samples % 40 == 20 and len(orders_seen) < 8:
                        orders_seen.append([str(team.describe_orders(0)), str(team.describe_orders(1))])
            yield
        for entry in lives.values():
            for key, _ in COUNTERS:
                totals[key] += entry.get(key, 0)
        reports = team.get_report_count() if team else 0
        dangers = team.get_danger_count() if team else 0
        yield from wait(1.5)
        try:
            m = autoplay_metrics.metrics(json.load(open(str(auto.get_journal_path()), encoding="utf-8")))
        except Exception as error:
            check("22.2: journal of match %d" % index, False, error)
            break
        m["reports_to_the_team"] = reports
        m["dangers_announced"] = dangers
        # Lot 24: the kills of each weapon in this match and their distances
        m["weapon_ranges"] = weapon_ranges()
        rows.append(m)
        note("match %d: %s %.0f s, score %s to %s, won %s, %d eliminations, %d deaths, mean life %s, mean gap %s, longest gap %s" % (
            index, m["mode"], m["seconds"], m["score_mine"], m["score_theirs"], m["won"], m["kills"], m["deaths"], m["mean_life_s"], m["mean_gap_s"], m["longest_gap_s"]))
        measure("autoseries", {"matches": rows, "partial": True})
        if index + 1 < count:
            # the next match: the same settings, the level loaded again
            old = world()
            gi().launch_match()
            found = yield from find_world(LEVELS, 90.0, old)
            if not found:
                check("22.2: match %d loaded" % (index + 1), False, "the level did not come back")
                break
            if os.environ.get("SF_SERIES_OBJECTS", "") == "1":
                # a census of the objects at the start of each match, after a collection, written to the log of the game:
                # what grows from one match to the next (Tools/Tests/objects_growth.py reads it)
                console("obj gc")
                yield from wait(2.0)
                console("obj list -countsort")
                yield from wait(1.0)
    total_i = max(sum(intents.values()), 1)
    total_r = max(sum(roles.values()), 1)
    series = autoplay_metrics.series(rows) if rows else {}
    bots = {"counters_over_all_lives": totals, "role_share": {k: round(v / total_r, 3) for k, v in sorted(roles.items())},
            "intent_share": {k: round(v / total_i, 3) for k, v in sorted(intents.items(), key=lambda kv: -kv[1])},
            "aim_scale_team0_min_max": [round(scales[0], 2), round(scales[1], 2)], "aim_scale_team1_min_max": [round(scales[2], 2), round(scales[3], 2)],
            "respawn_scale_min_max": [round(respawn_scales[0], 2), round(respawn_scales[1], 2)], "weather_sight_scale": weather_sight,
            "reflex_scale_min_max": [round(reflex_scales[0], 2), round(reflex_scales[1], 2)],
            "share_of_time_player_counted_inactive": round(inactive / max(samples, 1), 3), "orders_seen": orders_seen}
    # Lot 24: the kills of each weapon over the series
    ranges = {}
    for r in rows:
        for key, v in r.get("weapon_ranges", {}).items():
            ranges.setdefault(key, {"kills": 0, "medians_m": []})
            ranges[key]["kills"] += v["kills"]
            ranges[key]["medians_m"].append(v["median_m"])
    bots["weapon_ranges"] = ranges
    measure("autoseries", {"matches": rows, "series": series, "bots": bots, "idle": idle, "skill": skill})
    check("22.2: %d matches played to their result" % count, len(rows) == count and all(r["final"] for r in rows), [r["seconds"] for r in rows])
    for name, ok in series.get("criteria", {}).items():
        check("22.2 series: " + name, ok, {k: v for k, v in series.items() if k != "criteria"})
    if os.environ.get("SF_SERIES_ORDERS", "1") != "0":
        check("22.2: the bots play as a team (roles given, callouts heard, suppressive bursts, exits of cover, moves on an order)",
              len(roles) >= 3 and totals["callouts_heard"] > 20 and totals["suppressions"] > 3 and totals["peeks"] + totals["cover_heals"] > 3 and totals["ordered_moves"] + totals["buddy_moves"] > 3, bots)


def test_streaks():
    """Lot 22, the kill streaks as they are seen: the drone circling in the sky during its watch, the aircraft of the air
    strike crossing over the line of its blasts, what it drops, the debris and the shake of the view. The strike is played
    slowed down so that each of its instants can be captured. Needs a team match with enemies (Bots=5 or more)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    spot = views.get(os.environ.get("SF_LOOP_VIEW", "p1_lane_b_from_base"))
    if not spot:
        check("22.4: a place for the streaks", False, sorted(views))
        return
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    out = {}
    p = pawn()
    p.test_set_invulnerable(True)

    def home():
        p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw, roll=0.0))

    def enemies():
        return [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]

    def stage(bot, ahead, side):
        freeze(bot)
        target = unreal.Vector(sx + fx * ahead - fy * side, sy + fy * ahead + fx * side, sz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(400, 400, 500))
        where = point if point else target
        bot.set_actor_location(unreal.Vector(where.x, where.y, where.z + 96.0), False, True)
        return bot

    def kill_one():
        t0 = time.time()
        while time.time() - t0 < 14.0:
            for foe in enemies():
                stage(foe, 1300.0, 0.0)
                unreal.GameplayStatics.apply_damage(foe, 1000.0, pc(), p, None)
                if foe.is_dead():
                    return True
            yield from wait(0.5)
        return False

    def snap(name):
        console("shot showui")
        log["shots"].append(name)
        save()

    def eye():
        return p.get_component_by_class(unreal.CameraComponent).get_world_location()

    manager = pc().player_camera_manager

    # ---- 1. three eliminations: the drone, and where it is in the sky
    home()
    for k in range(3):
        home()
        yield from kill_one()
        yield from frames(10)
    yield from wait(0.5)
    ready = bool(pc().is_uav_ready())
    used = pc().use_streak()
    t_drone = time.time()
    g_drone = unreal.GameplayStatics.get_time_seconds(world())
    drone = pc().get_last_drone()
    home()
    track = []
    shots_at = [1.2, 3.6, 6.5, 10.0]
    while time.time() - t_drone < 11.0 and drone:
        where = drone.get_drone_location()
        aim_at(where)
        e = eye()
        track.append([round(where.x), round(where.y), round(where.z)])
        if shots_at and time.time() - t_drone >= shots_at[0]:
            shots_at.pop(0)
            yield from frames(3)
            snap("streaks_drone_%d" % (4 - len(shots_at)))
            yield from frames(6)
        yield
    if drone:
        where = drone.get_drone_location()
        e = eye()
        blocked = unreal.SystemLibrary.line_trace_single(world(), e, where, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore_list(), unreal.DrawDebugTrace.NONE, True)
        out["drone"] = {"ready": ready, "used": bool(used), "on_station": bool(drone.is_on_station()), "height_over_player_m": round((where.z - e.z) / 100.0, 1),
                        "distance_m": round((where - e).length() / 100.0, 1), "sight_blocked": blocked is not None,
                        "moved_m": round(math.hypot(track[-1][0] - track[0][0], track[-1][1] - track[0][1]) / 100.0, 1), "uav_active": bool(pc().is_uav_active())}
    else:
        out["drone"] = {"ready": ready, "used": bool(used), "drone": None}
    check("22.4: the drone of the first streak is in the sky during its watch, in sight of the player, and moves",
          bool(drone) and out["drone"]["on_station"] and out["drone"]["height_over_player_m"] > 40.0 and not out["drone"]["sight_blocked"]
          and out["drone"]["moved_m"] > 60.0 and out["drone"]["uav_active"], out["drone"])

    # ---- 2. two more: the air strike, slowed down. The view follows the aircraft, then comes back to the blasts
    for k in range(2):
        home()
        yield from kill_one()
        yield from frames(10)
    yield from wait(0.5)
    t0 = time.time()
    foes = enemies()
    while time.time() - t0 < 16.0 and len(foes) < 2:
        foes = enemies()
        yield
    home()
    group = [stage(foe, 2300.0, -260.0 + 260.0 * i) for i, foe in enumerate(foes[:3])]
    yield from wait(3.5)
    # Lot 24: the state of each bot of the group at the call (a bot just respawned is protected from damage)
    group_state = [{"protected": bool(g.is_spawn_protected()), "hp": round(g.get_current_hp(), 1) if hasattr(g, "get_current_hp") else None} for g in group]
    center = unreal.Vector(sx + fx * 2300.0, sy + fy * 2300.0, sz)
    if group:
        center = unreal.Vector(sum(g.get_actor_location().x for g in group) / len(group), sum(g.get_actor_location().y for g in group) / len(group),
                               sum(g.get_actor_location().z for g in group) / len(group) - 96.0)
    aim_at(center)
    yield from frames(3)
    panes = list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterGlassPane))
    broken0 = sum(1 for g in panes if g.is_broken())
    strike_ready = bool(pc().is_airstrike_ready())
    roll0 = manager.get_camera_rotation().roll
    fov0 = manager.get_fov_angle()
    called = pc().use_streak()
    strike = pc().get_last_airstrike()
    if not strike:
        check("22.4: the air strike is called", False, {"ready": strike_ready, "called": bool(called), "streak": pc().get_kill_streak()})
        return
    slow = float(os.environ.get("SF_STREAK_SLOW", "0.3"))
    unreal.GameplayStatics.set_global_time_dilation(world(), slow)
    approach = strike.get_approach_time()
    g0 = unreal.GameplayStatics.get_time_seconds(world())
    plan = [("aircraft_far", approach - 1.15, True), ("aircraft_near", approach - 0.6, True), ("aircraft_over", approach - 0.28, True),
            ("load_falling", approach - 0.12, False), ("blast_1", approach + 0.06, False), ("blast_3", approach + 0.5, False),
            ("blast_5", approach + 0.9, False), ("debris", approach + 1.35, False), ("after", approach + 2.6, False)]
    path = []
    seen = 0
    debris = 0
    roll = 0.0
    fov = 0.0
    last_shot = -10
    frame = 0
    while plan and unreal.SystemLibrary.is_valid(strike):
        t = unreal.GameplayStatics.get_time_seconds(world()) - g0
        frame += 1
        name, when, follow = plan[0]
        plane = strike.get_aircraft_world_location()
        if strike.is_aircraft_visible():
            seen += 1
            path.append((plane.x, plane.y, plane.z, t))
        if follow:
            aim_at(plane)
        else:
            aim_at(center + unreal.Vector(0, 0, 120.0))
        debris = max(debris, strike.get_debris_count())
        if t > approach - 0.05:
            roll = max(roll, abs(manager.get_camera_rotation().roll - roll0))
            fov = max(fov, abs(manager.get_fov_angle() - fov0))
        if t >= when and frame - last_shot >= 5:
            snap("streaks_" + name)
            last_shot = frame
            plan.pop(0)
        yield
    unreal.GameplayStatics.set_global_time_dilation(world(), 1.0)
    yield from wait(1.0)
    nearest = min((math.hypot(x - center.x, y - center.y) for x, y, z, t in path), default=-1.0)
    flown = math.hypot(path[-1][0] - path[0][0], path[-1][1] - path[0][1]) if len(path) > 1 else 0.0
    height = sum(z for x, y, z, t in path[:10]) / max(len(path[:10]), 1) - center.z if path else 0.0
    blasts = strike.get_blasts_done() if unreal.SystemLibrary.is_valid(strike) else 5
    out["strike"] = {"ready": strike_ready, "called": bool(called), "frames_aircraft_seen": seen, "flown_m": round(flown / 100.0), "nearest_to_center_m": round(nearest / 100.0, 1),
                     "height_m": round(height / 100.0, 1), "blasts": blasts, "debris_most": debris, "view_roll_deg": round(roll, 2), "view_fov_deg": round(fov, 2),
                     "dead": sum(1 for g in group if g.is_dead()), "group": len(group), "panes_broken": sum(1 for g in panes if g.is_broken()) - broken0, "panes": len(panes),
                     "group_at_call": group_state, "strike_hits": strike.get_hits() if unreal.SystemLibrary.is_valid(strike) else None}
    check("22.4: the aircraft of the air strike is seen crossing over the line of the blasts", called and seen > 20 and flown > 20000.0 and 0.0 <= nearest < 3000.0 and height > 5000.0, out["strike"])
    check("22.4: the blasts throw debris and shake the view of the player", blasts == 5 and debris >= 9 and (roll > 0.25 or fov > 0.25), out["strike"])
    check("22.4: the strike still eliminates the group it falls on", out["strike"]["dead"] >= min(2, len(group)) and len(group) >= 1, out["strike"])
    # the watch is counted in the time of the game (the strike was played slowed down)
    t0 = time.time()
    while time.time() - t0 < 45.0 and unreal.GameplayStatics.get_time_seconds(world()) - g_drone < 30.0:
        yield
    out["drone_gone"] = not unreal.SystemLibrary.is_valid(drone) if drone else None
    check("22.4: the drone leaves when its watch is over", out["drone_gone"] is True and not pc().is_uav_active(), {"gone": out["drone_gone"], "uav_active": bool(pc().is_uav_active())})
    measure("streaks", out)


def test_anim():
    """Lot 22, animation of the combatants. Bots: the armed strafe (legs that step sideways and backward while the chest
    keeps its aim), the reload seen on the arms, the kick of a shot, the fall pushed by the shot that eliminated (bullet,
    then blast) with the physics taking the body over. Player: tactical and empty reload, the view jolted by a hit, the
    view carried over an obstacle. SF_ANIM_VIEW: view of the builder to work from (p2_lane_c_yard). Needs enemies (Bots=5
    or more)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    spot = views.get(os.environ.get("SF_ANIM_VIEW", "p1_lane_b_from_base"))
    if not spot:
        check("22.6: a place for the animation tests", False, sorted(views))
        return
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    out = {}
    p = pawn()
    p.test_set_invulnerable(True)
    manager = pc().player_camera_manager

    def home(pitch=-4.0):
        p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0))

    def enemies():
        return [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]

    def stand(bot, ahead, side, facing):
        """A bot frozen in front of the player, on the navigation, turned to `facing`"""
        freeze(bot)
        bot.set_actor_hidden_in_game(False)
        target = unreal.Vector(sx + fx * ahead - fy * side, sy + fy * ahead + fx * side, sz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(400, 400, 500))
        where = point if point else target
        bot.set_actor_location_and_rotation(unreal.Vector(where.x, where.y, where.z + 96.0), unreal.Rotator(pitch=0.0, yaw=facing, roll=0.0), False, True)
        return bot

    def away(bot):
        freeze(bot)
        bot.set_actor_hidden_in_game(True)
        bot.set_actor_location(unreal.Vector(0, 0, -2500), False, True)

    def layer(bot):
        return bot.mesh.get_post_process_instance()

    def snap(name, ui=False):
        console("shot showui" if ui else "shot")
        log["shots"].append(name)
        save()

    def local(bot, bone):
        """Place of a bone in the space of the actor"""
        return unreal.MathLibrary.inverse_transform_location(bot.get_actor_transform(), bot.mesh.get_socket_location(bone))

    home()
    t0 = time.time()
    foes = enemies()
    while time.time() - t0 < 16.0 and len(foes) < 3:
        foes = enemies()
        yield
    if len(foes) < 3:
        check("22.6: three enemies for the animation tests", False, len(foes))
        return
    for b in live_bots():
        away(b)
    # Lot 24: the bots draw their primary weapon among those of their class. The subject of the reload must hold a weapon
    # changed with a magazine on its arms: the shotgun is loaded shell by shell without an arms animation (by design)
    held = {}
    for w in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterWeapon):
        if w.get_owner() and "Pistol" not in weapon_name(w):
            held[w.get_owner().get_name()] = w

    def arms_reload(b):
        w = held.get(b.get_name())
        return bool(w and w.uses_arms_reload_animation() and weapon_name(w) != "LMG")
    foes = sorted(foes, key=lambda b: 0 if arms_reload(b) else 1)
    subject, shot_one, blast_one = foes[0], foes[1], foes[2]

    # ---- 1. the layer and its animations
    stand(subject, 360.0, 0.0, yaw + 180.0)
    yield from wait(0.6)
    aim_at(subject.get_actor_location())
    lay = layer(subject)
    out["animations"] = lay.get_loaded_animation_count() if lay else -1
    check("22.6: the third person layer found its animations (crouch 5, walk 8, jog 8, reload 1, aim 1, falls 6)", out["animations"] == 29, out["animations"])
    if not lay:
        return

    # ---- 2. armed strafe: the bot is given a speed on the spot (its movement is frozen), the legs must step, the chest
    # must stay turned where it was
    movement = subject.get_component_by_class(unreal.CharacterMovementComponent)
    right = subject.get_actor_right_vector()
    ahead = subject.get_actor_forward_vector()
    def weapon_yaw():
        d = subject.mesh.get_socket_location("hand_l") - subject.mesh.get_socket_location("hand_r")
        return math.degrees(math.atan2(d.y, d.x))

    rest_chest = weapon_yaw()
    strafe = {}
    diagonal = ahead * -1.0 - right
    diagonal = diagonal * (300.0 / max(diagonal.length(), 1.0))
    console("sf.Bots.ArmedStrafe 0")
    movement.set_editor_property("velocity", right * 300.0)
    yield from wait(0.9)
    off = []
    t0 = time.time()
    while time.time() - t0 < 1.0:
        movement.set_editor_property("velocity", right * 300.0)
        d = weapon_yaw() - rest_chest
        off.append(abs((d + 180.0) % 360.0 - 180.0))
        yield
    snap("anim_strafe_right_without_layer")
    out["side_step_without_layer_weapon_turn_deg"] = round(max(off), 1)
    console("sf.Bots.ArmedStrafe 1")
    yield from wait(0.3)
    for name, velocity in (("forward", ahead * 300.0), ("right", right * 300.0), ("left", right * -300.0), ("backward", ahead * -300.0), ("right_fast", right * 480.0),
                           ("backward_left", diagonal)):
        movement.set_editor_property("velocity", velocity)
        yield from wait(0.7)
        feet = []
        chest = []
        weight = 0.0
        t0 = time.time()
        shot_done = False
        while time.time() - t0 < 1.1:
            movement.set_editor_property("velocity", velocity)
            f = local(subject, "foot_l")
            feet.append((f.x, f.y, f.z))
            d = weapon_yaw() - rest_chest
            chest.append(abs((d + 180.0) % 360.0 - 180.0))
            weight = max(weight, lay.get_strafe_weight())
            if not shot_done and time.time() - t0 > 0.5:
                snap("anim_strafe_" + name)
                shot_done = True
            yield
        travel = max(math.dist(a, b) for a in feet for b in feet[::4]) if feet else 0.0
        strafe[name] = {"weight": round(weight, 2), "foot_travel_cm": round(travel, 1), "chest_turn_deg": round(max(chest), 1)}
    movement.set_editor_property("velocity", unreal.Vector(0, 0, 0))
    out["strafe"] = strafe
    sideways = [strafe[k] for k in ("right", "left", "backward", "right_fast", "backward_left")]
    check("22.6: a bot that moves sideways or backward steps that way (armed walk and jog), not when it runs forward",
          all(s["weight"] >= 0.95 and s["foot_travel_cm"] > 15.0 for s in sideways) and strafe["forward"]["weight"] <= 0.01, strafe)
    check("22.6: the weapon stays on the facing of the bot in a side step or a backpedal (less than 25 degrees of turn)", all(s["chest_turn_deg"] < 25.0 for s in sideways), strafe)
    yield from wait(0.5)

    # ---- 3. the kick of a shot, then the reload on the arms
    hands_rest = (subject.mesh.get_socket_location("hand_l") - subject.mesh.get_socket_location("hand_r")).length()
    subject.test_fire_at_bone(p, "spine_03")
    kick = 0.0
    for _ in range(4):
        kick = max(kick, lay.get_shot_kick())
        yield
    snap("anim_shot_kick")
    yield from wait(0.4)
    started = subject.test_reload()
    reload_weight = 0.0
    hands = []
    marks = [0.25, 0.5, 0.75]
    t0 = time.time()
    while time.time() - t0 < 6.0:
        w = lay.get_reload_weight()
        reload_weight = max(reload_weight, w)
        hands.append((subject.mesh.get_socket_location("hand_l") - subject.mesh.get_socket_location("hand_r")).length())
        if marks and time.time() - t0 > 0.15 and w > 0.0:
            # the share of the reload is not read here: three captures spread over its first two seconds
            if time.time() - t0 > marks[0] * 2.0 + 0.2:
                snap("anim_reload_%d" % (4 - len(marks)))
                marks.pop(0)
        if time.time() - t0 > 0.5 and w <= 0.0:
            break
        yield
    out["weapon"] = {"shot_kick": round(kick, 2), "reload_started": bool(started), "reload_weight": round(reload_weight, 2), "reload_s": round(time.time() - t0, 2),
                     "hands_rest_cm": round(hands_rest, 1), "hands_most_cm": round(max(hands), 1) if hands else 0.0, "hands_least_cm": round(min(hands), 1) if hands else 0.0}
    check("22.6: a shot kicks the upper body of the bot", kick > 0.3, out["weapon"])
    check("22.6: the reload of a bot is seen on its arms (the left hand leaves the weapon)", started and reload_weight >= 0.95
          and max(abs(max(hands) - hands_rest), abs(min(hands) - hands_rest)) > 6.0, out["weapon"])
    away(subject)

    def drops():
        """Lot 24, cycle 29: the weapons dropped by eliminated bots, lying in the world"""
        cls = getattr(unreal, "ShooterWeaponDrop", None)
        return list(unreal.GameplayStatics.get_all_actors_of_class(world(), cls)) if cls else []

    last_drop = {"actor": None}

    def fall(victim, name, kill):
        """Eliminates `victim` with kill() and follows its body for a second and a half, and the weapon it drops"""
        start = victim.mesh.get_socket_location("pelvis")
        before = set(d.get_name() for d in drops())
        kill()
        t0 = time.time()
        while time.time() - t0 < 8.0 and not victim.is_dead():
            kill()
            yield
        if not victim.is_dead():
            weapon = p.get_current_weapon()
            return {"dead": False, "health": round(victim.get_current_health(), 1), "protected": bool(victim.is_spawn_protected()),
                    "bullets": weapon.get_bullet_count() if weapon else -1, "shots": weapon.get_shot_count() if weapon else -1,
                    "distance_m": round((victim.get_actor_location() - p.get_actor_location()).length() / 100.0, 1)}
        vl = layer(victim)
        first = {"blend": round(victim.get_ragdoll_blend(), 2), "age": round(victim.get_death_age(), 3)}
        yield from frames(3)
        first["playing"] = bool(vl.is_playing_death()) if vl else False
        push = victim.get_death_push()
        blends = []
        marks = [0.04, 0.2, 0.5, 1.3]
        track = []
        t0 = time.time()
        while time.time() - t0 < 1.5:
            blends.append(victim.get_ragdoll_blend())
            new = [d for d in drops() if d.get_name() not in before]
            if new:
                c = new[-1].get_box_center()
                track.append((round(time.time() - t0, 3), round(c.z, 1), bool(new[-1].has_landed()), round(new[-1].get_game_time_since_creation(), 3)))
            if marks and time.time() - t0 >= marks[0]:
                snap("anim_fall_%s_%d" % (name, 5 - len(marks)))
                marks.pop(0)
            yield
        end = victim.mesh.get_socket_location("pelvis")
        moved = end - start
        new = [d for d in drops() if d.get_name() not in before]
        drop = {"found": bool(new)}
        if new:
            d = new[-1]
            last_drop["actor"] = d
            c = d.get_box_center()
            g = ground_z(c.x, c.y, c.z + 30.0, ignore=[d, victim, p])
            drop.update({"landed": bool(d.has_landed()), "landed_at_s": next((t for t, z, l, a in track if l), None), "frames": len(track),
                         "age_s": round(d.get_game_time_since_creation(), 3), "track": track[::4],
                         "z_first": track[0][1] if track else None, "z_last": track[-1][1] if track else None,
                         "gap_to_ground_cm": round(c.z - d.get_half_thickness() - g, 1) if g is not None else None,
                         "half_thickness_cm": round(d.get_half_thickness(), 1),
                         "from_body_cm": round(math.dist((c.x, c.y), (end.x, end.y)), 1)})
        return {"drop": drop, "first": first, "blend_end": round(blends[-1], 2), "blend_least": round(min(blends), 2), "impulse": round(victim.get_death_impulse()),
                "push": [round(push.x, 2), round(push.y, 2), round(push.z, 2)], "moved_cm": round(moved.length(), 1),
                "moved_along_push_cm": round(moved.x * push.x + moved.y * push.y, 1), "dropped_cm": round(start.z - end.z, 1)}

    # ---- 4. eliminated by the bullets of the player: pushed away from him
    stand(shot_one, 1000.0, 0.0, yaw + 180.0)
    yield from wait(3.6)
    home()

    trigger = {"held": False}

    def shoot():
        aim_at(shot_one.get_actor_location() + unreal.Vector(0, 0, 40.0))
        if not trigger["held"]:
            p.do_start_firing()
            trigger["held"] = True

    result = yield from fall(shot_one, "bullet", shoot)
    p.do_stop_firing()
    out["fall_bullet"] = result
    drop = (result or {}).get("drop", {})
    check("24.29: a bot eliminated lets its weapon fall: it lies on the ground within 1.5 s (less than 6 cm above it), within 2 m of the body",
          drop.get("landed") and drop.get("gap_to_ground_cm") is not None and -3.0 < drop["gap_to_ground_cm"] < 6.0 and drop.get("from_body_cm", 999) < 200.0, drop)

    # Lot 24, cycle 29: the player takes ammo from it: seen from 2.5 m, then walked over with an empty reserve
    d = last_drop["actor"]
    weapon = p.get_current_weapon()
    pick = {"drop": bool(d), "weapon": bool(weapon)}
    if d and weapon:
        c = d.get_box_center()
        put_player(c.x - fx * 250.0, c.y - fy * 250.0, yaw, pitch=-24.0)
        yield from wait(0.5)
        snap("anim_drop_ground")
        yield from frames(4)
        put_player(c.x - fx * 120.0, c.y - fy * 120.0, yaw, pitch=-38.0)
        yield from wait(0.4)
        snap("anim_drop_near")
        yield from frames(4)
        weapon.set_reserve_ammo(0)
        taken = p.get_dropped_ammo_taken()
        put_player(c.x - fx * 30.0, c.y - fy * 30.0, yaw, pitch=-40.0)
        t0 = time.time()
        while time.time() - t0 < 1.5 and p.get_dropped_ammo_taken() == taken:
            yield
        pick.update({"taken": p.get_dropped_ammo_taken() - taken, "reserve": weapon.get_reserve_ammo(), "magazine": weapon.get_magazine_size(),
                     "drop_gone": not unreal.SystemLibrary.is_valid(d), "after_s": round(time.time() - t0, 2)})
        snap("anim_drop_taken")
        yield from frames(4)
        home()
    out["drop_pickup"] = pick
    check("24.29: walking over the weapon of an eliminated bot fills the reserve again and the weapon goes", pick.get("taken") == 1 and pick.get("reserve", 0) > 0
          and pick.get("drop_gone"), pick)
    toward = unreal.Vector(fx, fy, 0.0)
    check("22.6: a bot eliminated by a bullet falls the way the bullet went, the physics taking over the animation of the fall",
          bool(result) and "first" in result and result["first"]["playing"] and result["first"]["blend"] < 0.9 and result["blend_end"] >= 0.99 and result["impulse"] > 0
          and result["push"][0] * toward.x + result["push"][1] * toward.y > 0.7 and result["dropped_cm"] > 30.0 and result["moved_along_push_cm"] > -10.0, result)

    # ---- 5. eliminated by a blast (what hurts is not a combatant): thrown
    stand(blast_one, 1000.0, 220.0, yaw + 180.0)
    yield from wait(3.6)
    home()
    aim_at(blast_one.get_actor_location())
    source = unreal.GameplayStatics.get_game_state(world())

    def blast():
        unreal.GameplayStatics.apply_damage(blast_one, 1000.0, pc(), p.get_current_weapon() or source, None)

    result = yield from fall(blast_one, "blast", blast)
    out["fall_blast"] = result
    check("22.6: a bot eliminated by a blast is thrown further than by a bullet", bool(result) and "first" in result and result["impulse"] > (out["fall_bullet"] or {}).get("impulse", 1.0e9)
          and result["moved_cm"] > 80.0 and result["blend_end"] >= 0.99, result)

    # ---- 6. the player: tactical reload (rounds left) and reload of an empty weapon
    for b in live_bots():
        away(b)
    home(-2.0)
    yield from wait(0.5)
    w = p.get_current_weapon()
    p.do_start_firing()
    yield from wait(0.35)
    p.do_stop_firing()
    yield from wait(0.3)
    left = w.get_bullet_count()
    p.do_reload()
    yield from frames(2)
    tactical = {"bullets_left": left, "reloading": bool(w.is_reloading()), "empty": bool(w.is_empty_reload()), "time": round(w.get_active_reload_time(), 2)}
    t0 = time.time()
    while time.time() - t0 < 8.0 and w.is_reloading():
        yield
    tactical["measured"] = round(time.time() - t0, 2)
    yield from wait(0.4)
    p.do_start_firing()
    t0 = time.time()
    while time.time() - t0 < 12.0 and w.get_bullet_count() > 0:
        yield
    p.do_stop_firing()
    t0 = time.time()
    while time.time() - t0 < 2.0 and not w.is_reloading():
        p.do_reload()
        yield
    empty = {"reloading": bool(w.is_reloading()), "empty": bool(w.is_empty_reload()), "time": round(w.get_active_reload_time(), 2)}
    t0 = time.time()
    marks = [0.5, 0.9]
    while time.time() - t0 < 8.0 and w.is_reloading():
        if marks and w.get_reload_progress() >= marks[0]:
            snap("anim_reload_empty_%d" % (3 - len(marks)), True)
            marks.pop(0)
        yield
    empty["measured"] = round(time.time() - t0, 2)
    out["reloads"] = {"tactical": tactical, "empty": empty}
    check("22.6: a reload with rounds left takes 85 % of the time of the reload of an empty weapon",
          tactical["reloading"] and not tactical["empty"] and tactical["bullets_left"] > 0 and empty["reloading"] and empty["empty"]
          and abs(tactical["time"] - 0.85 * empty["time"]) < 0.03 and tactical["measured"] < empty["measured"] - 0.1, out["reloads"])

    # ---- 7. the view jolts when the player is hit
    yield from wait(0.5)
    p.test_set_invulnerable(False)
    roll0 = manager.get_camera_rotation().roll
    fov0 = manager.get_fov_angle()
    unreal.GameplayStatics.apply_damage(p, 22.0, None, source, None)
    roll = 0.0
    fov = 0.0
    t0 = time.time()
    while time.time() - t0 < 0.4:
        roll = max(roll, abs(manager.get_camera_rotation().roll - roll0))
        fov = max(fov, abs(manager.get_fov_angle() - fov0))
        yield
    p.test_set_invulnerable(True)
    out["flinch"] = {"roll_deg": round(roll, 2), "fov_deg": round(fov, 2)}
    check("22.6: the view of the player jolts when he is hit", roll > 0.2 or fov > 0.3, out["flinch"])

    # ---- 8. the view goes over an obstacle with the body, and lands behind it
    tc = p.get_traversal_component()
    places = []
    for c in (data or {}).get("raw", {}).get("covers", []):
        if c["kind"] not in ("jersey", "jersey2", "hesco", "hesco2", "sbchest", "pallets", "stillages", "drums"):
            continue
        nx, ny = -math.sin(math.radians(c["yaw"])), math.cos(math.radians(c["yaw"]))
        for sign in (1.0, -1.0):
            for dist in (85.0, 105.0, 130.0):
                places.append((c["x"] + nx * dist * sign, c["y"] + ny * dist * sign, math.degrees(math.atan2(-ny * sign, -nx * sign)), c["name"]))
    found = None
    tried = 0
    kinds = {}
    seen_ahead = []
    for (x, y, face, name) in places[:240]:
        z = ground_z(x, y, 4000.0)
        if z is None:
            continue
        p.set_actor_location(unreal.Vector(x, y, z + 96.0), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=0, yaw=face, roll=0))
        yield from frames(3)
        tried += 1
        res = tc.find_traversal()
        # the name of the move ("<ShooterTraversal.MANTLE: 2>")
        kind = str(res[0]).split(".")[-1].split(":")[0]
        kinds[kind] = kinds.get(kind, 0) + 1
        if kind in ("VAULT", "MANTLE", "CLIMB"):
            found = (p.get_actor_location(), face, kind)
            break
        if len(seen_ahead) < 6:
            here = p.get_actor_location()
            ahead_ = unreal.Vector(math.cos(math.radians(face)), math.sin(math.radians(face)), 0.0)
            knee = unreal.Vector(here.x, here.y, here.z - 96.0 + 50.0)
            hit = unreal.SystemLibrary.line_trace_single(world(), knee, knee + ahead_ * 115.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [p], unreal.DrawDebugTrace.NONE, True)
            t = hit.to_tuple() if hit else None
            seen_ahead.append({"cover": name, "wall_cm": round(t[3], 1) if t and t[0] else None, "what": t[9].get_actor_label() if t and t[9] else None,
                               "feet_over_ground_cm": round(here.z - 96.0 - z, 1)})
    if not found:
        check("22.6: an obstacle to go over", False, {"places": len(places), "tried": tried, "kinds": kinds, "ahead": seen_ahead})
    else:
        c, face, kind = found
        p.set_actor_location(unreal.Vector(c.x, c.y, c.z), False, True)
        pc().set_control_rotation(unreal.Rotator(pitch=-5.0, yaw=face, roll=0))
        yield from wait(0.6)
        rest_eye = manager.get_camera_location().z - p.get_actor_location().z
        p.do_jump_start()
        yield
        moved = bool(p.is_traversing())
        pitch = 0.0
        roll = 0.0
        shot_done = False
        t0 = time.time()
        while p.is_traversing() and time.time() - t0 < 3.0:
            d = manager.get_camera_rotation()
            pitch = min(pitch, d.pitch - pc().get_control_rotation().pitch)
            roll = min(roll, d.roll)
            if not shot_done and tc.get_progress() > 0.45:
                snap("anim_traversal_view", True)
                shot_done = True
            yield
        dip = 0.0
        t0 = time.time()
        while time.time() - t0 < 0.6:
            dip = min(dip, manager.get_camera_location().z - p.get_actor_location().z - rest_eye)
            yield
        out["traversal"] = {"kind": kind, "started": moved, "view_pitch_deg": round(pitch, 1), "view_roll_deg": round(roll, 1), "landing_dip_cm": round(dip, 1)}
        check("22.6: the view dips and leans over the obstacle, and is pushed down when the feet land behind it",
              moved and pitch < -3.0 and roll < -1.0 and dip < -1.0, out["traversal"])
    measure("anim", out)


def test_menustage():
    """Lot 22, the scene behind the main menu: the stage stands with its decor, the operator of the profile and the weapon
    of his class, the view of the menu is its camera, the menu is drawn over it. Captures: the menu, the match setup (the
    cards of the maps), the armory, each over the scene. Runs on the main menu level."""
    if world().get_name() != "MainMenu":
        yield from find_world(("MainMenu",))
    yield from wait(4.0)
    menu = None
    for obj in unreal.ObjectIterator(unreal.ShooterMainMenuUI):
        if "Default__" not in obj.get_name() and obj.get_world() == world():
            menu = obj
    stage = pc().get_menu_stage() if hasattr(pc(), "get_menu_stage") else None
    if not menu or not stage:
        check("22.8: the scene of the main menu stands", False, {"menu": bool(menu), "stage": bool(stage)})
        return
    target = pc().get_view_target()
    eye = pc().player_camera_manager.get_camera_location()
    out = {"ready": bool(stage.is_stage_ready()), "props": stage.get_prop_count(), "skin": str(stage.get_shown_skin()), "weapon": str(stage.get_shown_weapon()),
           "menu_over_scene": bool(menu.is_stage_background()), "view_target": target.get_name() if target else "",
           "camera_to_stage_m": round((eye - stage.get_actor_location()).length() / 100.0, 1), "fov": round(pc().player_camera_manager.get_fov_angle(), 1)}
    check("22.8: the scene of the main menu stands: decor, operator of the profile, weapon of his class",
          out["ready"] and out["props"] >= 15 and out["skin"] not in ("", "None") and out["weapon"] != "", out)
    check("22.8: the menu is drawn over the view of the camera of the scene", out["menu_over_scene"] and target == stage and out["camera_to_stage_m"] < 8.0 and 20.0 < out["fov"] < 60.0, out)
    yield from shot("menustage_menu")
    # the view breathes: the camera is not at the same place a few seconds later
    yield from wait(4.0)
    moved = (pc().player_camera_manager.get_camera_location() - eye).length()
    check("22.8: the view of the menu moves slowly (a few centimeters, never still)", 0.5 < moved < 40.0, round(moved, 1))
    menu.show_setup(True)
    yield from wait(1.5)
    yield from shot("menustage_setup")
    cards = [w for w in unreal.ObjectIterator(unreal.ShooterUIButton) if "Default__" not in w.get_name() and str(w.get_name()).startswith("MapCard_")]
    out["map_cards"] = len(cards)
    check("22.8: the setup screen shows a card per map of the game (five with Varnovo, Lot 24)", len(cards) == 5, {"cards": len(cards)})
    menu.show_setup(False)
    yield from wait(0.8)
    menu.show_armory(True)
    yield from wait(1.5)
    yield from shot("menustage_armory")
    menu.show_armory(False)
    yield from wait(0.5)
    # the scene is the preview of the choices of the player: another operator, another class, and it follows
    seen = []
    for skin, class_id in (("Recon", "Sniper"), ("SWAT", "Scout"), ("Urban", "Assault")):
        took_skin = bool(gi().set_selected_skin(skin))
        took_class = bool(gi().set_selected_class(class_id))
        yield from wait(1.4)
        seen.append({"asked": [skin, class_id], "taken": [took_skin, took_class], "skin": str(stage.get_shown_skin()), "weapon": str(stage.get_shown_weapon()),
                     "parts": stage.get_weapon_part_count()})
        yield from shot("menustage_choice_" + skin)
    out["choices"] = seen
    check("22.8: the scene follows the choices of the player (three operators, three classes: the outfit and the weapon change)",
          all(s["taken"] == [True, True] and s["skin"] == s["asked"][0] for s in seen) and len(set(s["weapon"] for s in seen)) == 3, seen)
    measure("menustage", out)


def test_intro():
    """Lot 22, the opening of a match: the title of the map, the rules and the teams over the picture coming out of
    black between two bands, gone by itself after four seconds, the match running under it. The quick matches of the
    tests have none: the title is asked for here."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    before = pc().get_match_intro()
    data = builder_checks() if CHECKS_JSON else None
    for v in (data or {}).get("raw", {}).get("views", [])[:1]:
        p.set_actor_location(unreal.Vector(v["p"][0], v["p"][1], v["p"][2] + 100.0), False, True)
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=v["yaw"], roll=0.0))
    for b in live_bots():
        freeze(b)
    yield from wait(0.6)
    start = p.get_actor_location()
    pc().show_match_intro()
    yield from frames(2)
    intro = pc().get_match_intro()
    if not intro:
        check("22.8: the opening title of a match is shown", False, "no widget")
        return
    out = {"none_in_a_quick_match": before is None, "map": str(intro.get_map_text()), "in_viewport": bool(intro.is_in_viewport())}
    marks = [(0.25, "intro_1_black"), (1.3, "intro_2_title"), (3.75, "intro_3_leaving")]
    opacity = 0.0
    t0 = time.time()
    # the title counts a long frame (a screenshot) for a tenth of a second: it is waited for, not timed from here
    while time.time() - t0 < 9.0 and (intro.is_in_viewport() or time.time() - t0 < 1.0):
        # the match goes on under the title: the player can move
        p.add_movement_input(p.get_actor_forward_vector(), 1.0, False)
        if intro.get_age() < 4.0:
            opacity = max(opacity, intro.get_title_opacity())
        if marks and intro.get_age() >= marks[0][0]:
            console("shot showui")
            log["shots"].append(marks.pop(0)[1])
            save()
        yield
    out["title_opacity_most"] = round(opacity, 2)
    out["gone_after_s"] = round(intro.get_age(), 1)
    out["still_in_viewport"] = bool(intro.is_in_viewport())
    out["moved_m"] = round((p.get_actor_location() - start).length() / 100.0, 1)
    mv = p.get_component_by_class(unreal.CharacterMovementComponent)
    out["movement"] = {"mode": str(mv.get_editor_property("movement_mode")), "ticking": bool(mv.is_component_tick_enabled()),
                       "move_input_ignored": bool(pc().is_move_input_ignored()), "same_pawn": pawn() == p, "traversing": bool(p.is_traversing())}
    check("22.8: a match opens on its title (map, rules, teams), which leaves by itself; nothing is blocked under it",
          out["none_in_a_quick_match"] and out["map"] != "" and out["in_viewport"] and out["title_opacity_most"] > 0.95 and not out["still_in_viewport"]
          and out["moved_m"] > 3.0, out)
    measure("intro", out)


def test_endscreen():
    """Lot 22, the end of a match: the title alone over the last instant played slowed, then the game stops under the
    board (what the player did, the best players, the experience counted up to its total); REJOUER closes a black veil
    and a new match starts. SF_ANIM_VIEW: view of the builder to work from. Needs enemies (Bots=5 or more)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks() if CHECKS_JSON else None
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    spot = views.get(os.environ.get("SF_ANIM_VIEW", "p1_lane_b_from_base")) or next(iter(views.values()), None)
    if not spot:
        check("22.8: a place for the end of match test", False, sorted(views))
        return
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    statics = unreal.GameplayStatics
    p = pawn()
    p.test_set_invulnerable(True)
    p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
    pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw, roll=0.0))
    out = {}

    # ---- 1. an enemy eliminated by real shots: what the panel of the player will show
    target = None
    t0 = time.time()
    while time.time() - t0 < 16.0 and target is None:
        target = next((b for b in live_bots() if b.get_team_byte() != p.get_team_byte()), None)
        yield
    if target is None:
        check("22.8: an enemy to eliminate before the end of the match", False, len(live_bots()))
        return
    for b in live_bots():
        freeze(b)
    where = unreal.Vector(sx + fx * 1300.0, sy + fy * 1300.0, sz + 40.0)
    point = unreal.NavigationSystemV1.project_point_to_navigation(world(), where, None, None, unreal.Vector(400, 400, 500))
    where = point if point else where
    target.set_actor_location(unreal.Vector(where.x, where.y, where.z + 96.0), False, True)
    yield from wait(0.5)
    t0 = time.time()
    p.do_start_firing()
    while time.time() - t0 < 8.0 and not target.is_dead():
        aim_at(target.get_actor_location() + unreal.Vector(0, 0, 40.0))
        yield
    p.do_stop_firing()
    yield from frames(6)
    stats = pc().get_match_stats()
    out["stats"] = {"dead": bool(target.is_dead()), "shots": stats.shots_fired, "hits": stats.shots_hit, "head": stats.headshot_eliminations,
                    "streak": stats.best_streak, "longest_m": round(stats.longest_elimination, 1)}
    check("22.8: the shots, the hits, the best streak and the farthest elimination of the player are counted",
          target.is_dead() and stats.shots_fired >= stats.shots_hit >= 1 and stats.best_streak >= 1 and 8.0 < stats.longest_elimination < 18.0, out["stats"])

    # ---- 2. the match ends: the title alone over the slowed game, then the pause under the board
    gm().test_end_match()
    yield from frames(2)
    end = pc().get_match_end_ui()
    if not end:
        check("22.8: the end of match screen is shown", False, "no widget")
        return
    replay = end.find_named_widget("ReplayButton")
    samples = []
    marks = [(0.9, "end_1_title_alone"), (2.4, "end_2_board"), (3.8, "end_3_counted")]
    t0 = time.time()
    while time.time() - t0 < 4.6:
        age = end.get_age()
        samples.append((age, bool(end.is_board_shown()), end.get_backdrop_opacity(), statics.get_global_time_dilation(world()),
                        bool(statics.is_game_paused(world())), end.get_counted_xp(), bool(replay.get_is_enabled()) if replay else None, end.get_title_offset()))
        if marks and age >= marks[0][0]:
            console("shot showui")
            log["shots"].append(marks.pop(0)[1])
            save()
        yield
    early = [s for s in samples if 0.3 < s[0] < 1.3]
    late = [s for s in samples if s[0] > 2.5]
    out["finale"] = {"samples": len(early), "board": any(s[1] for s in early), "veil": round(max([s[2] for s in early] or [9.0]), 2),
                     "dilation": [round(min([s[3] for s in early] or [9.0]), 2), round(max([s[3] for s in early] or [9.0]), 2)],
                     "paused": any(s[4] for s in early), "buttons": any(s[6] for s in early),
                     "title_lower_px": round(max([s[7] for s in early] or [0.0])), "title_lower_px_after": round(max([s[7] for s in late] or [0.0]))}
    check("22.8: the result title comes alone over the last instant of the match, played slowed (no board, no pause, no button yet)",
          len(early) > 5 and not out["finale"]["board"] and out["finale"]["veil"] < 0.4 and 0.1 < out["finale"]["dilation"][1] < 0.3
          and not out["finale"]["paused"] and not out["finale"]["buttons"] and out["finale"]["title_lower_px"] > 120
          and out["finale"]["title_lower_px_after"] == 0, out["finale"])
    out["board"] = {"samples": len(late), "board": all(s[1] for s in late), "veil": round(min([s[2] for s in late] or [0.0]), 2),
                    "paused": all(s[4] for s in late), "buttons": all(s[6] for s in late), "dilation": round(max([s[3] for s in late] or [9.0]), 2)}
    check("22.8: then the game stops and the board comes under a denser veil, its buttons awake",
          len(late) > 5 and out["board"]["board"] and out["board"]["veil"] > 0.75 and out["board"]["paused"] and out["board"]["buttons"], out["board"])
    counted = [s[5] for s in samples]
    shown = end.get_shown_xp()
    accuracy = 100.0 * stats.shots_hit / max(stats.shots_fired, 1)
    out["count"] = {"shown_xp": shown, "first": counted[0], "at_board": next((s[5] for s in samples if s[0] >= 1.7), None), "last": counted[-1],
                    "never_down": all(b >= a for a, b in zip(counted, counted[1:])), "lines": end.get_shown_stat_lines(), "accuracy": end.get_shown_accuracy(),
                    "accuracy_expected": round(accuracy, 1), "best_players": end.get_shown_best_players()}
    check("22.8: the experience of the match counts up from zero to its total once the board is there",
          shown > 0 and counted[0] == 0 and counted[-1] == shown and out["count"]["never_down"] and out["count"]["at_board"] is not None
          and out["count"]["at_board"] < shown, out["count"])
    check("22.8: the board shows what the player did (ratio, accuracy, headshots, best streak, farthest shot) beside the best players",
          out["count"]["lines"] >= 5 and abs(out["count"]["accuracy"] - accuracy) <= 1.0 and out["count"]["best_players"] == 3, out["count"])

    # ---- 3. REJOUER: the black veil closes, a new match starts
    old = world()
    if replay:
        replay.click()
    veil = 0.0
    t0 = time.time()
    while time.time() - t0 < 0.4:
        try:
            veil = max(veil, end.get_leave_opacity())
        except Exception:
            break
        yield
    found = yield from find_world(LEVELS, 90.0, old)
    yield from wait(5.0)
    out["replay"] = {"veil_most": round(veil, 2), "new_world": bool(found)}
    if found:
        out["replay"].update({"in_progress": bool(gm().is_match_in_progress()), "end_screen": pc().get_match_end_ui() is not None,
                              "paused": bool(statics.is_game_paused(world())), "dilation": round(statics.get_global_time_dilation(world()), 2),
                              "shots_of_the_new_match": pc().get_match_stats().shots_fired, "pawn": pawn() is not None})
    check("22.8: REJOUER closes a black veil, then a new match runs (no result screen, no pause, no slow motion left, statistics at zero)",
          veil > 0.6 and found and out["replay"].get("in_progress") and not out["replay"].get("end_screen") and not out["replay"].get("paused")
          and out["replay"].get("dilation") == 1.0 and out["replay"].get("shots_of_the_new_match") == 0 and out["replay"].get("pawn"), out["replay"])
    measure("endscreen", out)


def test_dynmix():
    """Lot 22, the dynamic mix. Under 35 % of its health the player hears the world muffled and its own heart, until the
    health is back over 60 % (it regenerates) or until it dies; a blast that hurts deafens for a moment, a bullet does
    not. SF_AUDIO_RECORD=1 also records the same six rifle shots 5 m away with a full health, a low health and right
    after a blast (general volume at SF_AUDIO_MASTER percent, 6 by default; launch with -Volume 1.0), into SF_AUDIO_DIR:
    Tools/Audio/analyze_lot22_mix.py compares the files. Nothing is listened to."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    lib = unreal.StrikeForceAudioTestLibrary
    statics = unreal.GameplayStatics
    record = os.environ.get("SF_AUDIO_RECORD") == "1"
    folder = os.environ.get("SF_AUDIO_DIR", os.path.join(OUT_DIR, "audio"))
    sub = next((o for o in unreal.ObjectIterator(unreal.StrikeForceAudioSubsystem) if "Default__" not in o.get_name()), None)
    p = pawn()
    if not sub or not p:
        check("22.9: the audio subsystem and the player are found", False, "subsystem %s player %s" % (sub, p))
        return
    team = p.get_team_byte()
    p.test_set_invulnerable(True)
    out = {"recorded": record}

    # ---- the scene goes quiet: every bot removed but one enemy, frozen (removed, not eliminated: an eliminated bot
    # comes back five seconds later; the ones that were waiting to come back are removed in a second pass)
    foe = next((b for b in live_bots() if b.get_team_byte() != team), None)
    for turn in range(2):
        for b in bots():
            if b != foe:
                c = b.get_controller()
                b.destroy_actor()
                if c:
                    c.destroy_actor()
        if turn == 0:
            if foe:
                freeze(foe)
            yield from wait(6.5)
    yield from wait(0.5)
    if record:
        os.makedirs(folder, exist_ok=True)
        unreal.GameUserSettings.get_game_user_settings().set_volume_percent(unreal.StrikeForceVolume.MASTER, int(os.environ.get("SF_AUDIO_MASTER", "6")))
        yield from wait(0.5)
    cue = unreal.load_asset("/Game/Audio/Weapons/SCUE_Rifle_Fire_3P")

    def ratio():
        me = pawn()
        return round(me.get_current_hp() / max(me.get_max_hp(), 1.0), 2) if me else None

    def state():
        return {"mix": bool(sub.is_low_health_mix_on()), "heart": bool(sub.is_heartbeat_playing()), "health": ratio(),
                "low_count": sub.get_low_health_mix_count(), "blast_count": sub.get_blast_mix_count()}

    def shots(tag):
        """Six rifle shots 5 m in front of the player, recorded when asked"""
        me = pawn()
        at = me.get_actor_location() + me.get_actor_forward_vector() * 500.0
        if record:
            lib.start_output_recording(world(), 4.0)
        for k in range(6):
            statics.play_sound_at_location(world(), cue, at, unreal.Rotator())
            yield from wait(0.4)
        yield from wait(0.6)
        if record:
            lib.stop_output_recording(world(), tag, folder)
            yield from wait(0.3)

    def hurt(amount, blast=False):
        """A bullet of the frozen enemy, or a blast (what hurts is not a fighter)"""
        me = pawn()
        me.test_set_invulnerable(False)
        if blast:
            statics.apply_damage(me, amount, None, gs(), None)
        else:
            statics.apply_damage(me, amount, foe.get_controller() if foe else None, foe, None)
        me.test_set_invulnerable(True)

    values = sub.get_dynamic_mix_values()
    out["mix_values"] = {"low_health_cutoff_hz": values.x, "low_health_volume": values.y, "blast_cutoff_hz": values.z, "blast_volume": values.w}

    # ---- 1. full health: a clear mix
    out["full"] = state()
    yield from shots("mix_full")

    # ---- 2. the health falls to a quarter: muffled world, heart; it stays while the health is low
    hurt(p.get_current_hp() - 0.25 * p.get_max_hp())
    yield from wait(0.6)
    out["low"] = state()
    yield from shots("mix_low")
    out["low_after_shots"] = state()
    check("22.9: under 35 % of its health the player hears the world muffled and its heart; a full health has neither",
          not out["full"]["mix"] and not out["full"]["heart"] and out["low"]["mix"] and out["low"]["heart"] and out["low"]["health"] < 0.35
          and out["low"]["low_count"] == out["full"]["low_count"] + 1, {"full": out["full"], "low": out["low"], "values": out["mix_values"]})

    # ---- 3. the health comes back: the mix leaves over 60 %, the heart fades out
    t0 = time.time()
    left_at = None
    while time.time() - t0 < 14.0 and left_at is None:
        if not sub.is_low_health_mix_on():
            left_at = ratio()
        yield
    yield from wait(1.8)
    out["healed"] = dict(state(), left_at_health=left_at, after_s=round(time.time() - t0 - 1.8, 1))
    check("22.9: the mix clears when the health is back over 60 %, and the heart stops",
          left_at is not None and left_at >= 0.6 and not out["healed"]["mix"] and not out["healed"]["heart"], out["healed"])

    # ---- 4. a blast deafens for a moment, a bullet does not; neither brings the low health mix at this health
    t0 = time.time()
    while time.time() - t0 < 8.0 and ratio() < 0.99:
        yield
    before = state()
    hurt(20.0)
    yield from wait(0.3)
    bullet = state()
    hurt(20.0, True)
    yield from frames(3)
    blast = state()
    yield from shots("mix_blast")
    out["blast"] = {"before": before, "after_bullet": bullet, "after_blast": blast}
    check("22.9: a blast that hurts the player deafens it for a moment, a bullet does not",
          bullet["blast_count"] == before["blast_count"] and blast["blast_count"] == before["blast_count"] + 1 and not blast["mix"], out["blast"])

    # ---- 5. a player that dies with a low health is not left with the muffled mix
    t0 = time.time()
    while time.time() - t0 < 10.0 and ratio() < 0.99:
        yield
    me = pawn()
    hurt(me.get_current_hp() - 0.2 * me.get_max_hp())
    yield from wait(0.5)
    low = state()
    hurt(1000.0)
    yield from wait(0.6)
    dead = {"mix": bool(sub.is_low_health_mix_on()), "dead": bool(me.is_dead())}
    yield from wait(1.0)
    dead["heart"] = bool(sub.is_heartbeat_playing())
    out["death"] = {"low": low, "dead": dead}
    check("22.9: the death of the player clears the mix and stops the heart", low["mix"] and dead["dead"] and not dead["mix"] and not dead["heart"], out["death"])
    measure("dynmix", out)


def test_glass():
    """Lot 22, the panes of the windows (AShooterGlassPane): some are whole when the match starts, a whole pane stops
    neither a trace nor a bullet, the first shot through it breaks it, and a blast breaks the whole panes around it."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
    panes = [a for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterGlassPane)]
    whole = [a for a in panes if not a.is_broken()]
    out = {"panes": len(panes), "whole_at_start": len(whole)}
    check("22.5: the windows have panes, some of them whole when the match starts", len(panes) >= 10 and 0 < len(whole) < len(panes), out)
    if not whole:
        return

    def stand_in_front(pane):
        """A place 4 to 7 m from the pane from which nothing stands before it, on the ground. None when there is none"""
        center = pane.get_actor_location()
        for axis in (pane.get_actor_forward_vector(), pane.get_actor_right_vector()):
            for sign in (1.0, -1.0):
                for reach in (500.0, 700.0, 400.0):
                    x, y = center.x + axis.x * sign * reach, center.y + axis.y * sign * reach
                    z = ground_z(x, y, center.z + 60.0)
                    if z is None or abs(z + 150.0 - center.z) > 260.0:
                        continue
                    eye = unreal.Vector(x, y, z + 160.0)
                    h = trace(eye, center)
                    if h is None or (unreal.Vector(h[4].x, h[4].y, h[4].z) - center).length() < 25.0:
                        return unreal.Vector(x, y, z + 100.0), eye
        return None, None

    # ---- 1. a shot through a whole pane breaks it; before the shot the pane stops no trace
    shot_pane = place = eye = None
    for pane in whole:
        place, eye = stand_in_front(pane)
        if place:
            shot_pane = pane
            break
    if not shot_pane:
        check("22.5: a whole pane that can be shot at from the ground", False, len(whole))
        return
    center = shot_pane.get_actor_location()
    p.set_actor_location(place, False, True)
    p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
    yield from wait(0.6)
    aim_at(center)
    yield from wait(0.4)
    beyond = center + (center - eye) * (200.0 / max((center - eye).length(), 1.0))
    through = trace(eye, beyond)
    stops_trace = through is not None and through[9] == shot_pane
    yield from shot("glass_1_whole")
    t0 = time.time()
    p.do_start_firing()
    while time.time() - t0 < 2.5 and not shot_pane.is_broken():
        aim_at(center)
        yield
    p.do_stop_firing()
    broke_after = round(time.time() - t0, 2)
    yield from wait(0.5)
    yield from shot("glass_2_shot")
    out["shot"] = {"pane": shot_pane.get_name(), "distance_m": round((eye - center).length() / 100.0, 1), "stops_a_trace": bool(stops_trace),
                   "broken": bool(shot_pane.is_broken()), "after_s": broke_after}
    check("22.5: a whole pane stops no trace, and the first shots through it break it", not stops_trace and shot_pane.is_broken() and broke_after < 1.5, out["shot"])

    # ---- 2. a blast breaks the whole panes around it
    left = [a for a in whole if not a.is_broken()]
    if left:
        target = left[0]
        around = [a for a in left if (a.get_actor_location() - target.get_actor_location()).length() < 600.0]
        count = unreal.ShooterGlassPane.break_near(world(), target.get_actor_location(), 600.0)
        yield from wait(0.3)
        out["blast"] = {"whole_within_6_m": len(around), "broken_by_the_call": count, "still_whole": len([a for a in around if not a.is_broken()])}
        check("22.5: a blast breaks the whole panes within its reach", count == len(around) >= 1 and out["blast"]["still_whole"] == 0, out["blast"])
    out["whole_at_the_end"] = len([a for a in panes if not a.is_broken()])
    measure("glass", out)


def test_spots():
    """Lot 22: a look at given places of the map, where the automatic player reported it was stuck. SF_SPOTS: "x,y,z|x,y,z"
    (the place of the player as its journal gives it). For each: four pictures (the four sides), the free distance in
    eight directions at chest height, what stands within reach, and whether a walk of 2.5 s toward each of the four sides
    moves the player."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
    move = p.get_component_by_class(unreal.CharacterMovementComponent)
    capsule = p.get_component_by_class(unreal.CapsuleComponent)
    out = {"capsule_radius": round(capsule.get_scaled_capsule_radius(), 1), "capsule_half_height": round(capsule.get_scaled_capsule_half_height(), 1), "spots": []}
    wind_mpc = unreal.load_asset("/Game/Environment/Shared/MPC_SF_Wind") if os.environ.get("SF_SPOTS_WET", "0") == "1" else None
    wet_before = unreal.MaterialLibrary.get_scalar_parameter_value(world(), wind_mpc, "Wetness") if wind_mpc is not None else 0.0
    out["wetness"] = round(wet_before, 3)
    for k, item in enumerate([i for i in os.environ.get("SF_SPOTS", "").split("|") if i.strip()]):
        x, y, z = [float(v) for v in item.split(",")]
        here = unreal.Vector(x, y, z)
        p.set_actor_location(here, False, True)
        move.stop_movement_immediately()
        yield from wait(0.5)
        settled = p.get_actor_location()
        row = {"asked": [x, y, z], "settled": [round(settled.x), round(settled.y), round(settled.z)], "free_cm": {}, "walk_cm": {}, "near": []}
        chest = unreal.Vector(settled.x, settled.y, settled.z + 20.0)
        seen = {}
        for yaw in range(0, 360, 45):
            dx, dy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            h = trace(chest, unreal.Vector(chest.x + dx * 600.0, chest.y + dy * 600.0, chest.z))
            row["free_cm"][str(yaw)] = round((h[4] - chest).length()) if h else 600
            if h and (h[4] - chest).length() < 160.0:
                actor = h[9]
                seen[str(actor.get_actor_label() if hasattr(actor, "get_actor_label") else actor.get_name())] = round((h[4] - chest).length())
        row["near"] = seen
        for yaw in (0, 90, 180, 270):
            pc().set_control_rotation(unreal.Rotator(pitch=-8.0, yaw=float(yaw), roll=0.0))
            yield from wait(0.35)
            yield from shot("spot_%d_yaw%03d" % (k, yaw))
            # Lot 24, cycle 41: SF_SPOTS_WET=1, the same view with the walls dry then wet (Wetness of MPC_SF_Wind at 0 and
            # 1, set back to what the weather gave after)
            if os.environ.get("SF_SPOTS_WET", "0") == "1" and wind_mpc is not None:
                for wet in (0.0, 1.0):
                    unreal.MaterialLibrary.set_scalar_parameter_value(world(), wind_mpc, "Wetness", wet)
                    yield from wait(0.3)
                    yield from shot("spot_%d_yaw%03d_wet%d" % (k, yaw, int(wet)))
                unreal.MaterialLibrary.set_scalar_parameter_value(world(), wind_mpc, "Wetness", wet_before)
        # does a walk get out of here: 2.5 s toward each side, from the same place
        for yaw in (0, 90, 180, 270):
            p.set_actor_location(settled, False, True)
            move.stop_movement_immediately()
            yield from frames(3)
            direction = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
            t0 = time.time()
            # Lot 24, cycle 41: and how high the capsule went during the walk (a ledge it stepped onto, fix_bands.py)
            top = settled.z
            while time.time() - t0 < 2.5:
                p.add_movement_input(direction, 1.0, False)
                yield
                top = max(top, p.get_actor_location().z)
            end = p.get_actor_location()
            row["walk_cm"][str(yaw)] = round(math.hypot(end.x - settled.x, end.y - settled.y))
            row.setdefault("walk_rise", {})[str(yaw)] = round(top - settled.z, 1)
        out["spots"].append(row)
    measure("spots", out)
    check("22.x: places looked at", len(out["spots"]) > 0, {"count": len(out["spots"]), "capsule": [out["capsule_radius"], out["capsule_half_height"]]})


def test_armeddrone():
    """Lot 22, the third kill streak: seven eliminations in a row give the armed drone. Used, it circles over the map
    lower than the observation drone and fires bursts of rifle bullets at the enemies it sees; what it hits is the
    player's (hit markers, eliminations, streak). SF_LOOP_VIEW: view of the builder to work from. Needs enemies (Bots=5
    or more)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    spot = views.get(os.environ.get("SF_LOOP_VIEW", "p1_lane_b_from_base")) or next(iter(views.values()), None)
    if not spot:
        check("22.4: a place for the armed drone", False, sorted(views))
        return
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    p = pawn()
    p.test_set_invulnerable(True)
    out = {}

    def home():
        p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw, roll=0.0))

    def enemies():
        return [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]

    def stage(bot, ahead, side):
        freeze(bot)
        target = unreal.Vector(sx + fx * ahead - fy * side, sy + fy * ahead + fx * side, sz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(400, 400, 500))
        where = point if point else target
        bot.set_actor_location(unreal.Vector(where.x, where.y, where.z + 96.0), False, True)
        return bot

    def kill_one():
        t0 = time.time()
        while time.time() - t0 < 14.0:
            for foe in enemies():
                stage(foe, 1300.0, 0.0)
                unreal.GameplayStatics.apply_damage(foe, 1000.0, pc(), p, None)
                if foe.is_dead():
                    return True
            yield from wait(0.5)
        return False

    # ---- 1. seven eliminations in a row: ready at the seventh, not before
    home()
    ready_at = {}
    for k in range(7):
        home()
        yield from kill_one()
        yield from frames(10)
        ready_at[k + 1] = bool(pc().is_armed_drone_ready())
    out["ready_at"] = ready_at
    out["streak"] = pc().get_kill_streak()
    check("22.4: seven eliminations in a row give the armed drone (not six)", ready_at.get(7) and not ready_at.get(6) and out["streak"] == 7, out)

    # ---- 2. used: it flies armed, lower than the observation drone, and fires on the enemies in the open
    t0 = time.time()
    staged = []
    while time.time() - t0 < 16.0 and len(staged) < 3:
        staged = enemies()[:3]
        yield from wait(0.5)
    for k, foe in enumerate(staged):
        stage(foe, 1500.0 + 350.0 * k, -400.0 + 400.0 * k)
    health0 = [round(f.get_current_health()) for f in staged]
    streak0 = pc().get_kill_streak()
    used = pc().use_streak()
    drone = pc().get_last_drone()
    if not drone:
        check("22.4: the armed drone is launched", False, {"used": bool(used)})
        return
    home()
    heights = []
    marks = [(4.5, "armed_drone_1"), (8.5, "armed_drone_2"), (12.0, "armed_drone_3_targets")]
    t0 = time.time()
    while time.time() - t0 < 17.0:
        where = drone.get_drone_location()
        heights.append(where.z - sz)
        if marks and time.time() - t0 >= marks[0][0]:
            name = marks.pop(0)[1]
            if name.endswith("targets"):
                pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw, roll=0.0))
            else:
                aim_at(where)
            yield from frames(4)
            console("shot showui")
            log["shots"].append(name)
            save()
        yield
    health1 = [round(f.get_current_health()) if not f.is_dead() else 0 for f in staged]
    out["flight"] = {"used": bool(used), "armed": bool(drone.is_armed()), "height_over_the_player_m": round(sorted(heights)[len(heights) // 2] / 100.0, 1),
                     "shots": drone.get_shots_fired(), "targets": drone.get_targets_engaged(), "staged_health_before": health0, "staged_health_after": health1,
                     "streak_before": streak0, "streak_after": pc().get_kill_streak(), "ready_after": bool(pc().is_armed_drone_ready())}
    check("22.4: the armed drone flies lower than the observation drone and fires bursts at the enemies it sees",
          used and out["flight"]["armed"] and 25.0 < out["flight"]["height_over_the_player_m"] < 60.0 and out["flight"]["shots"] >= 8
          and out["flight"]["targets"] >= 1 and not out["flight"]["ready_after"], out["flight"])
    check("22.4: what the armed drone hits is the player's (enemies hurt or eliminated, the streak goes on)",
          sum(health1) < sum(health0) and out["flight"]["streak_after"] >= streak0, out["flight"])
    measure("armeddrone", out)


def test_faces():
    """Lot 22: the head of each outfit found among the bots, seen from 35 cm by a free camera (eyelashes, eyes, what a
    killcam or the menu scene shows of a face). One capture per outfit, face_<outfit>."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(4.0)
    data = builder_checks()
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    spot = views.get(os.environ.get("SF_ANIM_VIEW", "p1_lane_b_from_base")) or next(iter(views.values()), None)
    if not spot:
        check("22.6: a place to look at the faces", False, sorted(views))
        return
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    p = pawn()
    p.test_set_invulnerable(True)
    p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
    everyone = live_bots()
    for b in everyone:
        freeze(b)
        b.set_actor_hidden_in_game(True)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    seen = []
    wanted = [s for s in os.environ.get("SF_FACES", "SWAT,Urban").split(",") if s]
    for b in everyone:
        operator = b.get_component_by_class(unreal.ShooterOperatorComponent)
        skin = str(operator.get_skin_id()) if operator else ""
        if not skin or skin in seen or (wanted and skin not in wanted):
            continue
        seen.append(skin)
        b.set_actor_hidden_in_game(False)
        target = unreal.Vector(sx + fx * 300.0, sy + fy * 300.0, sz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(300, 300, 500))
        where = point if point else target
        # the bot faces the place the probe works from
        b.set_actor_location_and_rotation(unreal.Vector(where.x, where.y, where.z + 96.0), unreal.Rotator(pitch=0.0, yaw=yaw + 180.0, roll=0.0), False, True)
        yield from wait(1.2)
        body = b.get_actor_location()
        head = body + unreal.Vector(0.0, 0.0, 70.0)
        for comp in b.get_components_by_class(unreal.SkeletalMeshComponent):
            if comp.does_socket_exist("head") and comp.is_visible():
                point = comp.get_socket_location("head") + unreal.Vector(0.0, 0.0, 8.0)
                # a head point away from the body is a mesh that is not drawn (hidden parts of the template)
                if (point - body).length() < 140.0:
                    head = point
                    break
        # the upper body of a bot keeps the direction it last aimed at (its animation layer) and the head leans with the
        # aim: eight views around the head at eye height, one of them shows the face
        for k in range(8):
            a = math.radians(k * 45.0)
            view_from(head + unreal.Vector(math.cos(a) * 42.0, math.sin(a) * 42.0, 2.0), head)
            yield from frames(10)
            console("shot")
            log["shots"].append("face_%s_%d" % (skin, k))
            save()
            yield from frames(6)
        view_player()
        b.set_actor_hidden_in_game(True)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    measure("faces", {"outfits": seen})
    check("22.6: a close view of the head of the outfits asked (SF_FACES) found in the match", len(seen) >= 1, seen)


def test_strikeflee():
    """Lot 22: the bots leave the line of an air strike once it is announced. Three living enemies (they keep their
    controller) are put where the strike is called; the test counts those inside the zone of the blasts at the call and
    when the first blast falls, the escapes their controllers count and those the strike eliminates.
    SF_LOOP_VIEW: view of the builder to work from. Needs enemies (Bots=5 or more)."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    data = builder_checks()
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    AHEAD = 1600.0
    wanted = os.environ.get("SF_LOOP_VIEW", "")
    order = ([views[wanted]] if wanted in views else []) + [v for k, v in sorted(views.items()) if k != wanted]
    spot = None
    for view in order:
        vx, vy, vz = view["p"]
        vfx, vfy = math.cos(math.radians(view["yaw"])), math.sin(math.radians(view["yaw"]))
        target = unreal.Vector(vx + vfx * AHEAD, vy + vfy * AHEAD, vz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(200, 200, 400))
        if not point:
            continue
        eye = unreal.Vector(vx, vy, vz + 160.0)
        h = trace(eye, unreal.Vector(point.x, point.y, point.z + 20.0))
        if h is None or (unreal.Vector(h[4].x, h[4].y, h[4].z) - point).length() < 150.0:
            spot = view
            break
    if not spot:
        check("22.2: a view of the builder with a clear line to the ground 16 m ahead", False, sorted(views))
        return
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    p = pawn()
    p.test_set_invulnerable(True)

    def home():
        p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw, roll=0.0))

    def enemies():
        return [b for b in live_bots() if b.get_team_byte() != p.get_team_byte()]

    def place(bot, ahead, side):
        target = unreal.Vector(sx + fx * ahead - fy * side, sy + fy * ahead + fx * side, sz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(400, 400, 500))
        where = point if point else target
        bot.set_actor_location(unreal.Vector(where.x, where.y, where.z + 96.0), False, True)

    def kill_one():
        t0 = time.time()
        while time.time() - t0 < 14.0:
            for foe in enemies():
                unreal.GameplayStatics.apply_damage(foe, 1000.0, pc(), p, None)
                if foe.is_dead():
                    return True
            yield from wait(0.5)
        return False

    # five eliminations in a row: the observation drone is used at the third, the strike is ready at the fifth
    home()
    for k in range(5):
        home()
        yield from kill_one()
        yield from frames(10)
        if k == 2:
            pc().use_streak()
            yield from frames(5)
    t0 = time.time()
    foes = enemies()
    while time.time() - t0 < 18.0 and len(foes) < 3:
        foes = enemies()
        yield from wait(0.5)
    foes = foes[:3]
    home()
    for i, foe in enumerate(foes):
        place(foe, AHEAD, -220.0 + 220.0 * i)
    yield from wait(0.3)
    if not foes:
        check("22.2: enemies to call the strike on", False, 0)
        return
    center = unreal.Vector(sum(g.get_actor_location().x for g in foes) / len(foes), sum(g.get_actor_location().y for g in foes) / len(foes),
                           sum(g.get_actor_location().z for g in foes) / len(foes) - 96.0)
    aim_at(center)
    yield from frames(3)

    def escapes():
        return sum(c.get_danger_escapes() for c in (f.get_controller() for f in foes if unreal.SystemLibrary.is_valid(f)) if c)

    escapes0 = escapes()
    ready = bool(pc().is_airstrike_ready())
    called = pc().use_streak()
    strike = pc().get_last_airstrike()
    if not strike:
        check("22.2: the air strike is called", False, {"ready": ready, "called": bool(called), "streak": pc().get_kill_streak()})
        return
    middle = strike.get_actor_location()
    # the five blasts fall along the line across the view of the caller, 3.3 m apart, each hurting up to 6.4 m away: the
    # zone is that segment widened by 7.6 m (the radius the bots are told to leave)
    zone = 760.0
    rx, ry = -fy, fx

    def to_line(location):
        dx, dy = location.x - middle.x, location.y - middle.y
        along = max(-660.0, min(660.0, dx * rx + dy * ry))
        return math.hypot(dx - rx * along, dy - ry * along)

    def inside():
        return sum(1 for f in foes if unreal.SystemLibrary.is_valid(f) and not f.is_dead() and to_line(f.get_actor_location()) < zone)

    inside0 = inside()
    approach = strike.get_approach_time()
    g0 = unreal.GameplayStatics.get_time_seconds(world())
    inside_at_blast = None
    farthest = 0.0
    shot_done = False
    # Lot 23: how each enemy gets out, every 0.2 s: its distance to the line (m), its speed (m/s), crouched or not
    trail = []
    next_trail = 0.0
    while unreal.SystemLibrary.is_valid(strike) and unreal.GameplayStatics.get_time_seconds(world()) - g0 < approach + 2.5:
        t = unreal.GameplayStatics.get_time_seconds(world()) - g0
        if t >= next_trail:
            next_trail = t + 0.2
            row = [round(t, 2)]
            for f in foes:
                if not unreal.SystemLibrary.is_valid(f) or f.is_dead():
                    continue
                c = f.get_controller()
                goal = c.get_intent_goal() if c else None
                row.append([round(to_line(f.get_actor_location()) / 100.0, 2), round(f.get_velocity().length() / 100.0, 2), bool(f.is_crouched),
                            c.get_intent_name() if c else "", round(to_line(goal) / 100.0, 2) if goal else None, bool(c.is_following_path()) if c else None])
            trail.append(row)
        aim_at(center + unreal.Vector(0, 0, 120.0))
        if inside_at_blast is None and t >= approach - 0.05:
            inside_at_blast = inside()
            farthest = max((to_line(f.get_actor_location()) for f in foes if unreal.SystemLibrary.is_valid(f)), default=0.0)
        if not shot_done and t >= approach - 0.6:
            shot_done = True
            console("shot showui")
            log["shots"].append("strikeflee_before_the_blasts")
            save()
        yield
    yield from wait(1.0)
    alive = sum(1 for f in foes if unreal.SystemLibrary.is_valid(f) and not f.is_dead())
    hits = strike.get_hits() if unreal.SystemLibrary.is_valid(strike) else -1
    out = {"view": spot.get("name"), "strike_to_enemies_m": round(math.hypot(middle.x - center.x, middle.y - center.y) / 100.0, 1),
           "ready": ready, "called": bool(called), "enemies_put_on_the_line": len(foes), "inside_at_the_call": inside0, "inside_at_the_first_blast": inside_at_blast,
           "farthest_at_the_first_blast_m": round(farthest / 100.0, 1), "escapes_counted": escapes() - escapes0, "alive_after": alive, "hits": hits,
           "approach_s": round(approach, 2), "zone_m": zone / 100.0}
    measure("strikeflee", out)
    measure("strikeflee_trail", trail)
    check("22.2: the strike is called on living enemies standing on its line", bool(called) and inside0 >= 2, out)
    check("22.2: enemies leave the line of an announced strike before the first blast",
          inside_at_blast is not None and inside_at_blast < inside0 and out["escapes_counted"] >= 1, out)


def test_lefthand():
    """Lot 22: the left hand on the rifle (AShooterWeapon::SupportHandOffset). The bone hand_l of the first person arms is
    read in the space of the first person mesh of the weapon, with the offset of the rifle and with the offset set to zero
    on the live weapon: the hand must stand higher by the offset (1.2 cm), the rest of the hold unchanged."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = yield from respawn_as("Assault", 0)
    p.test_set_invulnerable(True)
    for b in live_bots():
        freeze(b)
    p.do_equip_weapon_slot(0)
    yield from wait(2.0)
    w = p.get_current_weapon()
    mesh = fp_weapon_mesh(w)
    arms = [c for c in p.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().startswith("First Person")]
    if not (w and mesh and arms):
        check("22.3: the rifle and the arms to measure the left hand", False, {"weapon": weapon_name(w), "mesh": bool(mesh), "arms": len(arms)})
        return
    offset = w.get_support_hand_offset()

    def hand_in_weapon():
        """hand_l in the space of the weapon mesh, averaged over 20 frames (the idle sway moves both together)"""
        xs, ys, zs = [], [], []
        for _ in range(20):
            yield
            local = mesh.get_world_transform().inverse_transform_location(arms[0].get_socket_location("hand_l"))
            xs.append(local.x); ys.append(local.y); zs.append(local.z)
        return (sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs))

    with_offset = yield from hand_in_weapon()
    w.set_support_hand_offset(unreal.Vector(0.0, 0.0, 0.0))
    yield from wait(0.5)
    without = yield from hand_in_weapon()
    w.set_support_hand_offset(offset)
    yield from wait(0.5)
    again = yield from hand_in_weapon()
    out = {"weapon": weapon_name(w), "offset_cm": [round(offset.x, 2), round(offset.y, 2), round(offset.z, 2)],
           "hand_with_offset": [round(v, 2) for v in with_offset], "hand_without": [round(v, 2) for v in without], "hand_again": [round(v, 2) for v in again],
           "rise_cm": round(with_offset[2] - without[2], 2), "drift_cm": round(math.hypot(with_offset[0] - without[0], with_offset[1] - without[1]), 2)}
    measure("lefthand", out)
    check("22.3: the left hand stands on the rifle 1.2 cm higher than the arms put it, nothing else moves",
          abs(offset.z - 1.2) < 0.01 and abs(out["rise_cm"] - offset.z) < 0.3 and out["drift_cm"] < 0.3 and abs(again[2] - with_offset[2]) < 0.3, out)


def test_wearcheck():
    """Lot 22: close views of wall marks given by SF_WEAR = "x,y,z,yaw|..." (the WEAR lines of the build report of the
    map: the place of the mark and the direction of the wall it is on). A free camera stands 2.2 m in front of each mark,
    in the room, and looks at it: wear_<n>."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    for b in live_bots():
        freeze(b)
    marks = [m for m in os.environ.get("SF_WEAR", "").split("|") if m]
    for k, mark in enumerate(marks):
        x, y, z, yaw = [float(v) for v in mark.split(",")]
        dx, dy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        point = unreal.Vector(x, y, z)
        view_from(unreal.Vector(x - dx * 220.0, y - dy * 220.0, z + 10.0), point)
        yield from frames(12)
        console("shot")
        log["shots"].append("wear_%d" % k)
        save()
        yield from frames(6)
    view_player()
    check("22.5: wall marks photographed", len(marks) > 0, len(marks))


def test_tpweapons():
    """Lot 22: how the bots carry their weapon, seen from the side at three meters: one capture per class of bot found in
    the match (each class has its own weapons). A weapon carried across the hand points up or sideways."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(4.0)
    data = builder_checks()
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    spot = views.get(os.environ.get("SF_ANIM_VIEW", "p1_lane_b_from_base")) or next(iter(views.values()), None)
    if not spot:
        check("22.6: a place to look at the weapons of the bots", False, sorted(views))
        return
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    p = pawn()
    p.test_set_invulnerable(True)
    p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
    pc().set_control_rotation(unreal.Rotator(pitch=-4.0, yaw=yaw, roll=0.0))
    everyone = live_bots()
    for b in everyone:
        freeze(b)
        b.set_actor_hidden_in_game(True)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    out = {}
    done = set()
    for b in everyone:
        weapon = next((a for a in b.get_attached_actors() if isinstance(a, unreal.ShooterWeapon)), None)
        name = weapon_name(weapon)
        if not weapon or name in done:
            continue
        done.add(name)
        b.set_actor_hidden_in_game(False)
        target = unreal.Vector(sx + fx * 300.0, sy + fy * 300.0, sz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(300, 300, 500))
        where = point if point else target
        # seen from its right side: it faces the left of the picture
        b.set_actor_location_and_rotation(unreal.Vector(where.x, where.y, where.z + 96.0), unreal.Rotator(pitch=0.0, yaw=yaw + 90.0, roll=0.0), False, True)
        yield from wait(1.5)
        row = {"class": str(b.get_bot_class_id())}
        try:
            # the line from the grip of the weapon (the origin of its mesh) to its muzzle socket, against the facing of the bot
            tp = weapon.get_third_person_mesh()
            muzzle = next((n for n in ("Muzzle", "Fire_FX_Slot", "MuzzleFlash") if tp.does_socket_exist(n)), None)
            d = tp.get_socket_location(muzzle) - tp.get_world_location()
            length = d.length()
            f = b.get_actor_forward_vector()
            row.update({"socket": str(tp.get_attach_socket_name()), "muzzle": muzzle, "length_cm": round(length, 1),
                        "along_facing": round((d.x * f.x + d.y * f.y) / max(length, 1.0), 2), "up": round(d.z / max(length, 1.0), 2)})
        except Exception as error:
            row["error"] = str(error)[:160]
        out[name] = row
        console("shot")
        log["shots"].append("tpweapon_" + name)
        save()
        yield from frames(8)
        b.set_actor_hidden_in_game(True)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    # the back of each outfit found in the match, two meters away (what a killcam shows over the shoulder)
    backs = []
    for b in everyone:
        operator = b.get_component_by_class(unreal.ShooterOperatorComponent)
        skin = str(operator.get_skin_id()) if operator else ""
        if not skin or skin in backs:
            continue
        backs.append(skin)
        b.set_actor_hidden_in_game(False)
        target = unreal.Vector(sx + fx * 210.0, sy + fy * 210.0, sz + 40.0)
        point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(300, 300, 500))
        where = point if point else target
        b.set_actor_location_and_rotation(unreal.Vector(where.x, where.y, where.z + 96.0), unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0), False, True)
        yield from wait(1.2)
        console("shot")
        log["shots"].append("tpback_" + skin)
        save()
        yield from frames(8)
        b.set_actor_hidden_in_game(True)
        b.set_actor_location(unreal.Vector(0, 0, -2500), False, True)
    out["backs"] = backs
    measure("tpweapons", out)
    # a weapon that could not be measured fails the check
    bad = [n for n, r in out.items() if n != "backs" and r.get("along_facing", -1.0) < 0.8]
    check("22.6: every weapon is carried by the bots along their facing (muzzle forward)", len(out) >= 3 and not bad, out)

# =====================================================================================================================
# motion (Lot 23): everything that moves is measured in motion, never on one capture
# =====================================================================================================================
#
# Each effect is filmed as a sequence of close frames (the game slowed down so that a few milliseconds of game time pass
# between two of them), with the time and the view of each frame. Tools/Tests/motion_analyze.py reads the frames and
# measures the direction and the speed of what moved, and compares them with what is expected. What the actors tell of
# themselves (casings, bullets, aircraft, bombs, drone) is measured here directly from their positions.
#
# SF_MOTION   comma separated steps (rain,splash,roof,...), all when empty

MOTION_STEPS = [s for s in os.environ.get("SF_MOTION", "").split(",") if s]
# half height of each rain shell, cm (ShooterWeather.cpp: the mesh is 10 m high, scaled by 0.8, 1.2 and 2.0)
SHELL_HALF = (400.0, 600.0, 1000.0)


def motion_wanted(name):
    return not MOTION_STEPS or name in MOTION_STEPS


def game_time():
    return unreal.GameplayStatics.get_time_seconds(world())


def set_dilation(value):
    unreal.GameplayStatics.set_global_time_dilation(world(), value)


def camera_state():
    m = pc().player_camera_manager
    loc = m.get_camera_location()
    rot = m.get_camera_rotation()
    return {"cam": [loc.x, loc.y, loc.z], "rot": [rot.pitch, rot.yaw, rot.roll], "fov": m.get_fov_angle()}


def weather_actor():
    found = list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterWeather))
    return found[0] if found else None


def test_flash():
    """Lot 23: a flash of lightning held on (SetTestLight at the lux of a flash), a screenshot with the interface, then
    the flash off and another one. Until Lot 23 the engine wrote over the screen at every flash that two directional
    lights were competing for the forward shading; the flash now has the higher priority. The screenshots are read by
    Tools/Tests/screen_warning.py (orange text of the engine at the top left)"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    weather = weather_actor()
    if not weather:
        check("23: a weather actor in the map", False, {})
        return
    if pawn():
        pawn().test_set_invulnerable(True)
    weather.set_lightning_paused(True)
    yield from wait(0.5)
    weather.set_test_light(5.0, 40.0, -60.0)
    yield from wait(1.0)
    yield from shot("flash_on")
    weather.set_test_light(0.0, 40.0, -60.0)
    yield from wait(1.0)
    yield from shot("flash_off")
    measure("flash", {"flash_lux": 5.0, "shots": ["flash_on", "flash_off"], "cloud_layers": weather.get_cloud_layer_count()})
    # a whole flash of the storm filmed at every frame, the view raised to the sky: the clouds must light up and go dark
    # with the strokes of the flash (Tools/Tests/flash_sky.py). Run with -UseFixedTimeStep -FPS=60
    rot = pc().get_control_rotation()
    pc().set_control_rotation(unreal.Rotator(pitch=35.0, yaw=rot.yaw, roll=0.0))
    # SF_FLASH_CMDS: console commands before the sequence, separated by | (to find what holds the light after a flash)
    for command in [c for c in os.environ.get("SF_FLASH_CMDS", "").split("|") if c.strip()]:
        console(command.strip())
    yield from wait(1.0)
    seq = {"name": "flash_sky", "frames": [], "commands": os.environ.get("SF_FLASH_CMDS", "")}

    def flash_state():
        return {"flash_lux": weather.get_flash_intensity(), "cloud_flash": weather.get_cloud_flash(),
                "fog_history": unreal.SystemLibrary.get_console_variable_float_value("r.VolumetricFog.HistoryWeight")}

    for k in range(5):
        yield from motion_capture(seq, "flash_sky_%02d" % k, flash_state, after=0)
    weather.trigger_lightning()
    for k in range(5, 50):
        yield from motion_capture(seq, "flash_sky_%02d" % k, flash_state, after=0)
    weather.set_lightning_paused(False)
    measure("flash_sky", seq)


def motion_frames(n):
    """Frames during which the hooks of the step run (the player keeps walking)"""
    for _ in range(n):
        for hook in state.get("hooks", []):
            hook()
        yield


def motion_capture(seq, name, extra=None, after=2):
    """One frame of a sequence. The screenshot asked now is taken in the draw of the next frame: the time and the view
    are read in that frame. after=0: the next screenshot may be asked in that same frame (one frame each)"""
    console("shot")
    log["shots"].append(name)
    yield from motion_frames(1)
    row = {"shot": name, "t": game_time()}
    row.update(camera_state())
    if extra:
        row.update(extra())
    seq["frames"].append(row)
    yield from motion_frames(after)


def motion_store(seq):
    log["measures"].setdefault("motion", {}).setdefault("sequences", []).append(seq)
    save()


def rain_info(w):
    shells = w.get_editor_property("shells")

    def info():
        v = w.get_rain_velocity()
        a = w.get_rain_axis()
        e = w.get_actor_location()
        return {"vel": [v.x, v.y, v.z], "axis": [a.x, a.y, a.z], "eye": [e.x, e.y, e.z], "flash": w.get_flash_intensity(), "shelter": w.get_shelter(),
                "phase": [w.get_shell_phase(k) for k in range(3)], "period": [w.get_shell_period(k) for k in range(3)], "real": time.time(),
                "opacity": [s.get_material(0).get_scalar_parameter_value("Opacity") for s in shells]}
    return info


def rain_sequence(w, name, shells, steps=12, target_px=16.0, look="", toggle=True, speed_of_game=0.0, aa_method=None):
    """Frames of some shells alone, each one followed by the same view without them: the analyzer takes the difference
    (the rain alone) and follows its pattern from one frame to the next. The temporal anti aliasing is off during the
    measure: its history mixes the frames with the shells and those without them, and the rain alone is no longer
    what the material draws. toggle=False: the view as the player sees it (anti aliasing on), one frame without the
    rain first and the shells left on after it (still view only)"""
    m = pc().player_camera_manager
    focal = 960.0 / math.tan(math.radians(m.get_fov_angle()) * 0.5)
    speed = max(w.get_rain_velocity().length(), 100.0)
    nearest = min(w.get_shell_radius(k) for k in shells)
    step = target_px * nearest / (focal * speed)
    dilation = min(1.0, max(0.0005, step * 60.0 / 20.0))
    if speed_of_game:
        # the game at its own speed (1) or that of the end of a match (0.2): one screenshot each frame
        dilation, step = speed_of_game, 0.0
    seq_after = 0 if speed_of_game else 2
    seq = {"name": name, "kind": "rain", "look": look, "shells": [{"index": k, "radius": w.get_shell_radius(k), "half": SHELL_HALF[k]} for k in shells],
           "step": step, "dilation": dilation, "fall": w.get_rain_fall_speed(), "frames": []}
    info = rain_info(w)

    def show(on):
        for k in range(3):
            w.set_shell_visible(k, on and k in shells)

    aa = unreal.SystemLibrary.get_console_variable_int_value("r.AntiAliasingMethod")
    seq["aa"] = aa
    seq["toggle"] = toggle
    if toggle:
        console("r.AntiAliasingMethod 0")
    if aa_method is not None:
        console("r.AntiAliasingMethod %d" % aa_method)
        seq["aa_test"] = aa_method
    set_dilation(dilation)
    yield from motion_frames(4)
    if not toggle:
        show(False)
        yield from motion_frames(30)
        yield from motion_capture(seq, "%s_bg" % name, lambda: dict(info(), on=False, background=True))
        show(True)
        yield from motion_frames(30)
    for i in range(steps):
        t_next = game_time() + step
        if toggle:
            show(True)
            yield from motion_frames(1)
            # the frame without the rain right after the one with it: a walking player has moved the least between them
            yield from motion_capture(seq, "%s_%02d_on" % (name, i), lambda: dict(info(), on=True), 0)
            show(False)
            yield from motion_capture(seq, "%s_%02d_off" % (name, i), lambda: dict(info(), on=False), 2)
        else:
            yield from motion_capture(seq, "%s_%02d_on" % (name, i), lambda: dict(info(), on=True), seq_after)
        while game_time() < t_next:
            yield from motion_frames(1)
    for k in range(3):
        w.set_shell_visible(k, True)
    if toggle or aa_method is not None:
        console("r.AntiAliasingMethod %d" % aa)
    set_dilation(1.0)
    motion_store(seq)


def look_sequence(name, kind, steps, step, dilation, extra=None, background=False, before=None):
    """Plain frames of what the player sees, at even game time steps (background: one frame before 'before' runs)"""
    seq = {"name": name, "kind": kind, "step": step, "dilation": dilation, "frames": []}
    set_dilation(dilation)
    yield from motion_frames(3)
    if background:
        yield from motion_capture(seq, "%s_bg" % name, lambda: dict(extra() if extra else {}, background=True))
    if before:
        before(seq)
        yield from motion_frames(1)
    t0 = game_time()
    for i in range(steps):
        while game_time() < t0 + i * step:
            yield from motion_frames(1)
        yield from motion_capture(seq, "%s_%02d" % (name, i), extra)
    set_dilation(1.0)
    motion_store(seq)
    return seq


def motion_rain(out):
    w = weather_actor()
    if not w:
        out["rain"] = "no weather on this map"
        note("motion: no weather actor, no rain on this map")
        return
    p = pawn()
    data = builder_checks()
    views = {v["name"]: v for v in (data or {}).get("raw", {}).get("views", [])}
    open_view = views.get(os.environ.get("SF_RAIN_VIEW", "p1_quay_from_base"))
    roof_view = views.get(os.environ.get("SF_ROOF_VIEW", "p7_office_room"))
    window_view = views.get(os.environ.get("SF_WINDOW_VIEW", "p4_office_window"))
    movement = p.get_component_by_class(unreal.CharacterMovementComponent)

    def stand(view, pitch=0.0, yaw_add=0.0):
        x, y, z = view["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100.0), False, True)
        movement.stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=pitch, yaw=view["yaw"] + yaw_add, roll=0.0))

    # ---- the three shells one by one, the player still and looking at the horizon
    stand(open_view)
    yield from wait(2.0)
    out["rain"] = {"fall_cm_s": w.get_rain_fall_speed(), "wind": [round(c) for c in (w.get_wind().x, w.get_wind().y)]}
    if motion_wanted("rain"):
        for k in range(3):
            yield from rain_sequence(w, "rain_shell%d" % k, [k], look="horizon")
        # ---- up and down, shell 0 (the only one that fills the sky above the player)
        for pitch, look in ((50.0, "up"), (-45.0, "down")):
            stand(open_view, pitch)
            yield from wait(0.8)
            yield from rain_sequence(w, "rain_%s" % look, [0], look=look)
        # ---- all of it as the player sees it, anti aliasing on, for the sheets
        stand(open_view)
        yield from wait(0.8)
        yield from rain_sequence(w, "rain_all", [0, 1, 2], look="horizon", toggle=False)
        # ---- at the speed of the game, anti aliasing on: what the player sees in play
        for k in range(3):
            yield from rain_sequence(w, "rain_live%d" % k, [k], look="horizon", toggle=False, speed_of_game=1.0)
        yield from rain_sequence(w, "rain_live_all", [0, 1, 2], look="horizon", toggle=False, speed_of_game=1.0)
        yield from rain_sequence(w, "rain_finale_all", [0, 1, 2], look="horizon", toggle=False, speed_of_game=0.2)

    # ---- Lot 23 diagnosis: the same view at the speed of the game with each anti aliasing method (SF_RAIN_AA_TEST=0,2,4)
    if motion_wanted("rainaa"):
        stand(open_view)
        yield from wait(0.8)
        for method in [int(v) for v in os.environ.get("SF_RAIN_AA_TEST", "0,2,4").split(",") if v]:
            yield from rain_sequence(w, "rain_aa%d" % method, [1], look="horizon", toggle=False, speed_of_game=1.0, aa_method=method)

    # ---- the player walking: the drops come from ahead, the shells lean toward the way the player goes
    if motion_wanted("rainwalk"):
        stand(open_view, 0.0, 0.0)
        yaw = math.radians(open_view["yaw"])
        forward = unreal.Vector(math.cos(yaw), math.sin(yaw), 0.0)
        state["hooks"] = [lambda: p.add_movement_input(forward, 1.0, False)]
        t0 = time.time()
        while time.time() - t0 < 1.5:
            yield from motion_frames(1)
        v = p.get_velocity()
        out["rain"]["walk_speed"] = round(math.hypot(v.x, v.y))
        a = w.get_rain_axis()
        out["rain"]["walk_axis"] = [round(a.x, 3), round(a.y, 3), round(a.z, 3)]
        # the top of the shells leans forward: the drops come from ahead
        out["rain"]["walk_lean_forward"] = round(a.x * forward.x + a.y * forward.y, 3)
        yield from rain_sequence(w, "rain_walk", [0], look="walk")
        state["hooks"] = []
        movement.stop_movement_immediately()

    # ---- splashes: placed only where the sky is open, and one of them filmed while its ring widens
    if motion_wanted("splash"):
        stand(open_view)
        yield from wait(2.0)
        live = []
        now = game_time()
        for i in range(w.get_splash_slots()):
            if now - w.get_splash_spawn_time(i) < 0.45:
                live.append(w.get_splash_location(i))
        exposed = 0
        for loc in live:
            if not trace(loc + unreal.Vector(0, 0, 8.0), loc + unreal.Vector(0, 0, 3000.0)):
                exposed += 1
        out["splash"] = {"placed": w.get_splashes_placed(), "live": len(live), "exposed": exposed}
        # one splash 2.2 m ahead, filmed from above
        x, y, z = open_view["p"]
        yaw = math.radians(open_view["yaw"])
        gz = ground_z(x + math.cos(yaw) * 220.0, y + math.sin(yaw) * 220.0, z + 300.0)
        target = unreal.Vector(x + math.cos(yaw) * 220.0, y + math.sin(yaw) * 220.0, (gz if gz is not None else z))
        stand(open_view)
        aim_at(target)
        yield from wait(0.6)
        seq = yield from look_sequence("splash_ring", "splash", 12, 0.04, 0.05, background=True,
                                       before=lambda s: (w.place_splash_at(target, unreal.Vector(0, 0, 1)), s.update(point=[target.x, target.y, target.z], placed=game_time())))
        out["splash"]["ring_frames"] = len(seq["frames"])

    # ---- under a roof: no rain on the eye, no splash on the floor, the rain seen outside through the window
    if motion_wanted("roof") and roof_view:
        stand(roof_view)
        yield from wait(2.5)
        shells = w.get_editor_property("shells")
        opacity = [round(s.get_material(0).get_scalar_parameter_value("Opacity"), 3) for s in shells]
        out["roof"] = {"shelter": round(w.get_shelter(), 2), "opacity": opacity}
        live = []
        now = game_time()
        for i in range(w.get_splash_slots()):
            if now - w.get_splash_spawn_time(i) < 0.45:
                live.append(w.get_splash_location(i))
        out["roof"]["splash_live"] = len(live)
        out["roof"]["splash_covered"] = sum(1 for loc in live if trace(loc + unreal.Vector(0, 0, 8.0), loc + unreal.Vector(0, 0, 3000.0)))
        if window_view:
            stand(window_view)
            yield from wait(2.0)
            out["roof"]["window_shelter"] = round(w.get_shelter(), 2)
            yield from rain_sequence(w, "rain_window", [0, 1, 2], look="window")


def motion_vec(v):
    return [round(v.x, 2), round(v.y, 2), round(v.z, 2)]


def motion_track(actors_of, seconds, dilation, every=1, extra=None):
    """Positions of the actors given by actors_of() frame after frame, for some game seconds, the game slowed down.
    Returns {name: {"t": [...], "p": [...], ...extra}}"""
    tracks = {}
    set_dilation(dilation)
    t0 = game_time()
    n = 0
    while game_time() - t0 < seconds:
        n += 1
        if n % every == 0:
            now = game_time()
            for a in actors_of():
                try:
                    key = a.get_name()
                    row = tracks.setdefault(key, {"t": [], "p": []})
                    row["t"].append(now)
                    row["p"].append(motion_vec(a.get_actor_location()))
                    if extra:
                        extra(a, row)
                except Exception:
                    pass
        yield from motion_frames(1)
    set_dilation(1.0)
    return tracks


def track_velocity(row, i0=0, i1=None):
    """Mean velocity of a track between two of its samples"""
    t, p = row["t"], row["p"]
    if i1 is None:
        i1 = len(t) - 1
    if i1 <= i0 or t[i1] - t[i0] <= 1e-5:
        return None
    dt = t[i1] - t[i0]
    return [(p[i1][k] - p[i0][k]) / dt for k in range(3)]


def vnorm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return [c / n for c in v]


def vdot(a, b):
    return sum(x * y for x, y in zip(a, b))


def motion_find_surfaces(eye, yaw):
    """Surfaces to shoot at from the eye: a wall that is not metal, a metal one (a container), the ground ahead"""
    found = {}
    for k in range(24):
        a = math.radians(yaw + k * 15.0)
        for pitch in (0.0, -8.0):
            d = unreal.Vector(math.cos(a) * math.cos(math.radians(pitch)), math.sin(a) * math.cos(math.radians(pitch)), math.sin(math.radians(pitch)))
            end = eye + d * 1800.0
            hit = unreal.SystemLibrary.line_trace_single(world(), eye, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore_list(), unreal.DrawDebugTrace.NONE, True)
            t = hit.to_tuple() if hit else None
            # a wall hit in slant: seen along its normal, the jet of an impact is not drawn (ShooterImpactFX)
            if not t or t[3] < 300.0 or t[3] > 1600.0 or abs(t[7].z) > 0.3 or abs(d.x * t[7].x + d.y * t[7].y + d.z * t[7].z) > 0.85:
                continue
            material = t[8].get_name() if t[8] else "none"
            kind = "metal" if "Metal" in material else "wall"
            if kind not in found:
                found[kind] = {"point": t[5], "normal": t[7], "material": material, "distance": t[3]}
    ahead = math.radians(yaw)
    ground = eye + unreal.Vector(math.cos(ahead) * 450.0, math.sin(ahead) * 450.0, -400.0)
    hit = unreal.SystemLibrary.line_trace_single(world(), eye, eye + (ground - eye) * 1.5, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore_list(), unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    if t and t[7].z > 0.8:
        found["ground"] = {"point": t[5], "normal": t[7], "material": t[8].get_name() if t[8] else "none", "distance": t[3]}
    return found


def impact_fx_actors():
    return list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterImpactFX))


def motion_impacts(out, spot):
    """Bullets on a wall, on metal and on the ground: the dust, the jets and the sparks they throw, followed actor by actor,
    and filmed from the side"""
    p = pawn()
    sx, sy, sz = spot["p"]
    movement = p.get_component_by_class(unreal.CharacterMovementComponent)
    p.set_actor_location(unreal.Vector(sx, sy, sz + 100.0), False, True)
    movement.stop_movement_immediately()
    yield from wait(0.5)
    eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
    surfaces = motion_find_surfaces(eye, spot["yaw"])
    out["impacts"] = {"surfaces": {k: {"material": v["material"], "distance_m": round(v["distance"] / 100.0, 1)} for k, v in surfaces.items()}}
    wind = weather_wind()
    w = p.get_current_weapon()
    for kind, surface in surfaces.items():
        if w.get_bullet_count() < 10:
            p.do_reload()
            yield from wait(3.4)
        point, normal = surface["point"], surface["normal"]
        before = set(a.get_name() for a in impact_fx_actors())
        aim_at(point)
        yield from wait(0.3)
        # filmed from the side of the impact, 2.3 m away
        side = unreal.Vector(-normal.y, normal.x, 0.0)
        if side.length() < 0.1:
            side = unreal.Vector(1.0, 0.0, 0.0)
        cam_at = point + normal * 120.0 + side * 200.0 + unreal.Vector(0, 0, 50.0)
        if trace(point + normal * 15.0, cam_at):
            cam_at = point + normal * 230.0 + unreal.Vector(0, 0, 60.0)
        set_dilation(0.1)
        p.do_start_firing()
        yield from motion_frames(2)
        p.do_stop_firing()
        tracks = yield from motion_track(lambda: [a for a in impact_fx_actors() if a.get_name() not in before and a.get_owner() != p], 0.5, 0.1,
                                         extra=lambda a, row: row.update(kind=a.get_effect_kind(), normal=motion_vec(a.get_surface_normal()),
                                                                         forward=motion_vec(a.get_actor_forward_vector()), spawn=a.get_spawn_time()))
        # then a second burst filmed from the side
        yield from wait(0.8)
        view_from(cam_at, point + normal * 25.0)
        yield from frames(3)
        seq = yield from look_sequence("impact_%s" % kind, "impact", 12, 0.03, 0.1, before=lambda s: (p.do_start_firing(), s.update(point=motion_vec(point), normal=motion_vec(normal))))
        p.do_stop_firing()
        view_player()
        puffs, jets, sparks = [], [], []
        for name, row in tracks.items():
            if len(row["t"]) < 4 or row.get("kind") is None:
                continue
            n = vnorm(row["normal"])
            if row["kind"] == 0:
                # the first instants (the puff leaves the surface) and the last ones (it rises and drifts)
                v0 = track_velocity(row, 0, min(3, len(row["t"]) - 1))
                v1 = track_velocity(row, len(row["t"]) // 2, len(row["t"]) - 1)
                if v0 is None or v1 is None:
                    continue
                puffs.append({"along_normal_start": round(vdot(v0, n), 1), "across_start": round(math.sqrt(max(0.0, vdot(v0, v0) - vdot(v0, n) ** 2)), 1),
                              "up_end": round(v1[2], 1), "downwind_end": round(vdot(v1, vnorm([wind[0], wind[1], 0.0])), 1)})
            elif row["kind"] == 1:
                jets.append(round(vdot(vnorm(row["forward"]), n), 3))
            elif row["kind"] == 2:
                half = len(row["t"]) // 2
                v0 = track_velocity(row, 0, max(1, half // 2))
                v1 = track_velocity(row, half, len(row["t"]) - 1)
                if v0 is None or v1 is None:
                    continue
                sparks.append({"out_of_surface": round(vdot(vnorm(v0), n), 3), "vz_start": round(v0[2], 1), "vz_end": round(v1[2], 1),
                               "along_velocity": round(vdot(vnorm(row["forward"]), vnorm(v0)), 3)})
        out["impacts"][kind] = {"puffs": puffs, "jets": jets, "sparks": sparks, "frames": len(seq["frames"])}
        yield from wait(0.6)


def weather_wind():
    w = weather_actor()
    if w:
        v = w.get_wind()
        return [v.x, v.y, 0.0]
    # the breeze of a map without weather (AShooterWeather::GetWorldWind)
    return [180.0, -60.0, 0.0]


def motion_muzzle(out, spot):
    """The wisp at the muzzle of the weapon of the player: it leaves forward and rises"""
    p = pawn()
    before = set(a.get_name() for a in impact_fx_actors())
    pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=spot["yaw"], roll=0.0))
    yield from wait(0.3)
    forward = vnorm(motion_vec(pc().player_camera_manager.get_actor_forward_vector()))
    set_dilation(0.2)
    p.do_start_firing()
    yield from motion_frames(2)
    p.do_stop_firing()
    tracks = yield from motion_track(lambda: [a for a in impact_fx_actors() if a.get_name() not in before and a.get_owner() == p], 0.45, 0.2)
    wisps = []
    for name, row in tracks.items():
        if len(row["t"]) < 6:
            continue
        v0 = track_velocity(row, 0, 2)
        v1 = track_velocity(row, len(row["t"]) // 2, len(row["t"]) - 1)
        if v0 and v1:
            wisps.append({"forward_start": round(vdot(v0, forward), 1), "up_end": round(v1[2], 1)})
    out["muzzle"] = wisps


def casing_actors():
    return list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterShellCasing))


def motion_casings(out, spot):
    """Casings of the rifle of the player: thrown to the right and up, they fall, hop once on the floor and lie there"""
    p = pawn()
    pc().set_control_rotation(unreal.Rotator(pitch=-10.0, yaw=spot["yaw"], roll=0.0))
    yield from wait(0.4)
    m = pc().player_camera_manager
    right = vnorm(motion_vec(m.get_actor_right_vector()))
    forward = vnorm(motion_vec(m.get_actor_forward_vector()))
    before = set(a.get_name() for a in casing_actors())
    seq_holder = {}

    def fire(s):
        p.do_start_firing()
        seq_holder["fired"] = game_time()

    seq = yield from look_sequence("casings", "casings", 12, 0.04, 0.1, before=fire)
    p.do_stop_firing()
    tracks = yield from motion_track(lambda: [a for a in casing_actors() if a.get_name() not in before], 1.6, 0.25,
                                     extra=lambda a, row: row.update(launch=motion_vec(a.get_launch_velocity()), floor=a.get_floor_z(), hits=a.get_floor_hits()))
    rows = []
    for name, row in tracks.items():
        if "launch" not in row or len(row["t"]) < 3:
            continue
        lv = row["launch"]
        lowest = min(q[2] for q in row["p"])
        rows.append({"right": round(vdot(lv, right), 1), "up": round(lv[2], 1), "forward": round(vdot(lv, forward), 1),
                     "below_floor_cm": round(row["floor"] - lowest, 1) if row["floor"] > -1e5 else None, "hits": row["hits"]})
    out["casings"] = {"count": len(rows), "rows": rows[:12], "frames": len(seq["frames"])}


def motion_casingeye(out, spot):
    """Lot 24, cycle 41: the casings of the player and the eye. In film_dock_y at 134.9 s, the sights coming up in a fight,
    a casing passed the cheek a few cm from the camera and covered a third of the picture for two frames. For each case of
    SF_CASINGEYE_CASES (hip, ads, hip_strafe, ads_strafe: stepping aside one way then the other every 0.3 s), with the
    weapon of SF_CASINGEYE_CLASS, 0.8 s of fire slowed down, the casings followed until they lie: the distance to the eye
    when thrown, the nearest (where it was in the view then, cm forward, right, up), the frames not drawn near the eye
    (AShooterShellCasing::NearEyeDistance, SF_CASING_NEAREYE). Frames of the view while firing"""
    cases = [c.strip() for c in os.environ.get("SF_CASINGEYE_CASES", "hip,ads,hip_strafe,ads_strafe").split(",") if c.strip()]
    class_id, option = os.environ.get("SF_CASINGEYE_CLASS", "Assault,0").split(",")
    yaw = spot["yaw"]
    side = unreal.Vector(-math.sin(math.radians(yaw)), math.cos(math.radians(yaw)), 0.0)
    out["casingeye"] = []
    for case in cases:
        p = yield from respawn_as(class_id, int(option))
        park_bots()
        x, y, z = spot["p"]
        # SF_CASINGEYE_AT=x,y,z: another place than the spot of the view (z of the floor), such as inside the gatehouse of
        # Dockside, its west wall 60 cm from 1990,-150,10
        if os.environ.get("SF_CASINGEYE_AT"):
            x, y, z = [float(v) for v in os.environ["SF_CASINGEYE_AT"].split(",")]
        case_yaw = yaw
        wall = None
        if "wall" in case:
            # wall: a wall 12 cm from the capsule on the right, the view along it (casings thrown into the wall come back
            # toward the face), the first yaw of 15 degree steps with a wall within 2.5 m on the right and 3 m free ahead
            for k in range(24):
                wy = yaw + k * 15.0
                right = unreal.Vector(-math.sin(math.radians(wy)), math.cos(math.radians(wy)), 0.0)
                ahead = unreal.Vector(math.cos(math.radians(wy)), math.sin(math.radians(wy)), 0.0)
                chest = unreal.Vector(x, y, z + 140.0)
                h = trace(chest, chest + right * 250.0)
                if not h or vdot(motion_vec(h[6]), motion_vec(right)) > -0.85:
                    continue
                at = h[4] - right * 46.0
                spot_chest = unreal.Vector(at.x, at.y, z + 140.0)
                if trace(spot_chest, spot_chest + ahead * 300.0) or trace(spot_chest, spot_chest - right * 60.0):
                    continue
                x, y, case_yaw = at.x, at.y, wy
                wall = round((h[4] - chest).length() - 46.0, 1)
                break
            if wall is None:
                note("motion casingeye %s: no wall on the right within 2.5 m" % case)
                continue
        p.set_actor_location(unreal.Vector(x, y, z + 100.0), False, True)
        pc().set_control_rotation(unreal.Rotator(pitch=-4.0, yaw=case_yaw, roll=0.0))
        yield from wait(0.6)
        camera = p.get_component_by_class(unreal.CameraComponent)
        if "ads" in case:
            p.do_start_aiming()
            yield from wait(0.7)
        clock = {"t0": game_time()}

        def hold():
            # turn: the view turns right 90 degrees and climbs 8 degrees a second while firing (sights coming up in a fight)
            t_fire = game_time() - clock["fire"] if ("turn" in case and "fire" in clock) else 0.0
            pc().set_control_rotation(unreal.Rotator(pitch=-4.0 + 8.0 * t_fire, yaw=case_yaw + 90.0 * t_fire, roll=0.0))
            if "strafe" in case:
                t = game_time() - clock["t0"]
                p.add_movement_input(side, 1.0 if (t % 0.6) < 0.3 else -1.0, False)

        state["hooks"].append(hold)
        yield from motion_frames(20)
        before = set(a.get_name() for a in casing_actors())
        tracks = {}

        def sample():
            eye = camera.get_world_location()
            for a in casing_actors():
                if a.get_name() in before:
                    continue
                row = tracks.setdefault(a.get_name(), {"d": [], "seen": [], "nearest_at": None, "nearest": 1e9})
                at = a.get_actor_location()
                d = (at - eye).length()
                meshes = a.get_components_by_class(unreal.StaticMeshComponent)
                row["d"].append(round(d, 1))
                row["seen"].append(bool(meshes[0].is_visible()) if meshes else None)
                if d < row["nearest"]:
                    row["nearest"] = d
                    row["nearest_at"] = in_view(camera, at)
                row["launch_eye"] = round(a.get_launch_eye_distance(), 1)
                row["nearest_eye"] = round(a.get_nearest_eye_distance(), 1)
                row["hidden_frames"] = a.get_eye_hidden_frames()

        seq = {"name": "casingeye_" + case, "kind": "casingeye", "step": 0.05, "dilation": 0.25, "frames": []}
        set_dilation(0.25)
        p.do_start_firing()
        clock["fire"] = game_time()
        shot = 0
        while game_time() - clock["fire"] < 2.0:
            if game_time() - clock["fire"] > 0.8 and p.get_current_weapon().is_firing():
                p.do_stop_firing()
            sample()
            if game_time() - clock["fire"] < 1.0 and shot < 12 and game_time() >= clock["fire"] + shot * 0.08:
                yield from motion_capture(seq, "casingeye_%s_%02d" % (case, shot))
                shot += 1
            else:
                yield from motion_frames(1)
        p.do_stop_firing()
        set_dilation(1.0)
        motion_store(seq)
        state["hooks"].remove(hold)
        if "ads" in case:
            p.do_stop_aiming()
        rows = []
        for name, row in tracks.items():
            if not row["d"]:
                continue
            near = [d for d, s in zip(row["d"], row["seen"]) if s and d < 20.0]
            rows.append({"launch_eye": row.get("launch_eye"), "nearest": round(row["nearest"], 1), "nearest_at": row["nearest_at"],
                         "nearest_eye": row.get("nearest_eye"), "hidden_frames": row.get("hidden_frames"),
                         "drawn_within_20": len(near), "drawn_nearest": round(min(near), 1) if near else None})
        nearest = sorted(r["nearest"] for r in rows)
        out["casingeye"].append({"case": case, "weapon": weapon_name(p.get_current_weapon()), "wall_cm": wall, "casings": len(rows),
                                 "nearest_min": nearest[0] if nearest else None, "within_20": sum(1 for d in nearest if d < 20.0),
                                 "within_12": sum(1 for d in nearest if d < 12.0), "hidden": sum(1 for r in rows if r["hidden_frames"]),
                                 "drawn_within_20": sum(r["drawn_within_20"] for r in rows), "frames": len(seq["frames"]),
                                 "rows": sorted(rows, key=lambda r: r["nearest"])[:8]})
        note("motion casingeye %s: %s" % (case, json.dumps({k: v for k, v in out["casingeye"][-1].items() if k != "rows"})))


def projectile_actors():
    return [a for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterProjectile) if a.is_in_flight()]


def motion_tracers(out, spot):
    """Bullets of the player: from the muzzle to the point under the crosshair, the streak behind the bullet"""
    p = pawn()
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
    yield from wait(0.4)
    eye = p.get_component_by_class(unreal.CameraComponent).get_world_location()
    forward = motion_vec(pc().player_camera_manager.get_actor_forward_vector())
    h = trace(eye, eye + unreal.Vector(*forward) * 8000.0)
    target = h[5] if h else eye + unreal.Vector(*forward) * 8000.0
    before = {a.get_name(): motion_vec(a.get_actor_location()) for a in projectile_actors()}

    def tracer_info(a, row):
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            if "Tracer" in c.get_name():
                row["tracer_x"] = c.get_editor_property("relative_location").x
                row["tracer_visible"] = c.is_visible()
        row["forward"] = motion_vec(a.get_actor_forward_vector())

    set_dilation(0.02)
    p.do_start_firing()
    yield from motion_frames(2)
    p.do_stop_firing()
    # the bullets of the player only (a bot fighting elsewhere fires too)
    tracks = yield from motion_track(lambda: [a for a in projectile_actors() if a.get_instigator() == p], 0.03, 0.02, extra=tracer_info)
    rows = []
    for name, row in tracks.items():
        if len(row["t"]) < 3:
            continue
        v = track_velocity(row)
        if v is None or vdot(v, v) < 1e4:
            continue
        start = row["p"][0]
        to_target = vnorm([target.x - start[0], target.y - start[1], target.z - start[2]])
        rows.append({"to_target_deg": round(math.degrees(math.acos(max(-1.0, min(1.0, vdot(vnorm(v), to_target))))), 2),
                     "speed_m_s": round(math.sqrt(vdot(v, v)) / 100.0, 1), "nose_along": round(vdot(vnorm(row["forward"]), vnorm(v)), 4),
                     "tracer_behind": row.get("tracer_x", 0.0) < 0.0, "tracer_seen": row.get("tracer_visible")})
    out["tracers"] = {"target_m": round((target - eye).length() / 100.0, 1), "rows": rows[:10]}
    # filmed from the side, slowed fifty times
    middle = eye + (target - eye) * 0.3
    side = unreal.Vector(-forward[1], forward[0], 0.0)
    view_from(middle + side * 350.0 + unreal.Vector(0, 0, 40.0), middle)
    seq = yield from look_sequence("tracer", "tracer", 12, 0.0015, 0.01, before=lambda s: p.do_start_firing())
    p.do_stop_firing()
    view_player()
    out["tracers"]["frames"] = len(seq["frames"])


def motion_streaks(out, spot):
    """Three eliminations call the drone, five the air strike. The drone circles banked into its turn, the aircraft
    flies level along the line, the loads fall faster and faster nose first, the debris come down and lie on the ground,
    the smoke rises and drifts with the wind"""
    p = pawn()
    sx, sy, sz = spot["p"]
    yaw = spot["yaw"]
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def home():
        p.set_actor_location(unreal.Vector(sx, sy, sz + 100), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw, roll=0.0))

    def enemies():
        return [b for b in bots() if not b.is_dead() and b.get_team_byte() != p.get_team_byte()]

    def kill_one():
        t0 = time.time()
        while time.time() - t0 < 14.0:
            for foe in enemies():
                foe.set_actor_hidden_in_game(False)
                unreal.GameplayStatics.apply_damage(foe, 1000.0, pc(), p, None)
                if foe.is_dead():
                    return True
            yield from wait(0.5)
        return False

    home()
    for k in range(5):
        yield from kill_one()
        yield from frames(10)
        if k == 2:
            pc().use_streak()
            yield from wait(0.3)
            drone = pc().get_last_drone()
            if drone:
                # on station after its transit: followed for three seconds
                yield from wait(4.0)

                def drone_info(a, row):
                    row.setdefault("up", []).append(motion_vec(a.get_actor_up_vector()))
                    row.setdefault("fwd", []).append(motion_vec(a.get_actor_forward_vector()))
                tracks = yield from motion_track(lambda: [drone] if unreal.SystemLibrary.is_valid(drone) else [], 3.0, 1.0, every=6, extra=drone_info)
                row = list(tracks.values())[0] if tracks else None
                if row and len(row["t"]) >= 5:
                    res = []
                    for i in range(1, len(row["t"]) - 1):
                        dt0 = row["t"][i] - row["t"][i - 1]
                        dt1 = row["t"][i + 1] - row["t"][i]
                        v0 = [(row["p"][i][c] - row["p"][i - 1][c]) / dt0 for c in range(3)]
                        v1 = [(row["p"][i + 1][c] - row["p"][i][c]) / dt1 for c in range(3)]
                        acc = [(v1[c] - v0[c]) / (0.5 * (dt0 + dt1)) for c in range(3)]
                        vel = [(v0[c] + v1[c]) * 0.5 for c in range(3)]
                        inward = vnorm([acc[0], acc[1], 0.0])
                        up = row["up"][i]
                        res.append({"nose_along": vdot(vnorm(row["fwd"][i]), vnorm(vel)), "bank_into_turn": vdot([up[0], up[1], 0.0], inward),
                                    "speed": math.sqrt(vdot(vel, vel))})
                    out["drone"] = {"samples": len(res), "nose_along_min": round(min(r["nose_along"] for r in res), 3),
                                    "bank_into_turn_mean": round(sum(r["bank_into_turn"] for r in res) / len(res), 3),
                                    "speed_m_s": round(sum(r["speed"] for r in res) / len(res) / 100.0, 1)}
                # filmed from the player, looking at it
                aim_at(drone.get_actor_location())
                yield from frames(2)
                seq = yield from look_sequence("drone", "drone", 12, 0.12, 1.0, extra=lambda: {"target": motion_vec(drone.get_actor_location())})
                home()
    yield from wait(0.5)
    target = unreal.Vector(sx + fx * 1600.0, sy + fy * 1600.0, sz + 40.0)
    point = unreal.NavigationSystemV1.project_point_to_navigation(world(), target, None, None, unreal.Vector(300, 300, 500))
    aim_at(point if point else target)
    yield from frames(3)
    called = pc().use_streak()
    strike = pc().get_last_airstrike()
    if not strike:
        out["strike"] = {"error": "not called", "ready": bool(pc().is_airstrike_ready()), "streak": pc().get_kill_streak()}
        return
    approach = strike.get_approach_time()
    before = set(a.get_name() for a in impact_fx_actors())
    # aircraft and loads, from the call to the last blast, slowed down five times
    data = {"aircraft": [], "bombs": {}, "debris": [], "t0": game_time()}

    def sample():
        now = game_time()
        if strike.is_aircraft_visible():
            data["aircraft"].append([now] + motion_vec(strike.get_aircraft_world_location()) + motion_vec(strike.get_aircraft_forward()))
        for i in range(strike.get_bomb_count()):
            if strike.is_bomb_falling(i):
                data["bombs"].setdefault(i, []).append([now] + motion_vec(strike.get_bomb_location(i)) + motion_vec(strike.get_bomb_forward(i)))
        for i in range(strike.get_debris_count()):
            loc = strike.get_debris_location(i)
            data["debris"].append([now, i, loc.z, strike.get_debris_ground(i), strike.get_debris_velocity(i).z])

    set_dilation(0.2)
    t_call = game_time()
    while game_time() - t_call < approach + 1.4 and unreal.SystemLibrary.is_valid(strike):
        sample()
        yield from motion_frames(1)
    # the aircraft: level, along the line
    air = data["aircraft"]
    res = {}
    if len(air) >= 3:
        a0, a1 = air[0], air[-1]
        v = [(a1[k] - a0[k]) / max(1e-4, a1[0] - a0[0]) for k in (1, 2, 3)]
        res["aircraft"] = {"speed_m_s": round(math.sqrt(vdot(v, v)) / 100.0, 1), "climb_m_s": round(v[2] / 100.0, 1),
                           "nose_along": round(vdot(vnorm(v), vnorm(a0[4:7])), 3), "samples": len(air)}
    bombs = []
    for i, rows in data["bombs"].items():
        if len(rows) < 6:
            continue
        third = len(rows) // 3
        v_a = [(rows[third][k] - rows[0][k]) / max(1e-4, rows[third][0] - rows[0][0]) for k in (1, 2, 3)]
        v_b = [(rows[-1][k] - rows[-1 - third][k]) / max(1e-4, rows[-1][0] - rows[-1 - third][0]) for k in (1, 2, 3)]
        mid = rows[len(rows) // 2]
        vm = [(rows[len(rows) // 2 + 1][k] - rows[len(rows) // 2 - 1][k]) for k in (1, 2, 3)]
        bombs.append({"vz_start_m_s": round(v_a[2] / 100.0, 1), "vz_end_m_s": round(v_b[2] / 100.0, 1),
                      "nose_along": round(vdot(vnorm(mid[4:7]), vnorm(vm)), 3), "samples": len(rows)})
    res["bombs"] = bombs
    # the debris: never under the ground, lying at the end
    yield from motion_frames(1)
    deepest = 0.0
    # a piece still rising may be under the top of a container it lands on: only those coming down are counted
    for now, i, z, ground, vz in data["debris"]:
        if ground > -1e5 and vz <= 0.0:
            deepest = max(deepest, ground - z)
    t_end = game_time()
    while game_time() - t_end < 2.0 and unreal.SystemLibrary.is_valid(strike):
        for i in range(strike.get_debris_count()):
            z = strike.get_debris_location(i).z
            g = strike.get_debris_ground(i)
            if g > -1e5 and strike.get_debris_velocity(i).z <= 0.0:
                deepest = max(deepest, g - z)
        yield from motion_frames(1)
    lying = 0
    if unreal.SystemLibrary.is_valid(strike):
        for i in range(strike.get_debris_count()):
            if abs(strike.get_debris_velocity(i).z) < 1.0:
                lying += 1
        res["debris_left"] = strike.get_debris_count()
    res["debris_under_ground_cm"] = round(deepest, 1)
    res["debris_lying"] = lying
    set_dilation(1.0)
    # the smoke of the blasts: where the large puffs went
    wind = weather_wind()
    smoke = []
    for a in impact_fx_actors():
        if a.get_name() in before or a.get_effect_kind() != 0:
            continue
        v = a.get_current_velocity()
        smoke.append({"up": round(v.z, 1), "downwind": round(vdot(motion_vec(v), vnorm(wind)), 1)})
    res["smoke"] = smoke[:12]
    out["strike"] = res


def rain_visible(on):
    """The rain and its splashes, hidden while something else is filmed (they would be measured instead of it)"""
    w = weather_actor()
    if w:
        for k in range(3):
            w.set_shell_visible(k, on)
        splashes = w.get_editor_property("splashes")
        if splashes:
            splashes.set_visibility(on)


def set_mpc_vector(world_, mpc, name, value):
    """UKismetMaterialLibrary is MaterialLibrary in Python (the Kismet prefix is dropped)"""
    lib = getattr(unreal, "MaterialLibrary", None) or getattr(unreal, "KismetMaterialLibrary")
    lib.set_vector_parameter_value(world_, mpc, name, value)


def motion_magazine(out, spot):
    """Lot 23: the magazine of the rifle leaves it with the left hand during a reload and comes back. Followed by its
    place (distance to where it sits on the rifle), and filmed in the view of the player"""
    p = pawn()
    w = p.get_current_weapon()
    # the parts of a weapon are not readable on an instance: a weapon without a magazine part puts it at the origin
    if w and hasattr(w, "get_moving_part_places") and w.get_magazine_rest_location().length() < 1.0 and len(w.get_moving_part_places()) >= 2:
        yield from motion_box(out, spot, w)
        return
    if not w or not hasattr(w, "get_magazine_rest_location") or w.get_magazine_rest_location().length() < 1.0:
        out["magazine"] = "no magazine part on %s" % (w.get_name() if w else None)
        return
    pc().set_control_rotation(unreal.Rotator(pitch=-12.0, yaw=spot["yaw"], roll=0.0))
    p.do_start_firing()
    yield from wait(0.4)
    p.do_stop_firing()
    yield from wait(0.6)
    rows = []

    held = {}

    def sample():
        loc, rest = w.get_magazine_location(), w.get_magazine_rest_location()
        rows.append([game_time(), bool(w.is_magazine_in_hand()), round((loc - rest).length(), 2), bool(w.is_reloading())])
        # Lot 24: where the magazine sits on the bone of the left hand (the shell of the shotgun is put the same way)
        if w.is_magazine_in_hand() and "relative" not in held:
            for c in w.get_components_by_class(unreal.StaticMeshComponent):
                if str(c.get_attach_socket_name()) == "hand_l":
                    r = c.get_editor_property("relative_location")
                    q = c.get_editor_property("relative_rotation")
                    b = c.get_editor_property("static_mesh").get_bounds() if c.get_editor_property("static_mesh") else None
                    held["relative"] = [round(r.x, 2), round(r.y, 2), round(r.z, 2), round(q.pitch, 1), round(q.yaw, 1), round(q.roll, 1)]
                    if b:
                        o = b.origin
                        held["mesh_center"] = [round(o.x, 2), round(o.y, 2), round(o.z, 2)]

    set_dilation(0.25)
    t0 = game_time()
    p.do_reload()
    # Lot 24: as long as the reload of the weapon (4.2 s for the machine gun)
    while game_time() - t0 < max(3.2, w.get_active_reload_time() + 0.4):
        sample()
        yield from motion_frames(1)
    set_dilation(1.0)
    in_hand = [r for r in rows if r[1]]
    out["magazine"] = {"samples": len(rows), "in_hand_s": round((in_hand[-1][0] - in_hand[0][0]) if in_hand else 0.0, 2),
                       "farthest_cm": round(max((r[2] for r in rows), default=0.0), 1), "at_end_cm": rows[-1][2] if rows else None,
                       "reload_s": round(sum(1 for r in rows if r[3]) and (max(r[0] for r in rows if r[3]) - t0), 2),
                       # the way of the magazine: time from the start of the reload, in the hand, distance to its place
                       "trace": [[round(r[0] - t0, 3), int(r[1]), r[2]] for r in rows[::4]],
                       "out_s": round(in_hand[0][0] - t0, 2) if in_hand else None, "in_s": round(in_hand[-1][0] - t0, 2) if in_hand else None,
                       "held_on_hand_l": held}
    # filmed: a second reload, twelve frames over it
    p.do_start_firing()
    yield from wait(0.4)
    p.do_stop_firing()
    yield from wait(0.6)
    seq = yield from look_sequence("reload", "reload", 12, 0.18, 0.25, before=lambda s: p.do_reload())
    out["magazine"]["frames"] = len(seq["frames"])


def motion_box(out, spot, w):
    """Lot 24: the reload of the machine gun: the feed cover opens on its hinge, the box goes down and comes back, the
    cover closes. Followed by the places of the moving parts on the weapon frame by frame, and filmed"""
    p = pawn()
    pc().set_control_rotation(unreal.Rotator(pitch=-12.0, yaw=spot["yaw"], roll=0.0))
    p.do_start_firing()
    yield from wait(0.4)
    p.do_stop_firing()
    yield from wait(0.6)
    rest = [motion_vec(v) for v in w.get_moving_part_places()]
    rows = []
    set_dilation(0.25)
    t0 = game_time()
    p.do_reload()
    while game_time() - t0 < w.get_active_reload_time() + 0.4:
        now = [motion_vec(v) for v in w.get_moving_part_places()]
        moved = [round(math.dist(a, b), 1) for a, b in zip(now, rest)]
        rows.append([round(game_time() - t0, 3), moved, [round(a, 2) for a in w.get_moving_part_alphas()], int(w.is_reloading())])
        yield from motion_frames(1)
    set_dilation(1.0)
    parts = len(rest)
    farthest = [max((r[1][k] for r in rows), default=0.0) for k in range(parts)]
    moving_from = [next((r[0] for r in rows if r[1][k] > 1.0), None) for k in range(parts)]
    back_at = [next((r[0] for r in reversed(rows) if r[1][k] > 1.0), None) for k in range(parts)]
    out["magazine"] = {"kind": "moving parts", "parts": parts, "farthest_cm": farthest, "moving_from_s": moving_from, "back_at_s": back_at,
                       "at_end_cm": rows[-1][1] if rows else None, "reload_s": round(max((r[0] for r in rows if r[3]), default=0.0), 2), "trace": rows[::12]}
    p.do_start_firing()
    yield from wait(0.4)
    p.do_stop_firing()
    yield from wait(0.6)
    seq = yield from look_sequence("reload", "reload", 12, 0.32, 0.25, before=lambda s: p.do_reload())
    out["magazine"]["frames"] = len(seq["frames"])


def motion_pump(out, spot):
    """Lot 24: the pump of the shotgun goes back and returns after each shot, the left hand with it. Followed by the
    place of the pump on the weapon (its distance from its rest along the barrel) frame by frame, and filmed"""
    p = pawn()
    w = p.get_current_weapon()
    if not w or not hasattr(w, "get_moving_part_location") or w.get_pellet_count() <= 1:
        out["pump"] = "no pump on %s" % weapon_name(w)
        return
    pc().set_control_rotation(unreal.Rotator(pitch=-8.0, yaw=spot["yaw"], roll=0.0))
    yield from wait(0.6)
    mesh = fp_weapon_mesh(w)
    rest = mesh.get_world_transform().inverse_transform_location(w.get_moving_part_location())
    rows = []
    set_dilation(0.25)
    t0 = game_time()
    p.do_start_firing()
    yield from motion_frames(1)
    p.do_stop_firing()
    while game_time() - t0 < 1.2:
        local = mesh.get_world_transform().inverse_transform_location(w.get_moving_part_location())
        rows.append([round(game_time() - t0, 3), round(rest.y - local.y, 2), round(w.get_moving_part_alpha(), 3), bool(w.is_cycling()), w.get_bullet_count()])
        yield from motion_frames(1)
    set_dilation(1.0)
    back = max((r[1] for r in rows), default=0.0)
    moving = [r for r in rows if r[1] > 0.5]
    out["pump"] = {"samples": len(rows), "travel_cm": round(back, 2), "back_from_s": moving[0][0] if moving else None, "home_at_s": moving[-1][0] if moving else None,
                   "at_end_cm": rows[-1][1] if rows else None, "trace": rows[::3]}
    yield from wait(0.8)
    seq = yield from look_sequence("pump", "pump", 12, 0.06, 0.25, before=lambda s: (p.do_start_firing(), p.do_stop_firing()))
    out["pump"]["frames"] = len(seq["frames"])


def motion_shells(out, spot):
    """Lot 24: the shotgun loaded shell by shell: the left hand goes down for each shell, comes back with it, pushes it in;
    the count goes up one at a time and a shot stops the reload. Followed frame by frame and filmed"""
    p = pawn()
    w = p.get_current_weapon()
    if not w or not hasattr(w, "get_rounds_loaded") or w.get_pellet_count() <= 1:
        out["shells"] = "not a shotgun: %s" % weapon_name(w)
        return
    pc().set_control_rotation(unreal.Rotator(pitch=-8.0, yaw=spot["yaw"], roll=0.0))
    # three shots fired, the pumps done
    for _ in range(3):
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(0.9)
    arms = None
    for c in p.get_components_by_class(unreal.SkeletalMeshComponent):
        if c.does_socket_exist("hand_l") and "First" in c.get_name():
            arms = c
    mesh = fp_weapon_mesh(w)
    # the shell shown in the left hand: a mesh component of the weapon carrying the shell
    shell = None
    for c in w.get_components_by_class(unreal.StaticMeshComponent):
        sm = c.get_editor_property("static_mesh")
        if sm and sm.get_name() == "SM_SF_Shotgun_Shell":
            shell = c
    rows = []
    shell_rows = []
    set_dilation(0.25)
    t0 = game_time()
    start_count = w.get_bullet_count()
    p.do_reload()
    while game_time() - t0 < 2.2:
        hand = mesh.get_world_transform().inverse_transform_location(arms.get_socket_location("hand_l")) if arms else unreal.Vector()
        rows.append([round(game_time() - t0, 3), w.get_bullet_count(), w.get_rounds_loaded(), int(w.is_round_in_hand()), round(hand.y, 1), round(hand.z, 1), int(w.is_reloading())])
        if shell and arms and w.is_round_in_hand():
            d = shell.get_world_location() - arms.get_socket_location("hand_l")
            shell_rows.append([round(d.length(), 1), bool(shell.is_visible()), str(shell.get_attach_parent().get_name()), str(shell.get_attach_socket_name())])
        yield from motion_frames(1)
    set_dilation(1.0)
    counts = [r[1] for r in rows]
    steps = sorted(set(counts))
    out["shells"] = {"start": start_count, "end": counts[-1] if counts else None, "steps": steps, "reload_s": round(max((r[0] for r in rows if r[6]), default=0.0), 2),
                     "in_hand_frames": sum(r[3] for r in rows), "hand_y_range": [min(r[4] for r in rows), max(r[4] for r in rows)] if rows else None,
                     "hand_z_range": [min(r[5] for r in rows), max(r[5] for r in rows)] if rows else None, "trace": rows[::3],
                     "shell_component": shell.get_name() if shell else None, "shell_in_hand": shell_rows[::10]}
    # a reload stopped by a shot as soon as a shell is in
    for _ in range(2):
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(0.9)
    before = w.get_bullet_count()
    p.do_reload()
    yield from wait(0.95)
    loaded = w.get_bullet_count()
    p.do_start_firing()
    yield from frames(3)
    p.do_stop_firing()
    yield from wait(0.2)
    out["shells"]["interrupt"] = {"before": before, "loaded": loaded, "after_shot": w.get_bullet_count(), "still_reloading": bool(w.is_reloading())}
    yield from wait(1.0)
    # filmed: a reload of two shells
    for _ in range(2):
        p.do_start_firing()
        yield from frames(2)
        p.do_stop_firing()
        yield from wait(0.9)
    seq = yield from look_sequence("shells", "shells", 12, 0.12, 0.25, before=lambda s: p.do_reload())
    out["shells"]["frames"] = len(seq["frames"])


def motion_loadpose(out, spot):
    """Lot 24: poses of the shotgun loaded shell by shell, tried in game. SF_LOADPOSES="x y z pitch yaw roll;..." (the
    console variable sf.Shotgun.LoadPose, poses separated by |), for each a reload from the hip and one aiming, filmed in 8 frames"""
    p = pawn()
    w = p.get_current_weapon()
    if not w or w.get_pellet_count() <= 1:
        out["loadpose"] = "not a shotgun: %s" % weapon_name(w)
        return
    poses = [s.strip() for s in os.environ.get("SF_LOADPOSES", "1.5 -9 9 8 14 60").split("|") if s.strip()]
    out["loadpose"] = []
    for k, pose in enumerate(poses):
        # the value in quotes: a value with spaces is cut at the first one otherwise
        console('sf.Shotgun.LoadPose "%s"' % pose)
        read_back = unreal.SystemLibrary.get_console_variable_string_value("sf.Shotgun.LoadPose")
        for aim in (False, True):
            pc().set_control_rotation(unreal.Rotator(pitch=-4.0, yaw=spot["yaw"], roll=0.0))
            for _ in range(3):
                p.do_start_firing()
                yield from frames(2)
                p.do_stop_firing()
                yield from wait(0.9)
            if aim:
                p.do_start_aiming()
                yield from wait(0.5)
            name = "loadpose_%d_%s" % (k, "ads" if aim else "hip")
            seq = yield from look_sequence(name, "loadpose", 8, 0.16, 0.25, before=lambda s: p.do_reload(),
                                           extra=lambda: {"reloading": bool(w.is_reloading()), "bullets": w.get_bullet_count(), "aiming": bool(p.is_aiming()) if hasattr(p, "is_aiming") else None})
            out["loadpose"].append({"pose": pose, "read_back": str(read_back), "aim": aim, "frames": len(seq["frames"]),
                                    "states": [(f.get("reloading"), f.get("bullets"), f.get("aiming")) for f in seq["frames"]]})
            if aim:
                p.do_stop_aiming()
            yield from wait(1.5)
    console("sf.Shotgun.LoadPose %s" % poses[-1])


def motion_adsreload(out, spot):
    """Lot 24: reloads started while aiming, the way the automatic player of the films reloads. For each weapon of
    SF_ADSRELOAD ("Class,option;...", the pistol as "Pistol"), an empty reload aiming in each mode of sf.Weapon.AimReload
    given by SF_ADSRELOAD_MODES (default 0,1,2: as before, sight alignment let go, aim let go) and an empty reload from the
    hip, each filmed in 10 frames over the reload, with the aim, the field of view and the reload progress"""
    todo = [s.strip() for s in os.environ.get("SF_ADSRELOAD", "Assault,0;Assault,2;Scout,0;Scout,1").split(";") if s.strip()]
    out["adsreload"] = []
    for entry in todo:
        if entry == "Pistol":
            p = yield from respawn_as("Assault", 0)
            p.do_cycle_weapon(1) if hasattr(p, "do_cycle_weapon") else None
            yield from wait(1.5)
        else:
            class_id, option = entry.split(",")
            p = yield from respawn_as(class_id, int(option))
        park_bots()
        x, y, z = spot["p"]
        p.set_actor_location(unreal.Vector(x, y, z + 100.0), False, True)
        yield from wait(0.8)
        w = p.get_current_weapon()
        name = weapon_name(w)
        modes = [m.strip() for m in os.environ.get("SF_ADSRELOAD_MODES", "0,1,2").split(",") if m.strip()]
        cases = ["ads_empty_m%s" % m for m in modes] + ["hip_empty"]
        # Lot 24, cycle 28: the cases asked, e.g. "hip_empty,hip_tactical,ads_empty_m1"
        if os.environ.get("SF_ADSRELOAD_CASES"):
            cases = [c.strip() for c in os.environ["SF_ADSRELOAD_CASES"].split(",") if c.strip()]
        # Lot 24, cycle 19: poses of the magazine reload tried side by side, SF_RELOADPOSES="label=keep/pose;..." (keep:
        # sf.Weapon.ReloadKeepTilt, pose: sf.Weapon.ReloadPose, empty for none), each from the hip and aimed in the last mode
        poses = {}
        for item in [s.strip() for s in os.environ.get("SF_RELOADPOSES", "").split(";") if s.strip()]:
            label, value = item.split("=", 1)
            keep, pose = (value.split("/", 1) + [""])[:2]
            poses[label] = (keep.strip() or "-1", pose.strip())
        if poses:
            cases = ["%s_%s" % (c, label) for label in poses for c in ("hip_empty", "ads_empty_m%s" % modes[-1])]
        for case in cases:
            if poses:
                keep, pose = poses[case.rsplit("_", 1)[1]]
                console("sf.Weapon.ReloadKeepTilt %s" % keep)
                console('sf.Weapon.ReloadPose "%s"' % pose)
            mode = case.split("_m")[-1].split("_")[0] if "_m" in case else modes[-1]
            # a fresh weapon when the reserve would not fill one more magazine (the box of the machine gun)
            if w.get_reserve_ammo() < w.get_magazine_size():
                p = yield from (respawn_as("Assault", 0) if entry == "Pistol" else respawn_as(entry.split(",")[0], int(entry.split(",")[1])))
                park_bots()
                p.set_actor_location(unreal.Vector(x, y, z + 100.0), False, True)
                yield from wait(0.8)
                w = p.get_current_weapon()
            console("sf.Weapon.AimReload %s" % mode)
            pc().set_control_rotation(unreal.Rotator(pitch=-4.0, yaw=spot["yaw"], roll=0.0))
            aim = case.startswith("ads") or case.startswith("sprintads")
            if case.startswith("sprintads"):
                # Lot 24, cycle 32: a sprint along the view, then the sights raised as it stops (the automatic player sees
                # an enemy at the end of a sprint and fires its magazine dry through the sight: the reload of the machine
                # gun then put the weapon 9 to 22 cm ahead of the eye, review rev25b)
                yaw_s = spot["yaw"]
                run = unreal.Vector(math.cos(math.radians(yaw_s)), math.sin(math.radians(yaw_s)), 0.0)
                p.do_start_sprint()
                t0 = time.time()
                while time.time() - t0 < 1.2:
                    p.add_movement_input(run, 1.0, False)
                    yield
                p.do_stop_sprint()
                p.do_start_aiming()
                yield from wait(0.3)
            elif aim:
                p.do_start_aiming()
                yield from wait(0.6)
            strafe_hook = None
            if "strafe" in case:
                # Lot 24, cycle 32: stepping aside while the magazine is fired dry and while it is changed (the automatic
                # player fights on the move)
                side_s = unreal.Vector(-math.sin(math.radians(spot["yaw"])), math.cos(math.radians(spot["yaw"])), 0.0)

                def strafe_hook():
                    p.add_movement_input(side_s, 1.0, False)

                state["hooks"].append(strafe_hook)
            look_hook = None
            if "sweep" in case or "down" in case:
                # Lot 24, cycle 33: the view turned and pitched while the magazine is fired dry and changed ("sweep": 40
                # degrees each side at 0.45 Hz and 20 degrees up and down at 0.6 Hz), or looking 35 degrees down ("down").
                # In a review the machine gun came 12 cm from the eye and went from 39 cm left to 50 cm right in a reload
                # begun aiming in a fight (rev29_6, 29.5 to 33.5 s), never in the probes with a still view
                t_look = unreal.GameplayStatics.get_time_seconds(world())

                def look_hook():
                    t = unreal.GameplayStatics.get_time_seconds(world()) - t_look
                    pitch = -35.0 if "down" in case else -4.0
                    yaw = spot["yaw"]
                    if "sweep" in case:
                        pitch += 20.0 * math.sin(2.0 * math.pi * 0.6 * t)
                        yaw += 40.0 * math.sin(2.0 * math.pi * 0.45 * t)
                    pc().set_control_rotation(unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0))

                state["hooks"].append(look_hook)
            if "empty" in case:
                # the last rounds slowed down: the empty weapon starts its reload by itself, filmed from its start
                p.do_start_firing()
                t0 = time.time()
                while time.time() - t0 < 14.0 and w.get_bullet_count() > 3:
                    yield
                # Lot 24, cycle 33: "nodil" cases at full speed from the shots to the end of the reload (the reviews show
                # the machine gun 12 to 19 cm from the eye in every reload begun at full aim, never the slowed probe)
                if "nodil" not in case:
                    set_dilation(0.25)
                # Lot 24, cycle 43: "first" cases keep firing into the sequence, which starts two rounds before the end of
                # the magazine: the reload starts in the tick of the last shot, as in a match, and its first pictures are
                # filmed one by one (on the first picture of a reload begun aiming the rifle came back through the eye,
                # film_dock_ab at 153.20 s, never seen by the probes that start the reload from Python)
                while time.time() - t0 < 24.0 and w.get_bullet_count() > (2 if "first" in case else 0) and not w.is_reloading():
                    yield
                if "first" not in case:
                    p.do_stop_firing()
            else:
                p.do_start_firing()
                yield from frames(3)
                p.do_stop_firing()
                yield from wait(0.5)
            length = max(1.6, w.get_active_reload_time() if w.is_reloading() else 0.0)
            # Lot 24, cycle 32: the length filmed, a tactical reload starting with the sequence (SF_ADSRELOAD_LEN, s)
            length = max(length, float(os.environ.get("SF_ADSRELOAD_LEN", "0") or 0.0))
            # Lot 24, cycle 32: "hipaim" cases, the aim raised once the reload passed SF_ADSRELOAD_AIMAT (0.15)
            aim_at = float(os.environ.get("SF_ADSRELOAD_AIMAT", "0.15")) if case.startswith("hipaim") else -1.0
            aim_raised = []

            def start(seq):
                if not w.is_reloading() and "first" not in case:
                    p.do_reload()

            camera = p.get_component_by_class(unreal.CameraComponent)
            arms = [c for c in p.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().startswith("First Person")]
            fp_fov = camera.get_editor_property("first_person_field_of_view") if camera else 70.0

            def extra():
                if aim_at >= 0.0 and not aim_raised and w.is_reloading() and w.get_reload_progress() >= aim_at:
                    p.do_start_aiming()
                    aim_raised.append(True)
                got = {"reloading": bool(w.is_reloading()), "progress": round(w.get_reload_progress(), 3) if w.is_reloading() else None,
                       "bullets": w.get_bullet_count(), "aiming": bool(p.is_aiming()) if hasattr(p, "is_aiming") else None,
                       "fov": round(unreal.GameplayStatics.get_player_camera_manager(world(), 0).get_fov_angle(), 1)}
                # Lot 24, cycle 28: the way of the left hand and of the magazine in the view (x forward, y right, z up, cm)
                # and on the screen (0 to 1 from the top left, drawn with the first person field of view)
                if camera and arms:
                    for bone in ("hand_l", "lowerarm_l", "upperarm_l", "hand_r"):
                        got[bone] = in_view(camera, arms[0].get_socket_location(bone))
                        got[bone + "_screen"] = on_screen(got[bone], fp_fov)
                    got["magazine"] = in_view(camera, w.get_magazine_location())
                    # Lot 24, cycle 33: the weapon in the view, as the journal line aim_reload gives it, and the view
                    got["weapon"] = in_view(camera, w.get_first_person_mesh().get_world_location())
                    vr = camera.get_world_rotation()
                    got["view"] = [round(vr.pitch, 1), round(vr.yaw, 1)]
                    got["magazine_screen"] = on_screen(got["magazine"], fp_fov)
                    got["magazine_in_hand"] = bool(w.is_magazine_in_hand())
                    # the left hand, the magazine and its well in the space of the weapon hand (the clip places the left
                    # hand there): where the hand should close on the well (sf.Arms.ReloadHandShift)
                    hand_r = arms[0].get_socket_transform("hand_r", unreal.RelativeTransformSpace.RTS_WORLD)
                    for key, loc in (("hand_l_r", arms[0].get_socket_location("hand_l")), ("magazine_r", w.get_magazine_location()), ("well_r", w.get_magazine_rest_location())):
                        v = hand_r.inverse_transform_location(loc)
                        got[key] = [round(v.x, 1), round(v.y, 1), round(v.z, 1)]
                    # Lot 24, cycle 29: the turn of the weapon hand in the view, its three axes (x forward, y right, z up)
                    view = camera.get_world_transform()
                    axes = []
                    for axis in (unreal.Vector(1, 0, 0), unreal.Vector(0, 1, 0), unreal.Vector(0, 0, 1)):
                        d = unreal.MathLibrary.inverse_transform_direction(view, hand_r.transform_direction(axis))
                        axes.append([round(d.x, 3), round(d.y, 3), round(d.z, 3)])
                    got["hand_r_axes"] = axes
                    # Lot 24, cycle 30: the end of a reload played by the clip, as the arms saw it (GetReloadEndValues)
                    inst = arms[0].get_post_process_instance()
                    if inst and hasattr(inst, "get_reload_end_values"):
                        got["arms_end"] = [round(v, 3) for v in inst.get_reload_end_values()]
                    # Lot 24, cycle 31: size and scale of each visible mesh of the weapon and of the player (a long ribbon
                    # crosses the view at the start of the reload of the machine gun, 3 to 18 % of it)
                    sizes = {}
                    for owner in (w, p):
                        for comp in owner.get_components_by_class(unreal.MeshComponent):
                            if not comp.is_visible():
                                continue
                            _o, extent, radius = unreal.SystemLibrary.get_component_bounds(comp)
                            sc = comp.get_world_scale()
                            sizes["%s.%s" % (owner.get_class().get_name()[:12], comp.get_name())] = [
                                round(radius, 1), round(max(extent.x, extent.y, extent.z), 1), round(sc.x, 2), round(sc.y, 2), round(sc.z, 2)]
                    got["sizes"] = sizes
                    # Lot 24, cycle 31: bones far from their parent or from the eye ([cm from parent, cm from eye, parent])
                    far = {}
                    eye = camera.get_world_location()
                    for owner in (w, p):
                        for comp in owner.get_components_by_class(unreal.SkeletalMeshComponent):
                            if not comp.is_visible() or not comp.get_skinned_asset() or (owner == p and not comp.get_name().startswith("First Person")):
                                continue
                            for i in range(comp.get_num_bones()):
                                bone = comp.get_bone_name(i)
                                parent = comp.get_parent_bone(bone)
                                at = comp.get_socket_location(bone)
                                from_parent = (at - comp.get_socket_location(parent)).length() if str(parent) != "None" else 0.0
                                from_eye = (at - eye).length()
                                if from_parent > 25.0 or (from_eye > 120.0 and comp.get_name().startswith("First Person")):
                                    far["%s.%s" % (comp.get_name()[:18], bone)] = [round(from_parent, 1), round(from_eye, 1), str(parent)]
                    got["far_bones"] = far
                    # every bone of the first person arms: [cm from parent, largest scale, smallest scale]
                    bones = {}
                    for comp in arms[:1]:
                        for i in range(comp.get_num_bones()):
                            bone = comp.get_bone_name(i)
                            parent = comp.get_parent_bone(bone)
                            tr = comp.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT)
                            s = tr.scale3d
                            from_parent = (comp.get_socket_location(bone) - comp.get_socket_location(parent)).length() if str(parent) != "None" else 0.0
                            bones[str(bone)] = [round(from_parent, 2), round(max(s.x, s.y, s.z), 3), round(min(s.x, s.y, s.z), 3)]
                    got["arm_bones"] = bones
                # Lot 24, cycle 29: weight of the third person clip on the arms, and angle in degrees between the weapon
                # and its rest in the view before and after the feel component brings it back
                feel = p.get_component_by_class(unreal.ShooterWeaponFeelComponent)
                if feel and hasattr(feel, "get_animation_correction"):
                    c = feel.get_animation_correction()
                    got["feel_corr"] = [round(c.x, 3), round(c.y, 1), round(c.z, 1)]
                # Lot 24, cycle 32: shares of the aim, of the reload pose and of the hip place given back to the reload
                if feel and hasattr(feel, "get_reload_hip_state"):
                    hs = feel.get_reload_hip_state()
                    got["hip_state"] = [round(hs.x, 3), round(hs.y, 3), round(hs.z, 3)]
                # Lot 24, cycle 32: where the weapon rests in the view, the place a third person clip is brought back to
                if feel and hasattr(feel, "get_rest_weapon_location"):
                    rl = feel.get_rest_weapon_location()
                    got["rest"] = [round(rl.x, 1), round(rl.y, 1), round(rl.z, 1)]
                return got

            steps = int(os.environ.get("SF_ADSRELOAD_FRAMES", "10"))
            # Lot 24, cycle 33: the time filmed from the start of the reload (SF_ADSRELOAD_SPAN, s), to see its first frames one
            # by one (a sleeve across the sights at 0.5 % of a reload of the machine gun begun aiming, gone at 2.7 %)
            span = float(os.environ.get("SF_ADSRELOAD_SPAN", "0") or 0.0)
            span = span if span > 0.0 else max(length, w.get_active_reload_time())
            seq = yield from look_sequence("adsreload_%s_%s" % (name, case), "adsreload", steps, span / (steps - 1.0),
                                           1.0 if "nodil" in case else 0.25, before=start, extra=extra)
            if "first" in case:
                p.do_stop_firing()
            if strafe_hook:
                state["hooks"].remove(strafe_hook)
            if look_hook:
                state["hooks"].remove(look_hook)
            out["adsreload"].append({"weapon": name, "case": case, "frames": len(seq["frames"]),
                                     "states": [(f.get("reloading"), f.get("progress"), f.get("bullets"), f.get("aiming"), f.get("fov")) for f in seq["frames"]],
                                     "path": [{k: f.get(k) for k in ("progress", "hand_l", "hand_l_screen", "lowerarm_l", "lowerarm_l_screen", "upperarm_l",
                                                                      "hand_r_screen", "magazine", "magazine_screen", "magazine_in_hand")} for f in seq["frames"]]})
            if aim or aim_raised:
                p.do_stop_aiming()
            t0 = time.time()
            while time.time() - t0 < 6.0 and w.is_reloading():
                yield
            yield from wait(0.8)
    console("sf.Weapon.AimReload 1")
    if os.environ.get("SF_RELOADPOSES"):
        console("sf.Weapon.ReloadKeepTilt -1")
        console('sf.Weapon.ReloadPose "0 0 0 0 0 0"')


def motion_adsfire(out, spot):
    """Lot 24, cycle 34: a long fight through the sights, then the sights let go. In the reviews the weapon of the pose, before
    the sight alignment, went from 35 to 101 degrees off its rest in a fight aimed for 14 s with the machine gun (rev36_6, 2
    degrees more each tenth of a second of a burst), and the films show the weapon upright at the right edge of the screen
    for 0.1 to 0.2 s when the sights come down, then leaning 45 degrees for half a second (film_towndom_n 23.5 and 11.0 s,
    film_dock_n 22.2 s with the rifle). For each weapon of SF_ADSFIRE ("Class,option;...") and each case of
    SF_ADSFIRE_CASES: "bursts" (0.5 s of fire every 0.8 s), "still" (the sights held without a shot), "strafe" in a case
    (stepping aside one way then the other), the view held as the automatic player holds it on an enemy. Each frame of the
    fight: the angle of the weapon to its rest, the turn of the hand, the head and the upper body in the view, the montage of
    the arms. Then the sights let go, 40 frames at 1/60 s"""
    todo = [s.strip() for s in os.environ.get("SF_ADSFIRE", "Assault,2").split(";") if s.strip()]
    cases = [c.strip() for c in os.environ.get("SF_ADSFIRE_CASES", "bursts,still,bursts_strafe").split(",") if c.strip()]
    length = float(os.environ.get("SF_ADSFIRE_LEN", "6") or 6.0)
    out["adsfire"] = []
    x, y, z = spot["p"]
    yaw = spot["yaw"]
    side = unreal.Vector(-math.sin(math.radians(yaw)), math.cos(math.radians(yaw)), 0.0)

    def axes_in_view(view, transform):
        got = []
        for axis in (unreal.Vector(1, 0, 0), unreal.Vector(0, 1, 0), unreal.Vector(0, 0, 1)):
            d = unreal.MathLibrary.inverse_transform_direction(view, transform.transform_direction(axis))
            got.append([round(d.x, 3), round(d.y, 3), round(d.z, 3)])
        return got

    for entry in todo:
        class_id, option = entry.split(",")
        for case in cases:
            p = yield from respawn_as(class_id, int(option))
            park_bots()
            p.set_actor_location(unreal.Vector(x, y, z + 100.0), False, True)
            yield from wait(0.8)
            w = p.get_current_weapon()
            name = weapon_name(w)
            feel = p.get_component_by_class(unreal.ShooterWeaponFeelComponent)
            camera = p.get_component_by_class(unreal.CameraComponent)
            arms = [c for c in p.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().startswith("First Person")]
            if not (feel and camera and arms):
                out["adsfire"].append({"weapon": name, "case": case, "error": "no feel component, camera or arms"})
                continue
            arm = arms[0]
            clock = {"t0": game_time(), "strafe": 0.0}

            def hold():
                # the view on the enemy, as the automatic player sets it each frame (the kick of the shots taken back)
                t = game_time() - clock["t0"]
                want_pitch, want_yaw = -4.0, yaw
                if "sweep" in case:
                    # the view turned and pitched while aiming: 25 degrees each side at 0.3 Hz, 8 up and down at 0.5 Hz
                    want_pitch += 8.0 * math.sin(2.0 * math.pi * 0.5 * t)
                    want_yaw += 25.0 * math.sin(2.0 * math.pi * 0.3 * t)
                if "follow" in case:
                    # the kick of the shots left in the view and taken back as the automatic player does (UpdateAim: an
                    # interpolation at its aim speed, no faster than its turn rate)
                    cur = pc().get_control_rotation()
                    dt = max(unreal.GameplayStatics.get_world_delta_seconds(world()), 1e-4)
                    nxt = unreal.MathLibrary.r_interp_to(cur, unreal.Rotator(pitch=want_pitch, yaw=want_yaw, roll=0.0), dt, 9.0)
                    pc().set_control_rotation(unreal.Rotator(pitch=nxt.pitch, yaw=nxt.yaw, roll=0.0))
                else:
                    pc().set_control_rotation(unreal.Rotator(pitch=want_pitch, yaw=want_yaw, roll=0.0))
                if "strafe" in case:
                    t = game_time() - clock["t0"]
                    p.add_movement_input(side, 1.0 if (t % 2.0) < 1.0 else -1.0, False)

            def sample():
                view = camera.get_world_transform()
                c = feel.get_animation_correction()
                got = {"t": round(game_time() - clock["t0"], 3), "corr": [round(c.x, 3), round(c.y, 1), round(c.z, 1)],
                       "aim": round(p.get_component_by_class(unreal.ShooterAimComponent).get_aim_alpha(), 3) if p.get_component_by_class(unreal.ShooterAimComponent) else None,
                       "firing": bool(w.is_firing()) if hasattr(w, "is_firing") else None, "bullets": w.get_bullet_count()}
                vr = camera.get_world_rotation()
                got["view"] = [round(vr.pitch, 1), round(vr.yaw, 1)]
                got["actor_yaw"] = round(p.get_actor_rotation().yaw, 1)
                for bone in ("hand_r", "head", "spine_03", "clavicle_r", "upperarm_r", "lowerarm_r"):
                    got[bone] = axes_in_view(view, arm.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_WORLD))
                got["arms"] = axes_in_view(view, arm.get_world_transform())
                got["weapon"] = axes_in_view(view, w.get_first_person_mesh().get_world_transform())
                got["weapon_at"] = in_view(camera, w.get_first_person_mesh().get_world_location())
                inst = arm.get_anim_instance()
                montage = inst.get_current_active_montage() if inst else None
                got["montage"] = montage.get_name() if montage else None
                got["montage_pos"] = round(inst.montage_get_position(montage), 3) if montage else None
                return got

            state["hooks"].append(hold)
            p.do_start_aiming()
            yield from motion_frames(40)
            clock["t0"] = game_time()
            rows = []
            firing = False
            while game_time() - clock["t0"] < length:
                t = game_time() - clock["t0"]
                want = "still" not in case and (t % 0.8) < 0.5 and w.get_bullet_count() > 2
                if want and not firing:
                    p.do_start_firing()
                    firing = True
                elif not want and firing:
                    p.do_stop_firing()
                    firing = False
                rows.append(sample())
                yield from motion_frames(1)
            if firing:
                p.do_stop_firing()
            # the sights held 0.5 s after the last shot, as the automatic player holds them after the enemy is gone
            t_end = game_time()
            while game_time() - t_end < 0.5:
                rows.append(sample())
                yield from motion_frames(1)

            def release(seq):
                p.do_stop_aiming()

            seq = yield from look_sequence("adsfire_%s_%s" % (name, case), "adsfire", int(os.environ.get("SF_ADSFIRE_FRAMES", "40")), 1.0 / 60.0, 1.0,
                                           before=release, extra=sample)
            state["hooks"].remove(hold)
            out["adsfire"].append({"weapon": name, "case": case, "rows": rows, "release": seq["frames"]})
            measure("adsfire", out["adsfire"])
            yield from wait(0.8)


def find_traversal_place(p, wanted=""):
    """A place in front of a cover of the builder where the player would make the move `wanted` (VAULT, MANTLE, CLIMB,
    any when empty), as in test_anim: its location, the yaw toward the cover and the kind of move, or None"""
    data = builder_checks()
    tc = p.get_traversal_component()
    places = []
    for c in (data or {}).get("raw", {}).get("covers", []):
        nx, ny = -math.sin(math.radians(c["yaw"])), math.cos(math.radians(c["yaw"]))
        for sign in (1.0, -1.0):
            for dist in (85.0, 105.0, 130.0):
                places.append((c["x"] + nx * dist * sign, c["y"] + ny * dist * sign, math.degrees(math.atan2(-ny * sign, -nx * sign))))
    for (x, y, face) in places[:400]:
        z = ground_z(x, y, 4000.0)
        if z is None:
            continue
        p.set_actor_location(unreal.Vector(x, y, z + 96.0), False, True)
        p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=0, yaw=face, roll=0))
        yield from frames(3)
        kind = str(tc.find_traversal()[0]).split(".")[-1].split(":")[0]
        if kind in ("VAULT", "MANTLE", "CLIMB") and (not wanted or kind == wanted):
            return (p.get_actor_location(), face, kind)
    return None


def motion_walkline(out, spot):
    """Lot 24, cycle 36: the player walks along given lines, a capture every 6 frames with the place of the eye. For the
    signs on two posts: under the checkpoint sign, raised over the head, and into the posts of a narrow sign, which now
    block. SF_WALKLINE: "x0,y0,x1,y1" lines separated by "|", walked from the first point toward the second, the ground
    found on the navigation (SF_WALKLINE_SECONDS: longest walk of each, default 4)"""
    lines = [v for v in os.environ.get("SF_WALKLINE", "").split("|") if v.strip()]
    longest = float(os.environ.get("SF_WALKLINE_SECONDS", "4"))
    p = pawn()
    movement = p.get_component_by_class(unreal.CharacterMovementComponent)
    out["walkline"] = []
    for k, line in enumerate(lines):
        x0, y0, x1, y1 = [float(v) for v in line.split(",")[:4]]
        start = unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(x0, y0, 200.0), None, None, unreal.Vector(100.0, 100.0, 2000.0))
        if not start:
            out["walkline"].append({"line": line, "error": "start off the navigation"})
            continue
        yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
        forward = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
        park_bots()
        p.set_actor_location(unreal.Vector(start.x, start.y, start.z + 100.0), False, True)
        movement.stop_movement_immediately()
        pc().set_control_rotation(unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
        yield from wait(0.8)
        seq = {"name": "walkline%d" % k, "line": line, "frames": []}
        state["hooks"] = [lambda: p.add_movement_input(forward, 1.0, False)]

        def extra():
            e = p.get_actor_location()
            return {"x": round(e.x), "y": round(e.y), "z": round(e.z), "speed": round(math.hypot(p.get_velocity().x, p.get_velocity().y))}
        t0 = game_time()
        i = 0
        while game_time() - t0 < longest:
            yield from motion_capture(seq, "walkline%d_%03d" % (k, i), extra, after=5)
            i += 1
            here = p.get_actor_location()
            if (here.x - x1) * forward.x + (here.y - y1) * forward.y > 0.0:
                break
        state["hooks"] = []
        movement.stop_movement_immediately()
        last = seq["frames"][-1] if seq["frames"] else {}
        out["walkline"].append({"line": line, "frames": len(seq["frames"]), "end": [last.get("x"), last.get("y"), last.get("z")],
                                "left": round(math.hypot(x1 - last.get("x", x1), y1 - last.get("y", y1)))})
        motion_store(seq)


def motion_airpose(out, spot):
    """Lot 24, cycle 24: the weapon while the player is in the air and while he sprints. In a film of R4 the machine gun
    rose across the middle of the screen for 0.7 s as the automatic player walked off a step of 75 cm. For each weapon
    of SF_AIRPOSE ("Class,option;...", default the rifle and the machine gun): a jump on the spot, a walk off a drop of
    75 cm (the film case), a drop of 150 cm, a sprint and a vault, mantle or climb over a cover of the builder
    (SF_AIRPOSE_MOVES, default VAULT,MANTLE,CLIMB), each in 10 frames with the fall state, the speeds and the sprint"""
    # "|" also separates the weapons: run_probe.ps1 -Env splits its pairs on ";"
    todo = [s.strip() for s in os.environ.get("SF_AIRPOSE", "Assault,0;Assault,2").replace("|", ";").split(";") if s.strip()]
    cases = [s.strip() for s in os.environ.get("SF_AIRPOSE_CASES", "jump,walkdrop,drop,sprint,vault").split(",") if s.strip()]
    out["airpose"] = []
    x, y, z = spot["p"]
    yaw = spot["yaw"]
    forward = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
    for entry in todo:
        class_id, option = entry.split(",")
        p = yield from respawn_as(class_id, int(option))
        park_bots()
        movement = p.get_component_by_class(unreal.CharacterMovementComponent)
        name = weapon_name(p.get_current_weapon())

        def home(lift=100.0):
            p.set_actor_location(unreal.Vector(x, y, z + lift), False, True)
            movement.stop_movement_immediately()
            pc().set_control_rotation(unreal.Rotator(pitch=-4.0, yaw=yaw, roll=0.0))

        def extra():
            v = p.get_velocity()
            return {"falling": bool(movement.is_falling()), "vz": round(v.z), "speed": round(math.hypot(v.x, v.y)),
                    "sprint": bool(p.is_sprinting()), "z": round(p.get_actor_location().z)}

        def push():
            p.add_movement_input(forward, 1.0, False)

        for case in cases:
            if case in ("wall", "adswall"):
                # the player walks into the nearest wall from 1.5 m and keeps pushing (the R4 film: the machine gun rose
                # across the view in 50 ms with a concrete post in front of the eyes). adswall: the same through the sight,
                # where the aim point of the arms Blueprint, kept 2.5 m ahead since the cycle 24, must not move the sight
                aiming = case == "adswall"
                home()
                yield from wait(0.6)
                here = p.get_actor_location()
                eye = unreal.Vector(here.x, here.y, here.z + 60.0)
                best = None
                for k in range(16):
                    yaw_k = k * 22.5
                    d = unreal.Vector(math.cos(math.radians(yaw_k)), math.sin(math.radians(yaw_k)), 0.0)
                    hit = unreal.SystemLibrary.line_trace_single(world(), eye, eye + d * 1500.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [p], unreal.DrawDebugTrace.NONE, True)
                    t = hit.to_tuple() if hit else None
                    if t and t[0] and 250.0 < t[3] and (best is None or t[3] < best[0]):
                        best = (t[3], yaw_k, d)
                if not best:
                    out["airpose"].append({"weapon": name, "case": case, "frames": 0, "states": "no wall found"})
                    continue
                dist, yaw_w, d = best
                start = unreal.Vector(eye.x + d.x * (dist - 150.0), eye.y + d.y * (dist - 150.0), here.z)
                p.set_actor_location(start, False, True)
                movement.stop_movement_immediately()
                pc().set_control_rotation(unreal.Rotator(pitch=-2.0, yaw=yaw_w, roll=0.0))
                yield from wait(0.6)

                def walk_in():
                    p.add_movement_input(d, 1.0, False)

                def wall_extra():
                    row = extra()
                    hit = unreal.SystemLibrary.line_trace_single(world(), p.get_actor_location(), p.get_actor_location() + d * 300.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [p], unreal.DrawDebugTrace.NONE, True)
                    t = hit.to_tuple() if hit else None
                    row["wall_cm"] = round(t[3]) if t and t[0] else None
                    return row

                if aiming:
                    p.do_start_aiming()
                    yield from wait(0.6)
                state["hooks"].append(walk_in)
                seq = yield from look_sequence("airpose_%s_%s" % (name, case), "airpose", 14, 0.15, 0.25, extra=wall_extra)
                state["hooks"].remove(walk_in)
                if aiming:
                    p.do_stop_aiming()
                out["airpose"].append({"weapon": name, "case": case, "wall_yaw": yaw_w, "frames": len(seq["frames"]),
                                       "states": [(f.get("wall_cm"), f.get("speed")) for f in seq["frames"]]})
                yield from wait(0.5)
                continue
            if case == "adsfire":
                # Lot 24, cycle 25: the red dot sight through its window while the player aims, fires and steps aside
                # (the sway, the recoil and the dot move together; a still frame does not show the sight in a fight)
                home()
                yield from wait(1.0)
                side = unreal.Vector(-forward.y, forward.x, 0.0)
                p.do_start_aiming()
                yield from wait(0.6)

                def strafe():
                    p.add_movement_input(side, 1.0, False)

                state["hooks"].append(strafe)
                seq = yield from look_sequence("airpose_%s_adsfire" % name, "airpose", 14, 0.08, 0.25, before=lambda s: p.do_start_firing(),
                                               extra=lambda: dict(extra(), ammo=p.get_current_weapon().get_bullet_count()))
                p.do_stop_firing()
                state["hooks"].remove(strafe)
                p.do_stop_aiming()
                out["airpose"].append({"weapon": name, "case": case, "frames": len(seq["frames"]),
                                       "states": [(f.get("speed"), f.get("ammo")) for f in seq["frames"]]})
                yield from wait(0.6)
                continue
            if case == "inspect":
                # the inspection of the weapon (key I): up in front of the eyes, turned across, then rolled over
                home()
                yield from wait(1.0)
                seq = yield from look_sequence("airpose_%s_inspect" % name, "airpose", 12, 0.25, 0.25, before=lambda s: p.do_inspect(),
                                               extra=lambda: dict(extra(), inspecting=bool(p.is_inspecting_weapon())))
                out["airpose"].append({"weapon": name, "case": case, "frames": len(seq["frames"]), "states": [f.get("inspecting") for f in seq["frames"]]})
                yield from wait(3.5)
                continue
            if case == "vault":
                # a vault, a mantle and a climb over covers of the builder (the only moves that lower the weapon for 0.7 s,
                # and the R4 film logged a climb of 149 cm near the raised machine gun). SF_AIRPOSE_MOVES chooses them
                for move in [m.strip() for m in os.environ.get("SF_AIRPOSE_MOVES", "VAULT,MANTLE,CLIMB").split(",") if m.strip()]:
                    found = yield from find_traversal_place(p, move)
                    if not found:
                        out["airpose"].append({"weapon": name, "case": move.lower(), "frames": 0, "states": "no obstacle found"})
                        continue
                    place, face, kind = found
                    p.set_actor_location(place, False, True)
                    movement.stop_movement_immediately()
                    pc().set_control_rotation(unreal.Rotator(pitch=-4.0, yaw=face, roll=0.0))
                    yield from wait(0.8)

                    def go(seq):
                        p.do_jump_start()

                    def vault_extra():
                        row = extra()
                        row["traversing"] = bool(p.is_traversing())
                        row["progress"] = round(p.get_traversal_component().get_progress(), 2) if p.is_traversing() else None
                        return row

                    seq = yield from look_sequence("airpose_%s_%s" % (name, kind.lower()), "airpose", 10, 0.1, 0.25, before=go, extra=vault_extra)
                    out["airpose"].append({"weapon": name, "case": kind.lower(), "frames": len(seq["frames"]),
                                           "states": [(f.get("traversing"), f.get("progress"), f.get("vz"), f.get("speed")) for f in seq["frames"]]})
                    yield from wait(0.8)
                continue
            home()
            yield from wait(1.2)
            walking = case in ("walkdrop", "sprint")
            if walking:
                state["hooks"].append(push)
            if case == "sprint":
                p.do_start_sprint()
                yield from motion_frames(60)
            elif walking:
                yield from motion_frames(40)

            def start(seq, case=case):
                if case == "jump":
                    p.jump()
                elif case == "walkdrop":
                    # the walk keeps its speed: only the height changes
                    here = p.get_actor_location()
                    p.set_actor_location(unreal.Vector(here.x, here.y, here.z + 75.0), False, True)
                elif case == "drop":
                    home(250.0)

            seq = yield from look_sequence("airpose_%s_%s" % (name, case), "airpose", 10, 0.09 if case != "sprint" else 0.15, 0.25,
                                           before=start, extra=extra)
            if walking:
                state["hooks"].remove(push)
            if case == "sprint":
                p.do_stop_sprint()
            out["airpose"].append({"weapon": name, "case": case, "frames": len(seq["frames"]),
                                   "states": [(f.get("falling"), f.get("vz"), f.get("speed"), f.get("sprint")) for f in seq["frames"]]})
            yield from wait(0.6)


def wind_collection():
    return unreal.load_object(None, "/Game/Environment/Shared/MPC_SF_Wind.MPC_SF_Wind")


def motion_vegetation(out, spot):
    """The dry grass of the quarry bends with the wind. A clump near the player is filmed from its side, across the
    wind: one frame with the wind of the materials set to nothing, then the wind back, and frames that follow its tips"""
    sx, sy, sz = spot["p"]
    here = unreal.Vector(sx, sy, sz)
    best = None
    for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.StaticMeshActor):
        c = a.static_mesh_component
        sm = c.get_editor_property("static_mesh") if c else None
        if not sm or not sm.get_name().startswith("SM_R4_DryGrass"):
            continue
        d = (a.get_actor_location() - here).length()
        if d < 3500.0 and (best is None or a.get_actor_scale3d().z * 1000.0 - d > best[0]):
            best = (a.get_actor_scale3d().z * 1000.0 - d, a)
    if not best:
        out["vegetation"] = "no dry grass on this map"
        return
    clump = best[1]
    origin, extent = clump.get_actor_bounds(False)
    wind = weather_wind()
    down = vnorm(wind)
    across = unreal.Vector(-down[1], down[0], 0.0)
    # the clump stands from the ground, its blades reach the top of its bounds
    base_z = origin.z - extent.z
    target = unreal.Vector(origin.x, origin.y, base_z + extent.z * 1.1)
    cam = target + across * 200.0 + unreal.Vector(0, 0, 10.0)
    if trace(target, cam):
        cam = target - across * 200.0 + unreal.Vector(0, 0, 10.0)
    top = unreal.Vector(origin.x, origin.y, base_z + extent.z * 1.5)
    mpc = wind_collection()
    view_from(cam, target)
    yield from frames(5)
    info = lambda: {"top": motion_vec(top), "wind": wind, "height_cm": round(extent.z * 2.0, 1)}
    if mpc:
        set_mpc_vector(world(), mpc, "Wind", unreal.LinearColor(0.0, 0.0, 0.0, 0.0))
        yield from frames(8)
    seq = {"name": "grass", "kind": "grass", "step": 0.1, "dilation": 1.0, "frames": []}
    yield from motion_capture(seq, "grass_calm", lambda: dict(info(), calm=True))
    if mpc:
        strength = min(1.0, math.hypot(wind[0], wind[1]) / 500.0)
        set_mpc_vector(world(), mpc, "Wind", unreal.LinearColor(wind[0], wind[1], 0.0, strength))
    yield from frames(3)
    t0 = game_time()
    for i in range(20):
        while game_time() < t0 + i * 0.1:
            yield from motion_frames(1)
        yield from motion_capture(seq, "grass_%02d" % i, info)
    motion_store(seq)
    view_player()
    out["vegetation"] = {"mesh": clump.static_mesh_component.get_editor_property("static_mesh").get_name(), "height_cm": round(extent.z * 2.0, 1),
                         "material": clump.static_mesh_component.get_material(0).get_name() if clump.static_mesh_component.get_material(0) else None,
                         "distance_m": round((cam - target).length() / 100.0, 1), "frames": len(seq["frames"])}


def net_grid():
    """Lot 24: the grid of the net of SM_R4_CamoNet as the asset holds it (15 x 15 points, local cm), written by
    Tools/AssetSetup/lot24_raise_camo_net.py; None when absent"""
    path = os.path.join(unreal.Paths.project_saved_dir(), "Lot24", "build", "camonet_grid.json")
    if not os.path.exists(path):
        return None
    data = json.load(open(path))
    grid = {(p[0], p[1]): p[4] for p in data["points"]}
    return data["step"], grid


def net_height(step, grid, lx, ly):
    """Height of the net (local cm) over a local point, between its four grid points; None outside the net"""
    u, v = (lx + 250.0) / step, (ly + 250.0) / step
    if u < 0.0 or v < 0.0 or u > 14.0 or v > 14.0:
        return None
    i, j = min(int(u), 13), min(int(v), 13)
    fu, fv = u - i, v - j
    z = [grid.get(k) for k in ((i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1))]
    if None in z:
        return None
    return (z[0] * (1 - fu) + z[1] * fu) * (1 - fv) + (z[2] * (1 - fu) + z[3] * fu) * fv


def motion_nets(out):
    """Lot 24: the camouflage nets of R4 stay over the eyes of a player who walks under them. Before the Lot 24 their
    edges drooped to one meter and the net filled the picture of a player passing under it. The net has no collision:
    its height comes from the grid of the asset (net_grid), placed by the transform of each net. For each net the
    player walks from 5 m outside through its middle, from each side open at eye height, a frame every 0.1 s, and the
    height of the net over the camera is read at each frame. Then every point under the net where a player can stand
    (ground within 60 cm of the foot of the net) is tried with the eye 165 cm over the ground"""
    found = net_grid()
    if not found:
        out["nets"] = "no grid of the net (Tools/AssetSetup/lot24_raise_camo_net.py)"
        check("24.7: the camouflage nets of R4 stay over the eyes of a player who walks under them", False, out["nets"])
        return
    step, grid = found
    nets = []
    for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.StaticMeshActor):
        c = a.static_mesh_component
        sm = c.get_editor_property("static_mesh") if c else None
        if sm and sm.get_name().startswith("SM_R4_CamoNet"):
            nets.append(a)
    if not nets:
        out["nets"] = "no camouflage net on this map"
        return
    p = pawn()
    movement = p.get_component_by_class(unreal.CharacterMovementComponent)
    rows = []
    for a in nets:
        xf = a.get_actor_transform()
        center = a.get_actor_location()
        yaw0 = a.get_actor_rotation().yaw
        label = a.get_actor_label() if hasattr(a, "get_actor_label") else a.get_name()
        ignore = ignore_list() + [a]

        def gap_at(point, xf=xf):
            """the net over a world point, minus its height (cm); None outside the net"""
            local = unreal.MathLibrary.inverse_transform_location(xf, point)
            z = net_height(step, grid, local.x, local.y)
            if z is None:
                return None
            return unreal.MathLibrary.transform_location(xf, unreal.Vector(local.x, local.y, z)).z - point.z

        row = {"net": label, "center": motion_vec(center), "walks": []}
        # every point where a player can stand under the net, the eye 165 cm over the ground
        stand = []
        for gx in range(-240, 241, 40):
            for gy in range(-240, 241, 40):
                w = unreal.MathLibrary.transform_location(xf, unreal.Vector(gx, gy, 0.0))
                gz = ground_z(w.x, w.y, top=center.z + 450.0, ignore=ignore)
                if gz is None or gz - center.z > 60.0:
                    continue
                g = gap_at(unreal.Vector(w.x, w.y, gz + 165.0))
                if g is not None:
                    stand.append(round(g, 1))
        row["stand_points"] = len(stand)
        row["stand_min_gap_cm"] = min(stand) if stand else None
        for k in range(4):
            ang = math.radians(yaw0 + 90.0 * k)
            d = unreal.Vector(math.cos(ang), math.sin(ang), 0.0)
            sk = center + d * 500.0
            gz = ground_z(sk.x, sk.y, top=center.z + 450.0, ignore=ignore)
            if gz is None or abs(gz - center.z) > 120.0:
                continue
            if trace(unreal.Vector(sk.x, sk.y, gz + 120.0), unreal.Vector(center.x, center.y, center.z + 120.0), ignore):
                continue
            start = unreal.Vector(sk.x, sk.y, gz)
            park_bots()
            put_player(start.x, start.y, math.degrees(math.atan2(-d.y, -d.x)), pitch=0.0, z=start.z)
            yield from wait(0.4)

            def info():
                cam = pc().player_camera_manager.get_camera_location()
                return {"gap_up_cm": gap_at(cam)}

            seq = {"name": "net_%s_%d" % (label, k), "kind": "net", "step": 0.1, "dilation": 1.0, "frames": []}
            back = unreal.Vector(-d.x, -d.y, 0.0)
            state["hooks"] = [lambda back=back: p.add_movement_input(back, 1.0, False)]
            t0 = game_time()
            for i in range(26):
                while game_time() < t0 + i * 0.1:
                    yield from motion_frames(1)
                yield from motion_capture(seq, "net_%s_%d_%02d" % (label, k, i), info, after=0)
            state["hooks"] = []
            movement.stop_movement_immediately()
            motion_store(seq)
            gaps = [f["gap_up_cm"] for f in seq["frames"] if f.get("gap_up_cm") is not None]
            row["walks"].append({"side": k, "frames_under_net": len(gaps), "min_gap_up_cm": round(min(gaps), 1) if gaps else None,
                                 "walked_m": round((p.get_actor_location() - start).length() / 100.0, 1)})
        rows.append(row)
    out["nets"] = rows
    walks = [w for r in rows for w in r["walks"] if w["frames_under_net"]]
    ok = bool(walks) and all(w["min_gap_up_cm"] >= 15.0 for w in walks) and all((r["stand_min_gap_cm"] or 0.0) >= 15.0 for r in rows)
    check("24.7: the camouflage nets of R4 stay over the eyes of a player who walks under them", ok, rows)


def flag_actors():
    return list(unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.ShooterFlag))


def motion_flags(out):
    """The flags of Domination fly downwind and their cloth waves from the pole to its free edge"""
    flags = flag_actors()
    if not flags:
        out["flags"] = "no flag (not a Domination match)"
        return
    wind = vnorm(weather_wind())
    rows = []
    for f in flags:
        d = f.get_banner_direction()
        rows.append({"cloth": bool(f.has_cloth_banner()), "downwind": round(vdot(vnorm(motion_vec(d)), wind), 3)})
    out["flags"] = {"rows": rows}
    # the first flag filmed 5 m away, from its side and from above at 40 degrees: the waves bend its top edge and its
    # shading. The rain is hidden while it is filmed (its streaks would be measured instead of the cloth)
    f = flags[0]
    b = f.get_banner_location()
    d = f.get_banner_direction()
    side = unreal.Vector(-d.y, d.x, 0.0)
    # from straight above: the cloth stands on edge and draws a thin line on the ground, the waves move it across
    middle = b + d * 85.0 + unreal.Vector(0, 0, 52.0)
    cam = middle + side * 2.0 + unreal.Vector(0, 0, 260.0)
    rain_visible(False)
    view_from(cam, middle)
    yield from frames(3)
    seq = yield from look_sequence("flag", "flag", 36, 0.025, 0.25,
                                   extra=lambda: {"pole": motion_vec(b), "along": motion_vec(f.get_banner_direction()), "length": 170.0})
    view_player()
    rain_visible(True)
    out["flags"]["frames"] = len(seq["frames"])


def motion_flagcloth(out):
    """Lot 24, cycle 41 (SF_MOTION=flagcloth): the cloth of each flag filmed at eye height, 5 m from its middle on each of
    its faces (the letter of the zone reads the right way round on both, the face away from the light is lit as a face)
    and 14 m away at 35 degrees, with the rain as it falls. The first flag is given to the enemy, the second to the
    team of the player, the third stays neutral"""
    flags = flag_actors()
    if not flags:
        out["flagcloth"] = "no flag (not a Domination match)"
        return
    team = int(pc().get_player_team_byte()) if hasattr(pc(), "get_player_team_byte") else 0
    owners = [1 - team, team, -1]
    rows = []
    for k, f in enumerate(flags[:3]):
        f.test_set_owner(owners[k])
        b = f.get_banner_location()
        d = f.get_banner_direction()
        across = unreal.Vector(-d.y, d.x, 0.0)
        middle = b + d * 85.0
        letter = str(f.get_letter())
        row = {"letter": letter, "owner": owners[k], "cloth": bool(f.has_cloth_banner()), "views": []}
        foot = f.get_actor_location().z
        tries = {"front": [(dd, a) for dd in (500.0, 400.0, 650.0) for a in (90.0, 75.0, 105.0, 60.0, 120.0)],
                 "back": [(dd, a) for dd in (500.0, 400.0, 650.0) for a in (-90.0, -75.0, -105.0, -60.0, -120.0)],
                 "far": [(dd, a) for dd in (1400.0, 1100.0, 900.0) for a in (35.0, 55.0, 145.0, 125.0, -35.0, -55.0, -145.0, -125.0, 20.0, 160.0)]}
        for view in ("front", "back", "far"):
            # a place on the ground at the level of the foot of the pole, the middle of the cloth in plain sight from the eye
            cam, used = None, None
            for dist, ang in tries[view]:
                rad = math.radians(ang)
                # the direction from the middle of the cloth: 90 degrees is the side of +across, -90 the other one
                dir2 = d * math.cos(rad) + across * math.sin(rad)
                cam_xy = middle + dir2 * dist
                gz = ground_z(cam_xy.x, cam_xy.y, top=foot + 250.0)
                if gz is None or gz < foot - 120.0 or gz > foot + 150.0:
                    continue
                eye = unreal.Vector(cam_xy.x, cam_xy.y, gz + 165.0)
                if trace(eye, middle) is None and trace(eye, middle + d * 70.0) is None:
                    cam, used = eye, [dist, ang]
                    break
            if cam is None:
                row["views"].append({"view": view, "frames": 0, "camera": None})
                continue
            view_from(cam, middle)
            yield from frames(4)
            seq = yield from look_sequence("flagcloth_%s_%s" % (letter, view), "flagcloth", 12, 0.08, 1.0,
                                           extra=lambda: {"pole": motion_vec(b), "along": motion_vec(f.get_banner_direction())})
            row["views"].append({"view": view, "frames": len(seq["frames"]), "camera": motion_vec(cam), "dist_angle": used})
        rows.append(row)
    view_player()
    out["flagcloth"] = rows
    check("24.41: the cloth of the flags filmed from both faces and from afar", bool(rows) and all(v["frames"] > 0 for r in rows for v in r["views"]),
          [{"letter": r["letter"], "owner": r["owner"], "cloth": r["cloth"]} for r in rows])


def motion_flagring(out):
    """Lot 24, cycle 43 (SF_MOTION=flagring): the line of the zone of a flag fills dash by dash with the color of the team
    taking it, the plate and the rest of the line keep the color of the owner (the blend of red and blue read as a third
    team, pink or purple). The first flag is given to the enemy and the team of the player takes it at 0, 30, 60 and 90
    percent, seen from 7 m away and 4 m up; then the capture goes from 0 to 1 in 31 steps, one frame each, and falls
    back. SF_FLAG_MIX=1 shows the old blend (no dash taken)"""
    flags = flag_actors()
    if not flags:
        out["flagring"] = "no flag (not a Domination match)"
        return
    mix = os.environ.get("SF_FLAG_MIX", "0") == "1"
    team = int(pc().get_player_team_byte()) if hasattr(pc(), "get_player_team_byte") else 0
    f = flags[0]
    f.test_set_owner(1 - team)
    foot = f.get_actor_location()
    aim = foot + unreal.Vector(0.0, 0.0, 20.0)
    cam = None
    for ang in range(0, 360, 30):
        rad = math.radians(ang)
        gz = ground_z(foot.x + math.cos(rad) * 700.0, foot.y + math.sin(rad) * 700.0, top=foot.z + 600.0)
        if gz is None or abs(gz - foot.z) > 150.0:
            continue
        eye = unreal.Vector(foot.x + math.cos(rad) * 700.0, foot.y + math.sin(rad) * 700.0, gz + 400.0)
        if trace(eye, aim) is None:
            cam = eye
            break
    row = {"letter": str(f.get_letter()), "mix": mix, "dashes": int(f.get_ring_dash_count()), "camera": motion_vec(cam) if cam else None, "steps": [], "run": []}
    if cam is None:
        f.test_set_capture(-1, 0.0)
        out["flagring"] = row
        check("24.43: the line of a flag fills with the color of the team taking it", False, "no place 7 m from the pole with the foot in sight")
        return
    rain_visible(False)
    view_from(cam, aim)
    yield from frames(4)
    for prog in (0.0, 0.3, 0.6, 0.9):
        f.test_set_capture(team, prog)
        yield from frames(3)
        seq = {"name": "flagring_%02d" % int(prog * 100), "kind": "flagring", "step": 0.0, "dilation": 1.0, "frames": []}
        yield from motion_capture(seq, seq["name"], lambda prog=prog: {"progress": prog, "taken": int(f.get_ring_taken_count())})
        motion_store(seq)
        row["steps"].append({"progress": prog, "taken": int(f.get_ring_taken_count()), "expected": 0 if mix else int(math.ceil(prog * row["dashes"] - 1e-6))})
    # the capture as it goes, one step a frame, then the line back to the owner
    seq = {"name": "flagring_run", "kind": "flagring", "step": 0.0, "dilation": 1.0, "frames": []}
    for i in range(31):
        prog = i / 30.0
        f.test_set_capture(team, prog)
        yield from motion_capture(seq, "flagring_run_%02d" % i, lambda prog=prog: {"progress": round(prog, 3), "taken": int(f.get_ring_taken_count())}, after=0)
        row["run"].append(int(f.get_ring_taken_count()))
    motion_store(seq)
    f.test_set_capture(-1, 0.0)
    yield from frames(2)
    row["released"] = int(f.get_ring_taken_count())
    view_player()
    rain_visible(True)
    out["flagring"] = row
    steady = all(b >= a for a, b in zip(row["run"], row["run"][1:]))
    check("24.43: the line of a flag fills with the color of the team taking it",
          row["dashes"] > 0 and all(s["taken"] == s["expected"] for s in row["steps"]) and steady and row["released"] == 0,
          {"dashes": row["dashes"], "steps": row["steps"], "run": row["run"], "released": row["released"]})


def motion_water(out):
    """The water of the harbor: its waves run downwind. Filmed from above the quay, looking down at it (the water lies
    west of the quay, 1.9 m under it, without collision)"""
    if not weather_actor() or "Dockside" not in world().get_name():
        out["water"] = "no harbor on this map"
        return
    x0 = BOUNDS[0]
    point = unreal.Vector(x0 - 900.0, -600.0, -190.0)
    # at night the water is black and its glints boil more than they slide: the waves are filmed from straight above
    # in the view of the normals of the surfaces (buffer visualization), where their pattern is the picture itself.
    # A second sequence in the lit view, for the sheets
    # the waves of the harbor are low (WaveStrength 0.22): for the measure only, the water gets a dynamic instance of
    # its own material with full waves (the same pattern, sliding the same way), given back after
    water_comp, water_mat = None, None
    for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.StaticMeshActor):
        c = a.static_mesh_component
        m = c.get_material(0) if c else None
        if m and m.get_name() == "M_Dock_Water":
            water_comp, water_mat = c, m
            break
    dyn = None
    if water_comp:
        dyn = water_comp.create_dynamic_material_instance(0, water_mat)
        dyn.set_scalar_parameter_value("WaveStrength", 1.0)
        note("motion water: %s on %s, wave strength %s" % (water_comp.get_material(0).get_name(), water_comp.get_owner().get_name(),
                                                          dyn.get_scalar_parameter_value("WaveStrength")))
    else:
        note("motion water: no surface with M_Dock_Water")
    rain_visible(False)
    cam = point + unreal.Vector(0.0, 0.0, 1000.0)
    view_from(cam, point + unreal.Vector(1.0, 0.0, 0.0))
    console("r.BufferVisualizationTarget WorldNormal")
    console("ShowFlag.VisualizeBuffer 1")
    yield from frames(10)
    seq = yield from look_sequence("water", "water", 12, 0.1, 1.0, extra=lambda: {"point": motion_vec(point), "wind": weather_wind(), "normals": True})
    # each layer of waves alone: the large one runs downwind at 55 cm/s, the small one at 32 cm/s, 24 degrees off it
    # (M_Dock_Water, setup_lot22_dock.py)
    if dyn:
        for layer, other, speed, turn in (("Layer1", "Layer2", 55.0, 0.0), ("Layer2", "Layer1", 32.0, 24.2)):
            dyn.set_scalar_parameter_value(layer, 1.0)
            dyn.set_scalar_parameter_value(other, 0.0)
            yield from frames(4)
            yield from look_sequence("water_%s" % layer.lower(), "water", 12, 0.1, 1.0,
                                     extra=lambda speed=speed, turn=turn: {"point": motion_vec(point), "wind": weather_wind(), "normals": True,
                                                                           "layer_speed": speed, "layer_turn": turn})
    console("ShowFlag.VisualizeBuffer 0")
    if water_comp:
        water_comp.set_material(0, water_mat)
    yield from frames(3)
    view_player()
    rain_visible(True)
    out["water"] = {"point": motion_vec(point), "frames": len(seq["frames"])}


def test_room():
    """Lot 24, cycle 36: the room of the player's capsule along the ways of the navigation, the check the automatic player
    makes before it takes a way (ShooterAutoPlayComponent.TestPathRoom). SF_ROOM_PAIRS: "x0,y0,x1,y1" pairs separated by
    "|" (the places where it stopped, crossed); SF_ROOM_RANDOM: that many ways between places of a grid of the reachable
    navigation, drawn with a fixed seed, to count the ways an ordinary match would see refused (default 80). Cycle 37: each
    way also with the points put in the middle of its narrow passages ("narrow", ShooterAutoPlayComponent.TestNarrowWay)"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    park_bots()
    out = {"map": world().get_name(), "pairs": [], "random": []}
    # Lot 24, cycle 41: the agent the navigation is built for
    out["nav_agent"] = []
    for nav in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.RecastNavMesh):
        row = {"name": nav.get_name()}
        for prop in ("agent_radius", "agent_height", "agent_max_slope", "agent_max_step_height", "runtime_generation"):
            try:
                row[prop] = str(nav.get_editor_property(prop))
            except Exception as error:
                row[prop] = "n/a " + str(error)[:120]
        out["nav_agent"].append(row)
    note("room: nav agent %s" % out["nav_agent"])

    def on_nav(x, y, z=100.0):
        return unreal.NavigationSystemV1.project_point_to_navigation(world(), unreal.Vector(x, y, z), None, None, unreal.Vector(150.0, 150.0, 2000.0))

    def test(a, b):
        p.set_actor_location(unreal.Vector(a.x, a.y, a.z + 100.0), False, True)
        result = unreal.ShooterAutoPlayComponent.test_path_room(p, b)
        # a function giving back a bool and out values gives the values (a tuple when there are several), or None when
        # the bool is false
        values = result if isinstance(result, tuple) else (result,)
        at = next((v for v in values if isinstance(v, unreal.Vector)), None)
        what = next((v for v in values if isinstance(v, str)), "")
        found = at is not None or any(v is True for v in values)
        at = at or unreal.Vector(0, 0, 0)
        return bool(found), [round(at.x), round(at.y), round(at.z)], what

    for pair in [v for v in os.environ.get("SF_ROOM_PAIRS", "").split("|") if v.strip()]:
        # "x0,y0,x1,y1" or "x0,y0,x1,y1,z0,z1" (heights to project from, a floor of a building)
        values = [float(v) for v in pair.split(",")]
        x0, y0, x1, y1 = values[:4]
        z0, z1 = (values[4], values[5]) if len(values) >= 6 else (100.0, 100.0)
        a, b = on_nav(x0, y0, z0), on_nav(x1, y1, z1)
        if not a or not b:
            out["pairs"].append({"pair": pair, "error": "off the navigation"})
            continue
        found, at, what = test(a, b)
        yield from wait(0.1)
        # the way itself, as the automatic player gets it (partial: it ends short of the point)
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world(), a, b, p)
        points = [[round(v.x), round(v.y), round(v.z)] for v in (path.get_editor_property("path_points") if path else [])]
        partial = bool(path.is_partial()) if path else None
        # Lot 24, cycle 37: the same way with the points put in the middle of its narrow passages
        narrow = []
        if hasattr(unreal.ShooterAutoPlayComponent, "test_narrow_way"):
            p.set_actor_location(unreal.Vector(a.x, a.y, a.z + 100.0), False, True)
            result = unreal.ShooterAutoPlayComponent.test_narrow_way(p, b)
            values = result if isinstance(result, tuple) else (result,)
            fixed = next((v for v in values if isinstance(v, (list, unreal.Array))), [])
            narrow = [[round(v.x), round(v.y), round(v.z)] for v in fixed]
        # Lot 24, cycle 41: each leg of the way swept by the whole capsule of the player (34 cm, 192 cm high, 4 cm over the
        # points of the navigation): what stops it and how high over the leg, an overhang above the height of the agent of
        # the navigation (the back of the truck of the lane A of Dockside, rev50_4)
        legs = []
        for i in range(len(points) - 1):
            pa, pb = points[i], points[i + 1]
            hit = unreal.SystemLibrary.capsule_trace_single_for_objects(
                world(), unreal.Vector(pa[0], pa[1], pa[2] + 100.0), unreal.Vector(pb[0], pb[1], pb[2] + 100.0), 34.0, 96.0,
                [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2], False, [p], unreal.DrawDebugTrace.NONE, True)
            t = hit.to_tuple() if hit else None
            if t and t[0]:
                actor = t[9]
                legs.append({"leg": i, "start_in": bool(t[1]), "at": [round(t[4].x), round(t[4].y)], "impact_h": round(t[5].z - min(pa[2], pb[2]), 1),
                             "by": actor.get_actor_label() if actor and hasattr(actor, "get_actor_label") else (actor.get_name() if actor else None)})
        out["pairs"].append({"pair": pair, "from": [round(a.x), round(a.y), round(a.z)], "to": [round(b.x), round(b.y), round(b.z)],
                             "squeeze": found, "at": at, "what": what, "partial": partial, "path": points, "narrow": narrow, "legs_blocked": legs})
    yield from nav_positions(400.0)
    positions = state.get("positions", [])
    rng = random.Random(36)
    refused = 0
    narrowed = 0
    for k in range(int(os.environ.get("SF_ROOM_RANDOM", "80")) if len(positions) > 1 else 0):
        a, b = rng.sample(positions, 2)
        found, at, what = test(a, b)
        refused += 1 if found else 0
        added = 0
        if hasattr(unreal.ShooterAutoPlayComponent, "test_narrow_way"):
            result = unreal.ShooterAutoPlayComponent.test_narrow_way(p, b)
            added = next((v for v in (result if isinstance(result, tuple) else (result,)) if isinstance(v, int) and not isinstance(v, bool)), 0)
            narrowed += 1 if added else 0
        out["random"].append({"from": [round(a.x), round(a.y), round(a.z)], "to": [round(b.x), round(b.y), round(b.z)], "squeeze": found, "at": at, "what": what, "narrow": added})
        if k % 10 == 0:
            yield
    out["random_refused"] = refused
    out["random_narrowed"] = narrowed
    out["random_count"] = len(out["random"])
    measure("room", out)
    save()


def test_motion():
    """Lot 23: everything that moves, measured in motion (see the head of this section)"""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(3.0)
    p = pawn()
    p.test_set_invulnerable(True)
    park_bots()
    out = {"map": world().get_name()}
    state["hooks"] = []
    # Lot 24: SF_MOTION_CLASS=Class,option: the player holds that weapon (the shotgun, the machine gun)
    if os.environ.get("SF_MOTION_CLASS"):
        class_id, option = os.environ["SF_MOTION_CLASS"].split(",")
        p = yield from respawn_as(class_id, int(option))
        park_bots()
        out["weapon"] = weapon_name(p.get_current_weapon())
    # no lightning while the motions are filmed: a flash changes the whole picture between two frames
    if weather_actor():
        weather_actor().set_lightning_paused(True)
    yield from motion_rain(out)
    set_dilation(1.0)
    # the other effects, from the first view of the builder with room around it
    data = builder_checks()
    views = (data or {}).get("raw", {}).get("views", [])
    spot = ({v["name"]: v for v in views}.get(os.environ.get("SF_MOTION_VIEW", "")) or (views[0] if views else None))
    if spot:
        p.set_actor_location(unreal.Vector(spot["p"][0], spot["p"][1], spot["p"][2] + 100.0), False, True)
        yield from wait(0.5)
        for name, step in (("impacts", motion_impacts), ("muzzle", motion_muzzle), ("casings", motion_casings), ("tracers", motion_tracers), ("magazine", motion_magazine),
                           ("pump", motion_pump), ("shells", motion_shells), ("loadpose", motion_loadpose),
                           ("adsreload", motion_adsreload), ("airpose", motion_airpose), ("adsfire", motion_adsfire), ("walkline", motion_walkline),
                           ("casingeye", motion_casingeye)):
            # Lot 24: the reloads while aiming and the poses in the air change the weapon of the player, only when asked
            # (SF_MOTION=adsreload, SF_MOTION=airpose, SF_MOTION=adsfire)
            if motion_wanted(name) and (name not in ("adsreload", "airpose", "adsfire", "walkline", "casingeye") or name in MOTION_STEPS):
                park_bots()
                p.set_actor_location(unreal.Vector(spot["p"][0], spot["p"][1], spot["p"][2] + 100.0), False, True)
                yield from wait(0.3)
                yield from step(out, spot)
                set_dilation(1.0)
                measure("motion_summary", out)
    if motion_wanted("flags"):
        yield from motion_flags(out)
    # Lot 24, cycle 41: only when asked (SF_MOTION=flagcloth), a Domination match
    if "flagcloth" in MOTION_STEPS:
        yield from motion_flagcloth(out)
    # Lot 24, cycle 43: only when asked (SF_MOTION=flagring), a Domination match
    if "flagring" in MOTION_STEPS:
        yield from motion_flagring(out)
    if motion_wanted("water"):
        yield from motion_water(out)
    if spot and motion_wanted("vegetation"):
        yield from motion_vegetation(out, spot)
    # Lot 24: only when asked (SF_MOTION=nets), R4
    if "nets" in MOTION_STEPS:
        yield from motion_nets(out)
        view_player()
    set_dilation(1.0)
    if spot and motion_wanted("streaks"):
        yield from motion_streaks(out, spot)
    set_dilation(1.0)
    if weather_actor():
        weather_actor().set_lightning_paused(False)
    measure("motion_summary", out)
    note("motion: %s" % json.dumps(out)[:600])



# =====================================================================================================================
# Lot 25: the content of doubtful origin out of the game
# =====================================================================================================================

# names of the waves that must no longer play: exported from Lyra, the old announcer voice, the Lot 14 music, the three
# shots of Lot 17 (AK47, AKS, the SR96 stereo and mono files)
DOUBTFUL_WAVES = ("Lyra", "SW_SF_VO_", "MusiqueMenu", "SW_SF_SR96_Fire_", "SW_SF_AK47", "SW_SF_AKS")
# families of the waves made by Tools/Audio/synth_lot25_sounds.py
LOT25_WAVES = ("SW_SF_Rifle", "SW_SF_Pistol", "SW_SF_Step", "SW_SF_Land", "SW_SF_Plaster", "SW_SF_Debris", "SW_SF_Hit", "SW_SF_Metal",
               "SW_SF_Wood", "SW_SF_Body", "SW_SF_Clip", "SW_SF_Bolt", "SW_SF_Swap", "SW_SF_SR96_Shot", "SW_SF_Radio_", "SW_SF_RoomTone")


def soft_key(value):
    """BP_ShooterWeapon_LMG from a class, a soft class path or its text"""
    name = value.get_name() if hasattr(value, "get_name") else str(value).split(".")[-1]
    return name[:-2] if name.endswith("_C") else name


def test_publishmenu():
    """Lot 25, the main menu of the distributed game: the menu music is the synthesized loop, the CRÉDITS entry opens the
    credits screen with the lines of Content/Credits/CREDITS.txt (captured at its top and at its end), RETOUR shows the
    home again; the roster has six weapons and no AK47 or AKS, the skins no SWAT operator, the default skin is Recon, the
    PA-12 and the MLR-46 unlock at levels 3 and 5. Runs on the main menu level."""
    if world().get_name() != "MainMenu":
        yield from find_world(("MainMenu",))
    yield from wait(4.0)
    menu = None
    for obj in unreal.ObjectIterator(unreal.ShooterMainMenuUI):
        if "Default__" not in obj.get_name() and obj.get_world() == world():
            menu = obj
    if not menu:
        check("25.1: main menu found", False, "no ShooterMainMenuUI")
        return
    audio = None
    for obj in unreal.ObjectIterator(unreal.StrikeForceAudioSubsystem):
        if "Default__" not in obj.get_name():
            audio = obj
    music = {"playing": bool(audio and audio.is_menu_music_playing()), "sound": str(audio.get_menu_music_sound_path()) if audio else ""}
    measure("publish_music", music)
    check("25.1: the menu music is the synthesized loop SW_SF_Music_Menu", music["playing"] and "SW_SF_Music_Menu" in music["sound"], music)
    yield from shot("publish_menu")

    button = menu.find_named_widget("CreditsButton")
    menu.show_credits(True)
    yield from wait(1.2)
    credits = menu.get_credits()
    out = {"button": bool(button), "shown": bool(menu.is_credits_shown()), "lines": credits.get_line_count() if credits else 0,
           "file": str(unreal.ShooterCreditsUI.get_credits_file_path())}
    check("25.2: the CRÉDITS entry opens the credits screen with the lines of the credits file", out["button"] and out["shown"] and out["lines"] >= 30, out)
    yield from shot("publish_credits_top")
    listing = credits.find_named_widget("CreditsList") if credits else None
    if listing:
        listing.scroll_to_end()
        yield from wait(0.6)
        out["scroll_end"] = round(listing.get_scroll_offset(), 1)
        yield from shot("publish_credits_end")
    menu.show_credits(False)
    yield from wait(0.8)
    out["closed"] = not menu.is_credits_shown()
    measure("publish_credits", out)
    check("25.2: RETOUR closes the credits screen", out["closed"] and out.get("scroll_end", 0) > 100.0, out)

    balance = unreal.load_object(None, "/Game/Variant_Shooter/Data/DA_SF_Balance.DA_SF_Balance")
    operators = unreal.load_object(None, "/Game/Variant_Shooter/Data/DA_SF_Operators.DA_SF_Operators")
    roster = {"weapons": [soft_key(w.get_editor_property("weapon")) for w in balance.get_editor_property("weapons")],
              "classes": {str(c.get_editor_property("id")): [soft_key(o) for o in c.get_editor_property("primary_options")] for c in balance.get_editor_property("classes")},
              "skins": [str(k.get_editor_property("id")) for k in operators.get_editor_property("skins")],
              "default_skin": str(operators.get_editor_property("default_skin")),
              "unlocks": {n: unreal.ShooterProgression.get_unlock_level(n) for n in ("Grip", "Shotgun", "Suppressor", "LMG", "Sight")}}
    measure("publish_roster", roster)
    text = json.dumps(roster)
    check("25.5: six weapons, no AK47 or AKS in the balance or in the choices of the classes", len(roster["weapons"]) == 6 and "AK47" not in text and "AKS" not in text, roster)
    check("25.5: no SWAT skin, the default skin is Recon", "SWAT" not in roster["skins"] and roster["default_skin"] == "Recon", roster)
    check("25.5: the PA-12 and the MLR-46 unlock at levels 3 and 5", roster["unlocks"]["Shotgun"] == 3 and roster["unlocks"]["LMG"] == 5, roster["unlocks"])


def test_publishmatch():
    """Lot 25, a match of the distributed game: every sound started during SF_PUBLISH_SECONDS (40 by default) is logged
    with its waves; none is a wave of doubtful origin, the synthesized ones play. The announcer plays its radio signals
    (no line without its sound) and the words of the line show in the RADIO panel of the HUD (a line said on purpose,
    and the lines of the match). Runs on a match level."""
    if world().get_name() not in LEVELS:
        yield from find_world(LEVELS)
    yield from wait(1.0)
    lib = unreal.StrikeForceAudioTestLibrary
    lib.start_sound_log(world())
    voice = announcer()
    hud = pc().get_match_hud()
    rows, words = [], []
    seconds = float(os.environ.get("SF_PUBLISH_SECONDS", "40"))
    said = False
    t0 = time.time()
    while time.time() - t0 < seconds:
        rows += [str(r).split("|") for r in lib.read_sound_log(world())]
        text = str(hud.get_radio_line_text()) if hud else ""
        if text and (not words or words[-1] != text):
            words.append(text)
            if len(words) == 1:
                yield from shot("publish_radio")
        if not said and time.time() - t0 > seconds * 0.5:
            unreal.StrikeForceAnnouncer.say(world(), unreal.StrikeForceAnnouncerLine.LEAD_TAKEN, True)
            said = True
        yield
    waves = sorted({w for r in rows if len(r) > 2 for w in r[2].split(",") if w})
    sounds = sorted({r[1] for r in rows if len(r) > 1})
    bad = [w for w in waves if any(d in w for d in DOUBTFUL_WAVES)]
    new = [w for w in waves if any(w.startswith(f) for f in LOT25_WAVES)]
    out = {"sounds_started": len(rows), "waves": len(waves), "doubtful": bad, "synthesized": new[:40], "cues": sounds[:60]}
    measure("publish_sounds", out)
    check("25.3: no wave of doubtful origin plays in a match", len(rows) > 50 and not bad, {k: out[k] for k in ("sounds_started", "waves", "doubtful")})
    check("25.3: the synthesized waves play (shots, steps, impacts, handling)", len(new) >= 6, {"synthesized": new[:20]})
    voice_out = {"spoken": voice.get_spoken_count() if voice else -1, "missing": voice.get_missing_count() if voice else -1, "words": words[:8],
                 "lead_taken_text": str(unreal.StrikeForceAnnouncer.get_line_text(unreal.StrikeForceAnnouncerLine.LEAD_TAKEN))}
    measure("publish_radio", voice_out)
    check("25.4: the announcer plays radio signals, none missing, and its words show in the RADIO panel",
          voice is not None and voice_out["spoken"] >= 1 and voice_out["missing"] == 0 and voice_out["lead_taken_text"] in words, voice_out)


PARTS = [("motion", test_motion), ("room", test_room), ("body", test_body), ("covers", test_covers), ("readability", test_readability), ("gunfeel", test_gunfeel), ("gunfx", test_gunfx), ("states", test_states), ("hud", test_hud), ("weaponview", test_weaponview), ("weaponsheet", test_weaponsheet),("wvtune", test_wvtune), ("wvexp", test_wvexp), ("wvlook", test_wvlook), ("wvfix", test_wvfix), ("lookshots", test_lookshots), ("gameloop", test_gameloop), ("domination", test_domination), ("autoplay", test_autoplay), ("autoseries", test_autoseries), ("inputkeys", test_inputkeys), ("savecheck", test_savecheck), ("audiomix", test_audiomix), ("setupshot", test_setupshot), ("armory", test_armory), ("replay", test_replay), ("streaks", test_streaks), ("anim", test_anim), ("menustage", test_menustage), ("intro", test_intro), ("tpweapons", test_tpweapons), ("endscreen", test_endscreen), ("dynmix", test_dynmix), ("glass", test_glass), ("spots", test_spots), ("armeddrone", test_armeddrone), ("faces", test_faces), ("strikeflee", test_strikeflee), ("flash", test_flash), ("lefthand", test_lefthand), ("wearcheck", test_wearcheck), ("closeups", test_closeups),("tracecheck", test_tracecheck), ("analyze", test_analyze), ("tour", test_tour), ("map", test_map), ("los", test_los), ("spawn", test_spawn), ("aimatch", test_aimatch), ("perf", test_perf), ("botweapons", test_botweapons), ("shotgunhit", test_shotgunhit), ("spikes", test_spikes),
         ("publishmenu", test_publishmenu), ("publishmatch", test_publishmatch)]


def runner():
    try:
        found = yield from find_world(("MainMenu",) + LEVELS)
        if not found:
            log["errors"].append("no level found")
            save()
            unreal.SystemLibrary.execute_console_command(None, "quit")
            return
        # the parts run in the order of SF_PROBE_PARTS when it is given
        for name, part in ([(n, dict(PARTS)[n]) for n in ONLY if n in dict(PARTS)] if ONLY else PARTS):
            note("part " + name)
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
