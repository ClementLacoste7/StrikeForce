# Strike Force - Lot 24, cycle 40: invisible ramps over the bank east of flag B of Quarry Outpost R4, fixed in place in
# the map. Full editor (Tools/Automation/run_editor.ps1). The same ramps are in the builder (bank_ramps in
# build_quarry_outpost_r4.py), for the next full build; both use bank_ramps.py.
#
# East of flag B the ground falls 60 cm in 80 cm (x -2765 to -2685), 41 to 47 degrees over 30 to 40 cm, steeper than the
# characters walk (44.77). It runs across the corridor of the flag, between the tank wagon and the container, and on
# south of the container. The navigation crossed it where its cells passed under 45 degrees, the automatic player walked
# into it and jumped (30 times at its foot in the journals of the Lot 24, the most frequent place of its unblocks).
# A hidden box per metre of the bank, blocking the pawns only, lies on it at 30 to 36 degrees (bank_ramps.py). The paths
# from the flag to the ground around it are measured before and after; the map is not saved if one is lost.
#
# Environment:
#   SF_BANK_MAP     map (default /Game/Maps/L_QuarryOutpost_R4)
#   SF_BANK_DRY     1 to plan and measure only (no ramp, no save)
#   SF_BANK_REPORT  text report (default Saved/Lot24/fix_r4_bank.txt)
#   SF_BANK_BOX     another bank, "x0,x1,y0,y1,seg" (cm), the ground falling toward +x (Lot 24, cycle 47)
#   SF_BANK_LABEL   label prefix of its ramps (default R4_FlagB_BankRamp; earlier ramps with that prefix are replaced)
#   SF_BANK_FROM    "x,y" the place the paths are measured from (default flag B)
#   SF_BANK_TARGETS "x,y|x,y" the places the paths go to (default the ground around flag B)
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bank_ramps  # noqa: E402

MAP = os.environ.get("SF_BANK_MAP", "/Game/Maps/L_QuarryOutpost_R4")
DRY = os.environ.get("SF_BANK_DRY", "0") == "1"
REPORT = os.environ.get("SF_BANK_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot24", "fix_r4_bank.txt"))
LABEL = os.environ.get("SF_BANK_LABEL", "R4_FlagB_BankRamp")
# the bank: x -2850..-2560 across it, from south of the container to the tank wagon, one ramp per metre
BANK = (-2850.0, -2560.0, -1450.0, 750.0, 100.0)
if os.environ.get("SF_BANK_BOX"):
    BANK = tuple(float(v) for v in os.environ["SF_BANK_BOX"].split(","))
FLAG_B = (-2900.0, 0.0)
if os.environ.get("SF_BANK_FROM"):
    FLAG_B = tuple(float(v) for v in os.environ["SF_BANK_FROM"].split(","))
# the ground around the flag, the top and the foot of the bank, and the routes of the builder that pass near it
TARGETS = [(-2450.0, 247.0), (-2450.0, -300.0), (-2450.0, 600.0), (-2600.0, 900.0), (-2600.0, -700.0), (-2300.0, 0.0),
           (-2700.0, 1300.0), (-2700.0, -1200.0), (-2000.0, 250.0), (-3400.0, 250.0)]
if os.environ.get("SF_BANK_TARGETS"):
    TARGETS = [tuple(float(v) for v in item.split(",")) for item in os.environ["SF_BANK_TARGETS"].split("|") if item.strip()]
runner = {"tick": 0, "phase": "load", "wait": 0, "handle": None, "busy": False, "before": None}
lines = []


def log(text):
    lines.append(text)
    unreal.log("[FixBank] " + text)


def ground(world, x, y):
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 3000.0), unreal.Vector(x, y, -2000.0),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    return t[4].z if t and t[0] else 0.0


def measure(world, title):
    nav = unreal.NavigationSystemV1
    out = {}
    a = unreal.Vector(FLAG_B[0], FLAG_B[1], ground(world, *FLAG_B) + 90.0)
    for x, y in TARGETS:
        b = unreal.Vector(x, y, ground(world, x, y) + 90.0)
        for name, p, q in (("flag to %.0f %.0f" % (x, y), a, b), ("%.0f %.0f to flag" % (x, y), b, a)):
            path = nav.find_path_to_location_synchronously(world, p, q)
            if path is None or not path.is_valid():
                out[name] = (False, 0.0, [])
                continue
            pts = path.get_editor_property("path_points")
            last = pts[-1]
            good = (not path.is_partial()) and math.hypot(last.x - q.x, last.y - q.y) < 150 and abs(last.z - q.z) < 130
            out[name] = (good, path.get_path_length() / 100.0, [(round(v.x), round(v.y), round(v.z)) for v in pts])
    log("== %s" % title)
    for name, (good, length, pts) in out.items():
        log("  %-28s %s %6.1f m  %s" % (name, "ok" if good else "PARTIAL", length, " ".join("%d,%d,%d" % v for v in pts)))
    return out


def add_ramps(world):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        if actor.get_actor_label().startswith(LABEL):
            eas.destroy_actor(actor)
            log("removed the earlier %s" % actor.get_actor_label())
    report = []
    ramps = bank_ramps.plan_bank(world, *BANK, report=report)
    for line in report:
        log(line)
    if DRY:
        return 0
    for i, ramp in enumerate(ramps):
        bank_ramps.spawn(eas, ramp, "%s_%02d" % (LABEL, i), "QuarryOutpostR4/R4_50_Gameplay", ("SF_QuarryOutpostR4", "SF_BankRamp"))
    log("%d ramps" % len(ramps))
    return len(ramps)


def on_tick(delta_time):
    # saving a map ticks the editor: the guard keeps the save from running again from inside itself (fix_post_signs.py)
    if runner["busy"]:
        return
    runner["busy"] = True
    try:
        step()
    finally:
        runner["busy"] = False


def step():
    runner["tick"] += 1
    try:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if runner["phase"] == "load":
            if runner["tick"] >= 60:
                unreal.EditorLoadingAndSavingUtils.load_map(MAP)
                runner["phase"] = "settle"
                runner["wait"] = 0
        elif runner["phase"] == "settle":
            runner["wait"] += 1
            if runner["wait"] >= 300:
                runner["before"] = measure(world, "before")
                if add_ramps(world) == 0:
                    runner["phase"] = "done"
                else:
                    unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
                    runner["phase"] = "nav"
                    runner["wait"] = 0
        elif runner["phase"] == "nav":
            runner["wait"] += 1
            if (runner["wait"] >= 120 and not unreal.NavigationSystemV1.is_navigation_being_built(world)) or runner["wait"] > 6000:
                after = measure(world, "after, %d ticks of navigation" % runner["wait"])
                broken = [n for n, v in after.items() if not v[0] and runner["before"][n][0]]
                log("longer by more than 5 m: %s" % ", ".join("%s %.1f>%.1f" % (n, runner["before"][n][1], v[1]) for n, v in after.items()
                                                             if v[0] and runner["before"][n][0] and v[1] > runner["before"][n][1] + 5.0))
                if broken:
                    log("NOT SAVED, paths lost: %s" % ", ".join(broken))
                else:
                    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)
                    log("%s saved %s" % (MAP, saved))
                runner["phase"] = "done"
    except Exception as error:
        log("EXCEPTION %s" % error)
        runner["phase"] = "done"
    if runner["phase"] == "done":
        unreal.unregister_slate_post_tick_callback(runner["handle"])
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
            unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
