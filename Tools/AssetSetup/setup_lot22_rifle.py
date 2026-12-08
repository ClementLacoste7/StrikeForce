# Strike Force - Lot 22: the rifle of the Assault class, remade from the rifle of the operator pack (full editor,
# Tools/Automation/run_editor.ps1).
#
# The rifle of the template (SKM_Rifle, one bone, simple shapes) keeps its skeleton, its sockets, its animations and its
# place in the hands; its mesh draws nothing anymore (hide_weapon_mesh). What is seen is one static piece on its bone:
#   /Game/Weapons/Rifle/Meshes/SM_SF_Rifle_M4   the carbine of /Game/QuantumCharacter/Mesh/Rifle/SM_Rifle_Olive, edited
#       with the geometry tools of the editor: moved so that its grip and its handguard come where the hands of the
#       first person animations close; the lens of its holographic sight is given a glass material and a reticle is
#       drawn behind it (the rifle is aimed through this sight: the reflex sight of the progression does not go on it)
# Stages (SF_STAGES, all by default):
#   dump    vertices and triangles of the pack rifle to Saved/Lot22/weapons/rifle_mesh.json (read by
#           Tools/AssetSetup/rifle_islands.py to find its separate pieces)
#   build   the edited mesh, its materials
#   setup   the piece on the Blueprint of the rifle, the sight line, the muzzle socket of the hidden mesh
#   hand    the left hand 1.2 cm higher on the rifle, zero on the two Kalashnikovs (run with setup too)
#   icon    the silhouette of the HUD (Tools/AssetSetup/data/ui/T_UI_Weapon_Rifle.png, drawn from the dump by
#           Tools/AssetSetup/ui_art/rifle_silhouette.py), imported as the other weapon icons are
# Environment: SF_STAGES, SF_REPORT, SF_QUIT_EDITOR=1
import json
import math
import os
import traceback

import unreal

SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
REPORT = os.environ.get("SF_REPORT", os.path.join(SAVED, "Lot22", "weapons", "rifle_setup.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "dump,build,setup,icon").split(",") if s]  # also: hand (with setup)
SOURCE = "/Game/QuantumCharacter/Mesh/Rifle/SM_Rifle_Olive"
TARGET_DIR = "/Game/Weapons/Rifle/Meshes"
TARGET = "SM_SF_Rifle_M4"
BLUEPRINT = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle"
SKELETAL = "/Game/Weapons/Rifle/Meshes/SKM_Rifle"
WEAPONS = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
# the Blueprints made from the one of the rifle
CHILDREN = ("AK47", "AKS")

# ---- where the pack rifle goes on the bone of the template rifle (the barrel of both runs along +Y, Z is up)
# Read on the graduated profiles of the two rifles (Saved/Lot22/weapons) and on the vertices of the dump. The middle of
# the pack rifle is at x = 0.08. Its trigger and the web of its grip come where those of the template are; its handguard
# is slimmer: it stands 1.2 cm over the palm of the left hand and the right hand holds the grip 1.5 cm high, the
# difference between the two shapes shared between the two hands
SHIFT = (-0.08, -2.0, -6.1)
# measures of the pack rifle before the move: axis of the barrel, face of the muzzle, top of the receiver rail, tip of
# the post of the front sight (between its two ears), underside of the handguard under the left hand
MID_X, BORE_Z, MUZZLE_Y, RAIL_Z, POST_Y, POST_Z, HANDGUARD_Z = 0.08, 13.87, 56.99, 17.32, 48.4, 18.2, 10.24
# the holographic sight the pack rifle carries stays on it: the rifle is aimed through its window. Its lens is the
# separate piece whose middle is in this box (min, max): it gets a glass material; a reticle is drawn just behind it
LENS_BOX = ((-2.0, 4.9, 19.0), (2.0, 5.3, 21.7))
LENS_Y, LENS_Z = 5.06, 20.35
# the reticle: a ring, four ticks and a dot, in centimeters on the lens
RETICLE_RING, RETICLE_LINE, RETICLE_DOT, RETICLE_TICK = 0.30, 0.02, 0.045, 0.09
# where the grip goes (before the move): under the handguard at the left hand
GRIP_MOUNT_Y = 30.5
# the left hand of the arms comes 1.2 cm under the handguard of the pack rifle: raised by as much (stage hand)
HAND_OFFSET = (0.0, 0.0, 1.2)
# the suppressor starts this far behind the face of the muzzle: it covers the flash hider
SUPPRESSOR_BACK = 4.5
# the eye, behind the lens when aiming
AIM_EYE = 14.0
GLASS = "/Game/Weapons/Shared/Attachments/Materials/M_SF_Att_Glass"
DOT = "/Game/Weapons/Shared/Attachments/Materials/M_SF_Att_Dot"

eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[lot22_rifle] " + str(text))


def copy_source():
    source = eal.load_asset(SOURCE)
    dm = unreal.DynamicMesh()
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(source, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
    return source, dm


def stage_dump():
    source, dm = copy_source()
    queries = unreal.GeometryScript_MeshQueries
    lists = unreal.GeometryScript_List
    res = queries.get_all_vertex_positions(dm, False)
    vlist = next(x for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, unreal.GeometryScriptVectorList))
    points = [[round(v.x, 3), round(v.y, 3), round(v.z, 3)] for v in lists.convert_vector_list_to_array(vlist)]
    res = queries.get_all_triangle_indices(dm, False)
    tlist = next(x for x in (res if isinstance(res, tuple) else (res,)) if "Triangle" in type(x).__name__)
    convert = [n for n in dir(lists) if "triangle" in n.lower() and "to_array" in n.lower()][0]
    faces = [[t.x, t.y, t.z] for t in getattr(lists, convert)(tlist)]
    bounds = source.get_bounds()
    out = {"source": SOURCE, "vertices": points, "triangles": faces,
           "materials": [str(m.get_editor_property("material_slot_name")) + " = " + (m.get_editor_property("material_interface").get_path_name() if m.get_editor_property("material_interface") else "none")
                         for m in source.get_editor_property("static_materials")],
           "bounds_origin": [bounds.origin.x, bounds.origin.y, bounds.origin.z], "bounds_extent": [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z]}
    path = os.path.join(SAVED, "Lot22", "weapons", "rifle_mesh.json")
    json.dump(out, open(path, "w", encoding="utf-8"))
    log("dump: %d vertices, %d triangles, materials %s, written to %s" % (len(points), len(faces), out["materials"], path))
    # the names of the geometry functions of this version of the editor (what the build stage may call)
    words = ("select", "delete", "append_box", "translate", "material_id", "connected", "component", "append_mesh", "invert", "polygroup", "remap", "convert_array", "copy_mesh_to", "bounding")
    for name in sorted(n for n in dir(unreal) if n.startswith("GeometryScript_")):
        found = [f for f in dir(getattr(unreal, name)) if not f.startswith("_") and any(w in f for w in words)]
        if found:
            log("api %s: %s" % (name, ", ".join(found)))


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
    """The separate pieces of a mesh: triangles joined by their vertices (vertices at the same place count as one).
    Returns a list of (triangle ids, box min, box max)"""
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


def mark(dm, x, z, along, across, pitch, material):
    """A flat mark of the reticle on the lens: a box `along` long and `across` wide, turned by `pitch` in the plane of the
    lens, a hair behind the glass (toward the muzzle)"""
    options = unreal.GeometryScriptPrimitiveOptions()
    options.set_editor_property("material_id", material)
    place = unreal.Transform(unreal.Vector(x, LENS_Y + 0.03, z), unreal.Rotator(roll=0.0, pitch=pitch, yaw=0.0), unreal.Vector(1.0, 1.0, 1.0))
    unreal.GeometryScript_Primitives.append_box(dm, options, place, along, 0.012, across, 0, 0, 0, unreal.GeometryScriptPrimitiveOriginMode.CENTER)


def stage_build():
    source, dm = copy_source()
    points, faces = read_mesh(dm)
    pieces = pieces_of(points, faces)
    lens = []
    for tris, low, high in pieces:
        middle = [(low[k] + high[k]) * 0.5 for k in range(3)]
        if all(LENS_BOX[0][k] <= middle[k] <= LENS_BOX[1][k] for k in range(3)):
            lens += tris
    for triangle in lens:
        unreal.GeometryScript_Materials.set_triangle_material_id(dm, triangle, 1)
    log("build: %d pieces in the pack rifle, %d triangles of lens given the glass" % (len(pieces), len(lens)))
    # the reticle: a ring of short marks, a tick at each quarter, a dot in the middle
    count = 32
    for k in range(count):
        angle = 2.0 * math.pi * k / count
        mark(dm, MID_X + RETICLE_RING * math.cos(angle), LENS_Z + RETICLE_RING * math.sin(angle), 2.2 * math.pi * RETICLE_RING / count, RETICLE_LINE, math.degrees(angle) + 90.0, 2)
    for k in range(4):
        angle = math.pi * 0.5 * k
        reach = RETICLE_RING + RETICLE_TICK * 0.5
        mark(dm, MID_X + reach * math.cos(angle), LENS_Z + reach * math.sin(angle), RETICLE_TICK, RETICLE_LINE, math.degrees(angle), 2)
    for pitch in (0.0, 45.0):
        mark(dm, MID_X, LENS_Z, RETICLE_DOT, RETICLE_DOT, pitch, 2)
    unreal.GeometryScript_MeshTransforms.translate_mesh(dm, unreal.Vector(*SHIFT))
    path = TARGET_DIR + "/" + TARGET
    if not eal.does_asset_exist(path):
        eal.duplicate_asset(SOURCE, path)
    target = eal.load_asset(path)
    options = unreal.GeometryScriptCopyMeshToAssetOptions()
    options.set_editor_property("enable_recompute_normals", False)
    options.set_editor_property("enable_recompute_tangents", True)
    options.set_editor_property("replace_materials", True)
    options.set_editor_property("new_materials", [source.get_material(0), eal.load_asset(GLASS), eal.load_asset(DOT)])
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, target, options, unreal.GeometryScriptMeshWriteLOD())
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if meshes.get_lod_count(target) > 1:
        meshes.remove_lods(target)
    eal.save_loaded_asset(target, False)
    bounds = target.get_bounds()
    log("build: %s, %d triangles, %d level(s) of detail, materials %s, box y %.1f to %.1f, z %.1f to %.1f" % (
        path, target.get_num_triangles(0), meshes.get_lod_count(target), [m.get_name() if m else None for m in (target.get_material(0), target.get_material(1), target.get_material(2))],
        bounds.origin.y - bounds.box_extent.y, bounds.origin.y + bounds.box_extent.y, bounds.origin.z - bounds.box_extent.z, bounds.origin.z + bounds.box_extent.z))


def stage_hand():
    """The left hand of the rifle 1.2 cm higher than the arms put it: the handguard of the pack rifle is slimmer than the one
    of the template (AShooterWeapon::SupportHandOffset, in the space of the mesh, Z up). The two Kalashnikovs, children of
    the Blueprint of the rifle, get their own value back (zero)"""
    for name, offset in [("Rifle", HAND_OFFSET)] + [(child, (0.0, 0.0, 0.0)) for child in CHILDREN]:
        path = WEAPONS + name
        bp = eal.load_asset(path)
        cdo = unreal.get_default_object(unreal.load_class(None, "%s.BP_ShooterWeapon_%s_C" % (path, name)))
        cdo.set_editor_property("support_hand_offset", unreal.Vector(*offset))
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        eal.save_loaded_asset(bp, False)
        now = unreal.get_default_object(unreal.load_class(None, "%s.BP_ShooterWeapon_%s_C" % (path, name))).get_editor_property("support_hand_offset")
        log("hand: %s left hand offset %.1f %.1f %.1f cm" % (name, now.x, now.y, now.z))


def stage_setup():
    mesh = eal.load_asset(TARGET_DIR + "/" + TARGET)
    if not mesh:
        log("WARNING setup: %s missing, run the build stage" % TARGET)
        return
    dx, dy, dz = SHIFT
    bp = eal.load_asset(BLUEPRINT)
    cdo = unreal.get_default_object(unreal.load_class(None, BLUEPRINT + ".BP_ShooterWeapon_Rifle_C"))
    # the piece is drawn in the space of the mesh of the template rifle: on its only bone, without any offset
    part = unreal.ShooterWeaponPart()
    part.set_editor_property("mesh", mesh)
    part.set_editor_property("socket", "LP_LowerFront_001")
    part.set_editor_property("offset", unreal.Transform())
    cdo.set_editor_property("attached_parts", [part])
    cdo.set_editor_property("hide_weapon_mesh", True)
    # the sight line: through the middle of the lens of the holographic sight, level along the barrel
    feel = cdo.get_editor_property("feel_settings")
    feel.set_editor_property("sight_rear", unreal.Vector(MID_X + dx, LENS_Y + dy, LENS_Z + dz))
    feel.set_editor_property("sight_front", unreal.Vector(MID_X + dx, POST_Y + dy, LENS_Z + dz))
    feel.set_editor_property("aim_eye_distance", AIM_EYE)
    feel.set_editor_property("align_sights_when_aiming", True)
    cdo.set_editor_property("feel_settings", feel)
    # where the attachments go, X along the barrel (+Y of the mesh), Z up
    along = unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0)
    one = unreal.Vector(1.0, 1.0, 1.0)
    cdo.set_editor_property("built_in_sight", True)
    cdo.set_editor_property("grip_mount", unreal.Transform(unreal.Vector(MID_X + dx, GRIP_MOUNT_Y + dy, HANDGUARD_Z + dz), along, one))
    cdo.set_editor_property("suppressor_mount", unreal.Transform(unreal.Vector(-SUPPRESSOR_BACK, 0.0, 0.0), unreal.Rotator(), one))
    cdo.set_editor_property("has_attachment_mounts", True)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_loaded_asset(bp, False)
    # the muzzle socket of the hidden mesh: the flash, the smoke and the suppressor start at the muzzle of the new barrel
    skeletal = eal.load_asset(SKELETAL)
    socket = skeletal.find_socket("Muzzle")
    was = socket.get_editor_property("relative_location")
    before = "%.2f %.2f %.2f" % (was.x, was.y, was.z)
    socket.set_editor_property("relative_location", unreal.Vector(MID_X + dx, MUZZLE_Y + dy, BORE_Z + dz))
    # the socket belongs to the skeleton of the mesh, not to the mesh: that is the asset to save (saving the mesh alone
    # left the socket where it was at the next launch: the suppressor sat 2 cm over the barrel)
    owner = socket.get_outer()
    eal.save_loaded_asset(owner, False)
    eal.save_loaded_asset(skeletal, False)
    log("setup: muzzle socket kept by %s" % owner.get_path_name())
    # the Blueprints of the two Kalashnikovs are children of the one of the rifle: what is not set on them is read on it.
    # The piece, the hidden mesh, the sight of the rifle and the place of its suppressor are not theirs: each is given
    # its own value (seen in the armory: the AK-47 was drawn as the new rifle)
    for child in CHILDREN:
        child_path = WEAPONS + child
        child_bp = eal.load_asset(child_path)
        child_cdo = unreal.get_default_object(unreal.load_class(None, "%s.BP_ShooterWeapon_%s_C" % (child_path, child)))
        child_cdo.set_editor_property("attached_parts", [])
        child_cdo.set_editor_property("hide_weapon_mesh", False)
        child_cdo.set_editor_property("built_in_sight", False)
        child_cdo.set_editor_property("suppressor_mount", unreal.Transform())
        unreal.BlueprintEditorLibrary.compile_blueprint(child_bp)
        eal.save_loaded_asset(child_bp, False)
    for name in ["Rifle"] + list(CHILDREN):
        cdo_now = unreal.get_default_object(unreal.load_class(None, "%s%s.BP_ShooterWeapon_%s_C" % (WEAPONS, name, name)))
        log("setup: %s draws %s, mesh hidden %s, own sight %s, suppressor %.1f cm behind the muzzle" % (
            name, [part_.get_editor_property("mesh").get_name() for part_ in cdo_now.get_editor_property("attached_parts") if part_.get_editor_property("mesh")] or "its own mesh",
            cdo_now.get_editor_property("hide_weapon_mesh"), cdo_now.get_editor_property("built_in_sight"), -cdo_now.get_editor_property("suppressor_mount").translation.x))
    check = unreal.get_default_object(unreal.load_class(None, BLUEPRINT + ".BP_ShooterWeapon_Rifle_C"))
    feel = check.get_editor_property("feel_settings")
    log("setup: %d part(s), mesh hidden %s, sight line %s to %s, eye %.0f cm, muzzle socket from %s to %s, mounts %s" % (
        len(check.get_editor_property("attached_parts")), check.get_editor_property("hide_weapon_mesh"), feel.get_editor_property("sight_rear"),
        feel.get_editor_property("sight_front"), feel.get_editor_property("aim_eye_distance"), before, socket.get_editor_property("relative_location"),
        check.get_editor_property("has_attachment_mounts")))


def stage_icon():
    source = os.path.join(os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:/Dev/Projects/StrikeForce/Tools/AssetSetup", "data", "ui", "T_UI_Weapon_Rifle.png")
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = "/Game/UI/Textures/Weapons"
    task.destination_name = "T_UI_Weapon_Rifle"
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    texture = eal.load_asset("/Game/UI/Textures/Weapons/T_UI_Weapon_Rifle")
    if not texture:
        log("WARNING icon: not imported from " + source)
        return
    # the settings of the interface textures (Tools/AssetSetup/import_lot13_ui_assets.py)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("never_stream", True)
    texture.set_editor_property("srgb", True)
    eal.save_loaded_asset(texture, False)
    log("icon: T_UI_Weapon_Rifle imported, %d x %d" % (texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))


def main():
    try:
        if "dump" in STAGES:
            stage_dump()
        if "icon" in STAGES:
            stage_icon()
        if "build" in STAGES:
            stage_build()
        if "setup" in STAGES:
            stage_setup()
        if "setup" in STAGES or "hand" in STAGES:
            stage_hand()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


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
