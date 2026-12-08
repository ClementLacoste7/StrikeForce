# Strike Force - prepares the Megascans "Warehouse" textures before their import in Unreal (runs outside Unreal)
#
#   python Tools/AssetSetup/prepare_warehouse_textures.py [names of catalog entries: only these, e.g. FloorLine PaintPeel]
#
# Requires Pillow and numpy. Reads the pack (SF_WAREHOUSE_PACK, default ~/Documents/Warehouse) and writes the
# prepared textures to SF_WAREHOUSE_PREPARED (default ~/Documents/Warehouse_Prepared), outside the project.
# Per asset of warehouse_catalog.py:
#   T_WH_<name>_D    base color, sRGB                                   (decals: PNG with the opacity in alpha)
#   T_WH_<name>_N    normal map, green channel flipped: the pack uses the OpenGL convention, Unreal DirectX
#   T_WH_<name>_ORM  R = ambient occlusion, G = roughness, B = metalness  (linear)
# The 4K sources are reduced to the catalog size (2048 or 1024): enough at 1080p, and far lighter in video memory.
# Missing maps: AO -> white, roughness -> 1 - gloss, metalness -> black.
# Also writes texture_stats.json (size and mean linear luminance of each base color), read by import_warehouse.py.

import json
import os
import sys

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True  # no __pycache__ in the project
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import warehouse_catalog as catalog  # noqa: E402

JPEG_QUALITY = 93


def find_map(folder, kind):
    for file_name in os.listdir(folder):
        stem, ext = os.path.splitext(file_name)
        if ext.lower() in (".jpg", ".jpeg", ".png") and stem.lower().endswith("_" + kind.lower()):
            return os.path.join(folder, file_name)
    return None


def load(path, mode, size, box=None):
    image = Image.open(path)
    if box is None:
        # JPEG draft mode decodes directly at a reduced scale: much faster on 4K sources
        image.draft(mode, size)
    image = image.convert(mode)
    if box is not None:
        image = image.crop(box)
    if image.size != size:
        image = image.resize(size, Image.LANCZOS)
    return image


def target_size(path, size):
    with Image.open(path) as image:
        width, height = image.size
    # keeps the aspect ratio of non square textures (e.g. 8192 x 4096)
    scale = size / float(max(width, height))
    return max(4, int(round(width * scale))), max(4, int(round(height * scale)))


def opacity_crop(source):
    """Bounds (in source pixels) of the visible part of a decal, with a small margin, and the aspect (height / width)."""
    with Image.open(find_map(source, "Opacity")) as image:
        alpha = image.convert("L")
        width, height = alpha.size
        box = alpha.point(lambda value: 255 if value > 8 else 0).getbbox()
    margin = int(0.01 * max(width, height))
    box = (max(0, box[0] - margin), max(0, box[1] - margin), min(width, box[2] + margin), min(height, box[3] + margin))
    return box, (box[3] - box[1]) / float(box[2] - box[0])


def power_of_two_size(aspect, size):
    """Texture size for a cropped decal: power of two sides (mipmaps), the long side at the catalog size."""
    short = size * min(aspect, 1.0 / aspect)
    side = 4
    while side * 2 <= max(short, 4):
        side *= 2
    return (size, side) if aspect <= 1.0 else (side, size)


def save_jpeg(image, path):
    # 4:4:4: no chroma subsampling, the channels of the packed textures stay independent
    image.save(path, "JPEG", quality=JPEG_QUALITY, subsampling=0, optimize=True)


def prepare(entry, decal=False):
    source = os.path.join(catalog.PACK_DIR, entry["id"])
    out_dir = os.path.join(catalog.PREPARED_DIR, entry["name"])
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, "T_WH_" + entry["name"])
    color_path = find_map(source, "Basecolor")
    size = target_size(color_path, entry["size"])
    written = []
    box = None
    if entry.get("crop"):
        box, aspect = opacity_crop(source)
        size = power_of_two_size(aspect, entry["size"])

    color = load(color_path, "RGB", size, box)
    if decal:
        opacity_path = find_map(source, "Opacity")
        rgba = color.copy()
        rgba.putalpha(load(opacity_path, "L", size, box))
        rgba.save(base + "_D.png", "PNG", optimize=True)
        written.append(base + "_D.png")
    else:
        save_jpeg(color, base + "_D.jpg")
        written.append(base + "_D.jpg")

    normal_path = find_map(source, "Normal")
    if normal_path:
        normal = np.asarray(load(normal_path, "RGB", size, box)).copy()
        normal[..., 1] = 255 - normal[..., 1]
        save_jpeg(Image.fromarray(normal), base + "_N.jpg")
        written.append(base + "_N.jpg")

    if not decal:
        ao_path = find_map(source, "AO")
        roughness_path = find_map(source, "Roughness")
        gloss_path = find_map(source, "Gloss")
        metal_path = find_map(source, "Metalness")
        ao = load(ao_path, "L", size) if ao_path else Image.new("L", size, 255)
        if roughness_path:
            roughness = load(roughness_path, "L", size)
        else:
            roughness = Image.fromarray(255 - np.asarray(load(gloss_path, "L", size)))
        metal = load(metal_path, "L", size) if metal_path else Image.new("L", size, 0)
        save_jpeg(Image.merge("RGB", (ao, roughness, metal)), base + "_ORM.jpg")
        written.append(base + "_ORM.jpg")
    return size, written


def mean_linear_luminance(path):
    """Mean luminance of a base color in linear space: the surface material divides by it to repaint the texture."""
    rgb = np.asarray(Image.open(path).convert("RGB").resize((256, 256)), dtype=np.float64) / 255.0
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return float((linear @ np.array([0.2126, 0.7152, 0.0722])).mean())


def main():
    """Arguments: names of catalog entries to prepare (all when none). The stats of the other entries are kept."""
    os.makedirs(catalog.PREPARED_DIR, exist_ok=True)
    only = set(sys.argv[1:])
    total = 0
    stats_path = os.path.join(catalog.PREPARED_DIR, "texture_stats.json")
    stats = json.load(open(stats_path)) if only and os.path.exists(stats_path) else {}
    for group, decal in ((catalog.MESHES, False), (catalog.SURFACES, False), (catalog.DECALS, True)):
        for entry in group:
            if only and entry["name"] not in only:
                continue
            size, written = prepare(entry, decal)
            total += len(written)
            stats[entry["name"]] = {"size": list(size), "mean_luminance": mean_linear_luminance(written[0])}
            if entry.get("crop"):
                # aspect of the visible mark (height / width): the decal is placed with it, the texture is stretched to a power of two
                stats[entry["name"]]["crop_aspect"] = opacity_crop(os.path.join(catalog.PACK_DIR, entry["id"]))[1]
            print("%-22s %-10s %4dx%-4d %s" % (entry["name"], entry["id"], size[0], size[1], " ".join(os.path.basename(p) for p in written)))
    with open(stats_path, "w") as handle:
        json.dump(stats, handle, indent=1)
    print("%d textures written to %s" % (total, catalog.PREPARED_DIR))


if __name__ == "__main__":
    main()
