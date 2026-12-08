"""
Strike Force - neutral source paths in the import data of assets (full editor).

    powershell -File Tools/Automation/run_editor.ps1 -Script "<absolute path>/Tools/Publish/clean_import_paths.py" -Lot Lot25

(in the full editor: a font face cannot be loaded by a commandlet, Slate is not there)

SF_CLEAN_IN = JSON list of asset files (Content/...uasset) whose import data points into a user or temporary folder
(written by the scan of Tools/Publish/make_public_repo.py). The source path kept by the asset is only a reminder of the file
it was imported from: it is set to the folder of the repository that holds the recipe of the asset (Tools/Audio for the
sounds, the font folder of the engine for Roboto). The asset itself is not changed.
"""
import json
import os

import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
ENGINE = unreal.Paths.convert_relative_path_to_full(unreal.Paths.engine_dir())
SOURCE = os.environ.get("SF_CLEAN_IN", os.path.join(PROJECT, "Saved", "Lot25", "import_paths_to_clean.json"))
eal = unreal.EditorAssetLibrary

ROBOTO = {"FF_Roboto_Black": "Roboto-Black.ttf", "FF_Roboto_Bold": "Roboto-Bold.ttf", "FF_Roboto_BoldCondensed": "Roboto-BoldCondensed.ttf",
          "FF_Roboto_Light": "Roboto-Light.ttf", "FF_Roboto_Medium": "Roboto-Medium.ttf", "FF_Roboto_Regular": "Roboto-Regular.ttf"}


def log(text):
    unreal.log_warning("[clean_import_paths] " + str(text))


def main():
    files = json.load(open(SOURCE, encoding="utf-8"))
    done = 0
    for file in files:
        package = "/Game/" + file[len("Content/"):-len(".uasset")]
        asset = eal.load_asset(package)
        if not asset:
            log("ERROR not loaded %s" % package)
            continue
        name = package.rsplit("/", 1)[1]
        if isinstance(asset, unreal.FontFace):
            target = os.path.join(ENGINE, "Content", "Slate", "Fonts", ROBOTO.get(name, "Roboto-Regular.ttf")).replace("\\", "/")
            asset.set_editor_property("source_filename", target)
        else:
            data = asset.get_editor_property("asset_import_data")
            if not data:
                log("ERROR no import data on %s" % package)
                continue
            target = os.path.join(PROJECT, "Tools", "Audio", "sources", name + ".wav").replace("\\", "/")
            data.scripted_add_filename(target, 0, "")
        eal.save_loaded_asset(asset, False)
        done += 1
        log("%s -> %s" % (package, target))
    log("[SF_CLEAN_DONE] %d of %d assets" % (done, len(files)))


try:
    main()
finally:
    if os.environ.get("SF_QUIT_EDITOR") == "1":
        unreal.SystemLibrary.quit_editor()
