# Strike Force - synthesized weapon foley
#
# Generates the handling and impact sounds of Content/Weapons/Shared/Audio as 48 kHz 16 bit mono WAV files:
# dry fire, magazine out / in, bolt release, equip, impacts on concrete, metal and bodies.
# They are procedural placeholders (filtered noise, transients and metal resonances), meant to be replaced
# by recorded foley. Deterministic: the same seed gives the same files.
#
# Usage: python synth_weapon_foley.py <output folder>     (needs numpy)

import os
import sys
import wave

import numpy as np

RATE = 48000
rng = np.random.default_rng(1977)


def t_axis(duration):
    return np.arange(int(duration * RATE)) / RATE


def env_exp(duration, decay, attack=0.0005):
    t = t_axis(duration)
    env = np.exp(-t / decay)
    if attack > 0:
        env *= np.clip(t / attack, 0.0, 1.0)
    return env


def biquad(x, kind, freq, q=0.707):
    """RBJ cookbook biquad: lowpass, highpass or bandpass (constant peak gain)."""
    w0 = 2 * np.pi * freq / RATE
    alpha = np.sin(w0) / (2 * q)
    cos = np.cos(w0)
    if kind == "lp":
        b = [(1 - cos) / 2, 1 - cos, (1 - cos) / 2]
    elif kind == "hp":
        b = [(1 + cos) / 2, -(1 + cos), (1 + cos) / 2]
    else:
        b = [alpha, 0.0, -alpha]
    a = [1 + alpha, -2 * cos, 1 - alpha]
    b = [v / a[0] for v in b]
    a = [1.0, a[1] / a[0], a[2] / a[0]]
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for i, xi in enumerate(x):
        yi = b[0] * xi + b[1] * x1 + b[2] * x2 - a[1] * y1 - a[2] * y2
        x2, x1, y2, y1 = x1, xi, y1, yi
        y[i] = yi
    return y


def noise(duration):
    return rng.standard_normal(int(duration * RATE))


def modes(duration, freqs, decays, gains, detune=0.0):
    """Inharmonic metal resonances."""
    t = t_axis(duration)
    out = np.zeros_like(t)
    for f, d, g in zip(freqs, decays, gains):
        f = f * (1 + rng.uniform(-detune, detune))
        out += g * np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi)) * np.exp(-t / d)
    return out


def click(duration, freq, decay, gain=1.0):
    """Short filtered noise transient."""
    return biquad(noise(duration) * env_exp(duration, decay), "bp", freq, 1.2) * gain


def thump(duration, freq, decay, gain=1.0):
    t = t_axis(duration)
    sweep = freq * (1 + 0.6 * np.exp(-t / 0.01))
    phase = 2 * np.pi * np.cumsum(sweep) / RATE
    return np.sin(phase) * np.exp(-t / decay) * np.clip(t / 0.001, 0, 1) * gain


def mix(*parts):
    """Sums signals of different lengths, padding the shorter ones with silence."""
    out = np.zeros(max(len(p) for p in parts))
    for p in parts:
        out[:len(p)] += p
    return out


def place(total, part, at):
    # short fade out so a segment never stops abruptly (that would click)
    part = np.array(part, dtype=float)
    fade = min(len(part), int(0.006 * RATE))
    if fade > 0:
        part[-fade:] *= np.linspace(1.0, 0.0, fade)
    start = int(at * RATE)
    end = min(len(total), start + len(part))
    total[start:end] += part[:end - start]


def finish(x, peak_db=-3.0, fade=0.01):
    x = x - np.mean(x)
    n = int(fade * RATE)
    if n > 0:
        x[-n:] *= np.linspace(1, 0, n)
    peak = np.max(np.abs(x)) or 1.0
    return x / peak * (10 ** (peak_db / 20))


def write(folder, name, x):
    path = os.path.join(folder, name + ".wav")
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(data.tobytes())
    print("wrote", path, "%.2fs" % (len(x) / RATE))


def dry_fire():
    out = np.zeros(int(0.16 * RATE))
    place(out, mix(click(0.03, 3800, 0.0015, 1.0), modes(0.03, [2150, 3720, 5900], [0.012, 0.008, 0.005], [0.25, 0.2, 0.12])), 0.0)
    place(out, mix(click(0.025, 2600, 0.0012, 0.45), modes(0.025, [1800, 3100], [0.006, 0.004], [0.12, 0.08])), 0.045)
    return finish(out, -4)


