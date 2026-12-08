"""
Lot 23: the sky lit by the lightning, measured on the frames of the probe (lot19_probe.py, part flash, sequence
flash_sky: the view raised to the sky, every frame filmed through a whole flash, at a fixed step of 1/60 s).

    python Tools/Tests/flash_sky.py <probe.json> <shots_dir> [--sheet out.jpg]

For each frame: the light of the flash read in the game (lux), the share of it given to the clouds, and the mean
brightness of the upper third of the frame (the sky). The sky must follow the flash: brighter by more than 8 levels of
255 at the first stroke, darker in the dark tenth of a second between the two strokes, brighter again at the second,
back to where it was when the flash is over, and correlated with the light of the flash over the frames.
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    shots = sys.argv[2]
    seq = data.get("measures", {}).get("flash_sky")
    if not seq:
        print("FAIL no flash_sky sequence in %s" % sys.argv[1])
        return
    rows = []
    for f in seq["frames"]:
        path = os.path.join(shots, f["shot"] + ".png")
        if not os.path.exists(path):
            continue
        a = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
        rows.append((f["t"], f.get("flash_lux", 0.0), f.get("cloud_flash", 0.0), float(a[: a.shape[0] // 3].mean()), f["shot"]))
    if len(rows) < 20:
        print("FAIL only %d frames" % len(rows))
        return
    t0 = next((r[0] for r in rows if r[1] > 0.01), rows[0][0])
    base = float(np.mean([r[3] for r in rows[:4]]))
    for t, lux, cloud, sky, _ in rows:
        print("t %+.3f  flash %.2f lux  clouds %.2f  sky %.1f (%+.1f)" % (t - t0, lux, cloud, sky, sky - base))
    lux = np.array([r[1] for r in rows])
    sky = np.array([r[3] for r in rows])
    corr = float(np.corrcoef(lux, sky)[0, 1]) if lux.std() > 0 and sky.std() > 0 else 0.0
    first = [r[3] for r in rows if 0.0 <= r[0] - t0 <= 0.08]
    gap = [r[3] for r in rows if 0.11 <= r[0] - t0 <= 0.15]
    second = [r[3] for r in rows if 0.17 <= r[0] - t0 <= 0.24]
    after = [r[3] for r in rows if r[0] - t0 >= 0.6]
    checks = [
        ("the sky lights up at the first stroke, more than 8 levels", bool(first) and max(first) - base > 8.0, "%+.1f" % ((max(first) - base) if first else 0)),
        ("it goes darker between the strokes", bool(first and gap) and min(gap) < max(first) - 4.0, "first %.1f, gap %.1f" % (max(first) if first else 0, min(gap) if gap else 0)),
        ("it lights up again at the second stroke", bool(gap and second) and max(second) > min(gap) + 3.0, "gap %.1f, second %.1f" % (min(gap) if gap else 0, max(second) if second else 0)),
        ("it is back to the night after the flash, within 2 levels", bool(after) and abs(np.mean(after) - base) < 2.0, "%+.1f" % ((np.mean(after) - base) if after else 99)),
        ("the sky follows the light of the flash over the frames (correlation over 0.85)", corr > 0.85, "%.3f" % corr),
    ]
    history = [f.get("fog_history") for f in seq["frames"] if f.get("fog_history") is not None]
    if history:
        lit = [f.get("fog_history") for f in seq["frames"] if f.get("flash_lux", 0.0) > 0.01 and f.get("fog_history") is not None]
        checks.append(("the volumetric fog keeps less history during the flash and gets it back after",
                       bool(lit) and max(lit) < history[0] and abs(history[-1] - history[0]) < 1e-4,
                       "before %.2f, during %.2f, after %.2f" % (history[0], max(lit) if lit else -1, history[-1])))
    for name, ok, detail in checks:
        print("%s flash_sky %s | %s" % ("PASS" if ok else "FAIL", name, detail))
    print("flash_sky checks %d of %d" % (sum(1 for c in checks if c[1]), len(checks)))
    if "--sheet" in sys.argv:
        picks = [rows[0]] + [r for r in rows if r[0] - t0 >= 0.0][:16:3]
        tiles = []
        for t, lx, cl, sk, name in picks:
            im = Image.open(os.path.join(shots, name + ".png")).convert("RGB").resize((480, 270))
            ImageDraw.Draw(im).text((8, 250), "t %+.2f s  eclair %.1f lux" % (t - t0, lx), fill=(255, 140, 0))
            tiles.append(im)
        sheet = Image.new("RGB", (480 * 3, 270 * ((len(tiles) + 2) // 3)))
        for i, im in enumerate(tiles):
            sheet.paste(im, ((i % 3) * 480, (i // 3) * 270))
        out = sys.argv[sys.argv.index("--sheet") + 1]
        sheet.save(out, quality=88)
        print("sheet %s" % out)


if __name__ == "__main__":
    main()
