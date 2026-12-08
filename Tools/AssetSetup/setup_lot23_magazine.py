# Strike Force - Lot 23: the magazine of the rifle of the Assault class comes out with the left hand during a reload
# (full editor, Tools/Automation/run_editor.ps1).
#
# The rifle is one static piece, SM_SF_Rifle_M4 (setup_lot22_rifle.py), on the only bone of the template rifle: its
# magazine could not move. Here the pieces of its mesh whose middle lies in the box of the magazine become their own
# mesh, SM_SF_Rifle_M4_Mag, and the rest SM_SF_Rifle_M4_Body. The Blueprint of the rifle shows the body in place of the
# whole rifle and the magazine as a second part marked bMagazine: AShooterWeapon puts it in the left hand of the arms
# between the moments of the sounds MagOut and MagIn of the reload.
# Stages (SF_STAGES):
#   inspect  the pieces of SM_SF_Rifle_M4 with their box and their triangles, and the parts of the rifle and of its
#            children (AK47, AKS), to the report
#   split    the two meshes, from the box of the magazine (SF_MAG_BOX = "x0,y0,z0,x1,y1,z1", cm, space of the mesh)
#   setup    the parts of the Blueprint of the rifle; its children keep their own parts
# Environment: SF_STAGES, SF_MAG_BOX, SF_REPORT, SF_QUIT_EDITOR=1
import os
import traceback

import unreal

SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
REPORT = os.environ.get("SF_REPORT", os.path.join(SAVED, "Lot23", "setup_lot23_magazine.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "inspect").split(",") if s]
MESH_DIR = "/Game/Weapons/Rifle/Meshes"
WHOLE = MESH_DIR + "/SM_SF_Rifle_M4"
BODY = "SM_SF_Rifle_M4_Body"
MAG = "SM_SF_Rifle_M4_Mag"
BLUEPRINT = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle"
CHILDREN = ("AK47", "AKS")
eal = unreal.EditorAssetLibrary
lines = []
os.makedirs(os.path.dirname(REPORT), exist_ok=True)


def log(text):
    lines.append(str(text))
    unreal.log("[lot23_magazine] " + str(text))


def copy_of(path):
    source = eal.load_asset(path)
    dm = unreal.DynamicMesh()
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(source, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
    return source, dm


def read_mesh(dm):
    lists = unreal.GeometryScript_List
    queries = unreal.GeometryScript_MeshQueries
    res = queries.get_all_vertex_positions(dm, False)
    vlist = next(x for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, unreal.GeometryScriptVectorList))
    points = [(v.x, v.y, v.z) for v in lists.convert_vector_list_to_array(vlist)]
    res = queries.get_all_triangle_indices(dm, False)
    tlist = next(x for x in (res if isinstance(res, tuple) else (res,)) if "Triangle" in type(x).__name__)
    convert = [n for n in dir(lists) if "triangle" in n.lower() and "to_array" in n.lower()][0]
    faces = [(t.x, t.y, t.z) for t in getattr(lists, convert)(tlist)]
    return points, faces


def pieces_of(points, faces):
    """The separate pieces of a mesh (triangles joined by their vertices, vertices at the same place counting as one):
    (triangle ids, box min, box max)"""
    place = {}
    same = [place.setdefault((round(x, 2), round(y, 2), round(z, 2)), i) for i, (x, y, z) in enumerate(points)]
    parent = list(range(len(points)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b, c in faces:
        ra, rb, rc = find(same[a]), find(same[b]), find(same[c])
        parent[rb] = ra
        parent[rc] = ra
    groups = {}
    for index, (a, b, c) in enumerate(faces):
        groups.setdefault(find(same[a]), []).append(index)
    out = []
    for ids in groups.values():
        used = [points[v] for t in ids for v in faces[t]]
        low = tuple(min(q[k] for q in used) for k in range(3))
        high = tuple(max(q[k] for q in used) for k in range(3))
        out.append((ids, low, high))
    return out


def parts_of(name):
    path = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_" + name
    cdo = unreal.get_default_object(unreal.load_class(None, "%s.BP_ShooterWeapon_%s_C" % (path, name)))
    return cdo, list(cdo.get_editor_property("attached_parts"))


def stage_inspect():
    source, dm = copy_of(WHOLE)
    points, faces = read_mesh(dm)
    pieces = pieces_of(points, faces)
    log("inspect: %s, %d vertices, %d triangles, %d pieces" % (WHOLE, len(points), len(faces), len(pieces)))
    for ids, low, high in sorted(pieces, key=lambda p: p[1][2]):
        if len(ids) < 8:
            continue
        mid = [(low[k] + high[k]) * 0.5 for k in range(3)]
        log("  piece %5d triangles  min %s  max %s  middle %s" % (len(ids), [round(v, 1) for v in low], [round(v, 1) for v in high], [round(v, 1) for v in mid]))
    for name in ("Rifle",) + CHILDREN:
        cdo, parts = parts_of(name)
        log("parts of %s: %s" % (name, [(p.get_editor_property("mesh").get_name() if p.get_editor_property("mesh") else None, str(p.get_editor_property("socket")),
                                          p.get_editor_property("magazine")) for p in parts]))


def save_mesh(dm, source, name):
    path = MESH_DIR + "/" + name
    if not eal.does_asset_exist(path):
        eal.duplicate_asset(WHOLE, path)
    target = eal.load_asset(path)
    options = unreal.GeometryScriptCopyMeshToAssetOptions()
    options.set_editor_property("enable_recompute_normals", False)
    options.set_editor_property("enable_recompute_tangents", True)
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, target, options, unreal.GeometryScriptMeshWriteLOD())
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if meshes.get_lod_count(target) > 1:
        meshes.remove_lods(target)
    eal.save_loaded_asset(target, False)
    return target


def stage_split():
    box = [float(v) for v in os.environ.get("SF_MAG_BOX", "").split(",") if v]
    if len(box) != 6:
        log("ERROR split: SF_MAG_BOX missing (x0,y0,z0,x1,y1,z1)")
        return
    source, whole = copy_of(WHOLE)
    points, faces = read_mesh(whole)
    pieces = pieces_of(points, faces)
    magazine = []
    for ids, low, high in pieces:
        mid = [(low[k] + high[k]) * 0.5 for k in range(3)]
        if all(box[k] <= mid[k] <= box[k + 3] for k in range(3)):
            magazine += ids
    if not magazine:
        log("ERROR split: no piece in the box %s" % box)
        return
    keep = set(magazine)
    # the body without the magazine, the magazine without the body: what goes is given a spare material and removed by it
    spare = 9
    _, body = copy_of(WHOLE)
    _, mag = copy_of(WHOLE)
    for triangle in range(len(faces)):
        unreal.GeometryScript_Materials.set_triangle_material_id(body if triangle in keep else mag, triangle, spare)
    unreal.GeometryScript_Materials.delete_triangles_by_material_id(body, spare)
    unreal.GeometryScript_Materials.delete_triangles_by_material_id(mag, spare)
    b = save_mesh(body, source, BODY)
    m = save_mesh(mag, source, MAG)
    log("split: %d triangles of %d in the magazine; %s %d triangles, %s %d triangles" % (len(keep), len(faces), BODY, b.get_num_triangles(0), MAG, m.get_num_triangles(0)))


def stage_setup():
    body = eal.load_asset(MESH_DIR + "/" + BODY)
    mag = eal.load_asset(MESH_DIR + "/" + MAG)
    whole = eal.load_asset(WHOLE)
    if not body or not mag:
        log("ERROR setup: run the split stage first")
        return
    bp = eal.load_asset(BLUEPRINT)
    cdo, parts = parts_of("Rifle")
    out = []
    for part in parts:
        if part.get_editor_property("mesh") == whole:
            part.set_editor_property("mesh", body)
            out.append(part)
            magazine = unreal.ShooterWeaponPart()
            magazine.set_editor_property("mesh", mag)
            magazine.set_editor_property("socket", part.get_editor_property("socket"))
            magazine.set_editor_property("offset", part.get_editor_property("offset"))
            magazine.set_editor_property("magazine", True)
            out.append(magazine)
        elif part.get_editor_property("mesh") != mag:
            out.append(part)
    cdo.set_editor_property("attached_parts", out)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_loaded_asset(bp, False)
    log("setup: rifle parts %s" % [(p.get_editor_property("mesh").get_name(), p.get_editor_property("magazine")) for p in parts_of("Rifle")[1]])
    for name in CHILDREN:
        log("setup: %s parts %s" % (name, [p.get_editor_property("mesh").get_name() if p.get_editor_property("mesh") else None for p in parts_of(name)[1]]))


def main():
    try:
        for stage, fn in (("inspect", stage_inspect), ("split", stage_split), ("setup", stage_setup)):
            if stage in STAGES:
                fn()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        with open(REPORT, "a", encoding="utf-8") as report:
            report.write("\n".join(lines) + "\n")


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
