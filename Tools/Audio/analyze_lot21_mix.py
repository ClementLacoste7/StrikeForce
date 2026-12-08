# Strike Force - Lot 21: reads the output of the game recorded by the audiomix part of the probe
# (Tools/Tests/lot19_probe.py, SF_AUDIO_RECORD=1) and gives the levels of the mix. Local analysis only (numpy, scipy).
#   shot_005m.wav, shot_035m.wav, shot_070m.wav, shot_100m.wav   three rifle shots of a bot at each distance
#   duck_off.wav, duck_on.wav                                    four shots at 5 m, without and with the announcer speaking
# The general volume of the game was lowered for the recording (SF_AUDIO_MASTER percent): the levels are given as
# recorded and relative to the shot at 5 m, which do not depend on it.
# Usage: python analyze_lot21_mix.py <folder> [json file to write]
import json
import os
import sys
import wave

import numpy as np
from scipy import signal


def read(path):
    with wave.open(path, "rb") as w:
        rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif width == 4:
        data = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    else:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        data = ((b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)) << 8 >> 8).astype(np.float64) / 8388608.0
    return rate, data.reshape(-1, channels).mean(axis=1)


def db(v):
    return round(20.0 * np.log10(max(float(v), 1e-9)), 1)


def loudest(x, rate, window=0.25):
    """RMS of the loudest quarter of a second"""
    n = max(int(window * rate), 1)
    power = np.convolve(x * x, np.ones(n) / n, mode="valid")
    return float(np.sqrt(np.max(power))) if len(power) else 0.0


def band(x, rate, low, high):
    return signal.sosfilt(signal.butter(4, [low, high], btype="bandpass", fs=rate, output="sos"), x)


def centroid(x, rate):
    spectrum = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), 1.0 / rate)
    return float(np.sum(freqs * spectrum) / max(np.sum(spectrum), 1e-20))


def main():
    folder = sys.argv[1]
    out = {"shots": {}, "duck": {}}
    reference = None
    for name in ("shot_005m", "shot_035m", "shot_070m", "shot_100m"):
        path = os.path.join(folder, name + ".wav")
        if not os.path.exists(path):
            continue
        rate, x = read(path)
        peak, rms = float(np.max(np.abs(x))), loudest(x, rate)
        # the part of the file where the shots are: around its loudest quarter of a second
        n = int(0.25 * rate)
        power = np.convolve(x * x, np.ones(n) / n, mode="valid")
        start = int(np.argmax(power))
        entry = {"peak_dbfs": db(peak), "loudest_250ms_dbfs": db(rms), "centroid_hz": round(centroid(x[start:start + n], rate)), "seconds": round(len(x) / rate, 1)}
        if reference is None:
            reference = (peak, rms)
        entry["peak_vs_5m_db"] = round(db(peak) - db(reference[0]), 1)
        entry["level_vs_5m_db"] = round(db(rms) - db(reference[1]), 1)
        out["shots"][name] = entry
    files = {k: os.path.join(folder, "duck_%s.wav" % k) for k in ("off", "on")}
    if all(os.path.exists(p) for p in files.values()):
        levels = {}
        for key, path in files.items():
            rate, x = read(path)
            # above 6 kHz there is the shot and not the voice (the radio voice stops at 3.4 kHz)
            high = band(x, rate, 6000.0, min(12000.0, rate * 0.45))
            voice = band(x, rate, 500.0, 3000.0)
            levels[key] = {"shots_above_6khz_peak_dbfs": db(np.max(np.abs(high))), "shots_above_6khz_loudest_dbfs": db(loudest(high, rate, 0.1)),
                           "voice_band_loudest_dbfs": db(loudest(voice, rate, 0.5)), "peak_dbfs": db(np.max(np.abs(x)))}
        out["duck"] = levels
        out["duck"]["shots_lowered_by_db"] = round(levels["on"]["shots_above_6khz_loudest_dbfs"] - levels["off"]["shots_above_6khz_loudest_dbfs"], 1)
        out["duck"]["expected_db"] = round(20.0 * np.log10(0.75), 1)
    print(json.dumps(out, indent=1))
    if len(sys.argv) > 2:
        json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
