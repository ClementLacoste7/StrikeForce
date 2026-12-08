"""
Lot 9: prepares the source sounds of Strike Force before their import in Unreal (Tools/AssetSetup/setup_audio.py).
Python 3 with numpy and scipy, outside Unreal:
    python Tools/Audio/prepare_sounds.py <output folder> [--report report.txt]
The sources and what to do with each are in Tools/Audio/sound_sources.py (paths of the extracted Lyra waves and of the
Sonniss bundle files, licenses in Docs/Audio.md).

For each file:
- read (16 or 24 bit PCM, or float), converted to float, resampled to 48 kHz (some sources are 96 or 192 kHz: twice to
  four times the memory for nothing audible), rumble and DC offset removed (high pass at 25 Hz);
- 3D sounds folded to mono: Unreal spatializes mono sources; the player's own shot and the interface stay stereo;
- optional excerpt (start and length in seconds) for long recordings, or slices: the separate hits of a long recording,
  found on the level envelope, each cut from just before its onset (several takes from one file);
- silence trimmed at both ends (below -60 dBFS), fades of a few milliseconds so nothing clicks;
- ambience loops: the end crossfaded into the start (equal power), so the loop has no seam;
- Lyra waves keep their levels (the layers of a shot were balanced together), all lowered by 2 dB; the others are
  peak normalized to the level of its family, leaving headroom for the mix (gunshots -1 dBFS, impacts -3,
  footsteps -6, handling -4, ambience events -6, interface -9); ambience beds by their average level (RMS -26 dBFS,
  peak at -6 dBFS at most);
- written as 16 bit PCM with triangular dither, in the sub folder of its Unreal folder (Weapons, Footsteps...).
The report lists every file with its duration, peak and RMS level before and after.
"""
import math
import os
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfiltfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sound_sources import FILES  # noqa: E402

PEAK_DB = {"gunshot": -1.0, "gunshot_own": -1.0, "impact": -3.0, "footstep": -6.0, "foley": -4.0, "ambience_bed": -12.0,
           "ambience_event": -6.0, "ui": -9.0}
SILENCE_DB = -60.0
BED_RMS_DB = -26.0
KEEP_LEVEL_TRIM_DB = -2.0
RATE = 48000


def db(x):
    return 20.0 * math.log10(max(x, 1e-9))


def read(path):
    rate, data = wavfile.read(path)
    if data.dtype == np.int16:
        x = data.astype(np.float32) / 32768.0
    elif data.dtype == np.int32:
        x = data.astype(np.float32) / 2147483648.0
    elif data.dtype == np.uint8:
        x = (data.astype(np.float32) - 128.0) / 128.0
    else:
        x = data.astype(np.float32)
    if x.ndim == 1:
        x = x[:, None]
    return rate, x


def write(path, rate, x):
    # triangular dither at the 16 bit level, then clip guard
    noise = (np.random.random_sample(x.shape) - np.random.random_sample(x.shape)) / 32768.0
    y = np.clip(x + noise, -1.0, 32767.0 / 32768.0)
    wavfile.write(path, rate, (y * 32768.0).astype(np.int16))


def trim(x, rate):
    level = np.max(np.abs(x), axis=1)
    threshold = 10.0 ** (SILENCE_DB / 20.0)
    loud = np.nonzero(level > threshold)[0]
    if len(loud) == 0:
        return x
    start = max(0, loud[0] - int(0.002 * rate))
    end = min(len(x), loud[-1] + int(0.02 * rate))
    return x[start:end]


def fades(x, rate, fade_in=0.002, fade_out=0.010):
    n_in, n_out = min(len(x), int(fade_in * rate)), min(len(x), int(fade_out * rate))
    if n_in > 0:
        x[:n_in] *= np.linspace(0.0, 1.0, n_in)[:, None]
    if n_out > 0:
        x[-n_out:] *= np.linspace(1.0, 0.0, n_out)[:, None]
    return x


