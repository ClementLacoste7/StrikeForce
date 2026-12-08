# Strike Force - Lot 21: synthesized sounds of the kill streaks and of the objectives (numpy only, no recording, no download).
#   SW_SF_Explosion            blast of an air strike: crack, low boom, rumble and debris. 2.4 s
#   SW_SF_Airstrike_Approach   pass of the aircraft before the blasts: a roar that rises and drops in pitch. 3.0 s
#   SW_SF_Streak_Ready         two rising notes: a reward of a kill streak is earned, the drone comes on line. 0.45 s
#   SW_SF_Flag_Captured        three rising notes: a flag is taken by the team of the player. 0.7 s
#   SW_SF_Flag_Lost            two falling notes: a flag is taken by the enemy. 0.6 s
# Usage: python synth_lot21_sounds.py <output folder>
# Then Tools/AssetSetup/setup_lot21_audio.py imports them (SF_LOT21_AUDIO = the same folder).
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synth_weapon_foley import RATE, t_axis, env_exp, biquad, noise, click, thump, place, finish, write


def norm(x):
    peak = np.max(np.abs(x))
    return x / peak if peak > 0 else x


def explosion():
    total = np.zeros(int(2.4 * RATE))
    # the crack of the detonation
    place(total, norm(biquad(noise(0.08), "hp", 900.0) * env_exp(0.08, 0.012)) * 0.9, 0.0)
    # the boom: a low note falling from 95 to 38 Hz
    t = t_axis(1.3)
    sweep = 38.0 + 57.0 * np.exp(-t / 0.12)
    boom = np.sin(2.0 * np.pi * np.cumsum(sweep) / RATE) * np.exp(-t / 0.42) * np.clip(t / 0.004, 0.0, 1.0)
    place(total, np.tanh(boom * 2.2) * 1.0, 0.0)
    # the body: a wide band of noise that closes as it dies
    body = noise(1.6)
    out = np.zeros_like(body)
    frame = 2048
    for start in range(0, len(body), frame):
        cutoff = 4200.0 * np.exp(-(start / RATE) / 0.35) + 180.0
        out[start:start + frame] = biquad(body[max(0, start - frame):start + frame], "lp", cutoff)[-len(body[start:start + frame]):]
    place(total, norm(out * env_exp(1.6, 0.38, attack=0.002)) * 0.85, 0.0)
    # the rumble rolling away, and stones falling back
    place(total, norm(biquad(biquad(noise(2.2), "lp", 240.0), "hp", 30.0) * env_exp(2.2, 0.7, attack=0.05)) * 0.6, 0.05)
    rng = np.random.default_rng(21)
    for _ in range(22):
        at = rng.uniform(0.35, 1.7)
        place(total, click(0.03, rng.uniform(1500.0, 4500.0), 0.004, rng.uniform(0.05, 0.16) * (1.9 - at)), at)
    return finish(np.tanh(total * 1.4), -1.5, fade=0.35)


def airstrike_approach():
    duration = 3.0
    n = int(duration * RATE)
    t = np.arange(n) / RATE
    # the aircraft passes overhead at 2.3 s: the pitch of its roar drops as it goes by
    rate = 1.0 + 0.32 * np.tanh((2.3 - t) / 0.28)
    source = biquad(biquad(noise(duration * 1.6), "bp", 1300.0, 0.6), "lp", 5200.0)
    index = np.cumsum(rate)
    index = np.clip(index, 0, len(source) - 2)
    low = index.astype(int)
    roar = source[low] * (1.0 - (index - low)) + source[low + 1] * (index - low)
    whine = np.sin(2.0 * np.pi * np.cumsum(820.0 * rate) / RATE) * 0.12 + np.sin(2.0 * np.pi * np.cumsum(1640.0 * rate) / RATE) * 0.05
    low_roar = biquad(noise(duration), "lp", 170.0)
    # loudness: a long rise, the peak at the pass, a fast fall
    env = np.where(t < 2.3, np.exp((t - 2.3) / 0.55), np.exp(-(t - 2.3) / 0.22))
    total = (norm(roar) * 0.9 + whine + norm(low_roar) * 0.5) * env
    return finish(total, -3.0, fade=0.25)


def tones(notes, length, decay, gap):
    total = np.zeros(int((gap * (len(notes) - 1) + length + 0.05) * RATE))
    for k, freq in enumerate(notes):
        t = t_axis(length)
        note = (np.sin(2.0 * np.pi * freq * t) + 0.35 * np.sin(2.0 * np.pi * freq * 2.0 * t) + 0.12 * np.sin(2.0 * np.pi * freq * 3.0 * t)) * np.exp(-t / decay) * np.clip(t / 0.004, 0.0, 1.0)
        place(total, note * 0.8, gap * k)
        place(total, click(0.012, 4200.0, 0.002, 0.18), gap * k)
    return finish(total, -6.0, fade=0.05)


def describe(name, x):
    print("%-28s %.2f s, peak %.2f, rms %.3f" % (name, len(x) / RATE, np.max(np.abs(x)), np.sqrt(np.mean(x * x))))


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(folder, exist_ok=True)
    sounds = [("SW_SF_Explosion", explosion()), ("SW_SF_Airstrike_Approach", airstrike_approach()),
              ("SW_SF_Streak_Ready", tones((784.0, 1175.0), 0.3, 0.09, 0.11)),
              ("SW_SF_Flag_Captured", tones((659.0, 880.0, 1319.0), 0.42, 0.13, 0.12)),
              ("SW_SF_Flag_Lost", tones((740.0, 494.0), 0.38, 0.12, 0.16))]
    for name, x in sounds:
        write(folder, name, x)
        describe(name, x)


if __name__ == "__main__":
    main()
