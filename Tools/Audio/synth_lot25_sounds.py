"""
Strike Force - Lot 25: every sound of doubtful origin replaced by a synthesized one (numpy and scipy, no recording, no
download), 48 kHz 16 bit mono.

    python Tools/Audio/synth_lot25_sounds.py <output folder> [--prepared <folder of the prepared old waves>]

What is made:
  replacements   one wave per wave exported from the Lyra Starter Game that a cue of the game plays (shots of the rifle
                 and the pistol and their distant layers, mechanisms, magazines, dry fire, weapon swap, footsteps,
                 landings, bullet impacts, interface, end of round stingers, office room tone), named SW_SF_<role>_<nn>
  SR96           the shot of the SR-S96 (the old one came from a file of unknown origin), SW_SF_SR96_Shot_FP and _3P
  radio          one radio signal per line of the announcer (squelch, tones, squelch), SW_SF_Radio_<line>
  music          the loop of the main menu, SW_SF_Music_Menu (72 s, 80 beats per minute, D minor)

Each replacement is set on the measures of the wave it replaces (when --prepared gives the old prepared waves): the
level of its loudest 100 ms, its length, the decay of its level over time (one value every 10 ms, smoothed) and the
share of its energy in eight frequency bands. Only these measures are taken, never the samples. The table of the measures, before and after, goes to <output folder>/measures.csv.
Then Tools/AssetSetup/setup_lot25_sounds.py imports them and puts them in the cues in place of the old waves.
"""
import csv
import hashlib
import json
import os
import sys
import wave

import numpy as np
from scipy.signal import lfilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth_weapon_foley as foley  # noqa: E402
import synth_lot24_weapons as w24  # noqa: E402
from synth_weapon_foley import RATE, t_axis, env_exp, modes, thump, mix, place  # noqa: E402

BANDS = [(20.0, 80.0), (80.0, 200.0), (200.0, 500.0), (500.0, 1200.0), (1200.0, 2800.0), (2800.0, 6000.0), (6000.0, 11000.0), (11000.0, 20000.0)]
rng = np.random.default_rng(25)


def seed_of(name):
    return int(hashlib.sha1(name.encode("utf-8")).hexdigest()[:8], 16)


def reseed(name):
    """Every sound has its own random generator, so one sound made again does not change the others"""
    global rng
    s = seed_of(name)
    rng = np.random.default_rng(s)
    foley.rng = np.random.default_rng(s + 1)
    w24.rng = np.random.default_rng(s + 2)


def noise(duration):
    return rng.standard_normal(int(duration * RATE))


def bq(x, kind, freq, q=0.707):
    return w24.biquad(x, kind, min(freq, RATE * 0.45), q)


def norm(x):
    peak = np.max(np.abs(x)) if len(x) else 0.0
    return x / peak if peak > 0 else x


def arch(n, power=1.0):
    return np.sin(np.linspace(0.0, np.pi, n)) ** power


def fade_out(x, seconds):
    n = min(len(x), int(seconds * RATE))
    if n > 1:
        x[-n:] *= np.linspace(1.0, 0.0, n) ** 2
    return x


def early_reflections(x, taps):
    """A few delayed, darker copies: the walls of a room"""
    out = np.array(x, dtype=float)
    for delay, gain, lp in taps:
        d = int(delay * RATE)
        copy = bq(x, "lp", lp)
        padded = np.zeros(len(out) + d)
        padded[:len(out)] += out
        padded[d:d + len(copy)] += copy * gain
        out = padded
    return out


# =====================================================================================================================
# shots and their layers
# =====================================================================================================================

def shot_core(kind):
    """The crack and the blast of the muzzle, the body of the shot. kind: rifle, pistol, sniper"""
    p = {"rifle": (0.5, 2300.0, 0.022, 3500.0, 0.04, 1500.0, [(58.0, 0.06, 0.3), (110.0, 0.025, 0.1)]),
         "pistol": (0.35, 2900.0, 0.014, 4200.0, 0.026, 1900.0, [(120.0, 0.03, 0.12), (210.0, 0.015, 0.08)]),
         "sniper": (0.9, 1700.0, 0.035, 3000.0, 0.075, 1200.0, [(52.0, 0.14, 0.32), (96.0, 0.06, 0.2)])}[kind]
    duration, crack_hp, blast_decay, blast_lp, body_decay, body_lp, booms = p
    j = rng.uniform(0.94, 1.06)
    core = w24.gunshot(duration, crack_hp * j, blast_decay * j, blast_lp, body_decay, body_lp, [(f * j, d, g) for f, d, g in booms],
                       ([1500.0, 3000.0], [0.005, 0.004], [0.0, 0.0], 0.0), 0.08, 0.0, -1.0)
    if kind == "sniper":
        crack = bq(noise(0.006) * env_exp(0.006, 0.0009, attack=0.00005), "hp", 3500.0)
        core = mix(core, norm(crack) * 0.5)
        return core
    # the crack of the muzzle stays under the blast: the old layers put most of their energy under 4 kHz
    return bq(core, "lp", 5200.0 if kind == "rifle" else 6500.0)


