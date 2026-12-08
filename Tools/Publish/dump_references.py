"""
Strike Force - referencers and dependencies of a list of assets, from the Asset Registry (editor commandlet).

    UnrealEditor-Cmd StrikeForce.uproject -run=pythonscript -script="Tools/Publish/dump_references.py"
    with SF_REFS_IN = text file of package paths (one per line, /Game/...) and SF_REFS_OUT = JSON file to write.

For every package of the list it writes its referencers and its dependencies (hard and soft), so the cues, Blueprints
and data that play or show an asset of doubtful origin can be found before it is replaced.
"""
import json
import os

import unreal

registry = unreal.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(True)

source = os.environ.get("SF_REFS_IN")
target = os.environ.get("SF_REFS_OUT")
packages = [line.strip() for line in open(source, encoding="utf-8") if line.strip()]

options = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True,
                                                include_searchable_names=False, include_soft_management_references=False,
                                                include_hard_management_references=False)
result = {}
for package in packages:
    referencers = registry.get_referencers(package, options) or []
    dependencies = registry.get_dependencies(package, options) or []
    result[package] = {"referencers": sorted(str(r) for r in referencers if str(r) != package),
                       "dependencies": sorted(str(d) for d in dependencies if str(d).startswith("/Game"))}
with open(target, "w", encoding="utf-8") as fh:
    json.dump(result, fh, indent=1)
unreal.log("[Refs] %d packages written to %s" % (len(result), target))
