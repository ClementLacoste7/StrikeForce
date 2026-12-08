"""
Lot 14 (menus and match flow): imports the two assets provided for the menus, and the map previews.
- ImageDeFondMenuPrincipal.png (Tools/AssetSetup/data/menu) -> /Game/UI/Menu/ImageDeFondMenuPrincipal: background of the main menu
  and of the match setup. UI texture group, no mipmaps, never streamed (shown at once, full screen).
- T_UI_Map_<Map>.png (Tools/AssetSetup/data/menu, captured by Tools/Tests/lot14_map_preview.py) -> /Game/UI/Menu: preview of a
  playable map (setup screen, loading screen, scoreboard).
- MusiqueMenu2.wav (SF_MENU_MUSIC, default: C:/Dev/StrikeForce/Docs/ArtDirection/MusiqueMenu2.wav, kept out of the repository like the
  other raw audio sources) -> /Game/Audio/Music/MusiqueMenu2: looping, in the Music sound class (SC_SF_Music), so the Music and
  General volume settings apply to it. Played by UStrikeForceAudioSubsystem in the menus only.
Existing assets are reimported in place (same names).

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/import_lot14_menu_assets.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
"""
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
BACKGROUND = os.path.join(HERE, "data", "menu", "ImageDeFondMenuPrincipal.png")
MUSIC = os.environ.get("SF_MENU_MUSIC", "C:/Dev/StrikeForce/Docs/ArtDirection/MusiqueMenu2.wav")
MUSIC_CLASS = "/Game/Audio/Mixes/SC_SF_Music"
tools = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary


def log(text):
    unreal.log_warning("[import_lot14_menu] " + text)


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


pictures = [BACKGROUND] + [os.path.join(HERE, "data", "menu", f) for f in sorted(os.listdir(os.path.join(HERE, "data", "menu")))
                          if f.startswith("T_UI_Map_") and f.endswith(".png")]
for picture in pictures:
    texture = import_file(picture, "/Game/UI/Menu", os.path.splitext(os.path.basename(picture))[0])
    if not isinstance(texture, unreal.Texture2D):
        log("ERROR picture %s: %s" % (picture, texture))
        continue
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("never_stream", True)
    texture.set_editor_property("srgb", True)
    EAL.save_loaded_asset(texture, only_if_is_dirty=False)
    log("picture: %s %dx%d" % (texture.get_path_name(), texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))

if os.path.isfile(MUSIC):
    wave = import_file(MUSIC, "/Game/Audio/Music", "MusiqueMenu2")
    if isinstance(wave, unreal.SoundWave):
        wave.set_editor_property("looping", True)
        sound_class = EAL.load_asset(MUSIC_CLASS)
        if sound_class:
            wave.set_editor_property("sound_class_object", sound_class)
        else:
            log("ERROR sound class %s not found" % MUSIC_CLASS)
        EAL.save_loaded_asset(wave, only_if_is_dirty=False)
        log("music: %s %.1f s, %d channels, class %s" % (wave.get_path_name(), wave.get_editor_property("duration"),
                                                        wave.get_editor_property("num_channels"), wave.get_editor_property("sound_class_object")))
    else:
        log("ERROR music: %s" % wave)
else:
    log("ERROR music source not found: %s (set SF_MENU_MUSIC)" % MUSIC)