def shot_mech(kind):
    """The mechanism heard by the shooter: the bolt carrier going back and slamming forward"""
    total = np.zeros(int(0.22 * RATE))
    base = {"rifle": 1.0, "pistol": 1.25, "sniper": 0.85}[kind] * rng.uniform(0.95, 1.05)
    place(total, mix(w24.click(0.02, 3200.0 * base, 0.0012, 0.8), modes(0.08, [1450.0 * base, 2900.0 * base, 4700.0 * base], [0.016, 0.01, 0.006], [0.35, 0.22, 0.12], 0.03)), 0.0)
    place(total, mix(w24.click(0.025, 2600.0 * base, 0.0016, 1.0), modes(0.12, [980.0 * base, 2150.0 * base, 3800.0 * base], [0.025, 0.016, 0.009], [0.45, 0.3, 0.15], 0.03),
                     thump(0.05, 210.0 * base, 0.012, 0.35)), 0.032 / base)
    return total


def shot_room(kind, distant=False):
    """The room answering the shot: a burst of reflections, longer and darker when heard from far"""
    length = (0.9 if distant else 0.5) * (1.4 if kind == "sniper" else 1.0)
    decay = (0.22 if distant else 0.11) * (0.8 if kind == "pistol" else 1.0) * rng.uniform(0.9, 1.1)
    burst = noise(length) * env_exp(length, decay, attack=0.003 if distant else 0.0008)
    lp = (1300.0 if distant else 3200.0) * (1.15 if kind == "pistol" else 1.0)
    body = bq(bq(burst, "lp", lp), "hp", 180.0 if not distant else 90.0)
    taps = [(rng.uniform(0.008, 0.016), 0.55, lp * 0.8), (rng.uniform(0.02, 0.035), 0.4, lp * 0.6), (rng.uniform(0.045, 0.07), 0.28, lp * 0.45)]
    return early_reflections(norm(body), taps)[:int(length * RATE)]


def shot_sweetener(kind):
    """The low end that the shooter feels"""
    f = {"rifle": 52.0, "pistol": 72.0, "sniper": 44.0}[kind] * rng.uniform(0.95, 1.05)
    total = np.zeros(int(0.45 * RATE))
    place(total, thump(0.4, f, 0.08, 1.0), 0.0)
    place(total, thump(0.2, f * 1.9, 0.03, 0.4), 0.002)
    # the pistol sweetener carries a short body of mid noise too
    if kind == "pistol":
        body = bq(bq(noise(0.3) * env_exp(0.3, 0.05, attack=0.001), "lp", 3000.0), "hp", 150.0)
        place(total, norm(body) * 0.6, 0.0)
    return total


def shot_distant(kind):
    """A shot a few tens of meters away: no crack, a softer blast and its echo"""
    length = 1.2 if kind != "sniper" else 1.8
    total = np.zeros(int(length * RATE))
    blast = bq(noise(0.25) * env_exp(0.25, 0.03 if kind != "pistol" else 0.02, attack=0.002), "lp", 1800.0)
    place(total, norm(blast) * 0.9, 0.0)
    place(total, thump(0.3, (95.0 if kind != "pistol" else 130.0) * rng.uniform(0.92, 1.08), 0.045, 0.6), 0.0)
    echo = bq(noise(length) * env_exp(length, 0.3, attack=0.02), "lp", 700.0)
    place(total, norm(echo) * 0.35, rng.uniform(0.06, 0.12))
    return total


def shot_far(kind):
    """A shot far away: a low thud rolling on the terrain"""
    length = 1.6 if kind != "sniper" else 2.2
    total = np.zeros(int(length * RATE))
    place(total, thump(0.6, (62.0 if kind != "pistol" else 85.0) * rng.uniform(0.9, 1.1), 0.09, 1.0), 0.0)
    roll = bq(noise(length) * env_exp(length, 0.45, attack=0.03), "lp", 380.0)
    place(total, norm(roll) * 0.55, 0.02)
    echo = bq(noise(length) * env_exp(length, 0.5, attack=0.05), "lp", 260.0)
    place(total, norm(echo) * 0.3, rng.uniform(0.25, 0.45))
    return total


def sniper_shot(stereo_like):
    total = np.zeros(int(1.7 * RATE))
    place(total, shot_core("sniper"), 0.0)
    place(total, norm(shot_room("sniper")) * 0.4, 0.004)
    place(total, shot_sweetener("sniper") * 0.5, 0.0)
    if not stereo_like:
        place(total, norm(shot_distant("sniper")) * 0.25, 0.01)
    return total


# =====================================================================================================================
# handling
# =====================================================================================================================

def clip_out(kind):
    total = np.zeros(int((0.5 if kind == "rifle" else 0.38) * RATE))
    f = 1.0 if kind == "rifle" else 1.2
    place(total, mix(w24.click(0.025, 2600.0 * f, 0.002, 0.9), modes(0.07, [1500.0 * f, 2800.0 * f], [0.014, 0.009], [0.3, 0.15], 0.03)), 0.0)
    rub = bq(noise(0.16), "bp", 1100.0 * f, 0.8) * arch(int(0.16 * RATE))
    place(total, norm(rub) * 0.35, 0.03)
    place(total, w24.jingle(0.12, 5, 4200.0, 6800.0, 0.25), 0.08)
    return total


