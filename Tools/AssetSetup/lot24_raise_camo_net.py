# Strike Force - Lot 24, improvement loop, cycle 7: the edges of the camouflage net of R4 above the eyes.
# The net of SM_R4_CamoNet hangs between its five poles and its edges droop to about one meter: a player who walks
# under it passes through the cloth at eye height, and the net fills the whole picture (review matches of the cycle 6,
# R4 at the flag A and at the rim). The net is lifted where it is under 2.55 m: from 2.40 m at its lowest to 2.55 m,
# in the same order (the droop stays readable, 15 cm at the edges, 3.3 m at the poles); the poles and the guy wires do
# not move. 2.40 m and not 1.90: the nets of the flag A and of the rim stand on slopes, and a player coming from the high
# side had the edge of a net lifted to 1.90 m at the height of the eyes; at 2.25 m a player standing on the high side of
# the net of the flag A still had it 14 cm over the eyes (motion probe, step nets, 15 cm asked).
# The mesh is edited in place with GeometryScript (no reimport: its material slots stay), its normals recomputed.
# It must be the mesh of the kit (git checkout of the asset): a mesh already lifted is not lifted again.
# The grid of the net as written goes to Saved/Lot24/build/camonet_grid.json, for the motion probe (step nets).
# Run in the commandlet: Tools/Automation/run_commandlet.ps1 -Script <this file>. SF_NET_APPLY=0 only prints.
import json
import os

import unreal

PATH = "/Game/Environment/R4Kit/Meshes/SM_R4_CamoNet"
STEP = 500.0 / 14.0          # the grid of the net (5 m, 14 cells), cm
FLOOR = float(os.environ.get("SF_NET_FLOOR", "240"))   # the lowest point of the net after, cm
KNEE = float(os.environ.get("SF_NET_KNEE", "255"))     # the height under which it is lifted, cm
GRID = os.path.join(unreal.Paths.project_saved_dir(), "Lot24", "build", "camonet_grid.json")


def on_grid(value):
    k = (value + 250.0) / STEP
    return abs(k - round(k)) * STEP < 0.6 and -0.5 <= round(k) <= 14.5


mesh = unreal.load_asset(PATH)
dyn = unreal.DynamicMesh()
dyn, outcome = unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(mesh, dyn, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
print("NET read:", outcome, "vertices", unreal.GeometryScript_MeshQueries.get_vertex_count(dyn))
result = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dyn, False)
vlist = [r for r in (result if isinstance(result, tuple) else (result,)) if isinstance(r, unreal.GeometryScriptVectorList)][0]
points = list(unreal.GeometryScript_List.convert_vector_list_to_array(vlist))
xs = [p.x for p in points]
ys = [p.y for p in points]
zs = [p.z for p in points]
print("NET bounds x %.1f %.1f y %.1f %.1f z %.1f %.1f" % (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
net = [i for i, p in enumerate(points) if on_grid(p.x) and on_grid(p.y)]
low = [points[i].z for i in net]
print("NET grid vertices %d of %d, z %.1f to %.1f, under %.0f cm: %d" % (len(net), len(points), min(low), max(low), KNEE, sum(1 for z in low if z < KNEE)))

if min(low) >= 150.0:
    print("NET already lifted (lowest grid point %.1f cm): not lifted again" % min(low))
elif os.environ.get("SF_NET_APPLY", "1") == "1" and 200 <= len(net) <= 260:
    moved = 0
    for i in net:
        p = points[i]
        if p.z < KNEE:
            z = FLOOR + (KNEE - FLOOR) * max(0.0, p.z) / KNEE
            points[i] = unreal.Vector(p.x, p.y, z)
            moved += 1
    edits = getattr(unreal, "GeometryScript_MeshEdits", None) or getattr(unreal, "GeometryScript_MeshBasicEditFunctions")
    print("NET edit library:", edits.__name__, [n for n in dir(edits) if "position" in n])
    edits.set_all_mesh_vertex_positions(dyn, unreal.GeometryScript_List.convert_array_to_vector_list(points))
    unreal.GeometryScript_Normals.recompute_normals(dyn, unreal.GeometryScriptCalculateNormalsOptions())
    options = unreal.GeometryScriptCopyMeshToAssetOptions()
    options.replace_materials = False
    out = unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dyn, mesh, options, unreal.GeometryScriptMeshWriteLOD())
    print("NET written:", out, "moved", moved)
    after = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dyn, False)
    slots = [str(m.material_interface.get_name()) if m.material_interface else "None" for m in mesh.static_materials]
    print("NET slots after:", slots)
    print("NET saved:", unreal.EditorAssetLibrary.save_loaded_asset(mesh, False))
else:
    print("NET not written (dry run or unexpected grid count)")

grid = [[int(round((points[i].x + 250.0) / STEP)), int(round((points[i].y + 250.0) / STEP)), round(points[i].x, 2), round(points[i].y, 2), round(points[i].z, 2)] for i in net]
os.makedirs(os.path.dirname(GRID), exist_ok=True)
json.dump({"mesh": PATH, "step": STEP, "floor": FLOOR, "knee": KNEE, "points": grid}, open(GRID, "w"))
print("NET grid written:", GRID, len(grid), "lowest %.1f" % min(g[4] for g in grid))
