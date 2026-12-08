"""
Lot 9: listening selection of the Strike Force sounds, outside the repository (the sources can't be redistributed).
    python Tools/Audio/render_preview.py <prepared folder> <preview folder> [<in game recordings folder>]
For each cue of Tools/AssetSetup/setup_audio_sounds.py: a few renders of its layers mixed as the cue mixes them
(one random take per layer, layer volumes, cue gain), named after the cue. Shots of the others: close, distant and far
versions (the distance crossfade of the cue, without the distance attenuation). Ambience beds: their first 20 seconds;
spaced events: each take. The in game recordings are copied in 06_EnJeu. INDEX.txt lists everything.
"""
import os
import random
import shutil
import sys

import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "AssetSetup"))
from setup_audio_sounds import SOUNDS  # noqa: E402

GROUP = {"Weapons": "01_Armes", "Footsteps": "02_Pas", "Impacts": "03_Impacts", "Ambience": "04_Ambiance", "UI": "05_Interface"}


def load(path):
    rate, x = wavfile.read(path)
    x = x.astype(np.float32) / 32768.0
    if x.ndim == 1:
        x = x[:, None]
    return rate, np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x


def mix(parts):
    length = max(len(p) for p in parts)
    out = np.zeros((length, 2), np.float32)
    for p in parts:
        out[:len(p)] += p
    peak = float(np.max(np.abs(out)))
    return out * (0.89 / peak) if peak > 0.89 else out


def write(path, x, rate=48000):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wavfile.write(path, rate, (np.clip(x, -1, 1) * 32767).astype(np.int16))


def layer_weight(layer, distance):
    """Weight of a layer at a distance, as the distance crossfade node computes it"""
    fin, fout = layer.get("fade_in", (0, 0)), layer.get("fade_out", (0, 0))
    w = 1.0
    if fin[1] > 0:
        w *= float(np.clip((distance - fin[0]) / max(1.0, fin[1] - fin[0]), 0.0, 1.0))
    if fout[1] > 0:
        w *= float(np.clip((fout[1] - distance) / max(1.0, fout[1] - fout[0]), 0.0, 1.0))
    return w


def main():
    prepared, out = sys.argv[1], sys.argv[2]
    recordings = sys.argv[3] if len(sys.argv) > 3 else ""
    if os.path.isdir(out):
        shutil.rmtree(out)
    random.seed(9)
    index = ["Strike Force - préécoute du Lot 9. Usage interne : ces fichiers ne doivent pas être redistribués (licences Lyra et Sonniss, Docs/Audio.md).", ""]
    for spec in SOUNDS:
        group = GROUP[spec["folder"]]
        name = spec["name"]
        gain = spec.get("gain", 1.0)
        if spec.get("loop"):
            rate, x = load(os.path.join(prepared, spec["layers"][0]["files"][0]))
            write(os.path.join(out, group, name + "_20s.wav"), x[: 20 * rate] * gain, rate)
            index.append("%-12s %-26s boucle, 20 premières secondes de %s" % (group, name, spec["layers"][0]["files"][0]))
            continue
        if spec.get("delay"):
            for i, f in enumerate(spec["layers"][0]["files"]):
                rate, x = load(os.path.join(prepared, f))
                write(os.path.join(out, group, "%s_prise%02d.wav" % (name, i + 1)), x, rate)
            index.append("%-12s %-26s événement espacé (%d à %d s), %d prises" % (group, name, spec["delay"][0], spec["delay"][1], len(spec["layers"][0]["files"])))
            continue
        distances = [("proche", 500.0), ("lointain", 2500.0), ("tres_lointain", 6000.0)] if any(l.get("fade_in") or l.get("fade_out") for l in spec["layers"]) else [("", 0.0)]
        for label, distance in distances:
            for take in range(3):
                parts = []
                for layer in spec["layers"]:
                    weight = layer_weight(layer, distance) * layer.get("volume", 1.0) * gain
                    if weight <= 0:
                        continue
                    rate, x = load(os.path.join(prepared, random.choice(layer["files"])))
                    parts.append(x * weight)
                if parts:
                    suffix = ("_" + label if label else "") + "_%d" % (take + 1)
                    write(os.path.join(out, group, name + suffix + ".wav"), mix(parts))
        index.append("%-12s %-26s %d couches%s" % (group, name, len(spec["layers"]), " (proche, lointain, très lointain)" if distances[0][0] else ""))
    if recordings and os.path.isdir(recordings):
        dest = os.path.join(out, "06_EnJeu")
        os.makedirs(dest, exist_ok=True)
        for f in sorted(os.listdir(recordings)):
            shutil.copy(os.path.join(recordings, f), dest)
        index.append("")
        index.append("06_EnJeu : sortie réelle du jeu enregistrée pendant les tests (mix complet, volumes 100 %).")
    with open(os.path.join(out, "INDEX.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(index) + "\n")
    print("\n".join(index))


if __name__ == "__main__":
    main()