def clip_in(kind):
    total = np.zeros(int((0.45 if kind == "rifle" else 0.35) * RATE))
    f = 1.0 if kind == "rifle" else 1.2
    rub = bq(noise(0.1), "bp", 1000.0 * f, 0.8) * arch(int(0.1 * RATE))
    place(total, norm(rub) * 0.3, 0.0)
    place(total, mix(thump(0.1, 170.0 * f, 0.022, 0.8), w24.click(0.03, 2300.0 * f, 0.002, 0.9),
                     modes(0.14, [950.0 * f, 2200.0 * f, 3700.0 * f], [0.03, 0.018, 0.01], [0.35, 0.22, 0.1], 0.02)), 0.08)
    return total


def bolt():
    total = np.zeros(int(0.5 * RATE))
    place(total, w24.slide(0.1, 1800.0, 0.35), 0.0)
    place(total, mix(w24.click(0.03, 3100.0, 0.002, 1.0), modes(0.2, [700.0, 1600.0, 2900.0, 4500.0], [0.05, 0.03, 0.02, 0.012], [0.5, 0.35, 0.2, 0.1], 0.02),
                     thump(0.1, 145.0, 0.026, 0.7)), 0.16)
    return total


def dry_click(variant):
    total = np.zeros(int(0.14 * RATE))
    f = (1.0 + 0.08 * variant) * rng.uniform(0.95, 1.05)
    place(total, mix(w24.click(0.02, 3900.0 * f, 0.0012, 1.0), modes(0.04, [2200.0 * f, 3800.0 * f, 6000.0 * f], [0.01, 0.007, 0.004], [0.25, 0.18, 0.1])), 0.0)
    if variant % 2 == 0:
        place(total, w24.click(0.02, 2500.0 * f, 0.001, 0.4), 0.04)
    return total


def weapon_swap():
    total = np.zeros(int(0.55 * RATE))
    rustle = bq(noise(0.4), "lp", 2300.0) * arch(int(0.4 * RATE), 1.5)
    place(total, norm(rustle) * 0.5, 0.0)
    place(total, mix(w24.click(0.025, 2700.0 * rng.uniform(0.9, 1.1), 0.0018, 0.8), modes(0.12, [800.0, 1900.0, 3300.0], [0.03, 0.018, 0.01], [0.35, 0.22, 0.1], 0.03),
                     thump(0.06, 180.0, 0.015, 0.45)), rng.uniform(0.2, 0.3))
    place(total, w24.jingle(0.15, 4, 3000.0, 5500.0, 0.2), 0.12)
    return total


# =====================================================================================================================
# footsteps and impacts
# =====================================================================================================================

def footstep(left):
    """A boot on concrete: the heel, the sole rolling, a little grit"""
    total = np.zeros(int(0.32 * RATE))
    f = rng.uniform(0.9, 1.1) * (1.0 if left else 1.06)
    place(total, thump(0.08, 135.0 * f, 0.014, 1.0), 0.0)
    heel = bq(noise(0.02) * env_exp(0.02, 0.003), "bp", 900.0 * f, 1.0)
    place(total, norm(heel) * 0.7, 0.0)
    roll = bq(noise(0.09), "bp", 1700.0 * f, 0.7) * arch(int(0.09 * RATE), 1.2)
    place(total, norm(roll) * 0.4, rng.uniform(0.03, 0.05))
    grit = bq(noise(0.06) * (rng.random(int(0.06 * RATE)) > 0.93), "hp", 4500.0)
    place(total, norm(grit) * 0.12, rng.uniform(0.04, 0.08))
    return total


def landing():
    total = np.zeros(int(0.45 * RATE))
    place(total, thump(0.2, 85.0 * rng.uniform(0.9, 1.1), 0.04, 1.0), 0.0)
    place(total, footstep(True) * 0.6, 0.0)
    place(total, footstep(False) * 0.5, rng.uniform(0.02, 0.04))
    place(total, w24.jingle(0.18, 5, 2800.0, 5200.0, 0.18), 0.03)
    return total


def impact_plaster():
    total = np.zeros(int(0.4 * RATE))
    crack = bq(noise(0.012) * env_exp(0.012, 0.002), "bp", 2200.0, 0.6)
    place(total, norm(crack) * 1.0, 0.0)
    place(total, thump(0.08, 190.0 * rng.uniform(0.9, 1.1), 0.016, 0.6), 0.0)
    place(total, thump(0.15, 62.0 * rng.uniform(0.9, 1.1), 0.03, 0.9), 0.0)
    place(total, debris(0.32, 40) * 0.45, 0.01)
    return bq(total, "lp", 7000.0)


