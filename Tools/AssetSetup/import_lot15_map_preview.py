"""
Lot 15: imports the preview picture of Quarry Outpost (Tools/AssetSetup/data/menu/T_UI_Map_QuarryOutpost.png, captured by
Tools/Tests/lot15_map_preview.py) as /Game/UI/Menu/T_UI_Map_QuarryOutpost, with the settings of the other map previews
(UI group, no mipmaps, never streamed). Nothing else is imported.

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/import_lot15_map_preview.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
"""
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "data", "menu", "T_UI_Map_QuarryOutpost.png")

task = unreal.AssetImportTask()
task.filename = SOURCE
task.destination_path = "/Game/UI/Menu"
task.destination_name = "T_UI_Map_QuarryOutpost"
task.automated = True
task.replace_existing = True
task.save = False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture = unreal.EditorAssetLibrary.load_asset("/Game/UI/Menu/T_UI_Map_QuarryOutpost")
texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
texture.set_editor_property("never_stream", True)
texture.set_editor_property("srgb", True)
unreal.EditorAssetLibrary.save_loaded_asset(texture, only_if_is_dirty=False)
unreal.log_warning("[import_lot15_map_preview] %s %dx%d" % (texture.get_path_name(), texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))
