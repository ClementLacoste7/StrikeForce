# Strike Force - Lot 20: fine text map of the navigation of a map, for the diagnosis of a place where the bots stop.
# Full editor (Tools/Automation/run_editor.ps1). Environment:
#   SF_NAV_MAP   map to load (default /Game/Maps/L_QuarryOutpost_R4)
#   SF_NAV_BOX   "x0,x1,y0,y1" in cm
#   SF_NAV_STEP  size of a cell in cm (default 25)
#   SF_NAV_OUT   text file written (default Saved/Lot20/nav_map.txt)
# One character per cell, north (+Y) at the top: "#" on the navigation, "X" off it under something at least 60 cm high (a
# rock, a wall), "s" off it on a slope too steep to walk (more than 44 degrees), "." off it on open ground.
import json
import math
import os
import re

import unreal

MAP = os.environ.get("SF_NAV_MAP", "/Game/Maps/L_QuarryOutpost_R4")
BOX = [float(v) for v in os.environ.get("SF_NAV_BOX", "-5450,-5100,-1250,-850").split(",")]
STEP = float(os.environ.get("SF_NAV_STEP", "25"))
OUT = os.environ.get("SF_NAV_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot20", "nav_map.txt"))
runner = {"tick": 0, "handle": None}

# height of the quarry ground, as the map builders read it (the collisions of a map just loaded are not ready for traces)
BUILDERS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "MapBuilders")
HEIGHTS = json.load(open(os.path.join(BUILDERS, "data", "quarry_base_height.json")))
BASE_Z = float(re.search(r"^BASE_Z\s*=\s*([-0-9.]+)", open(os.path.join(BUILDERS, "build_quarry_outpost.py"), encoding="utf-8").read(), re.M).group(1))


def terrain(x, y):
    fx = (x - HEIGHTS["x0"]) / HEIGHTS["step"]
    fy = (y - HEIGHTS["y0"]) / HEIGHTS["step"]
    i = max(0, min(HEIGHTS["nx"] - 2, int(math.floor(fx))))
    j = max(0, min(HEIGHTS["ny"] - 2, int(math.floor(fy))))
    tx, ty = min(max(fx - i, 0.0), 1.0), min(max(fy - j, 0.0), 1.0)
    z, n = HEIGHTS["z"], HEIGHTS["nx"]
    a = z[j * n + i] * (1 - tx) + z[j * n + i + 1] * tx
    b = z[(j + 1) * n + i] * (1 - tx) + z[(j + 1) * n + i + 1] * tx
    return a * (1 - ty) + b * ty + BASE_Z


def main():
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    nav = unreal.NavigationSystemV1.get_navigation_system(world)
    rows = ["map %s box %s step %.0f cm (x grows to the right, y to the top)" % (MAP, BOX, STEP)]
    y = BOX[3]
    while y >= BOX[2]:
        row = ""
        x = BOX[0]
        while x <= BOX[1]:
            gz = terrain(x, y)
            on_nav = nav.project_point_to_navigation(world, unreal.Vector(x, y, gz + 20.0), None, None, unreal.Vector(STEP * 0.4, STEP * 0.4, 120.0))
            if on_nav:
                row += "#"
            else:
                # what stands there above the ground of the quarry: X for something at least 60 cm high (a rock, a wall)
                hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, gz + 400.0), unreal.Vector(x, y, gz - 50.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
                                                             unreal.DrawDebugTrace.NONE, True)
                t = hit.to_tuple() if hit else None
                row += "X" if t and t[5].z > gz + 60.0 else ("s" if t and t[7].z < math.cos(math.radians(44.0)) else ".")
            x += STEP
        rows.append("y %6.0f %s" % (y, row))
        y -= STEP
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(rows))
    unreal.log("[NavMap] written %s" % OUT)


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] == 60:
        unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    if runner["tick"] != 260:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    try:
        main()
    except Exception as error:
        unreal.log_error("[NavMap] %s" % error)
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
