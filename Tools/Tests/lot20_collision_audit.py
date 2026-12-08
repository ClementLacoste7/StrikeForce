"""
Lot 20: how far the complex collision of the Nanite scans is from what the player sees.

The scans set to "complex as simple" (rock formation, concrete stairs) collide with their Nanite fallback mesh (the
render data), a simplified version of the source mesh that Nanite draws. This script copies both meshes (GeometryScript),
and measures the distance from points of each one to the other one: source -> fallback (a visible bump the collision
does not follow: bullets and feet go through it) and fallback -> source (a collision surface out of the visible mesh:
the player bumps into nothing). Read only: nothing is saved.

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script=<abs path>/Tools/Tests/lot20_collision_audit.py
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,GeometryScripting -unattended -nullrhi
Environment: SF_AUDIT_OUT (json file, default Saved/Lot20/collision_audit.json), SF_AUDIT_MESHES (comma separated paths).
"""
import json
import os
import random

import unreal

OUT = os.environ.get("SF_AUDIT_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot20", "collision_audit.json"))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
MESHES = [m for m in os.environ.get("SF_AUDIT_MESHES", "").split(",") if m] or [
    "/Game/Environment/MegaScan/Meshes/Nature/SM_MS_RockFormation",
    "/Game/Environment/MegaScan/Meshes/Structures/SM_MS_ConcreteStairs",
]
SAMPLES = 3000
random.seed(20)


def copy(sm, lod_type):
    dm = unreal.DynamicMesh()
    opts = unreal.GeometryScriptCopyMeshFromAssetOptions()
    req = unreal.GeometryScriptMeshReadLOD()
    req.set_editor_property("lod_type", lod_type)
    req.set_editor_property("lod_index", 0)
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(sm, dm, opts, req)
    return dm


def vertices(dm):
    out = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    vlist = None
    for item in (out if isinstance(out, tuple) else (out,)):
        if isinstance(item, unreal.GeometryScriptVectorList):
            vlist = item
    return list(unreal.GeometryScript_List.convert_vector_list_to_array(vlist))


def distances(points, target):
    """Distance of each point to the surface of target (cm)"""
    bvh = None
    out = unreal.GeometryScript_MeshSpatial.build_bvh_for_mesh(target)
    for item in (out if isinstance(out, tuple) else (out,)):
        if isinstance(item, unreal.GeometryScriptDynamicMeshBVH):
            bvh = item
    opts = unreal.GeometryScriptSpatialQueryOptions()
    res = []
    for p in points:
        out = unreal.GeometryScript_MeshSpatial.find_nearest_point_on_mesh(target, bvh, p, opts)
        near = None
        for item in (out if isinstance(out, tuple) else (out,)):
            if isinstance(item, unreal.GeometryScriptTrianglePoint):
                near = item
        if near is not None and near.get_editor_property("valid"):
            q = near.get_editor_property("position")
            res.append(((p.x - q.x) ** 2 + (p.y - q.y) ** 2 + (p.z - q.z) ** 2) ** 0.5)
    return res


def stats(values):
    v = sorted(values)
    if not v:
        return None
    return {"samples": len(v), "mean_cm": round(sum(v) / len(v), 2), "p90_cm": round(v[int(len(v) * 0.9)], 2), "p99_cm": round(v[int(len(v) * 0.99)], 2), "max_cm": round(v[-1], 2)}


report = {}
for path in MESHES:
    sm = unreal.EditorAssetLibrary.load_asset(path)
    if sm is None:
        report[path] = {"error": "missing"}
        continue
    entry = {}
    try:
        nanite = sm.get_editor_property("nanite_settings")
        entry["nanite"] = {k: str(nanite.get_editor_property(k)) for k in ("enabled", "fallback_target", "fallback_percent_triangles", "fallback_relative_error")}
    except Exception as error:
        entry["nanite"] = str(error)
    body = sm.get_editor_property("body_setup")
    entry["collision_trace_flag"] = str(body.get_editor_property("collision_trace_flag")) if body else None
    box = sm.get_bounding_box()
    entry["size_cm"] = [round(box.max.x - box.min.x, 1), round(box.max.y - box.min.y, 1), round(box.max.z - box.min.z, 1)]
    try:
        source = copy(sm, unreal.GeometryScriptLODType.SOURCE_MODEL)
        fallback = copy(sm, unreal.GeometryScriptLODType.RENDER_DATA)
        entry["source_triangles"] = unreal.GeometryScript_MeshQueries.get_num_triangle_i_ds(source)
        entry["fallback_triangles"] = unreal.GeometryScript_MeshQueries.get_num_triangle_i_ds(fallback)
        sv, fv = vertices(source), vertices(fallback)
        sv = random.sample(sv, min(SAMPLES, len(sv)))
        fv = random.sample(fv, min(SAMPLES, len(fv)))
        entry["visible_to_collision"] = stats(distances(sv, fallback))
        entry["collision_to_visible"] = stats(distances(fv, source))
    except Exception:
        import traceback
        entry["error"] = traceback.format_exc()[-1200:]
    report[path] = entry
    unreal.log_warning("[collision_audit] %s %s" % (path, json.dumps(entry)[:900]))
json.dump(report, open(OUT, "w"), indent=1)
unreal.log_warning("[collision_audit] written " + OUT)