def debris(length=0.45, count=55):
    """Bits of plaster and stone falling: short dark clicks, fewer and fewer"""
    total = np.zeros(int(length * RATE))
    for _ in range(count):
        at = (rng.random() ** 1.8) * length * 0.9
        f = rng.uniform(1800.0, 5200.0)
        place(total, w24.click(0.01, f, 0.0008, rng.uniform(0.2, 1.0)), at)
    return bq(total, "lp", 6000.0)


def bullet_impact():
    total = np.zeros(int(0.3 * RATE))
    crack = bq(noise(0.01) * env_exp(0.01, 0.0018), "bp", 1400.0, 0.7)
    place(total, norm(crack), 0.0)
    f = rng.uniform(0.9, 1.15)
    place(total, modes(0.25, [900.0 * f, 1700.0 * f, 2600.0 * f], [0.025, 0.015, 0.01], [0.3, 0.2, 0.1], 0.04), 0.0)
    place(total, thump(0.08, 210.0 * f, 0.016, 0.7), 0.0)
    return total


def body_impact():
    total = np.zeros(int(0.25 * RATE))
    f = rng.uniform(0.9, 1.1)
    place(total, thump(0.12, 105.0 * f, 0.025, 1.0), 0.0)
    slap = bq(noise(0.05) * env_exp(0.05, 0.008), "bp", 1300.0 * f, 0.9)
    place(total, norm(slap) * 0.6, 0.0)
    cloth = bq(noise(0.12) * env_exp(0.12, 0.03), "lp", 1500.0)
    place(total, norm(cloth) * 0.3, 0.004)
    return total


# =====================================================================================================================
# interface, stingers, ambience
# =====================================================================================================================

def tone(freq, duration, decay=None, harmonics=((1, 1.0),), attack=0.004, vibrato=0.0):
    t = t_axis(duration)
    out = np.zeros_like(t)
    for h, g in harmonics:
        phase = 2 * np.pi * freq * h * t + (vibrato * np.sin(2 * np.pi * 5.0 * t) if vibrato else 0.0)
        out += g * np.sin(phase)
    env = np.minimum(1.0, t / max(attack, 1e-4))
    if decay:
        env *= np.exp(-t / decay)
    return out * env


def ui_highlight(variant):
    total = np.zeros(int(0.12 * RATE))
    f = 1250.0 if variant == 1 else 1500.0
    place(total, tone(f, 0.06, 0.014, ((1, 1.0), (1.5, 0.5), (2, 0.3))) * 0.6, 0.0)
    place(total, bq(noise(0.012) * env_exp(0.012, 0.0015), "hp", 7000.0) * 0.8, 0.0)
    return total


def note(freq):
    return 440.0 * 2 ** ((freq - 69) / 12.0)


def pad(freq, duration, brightness=2400.0, detune=0.004):
    """A soft string pad: three detuned saws, low passed, slow swell"""
    t = t_axis(duration)
    out = np.zeros_like(t)
    for d in (-detune, 0.0, detune):
        phase = (freq * (1 + d) * t) % 1.0
        out += 2.0 * phase - 1.0
    out = bq(bq(out, "lp", brightness), "lp", brightness * 1.4)
    swell = np.minimum(1.0, t / (duration * 0.35)) * np.minimum(1.0, (duration - t) / (duration * 0.3))
    return out * swell / 3.0


def stinger(kind):
    """The end of the round: a short chord. Victory rises in D major, defeat falls in D minor, a draw stays suspended"""
    length = 3.2
    total = np.zeros(int(length * RATE))
    chords = {"victory": [(50, 0.0), (57, 0.0), (62, 0.12), (66, 0.24), (69, 0.36)],
              "defeat": [(50, 0.0), (57, 0.0), (65, 0.15), (62, 0.3), (53, 0.45)],
              "draw": [(50, 0.0), (57, 0.0), (62, 0.15), (64, 0.3)]}[kind]
    for midi, at in chords:
        place(total, pad(note(midi), length - at, 1800.0 if kind == "defeat" else 2600.0) * 0.6, at)
        place(total, tone(note(midi + 12), 1.4, 0.5, ((1, 0.6), (2, 0.2), (3, 0.08)), 0.01) * 0.25, at)
    place(total, thump(0.8, 55.0, 0.18, 0.9), 0.0)
    roll = bq(noise(0.6) * arch(int(0.6 * RATE), 2.0), "bp", 900.0, 0.6)
    place(total, norm(roll) * 0.12, 0.0)
    return fade_out(total, 0.6)


def room_tone(length=10.0):
    """A room of offices: the hum of the mains, the ventilation. Loops without a seam"""
    n = int(length * RATE)
    t = np.arange(n) / RATE
    hum = 0.5 * np.sin(2 * np.pi * 50.0 * t) + 0.25 * np.sin(2 * np.pi * 100.0 * t) + 0.08 * np.sin(2 * np.pi * 150.0 * t)
    air = bq(bq(noise(length + 1.0), "lp", 420.0), "hp", 60.0)
    hiss = bq(noise(length + 1.0), "bp", 2200.0, 0.5) * 0.08
    bed = norm(air) * 0.8 + norm(hiss) * 0.15
    # the end crossfades into the start
    x = int(1.0 * RATE)
    loop = bed[:n].copy()
    loop[:x] = bed[:x] * np.linspace(0.0, 1.0, x) + bed[n:n + x] * np.linspace(1.0, 0.0, x)
    return hum * 0.25 + loop


