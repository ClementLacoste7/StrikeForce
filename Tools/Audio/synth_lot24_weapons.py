# Strike Force - Lot 24: the sounds of the pump shotgun (PA-12) and of the light machine gun (MLR-46), synthesized
# (numpy only, no recording, no download), 48 kHz 16 bit mono.
#   SW_SF_Shotgun_Fire_01..03    a 12 gauge shot: sharp crack, a heavy blast, a low boom, the room after it. 1.3 s
#   SW_SF_Shotgun_PumpBack       the forend pulled back: rails sliding, the bolt stopping at the rear. 0.18 s
#   SW_SF_Shotgun_PumpForward    the forend pushed home: sliding, the bolt locking. 0.2 s
#   SW_SF_Shotgun_ShellIn_01..03 a shell pushed into the tube by the thumb: plastic, the follower spring. 0.16 s
#   SW_SF_Shotgun_ReloadStart    the hand leaves the forend for the shells: cloth, the weapon turned. 0.3 s
#   SW_SF_LMG_Fire_01..04        a 5.56 shot of a heavy machine gun: crack, blast, the bolt slamming, short room. 0.75 s
#   SW_SF_LMG_CoverOpen          the latch of the feed cover, the cover swinging up to its stop. 0.4 s
#   SW_SF_LMG_CoverClose         the cover slammed down and latched. 0.3 s
#   SW_SF_LMG_MagOut             the box unlatched and pulled off, the belt links rattling. 0.45 s
#   SW_SF_LMG_MagIn              the box pushed on and latched, the links settling. 0.4 s
#   SW_SF_LMG_Belt               the end of the belt laid on the feed tray. 0.3 s
#   SW_SF_LMG_Charge             the charging handle pulled back and let go. 0.45 s
# The names MagOut and MagIn are read by the weapon: the box leaves the weapon with the left hand at the first one.
# Usage: python synth_lot24_weapons.py <output folder>
# Then Tools/AssetSetup/setup_lot24_weapons.py imports them (SF_LOT24_AUDIO = the same folder).
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth_weapon_foley as foley  # noqa: E402
from synth_weapon_foley import RATE, t_axis, env_exp, noise, modes, thump, mix, place, finish, write  # noqa: E402

try:
    from scipy.signal import lfilter

    def biquad(x, kind, freq, q=0.707):
        """The biquad of synth_weapon_foley, run by scipy (the sample loop of the original is slow on long shots)"""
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
        return lfilter(np.array(b) / a[0], np.array(a) / a[0], x)
except ImportError:
    biquad = foley.biquad

rng = np.random.default_rng(2412)


def click(duration, freq, decay, gain=1.0):
    return biquad(noise(duration) * env_exp(duration, decay), "bp", freq, 1.2) * gain


def norm(x):
    peak = np.max(np.abs(x))
    return x / peak if peak > 0 else x


def slide(duration, freq, gain, q=0.9):
    """Metal sliding on metal: band passed noise under a soft arch"""
    n = int(duration * RATE)
    body = biquad(noise(duration), "bp", freq, q) * np.sin(np.linspace(0.0, np.pi, n)) ** 0.8
    grit = biquad(noise(duration), "hp", 5200.0) * np.sin(np.linspace(0.0, np.pi, n)) ** 2 * 0.35
    return norm(body + grit) * gain


def jingle(duration, count, low, high, gain):
    """Links of a belt or small parts rattling: short clicks at random moments and pitches"""
    total = np.zeros(int(duration * RATE))
    for _ in range(count):
        at = rng.uniform(0.0, duration * 0.85)
        f = rng.uniform(low, high)
        part = mix(click(0.012, f, 0.0012, rng.uniform(0.4, 1.0)), modes(0.04, [f * 0.8, f * 1.31], [0.006, 0.004], [0.25, 0.15], 0.03))
        place(total, part, at)
    return norm(total) * gain


def gunshot(duration, crack_hp, blast_decay, blast_lp, body_decay, body_lp, booms, mech, tail_decay, tail_gain, peak_db):
    """A shot heard by the shooter: the crack of the muzzle, the blast, the low body and boom, the mechanism, the room"""
    total = np.zeros(int(duration * RATE))
    crack = biquad(noise(0.008) * env_exp(0.008, 0.0011, attack=0.00005), "hp", crack_hp)
    place(total, norm(crack) * 0.55, 0.0)
    blast = biquad(biquad(noise(0.3) * env_exp(0.3, blast_decay, attack=0.0002), "lp", blast_lp), "hp", 250.0)
    place(total, norm(blast) * 1.0, 0.0)
    body = biquad(biquad(noise(0.5) * env_exp(0.5, body_decay, attack=0.0008), "lp", body_lp), "hp", 160.0)
    place(total, norm(body) * 0.8, 0.001)
    for (freq, decay, gain) in booms:
        place(total, thump(min(duration, decay * 6.0), freq, decay, gain), 0.0)
    freqs, decays, gains, at = mech
    place(total, modes(0.15, freqs, decays, gains, 0.02), at)
    tail = biquad(biquad(noise(duration) * env_exp(duration, tail_decay, attack=0.01), "lp", 1800.0), "hp", 120.0)
    place(total, norm(tail) * tail_gain, 0.015)
    # a soft knee: the peak of the crack does not eat the whole level
    total = np.tanh(total * 1.6) / np.tanh(1.6)
    return finish(total, peak_db, fade=0.08)