def mag_out():
    out = np.zeros(int(0.42 * RATE))
    place(out, click(0.03, 3200, 0.002, 0.8), 0.0)
    slide = biquad(noise(0.11), "bp", 1700, 0.9) * np.sin(np.linspace(0, np.pi, int(0.11 * RATE))) * 0.35
    place(out, slide, 0.02)
    place(out, modes(0.3, [1150, 2480, 3900, 5200], [0.06, 0.04, 0.03, 0.02], [0.35, 0.25, 0.15, 0.1], 0.02) * env_exp(0.3, 0.08), 0.1)
    place(out, click(0.03, 2200, 0.003, 0.5), 0.12)
    return finish(out, -4)


def mag_in():
    out = np.zeros(int(0.36 * RATE))
    place(out, thump(0.12, 140, 0.03, 0.9), 0.0)
    place(out, mix(click(0.05, 2500, 0.003, 1.0), modes(0.2, [1750, 3050, 4400, 6100], [0.05, 0.035, 0.025, 0.015], [0.4, 0.3, 0.2, 0.1], 0.02)), 0.0)
    place(out, mix(click(0.03, 4200, 0.0015, 0.7), modes(0.08, [2900, 5300], [0.02, 0.012], [0.2, 0.1])), 0.028)
    return finish(out, -3)


def bolt_release():
    out = np.zeros(int(0.5 * RATE))
    place(out, click(0.02, 3000, 0.002, 0.5), 0.0)
    place(out, thump(0.15, 95, 0.04, 1.0), 0.055)
    place(out, biquad(noise(0.01) * env_exp(0.01, 0.002), "hp", 1500) * 0.9, 0.055)
    place(out, modes(0.4, [680, 1640, 2870, 4210, 5900], [0.14, 0.1, 0.07, 0.05, 0.03], [0.35, 0.3, 0.25, 0.15, 0.08], 0.02), 0.055)
    place(out, modes(0.3, [7400, 8900], [0.06, 0.04], [0.05, 0.04]), 0.06)
    return finish(out, -3)


def equip():
    out = np.zeros(int(0.48 * RATE))
    rustle = biquad(noise(0.35), "lp", 2200) * np.sin(np.linspace(0, np.pi, int(0.35 * RATE))) ** 1.5 * 0.5
    place(out, rustle, 0.0)
    for at, f in ((0.1, 2600), (0.19, 3400), (0.27, 2100)):
        place(out, mix(click(0.03, f, 0.002, 0.55), modes(0.06, [f * 0.8, f * 1.6], [0.015, 0.01], [0.1, 0.06], 0.05)), at)
    place(out, thump(0.1, 160, 0.025, 0.35), 0.3)
    return finish(out, -5)


def impact_concrete():
    out = np.zeros(int(0.32 * RATE))
    place(out, biquad(noise(0.015) * env_exp(0.015, 0.0025), "hp", 900) * 1.0, 0.0)
    place(out, thump(0.08, 180, 0.018, 0.7), 0.0)
    debris = np.zeros(int(0.25 * RATE))
    for _ in range(18):
        at = rng.uniform(0.01, 0.2)
        place(debris, click(0.01, rng.uniform(2500, 6000), 0.0008, rng.uniform(0.05, 0.25)), at)
    place(out, biquad(debris, "lp", 7000) * env_exp(0.25, 0.08), 0.005)
    return finish(out, -3)


def impact_metal():
    out = np.zeros(int(0.45 * RATE))
    place(out, biquad(noise(0.01) * env_exp(0.01, 0.0015), "hp", 2000), 0.0)
    t = t_axis(0.4)
    ring = np.zeros_like(t)
    for f, d, g in ((2350, 0.16, 0.4), (3940, 0.11, 0.3), (6080, 0.07, 0.2), (8300, 0.05, 0.12)):
        glide = f * (1 - 0.04 * (1 - np.exp(-t / 0.08)))
        ring += g * np.sin(2 * np.pi * np.cumsum(glide) / RATE) * np.exp(-t / d)
    place(out, ring, 0.0)
    return finish(out, -3)


def impact_body():
    out = np.zeros(int(0.2 * RATE))
    place(out, thump(0.15, 85, 0.035, 1.0), 0.0)
    place(out, biquad(noise(0.06), "lp", 900) * env_exp(0.06, 0.015) * 0.6, 0.0)
    return finish(out, -4)


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(folder, exist_ok=True)
    write(folder, "SW_Weapon_DryFire", dry_fire())
    write(folder, "SW_Weapon_MagOut", mag_out())
    write(folder, "SW_Weapon_MagIn", mag_in())
    write(folder, "SW_Weapon_BoltRelease", bolt_release())
    write(folder, "SW_Weapon_Equip", equip())
    write(folder, "SW_Impact_Concrete", impact_concrete())
    write(folder, "SW_Impact_Metal", impact_metal())
    write(folder, "SW_Impact_Body", impact_body())


if __name__ == "__main__":
    main()