def seamless_loop(x, rate, crossfade=2.0):
    """The last 'crossfade' seconds fade into the first ones (equal power): the loop restarts without a seam"""
    n = min(int(crossfade * rate), len(x) // 3)
    head, body, tail = x[:n], x[n:len(x) - n], x[len(x) - n:]
    t = np.linspace(0.0, 1.0, n)[:, None]
    mixed = tail * np.cos(t * math.pi / 2) + head * np.sin(t * math.pi / 2)
    return np.concatenate([body, mixed])


def to_rate(x, rate):
    if rate == RATE:
        return x
    g = math.gcd(RATE, rate)
    return resample_poly(x, RATE // g, rate // g, axis=0).astype(np.float32)


def high_pass(x):
    sos = butter(2, 25.0, "highpass", fs=RATE, output="sos")
    return sosfiltfilt(sos, x, axis=0).astype(np.float32)


def low_pass(x, cutoff):
    sos = butter(2, cutoff, "lowpass", fs=RATE, output="sos")
    return sosfiltfilt(sos, x, axis=0).astype(np.float32)


def find_slices(x, count, length, min_gap):
    """Onsets of the separate hits: the 10 ms level rises above a third of the loudest, after a quieter stretch"""
    m = np.max(np.abs(x), axis=1)
    win = int(0.01 * RATE)
    n = len(m) // win
    env = m[:n * win].reshape(n, win).max(axis=1)
    threshold = env.max() / 3.0
    quiet = env.max() / 8.0
    onsets, armed, last = [], True, -1e9
    for i, v in enumerate(env):
        if armed and v > threshold and (i - last) * 0.01 >= min_gap:
            onsets.append((i, float(env[i:i + int(length / 0.01)].max())))
            armed, last = False, i
        elif not armed and v < quiet:
            armed = True
    # the strongest hits, within 12 dB of the loudest, in time order
    strongest = sorted(onsets, key=lambda o: -o[1])
    keep = [o for o in strongest if o[1] > strongest[0][1] / 4.0][:count] if strongest else []
    cuts = []
    for i, _ in sorted(keep):
        a = max(0, i * win - int(0.01 * RATE))
        cuts.append(x[a:a + int(length * RATE)])
    return cuts


def rms_db(x):
    return db(float(np.sqrt(np.mean(np.square(x)))))


def finish(x, spec, family):
    if family == "ambience_bed":
        x = seamless_loop(x, RATE)
    else:
        x = trim(x, RATE)
        x = fades(x, RATE, fade_out=spec.get("fade_out", 0.010))
    peak = float(np.max(np.abs(x)))
    if peak <= 0:
        return x
    # Lyra layers keep the levels they were mixed at (the balance between the punch, the body and the tail of a shot),
    # all lowered by the same 2 dB: the high pass filter makes a few peaks go just over full scale
    if spec.get("keep_level"):
        return x * (10.0 ** (KEEP_LEVEL_TRIM_DB / 20.0))
    target = 10.0 ** (spec.get("peak_db", PEAK_DB[family]) / 20.0)
    gain = target / peak
    # ambience beds by their average level (they all sit at the same loudness), the peak capped at -6 dBFS
    if family == "ambience_bed":
        rms = float(np.sqrt(np.mean(np.square(x))))
        gain = min(10.0 ** (spec.get("rms_db", BED_RMS_DB) / 20.0) / max(rms, 1e-9), 10.0 ** (-6.0 / 20.0) / peak)
    return x * gain


def process(spec, source_root, out_dir):
    path = os.path.join(source_root, spec["source"])
    rate, x = read(path)
    before = (len(x) / rate, db(float(np.max(np.abs(x)))), rms_db(x))
    x = high_pass(to_rate(x, rate))
    if spec.get("low_pass"):
        x = low_pass(x, spec["low_pass"])
    if "start" in spec:
        a = int(spec["start"] * RATE)
        x = x[a:min(a + int(spec.get("length", 1e9) * RATE), len(x))]
    if spec.get("mono", True) and x.shape[1] > 1:
        x = np.mean(x, axis=1, keepdims=True)
    family = spec["family"]
    pieces = find_slices(x, **spec["slices"]) if "slices" in spec else [x]
    lines = []
    for index, piece in enumerate(pieces):
        y = finish(piece.copy(), spec, family)
        name = spec["name"] + ("_%02d" % (index + 1) if "slices" in spec else "")
        out = os.path.join(out_dir, name + ".wav")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        write(out, RATE, y)
        after = (len(y) / RATE, db(float(np.max(np.abs(y)))), rms_db(y))
        lines.append("%-48s %-14s %6.2f s -> %6.2f s | peak %6.1f -> %6.1f dBFS | RMS %6.1f -> %6.1f dBFS | %d -> %d Hz %s | %s" % (
            name, family, before[0], after[0], before[1], after[1], before[2], after[2], rate, RATE, "mono" if y.shape[1] == 1 else "stereo", spec["source"]))
    return chr(10).join(lines)


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    lines = []
    for spec in FILES:
        try:
            lines.append(process(spec, spec["root"], out_dir))
        except Exception as error:
            lines.append("FAILED %s: %s" % (spec["name"], error))
    report = "\n".join(lines)
    print(report)
    if "--report" in sys.argv:
        with open(sys.argv[sys.argv.index("--report") + 1], "w", encoding="utf-8") as f:
            f.write(report + "\n")


if __name__ == "__main__":
    main()
