# Strike Force - Lot 21: turns the raw lines of the announcer (Tools/Audio/make_lot21_announcer.ps1) into a radio voice.
#   silence trimmed, voice lowered a little, band of a radio (300 to 3400 Hz), compressed and slightly saturated,
#   a squelch of noise at the start and a click at the end, a faint hiss under the words, the same loudness for every
#   line. 48 kHz, 16 bits, mono.
# Usage: python process_lot21_announcer.py <folder of the raw WAV> <output folder>
# Output: SW_SF_VO_<line>.wav, imported by Tools/AssetSetup/setup_lot21_audio.py
import os
import sys
import wave

import numpy as np
from scipy import signal

RATE = 48000
PITCH = 0.94          # under 1: lower and slower
PEAK_DB = -3.0
RMS_DB = -15.0      # level of the words


def read_wav(path):
    with wave.open(path, "rb") as w:
        rate = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(axis=1)
    return rate, data


def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes())


def trim(x, rate, floor=0.012, pad=0.03):
    env = np.abs(x)
    idx = np.where(env > floor)[0]
    if len(idx) == 0:
        return x
    a = max(idx[0] - int(pad * rate), 0)
    b = min(idx[-1] + int(pad * rate), len(x))
    return x[a:b]


def compress(x, threshold=0.18, ratio=4.0, attack=0.004, release=0.12):
    env = np.zeros_like(x)
    level = 0.0
    ka = np.exp(-1.0 / (attack * RATE))
    kr = np.exp(-1.0 / (release * RATE))
    for i, v in enumerate(np.abs(x)):
        k = ka if v > level else kr
        level = k * level + (1.0 - k) * v
        env[i] = level
    gain = np.ones_like(x)
    over = env > threshold
    gain[over] = (threshold + (env[over] - threshold) / ratio) / env[over]
    return x * gain


def radio(x, rate, seed):
    rng = np.random.default_rng(seed)
    x = trim(x, rate)
    # to 48 kHz, a little slower and lower
    up, down = RATE, int(round(rate * PITCH))
    g = np.gcd(up, down)
    x = signal.resample_poly(x, up // g, down // g)
    x = x / max(np.max(np.abs(x)), 1e-6)
    # the band of a radio, a peak of presence around 2 kHz
    sos = signal.butter(4, [300.0, 3400.0], btype="bandpass", fs=RATE, output="sos")
    x = signal.sosfilt(sos, x)
    b, a = signal.iirpeak(2000.0, 1.2, fs=RATE)
    x = x + 0.5 * signal.lfilter(b, a, x)
    x = x / max(np.max(np.abs(x)), 1e-6)
    x = compress(x)
    x = np.tanh(x * 2.4) / np.tanh(2.4)
    # hiss under the words, squelch before them, click after them
    hiss = signal.sosfilt(sos, rng.standard_normal(len(x))) * 0.012
    x = x + hiss
    head = signal.sosfilt(sos, rng.standard_normal(int(0.07 * RATE))) * 0.10 * np.linspace(1.0, 0.4, int(0.07 * RATE))
    tail_n = int(0.09 * RATE)
    tail = signal.sosfilt(sos, rng.standard_normal(tail_n)) * 0.09 * np.exp(-np.arange(tail_n) / (0.02 * RATE))
    tail[: int(0.002 * RATE)] += 0.35
    out = np.concatenate([head, np.zeros(int(0.02 * RATE)), x, np.zeros(int(0.03 * RATE)), tail])
    out = signal.sosfilt(signal.butter(2, 3600.0, btype="lowpass", fs=RATE, output="sos"), out)
    fade = int(0.004 * RATE)
    out[:fade] *= np.linspace(0.0, 1.0, fade)
    out[-fade:] *= np.linspace(1.0, 0.0, fade)
    # the same loudness for every line (the words, not the pauses), then the peaks held under the ceiling
    loud = out[np.abs(out) > 0.02 * np.max(np.abs(out))]
    out = out * (10.0 ** (RMS_DB / 20.0)) / max(np.sqrt(np.mean(loud * loud)), 1e-6)
    ceiling = 10.0 ** (PEAK_DB / 20.0)
    return np.tanh(out / ceiling) * ceiling


def main():
    source, target = sys.argv[1], sys.argv[2]
    os.makedirs(target, exist_ok=True)
    names = sorted(f[:-4] for f in os.listdir(source) if f.lower().endswith(".wav"))
    for k, name in enumerate(names):
        rate, data = read_wav(os.path.join(source, name + ".wav"))
        out = radio(data, rate, 100 + k)
        write_wav(os.path.join(target, "SW_SF_VO_%s.wav" % name), out)
        rms = np.sqrt(np.mean(out * out))
        print("%-24s %.2f s, peak %.1f dBFS, rms %.1f dBFS" % (name, len(out) / RATE, 20 * np.log10(np.max(np.abs(out))), 20 * np.log10(rms)))
    print("%d lines" % len(names))


if __name__ == "__main__":
    main()
