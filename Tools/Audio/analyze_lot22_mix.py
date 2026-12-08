# Strike Force - Lot 22: measures the dynamic mix on the output of the game recorded by the dynmix part of the probe
# (SF_AUDIO_RECORD=1): the same six rifle shots 5 m away with a full health (mix_full.wav), with a low health
# (mix_low.wav) and right after a blast (mix_blast.wav). Local analysis only (numpy, scipy), nothing is listened to and
# nothing leaves this PC.
#   level     of the whole file and of three bands (under 1 kHz, 1 to 4 kHz, over 4 kHz), in dBFS
#   against   the same numbers minus those of the full health file: what the mix takes away
# The low health file also holds the heart (under 300 Hz, in the interface class, not muffled): its low band says
# little, the two others are the ones to read.
# Usage: python analyze_lot22_mix.py <folder of the three files> [--json <file to write>]
import argparse
import json
import os
import wave

import numpy as np
from scipy import signal

BANDS = (("under_1k", None, 1000.0), ("1k_to_4k", 1000.0, 4000.0), ("over_4k", 4000.0, None))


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
    return data.reshape(-1, channels).mean(axis=1), rate


def db(v):
    return round(float(20.0 * np.log10(max(float(v), 1e-9))), 1)


def levels(path):
    x, rate = read(path)
    out = {"seconds": round(len(x) / rate, 2), "all": db(np.sqrt(np.mean(x * x))), "peak": db(np.max(np.abs(x)))}
    for name, low, high in BANDS:
        if low is None:
            sos = signal.butter(6, high, btype="low", fs=rate, output="sos")
        elif high is None:
            sos = signal.butter(6, low, btype="high", fs=rate, output="sos")
        else:
            sos = signal.butter(6, [low, high], btype="band", fs=rate, output="sos")
        y = signal.sosfilt(sos, x)
        out[name] = db(np.sqrt(np.mean(y * y)))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--json", default="")
    args = parser.parse_args()
    out = {}
    for tag in ("mix_full", "mix_low", "mix_blast"):
        path = os.path.join(args.folder, tag + ".wav")
        if os.path.exists(path):
            out[tag] = levels(path)
    full = out.get("mix_full")
    for tag in ("mix_low", "mix_blast"):
        if full and tag in out:
            out[tag + "_against_full"] = {k: round(float(out[tag][k] - full[k]), 1) for k in ("all", "under_1k", "1k_to_4k", "over_4k")}
    low, blast = out.get("mix_low_against_full"), out.get("mix_blast_against_full")
    # the low pass of the low health mix sits at 2.2 kHz, the one of the blast at 700 Hz
    out["criteria"] = {
        "low_health_muffles": bool(low and low["over_4k"] <= -6.0 and low["1k_to_4k"] <= -2.0),
        "blast_deafens": bool(blast and blast["over_4k"] <= -8.0 and blast["1k_to_4k"] <= -6.0),
    }
    for key, value in out.items():
        print(key, value)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
