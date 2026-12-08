"""
Lot 23: before and after sheets. Each row puts a capture of before (left) beside the same view after (right), with
their labels, scaled to a common width.

    python Tools/Tests/before_after.py <out.jpg> <before_dir> <after_dir> <name> [<name> ...] [--crop x0,y0,x1,y1]
        [--labels "Lot 22,Lot 23"] [--width 960]

A name is the file name of a capture (without .png) found in both folders. --crop cuts the same box out of both
captures (pixels of the captures), to show a detail.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for path in ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def label(im, text):
    draw = ImageDraw.Draw(im)
    f = font(20)
    box = draw.textbbox((0, 0), text, font=f)
    draw.rectangle((0, 0, box[2] + 16, box[3] + 12), fill=(20, 20, 20))
    draw.text((8, 4), text, font=f, fill=(235, 235, 235))


def main():
    args = sys.argv[1:]
    opts = {}
    for key in ("--crop", "--labels", "--width"):
        if key in args:
            i = args.index(key)
            opts[key] = args[i + 1]
            del args[i:i + 2]
    if len(args) < 4:
        print(__doc__)
        return
    out, before_dir, after_dir, names = args[0], args[1], args[2], args[3:]
    crop = [int(v) for v in opts["--crop"].split(",")] if "--crop" in opts else None
    tags = opts.get("--labels", "Lot 22,Lot 23").split(",")
    width = int(opts.get("--width", "960"))
    rows = []
    for name in names:
        pair = []
        for folder, tag in ((before_dir, tags[0]), (after_dir, tags[1])):
            path = os.path.join(folder, name + ".png")
            if not os.path.exists(path):
                print("missing", path)
                return
            im = Image.open(path).convert("RGB")
            if crop:
                im = im.crop(crop)
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
            label(im, "%s  %s" % (tag, name))
            pair.append(im)
        rows.append(pair)
    gap = 6
    height = sum(r[0].height for r in rows) + gap * (len(rows) - 1)
    sheet = Image.new("RGB", (width * 2 + gap, height), (12, 12, 12))
    y = 0
    for left, right in rows:
        sheet.paste(left, (0, y))
        sheet.paste(right, (width + gap, y))
        y += left.height + gap
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sheet.save(out, quality=88)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
