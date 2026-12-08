"""
Lot 12: read only check of the visual overhaul assets. Writes Saved/Lot12/assets_check.json:
- broken references (package dependencies that don't exist) of the Industrial map, of the two character Blueprints and of
  every asset under /Game/Characters/Operators and /Game/Environment/Warehouse/MaterialInstances/Decals;
- size of the decal textures added by Lot 12;
- actors of the map by tag (SF_IndustrialVisual for this lot) and light count.

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/check_lot12_assets.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
"""
import json
import os
import unreal

EAL = unreal.EditorAssetLibrary
registry = unreal.AssetRegistryHelpers.get_asset_registry()
out = {"broken": [], "checked_packages": 0}

packages = ["/Game/Maps/Industrial", "/Game/Variant_Shooter/Blueprints/BP_ShooterCharacter", "/Game/Variant_Shooter/Blueprints/AI/BP_ShooterNPC"]
for root in ("/Game/Characters/Operators", "/Game/Environment/Warehouse/MaterialInstances/Decals"):
    packages += [p.split(".")[0] for p in EAL.list_assets(root, recursive=True, include_folder=False)]
options = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
for package in packages:
    for dependency in registry.get_dependencies(package, options) or []:
        dependency = str(dependency)
        if dependency.startswith("/Game/") and not EAL.does_asset_exist(dependency) and not registry.get_assets_by_package_name(dependency):
            out["broken"].append([package, dependency])
out["checked_packages"] = len(packages)

textures = []
for name in ("RustPlate_A", "RustPlate_B", "RustPlate_C", "RustPlate_D", "PaintPeel", "FloorLine", "Stencil_0", "Stencil_4", "Stencil_5"):
    for suffix in ("D", "N"):
        texture = EAL.load_asset("/Game/Environment/Warehouse/Textures/Decals/T_WH_%s_%s" % (name, suffix))
        if texture:
            textures.append([texture.get_name(), texture.blueprint_get_size_x(), texture.blueprint_get_size_y()])
out["lot12_decal_textures"] = textures

world = unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Industrial")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
tags = {}
for actor in actors:
    for tag in actor.tags:
        tag = str(tag)
        if tag.startswith("SF_") and not tag.startswith("SF_ArtOrig"):
            tags[tag] = tags.get(tag, 0) + 1
out["actor_count"] = len(actors)
out["tags"] = tags
lights = [c for a in actors for c in a.get_components_by_class(unreal.LightComponent)]
out["lights"] = [len(lights), sum(1 for c in lights if c.get_editor_property("cast_shadows"))]
out["decal_actors"] = sum(1 for a in actors if isinstance(a, unreal.DecalActor))

folder = unreal.Paths.project_saved_dir() + "Lot12"
os.makedirs(folder, exist_ok=True)
json.dump(out, open(folder + "/assets_check.json", "w"), indent=1)
unreal.log_warning("[check_lot12_assets] %d packages, %d broken references, %d actors, lights %s, decals %d"
                   % (len(packages), len(out["broken"]), len(actors), out["lights"], out["decal_actors"]))
