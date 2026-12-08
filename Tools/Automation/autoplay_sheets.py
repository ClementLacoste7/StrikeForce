# Strike Force - Lot 22: lays the screenshots of a match played by the automatic player out as contact sheets, each tile
# carrying its time in the match. The screenshots (Saved/AutoPlay/<tag>/s_0000.png, one every few seconds) are large:
# with --delete they are removed once the sheets are written (the probe makes them again).
# Usage: python autoplay_sheets.py <folder of screenshots> <output prefix> [--interval 2] [--every 1] [--columns 5] [--rows 4]
#        [--width 384] [--delete]
import argparse
import glob
import os

from PIL import Image, ImageDraw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("prefix")
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--every", type=int, default=1)
    parser.add_argument("--columns", type=int, default=5)
    parser.add_argument("--rows", type=int, default=4)
    parser.add_argument("--width", type=int, default=384)
    parser.add_argument("--delete", action="store_true")
    args = parser.parse_args()

    files = sorted(glob.glob(os.path.join(args.folder, "s_*.png")))
    picked = files[::max(args.every, 1)]
    per_sheet = args.columns * args.rows
    os.makedirs(os.path.dirname(os.path.abspath(args.prefix)), exist_ok=True)
    sheets = 0
    for first in range(0, len(picked), per_sheet):
        group = picked[first:first + per_sheet]
        tiles = []
        for path in group:
            index = int(os.path.basename(path)[2:6])
            image = Image.open(path).convert("RGB")
            height = round(image.height * args.width / image.width)
            image = image.resize((args.width, height), Image.LANCZOS)
            seconds = index * args.interval
            label = "%d:%02d" % (seconds // 60, seconds % 60)
            draw = ImageDraw.Draw(image)
            draw.rectangle((0, 0, 44, 14), fill=(0, 0, 0))
            draw.text((3, 1), label, fill=(255, 255, 255))
            tiles.append(image)
        if not tiles:
            continue
        tile_h = tiles[0].height
        sheet = Image.new("RGB", (args.columns * args.width + (args.columns + 1) * 2, args.rows * tile_h + (args.rows + 1) * 2), (16, 16, 16))
        for k, tile in enumerate(tiles):
            sheet.paste(tile, (2 + (k % args.columns) * (args.width + 2), 2 + (k // args.columns) * (tile_h + 2)))
        out = "%s_%02d.jpg" % (args.prefix, sheets)
        sheet.save(out, quality=86)
        sheets += 1
        print(out, sheet.size)
    print("%d screenshots, %d on %d sheets" % (len(files), len(picked), sheets))
    if args.delete:
        for path in files:
            os.remove(path)
        print("screenshots removed")


if __name__ == "__main__":
    main()
