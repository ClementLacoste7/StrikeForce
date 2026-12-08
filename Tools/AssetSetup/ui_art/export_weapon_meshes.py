"""Lot 13: projected triangles of the weapon meshes (side view), to draw the HUD weapon silhouettes outside Unreal. Read only."""
import json, os, traceback
import unreal

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "weapon_meshes.json")
GS = unreal.GeometryScript_AssetUtils
result = {}
for name in ("Rifle", "Pistol", "SMG", "SR96", "GrenadeLauncher"):
    entry = {}
    try:
        path = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_%s" % name
        cls = unreal.load_object(None, "%s.BP_ShooterWeapon_%s_C" % (path, name))
        cdo = unreal.get_default_object(cls)
        entry["weapon_name"] = str(cdo.get_editor_property("weapon_name"))
        comp = cdo.get_editor_property("third_person_mesh")
        skm = comp.get_editor_property("skeletal_mesh_asset")
        entry["mesh"] = skm.get_path_name()
        socket = None
        for s in ("Muzzle", "MuzzleFlash", "muzzle"):
            sk = skm.find_socket(s)
            if sk:
                loc = sk.get_editor_property("relative_location")
                socket = [loc.x, loc.y, loc.z, s]
                break
        entry["muzzle"] = socket
        mesh = unreal.DynamicMesh()
        options = unreal.GeometryScriptCopyMeshFromAssetOptions()
        lod = unreal.GeometryScriptMeshReadLOD()
        res = GS.copy_mesh_from_skeletal_mesh(skm, mesh, options, lod)
        mesh = next(x for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, unreal.DynamicMesh))
        res = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(mesh, False)
        positions = next(x for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, unreal.GeometryScriptVectorList))
        positions = unreal.GeometryScript_List.convert_vector_list_to_array(positions)
        res = unreal.GeometryScript_MeshQueries.get_all_triangle_indices(mesh, False)
        tris_list = next(x for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, unreal.GeometryScriptIndexList) or 'Triangle' in type(x).__name__)
        fn = [n for n in dir(unreal.GeometryScript_List) if 'triangle' in n.lower() and 'to_array' in n.lower()]
        unreal.log_warning("[export_weapon_meshes] list fns %s type %s" % (fn, type(tris_list).__name__))
        tris = getattr(unreal.GeometryScript_List, fn[0])(tris_list)
        entry["vertices"] = [[round(p.x, 2), round(p.y, 2), round(p.z, 2)] for p in positions]
        entry["triangles"] = [[t.x, t.y, t.z] for t in tris]
        unreal.log_warning("[export_weapon_meshes] %s: %d vertices %d triangles muzzle %s" % (name, len(positions), len(tris), socket))
    except Exception:
        entry["error"] = traceback.format_exc()[-800:]
        unreal.log_warning("[export_weapon_meshes] %s FAILED" % name)
    result[name] = entry
json.dump(result, open(OUT, "w"))
unreal.log_warning("[export_weapon_meshes] done")
