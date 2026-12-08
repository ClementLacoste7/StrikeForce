"""
Contact sheets and side by side comparisons of captures.

    python contact_sheet.py sheet <out.jpg> <cols> <tile width> <image> [<image> ...]
    python contact_sheet.py pair <out.jpg> <tile width> <before> <after> [<label before> <label after>]
    python contact_sheet.py pairs <out dir> <tile width> <before dir> <after dir>      (same file names in both folders)

Each tile carries the file name (sheet) or the label (pair) in its top left corner.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont


def font(size):
    try:
        return ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", size)
    except Exception:
        return ImageFont.load_default()


def tile(path, width, label=None):
    im = Image.open(path).convert("RGB")
    h = round(im.height * width / im.width)
    im = im.resize((width, h), Image.LANCZOS)
    text = label if label is not None else os.path.splitext(os.path.basename(path))[0]
    if text:
        d = ImageDraw.Draw(im, "RGBA")
        f = font(max(12, width // 48))
        box = d.textbbox((0, 0), text, font=f)
        d.rectangle([0, 0, box[2] + 12, box[3] + 10], fill=(0, 0, 0, 170))
        d.text((6, 4), text, fill=(255, 255, 255), font=f)
    return im


def sheet(out, cols, width, paths, labels=None):
    tiles = [tile(p, width, labels[i] if labels else None) for i, p in enumerate(paths)]
    rows = (len(tiles) + cols - 1) // cols
    h = max(t.height for t in tiles)
    canvas = Image.new("RGB", (cols * width + (cols - 1) * 4, rows * h + (rows - 1) * 4), (16, 16, 16))
    for i, t in enumerate(tiles):
        canvas.paste(t, ((i % cols) * (width + 4), (i // cols) * (h + 4)))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    canvas.save(out, quality=88)
    print(out, canvas.size)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "sheet":
        sheet(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:])
    elif mode == "pair":
        labels = sys.argv[6:8] if len(sys.argv) >= 8 else ["avant", "apres"]
        sheet(sys.argv[2], 2, int(sys.argv[3]), sys.argv[4:6], labels)
    elif mode == "pairs":
        out_dir, width, before, after = sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
        for name in sorted(os.listdir(before)):
            if os.path.isfile(os.path.join(after, name)):
                sheet(os.path.join(out_dir, os.path.splitext(name)[0] + ".jpg"), 2, width, [os.path.join(before, name), os.path.join(after, name)], ["avant", "apres"])
