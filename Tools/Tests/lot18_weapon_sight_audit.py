# Strike Force - Lot 18: sight audit of the weapons (read-only).
# Exports the vertices of the first person mesh of each weapon (reference pose, mesh space) and the aim settings of its
# Blueprint (Feel Settings: sight rear / front, eye distance; fields of view; attach offsets), so the sight line of each
# weapon can be measured on its real geometry offline.
#
#   UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script=<abs>/lot18_weapon_sight_audit.py
#       -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,GeometryScripting -unattended -nullrhi

import json
import os

import unreal

OUT = os.environ.get("SF_AUDIT_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot18", "sights"))
os.makedirs(OUT, exist_ok=True)
BP = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
WEAPONS = ["Rifle", "Pistol", "SMG", "SR96", "AK47", "AKS"]


def vertices_of(mesh):
    dm = unreal.DynamicMesh()
    opts = unreal.GeometryScriptCopyMeshFromAssetOptions()
    req = unreal.GeometryScriptMeshReadLOD()
    unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, dm, opts, req)
    res = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    for item in (res if isinstance(res, tuple) else (res,)):
        if isinstance(item, unreal.GeometryScriptVectorList):
            return [[round(p.x, 2), round(p.y, 2), round(p.z, 2)] for p in unreal.GeometryScript_List.convert_vector_list_to_array(item)]
    return []


def struct_dump(value):
    out = {}
    for name in dir(value):
        if name.startswith("_"):
            continue
        try:
            v = value.get_editor_property(name)
        except Exception:
            continue
        if isinstance(v, (int, float, bool, str)):
            out[name] = v
        elif isinstance(v, (unreal.Vector, unreal.Rotator)):
            out[name] = str(v)
    return out


report = {}
for w in WEAPONS:
    cls = unreal.load_class(None, BP + w + ".BP_ShooterWeapon_" + w + "_C")
    cdo = unreal.get_default_object(cls)
    info = {}
    for prop in ("feel_settings", "aim_field_of_view", "first_person_field_of_view", "first_person_attach_offset", "third_person_attach_offset",
                 "first_person_attach_socket", "aim_zoom_fields_of_view", "hide_crosshair_while_aiming", "scope_overlay"):
        try:
            v = cdo.get_editor_property(prop)
            info[prop] = struct_dump(v) if hasattr(v, "get_editor_property") and not isinstance(v, (unreal.Vector, unreal.Rotator, unreal.Transform)) else str(v)
        except Exception as error:
            info[prop] = "ERR " + str(error)
    fp = None
    for comp in cdo.get_components_by_class(unreal.SkeletalMeshComponent):
        if "First" in comp.get_name():
            fp = comp
    mesh = fp.get_skeletal_mesh_asset() if fp else None
    info["mesh"] = mesh.get_path_name() if mesh else None
    if mesh:
        verts = vertices_of(mesh)
        info["vertex_count"] = len(verts)
        with open(os.path.join(OUT, w + "_verts.json"), "w") as f:
            json.dump(verts, f)
        try:
            info["sockets"] = {}
            for name in ("Muzzle", "ShellEject", "Sight", "SightRear", "SightFront"):
                if mesh.find_socket(name):
                    s = mesh.find_socket(name)
                    info["sockets"][name] = str(s.get_editor_property("relative_location"))
        except Exception as error:
            info["sockets_error"] = str(error)
    report[w] = info

with open(os.path.join(OUT, "sights.json"), "w") as f:
    json.dump(report, f, indent=1)
unreal.log("[SightAudit] done " + OUT)
