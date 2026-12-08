"""
Lot 23: the fall of the rain measured in a packaged game, without the editor and its probe.

    python Tools/Tests/package_rain.py <frames_dir> <out_dir> [--first 0] [--count 0] [--box x0,y0,x1,y1]

The frames are screenshots of every frame of the automatic player standing still (?AutoPlay?AutoIdle?AutoShots=0.01),
the game launched with -UseFixedTimeStep -FPS=60 (run_package.ps1 -Extra), so that a frame is 1/60 s of game time
however slowly the screenshots go. With the camera still, the background is the median of the frames; what is left in
each frame is the rain (and what moves in the scene). The heads of the drops are paired from one frame to the next
(motion_analyze.vote_shift, no direction preferred), and the shift of most drops is the fall seen on the screen.

Prints the shift of each pair of frames (px per frame, y positive downward), the share of pairs where the rain goes down,
and writes a sheet of six consecutive frames of rain alone with the measured shift drawn. --box: the part of the frames
where the rain is seen against the background (a still view may face a lit wall, where the drops hardly show and the
flicker of the anti-aliasing on its texture outvotes them).
"""
import glob
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motion_analyze import drop_heads, load_gray, vote_shift  # noqa: E402


def still_runs(frames, limit=0.012):
    """Runs of consecutive frames where the view does not move: the low part of the change between two frames (the
    rain changes a few pixels, a turn of the camera changes most of them)"""
    runs, start = [], 0
    for k in range(1, len(frames)):
        change = float(np.percentile(np.abs(frames[k] - frames[k - 1]), 60.0))
        if change > limit:
            if k - start >= 8:
                runs.append((start, k))
            start = k
    if len(frames) - start >= 8:
        runs.append((start, len(frames)))
    return runs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    shots, out = sys.argv[1], sys.argv[2]
    first = int(sys.argv[sys.argv.index("--first") + 1]) if "--first" in sys.argv else 0
    count = int(sys.argv[sys.argv.index("--count") + 1]) if "--count" in sys.argv else 0
    box = [int(v) for v in sys.argv[sys.argv.index("--box") + 1].split(",")] if "--box" in sys.argv else None
    os.makedirs(out, exist_ok=True)
    paths = sorted(glob.glob(os.path.join(shots, "s_*.png")))[first:]
    if count:
        paths = paths[:count]
    frames, images = [], []
    for p in paths:
        g, img = load_gray(p)
        if box:
            g, img = g[box[1]:box[3], box[0]:box[2]], img.crop(box)
        frames.append(g)
        images.append(img)
    runs = still_runs(frames)
    print("%d frames, still runs %s" % (len(frames), runs))
    if not runs:
        print("FAIL no run of still frames")
        return
    a, b = max(runs, key=lambda r: r[1] - r[0])
    run = np.stack(frames[a:b])
    background = np.median(run, axis=0)
    # what stays lit in most frames is not a drop (leftovers of the background, lights): cleared, as motion_analyze does
    diffs = run - background
    lasting = np.percentile(np.abs(diffs), 20.0, axis=0) > 0.01
    from scipy import ndimage
    lasting = ndimage.binary_dilation(lasting, iterations=2)
    diffs[:, lasting] = 0.0
    heads = [drop_heads(np.clip(d, 0.0, None)) for d in diffs]
    shifts = []
    still_heads, all_heads = 0, 0
    for k in range(len(heads) - 1):
        h0, h1 = heads[k], heads[k + 1]
        # a point lit at the same pixel in both frames is not a falling drop (a line of the interface, a lamp): left out
        # of the vote, and counted, since a frozen rain would be all of them
        if len(h0) and len(h1):
            gap = np.hypot(h0[:, None, 0] - h1[None, :, 0], h0[:, None, 1] - h1[None, :, 1])
            still0 = gap.min(axis=1) <= 1.0
            still1 = gap.min(axis=0) <= 1.0
            still_heads += int(still0.sum())
            all_heads += len(h0)
            h0, h1 = h0[~still0], h1[~still1]
        s, strength, n = vote_shift(h0, h1)
        if s is not None and strength > 3.0:
            shifts.append((a + k, float(s[0]), float(s[1]), strength, n))
    if not shifts:
        print("FAIL no shift found")
        return
    dx = np.array([s[1] for s in shifts])
    dy = np.array([s[2] for s in shifts])
    down = int((dy > 0.5).sum())
    angle = np.degrees(np.arctan2(dx, dy))
    print("pairs measured %d of %d, rain going down in %d (%.0f %%), heads still from one frame to the next %.0f %%" %
          (len(shifts), len(heads) - 1, down, 100.0 * down / len(shifts), 100.0 * still_heads / max(1, all_heads)))
    print("median shift dx %.1f dy %.1f px per frame, median angle from the vertical %.0f degrees, heads per frame %d" %
          (float(np.median(dx)), float(np.median(dy)), float(np.median(angle)), int(np.median([len(h) for h in heads]))))
    for k, x, y, strength, n in shifts[:12]:
        print("  frame %d to %d: dx %.1f dy %.1f (strength %.1f, %d drops)" % (k, k + 1, x, y, strength, n))
    # sheet: six consecutive frames of rain alone, a crop of the upper middle, the median shift drawn as an arrow
    w, h = images[0].size
    crop = (0, 0, w, h) if box else (w // 2 - 240, h // 4 - 135, w // 2 + 240, h // 4 + 135)
    # the first tile is the scene itself, then five frames of rain alone with the measured shift (twice as long) drawn
    tiles = [images[a].crop(crop)]
    for k in range(a, min(a + 5, b)):
        d = np.clip(np.abs(diffs[k - a]) * 6.0, 0.0, 1.0)
        tile = Image.fromarray((d * 255).astype(np.uint8)).convert("RGB").crop(crop)
        draw = ImageDraw.Draw(tile)
        cx, cy = tile.size[0] * 0.6, 12
        draw.line((cx, cy, cx + float(np.median(dx)) * 2, cy + float(np.median(dy)) * 2), fill=(255, 140, 0), width=3)
        draw.text((6, tile.size[1] - 16), "image %d" % (first + k), fill=(255, 140, 0))
        tiles.append(tile)
    sheet = Image.new("RGB", (tiles[0].size[0] * 3, tiles[0].size[1] * 2))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 3) * t.size[0], (i // 3) * t.size[1]))
    sheet.save(os.path.join(out, "rain_frames.jpg"), quality=88)
    images[a].crop(crop).save(os.path.join(out, "scene.jpg"), quality=88)
    print("sheet %s" % os.path.join(out, "rain_frames.jpg"))


if __name__ == "__main__":
    main()
