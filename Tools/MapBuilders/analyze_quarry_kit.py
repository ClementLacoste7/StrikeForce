# Strike Force - Lot 18: geometry audit of the Quarry and Warehouse kits (read-only on the assets).
#
# For every Quarry mesh and a few Warehouse props: bounds, triangle count, materials, collision (simple shapes / complex as
# simple), Nanite. The building parts (sheds, interiors, stairs, platforms, walls, ladders, ramps, railings, containers) are
# also exported as vertices + triangles to a JSON file, so their openings, floors and stair heights can be measured offline.
# Nothing is saved in the project.
#
#   UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script=<abs path>/analyze_quarry_kit.py
#       -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,GeometryScripting -unattended -nullrhi
# Environment: SF_KIT_OUT (output folder, default Saved/Lot18/kit).

import json
import os

import unreal

OUT = os.environ.get("SF_KIT_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot18", "kit"))
os.makedirs(OUT, exist_ok=True)
eal = unreal.EditorAssetLibrary
Q = "/Game/Environment/Quarry/Meshes/"
GEOMETRY = ("SM_Warehouse_", "SM_Interior_", "SM_Stair_", "SM_Platform_", "SM_Wall_", "SM_Ladder_", "SM_Ramp_", "SM_Railing_",
            "SM_Container_", "SM_ConcreteBlock_", "SM_Structure_", "SM_Silo_", "SM_RailroadBridge", "SM_OldTruck", "SM_FuelTank", "SM_Crane")
WAREHOUSE = ("PalletRack", "ShelvingUnit", "TarpCargo_A", "TarpCargo_B", "Workbench", "Locker", "ElectricalCabinet", "IBeam",
             "MetalBin", "StorageChest", "Pallet_Euro", "Barrel_Blue", "PlasticCrate_Bulk", "HandTruck", "StepLadder", "CableTray")


def vec(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def export_geometry(sm, name):
    dm = unreal.DynamicMesh()
    opts = unreal.GeometryScriptCopyMeshFromAssetOptions()
    opts.set_editor_property("apply_build_settings", True)
    req = unreal.GeometryScriptMeshReadLOD()
    result = unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(sm, dm, opts, req)
    if isinstance(result, tuple):
        result = result[-1]
    verts = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    vlist = None
    for item in (verts if isinstance(verts, tuple) else (verts,)):
        if isinstance(item, unreal.GeometryScriptVectorList):
            vlist = item
    tris = unreal.GeometryScript_MeshQueries.get_all_triangle_indices(dm, False)
    tlist = None
    for item in (tris if isinstance(tris, tuple) else (tris,)):
        if isinstance(item, unreal.GeometryScriptTriangleList):
            tlist = item
    if vlist is None or tlist is None:
        return 0
    v = unreal.GeometryScript_List.convert_vector_list_to_array(vlist)
    t = unreal.GeometryScript_List.convert_triangle_list_to_array(tlist)
    data = {"v": [[round(p.x, 1), round(p.y, 1), round(p.z, 1)] for p in v], "t": [[i.x, i.y, i.z] for i in t]}
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(data, f)
    return len(t)


def describe(sm, name):
    box = sm.get_bounding_box()
    info = {"name": name, "min": vec(box.min), "max": vec(box.max), "size": vec(box.max - box.min)}
    try:
        info["materials"] = [str(m.get_editor_property("material_slot_name")) for m in sm.get_editor_property("static_materials")]
    except Exception:
        pass
    try:
        info["tris_lod0"] = unreal.EditorStaticMeshLibrary.get_number_verts(sm, 0)
    except Exception:
        pass
    try:
        body = sm.get_editor_property("body_setup")
        info["collision_trace"] = str(body.get_editor_property("collision_trace_flag"))
        agg = body.get_editor_property("agg_geom")
        info["simple"] = {"box": len(agg.get_editor_property("box_elems")), "convex": len(agg.get_editor_property("convex_elems")),
                          "sphere": len(agg.get_editor_property("sphere_elems")), "capsule": len(agg.get_editor_property("sphyl_elems"))}
    except Exception as error:
        info["collision_error"] = str(error)
    try:
        info["nanite"] = bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
    except Exception:
        pass
    if name.startswith(GEOMETRY) or name.startswith("SM_WH_"):
        try:
            info["export_tris"] = export_geometry(sm, name)
        except Exception as error:
            info["export_error"] = str(error)
    return info


rows = []
for path in sorted(eal.list_assets(Q, recursive=False, include_folder=False)):
    sm = eal.load_asset(path)
    if isinstance(sm, unreal.StaticMesh):
        rows.append(describe(sm, path.split("/")[-1].split(".")[0]))
for path in eal.list_assets("/Game/Environment/Warehouse/Meshes", recursive=True, include_folder=False):
    name = path.split("/")[-1].split(".")[0]
    if name[6:] in WAREHOUSE:
        sm = eal.load_asset(path)
        if isinstance(sm, unreal.StaticMesh):
            rows.append(describe(sm, name))
with open(os.path.join(OUT, "kit.json"), "w") as f:
    json.dump(rows, f, indent=1)
unreal.log("[KitAudit] %d meshes -> %s" % (len(rows), OUT))
