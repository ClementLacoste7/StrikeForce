# Strike Force - Lot 19: prepares the textures of the Megascans assets kept for Quarry Outpost R4 (runs outside Unreal)
#
#   python Tools/AssetSetup/prepare_lot19_megascan.py
#
# Reads the pack read-only (lot19_megascan_catalog.PACK_DIR) and writes to PREPARED_DIR, outside the project:
#   T_MS_<name>_D    base color (decals: PNG with the opacity in alpha, cropped to the visible mark)
#   T_MS_<name>_N    normal map, green channel flipped (the pack is OpenGL, Unreal DirectX)
#   T_MS_<name>_ORM  R = ambient occlusion, G = roughness, B = metalness
# Same rules as the Warehouse import of Lot 6 (prepare_warehouse_textures.py, whose helpers are reused).
# Also writes texture_stats.json (size, mean linear luminance, decal aspect) for import_lot19_megascan.py.

import json
import os
import sys

import numpy as np
from PIL import Image, ImageFile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lot19_megascan_catalog as catalog  # noqa: E402
import prepare_warehouse_textures as wh  # noqa: E402  (helpers only: its main() runs under __main__)

# optimized JPEG of a busy 2K normal map overflows the default encoder buffer ("broken data stream")
ImageFile.MAXBLOCK = 1 << 26


def color_map(source):
    return wh.find_map(source, "BaseColor") or wh.find_map(source, "Albedo")


def opacity_crop(source):
    with Image.open(wh.find_map(source, "Opacity")) as image:
        alpha = image.convert("L")
        width, height = alpha.size
        box = alpha.point(lambda value: 255 if value > 8 else 0).getbbox()
    margin = int(0.01 * max(width, height))
    box = (max(0, box[0] - margin), max(0, box[1] - margin), min(width, box[2] + margin), min(height, box[3] + margin))
    return box, (box[3] - box[1]) / float(box[2] - box[0])


def prepare(entry, decal=False):
    source = os.path.join(catalog.PACK_DIR, entry["folder"])
    out_dir = os.path.join(catalog.PREPARED_DIR, entry["name"])
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, "T_%s_%s" % (catalog.PREFIX, entry["name"]))
    cpath = color_map(source)
    size = wh.target_size(cpath, entry["size"])
    written = []
    box, aspect = None, 1.0
    if entry.get("crop"):
        box, aspect = opacity_crop(source)
        size = wh.power_of_two_size(aspect, entry["size"])
    color = wh.load(cpath, "RGB", size, box)
    if decal:
        rgba = color.copy()
        rgba.putalpha(wh.load(wh.find_map(source, "Opacity"), "L", size, box))
        rgba.save(base + "_D.png", "PNG", optimize=True)
        written.append(base + "_D.png")
    else:
        wh.save_jpeg(color, base + "_D.jpg")
        written.append(base + "_D.jpg")
    npath = wh.find_map(source, "Normal")
    if npath:
        normal = np.asarray(wh.load(npath, "RGB", size, box)).copy()
        normal[..., 1] = 255 - normal[..., 1]
        wh.save_jpeg(Image.fromarray(normal), base + "_N.jpg")
        written.append(base + "_N.jpg")
    if not decal:
        ao_path = wh.find_map(source, "AO")
        rough_path = wh.find_map(source, "Roughness")
        gloss_path = wh.find_map(source, "Gloss")
        metal_path = wh.find_map(source, "Metalness")
        ao = wh.load(ao_path, "L", size) if ao_path else Image.new("L", size, 255)
        rough = wh.load(rough_path, "L", size) if rough_path else Image.fromarray(255 - np.asarray(wh.load(gloss_path, "L", size)))
        metal = wh.load(metal_path, "L", size) if metal_path else Image.new("L", size, 0)
        wh.save_jpeg(Image.merge("RGB", (ao, rough, metal)), base + "_ORM.jpg")
        written.append(base + "_ORM.jpg")
    return size, written, aspect


def main():
    """Arguments: names to prepare (all when none); the stats of the others are kept."""
    os.makedirs(catalog.PREPARED_DIR, exist_ok=True)
    only = set(sys.argv[1:])
    stats_path = os.path.join(catalog.PREPARED_DIR, "texture_stats.json")
    stats = json.load(open(stats_path)) if only and os.path.exists(stats_path) else {}
    for group, decal in ((catalog.MESHES, False), (catalog.SURFACES, False), (catalog.DECALS, True)):
        for entry in group:
            if only and entry["name"] not in only:
                continue
            for attempt in range(3):
                # a JPEG write failed once on the low memory development PC ("broken data stream"): retried
                try:
                    size, written, aspect = prepare(entry, decal)
                    break
                except OSError as error:
                    print("retry %s: %s" % (entry["name"], error))
            else:
                raise RuntimeError("could not prepare " + entry["name"])
            stats[entry["name"]] = {"size": list(size), "mean_luminance": wh.mean_linear_luminance(written[0]), "aspect": aspect}
            print("%-18s %-10s %4dx%-4d %s" % (entry["name"], entry["id"], size[0], size[1], " ".join(os.path.basename(p) for p in written)))
    with open(stats_path, "w") as handle:
        json.dump(stats, handle, indent=1)
    print("prepared in %s" % catalog.PREPARED_DIR)


if __name__ == "__main__":
    main()