def shotgun_fire(seed):
    global rng
    rng = np.random.default_rng(seed)
    foley.rng = np.random.default_rng(seed + 1)
    jitter = rng.uniform(0.93, 1.07)
    return gunshot(1.3, 1400.0 * jitter, 0.05, 2400.0, 0.09 * jitter, 1100.0, [(55.0 * jitter, 0.12, 0.3), (105.0, 0.05, 0.18)],
                   ([1150.0, 2500.0, 3900.0], [0.02, 0.012, 0.008], [0.12, 0.08, 0.05], 0.004), 0.3, 0.2, -1.0)


def lmg_fire(seed):
    global rng
    rng = np.random.default_rng(seed)
    foley.rng = np.random.default_rng(seed + 1)
    jitter = rng.uniform(0.95, 1.05)
    return gunshot(0.75, 2200.0 * jitter, 0.026, 3200.0, 0.045, 1500.0, [(80.0 * jitter, 0.06, 0.16), (150.0, 0.025, 0.1)],
                   ([1550.0, 3050.0, 5100.0], [0.014, 0.009, 0.006], [0.2, 0.13, 0.08], 0.012), 0.15, 0.14, -1.5)


def pump_back():
    total = np.zeros(int(0.18 * RATE))
    place(total, slide(0.08, 1900.0, 0.45), 0.0)
    place(total, mix(click(0.03, 2700.0, 0.0018, 0.9), modes(0.12, [820.0, 1880.0, 3300.0], [0.03, 0.02, 0.012], [0.4, 0.28, 0.16], 0.02)), 0.075)
    place(total, thump(0.07, 190.0, 0.018, 0.5), 0.075)
    return finish(total, -4.0, fade=0.03)


def pump_forward():
    total = np.zeros(int(0.2 * RATE))
    place(total, slide(0.07, 2200.0, 0.4), 0.0)
    place(total, mix(click(0.03, 3200.0, 0.0016, 1.0), modes(0.14, [700.0, 1500.0, 2900.0, 4400.0], [0.035, 0.022, 0.014, 0.009], [0.45, 0.32, 0.2, 0.1], 0.02)), 0.068)
    place(total, thump(0.08, 150.0, 0.022, 0.6), 0.068)
    return finish(total, -3.5, fade=0.03)


def shell_in(seed):
    global rng
    rng = np.random.default_rng(seed)
    total = np.zeros(int(0.16 * RATE))
    # the shell slides past the carrier, the thumb pushes it home, the follower spring answers
    place(total, slide(0.04, 1500.0 * rng.uniform(0.9, 1.1), 0.25, 1.2), 0.0)
    place(total, mix(click(0.025, 1800.0, 0.002, 0.8), modes(0.06, [2300.0, 3900.0], [0.015, 0.008], [0.3, 0.15], 0.04)), 0.035)
    place(total, modes(0.08, [5200.0, 6100.0, 7300.0], [0.012, 0.009, 0.006], [0.12, 0.08, 0.05], 0.05), 0.045)
    place(total, thump(0.05, 240.0, 0.012, 0.35), 0.035)
    return finish(total, -6.0, fade=0.02)


def reload_start():
    total = np.zeros(int(0.3 * RATE))
    rustle = biquad(noise(0.25), "lp", 2600.0) * np.sin(np.linspace(0.0, np.pi, int(0.25 * RATE))) ** 1.5
    place(total, norm(rustle) * 0.5, 0.0)
    place(total, jingle(0.2, 4, 2500.0, 4200.0, 0.25), 0.05)
    return finish(total, -10.0, fade=0.05)


def cover_open():
    total = np.zeros(int(0.4 * RATE))
    place(total, mix(click(0.02, 3400.0, 0.0015, 0.8), modes(0.05, [2600.0, 4100.0], [0.01, 0.006], [0.25, 0.12], 0.02)), 0.0)
    # the hinge turns, the cover stops on its spring
    creak = biquad(noise(0.16), "bp", 1100.0, 3.0) * np.sin(np.linspace(0.0, np.pi, int(0.16 * RATE)))
    place(total, norm(creak) * 0.25, 0.04)
    place(total, mix(modes(0.2, [540.0, 1320.0, 2650.0, 3900.0], [0.05, 0.03, 0.02, 0.012], [0.4, 0.3, 0.2, 0.1], 0.02), thump(0.08, 170.0, 0.02, 0.4)), 0.19)
    return finish(total, -5.0, fade=0.05)


