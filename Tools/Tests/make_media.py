"""
Strike Force - Lot 24: the demo media made from matches filmed inside the packaged game.

    python Tools/Tests/make_media.py align <tag>                  checks the sound of the game against the film
    python Tools/Tests/make_media.py clips <tag> [count] [length] [flag]   the best windows of the match, cut to H.264
    python Tools/Tests/make_media.py cut <tag> <start> <length> <out>      one window of the match, cut to H.264
    python Tools/Tests/make_media.py sheet <video> [every]        a contact sheet of frames of a video, to look at it
    python Tools/Tests/make_media.py frames <tag> <start> <count> <every> <out>   a contact sheet of frames of the film
    python Tools/Tests/make_media.py montage <out> [--title t.png] [--end e.png] <clip> ...   the clips joined, fades between them
    python Tools/Tests/make_media.py card <out.png> <title> [<subtitle> [<line> ...]]   a title card to lay over the film
    python Tools/Tests/make_media.py gif <video> <start> <length> <out> [width]   a GIF under 10 MB
    python Tools/Tests/make_media.py stills <tag> <out folder> <time> [<time> ...]  frames of the film as PNG

How a match is filmed: the package runs at a fixed time step of 1/60 s (-UseFixedTimeStep -FPS=60) and the automatic
player takes a screenshot at every frame (?AutoShots=0.01?AutoJpg), however slowly the frames are drawn. With
-DeterministicAudio the sound card is replaced by the non real time audio device of the engine, which renders the sound
of each frame for the game time of that frame (UStrikeForceAudioTestLibrary::InstallDeterministicAudio): the sound
recorded by ?AutoAudio is in step with the frames. Tools/Automation/film_match.ps1 does all that.

What it reads for a tag: the frames <FILMS>/<tag>/s_00000.jpg and on (D:/StrikeForce_Storage/Work/Lot24/films),
Saved/Lot24/package/<tag>.json (the journal of the automatic player: its events in match time, the match time of the
first frame in its event film_start, the start of the sound in its event audio_start) and <tag>_audio.wav.
The film is checked against the sound by the shots of the player: the flash of the muzzle brightens the lower right of
the picture, a shot is a sudden rise of the sound; their cross correlation gives the offset, which must be about zero.
A window is scored by what the automatic player did in it: eliminations (two or more in a row make a streak), a flag
taken, contacts; a window holding the death of the player or a respawn is avoided.
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

FF = r"C:\Program Files\kdenlive\bin\ffmpeg.exe"
PROBE = r"C:\Program Files\kdenlive\bin\ffprobe.exe"
RAW = os.environ.get("SF_MEDIA_RAW", r"D:\StrikeForce_Storage\Work\Lot24\media_raw")
FILMS = os.environ.get("SF_MEDIA_FILMS", r"D:\StrikeForce_Storage\Work\Lot24\films")
PKG = os.environ.get("SF_MEDIA_JOURNALS", r"C:\Dev\Projects\StrikeForce\Saved\Lot24\package")
OUT = os.environ.get("SF_MEDIA_OUT", r"C:\Dev\Projects\StrikeForce\Docs\Media")
FPS = 60
FONT = r"C:\Program Files\Epic Games\UE_5.6\Engine\Content\Slate\Fonts\Roboto-Bold.ttf"


def run(args, **kw):
    return subprocess.run(args, capture_output=True, **kw)


def journal(tag):
    return json.load(open(os.path.join(PKG, tag + ".json"), encoding="utf-8"))


def event_time(j, kind):
    for t, k, detail in j["events"]:
        if k == kind:
            return t, detail
    return None, None


def film_folder(tag):
    return os.path.join(FILMS, tag)


def film_frames(tag):
    return len([f for f in os.listdir(film_folder(tag)) if f.startswith("s_") and f.endswith(".jpg")])


def film_t0(tag):
    """Match time of the first frame of the film"""
    t, detail = event_time(journal(tag), "film_start")
    # the first frame is the one taken at the start of the match, frame number `detail`
    return t - int(detail) / FPS


def frames_input(tag, start, length=None):
    """The arguments of ffmpeg that read the film from `start` seconds on (film time)"""
    first = int(round(start * FPS))
    args = ["-start_number", str(first), "-framerate", str(FPS), "-i", os.path.join(film_folder(tag), "s_%05d.jpg")]
    return args, first


def read_wav(path):
    with wave.open(path, "rb") as w:
        n, ch, width, rate = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        data = w.readframes(n)
    dtype = {2: np.int16, 4: np.int32}[width]
    x = np.frombuffer(data, dtype=dtype).astype(np.float32) / float(np.iinfo(dtype).max)
    return x.reshape(-1, ch).mean(axis=1), rate


def video_flash(tag, seconds=None):
    """Mean brightness of the lower right of each frame (where the muzzle of the weapon is), 64 x 36 per frame"""
    args = [FF, "-v", "error"] + frames_input(tag, 0.0)[0]
    if seconds:
        args += ["-frames:v", str(int(seconds * FPS))]
    args += ["-vf", "crop=iw/2:ih/2:iw/2:ih/2,scale=64:36,format=gray", "-f", "rawvideo", "-"]
    data = run(args).stdout
    frames = np.frombuffer(data, dtype=np.uint8).reshape(-1, 36 * 64)
    return frames.mean(axis=1).astype(np.float32)


def onset(x):
    d = np.diff(x, prepend=x[:1])
    d[d < 0] = 0.0
    return (d - d.mean()) / (d.std() + 1e-6)


def sound_offset(tag):
    """Film time of the first sample of the sound, from the journal (both start on the frame where the match starts)"""
    j = journal(tag)
    t_audio, _ = event_time(j, "audio_start")
    return t_audio - film_t0(tag)


def shot_frames(tag):
    """Frames of the film where the player fired (journal events shot, Lot 24), or an empty list"""
    return [int(detail) for t, kind, detail in journal(tag)["events"] if kind == "shot"]


def align(tag, verbose=True, seconds=None):
    """Offset left between the sound and the film once the journal has placed the sound: about zero.
    The shots of the player, logged with the number of their frame, against the rises of the sound (the shot of the
    player is the loudest sound at its moment); without logged shots, the flash of the muzzle on the frames"""
    coarse = sound_offset(tag)
    sound, rate = read_wav(os.path.join(PKG, tag + "_audio.wav"))
    hop = rate // FPS
    n = len(sound) // hop * hop
    env = np.sqrt(np.add.reduceat(sound[:n] ** 2, np.arange(0, n, hop)) / hop)
    a = onset(20.0 * np.log10(env + 1e-6))
    shots = shot_frames(tag)
    if shots:
        v = np.zeros(film_frames(tag), dtype=np.float32)
        for f in shots:
            if 0 <= f < len(v):
                v[f] = 1.0
        source = "%d logged shots" % len(shots)
    else:
        v = onset(video_flash(tag, seconds))
        source = "muzzle flash"
    best, best_lag, scores = -1e9, 0, {}
    base = int(round(coarse * FPS))
    for lag in range(base - 30, base + 31):
        # sound frame k is film frame k + lag
        if lag >= 0:
            m = min(len(a), len(v) - lag)
            score = float(np.dot(a[:m], v[lag:lag + m])) / max(m, 1)
        else:
            m = min(len(a) + lag, len(v))
            score = float(np.dot(a[-lag:-lag + m], v[:m])) / max(m, 1)
        scores[lag] = score
        if score > best:
            best, best_lag = score, lag
    others = np.array([sc for l, sc in scores.items() if abs(l - best_lag) > 3])
    peak_z = (best - others.mean()) / (others.std() + 1e-9) if len(others) else 0.0
    # with logged shots: the share of shots with a rise of the sound of 6 dB or more within one frame of them
    hit = None
    if shots:
        db = 20.0 * np.log10(env + 1e-6)
        rises = np.diff(db, prepend=db[:1])
        ok = 0
        for f in shots:
            k = f - best_lag
            if 1 <= k < len(rises) - 1 and rises[k - 1:k + 2].max() >= 6.0:
                ok += 1
        hit = round(ok / len(shots), 2)
    out = {"source": source, "journal_offset_s": round(coarse, 3), "measured_offset_s": round(best_lag / FPS, 3),
           "frames_apart": best_lag - base, "peak_z": round(float(peak_z), 1), "shots_with_a_rise": hit,
           "film_s": round(film_frames(tag) / FPS, 1), "sound_s": round(len(sound) / rate, 1)}
    if verbose:
        print("align", tag, out)
        print("  score by frames apart:", " ".join("%d:%.3f" % (l - base, scores[l]) for l in range(base - 6, base + 7)))
    return out


def windows(tag, length, flag_needed):
    """Windows of the film scored by what the player did in them (match times turned into film times)"""
    j = journal(tag)
    t0 = film_t0(tag)
    ev = [(t - t0, kind, detail) for t, kind, detail in j["events"]]
    film_len = film_frames(tag) / FPS
    best = []
    start = 3.0
    while start + length < film_len - 2.0:
        inside = [e for e in ev if start <= e[0] < start + length]
        kills = sum(1 for e in inside if e[1] == "kill")
        flags = sum(1 for e in inside if e[1] == "flag")
        contacts = sum(1 for e in inside if e[1] == "contact_start")
        deaths = sum(1 for e in inside if e[1] in ("death", "spawn"))
        kill_times = [e[0] for e in inside if e[1] == "kill"]
        streak = any(b - a < 12.0 for a, b in zip(kill_times, kill_times[1:]))
        # the first kill early in the window and the last one not at its very end: the clip shows the fight and after
        lead = min([e[0] - start for e in inside if e[1] == "kill"] or [length])
        tail = min([start + length - e[0] for e in inside if e[1] == "kill"] or [length])
        score = kills * 3.0 + (4.0 if streak else 0.0) + flags * 5.0 + contacts * 0.5 - deaths * 6.0
        score -= 2.0 if lead < 3.0 else 0.0
        score -= 2.0 if tail < 2.0 else 0.0
        if flag_needed and flags == 0:
            score -= 20.0
        best.append((score, start, kills, flags, streak, deaths))
        start += 1.0
    best.sort(reverse=True)
    chosen = []
    for w in best:
        if all(abs(w[1] - c[1]) >= length for c in chosen):
            chosen.append(w)
    return chosen


def cut(tag, start, length, out, sound=True, fades=True):
    """A clip of the film with the sound of the game under it: H.264 (x264, CRF 21, 10 Mbit/s at most), AAC, 1080p60.
    fades=False: no fade at its ends (a piece of the montage, which cross fades its pieces)"""
    fin, first = frames_input(tag, start)
    args = [FF, "-y", "-v", "error"] + fin
    wav = os.path.join(PKG, tag + "_audio.wav")
    has_sound = sound and os.path.exists(wav)
    if has_sound:
        sound_start = start - sound_offset(tag)
        if sound_start >= 0:
            args += ["-ss", "%.4f" % sound_start, "-t", "%.3f" % length, "-i", wav]
        else:
            args += ["-itsoffset", "%.4f" % -sound_start, "-i", wav]
    vf = "fade=t=in:d=0.25,fade=t=out:st=%.3f:d=0.35" % (length - 0.35) if fades else "null"
    args += ["-frames:v", str(int(round(length * FPS))), "-vf", vf, "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-maxrate", "10M", "-bufsize", "20M",
             "-pix_fmt", "yuv420p", "-r", str(FPS)]
    if has_sound:
        fade = "afade=t=in:d=0.3,afade=t=out:st=%.3f:d=0.5" % (length - 0.5) if fades else "anull"
        args += ["-map", "0:v:0", "-map", "1:a:0", "-af", fade, "-c:a", "aac", "-b:a", "192k", "-t", "%.3f" % length]
    args += ["-movflags", "+faststart", out]
    r = run(args)
    if r.returncode != 0:
        print(r.stderr.decode(errors="replace")[-800:])
    print("clip", out, "frames %d to %d" % (first, first + int(round(length * FPS)) - 1),
          os.path.getsize(out) // 1024 if os.path.exists(out) else 0, "KB", "with sound" if has_sound else "silent")


def label_sheet(images, labels, out, columns=6, width=384):
    """Images side by side, `columns` per row, `width` px wide each, each with its label in the top left corner (PIL:
    the ffmpeg of the project has no text filter)"""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(FONT, 16)
    thumbs = []
    for img in images:
        h = int(round(img.height * width / img.width))
        thumbs.append(img.convert("RGB").resize((width, h), Image.LANCZOS))
    h = max(t.height for t in thumbs)
    rows = (len(thumbs) + columns - 1) // columns
    sheet_img = Image.new("RGB", (columns * width, rows * h), (0, 0, 0))
    draw = ImageDraw.Draw(sheet_img)
    for k, (t, text) in enumerate(zip(thumbs, labels)):
        x, y = (k % columns) * width, (k // columns) * h
        sheet_img.paste(t, (x, y))
        box = draw.textbbox((x + 6, y + 4), text, font=font)
        draw.rectangle((box[0] - 3, box[1] - 2, box[2] + 3, box[3] + 2), fill=(0, 0, 0))
        draw.text((x + 6, y + 4), text, font=font, fill=(255, 255, 255))
    sheet_img.save(out, quality=90)
    return out


def frames_sheet(tag, start, count, every, out):
    """`count` frames of the film from `start` s, one every `every` frames, 6 per row, with their film time"""
    from PIL import Image
    first = int(round(start * FPS))
    numbers = [first + k * every for k in range(count)]
    images = [Image.open(os.path.join(film_folder(tag), "s_%05d.jpg" % n)) for n in numbers]
    label_sheet(images, ["%.2f s  #%d" % (n / FPS, n) for n in numbers], out)
    print("frames", out)


def sheet(video, every=2.5, out=None):
    """Frames of a video every `every` seconds, 6 per row, 384 px wide each, with their time"""
    from PIL import Image
    info = run([PROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video]).stdout.decode().strip()
    duration = float(info or 0)
    out = out or os.path.splitext(video)[0] + "_sheet.jpg"
    times = [k * every for k in range(max(1, int(duration / every)))]
    images = []
    for t in times:
        data = run([FF, "-v", "error", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1", "-vf", "scale=384:-2", "-f", "image2pipe", "-c:v", "png", "-"]).stdout
        import io
        images.append(Image.open(io.BytesIO(data)))
    label_sheet(images, ["%.1f s" % t for t in times], out)
    print("sheet", out)
    return out


def card(out, title, subtitle="", lines=(), position="center"):
    """A 1920 x 1080 PNG with transparency: the title in Roboto Black, a subtitle and lines under it, on a dark band
    that fades at its edges, to lay over the film (montage)"""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    fonts = os.path.dirname(FONT)
    big = ImageFont.truetype(os.path.join(fonts, "Roboto-Black.ttf"), 132)
    mid = ImageFont.truetype(os.path.join(fonts, "Roboto-Medium.ttf"), 40)
    small = ImageFont.truetype(os.path.join(fonts, "Roboto-Regular.ttf"), 30)
    W, H = 1920, 1080
    texts = [(title, big, (255, 255, 255), 18)]
    if subtitle:
        texts.append((subtitle, mid, (236, 142, 52), 30))
    texts += [(line, small, (225, 225, 225), 14) for line in lines]
    heights = []
    for text, font, color, gap in texts:
        box = font.getbbox(text)
        heights.append(box[3] - box[1])
    total = sum(heights) + sum(t[3] for t in texts[1:])
    top = (H - total) // 2 if position == "center" else H - total - 150
    band = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(band)
    d.rectangle((0, top - 80, W, top + total + 80), fill=215)
    band = band.filter(ImageFilter.GaussianBlur(55))
    img = Image.new("RGBA", (W, H), (8, 10, 12, 0))
    img.putalpha(band)
    draw = ImageDraw.Draw(img)
    y = top
    for (text, font, color, gap), h in zip(texts, heights):
        box = draw.textbbox((0, 0), text, font=font)
        x = (W - (box[2] - box[0])) // 2 - box[0]
        draw.text((x, y - box[1]), text, font=font, fill=color + (255,))
        y += h + gap
    # the letter spacing of the title is that of the font; a thin orange rule under the title, as in the menu
    img.save(out)
    print("card", out)
    return out


def montage(out, clips, fade=0.5, title=None, end=None, title_s=3.5, end_s=4.5, bitrate="10M"):
    """The clips one after the other with a cross fade of picture and sound; a title card over the first seconds and an
    end card over the last ones, each fading in and out over the film"""
    durations = []
    for c in clips:
        durations.append(float(run([PROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", c]).stdout.decode().strip()))
    args = [FF, "-y", "-v", "error"]
    for c in clips:
        args += ["-i", c]
    vf, af, last_v, last_a, t = [], [], "[0:v]", "[0:a]", durations[0]
    for k in range(1, len(clips)):
        vf.append("%s[%d:v]xfade=transition=fade:duration=%g:offset=%.3f[v%d]" % (last_v, k, fade, t - fade, k))
        af.append("%s[%d:a]acrossfade=d=%g[a%d]" % (last_a, k, fade, k))
        last_v, last_a = "[v%d]" % k, "[a%d]" % k
        t += durations[k] - fade
    n = len(clips)
    if title:
        args += ["-loop", "1", "-t", "%.3f" % title_s, "-i", title]
        vf.append("[%d:v]format=rgba,fade=t=in:st=0:d=0.4:alpha=1,fade=t=out:st=%.3f:d=0.8:alpha=1[tc]" % (n, title_s - 0.8))
        vf.append("%s[tc]overlay=0:0:eof_action=pass[vt]" % last_v)
        last_v = "[vt]"
        n += 1
    if end:
        args += ["-loop", "1", "-t", "%.3f" % end_s, "-i", end]
        vf.append("[%d:v]format=rgba,fade=t=in:st=0:d=0.8:alpha=1,setpts=PTS+%.3f/TB[ec]" % (n, t - end_s))
        vf.append("%s[ec]overlay=0:0:eof_action=pass[ve]" % last_v)
        last_v = "[ve]"
        n += 1
    vf.append("%sfade=t=out:st=%.3f:d=0.6[vout]" % (last_v, t - 0.6))
    af.append("%safade=t=out:st=%.3f:d=0.8[aout]" % (last_a, t - 0.8))
    args += ["-filter_complex", ";".join(vf + af), "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "20",
             "-maxrate", bitrate, "-bufsize", "20M", "-pix_fmt", "yuv420p", "-r", "60", "-c:a", "aac", "-b:a", "192k", "-t", "%.3f" % t,
             "-movflags", "+faststart", out]
    r = run(args)
    if r.returncode != 0:
        print(r.stderr.decode(errors="replace")[-1500:])
    print("montage", out, round(t, 1), "s", os.path.getsize(out) // 1024 if os.path.exists(out) else 0, "KB")


def gif(video, start, length, out, width=640, fps=15):
    """A GIF with its own palette, made smaller until it is under 10 MB"""
    for w, f in ((width, fps), (width, 12), (560, 12), (480, 12), (480, 10), (400, 10)):
        pal = out + ".palette.png"
        run([FF, "-y", "-v", "error", "-ss", str(start), "-t", str(length), "-i", video, "-vf", "fps=%d,scale=%d:-1:flags=lanczos,palettegen=stats_mode=diff" % (f, w), pal])
        run([FF, "-y", "-v", "error", "-ss", str(start), "-t", str(length), "-i", video, "-i", pal, "-lavfi",
             "fps=%d,scale=%d:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" % (f, w), out])
        os.remove(pal)
        size = os.path.getsize(out)
        print("gif", out, w, "px", f, "fps", size // 1024, "KB")
        # under 10 MB in decimal units, with a margin
        if size < 9500000:
            return
    print("WARNING", out, "still over 10 MB")


def stills(tag, folder, times):
    """Frames of the film at these film times, as PNG"""
    os.makedirs(folder, exist_ok=True)
    for k, t in enumerate(times):
        frame = int(round(t * FPS))
        out = os.path.join(folder, "%s_%02d.png" % (tag, k))
        run([FF, "-y", "-v", "error", "-i", os.path.join(film_folder(tag), "s_%05d.jpg" % frame), out])
        print("still", out, "frame", frame)


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "align":
        align(sys.argv[2])
    elif cmd == "clips":
        tag = sys.argv[2]
        count = int(sys.argv[3]) if len(sys.argv) > 3 else 2
        length = float(sys.argv[4]) if len(sys.argv) > 4 else 30.0
        flag = len(sys.argv) > 5 and sys.argv[5] == "flag"
        chosen = windows(tag, length, flag)
        os.makedirs(os.path.join(RAW, "clips"), exist_ok=True)
        for k, (score, start, kills, flags, streak, deaths) in enumerate(chosen[:count]):
            print("window %d: %.0f s to %.0f s, score %.1f, kills %d, flags %d, streak %s, deaths %d" % (k, start, start + length, score, kills, flags, streak, deaths))
            cut(tag, start, length, os.path.join(RAW, "clips", "%s_clip%d.mp4" % (tag, k)))
    elif cmd == "cut":
        cut(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5])
    elif cmd == "sheet":
        sheet(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 2.5)
    elif cmd == "frames":
        frames_sheet(sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
    elif cmd == "montage":
        # montage <out> [--title card.png] [--end card.png] <clip> ...
        rest, title, end = sys.argv[3:], None, None
        while rest and rest[0].startswith("--"):
            if rest[0] == "--title":
                title = rest[1]
            elif rest[0] == "--end":
                end = rest[1]
            rest = rest[2:]
        montage(sys.argv[2], rest, title=title, end=end)
    elif cmd == "card":
        # card <out.png> <title> [<subtitle> [<line> ...]]
        card(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "", sys.argv[5:])
    elif cmd == "gif":
        gif(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5], int(sys.argv[6]) if len(sys.argv) > 6 else 640)
    elif cmd == "stills":
        stills(sys.argv[2], sys.argv[3], [float(t) for t in sys.argv[4:]])


if __name__ == "__main__":
    main()
