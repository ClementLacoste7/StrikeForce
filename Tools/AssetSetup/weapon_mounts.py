# Strike Force - Lot 22: reads the silhouettes of the weapons (Tools/AssetSetup/measure_lot22_weapons.py) and finds where
# the attachments go on each of them: the sight on the flattest stretch of the top near the rear sight, the grip under the
# handguard between the magazine and the muzzle. Writes mounts.json (read by setup_lot22_weapons.py) and, for each weapon,
# its side picture with the places drawn on it, to be checked by eye.
#
# All lengths in cm. Along: distance along the barrel from the rear sight (positive toward the muzzle). Height: above the
# sight line. A place can be forced in OVERRIDES when the automatic one is wrong.
# Usage: python weapon_mounts.py <folder of the measures>
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

# weapon: {"sight": (along, height or None), "grip": (along, height or None)}; None keeps the height read on the silhouette
OVERRIDES = {
    # read on the graduated pictures: the sight on the top rail or the receiver cover, the grip under the handguard
    "Rifle": {"sight": (6.0, -2.7), "grip": (27.0, -14.2)},
    # the two Kalashnikovs carry the sight on the handguard, ahead of the rear sight: on the receiver cover the eye came
    # behind the receiver and its rear end filled the view
    "AK47": {"sight": (13.0, -0.95), "grip": (15.0, -7.4)},
    "AKS": {"sight": (13.0, -0.95), "grip": (12.0, -8.2)},
    "SMG": {"sight": (12.0, -0.7), "grip": (26.5, -12.6)},
    "SR96": {"grip": (62.0, -5.3)},
}


def profile(mask, cmpp):
    """Top and bottom of the silhouette for each column, in cm from the middle of the picture (None where empty)"""
    h, w = mask.shape
    tops, bottoms = np.full(w, np.nan), np.full(w, np.nan)
    cols = np.where(mask.any(axis=0))[0]
    for x in cols:
        rows = np.where(mask[:, x])[0]
        tops[x] = (h / 2.0 - rows[0]) * cmpp
        bottoms[x] = (h / 2.0 - rows[-1]) * cmpp
    return tops, bottoms


