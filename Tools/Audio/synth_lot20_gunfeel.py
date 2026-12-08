# Strike Force - Lot 20: synthesized sounds of the gun feel pass (numpy only, no recording, no download).
#   SW_SF_Tail_Outdoor_1..3   what the quarry gives back after a shot fired in the open: low roll, slap-backs from the
#                             walls, a diffuse wash. 1.9 s
#   SW_SF_Tail_Indoor_1..3    what a room gives back: a dozen early reflections, the boom of its low modes, a short dense
#                             tail. 0.75 s
#   SW_SF_UI_Hit              dry tick of a shot that hits an enemy. 60 ms
#   SW_SF_UI_Kill             lower, fuller knock of the shot that eliminates. 220 ms
# The tails start with a soft attack: they sit under the recording of the shot and never double its crack.
# Usage: python synth_lot20_gunfeel.py <output folder>
# Then Tools/AssetSetup/setup_lot20_gunfeel.py imports them (SF_LOT20_AUDIO = the same folder).
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synth_weapon_foley import RATE, t_axis, env_exp, biquad, noise, modes, click, thump, mix, place, finish, write


def norm(x):
    peak = np.max(np.abs(x))
    return x / peak if peak > 0 else x


def tail_outdoor(seed):
    rng = np.random.default_rng(seed)
    total = np.zeros(int(1.9 * RATE))
    # the report rolling away over the site
    roll = norm(biquad(biquad(noise(1.3), "lp", 420.0), "hp", 55.0) * env_exp(1.3, 0.30, attack=0.02))
    place(total, roll * 0.9, 0.0)
    # slap-backs from the walls of the quarry: each one later, duller and weaker
    delay = 0.10 * rng.uniform(0.85, 1.15)
    gain = 0.8
    for k in range(5):
        duration = 0.18 + 0.05 * k
        burst = biquad(noise(duration), "bp", 900.0 / (1.0 + 0.35 * k), 0.8) * env_exp(duration, 0.035 + 0.012 * k, attack=0.004 + 0.002 * k)
        burst = norm(biquad(burst, "lp", 3200.0 / (1.0 + 0.5 * k)))
        place(total, burst * gain, delay)
        delay += (0.085 + 0.045 * k) * rng.uniform(0.8, 1.2)
        gain *= 0.62
    # diffuse wash under the echoes
    wash = norm(biquad(biquad(noise(1.75), "bp", 520.0, 0.5), "lp", 1500.0) * env_exp(1.75, 0.50, attack=0.09))
    place(total, wash * 0.55, 0.05)
    return finish(total, -4.0, fade=0.3)


def tail_indoor(seed):
    rng = np.random.default_rng(seed)
    total = np.zeros(int(0.75 * RATE))
    # early reflections: close walls answering within 95 ms
    for _ in range(14):
        at = rng.uniform(0.012, 0.095)
        burst = norm(biquad(noise(0.06), "bp", rng.uniform(600.0, 2600.0), 1.0) * env_exp(0.06, 0.010, attack=0.001))
        place(total, burst * 0.5 * (1.0 - at * 6.0), at)
    # the room booms on its low modes
    boom = norm(modes(0.5, [96.0, 138.0, 187.0, 241.0], [0.16, 0.13, 0.10, 0.08], [1.0, 0.8, 0.55, 0.4], detune=0.04) * np.clip(t_axis(0.5) / 0.012, 0.0, 1.0))
    place(total, boom * 0.8, 0.0)
    # short dense tail
    tail = norm(biquad(biquad(noise(0.62), "bp", 1100.0, 0.5), "lp", 3800.0) * env_exp(0.62, 0.14, attack=0.02))
    place(total, tail * 0.7, 0.02)
    return finish(total, -4.0, fade=0.12)


def ui_hit():
    tick = norm(click(0.05, 3200.0, 0.004))
    t = t_axis(0.06)
    sweep = 900.0 + 1100.0 * np.exp(-t / 0.006)
    body = np.sin(2.0 * np.pi * np.cumsum(sweep) / RATE) * np.exp(-t / 0.014) * np.clip(t / 0.0005, 0.0, 1.0)
    return finish(mix(tick * 0.8, body * 0.6), -8.0, fade=0.004)


def ui_kill():
    low = thump(0.22, 170.0, 0.055)
    knock = norm(modes(0.22, [640.0, 965.0, 1510.0], [0.05, 0.04, 0.03], [1.0, 0.6, 0.35]))
    tick = norm(click(0.05, 2600.0, 0.005))
    return finish(mix(low, knock * 0.45, tick * 0.5), -6.0, fade=0.02)


def describe(name, x):
    """Numbers to check a sound without hearing it: length, peak, loudness over time, where its energy sits"""
    spectrum = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), 1.0 / RATE)
    centroid = float(np.sum(freqs * spectrum) / max(np.sum(spectrum), 1e-12))
    window = int(0.05 * RATE)
    rms = [float(np.sqrt(np.mean(x[i:i + window] ** 2))) for i in range(0, max(1, len(x) - window), window)]
    loudest = max(rms) if rms else 0.0
    half = next((i for i in range(rms.index(loudest), len(rms)) if rms[i] < loudest * 0.1), len(rms)) * 0.05 if rms else 0.0
    print("%-24s %.2f s  peak %.2f  first 20 ms rms %.3f  loudest 50 ms rms %.3f  down 20 dB at %.2f s  centroid %.0f Hz"
          % (name, len(x) / RATE, float(np.max(np.abs(x))), float(np.sqrt(np.mean(x[:int(0.02 * RATE)] ** 2))), loudest, half, centroid))


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(folder, exist_ok=True)
    sounds = [("SW_SF_Tail_Outdoor_%d" % (k + 1), tail_outdoor(2000 + k)) for k in range(3)]
    sounds += [("SW_SF_Tail_Indoor_%d" % (k + 1), tail_indoor(2100 + k)) for k in range(3)]
    sounds += [("SW_SF_UI_Hit", ui_hit()), ("SW_SF_UI_Kill", ui_kill())]
    for name, x in sounds:
        write(folder, name, x)
        describe(name, x)


if __name__ == "__main__":
    main()
