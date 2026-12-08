"""
Strike Force - which published assets stand on their own (editor commandlet).

    powershell -File Tools/Automation/run_commandlet.ps1 -Script "<absolute path>/Tools/Publish/public_closure.py" -Lot Lot25

The public repository holds the assets of category 1 only (Docs/licenses/assets.csv). An asset of category 1 may lean on
an asset that stays out (a material instance on the master material of a pack, a Blueprint child of a template class): in
the public project that dependency is missing and the engine puts its default in its place. This script follows the hard
and soft package dependencies of every asset of category 1 through the asset registry and writes, for each one, whether
everything it needs is published or comes with the engine, and if not the first missing dependencies.

Output: SF_CLOSURE_OUT (default Saved/Lot25/public_closure.json)
"""
import csv
import json
import os

import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
OUT = os.environ.get("SF_CLOSURE_OUT", os.path.join(PROJECT, "Saved", "Lot25", "public_closure.json"))


def log(text):
    unreal.log_warning("[public_closure] " + str(text))


def package_of(path):
    return "/Game/" + path[len("Content/"):].rsplit(".", 1)[0]


def main():
    published = set()
    with open(os.path.join(PROJECT, "Docs", "licenses", "assets.csv"), encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["category"] == "1" and row["path"] != "Content/Publish/PAL_SF_Excluded.uasset":
                published.add(package_of(row["path"]))

    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.search_all_assets(True)
    hard = unreal.AssetRegistryDependencyOptions(include_soft_package_references=False, include_hard_package_references=True,
                                                 include_searchable_names=False, include_soft_management_references=False,
                                                 include_hard_management_references=False)
    soft = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=False,
                                                 include_searchable_names=False, include_soft_management_references=False,
                                                 include_hard_management_references=False)
    deps = {}

    def direct(package):
        if package not in deps:
            h = [str(n) for n in (registry.get_dependencies(package, hard) or [])]
            s = [str(n) for n in (registry.get_dependencies(package, soft) or [])]
            deps[package] = (h, s)
        return deps[package]

    def outside(name):
        # engine content and native classes come with the engine; a /Game package that is not published is missing
        return name.startswith("/Game/") and name not in published

    report = {}
    for package in sorted(published):
        missing_hard, missing_soft = [], []
        seen, stack = {package}, [(package, True)]
        while stack:
            current, through_hard = stack.pop()
            h, s = direct(current)
            for name, is_hard in [(n, True) for n in h] + [(n, False) for n in s]:
                if name in seen:
                    continue
                seen.add(name)
                both_hard = through_hard and is_hard
                if outside(name):
                    (missing_hard if both_hard else missing_soft).append(name)
                    continue
                if name.startswith("/Game/"):
                    stack.append((name, both_hard))
        report[package] = {"self_contained": not missing_hard and not missing_soft, "hard_ok": not missing_hard,
                           "missing_hard": sorted(missing_hard)[:12], "missing_hard_count": len(missing_hard),
                           "missing_soft": sorted(missing_soft)[:12], "missing_soft_count": len(missing_soft)}

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, sort_keys=True)
    whole = sum(1 for r in report.values() if r["self_contained"])
    hard_ok = sum(1 for r in report.values() if r["hard_ok"])
    log("[SF_CLOSURE_DONE] %d published packages, %d stand on their own, %d with all hard dependencies published -> %s"
        % (len(report), whole, hard_ok, OUT))


main()
