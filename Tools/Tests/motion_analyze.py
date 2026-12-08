"""
Lot 23: measures of what moves, from the frame sequences of the motion part of Tools/Tests/lot19_probe.py.

    python Tools/Tests/motion_analyze.py <probe json> <shots folder> <output folder> [--sheets <folder for the sheets>]

Rain sequences: each frame with the rain is followed by the same view without it, the difference is the rain alone.
Its pattern is followed from one frame to the next by phase correlation in windows spread over the screen, and one drop
is followed by template matching. The shift found is compared with the shift expected from the time between the frames,
the view, and the velocity of the drops given by the weather actor: a point of the shell seen in the middle of the window
moves along the axis of the shell, downward, at the speed of the drops.

Splash sequences: the radius of the ring around the point of the splash, frame after frame.

Writes <output>/motion_analysis.json with the measures and the checks, and the sheets (strips of frames and GIF).
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


# ------------------------------------------------------------------------------------------------------- the camera
class Camera:
    """The view of a frame: location, rotation (pitch, yaw, roll in degrees), horizontal field of view, image size"""

    def __init__(self, row, width, height):
        self.c = np.array(row["cam"], dtype=float)
        pitch, yaw = math.radians(row["rot"][0]), math.radians(row["rot"][1])
        self.f_ = np.array([math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch)])
        self.r = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
        self.u = np.array([-math.sin(pitch) * math.cos(yaw), -math.sin(pitch) * math.sin(yaw), math.cos(pitch)])
        self.w, self.h = width, height
        self.focal = (width * 0.5) / math.tan(math.radians(row["fov"]) * 0.5)

    def project(self, p):
        d = np.asarray(p, dtype=float) - self.c
        z = d @ self.f_
        if z <= 1.0:
            return None
        return np.array([self.w * 0.5 + self.focal * (d @ self.r) / z, self.h * 0.5 - self.focal * (d @ self.u) / z])

    def ray(self, px, py):
        d = self.f_ + ((px - self.w * 0.5) / self.focal) * self.r + ((self.h * 0.5 - py) / self.focal) * self.u
        return d / np.linalg.norm(d)

    def depth(self, p):
        return (np.asarray(p, dtype=float) - self.c) @ self.f_


def cylinder_hit(origin, direction, center, axis, radius, half):
    """Where a ray from inside a cylinder (axis through center) meets its wall, None above or below it"""
    w0 = origin - center
    d_perp = direction - (direction @ axis) * axis
    w_perp = w0 - (w0 @ axis) * axis
    a = d_perp @ d_perp
    if a < 1e-9:
        return None
    b = 2.0 * (w_perp @ d_perp)
    c = w_perp @ w_perp - radius * radius
    disc = b * b - 4.0 * a * c
    if disc < 0:
        return None
    t = (-b + math.sqrt(disc)) / (2.0 * a)
    if t <= 0:
        return None
    p = origin + t * direction
    if abs((p - center) @ axis) > half:
        return None
    return p


# ------------------------------------------------------------------------------------------------------- the images
def load_gray(path):
    img = Image.open(path).convert("RGB")
    a = np.asarray(img, dtype=np.float32) / 255.0
    return a @ np.array([0.299, 0.587, 0.114], dtype=np.float32), img


_hann = {}


def hann(n):
    if n not in _hann:
        h = np.hanning(n).astype(np.float32)
        _hann[n] = np.outer(h, h)
    return _hann[n]


def phase_shift(a, b):
    """Shift (dx, dy) in pixels that takes window a to window b, and the height of the correlation peak"""
    n = a.shape[0]
    win = hann(n)
    fa = np.fft.fft2((a - a.mean()) * win)
    fb = np.fft.fft2((b - b.mean()) * win)
    cross = fb * np.conj(fa)
    cross /= np.abs(cross) + 1e-9
    r = np.fft.ifft2(cross).real
    iy, ix = np.unravel_index(np.argmax(r), r.shape)
    peak = float(r[iy, ix])

    def sub(cm, c0, cp):
        den = cm - 2.0 * c0 + cp
        return 0.0 if abs(den) < 1e-12 else 0.5 * (cm - cp) / den

    dx = ix + sub(r[iy, (ix - 1) % n], r[iy, ix], r[iy, (ix + 1) % n])
    dy = iy + sub(r[(iy - 1) % n, ix], r[iy, ix], r[(iy + 1) % n, ix])
    if dx > n / 2:
        dx -= n
    if dy > n / 2:
        dy -= n
    return np.array([dx, dy]), peak


def self_test():
    rng = np.random.default_rng(3)
    base = rng.random((300, 300)).astype(np.float32)
    a = base[50:178, 50:178]
    b = base[50 - 7:178 - 7, 50 - 3:178 - 3]  # the content moves 3 px right, 7 px down
    s, _ = phase_shift(a, b)
    assert abs(s[0] - 3) < 0.3 and abs(s[1] - 7) < 0.3, s


def drop_heads(diff, count=1500, threshold=None):
    """Heads of the drops in a frame of rain alone: the brightest points of the streaks (their head is their bright end),
    kept 7 px apart at least"""
    from scipy import ndimage
    a = ndimage.gaussian_filter(np.abs(diff), 1.0)
    peak = (a == ndimage.maximum_filter(a, size=15))
    if threshold is None:
        threshold = max(0.012, float(np.percentile(a, 99.0)))
    ys, xs = np.nonzero(peak & (a > threshold))
    order = np.argsort(a[ys, xs])[::-1][:count]
    return np.stack([xs[order], ys[order]], axis=1).astype(float)


def vote_shift(h0, h1, radius=110.0):
    """Shift of a field of drops from one frame to the next: every head of the first frame is paired with every head of the
    second within the radius, the shifts are counted on a grid and the most voted one wins (the same shift for many drops
    stands out of the random pairs; no direction is preferred)"""
    if len(h0) < 5 or len(h1) < 5:
        return None, 0.0, 0
    d = h1[None, :, :] - h0[:, None, :]
    d = d.reshape(-1, 2)
    d = d[np.hypot(d[:, 0], d[:, 1]) < radius]
    if len(d) < 10:
        return None, 0.0, 0
    from scipy import ndimage
    bins = int(radius) + 1
    hist, ex, ey = np.histogram2d(d[:, 0], d[:, 1], bins=bins, range=[[-radius, radius], [-radius, radius]])
    hist = ndimage.gaussian_filter(hist, 1.2)
    ix, iy = np.unravel_index(np.argmax(hist), hist.shape)
    strength = float(hist[ix, iy] / (hist.mean() + 1e-9))
    near = (np.abs(d[:, 0] - (ex[ix] + ex[ix + 1]) / 2) < 3) & (np.abs(d[:, 1] - (ey[iy] + ey[iy + 1]) / 2) < 3)
    if near.sum() < 3:
        return None, strength, int(near.sum())
    return d[near].mean(axis=0), strength, int(near.sum())


def track_template(frames, start, size=13, search=70):
    """Follows the patch around start through the frames (normalized cross correlation, searched the same in every
    direction). Returns the positions"""
    pos = [np.array(start, dtype=float)]
    for k in range(1, len(frames)):
        x, y = int(round(pos[-1][0])), int(round(pos[-1][1]))
        prev = frames[k - 1]
        cur = frames[k]
        h, w = cur.shape
        if not (size + search <= x < w - size - search and size + search <= y < h - size - search):
            break
        t = prev[y - size:y + size + 1, x - size:x + size + 1]
        t = (t - t.mean()) / (t.std() + 1e-6)
        region = cur[y - size - search:y + size + search + 1, x - size - search:x + size + search + 1]
        views = np.lib.stride_tricks.sliding_window_view(region, t.shape)
        mean = views.mean(axis=(2, 3))
        std = views.std(axis=(2, 3)) + 1e-6
        score = ((views - mean[..., None, None]) * t).mean(axis=(2, 3)) / std
        iy, ix = np.unravel_index(np.argmax(score), score.shape)
        pos.append(np.array([x - search + ix, y - search + iy], dtype=float))
    return pos


# ------------------------------------------------------------------------------------------------------- the rain
def analyze_rain(seq, shots, sheets, tag):
    on = [f for f in seq["frames"] if f.get("on")]
    off = [f for f in seq["frames"] if f.get("on") is False]
    background = [f for f in off if f.get("background")]
    pairs = []
    for f_on in on:
        # each frame with its own frame without the rain, or the one taken before the sequence (still view)
        match = background or [g for g in off if g["shot"] == f_on["shot"].replace("_on", "_off")]
        if match and os.path.exists(os.path.join(shots, f_on["shot"] + ".png")) and os.path.exists(os.path.join(shots, match[0]["shot"] + ".png")):
            pairs.append((f_on, match[0]))
    if len(pairs) < 3:
        return {"name": seq["name"], "error": "only %d frames with their background" % len(pairs)}
    diffs, colors = [], []
    if background:
        # still view with the shells left on: the background is the median of the frames (the rain moves through it,
        # the rest stays, the state of the temporal anti aliasing included)
        grays = []
        for f_on, _ in pairs:
            a, img = load_gray(os.path.join(shots, f_on["shot"] + ".png"))
            grays.append(a)
            colors.append(img)
        still = np.median(np.stack(grays), axis=0)
        diffs = [g - still for g in grays]
    else:
        for f_on, f_off in pairs:
            a, img = load_gray(os.path.join(shots, f_on["shot"] + ".png"))
            b, _ = load_gray(os.path.join(shots, f_off["shot"] + ".png"))
            diffs.append(a - b)
            colors.append(img)
        # Lot 23: a camera that stays still sees the same leftovers of the background in every frame of rain alone (what
        # differs between the frame with the rain and the frame after it without, around a truck, a pale container).
        # The heads of the drops are then followed onto them and the fall reads near zero. Taken out: the median of the
        # frames of rain alone where the drops pass and the leftovers stay: a point lit in four frames out of five at
        # least is a leftover, set to nothing (a drop passes a point far less often; subtracting the median of the frames
        # took some of the dense rain of a view toward the ground with it)
        cams = [(np.array(f["cam"], dtype=float), np.array(f["rot"], dtype=float)) for f, _ in pairs if "cam" in f and "rot" in f]
        if len(cams) == len(pairs) >= 5 and all(np.linalg.norm(c - cams[0][0]) < 0.5 and np.abs(r - cams[0][1]).max() < 0.05 for c, r in cams):
            from scipy import ndimage
            lasting = np.percentile(np.abs(np.stack(diffs)), 20.0, axis=0) > 0.01
            lasting = ndimage.binary_dilation(lasting, iterations=2)
            diffs = [np.where(lasting, 0.0, d) for d in diffs]
    height, width = diffs[0].shape
    win = 192
    centers = [(width * fx, height * fy) for fy in (0.2, 0.35, 0.5, 0.65, 0.8) for fx in (0.2, 0.35, 0.5, 0.65, 0.8)
               if not (fx > 0.55 and fy > 0.6)]
    shells = seq["shells"]
    heads = [drop_heads(d) for d in diffs]
    rows = []
    for k in range(len(pairs) - 1):
        f0, f1 = pairs[k][0], pairs[k + 1][0]
        dt = f1["t"] - f0["t"]
        if dt <= 0 or f0.get("flash", 0) > 0.001 or f1.get("flash", 0) > 0.001:
            continue
        cam = Camera(f0, width, height)
        axis = np.array(f0["axis"], dtype=float)
        vel = np.array(f0["vel"], dtype=float)
        speed = float(np.linalg.norm(vel))
        eye = np.array(f0["eye"], dtype=float)
        for cx, cy in centers:
            x0, y0 = int(cx - win / 2), int(cy - win / 2)
            a = diffs[k][y0:y0 + win, x0:x0 + win]
            b = diffs[k + 1][y0:y0 + win, x0:x0 + win]
            energy = float(min(a.std(), b.std()))
            # every shell seen through the middle of the window, and where its drops go on the screen until the next
            # frame. The camera of the next frame is used for the end point: the shells follow the eye, and a camera
            # that bobs or turns moves the whole picture
            ray = cam.ray(cx, cy)
            cam1 = Camera(f1, width, height)
            eye1 = np.array(f1["eye"], dtype=float)
            candidates = []
            for s in sorted(shells, key=lambda s: s["radius"]):
                # a shell faded out (the nearest one under a roof) draws nothing: the drops seen are on the next one
                if "opacity" in f0 and f0["opacity"][s["index"]] < 0.05:
                    continue
                hit_s = cylinder_hit(cam.c, ray, eye, axis, s["radius"], s["half"])
                if hit_s is None:
                    continue
                # how far the streaks ran between the two frames: the phase the weather actor gave the shell (turns of
                # its texture), else the speed of the drops times the time between the frames
                run_s = speed * dt
                if "phase" in f0 and "phase" in f1:
                    turns = (f1["phase"][s["index"]] - f0["phase"][s["index"]]) % 1.0
                    if turns > 0.5:
                        turns -= 1.0
                    run_s = turns * f0["period"][s["index"]]
                q0 = cam.project(hit_s)
                q1 = cam1.project(hit_s + (eye1 - eye) - axis * run_s)
                q1_time = cam1.project(hit_s + (eye1 - eye) - axis * speed * dt)
                if q0 is None or q1 is None or q1_time is None:
                    continue
                candidates.append((s, hit_s, run_s, q1 - q0, q1_time - q0))
            if not candidates:
                continue
            measured, peak = phase_shift(a, b)
            # the drops whose heads are in the window, followed into the next frame
            side = 160
            sel0 = heads[k][(np.abs(heads[k][:, 0] - cx) < side) & (np.abs(heads[k][:, 1] - cy) < side)]
            sel1 = heads[k + 1][(np.abs(heads[k + 1][:, 0] - cx) < side + 110) & (np.abs(heads[k + 1][:, 1] - cy) < side + 110)]
            followed, strength, matched = vote_shift(sel0, sel1)
            # several shells in view: the drops followed are those of one of them, the one whose motion they match
            pick = candidates[0]
            if len(candidates) > 1 and followed is not None:
                pick = min(candidates, key=lambda c: float(np.linalg.norm(c[3] - followed)))
            shell, hit, run, expected, expected_time = pick
            depth = cam.depth(hit)
            rows.append({"pair": k, "x": round(cx), "y": round(cy), "dt": dt, "energy": energy, "peak": peak, "shell": shell["index"],
                         "expected": [float(expected[0]), float(expected[1])], "measured": [float(measured[0]), float(measured[1])],
                         "expected_time": [float(expected_time[0]), float(expected_time[1])], "run": float(run),
                         "followed": None if followed is None else [float(followed[0]), float(followed[1])], "vote": strength, "matched": matched,
                         "depth": float(depth), "focal": cam.focal, "speed": speed, "vz": float(vel[2])})
    valid = [r for r in rows if r["energy"] > 0.004 and r["peak"] > 0.06 and 1.5 < math.hypot(*r["expected"]) < 70.0]
    result = {"name": seq["name"], "look": seq.get("look"), "pairs": len(pairs), "windows": len(rows), "valid": len(valid)}
    if not valid:
        result["error"] = "no window with rain to follow"
        return result
    cosines, ratios, vz_model, vz_direct = [], [], [], []
    for r in valid:
        e = np.array(r["expected"])
        m = np.array(r["measured"])
        ne, nm = np.linalg.norm(e), np.linalg.norm(m)
        cosines.append(float(e @ m / (ne * nm)) if nm > 1e-6 else 0.0)
        ratio = float(e @ m / (ne * ne))
        ratios.append(ratio)
        vz_model.append(ratio * r["vz"])
        # straight from the image: the vertical shift on the screen, brought back to the distance of the shell
        if abs(r["x"] - width / 2) < width * 0.1 and abs(r["y"] - height / 2) < height * 0.1 and seq.get("look") in ("horizon", "walk", "window"):
            vz_direct.append(-(r["measured"][1] / r["dt"]) * r["depth"] / r["focal"])
    cosines = np.array(cosines)
    ratios = np.array(ratios)
    # the drops followed from frame to frame (vote of the heads): the measure the checks use
    follow = [r for r in rows if r["followed"] is not None and r["matched"] >= 4 and r["vote"] > 6.0 and 1.5 < math.hypot(*r["expected"]) < 100.0]
    f_cos, f_ratio, f_vz = [], [], []
    for r in follow:
        e = np.array(r["expected"])
        m = np.array(r["followed"])
        ne, nm = np.linalg.norm(e), np.linalg.norm(m)
        f_cos.append(float(e @ m / (ne * nm)) if nm > 1e-6 else 0.0)
        f_ratio.append(float(e @ m / (ne * ne)))
        f_vz.append(f_ratio[-1] * r["vz"])
    # the same, frame pair by frame pair: the median shift of all the windows of a pair against the median expected
    pair_cos = []
    for k in sorted(set(r["pair"] for r in follow)):
        rs = [r for r in follow if r["pair"] == k]
        if len(rs) < 3:
            continue
        m = np.median(np.array([r["followed"] for r in rs]), axis=0)
        e = np.median(np.array([r["expected"] for r in rs]), axis=0)
        pair_cos.append(float(m @ e / (np.linalg.norm(m) * np.linalg.norm(e) + 1e-9)))
    if pair_cos:
        result["drops_pairs"] = len(pair_cos)
        result["drops_pairs_within_20deg"] = round(float(np.mean(np.array(pair_cos) > math.cos(math.radians(20)))), 3)
    if follow:
        result.update({"drops_windows": len(follow), "drops_matched": int(sum(r["matched"] for r in follow)),
                       "drops_cos_median": round(float(np.median(f_cos)), 3),
                       "drops_share_within_25deg": round(float(np.mean(np.array(f_cos) > math.cos(math.radians(25)))), 3),
                       "drops_speed_ratio_median": round(float(np.median(f_ratio)), 3),
                       "drops_vz_cm_s": round(float(np.median(f_vz)), 1),
                       "drops_vz_mean_cm_s": round(float(np.mean(f_vz)), 1),
                       "drops_vertical_px_per_frame": round(float(np.median([r["followed"][1] for r in follow])), 2)})
    result.update({
        "direction_cos_median": round(float(np.median(cosines)), 3),
        "direction_share_within_25deg": round(float(np.mean(cosines > math.cos(math.radians(25)))), 3),
        "speed_ratio_median": round(float(np.median(ratios)), 3),
        "vz_measured_cm_s": round(float(np.median(vz_model)), 1),
        "vz_mean_cm_s": round(float(np.mean(vz_model)), 1),
        "vz_direct_cm_s": round(float(np.median(vz_direct)), 1) if vz_direct else None,
        "vz_expected_cm_s": round(float(np.median([r["vz"] for r in valid])), 1),
        "speed_expected_cm_s": round(float(np.median([r["speed"] for r in valid])), 1),
        "dt_ms": round(1000.0 * float(np.median([r["dt"] for r in valid])), 2),
        "shift_px_median": round(float(np.median([math.hypot(*r["measured"]) for r in valid])), 2),
        "expected_px_median": round(float(np.median([math.hypot(*r["expected"]) for r in valid])), 2),
        # the run of the pattern given by the phase against the run of the drops in the time between the frames
        "phase_over_time": round(float(np.median([r["run"] / (r["speed"] * r["dt"]) for r in valid])), 3),
    })
    # one drop followed by hand: the strongest streak near the middle of the screen
    smooth = np.abs(diffs[0])
    cy0, cx0 = height // 2, width // 2
    if seq.get("look") == "down":
        cy0 = int(height * 0.3)
    if seq.get("look") == "up":
        cy0 = int(height * 0.3)
    region = smooth[cy0 - 120:cy0 + 120, cx0 - 220:cx0 + 120]
    iy, ix = np.unravel_index(np.argmax(region), region.shape)
    start = (cx0 - 220 + ix, cy0 - 120 + iy)
    track = track_template(diffs, start)
    steps = [track[i + 1] - track[i] for i in range(len(track) - 1)]
    result["drop_track_px"] = [[round(float(p[0]), 1), round(float(p[1]), 1)] for p in track]
    if steps:
        down = [s[1] for s in steps]
        result["drop_steps_down_share"] = round(float(np.mean([d > 0 for d in down])), 3)
        result["drop_mean_step_px"] = [round(float(np.mean([s[0] for s in steps])), 2), round(float(np.mean(down)), 2)]
    if sheets:
        make_sheet(seq["name"], colors, diffs, track, [p[0]["t"] for p in pairs], sheets, tag)
    return result


def make_sheet(name, colors, diffs, track, times, sheets, tag, crop=300):
    """Two strips: what the player sees, and the rain alone, with the followed drop circled"""
    os.makedirs(sheets, exist_ok=True)
    n = min(12, len(colors))
    cx, cy = int(track[0][0]), int(track[0][1])
    h, w = diffs[0].shape
    x0 = max(0, min(w - crop, cx - crop // 2))
    y0 = max(0, min(h - crop, cy - crop // 3))
    cols = 6
    rows_ = (n + cols - 1) // cols
    pad = 22
    sheet = Image.new("RGB", (cols * crop, rows_ * 2 * (crop + pad)), (12, 12, 14))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", 15)
    except Exception:
        font = ImageFont.load_default()
    frames_gif = []
    lo = np.percentile(np.abs(diffs[0]), 50)
    hi = np.percentile(np.abs(diffs[0]), 99.7) + 1e-4
    for i in range(n):
        col, row = i % cols, i // cols
        top = colors[i].crop((x0, y0, x0 + crop, y0 + crop))
        d = np.clip((np.abs(diffs[i][y0:y0 + crop, x0:x0 + crop]) - lo) / (hi - lo), 0, 1)
        bottom = Image.fromarray((d * 255).astype(np.uint8)).convert("RGB")
        for img in (top, bottom):
            dr = ImageDraw.Draw(img)
            if i < len(track):
                px, py = track[i][0] - x0, track[i][1] - y0
                dr.ellipse((px - 11, py - 11, px + 11, py + 11), outline=(255, 60, 40), width=2)
            dr.line((0, crop * 0.5, 8, crop * 0.5), fill=(255, 200, 0), width=2)
        ya = row * 2 * (crop + pad)
        sheet.paste(top, (col * crop, ya + pad))
        sheet.paste(bottom, (col * crop, ya + crop + 2 * pad))
        label = "%d   t + %.1f ms" % (i + 1, 1000.0 * (times[i] - times[0]))
        draw.text((col * crop + 6, ya + 3), label, fill=(230, 230, 230), font=font)
        draw.text((col * crop + 6, ya + crop + pad + 3), "pluie seule", fill=(170, 170, 170), font=font)
        frames_gif.append(top)
    sheet.save(os.path.join(sheets, "%s_%s.png" % (tag, name)))
    if frames_gif:
        frames_gif[0].save(os.path.join(sheets, "%s_%s.gif" % (tag, name)), save_all=True, append_images=frames_gif[1:], duration=160, loop=0)


# ------------------------------------------------------------------------------------------------------- splashes
def analyze_splash(seq, shots, sheets, tag):
    bg = [f for f in seq["frames"] if f.get("background")]
    frames = [f for f in seq["frames"] if not f.get("background")]
    if not bg or "point" not in seq:
        return {"name": seq["name"], "error": "no background frame or no point"}
    b, _ = load_gray(os.path.join(shots, bg[0]["shot"] + ".png"))
    height, width = b.shape
    radii, strengths, crops = [], [], []
    for f in frames:
        path = os.path.join(shots, f["shot"] + ".png")
        if not os.path.exists(path):
            continue
        a, img = load_gray(path)
        cam = Camera(f, width, height)
        p = cam.project(np.array(seq["point"]))
        if p is None:
            continue
        x, y = int(p[0]), int(p[1])
        r_max = 90
        d = np.abs(a - b)[y - r_max:y + r_max + 1, x - r_max:x + r_max + 1]
        if d.shape != (2 * r_max + 1, 2 * r_max + 1):
            continue
        yy, xx = np.mgrid[-r_max:r_max + 1, -r_max:r_max + 1]
        rr = np.hypot(xx, yy).astype(int)
        profile = np.bincount(rr.ravel(), d.ravel(), minlength=r_max + 1)[:r_max + 1] / np.maximum(np.bincount(rr.ravel(), minlength=r_max + 1)[:r_max + 1], 1)
        k = int(np.argmax(profile[2:r_max - 2])) + 2
        radii.append(k)
        strengths.append(float(profile[k]))
        crops.append(img.crop((x - 100, y - 100, x + 100, y + 100)))
    result = {"name": seq["name"], "frames": len(radii), "ring_radius_px": radii, "ring_strength": [round(s, 4) for s in strengths],
              "times_ms": [round(1000.0 * (f["t"] - seq.get("placed", frames[0]["t"])), 1) for f in frames][:len(radii)]}
    if radii:
        firsthalf = radii[: max(3, len(radii) // 2)]
        result["widens"] = all(firsthalf[i + 1] >= firsthalf[i] - 1 for i in range(len(firsthalf) - 1)) and firsthalf[-1] > firsthalf[0]
        result["fades"] = strengths[-1] < max(strengths) * 0.6
    if sheets and crops:
        os.makedirs(sheets, exist_ok=True)
        sheet = Image.new("RGB", (200 * min(6, len(crops)), 200 * ((len(crops) + 5) // 6)), (0, 0, 0))
        for i, c in enumerate(crops):
            sheet.paste(c, ((i % 6) * 200, (i // 6) * 200))
        sheet.save(os.path.join(sheets, "%s_%s.png" % (tag, seq["name"])))
    return result


# ------------------------------------------------------------------------------------------------------- filmed effects
def plain_sheet(seq, shots, sheets, tag, center=None, crop=360):
    """A strip of the frames of a sequence around a point of the screen (the middle by default)"""
    frames = [f for f in seq["frames"] if not f.get("background") and os.path.exists(os.path.join(shots, f["shot"] + ".png"))]
    if not frames:
        return 0
    os.makedirs(sheets, exist_ok=True)
    imgs = [Image.open(os.path.join(shots, f["shot"] + ".png")).convert("RGB") for f in frames[:12]]
    w, h = imgs[0].size
    cx, cy = center if center is not None else (w // 2, h // 2)
    x0 = int(max(0, min(w - crop, cx - crop // 2)))
    y0 = int(max(0, min(h - crop, cy - crop // 2)))
    cols = 6
    rows = (len(imgs) + cols - 1) // cols
    pad = 22
    sheet = Image.new("RGB", (cols * crop, rows * (crop + pad)), (12, 12, 14))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", 15)
    except Exception:
        font = ImageFont.load_default()
    for i, img in enumerate(imgs):
        col, row = i % cols, i // cols
        sheet.paste(img.crop((x0, y0, x0 + crop, y0 + crop)), (col * crop, row * (crop + pad) + pad))
        draw.text((col * crop + 6, row * (crop + pad) + 3), "%d   t + %.0f ms" % (i + 1, 1000.0 * (frames[i]["t"] - frames[0]["t"])), fill=(230, 230, 230), font=font)
    sheet.save(os.path.join(sheets, "%s_%s.png" % (tag, seq["name"])))
    imgs[0].crop((x0, y0, x0 + crop, y0 + crop)).save(os.path.join(sheets, "%s_%s.gif" % (tag, seq["name"])), save_all=True,
                                                    append_images=[im.crop((x0, y0, x0 + crop, y0 + crop)) for im in imgs[1:]], duration=160, loop=0)
    return len(imgs)


def region_flow(seq, shots, center, expected_dir_px, win=256, highpass=0.0):
    """Shift of the picture around a point from one frame to the next (phase correlation), compared with a direction on
    the screen: share of the pairs whose shift goes the expected way, and the median shift. highpass: the frames lose
    their broad shading first (a gaussian of that size taken off), only the fine pattern is followed"""
    frames = [f for f in seq["frames"] if not f.get("background") and os.path.exists(os.path.join(shots, f["shot"] + ".png"))]
    grays = [load_gray(os.path.join(shots, f["shot"] + ".png"))[0] for f in frames]
    if highpass > 0:
        # a band of the picture: the grain of the screen (dither, anti aliasing) and the broad shading both taken off
        from scipy import ndimage
        grays = [ndimage.gaussian_filter(g, 6.0) - ndimage.gaussian_filter(g, highpass) for g in grays]
    if len(grays) < 3:
        return None
    h, w = grays[0].shape
    cx, cy = int(center[0]), int(center[1])
    x0 = max(0, min(w - win, cx - win // 2))
    y0 = max(0, min(h - win, cy - win // 2))
    e = np.array(expected_dir_px, dtype=float)
    e /= np.linalg.norm(e) + 1e-9
    shifts, along = [], []
    for k in range(len(grays) - 1):
        s, peak = phase_shift(grays[k][y0:y0 + win, x0:x0 + win], grays[k + 1][y0:y0 + win, x0:x0 + win])
        shifts.append([float(s[0]), float(s[1]), float(peak)])
        if np.linalg.norm(s) > 0.3:
            along.append(float(s @ e / np.linalg.norm(s)))
    result = {"pairs": len(shifts), "moving_pairs": len(along), "share_along": round(float(np.mean([a > 0.5 for a in along])), 3) if along else 0.0,
              "cos_median": round(float(np.median(along)), 3) if along else None, "shift_median_px": round(float(np.median([math.hypot(s[0], s[1]) for s in shifts])), 2)}
    if highpass > 0 and len(grays) >= 8:
        # slow patterns: a shift of a pixel or two between two frames is lost in the grain of the screen. The shift is
        # measured over 2 to 6 frames and its growth with the lag gives the velocity; the direction is judged at a lag of 3
        lags, med = [], []
        for lag in (2, 3, 4, 5, 6):
            ss = [phase_shift(grays[k][y0:y0 + win, x0:x0 + win], grays[k + lag][y0:y0 + win, x0:x0 + win])[0] for k in range(len(grays) - lag)]
            lags.append(lag)
            med.append(np.median(np.array(ss), axis=0))
            if lag == 3:
                cos3 = [float(s @ e / (np.linalg.norm(s) + 1e-9)) for s in ss if np.linalg.norm(s) > 0.5]
        lags = np.array(lags, dtype=float)
        med = np.array(med)
        velocity = (lags[:, None] * med).sum(axis=0) / (lags ** 2).sum()
        result.update({"moving_pairs": len(cos3), "share_along": round(float(np.mean([c > 0.5 for c in cos3])), 3) if cos3 else 0.0,
                       "cos_median": round(float(np.median(cos3)), 3) if cos3 else None, "shift_median_px": round(float(np.linalg.norm(velocity)), 2),
                       "velocity_px": [round(float(v), 2) for v in velocity], "lag_shifts": [[round(float(v), 1) for v in m] for m in med]})
    return result


def lk_shift(a, b, mask):
    """Mean shift (dx, dy) from a to b over the pixels of the mask, by least squares on the gradients (Lucas Kanade):
    for shifts of a pixel or two of thin things (blades of grass) before a still background"""
    from scipy import ndimage
    a = ndimage.gaussian_filter(a, 1.0)
    b = ndimage.gaussian_filter(b, 1.0)
    gy, gx = np.gradient(a)
    it = b - a
    gx, gy, it = gx[mask], gy[mask], it[mask]
    m = np.array([[np.sum(gx * gx), np.sum(gx * gy)], [np.sum(gx * gy), np.sum(gy * gy)]])
    r = -np.array([np.sum(gx * it), np.sum(gy * it)])
    if np.linalg.det(m) < 1e-9:
        return np.zeros(2)
    return np.linalg.solve(m, r)


def flag_edge_travel(seq, shots, w, h, samples=64, reach=70):
    """The top edge of the banner seen from above: along the banner, how far the edge stands from its place at rest,
    frame after frame (the strongest change of brightness across it). The waves of a flag run from the pole to the free
    edge: the profile of one frame is that of the frame before moved toward the free edge"""
    frames = [f for f in seq["frames"] if os.path.exists(os.path.join(shots, f["shot"] + ".png"))]
    if len(frames) < 4:
        return None
    first = frames[0]
    cam = Camera(first, w, h)
    pole = np.array(first["pole"], dtype=float)
    along = np.array(first["along"], dtype=float)
    across = np.array([-along[1], along[0], 0.0])
    top = np.array([0.0, 0.0, 52.0])
    profiles = []
    for f in frames:
        rgb = np.asarray(Image.open(os.path.join(shots, f["shot"] + ".png")).convert("RGB"), dtype=np.float32) / 255.0
        # the cloth is gray, the ground of the maps brown or dark: light and without color
        g = rgb.mean(axis=2) - 2.0 * np.abs(rgb[..., 0] - rgb[..., 2])
        # the banner swings slowly around the wind: its direction in this frame
        along = np.array(f.get("along", first["along"]), dtype=float)
        across = np.array([-along[1], along[0], 0.0])
        prof = []
        for u in np.linspace(0.45, 0.95, samples):
            q = pole + along * (170.0 * u) + top
            a, b = cam.project(q), cam.project(q + across * 20.0)
            if a is None or b is None:
                prof.append(0.0)
                continue
            m = (b - a) / (np.linalg.norm(b - a) + 1e-9)
            # across the line of the cloth at rest, on both sides
            offs = np.arange(-reach, reach + 1)
            xs = np.clip((a[0] + m[0] * offs).astype(int), 0, w - 1)
            ys = np.clip((a[1] + m[1] * offs).astype(int), 0, h - 1)
            line = g[ys, xs]
            # the middle of the cloth across this line: the cloth is lighter than the ground, both its edges move with
            # the wave, its middle with them
            # seen from above the cloth is a thin line: the grayest point across it
            prof.append(float(offs[int(np.argmax(line))]))
        # the profile is read along the direction of the banner in this frame: its slow swing does not tilt it. A light
        # pebble mistaken for the cloth at one place is a spike: a running median along the cloth removes it
        from scipy import ndimage
        profiles.append(ndimage.median_filter(np.array(prof), size=7, mode="nearest"))
    # what stays from frame to frame (the slant of the edge in the picture) is taken off: the waves are what is left
    still = np.mean(np.stack(profiles), axis=0)
    kymo = np.stack([p - still for p in profiles])
    # a point of the cloth farther from the pole moves as a nearer one did a moment before when the waves run toward
    # the free edge: the delay that best matches the two motions, for pairs of points 16 samples apart (35 cm)
    gap = 12
    delays = []
    for i in range(0, samples - gap):
        a = kymo[:, i] - kymo[:, i].mean()
        b = kymo[:, i + gap] - kymo[:, i + gap].mean()
        if a.std() < 0.5 or b.std() < 0.5:
            continue
        best, best_lag = -1e9, 0
        for lag in range(-7, 8):
            if lag >= 0:
                s = float(np.dot(a[:len(a) - lag], b[lag:])) / max(1, len(a) - lag)
            else:
                s = float(np.dot(a[-lag:], b[:len(b) + lag])) / max(1, len(b) + lag)
            if s > best:
                best, best_lag = s, lag
        delays.append(best_lag)
    moving = [l for l in delays if l != 0]
    step = (frames[1]["t"] - frames[0]["t"]) if len(frames) > 1 else 0.025
    # the same over the whole picture of the motion (time down, place along the cloth across): a wave running toward the
    # free edge puts its energy where the frequency in time and the one along the cloth have opposite signs
    spec = np.abs(np.fft.fft2(kymo - kymo.mean())) ** 2
    ft = np.fft.fftfreq(kymo.shape[0])[:, None]
    fu = np.fft.fftfreq(kymo.shape[1])[None, :]
    toward = float(spec[(ft * fu) < 0].sum())
    back = float(spec[(ft * fu) > 0].sum())
    share_spectrum = toward / max(1e-9, toward + back)
    spacing = 170.0 * (0.95 - 0.45) / (samples - 1) * gap
    lag_med = float(np.median(moving)) if moving else 0.0
    return {"spectrum_toward_edge": round(share_spectrum, 3), "point_pairs": len(delays), "moving_pairs": len(moving), "share_toward_edge": round(float(np.mean([l > 0 for l in moving])), 3) if moving else 0.0,
            "delay_frames_median": lag_med, "wave_speed_cm_s": round(spacing / (lag_med * step), 1) if lag_med else None, "wave_speed_expected_cm_s": round(2.2 * 170.0 / 1.3, 1),
            "edge_wave_px": round(float(kymo.std()), 2)}


def analyze_look(seq, shots, sheets, tag):
    result = {"name": seq["name"]}
    frames = [f for f in seq["frames"] if not f.get("background")]
    if not frames:
        result["error"] = "no frame"
        return result
    first = frames[0]
    w, h = 1920, 1080
    path = os.path.join(shots, first["shot"] + ".png")
    if os.path.exists(path):
        w, h = Image.open(path).size
    cam = Camera(first, w, h)
    center = None
    if seq["kind"] == "water":
        point = np.array(first["point"], dtype=float)
        wind = np.array(first["wind"], dtype=float)
        down = wind / (np.linalg.norm(wind) + 1e-9)
        # one layer alone: its own direction, turned from the wind toward the left of it (the side vector -y, x)
        turn = math.radians(first.get("layer_turn", 0.0))
        down = np.array([down[0] * math.cos(turn) - down[1] * math.sin(turn), down[0] * math.sin(turn) + down[1] * math.cos(turn), 0.0])
        p0 = cam.project(point)
        p1 = cam.project(point + down * 100.0)
        center = p0
        if p0 is not None and p1 is not None:
            result["flow"] = region_flow(seq, shots, p0, p1 - p0, win=512 if first.get("normals") else 320, highpass=120.0 if first.get("normals") else 0.0)
            # its speed on the water: the shift on the screen brought back to the plane of the water at the point
            if result["flow"] and result["flow"].get("shift_median_px") is not None:
                cm_per_px = float(np.linalg.norm(cam.c - point)) / cam.focal
                result["flow"]["speed_cm_s"] = round(result["flow"]["shift_median_px"] * cm_per_px / max(1e-3, seq.get("step", 0.1)), 1)
                if "layer_speed" in first:
                    result["flow"]["speed_expected_cm_s"] = first["layer_speed"]
            result["expected_dir_px"] = [round(float(c), 2) for c in (p1 - p0)]
    elif seq["kind"] == "flag":
        pole = np.array(first["pole"], dtype=float)
        along = np.array(first["along"], dtype=float)
        center = cam.project(pole + along * 85.0 + np.array([0.0, 0.0, 52.0]))
        result["edge"] = flag_edge_travel(seq, shots, w, h)
    elif seq["kind"] == "grass":
        calm = [f for f in seq["frames"] if f.get("calm")]
        windy = [f for f in seq["frames"] if not f.get("calm")]
        top = np.array(windy[0]["top"], dtype=float)
        wind = np.array(windy[0]["wind"], dtype=float)
        down = wind / (np.linalg.norm(wind) + 1e-9)
        cam = Camera(windy[0], w, h)
        p0 = cam.project(top)
        p1 = cam.project(top + down * 10.0)
        center = p0
        if p0 is not None and p1 is not None and calm:
            from scipy import ndimage
            e = (p1 - p0) / (np.linalg.norm(p1 - p0) + 1e-9)
            g_calm = load_gray(os.path.join(shots, calm[0]["shot"] + ".png"))[0]
            grays = [load_gray(os.path.join(shots, f["shot"] + ".png"))[0] for f in windy if os.path.exists(os.path.join(shots, f["shot"] + ".png"))]
            # the blades: where the picture changes between the frames and has edges, the rest of the picture stands still
            change = np.max(np.stack([np.abs(g - g_calm) for g in grays]), axis=0)
            gy, gx = np.gradient(ndimage.gaussian_filter(g_calm, 1.0))
            # the upper half of the clump only (its tips move most, its foot not at all)
            mid = cam.project(top - np.array([0.0, 0.0, windy[0].get("height_cm", 100.0) * 0.45]))
            box = np.zeros_like(change, dtype=bool)
            if mid is not None:
                half = max(60, int(abs(mid[1] - p0[1]) * 1.2))
                y_top, y_mid = int(max(0, min(p0[1], mid[1]) - 20)), int(min(h - 1, max(p0[1], mid[1])))
                box[y_top:y_mid, max(0, int(p0[0]) - half):min(w, int(p0[0]) + half)] = True
            mask = box & (ndimage.maximum_filter(change, 3) > 0.08) & (np.hypot(gx, gy) > 0.015)
            result["blade_pixels"] = int(mask.sum())
            # the lean: from the calm frame to each frame in the wind
            leans = [lk_shift(g_calm, g, mask) for g in grays]
            # over a whole gust (the frames span two seconds): the mean is the lean, the rest the sway
            lean = np.mean(np.array(leans), axis=0)
            # the sway: from one frame to the next, along the wind or against it, not across it
            sways = [lk_shift(grays[k], grays[k + 1], mask) for k in range(len(grays) - 1)]
            moving = [s for s in sways if np.linalg.norm(s) > 0.1]
            axis = [abs(float(s @ e) / float(np.linalg.norm(s))) for s in moving]
            result["lean_px"] = [round(float(v), 2) for v in lean]
            result["lean_downwind"] = round(float(lean @ e / (np.linalg.norm(lean) + 1e-9)), 3)
            result["sway_pairs"] = len(moving)
            result["sway_along_wind"] = round(float(np.median(axis)), 3) if axis else None
            result["expected_dir_px"] = [round(float(c), 2) for c in e]
    elif "point" in seq:
        center = cam.project(np.array(seq["point"], dtype=float))
    elif "target" in first:
        center = cam.project(np.array(first["target"], dtype=float))
    if sheets:
        result["sheet_frames"] = plain_sheet(seq, shots, sheets, tag, None if center is None else (int(center[0]), int(center[1])))
    return result


# ------------------------------------------------------------------------------------------------------- checks
def checks_for(results, summary):
    checks = []

    def check(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    for r in results:
        if r.get("kind") != "rain" or "error" in r:
            if r.get("kind") == "rain":
                check("rain %s measured" % r["name"], False, r.get("error"))
            continue
        vz = r.get("drops_vz_cm_s")
        check("rain %s falls (vertical speed of the drops followed on the images, cm/s)" % r["name"], vz is not None and -1300.0 < vz < -500.0 and r.get("drops_windows", 0) >= 8,
              "drops %s (mean %s) from %s windows and %s drops, expected %s; pattern %s; image only %s" % (
                  vz, r.get("drops_vz_mean_cm_s"), r.get("drops_windows"), r.get("drops_matched"), r["vz_expected_cm_s"], r["vz_measured_cm_s"], r.get("vz_direct_cm_s")))
        check("rain %s the drops move along the rain (frame pairs within 20 degrees, windows within 25 degrees)" % r["name"],
              r.get("drops_pairs_within_20deg", 0) >= 0.9 and r.get("drops_share_within_25deg", 0) >= 0.65,
              "pairs %s of %s, windows %s, median cosine %s; pattern %s" % (r.get("drops_pairs_within_20deg"), r.get("drops_pairs"), r.get("drops_share_within_25deg"),
                                                                           r.get("drops_cos_median"), r["direction_share_within_25deg"]))
    for r in results:
        if r.get("kind") == "splash" and "error" not in r:
            check("splash ring widens then fades", r.get("widens") and r.get("fades"), "radii %s" % r.get("ring_radius_px"))
    s = summary.get("splash")
    if isinstance(s, dict):
        check("splashes only where the sky is open", s["live"] > 20 and s["exposed"] == s["live"], s)
    roof = summary.get("roof")
    if isinstance(roof, dict):
        check("under a roof no rain on the eye and no splash under it", roof["shelter"] > 0.9 and roof["opacity"][0] < 0.02 and roof["splash_covered"] == 0, roof)
    rain = summary.get("rain")
    if isinstance(rain, dict) and "walk_lean_forward" in rain:
        check("walking, the rain comes from ahead", rain["walk_lean_forward"] > 0.2, rain)

    # what the actors of the effects tell of their motion
    windy = isinstance(rain, dict) or True
    impacts = summary.get("impacts")
    if isinstance(impacts, dict):
        for kind in ("wall", "ground", "metal"):
            r = impacts.get(kind)
            if not isinstance(r, dict):
                continue
            if kind != "metal":
                puffs = r.get("puffs", [])
                check("impact %s: the dust leaves the surface along its normal, then rises and drifts downwind" % kind,
                      bool(puffs) and all(p["along_normal_start"] > 0 and p["up_end"] > 0 and p["downwind_end"] > 0 for p in puffs), puffs[:4])
            jets = r.get("jets", [])
            check("impact %s: the jet stands along the normal" % kind, bool(jets) and all(j > 0.95 for j in jets), jets[:6])
            if kind == "metal":
                sparks = r.get("sparks", [])
                check("impact metal: sparks fly out of the surface and fall as they fly", len(sparks) >= 3 and all(s["out_of_surface"] > 0.2 and s["vz_end"] < s["vz_start"] for s in sparks),
                      sparks[:5])
    muzzle = summary.get("muzzle")
    if isinstance(muzzle, list):
        check("smoke of the muzzle leaves forward and rises", bool(muzzle) and all(w["forward_start"] > 0 and w["up_end"] > 0 for w in muzzle), muzzle[:4])
    casings = summary.get("casings")
    if isinstance(casings, dict):
        rows = casings.get("rows", [])
        check("casings thrown to the right and up, never under the floor, lying after their hop",
              len(rows) >= 3 and all(r["right"] > 50 and r["up"] > 0 and (r["below_floor_cm"] is None or r["below_floor_cm"] < 2.0) for r in rows)
              and sum(1 for r in rows if r["hits"] == 2) >= 0.8 * len(rows), rows[:5])
    tracers = summary.get("tracers")
    if isinstance(tracers, dict):
        rows = tracers.get("rows", [])
        check("bullets and tracers go from the muzzle to the point under the crosshair, the streak behind the bullet",
              bool(rows) and all(r["to_target_deg"] < 2.0 and r["nose_along"] > 0.99 and r["tracer_behind"] for r in rows), rows[:4])
    mag = summary.get("magazine")
    if isinstance(mag, dict):
        check("the magazine of the rifle leaves it with the left hand during a reload and comes back", mag["farthest_cm"] > 10.0 and (mag["at_end_cm"] or 0) < 1.0
              and 0.4 < mag["in_hand_s"] < 2.5, mag)
    drone = summary.get("drone")
    if isinstance(drone, dict):
        check("the drone flies nose first and banks into its turn", drone["nose_along_min"] > 0.98 and drone["bank_into_turn_mean"] > 0.1, drone)
    strike = summary.get("strike")
    if isinstance(strike, dict) and "error" not in strike:
        air = strike.get("aircraft", {})
        check("the aircraft flies nose first along the line", air.get("nose_along", 0) > 0.98 and air.get("speed_m_s", 0) > 50, air)
        bombs = strike.get("bombs", [])
        check("the bombs fall faster and faster, nose along their path", bool(bombs) and all(b["vz_end_m_s"] < b["vz_start_m_s"] < 0 and b["nose_along"] > 0.98 for b in bombs), bombs[:3])
        check("the debris come down on the ground and lie there, never under it", strike.get("debris_under_ground_cm", 99) < 10.0 and strike.get("debris_lying", 0) > 0,
              {k: strike.get(k) for k in ("debris_under_ground_cm", "debris_lying", "debris_left")})
        smoke = strike.get("smoke", [])
        check("the smoke of the blasts rises and drifts downwind", bool(smoke) and all(s["up"] > 0 and s["downwind"] > 0 for s in smoke), smoke[:4])
    for r in results:
        if r.get("kind") == "grass" and "lean_px" in r:
            check("the grass leans downwind and sways along the wind", r["lean_downwind"] > 0.5 and np.linalg.norm(r["lean_px"]) > 0.2
                  and (r["sway_pairs"] < 3 or (r["sway_along_wind"] or 0) > 0.6), {k: r.get(k) for k in ("lean_px", "lean_downwind", "sway_pairs", "sway_along_wind")})
    flags = summary.get("flags")
    if isinstance(flags, dict):
        rows = flags.get("rows", [])
        check("the flags fly downwind (cloth)", bool(rows) and all(r["cloth"] and r["downwind"] > 0.95 for r in rows), rows)
    for r in results:
        if r.get("kind") == "flag" and r.get("edge"):
            e = r["edge"]
            check("the waves of the flag run from the pole to its free edge (top edge followed frame after frame)",
                  e["moving_pairs"] >= 30 and e["share_toward_edge"] >= 0.65 and e["edge_wave_px"] > 1.0
                  and e["wave_speed_cm_s"] is not None and 0.5 < e["wave_speed_cm_s"] / e["wave_speed_expected_cm_s"] < 1.6, e)
    for r in results:
        if r.get("kind") == "water" and "flow" in r:
            flow = r["flow"] or {}
            what = "the waves of the flag run from the pole to its free edge" if r["kind"] == "flag" else "the waves of the water (%s) run downwind" % r["name"]
            ok = flow.get("moving_pairs", 0) >= 6 and flow.get("share_along", 0) >= 0.6
            if "speed_expected_cm_s" in flow:
                what += " at their speed"
                ok = ok and 0.6 < flow.get("speed_cm_s", 0) / flow["speed_expected_cm_s"] < 1.5
            check(what + " (frames, share of the moving pairs)", ok, flow)
    return checks


def main():
    self_test()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    probe, shots, out = args[0], args[1], args[2]
    sheets = None
    if "--sheets" in sys.argv:
        sheets = sys.argv[sys.argv.index("--sheets") + 1]
    tag = os.path.splitext(os.path.basename(probe))[0].replace("probe_", "")
    data = json.load(open(probe, encoding="utf-8"))
    motion = data.get("measures", {}).get("motion", {})
    summary = data.get("measures", {}).get("motion_summary", {})
    os.makedirs(out, exist_ok=True)
    results = []
    for seq in motion.get("sequences", []):
        if seq["kind"] == "rain":
            r = analyze_rain(seq, shots, sheets or out, tag)
        elif seq["kind"] == "splash":
            r = analyze_splash(seq, shots, sheets or out, tag)
        else:
            r = analyze_look(seq, shots, sheets or out, tag)
        r["kind"] = seq["kind"]
        results.append(r)
        print(json.dumps(r)[:900])
    checks = checks_for(results, summary)
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["name"] + " | " + str(c["detail"])[:300])
    json.dump({"results": results, "checks": checks, "summary": summary}, open(os.path.join(out, "motion_analysis.json"), "w", encoding="utf-8"), indent=1)
    passed = sum(1 for c in checks if c["ok"])
    print("motion checks %d of %d" % (passed, len(checks)))


if __name__ == "__main__":
    main()