def main():
    folder = sys.argv[1]
    data = json.load(open(os.path.join(folder, "measure.json"), encoding="utf-8"))
    out = {}
    for info in data:
        name = info["name"]
        if "sight_rear_world" not in info or "side_mask" not in info:
            continue
        cmpp = info["cm_per_pixel"]
        center = np.array(info["picture_center_world"])
        axis, up, side = np.array(info["axis_world"]), np.array(info["up_world"]), np.array(info["side_world"])
        mask = np.asarray(Image.open(os.path.join(folder, info["side_mask"])).convert("L")) > 60
        tops, bottoms = profile(mask, cmpp)
        w = mask.shape[1]

        def column(along_from_center):
            return int(round(w / 2.0 + along_from_center / cmpp))

        rear = np.array(info["sight_rear_world"]) - center
        s_rear, h_rear = float(rear @ axis), float(rear @ up)
        muzzle = np.array(info.get("muzzle_world", info["sight_front_world"])) - center
        s_muzzle, h_muzzle = float(muzzle @ axis), float(muzzle @ up)
        filled = np.where(~np.isnan(tops))[0]
        s_back, s_front = (filled[0] - w / 2.0) * cmpp, (filled[-1] - w / 2.0) * cmpp

        # sight: the flattest 5 cm of the top between 14 cm behind the rear sight and 16 cm in front, the rear sight
        # itself left out (2 cm on each side of it)
        best = None
        span = int(round(5.0 / cmpp))
        for s in np.arange(max(s_rear - 14.0, s_back + 1.0), min(s_rear + 16.0, s_front - 6.0), 0.5):
            if abs((s + 2.5) - s_rear) < 4.5:
                continue
            x0 = column(s)
            piece = tops[x0:x0 + span]
            if len(piece) < span or np.isnan(piece).any():
                continue
            flat = float(np.max(piece) - np.min(piece))
            # flat first, then high (the top of the receiver, not a step under it), then near the rear sight
            score = flat * 3.0 - (float(np.median(piece)) - h_rear) * 0.3 + abs((s + 2.5) - s_rear) * 0.05
            if best is None or score < best[0]:
                best = (score, s + 2.5, float(np.max(piece)), flat)
        sight = {"along": round(best[1] - s_rear, 2), "height": round(best[2] - h_rear, 2), "flatness": round(best[3], 2)} if best else None

        # grip: under the handguard, between 30 and 9 cm behind the muzzle, where the underside is highest and flat
        best = None
        span = int(round(4.0 / cmpp))
        for s in np.arange(max(s_muzzle - 30.0, s_rear + 4.0), s_muzzle - 9.0, 0.5):
            x0 = column(s)
            piece = bottoms[x0:x0 + span]
            if len(piece) < span or np.isnan(piece).any():
                continue
            flat = float(np.max(piece) - np.min(piece))
            score = flat * 3.0 - float(np.median(piece)) * 0.5
            if best is None or score < best[0]:
                best = (score, s + 2.0, float(np.min(piece)), flat)
        grip = {"along": round(best[1] - s_rear, 2), "height": round(best[2] - h_rear, 2), "flatness": round(best[3], 2)} if best else None

        forced = OVERRIDES.get(name, {})
        if name == "SR96":
            sight = None
        if "sight" in forced:
            sight = {"along": forced["sight"][0], "height": forced["sight"][1] if forced["sight"][1] is not None else (sight or {}).get("height", 0.0), "forced": True}
        if "grip" in forced:
            grip = {"along": forced["grip"][0], "height": forced["grip"][1] if forced["grip"][1] is not None else (grip or {}).get("height", -6.0), "forced": True}

        def world(place):
            s, h = s_rear + place["along"], h_rear + place["height"]
            return [round(float(v), 3) for v in (center + axis * s + up * h + side * float(rear @ side))]

        entry = {"length": round(float(s_front - s_back), 1), "rear_sight_from_back": round(float(s_rear - s_back), 1), "muzzle_from_rear_sight": round(s_muzzle - s_rear, 1),
                 "muzzle_height": round(h_muzzle - h_rear, 2), "axis_world": info["axis_world"], "up_world": info["up_world"], "mesh_to_world": info["mesh_to_world"],
                 "sight": sight, "grip": grip}
        if sight:
            entry["sight_world"] = world(sight)
        if grip:
            entry["grip_world"] = world(grip)
        out[name] = entry

        # the places drawn on the side picture
        # the picture, brightened: the weapons are dark
        picture = Image.open(os.path.join(folder, info["side_color"])).convert("RGB")
        picture = Image.fromarray(np.clip(np.asarray(picture).astype(np.float32) * 5.0 + 18.0 * (np.asarray(picture).max(axis=2, keepdims=True) > 0), 0, 255).astype(np.uint8))
        draw = ImageDraw.Draw(picture)
        hh = picture.height

        def px(s, h):
            return (w / 2.0 + s / cmpp, hh / 2.0 - h / cmpp)

        # graduations every 5 cm: along the barrel from the rear sight (labelled), and above and under the sight line
        for k in range(-12, 28):
            s = s_rear + k * 5.0
            if s_back - 6.0 < s < s_front + 22.0:
                a, b = px(s, h_rear + 14.0), px(s, h_rear - 26.0)
                draw.line([a, b], fill=(70, 70, 70) if k % 2 else (120, 120, 120), width=1)
                if k % 2 == 0:
                    draw.text((a[0] + 2, a[1] - 12), str(k * 5), fill=(200, 200, 200))
        for k in range(-5, 3):
            a, b = px(s_back - 4.0, h_rear + k * 5.0), px(s_front + 20.0, h_rear + k * 5.0)
            draw.line([a, b], fill=(70, 70, 70), width=1)
            draw.text((a[0] + 2, a[1] - 11), str(k * 5), fill=(200, 200, 200))
        draw.line([px(s_back, h_rear), px(s_front + 6.0, h_rear)], fill=(255, 220, 0), width=1)
        x, y = px(s_rear, h_rear)
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), outline=(255, 220, 0), width=2)
        x, y = px(s_muzzle, h_muzzle)
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), outline=(0, 255, 0), width=2)
        if sight:
            a, b = px(s_rear + sight["along"] - 2.4, h_rear + sight["height"] + 4.2), px(s_rear + sight["along"] + 2.4, h_rear + sight["height"])
            draw.rectangle((a[0], a[1], b[0], b[1]), outline=(255, 40, 40), width=2)
        if grip:
            a, b = px(s_rear + grip["along"] - 1.8, h_rear + grip["height"]), px(s_rear + grip["along"] + 1.8, h_rear + grip["height"] - 10.4)
            draw.rectangle((a[0], a[1], b[0], b[1]), outline=(60, 140, 255), width=2)
        a, b = px(s_muzzle, h_muzzle + 1.85), px(s_muzzle + 17.5, h_muzzle - 1.85)
        draw.rectangle((a[0], a[1], b[0], b[1]), outline=(0, 255, 0), width=1)
        box = (max(int(px(s_back - 4, 0)[0]), 0), 0, min(int(px(s_front + 22, 0)[0]), picture.width), picture.height)
        rows = np.where(mask.any(axis=1))[0]
        box = (box[0], max(int(rows[0]) - 90, 0), box[2], min(int(rows[-1]) + 150, picture.height))
        cropped = picture.crop(box)
        cropped = cropped.resize((cropped.width * 2, cropped.height * 2), Image.LANCZOS)
        cropped.save(os.path.join(folder, name + "_mounts.jpg"), quality=90)
        print("%-7s length %.1f cm, muzzle %.1f cm ahead of the rear sight; sight %s; grip %s" % (name, entry["length"], entry["muzzle_from_rear_sight"], sight, grip))
    json.dump(out, open(os.path.join(folder, "mounts.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