def cover_close():
    total = np.zeros(int(0.3 * RATE))
    place(total, slide(0.04, 1600.0, 0.2), 0.0)
    place(total, mix(click(0.03, 2900.0, 0.002, 1.0), modes(0.22, [600.0, 1450.0, 2800.0, 4200.0], [0.06, 0.035, 0.022, 0.014], [0.5, 0.35, 0.22, 0.12], 0.02),
                     thump(0.1, 130.0, 0.03, 0.75)), 0.035)
    place(total, mix(click(0.02, 3800.0, 0.0012, 0.5)), 0.085)
    return finish(total, -3.0, fade=0.05)


def mag_out():
    total = np.zeros(int(0.45 * RATE))
    place(total, mix(click(0.025, 2300.0, 0.002, 0.8), modes(0.06, [1700.0, 3000.0], [0.012, 0.008], [0.25, 0.12], 0.03)), 0.0)
    place(total, jingle(0.3, 14, 3800.0, 7200.0, 0.45), 0.05)
    rub = biquad(noise(0.22), "bp", 900.0, 0.8) * np.sin(np.linspace(0.0, np.pi, int(0.22 * RATE)))
    place(total, norm(rub) * 0.35, 0.08)
    return finish(total, -6.0, fade=0.05)


def mag_in():
    total = np.zeros(int(0.4 * RATE))
    rub = biquad(noise(0.12), "bp", 1000.0, 0.8) * np.sin(np.linspace(0.0, np.pi, int(0.12 * RATE)))
    place(total, norm(rub) * 0.3, 0.0)
    place(total, mix(thump(0.1, 160.0, 0.025, 0.8), click(0.03, 2100.0, 0.0022, 0.7), modes(0.12, [900.0, 2100.0, 3600.0], [0.03, 0.018, 0.01], [0.3, 0.2, 0.1], 0.02)), 0.1)
    place(total, jingle(0.2, 8, 4200.0, 7000.0, 0.3), 0.13)
    return finish(total, -4.5, fade=0.05)


def belt():
    total = np.zeros(int(0.3 * RATE))
    place(total, jingle(0.25, 12, 3500.0, 6800.0, 0.6), 0.0)
    place(total, mix(click(0.02, 2600.0, 0.0015, 0.5)), 0.2)
    return finish(total, -7.0, fade=0.05)


def charge():
    total = np.zeros(int(0.45 * RATE))
    place(total, slide(0.13, 1700.0, 0.4), 0.0)
    place(total, mix(click(0.025, 2500.0, 0.0018, 0.6), modes(0.08, [1100.0, 2300.0], [0.02, 0.012], [0.25, 0.14], 0.02)), 0.12)
    # let go: the bolt slams home
    place(total, mix(click(0.03, 3000.0, 0.002, 1.0), modes(0.18, [650.0, 1500.0, 2750.0, 4300.0], [0.05, 0.03, 0.02, 0.012], [0.5, 0.35, 0.2, 0.1], 0.02),
                     thump(0.1, 140.0, 0.028, 0.75)), 0.27)
    return finish(total, -3.0, fade=0.05)


def describe(name, x):
    print("%-28s %.2f s, peak %.2f, rms %.3f" % (name, len(x) / RATE, np.max(np.abs(x)), np.sqrt(np.mean(x * x))))


def main():
    if len(sys.argv) < 2:
        print(__doc__ if __doc__ else "usage: python synth_lot24_weapons.py <output folder>")
        return
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    sounds = {}
    for k in range(3):
        sounds["SW_SF_Shotgun_Fire_%02d" % (k + 1)] = shotgun_fire(400 + k)
        sounds["SW_SF_Shotgun_ShellIn_%02d" % (k + 1)] = shell_in(500 + k)
    for k in range(4):
        sounds["SW_SF_LMG_Fire_%02d" % (k + 1)] = lmg_fire(600 + k)
    sounds.update({"SW_SF_Shotgun_PumpBack": pump_back(), "SW_SF_Shotgun_PumpForward": pump_forward(), "SW_SF_Shotgun_ReloadStart": reload_start(),
                   "SW_SF_LMG_CoverOpen": cover_open(), "SW_SF_LMG_CoverClose": cover_close(), "SW_SF_LMG_MagOut": mag_out(), "SW_SF_LMG_MagIn": mag_in(),
                   "SW_SF_LMG_Belt": belt(), "SW_SF_LMG_Charge": charge()})
    for name, x in sounds.items():
        describe(name, x)
        write(out, name, x)


if __name__ == "__main__":
    main()
