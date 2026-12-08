"""
Strike Force - what a staged package holds, against the licence catalog.

    python Tools/Publish/check_package.py <folder of StrikeForce.exe>

Reads the manifest of the staged files (Manifest_UFSFiles_Win64.txt, every cooked package of the pak and its container)
and Docs/licenses/assets.csv, and counts the assets of each category found in the package. The check fails when an asset
of category 4 (unknown origin) is in it, when the credits text is not staged next to the game, or when the menu map or one
of the five match maps is missing. It also says whether the Visual C++ runtime installer is staged (Shipping packages, -prereqs).
"""
import collections
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAPS = ["MainMenu", "L_QuarryOutpost_R4", "L_Dockside", "L_Varnovo", "L_QuarryOutpost_R3", "Industrial"]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    package = os.path.abspath(sys.argv[1])
    with open(os.path.join(package, "Manifest_UFSFiles_Win64.txt"), encoding="utf-8") as fh:
        staged = {line.split("\t")[0].lower() for line in fh if line.strip()}
    with open(os.path.join(package, "Manifest_NonUFSFiles_Win64.txt"), encoding="utf-8") as fh:
        loose = [line.split("\t")[0] for line in fh if line.strip()]

    found, total, unknown = collections.Counter(), collections.Counter(), []
    with open(os.path.join(ROOT, "Docs", "licenses", "assets.csv"), encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            total[row["category"]] += 1
            if row["path"].lower().replace("content/", "strikeforce/content/", 1) in staged:
                found[row["category"]] += 1
                if row["category"] == "4":
                    unknown.append(row["path"])

    maps = {m: ("strikeforce/content/maps/%s.umap" % m.lower()) in staged for m in MAPS}
    credits = any(p.replace("\\", "/").endswith("Content/Credits/CREDITS.txt") for p in loose)
    redist = os.path.exists(os.path.join(package, "Engine", "Extras", "Redist", "en-us", "vc_redist.x64.exe"))
    result = {
        "package": package,
        "assets_found_per_category": {k: "%d of %d" % (found[k], total[k]) for k in sorted(total)},
        "unknown_origin_in_package": unknown,
        "maps": maps,
        "credits_staged": credits,
        "vc_redist_staged": redist,
        "ok": not unknown and credits and all(maps.values()),
    }
    print(json.dumps(result, indent=1, ensure_ascii=False))
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
