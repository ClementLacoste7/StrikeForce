# Strike Force - Lot 21: the crunch of gravel under a boot, for the steps on the dirt ground of Quarry Outpost.
# Six short slices of a recording of gravel under a tyre (Sonniss GDC 2026, SoundBits, already used for the slide), each one
# shaped as a step: a fast attack, a short decay, the low rumble of the tyre removed. Layered over the generic step in
# SCUE_Step_Dirt by Tools/AssetSetup/setup_lot21_audio.py.
# Usage: python make_lot21_steps.py <gravel recording (WAV)> <output folder>
# Output: SON_GravelCrunch_01.wav to _06.wav, 48 kHz, 16 bits, mono
import os
import sys
import wave

import numpy as np
from scipy import signal

RATE = 48000
LENGTH = 0.17
# starts of the slices in the recording (s): spread over the pass of the tyre, so each crunch is its own
STARTS = (6.4, 8.1, 9.6, 10.5, 11.3, 12.4)


def read_wav(path):
    with wave.open(path, "rb") as w:
        rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        data = ((b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)) << 8 >> 8).astype(np.float64) / 8388608.0
    elif width == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    else:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    data = data.reshape(-1, channels).mean(axis=1)
    if rate != RATE:
        g = np.gcd(RATE, rate)
        data = signal.resample_poly(data, RATE // g, rate // g)
    return data


def main():
    source, target = sys.argv[1], sys.argv[2]
    os.makedirs(target, exist_ok=True)
    data = read_wav(source)
    duration = len(data) / RATE
    band = signal.butter(3, [450.0, 9000.0], btype="bandpass", fs=RATE, output="sos")
    n = int(LENGTH * RATE)
    t = np.arange(n) / RATE
    # the heel lands (fast attack), the grains settle (decay), a second smaller crunch as the sole rolls
    shape = np.clip(t / 0.004, 0.0, 1.0) * (np.exp(-t / 0.035) + 0.45 * np.exp(-((t - 0.075) / 0.028) ** 2))
    for k, start in enumerate(STARTS):
        start = min(start, max(duration - LENGTH - 0.05, 0.0))
        a = int(start * RATE)
        x = signal.sosfilt(band, data[a:a + n + 2400])[2400:2400 + n]
        if len(x) < n:
            x = np.pad(x, (0, n - len(x)))
        x = x * shape
        x[-240:] *= np.linspace(1.0, 0.0, 240)
        x = x / max(np.max(np.abs(x)), 1e-9) * 10.0 ** (-6.0 / 20.0)
        path = os.path.join(target, "SON_GravelCrunch_%02d.wav" % (k + 1))
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((x * 32767.0).astype(np.int16).tobytes())
        spectrum = np.abs(np.fft.rfft(x)) ** 2
        freqs = np.fft.rfftfreq(len(x), 1.0 / RATE)
        print("SON_GravelCrunch_%02d  from %.1f s, rms %.1f dBFS, centroid %.0f Hz" % (k + 1, start, 20 * np.log10(np.sqrt(np.mean(x * x))), np.sum(freqs * spectrum) / np.sum(spectrum)))


if __name__ == "__main__":
    main()
