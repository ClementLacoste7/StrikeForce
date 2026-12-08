"""
Lot 22: imports the preview picture of a map (Tools/AssetSetup/data/menu/<name>.png, a real capture of the map made by
Tools/Tests/lot19_probe.py, part tour, resized to 1920 x 1080) as /Game/UI/Menu/<name>, with the settings of the other map
previews (UI group, no mipmaps, never streamed). SF_PREVIEW_NAME: the name (default T_UI_Map_Dockside).

    Tools/Automation/run_editor.ps1 -Script .../Tools/AssetSetup/import_lot22_map_preview.py
"""
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = os.environ.get("SF_PREVIEW_NAME", "T_UI_Map_Dockside")
SOURCE = os.path.join(HERE, "data", "menu", NAME + ".png")
runner = {"tick": 0, "handle": None}


def main():
    if not os.path.exists(SOURCE):
        unreal.log_error("[import_lot22_map_preview] missing file " + SOURCE)
        return
    task = unreal.AssetImportTask()
    task.filename = SOURCE
    task.destination_path = "/Game/UI/Menu"
    task.destination_name = NAME
    task.automated = True
    task.replace_existing = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = unreal.EditorAssetLibrary.load_asset("/Game/UI/Menu/" + NAME)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("never_stream", True)
    texture.set_editor_property("srgb", True)
    unreal.EditorAssetLibrary.save_loaded_asset(texture, only_if_is_dirty=False)
    unreal.log_warning("[import_lot22_map_preview] %s %dx%d" % (texture.get_path_name(), texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    try:
        main()
    finally:
        if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
            unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