# =====================================================================================================================
# radio signals of the announcer
# =====================================================================================================================

RADIO = {
    # positive: rising, negative: falling, neutral: steady. Two or three short tones between the squelches
    "MatchStartTeam": [(880.0, 0.09), (1175.0, 0.09), (1175.0, 0.16)],
    "MatchStartSolo": [(880.0, 0.09), (880.0, 0.09), (1175.0, 0.16)],
    "MatchStartDomination": [(880.0, 0.09), (1047.0, 0.09), (1319.0, 0.16)],
    "UavReady": [(1319.0, 0.07), (1568.0, 0.12)],
    "AirstrikeReady": [(1047.0, 0.07), (1319.0, 0.07), (1568.0, 0.12)],
    "UavOnline": [(1568.0, 0.07), (1568.0, 0.07)],
    "AirstrikeInbound": [(1568.0, 0.08), (1175.0, 0.08), (1568.0, 0.08), (1175.0, 0.08)],
    "FlagCapturedA": [(1047.0, 0.08), (1397.0, 0.14)],
    "FlagCapturedB": [(1047.0, 0.08), (1397.0, 0.08), (1397.0, 0.12)],
    "FlagCapturedC": [(1047.0, 0.08), (1397.0, 0.08), (1397.0, 0.08), (1397.0, 0.1)],
    "FlagLostA": [(1175.0, 0.08), (880.0, 0.14)],
    "FlagLostB": [(1175.0, 0.08), (880.0, 0.08), (880.0, 0.12)],
    "FlagLostC": [(1175.0, 0.08), (880.0, 0.08), (880.0, 0.08), (880.0, 0.1)],
    "AllFlagsHeld": [(1047.0, 0.07), (1319.0, 0.07), (1568.0, 0.07), (2093.0, 0.14)],
    "LeadTaken": [(988.0, 0.09), (1319.0, 0.16)],
    "LeadLost": [(1319.0, 0.09), (988.0, 0.16)],
    "LastMinute": [(1175.0, 0.12), (1175.0, 0.12), (1175.0, 0.12)],
    "Victory": [(1047.0, 0.1), (1319.0, 0.1), (1568.0, 0.1), (2093.0, 0.3)],
    "Defeat": [(1319.0, 0.12), (1047.0, 0.12), (784.0, 0.32)],
    "Draw": [(1047.0, 0.12), (1047.0, 0.12), (1047.0, 0.28)],
}


def squelch(length, gain):
    burst = bq(bq(noise(length), "bp", 1800.0, 0.6), "hp", 400.0) * env_exp(length, length * 0.35, attack=0.002)
    return norm(burst) * gain


def radio_line(name):
    tones = RADIO[name]
    length = 0.12 + sum(d + 0.035 for _, d in tones) + 0.2
    total = np.zeros(int(length * RATE))
    place(total, squelch(0.07, 0.5), 0.0)
    at = 0.09
    for freq, dur in tones:
        beep = tone(freq, dur, None, ((1, 1.0), (3, 0.12)), 0.003)
        beep = fade_out(beep, 0.012)
        place(total, beep * 0.55, at)
        at += dur + 0.035
    place(total, squelch(0.09, 0.4), at)
    # the band of a radio: 300 Hz to 3.4 kHz, a little saturation and hiss
    band = bq(bq(total + bq(noise(length), "bp", 2000.0, 0.4) * 0.01, "hp", 320.0), "lp", 3400.0)
    return np.tanh(band * 2.2) / np.tanh(2.2)


# =====================================================================================================================
# music of the menu
# =====================================================================================================================

