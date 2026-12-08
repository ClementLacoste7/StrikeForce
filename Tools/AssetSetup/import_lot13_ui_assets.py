"""
Lot 13 (UI / UX overhaul): imports the UI art and fonts.
- PNG files of <SF_UI_ART> (default: Tools/AssetSetup/data/ui) -> /Game/UI/Textures/<Icons|Weapons|Branding|Shapes>, as UI textures
  (UserInterface2D compression, UI LOD group, no mipmaps, not streamed).
- Roboto font faces of the engine (Apache 2.0, Engine/Content/Slate/Fonts) -> /Game/UI/Fonts/FF_Roboto_<Style>, embedded in their
  package (Inline loading), so they are cooked with the game. The UI builds its composite font from them (ShooterUIStyle).
Existing assets are reimported in place (same names).

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/import_lot13_ui_assets.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
"""
import os
import shutil
import tempfile

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.environ.get("SF_UI_ART", os.path.join(HERE, "data", "ui"))
ENGINE_FONTS = os.path.join(unreal.Paths.engine_content_dir(), "Slate", "Fonts")
FONTS = {"Black": "Roboto-Black.ttf", "Bold": "Roboto-Bold.ttf", "BoldCondensed": "Roboto-BoldCondensed.ttf", "Medium": "Roboto-Medium.ttf",
         "Regular": "Roboto-Regular.ttf", "Light": "Roboto-Light.ttf"}
tools = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary


def log(text):
    unreal.log_warning("[import_lot13_ui] " + text)


def import_file(source, folder, name):
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    return EAL.load_asset(folder + "/" + name)


def folder_of(name):
    if name.startswith("T_UI_Icon_"):
        return "/Game/UI/Textures/Icons"
    if name.startswith("T_UI_Weapon_"):
        return "/Game/UI/Textures/Weapons"
    if name in ("T_UI_Emblem", "T_UI_MainMenu_Background"):
        return "/Game/UI/Textures/Branding"
    return "/Game/UI/Textures/Shapes"


count = 0
for file_name in sorted(os.listdir(ART)):
    if not file_name.lower().endswith((".png", ".jpg")):
        continue
    name = os.path.splitext(file_name)[0]
    texture = import_file(os.path.join(ART, file_name), folder_of(name), name)
    if not texture:
        log("ERROR texture %s" % name)
        continue
    background = name == "T_UI_MainMenu_Background"
    # the menu background is opaque and large: BC1-like default compression; the rest keeps its alpha untouched
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT if background else unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("never_stream", True)
    texture.set_editor_property("srgb", True)
    EAL.save_loaded_asset(texture, only_if_is_dirty=False)
    count += 1
log("%d textures imported" % count)

staging = tempfile.mkdtemp(prefix="sf_fonts_")
for style, file_name in FONTS.items():
    source = os.path.join(ENGINE_FONTS, file_name)
    target = os.path.join(staging, "FF_Roboto_%s.ttf" % style)
    shutil.copyfile(source, target)
    face = import_file(target, "/Game/UI/Fonts", "FF_Roboto_%s" % style)
    if not isinstance(face, unreal.FontFace):
        log("ERROR font face %s: %s" % (style, face))
        continue
    face.set_editor_property("loading_policy", unreal.FontLoadingPolicy.INLINE)
    EAL.save_loaded_asset(face, only_if_is_dirty=False)
    log("font face %s imported" % style)
shutil.rmtree(staging, ignore_errors=True)
