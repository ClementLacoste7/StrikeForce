# Strike Force - Lot 22: the HUD icon of the sidearm, drawn from the three pieces of the remodelled pistol (full editor,
# Tools/Automation/run_editor.ps1). The icon of the HUD was still the silhouette of the template pistol.
# Stages (SF_STAGES, both by default, the drawing happens between them outside the editor):
#   dump   the vertices and triangles of SM_SF_Pistol_Frame, _Slide and _Mag, written to Saved/Lot22/weapons/
#          pistol_mesh.json. The three pieces share one space (the origin of the weapon), so they are assembled as they are
#   icon   imports Tools/AssetSetup/data/ui/T_UI_Weapon_Pistol.png (drawn by Tools/AssetSetup/ui_art/pistol_silhouette.py
#          from the dump) over /Game/UI/Textures/Weapons/T_UI_Weapon_Pistol, with the settings of the interface textures
# Environment: SF_STAGES, SF_REPORT, SF_QUIT_EDITOR=1
import json
import os
import traceback

import unreal

SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
REPORT = os.environ.get("SF_REPORT", os.path.join(SAVED, "Lot22", "weapons", "pistol_icon.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "dump,icon").split(",") if s]
PIECES = ("SM_SF_Pistol_Frame", "SM_SF_Pistol_Slide", "SM_SF_Pistol_Mag")
MESHES = "/Game/Weapons/Pistol/Meshes/"
ICON = "/Game/UI/Textures/Weapons/T_UI_Weapon_Pistol"
eal = unreal.EditorAssetLibrary
lines = []


def log(text):
    lines.append(text)
    unreal.log("[pistol_icon] " + text)


def stage_dump():
    queries = unreal.GeometryScript_MeshQueries
    lists = unreal.GeometryScript_List
    out = {"pieces": {}}
    for name in PIECES:
        source = eal.load_asset(MESHES + name)
        if not source:
            log("WARNING dump: missing " + name)
            continue
        dm = unreal.DynamicMesh()
        unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(source, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        res = queries.get_all_vertex_positions(dm, False)
        vlist = next(x for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, unreal.GeometryScriptVectorList))
        points = [[round(v.x, 3), round(v.y, 3), round(v.z, 3)] for v in lists.convert_vector_list_to_array(vlist)]
        res = queries.get_all_triangle_indices(dm, False)
        tlist = next(x for x in (res if isinstance(res, tuple) else (res,)) if "Triangle" in type(x).__name__)
        convert = [n for n in dir(lists) if "triangle" in n.lower() and "to_array" in n.lower()][0]
        faces = [[t.x, t.y, t.z] for t in getattr(lists, convert)(tlist)]
        out["pieces"][name] = {"vertices": points, "triangles": faces}
        log("dump: %s, %d vertices, %d triangles" % (name, len(points), len(faces)))
    path = os.path.join(SAVED, "Lot22", "weapons", "pistol_mesh.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, "w", encoding="utf-8"))
    log("dump: written to " + path)


def stage_icon():
    here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:/Dev/Projects/StrikeForce/Tools/AssetSetup"
    source = os.path.join(here, "data", "ui", "T_UI_Weapon_Pistol.png")
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = ICON.rsplit("/", 1)[0]
    task.destination_name = ICON.rsplit("/", 1)[1]
    task.automated = True
    task.replace_existing = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = eal.load_asset(ICON)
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
    log("icon: T_UI_Weapon_Pistol imported, %d x %d" % (texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))


def main():
    try:
        if "dump" in STAGES:
            stage_dump()
        if "icon" in STAGES:
            stage_icon()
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