def menu_music():
    """72 s at 80 beats per minute in D minor: a low drone, a slow pulse of low drums, string pads changing every two bars,
    a soft snare roll at the end of each eight bars, a high bell now and then. Every part repeats inside the loop, which
    ends where it starts"""
    bpm, bars = 80.0, 24
    beat = 60.0 / bpm
    length = bars * 4 * beat
    n = int(length * RATE)
    music = np.zeros(n + int(4.0 * RATE))
    # drone: D1 and A1, slowly breathing
    t = np.arange(len(music)) / RATE
    drone = (np.sin(2 * np.pi * note(38) * t) + 0.5 * np.sin(2 * np.pi * note(45) * t) + 0.25 * np.sin(2 * np.pi * note(50) * t))
    drone *= 0.5 + 0.15 * np.sin(2 * np.pi * t / (length / 3.0))
    music += bq(drone, "lp", 300.0) * 0.18
    # pads: i - VI - III - VII in D minor, two bars each
    progression = [[50, 53, 57], [46, 50, 53], [53, 57, 60], [48, 52, 55]]
    for bar in range(0, bars, 2):
        chord = progression[(bar // 2) % len(progression)]
        at = bar * 4 * beat
        for midi in chord:
            place(music, pad(note(midi), 8 * beat + 1.5, 1600.0, 0.005) * 0.11, at)
    # pulse: a low drum on beats 1 and 3, a lighter one on 4 and-a
    for b in range(bars * 4):
        at = b * beat
        if b % 4 in (0, 2):
            place(music, thump(0.6, 58.0, 0.12, 0.42), at)
            place(music, norm(bq(noise(0.08) * env_exp(0.08, 0.02), "lp", 1200.0)) * 0.05, at)
        if b % 4 == 3:
            place(music, thump(0.4, 74.0, 0.07, 0.18), at + beat * 0.5)
    # snare roll before every eighth bar
    for bar in range(7, bars, 8):
        at = bar * 4 * beat + 2 * beat
        count = 16
        for k in range(count):
            hit = bq(noise(0.05) * env_exp(0.05, 0.01), "bp", 2300.0, 0.7)
            place(music, norm(hit) * (0.02 + 0.05 * k / count), at + k * (2 * beat / count))
    # a high bell every four bars, on the fifth of the chord
    for bar in range(2, bars, 4):
        chord = progression[(bar // 2) % len(progression)]
        place(music, tone(note(chord[2] + 24), 2.5, 0.9, ((1, 1.0), (2.76, 0.3), (5.4, 0.1)), 0.004) * 0.05, bar * 4 * beat + beat)
    # the tail that rings past the end goes over the start
    tail = music[n:]
    music = music[:n]
    music[:len(tail)] += tail
    music = bq(music, "hp", 30.0)
    return np.tanh(music * 1.3) / np.tanh(1.3)


# =====================================================================================================================
# measures
# =====================================================================================================================

def read_wav(path):
    with wave.open(path, "rb") as f:
        channels, width, rate, frames = f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()
        data = f.readframes(frames)
    if width == 2:
        x = np.frombuffer(data, dtype="<i2").astype(float) / 32768.0
    elif width == 3:
        raw = np.frombuffer(data, dtype=np.uint8).reshape(-1, 3)
        x = (raw[:, 0].astype(np.int32) | (raw[:, 1].astype(np.int32) << 8) | (raw[:, 2].astype(np.int32) << 16))
        x = np.where(x & 0x800000, x - 0x1000000, x).astype(float) / 8388608.0
    else:
        x = np.frombuffer(data, dtype="<i4").astype(float) / 2147483648.0
    if channels > 1:
        x = x.reshape(-1, channels).mean(axis=1)
    if rate != RATE:
        idx = np.arange(0, len(x), rate / RATE)
        x = np.interp(idx, np.arange(len(x)), x)
    return x


def loud_100ms(x):
    win = int(0.1 * RATE)
    if len(x) <= win:
        return 20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-9)
    power = np.convolve(x * x, np.ones(win) / win, mode="valid")
    return 10 * np.log10(np.max(power) + 1e-12)


def band_shares(x):
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2 if len(x) > 32 else np.zeros(2)
    freqs = np.fft.rfftfreq(len(x), 1.0 / RATE) if len(x) > 32 else np.zeros(2)
    total = np.sum(spec) + 1e-12
    return [float(np.sum(spec[(freqs >= lo) & (freqs < hi)]) / total) for lo, hi in BANDS]


def centroid(x):
    """Power weighted spectral centroid"""
    spec = np.abs(np.fft.rfft(x)) ** 2 if len(x) > 32 else np.zeros(2)
    freqs = np.fft.rfftfreq(len(x), 1.0 / RATE) if len(x) > 32 else np.zeros(2)
    return float(np.sum(spec * freqs) / (np.sum(spec) + 1e-12))


def active_length(x, floor_db=-50.0):
    env = np.abs(x)
    above = np.where(env > np.max(env) * 10 ** (floor_db / 20.0))[0] if len(x) else []
    return (above[-1] + 1) / RATE if len(above) else 0.0


def envelope(x, hop=0.01, win=0.03):
    """Level of the sound every 10 ms (rms over 30 ms)"""
    h, w = int(hop * RATE), int(win * RATE)
    if len(x) < w:
        return np.array([np.sqrt(np.mean(x * x)) + 1e-9])
    power = np.convolve(x * x, np.ones(w) / w, mode="same")
    return np.sqrt(power[::h]) + 1e-9


def tail(length, lp):
    """A dark reverberant tail, for a new sound shorter than the one it replaces"""
    t = t_axis(length)
    return bq(noise(length) * np.exp(-t / max(length / 5.0, 0.05)), "lp", lp)


def match(x, ref):
    """The new sound takes the length, the decay over time, the band shares and the level of the loudest 100 ms of the
    old one. Each measure is matched by a smooth gain (12 dB per band and per pass, 12 dB per moment), never by copying any of
    its samples"""
    # nothing under 25 Hz: the thumps of the recipes leave a slow offset that would count as energy
    x = bq(np.asarray(x, dtype=float), "hp", 25.0)
    target_len = max(0.04, min(active_length(ref) * 1.02, 20.0))
    have_len = active_length(x)
    if have_len < target_len * 0.8:
        extra = tail(target_len, 2500.0)
        x = mix(x, norm(extra) * np.max(np.abs(x)) * 0.12)
    x = np.asarray(x[:int(target_len * RATE)], dtype=float).copy()
    # decay over time
    e_new, e_ref = envelope(x), envelope(ref)
    n = min(len(e_new), len(e_ref))
    if n > 3:
        ratio = np.ones(len(e_new))
        floor = np.max(e_new) * 10 ** (-60 / 20.0)
        r = e_ref[:n] / e_new[:n]
        r = np.where(e_new[:n] > floor, r, 1.0)
        ratio[:n] = np.clip(r, 10 ** (-12 / 20.0), 10 ** (12 / 20.0))
        k = 5
        ratio = np.convolve(np.pad(ratio, (k, k), mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
        gain = np.interp(np.arange(len(x)), np.arange(len(ratio)) * int(0.01 * RATE), ratio)
        x = x * gain
    # band shares, in three passes (a pass moves a band by 12 dB at most)
    want = band_shares(ref)
    for _ in range(3):
        have = band_shares(x)
        spec = np.fft.rfft(x)
        freqs = np.fft.rfftfreq(len(x), 1.0 / RATE)
        centers, gains = [], []
        for (lo, hi), w, h in zip(BANDS, want, have):
            g = np.sqrt((w + 1e-7) / (h + 1e-7))
            gains.append(np.clip(g, 10 ** (-12 / 20.0), 10 ** (12 / 20.0)))
            centers.append(np.sqrt(lo * hi))
        curve = np.interp(np.log10(np.maximum(freqs, 20.0)), np.log10(centers), gains)
        x = np.fft.irfft(spec * curve, n=len(x))
    x = fade_out(x, min(0.03, len(x) / RATE * 0.2))
    x = x * 10 ** ((loud_100ms(ref) - loud_100ms(x)) / 20.0)
    peak = np.max(np.abs(x))
    if peak > 0.98:
        x = np.tanh(x / peak * 1.5) / np.tanh(1.5) * 0.98
        x = x * 10 ** ((loud_100ms(ref) - loud_100ms(x)) / 20.0)
        x = np.clip(x, -0.99, 0.99)
    return x


def measures(x):
    return {"length_s": round(active_length(x), 3), "loud_db": round(loud_100ms(x), 1), "centroid_hz": round(centroid(x)),
            "bands": [round(b, 3) for b in band_shares(x)]}


# =====================================================================================================================
# the replacements
# =====================================================================================================================

def recipe(old):
    """The new sound for an old Lyra wave, from its name (without SW_ and without the take number)"""
    s = old
    kind = "pistol" if "Pistol" in s else "rifle"
    if "Punch-Far" in s:
        return "Far", lambda: shot_far(kind)
    if "Punch-Distant" in s:
        return "PunchDistant", lambda: norm(shot_distant(kind)) * 0.9
    if "Noise-Interior-Distant" in s:
        return "RoomDistant", lambda: shot_room(kind, distant=True)
    if "Noise-Interior-Close" in s:
        return "RoomClose", lambda: shot_room(kind)
    if "Punch" in s:
        return "Punch", lambda: shot_core(kind)
    if "Mech" in s:
        return "Mech", lambda: shot_mech(kind)
    if "Sweetener" in s:
        return "Low", lambda: shot_sweetener(kind)
    if "ClipOut" in s:
        return "MagOut", lambda: clip_out(kind)
    if "ClipIn" in s:
        return "MagIn", lambda: clip_in(kind)
    if "Rifle_Bolt" in s:
        return "Bolt", bolt
    if "DryFire" in s or "DryClick" in s:
        return "DryFire", lambda: dry_click(int(rng.integers(0, 4)))
    if "WeaponSwap" in s:
        return "Swap", weapon_swap
    if "Foot_L" in s:
        return "Step", lambda: footstep(True)
    if "Foot_R" in s:
        return "Step", lambda: footstep(False)
    if "Land_Generic" in s:
        return "Land", landing
    if "ImpactPlasterDebris" in s:
        return "Debris", debris
    if "ImpactPlaster" in s:
        return "Plaster", impact_plaster
    if "Plyr_BulletImpact" in s:
        return "Body", body_impact
    if "BulletImpact" in s:
        return "Hit", bullet_impact
    if "SubMenu_Highlight" in s:
        return "Highlight", lambda: ui_highlight(1 if s.endswith("1") else 2)
    if "EndOfRound-Victory" in s:
        return "Victory", lambda: stinger("victory")
    if "EndOfRound-Defeat" in s:
        return "Defeat", lambda: stinger("defeat")
    if "EndOfRound" in s:
        return "Draw", lambda: stinger("draw")
    if "RoomTone" in s:
        return "RoomTone", room_tone
    raise ValueError("no recipe for " + old)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    out = sys.argv[1]
    prepared = sys.argv[sys.argv.index("--prepared") + 1] if "--prepared" in sys.argv else ""
    lyra_list = os.path.join(out, "lyra_waves.txt")
    os.makedirs(out, exist_ok=True)
    olds = [line.strip() for line in open(lyra_list, encoding="utf-8") if line.strip()]
    found = {}
    if prepared:
        for dirpath, _, files in os.walk(prepared):
            for f in files:
                if f.lower().endswith(".wav"):
                    found["SW_" + os.path.splitext(f)[0]] = os.path.join(dirpath, f)
    mapping, rows = {}, []
    counters = {}
    group_of = {}
    for old in olds:
        base = old[3:] if old.startswith("SW_") else old
        role, make = recipe(base)
        family = ("Pistol" if "Pistol" in base else "Rifle") if role in ("Far", "PunchDistant", "RoomDistant", "RoomClose", "Punch", "Mech", "Low", "MagOut", "MagIn", "DryFire") else ""
        key = family + role + ("_M" if base.endswith("_M") else "")
        counters[key] = counters.get(key, 0) + 1
        name = "SW_SF_%s%s_%02d%s" % (family, role, counters[key], "_M" if base.endswith("_M") else "")
        reseed(name)
        x = np.asarray(make(), dtype=float)
        x = x - np.mean(x)
        before = measures(x)
        ref = read_wav(found[old]) if old in found else None
        if ref is not None:
            x = match(x, ref)
        else:
            x = x / (np.max(np.abs(x)) + 1e-9) * 0.7
        x = fade_out(x, 0.01)
        foley.write(out, name, x)
        mapping[old] = name
        group_of[name] = family + role
        m_new = measures(x)
        m_old = measures(ref) if ref is not None else {}
        rows.append({"old": old, "new": name, "old_length_s": m_old.get("length_s"), "new_length_s": m_new["length_s"],
                     "old_loud_db": m_old.get("loud_db"), "new_loud_db": m_new["loud_db"], "old_centroid_hz": m_old.get("centroid_hz"),
                     "new_centroid_hz": m_new["centroid_hz"], "raw_centroid_hz": before["centroid_hz"],
                     "old_bands": m_old.get("bands"), "new_bands": m_new["bands"]})
    # the SR-S96, set on the old shot (a file of unknown origin, only its measures are used)
    sr = {"SW_SF_SR96_Shot_FP": (True, "SW_SF_SR96_Fire_Stereo.wav"), "SW_SF_SR96_Shot_3P": (False, "SW_SF_SR96_Fire_Mono.wav")}
    sr_refs = os.environ.get("SF_SR96_REFS", "")
    for name, (fp, refname) in sr.items():
        reseed(name)
        x = sniper_shot(fp)
        ref_path = os.path.join(sr_refs, refname) if sr_refs else ""
        ref = read_wav(ref_path) if ref_path and os.path.exists(ref_path) else None
        x = match(x, ref) if ref is not None else x / np.max(np.abs(x)) * 0.9
        foley.write(out, name, fade_out(x, 0.02))
        m_new, m_old = measures(x), (measures(ref) if ref is not None else {})
        rows.append({"old": refname, "new": name, "old_length_s": m_old.get("length_s"), "new_length_s": m_new["length_s"],
                     "old_loud_db": m_old.get("loud_db"), "new_loud_db": m_new["loud_db"], "old_centroid_hz": m_old.get("centroid_hz"),
                     "new_centroid_hz": m_new["centroid_hz"], "raw_centroid_hz": None, "old_bands": m_old.get("bands"), "new_bands": m_new["bands"]})
    # radio lines: level of a voice line of the old announcer, about -14 dB on the loudest 100 ms
    for line in RADIO:
        name = "SW_SF_Radio_" + line
        reseed(name)
        x = radio_line(line)
        x = x * 10 ** ((-14.0 - loud_100ms(x)) / 20.0)
        foley.write(out, name, np.clip(x, -0.99, 0.99))
        rows.append({"old": "SW_SF_VO_" + line, "new": name, "new_length_s": measures(x)["length_s"], "new_loud_db": measures(x)["loud_db"],
                     "new_centroid_hz": measures(x)["centroid_hz"]})
    # music
    reseed("SW_SF_Music_Menu")
    music = menu_music()
    music = music * 10 ** ((-16.0 - loud_100ms(music)) / 20.0)
    foley.write(out, "SW_SF_Music_Menu", np.clip(music, -0.99, 0.99))
    rows.append({"old": "MusiqueMenu2", "new": "SW_SF_Music_Menu", "new_length_s": round(len(music) / RATE, 2), "new_loud_db": round(loud_100ms(music), 1),
                 "new_centroid_hz": round(centroid(music))})
    with open(os.path.join(out, "mapping.json"), "w", encoding="utf-8") as fh:
        json.dump(mapping, fh, indent=1)
    keys = ["old", "new", "old_length_s", "new_length_s", "old_loud_db", "new_loud_db", "old_centroid_hz", "new_centroid_hz", "raw_centroid_hz", "old_bands", "new_bands"]
    with open(os.path.join(out, "measures.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=keys)
        wr.writeheader()
        for r in rows:
            wr.writerow({k: r.get(k) for k in keys})
    print("%d replacements, %d radio lines, music %.1f s" % (len(mapping), len(RADIO), len(music) / RATE))


if __name__ == "__main__":
    main()
