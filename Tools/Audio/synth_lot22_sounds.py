# Strike Force - Lot 22: synthesized sounds (numpy only, no recording, no download).
#   SW_SF_Glass_Break_01..03   panes of a window breaking: the crack, then the shards on the ground. 0.9 s
#   SW_SF_Drone_Loop           propeller of the observation drone heard from the ground, loop. 4 s
#   SW_SF_Bomb_Whistle         the load of the air strike falling, just before the blasts. 1.0 s
#   SW_SF_Debris_Fall          stones and metal falling back after a blast. 1.8 s
#   SW_SF_Rain_Loop            steady rain on concrete, loop. 6 s
#   SW_SF_Rain_Metal_Loop      rain on steel containers, loop. 6 s
#   SW_SF_Thunder_01..02       thunder far away. 6 s
#   SW_SF_Harbor_Loop          a harbor at night: water against the quay, a hum, metal that creaks, loop. 8 s
#   SW_SF_Weapon_Inspect       the weapon turned in the hands. 1.3 s
#   SW_SF_Armory_Equip         an attachment locked on a rail. 0.3 s
#   SW_SF_Armory_Remove        an attachment taken off. 0.25 s
#   SW_SF_Heartbeat_Loop       the heart of a badly hurt player, two beats, loop. 0.68 s
# Usage: python synth_lot22_sounds.py <output folder>
# Then Tools/AssetSetup/setup_lot22_audio.py imports them (SF_LOT22_AUDIO = the same folder).
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synth_weapon_foley import RATE, t_axis, env_exp, biquad, noise, modes, click, thump, mix, place, finish, write


def norm(x):
    peak = np.max(np.abs(x))
    return x / peak if peak > 0 else x


def loop(x, cross):
    """Makes a loop of x: its last `cross` seconds are folded over its first ones"""
    n = int(cross * RATE)
    body = np.array(x[:-n], dtype=float)
    tail = x[-n:]
    ramp = np.linspace(0.0, 1.0, n)
    # equal power: the two halves are not correlated
    body[:n] = body[:n] * np.sqrt(ramp) + tail * np.sqrt(1.0 - ramp)
    return body


def level(x, peak_db):
    x = x - np.mean(x)
    return x / (np.max(np.abs(x)) or 1.0) * (10 ** (peak_db / 20))


def glass_break(seed):
    rng = np.random.default_rng(seed)
    total = np.zeros(int(0.9 * RATE))
    # the crack: a sharp click and the pane ringing for an instant
    place(total, norm(biquad(noise(0.02) * env_exp(0.02, 0.003), "hp", 2500.0)) * 1.0, 0.0)
    ring = [rng.uniform(2800.0, 7500.0) for _ in range(7)]
    place(total, modes(0.12, ring, [rng.uniform(0.01, 0.03) for _ in ring], [rng.uniform(0.1, 0.25) for _ in ring]), 0.0)
    # the burst of the pane: a band of high noise
    place(total, norm(biquad(biquad(noise(0.16), "hp", 3500.0), "lp", 11000.0) * env_exp(0.16, 0.04, attack=0.002)) * 0.7, 0.004)
    # the shards: many short pure notes, dense at first, then a few late ones on the ground
    for k in range(46):
        at = 0.02 + rng.exponential(0.16) if k < 38 else rng.uniform(0.45, 0.8)
        if at > 0.84:
            continue
        freq = rng.uniform(3200.0, 9800.0)
        length = rng.uniform(0.02, 0.07)
        t = t_axis(length)
        shard = np.sin(2.0 * np.pi * freq * t) * np.exp(-t / rng.uniform(0.004, 0.018)) + 0.4 * np.sin(2.0 * np.pi * freq * 1.52 * t) * np.exp(-t / 0.004)
        place(total, shard * rng.uniform(0.06, 0.3) * (1.0 - at * 0.7), at)
        place(total, click(0.006, freq * 0.8, 0.0008, rng.uniform(0.05, 0.2) * (1.0 - at * 0.7)), at)
    return finish(total, -3.0, fade=0.08)


def drone_loop():
    duration, cross = 4.5, 0.5
    t = t_axis(duration)
    # the propeller: a buzz of three blades, its pitch never quite steady
    drift = 1.0 + 0.012 * np.sin(2.0 * np.pi * 0.5 * t) + 0.006 * np.sin(2.0 * np.pi * 1.25 * t + 1.0)
    phase = 2.0 * np.pi * np.cumsum(92.0 * drift) / RATE
    buzz = sum(np.sin(phase * h + h) * g for h, g in ((1, 1.0), (2, 0.7), (3, 0.55), (4, 0.3), (5, 0.22), (6, 0.12), (8, 0.06)))
    buzz *= 1.0 + 0.18 * np.sin(2.0 * np.pi * 7.0 * t)
    # the engine behind it and the air
    engine = np.sin(2.0 * np.pi * np.cumsum(46.0 * drift) / RATE) * 0.5
    air = biquad(biquad(noise(duration), "bp", 900.0, 0.5), "lp", 2500.0) * 0.25 * (1.0 + 0.3 * np.sin(2.0 * np.pi * 0.25 * t))
    total = biquad(norm(buzz) * 0.8 + engine, "lp", 1800.0) + air
    return level(loop(total, cross), -6.0)


def bomb_whistle():
    duration = 1.0
    t = t_axis(duration)
    # a whistle that drops as the load comes down, louder until it hits
    freq = 2600.0 * np.exp(-t / 0.75) + 500.0
    phase = 2.0 * np.pi * np.cumsum(freq) / RATE
    tone = np.sin(phase) + 0.3 * np.sin(phase * 2.0 + 0.5)
    rush = biquad(noise(duration), "bp", 1600.0, 0.7)
    env = np.clip(t / 0.05, 0.0, 1.0) * np.exp((t - duration) / 0.3)
    return finish((tone * 0.5 + norm(rush) * 0.6) * env, -5.0, fade=0.02)


def debris_fall():
    rng = np.random.default_rng(22)
    total = np.zeros(int(1.8 * RATE))
    for _ in range(70):
        at = rng.uniform(0.0, 1.5) ** 1.4
        gain = rng.uniform(0.08, 0.5) * (1.0 - at / 1.8)
        if rng.random() < 0.7:
            # a stone: a dull knock
            place(total, mix(thump(0.05, rng.uniform(140.0, 420.0), rng.uniform(0.008, 0.02), gain), click(0.02, rng.uniform(900.0, 2600.0), 0.003, gain * 0.7)), at)
        else:
            # a piece of sheet metal
            freqs = [rng.uniform(700.0, 4200.0) for _ in range(4)]
            place(total, mix(modes(0.18, freqs, [rng.uniform(0.02, 0.07) for _ in freqs], [gain * 0.4] * 4), click(0.01, 3000.0, 0.002, gain * 0.5)), at)
    place(total, norm(biquad(noise(1.6), "bp", 2400.0, 0.5) * env_exp(1.6, 0.45, attack=0.05)) * 0.12, 0.0)
    return finish(total, -6.0, fade=0.3)


def rain_bed(duration, low, high, drops, drop_band, seed):
    rng = np.random.default_rng(seed)
    bed = biquad(biquad(noise(duration), "hp", low), "lp", high)
    # the rain is never even: slow swells of a few seconds
    t = t_axis(duration)
    bed *= 1.0 + 0.12 * np.sin(2.0 * np.pi * t / 2.7) + 0.08 * np.sin(2.0 * np.pi * t / 1.3 + 2.0)
    total = norm(bed) * 0.55
    # the near drops: short ticks over the bed
    for _ in range(drops):
        at = rng.uniform(0.0, duration - 0.05)
        place(total, click(0.012, rng.uniform(*drop_band), rng.uniform(0.0008, 0.003), rng.uniform(0.04, 0.22)), at)
    return total


def rain_loop():
    total = rain_bed(6.6, 500.0, 9500.0, 900, (2500.0, 8000.0), 221)
    # the water running on the ground: a lower, softer band
    total += norm(biquad(noise(6.6), "bp", 700.0, 0.6)) * 0.18
    return level(loop(total, 0.6), -9.0)


def rain_metal_loop():
    rng = np.random.default_rng(222)
    total = rain_bed(6.6, 900.0, 8000.0, 500, (1800.0, 5000.0), 223) * 0.8
    # each drop rings the steel of a container for an instant
    for _ in range(420):
        at = rng.uniform(0.0, 6.5)
        freqs = [rng.uniform(380.0, 2600.0) for _ in range(3)]
        place(total, modes(0.09, freqs, [rng.uniform(0.008, 0.035) for _ in freqs], [rng.uniform(0.02, 0.09)] * 3), at)
    total += norm(biquad(noise(6.6), "bp", 260.0, 1.2)) * 0.16
    return level(loop(total, 0.6), -9.0)


def thunder(seed):
    rng = np.random.default_rng(seed)
    duration = 6.0
    total = np.zeros(int(duration * RATE))
    # several rolls, each one a low noise that swells and dies, further and further
    at = 0.0
    for k in range(rng.integers(4, 7)):
        length = rng.uniform(1.2, 2.6)
        roll = biquad(biquad(noise(length), "lp", rng.uniform(90.0, 220.0)), "hp", 22.0)
        t = t_axis(length)
        roll *= np.clip(t / rng.uniform(0.05, 0.3), 0.0, 1.0) * np.exp(-t / rng.uniform(0.4, 0.9))
        place(total, norm(roll) * rng.uniform(0.5, 1.0) * (1.0 - at / duration * 0.6), at)
        at += rng.uniform(0.35, 0.9)
        if at > duration - 2.7:
            break
    # the first crack, dulled by the distance
    place(total, norm(biquad(noise(0.5), "bp", 420.0, 0.6) * env_exp(0.5, 0.12, attack=0.01)) * 0.5, 0.02)
    return finish(np.tanh(total * 1.3), -4.0, fade=1.2)


def harbor_loop():
    rng = np.random.default_rng(224)
    duration, cross = 9.0, 1.0
    t = t_axis(duration)
    # the hum of a harbor at night: generators and a ship far away
    hum = np.sin(2.0 * np.pi * 50.0 * t) * 0.3 + np.sin(2.0 * np.pi * 100.0 * t + 1.0) * 0.12 + np.sin(2.0 * np.pi * 73.5 * t) * 0.18 * (1.0 + 0.3 * np.sin(2.0 * np.pi * 0.11 * t))
    wind = biquad(noise(duration), "lp", 320.0) * (1.0 + 0.4 * np.sin(2.0 * np.pi * t / 4.5))
    total = hum * 0.35 + norm(wind) * 0.5
    # the water against the quay: slow washes
    at = 0.3
    while at < duration - 1.6:
        length = rng.uniform(0.9, 1.5)
        wash = biquad(biquad(noise(length), "bp", rng.uniform(500.0, 900.0), 0.5), "lp", 2600.0) * np.sin(np.linspace(0.0, np.pi, int(length * RATE))) ** 2
        place(total, norm(wash) * rng.uniform(0.12, 0.26), at)
        at += rng.uniform(1.3, 2.4)
    # steel that creaks and a chain, far away
    for at in (2.2, 6.4):
        length = 0.9
        tt = t_axis(length)
        creak = np.sin(2.0 * np.pi * np.cumsum(310.0 + 60.0 * np.sin(2.0 * np.pi * 2.3 * tt)) / RATE) * np.sin(np.linspace(0.0, np.pi, len(tt))) ** 2
        place(total, biquad(creak, "bp", 600.0, 2.0) * 0.07, at)
    for k in range(5):
        place(total, modes(0.25, [1450.0, 2330.0, 3980.0], [0.06, 0.04, 0.03], [0.03, 0.02, 0.012], 0.03), 4.2 + k * 0.13 + rng.uniform(0.0, 0.03))
    return level(loop(total, cross), -10.0)


def weapon_inspect():
    total = np.zeros(int(1.3 * RATE))
    # the hand turns the weapon: cloth, the sling, small parts that settle
    for at, length, gain in ((0.0, 0.34, 0.5), (0.5, 0.3, 0.4), (0.92, 0.3, 0.45)):
        rustle = biquad(noise(length), "lp", 2400.0) * np.sin(np.linspace(0.0, np.pi, int(length * RATE))) ** 1.5
        place(total, norm(rustle) * gain, at)
    for at, freq, gain in ((0.12, 2700.0, 0.4), (0.3, 3600.0, 0.3), (0.62, 2200.0, 0.45), (0.71, 4100.0, 0.25), (1.02, 2900.0, 0.35)):
        place(total, mix(click(0.03, freq, 0.002, gain), modes(0.07, [freq * 0.7, freq * 1.45], [0.018, 0.01], [0.08, 0.05], 0.05)), at)
    place(total, thump(0.1, 150.0, 0.03, 0.3), 1.05)
    return finish(total, -7.0, fade=0.1)


def armory_click(lock):
    total = np.zeros(int((0.3 if lock else 0.25) * RATE))
    if lock:
        # slid on the rail, then the lever closes
        slide = biquad(noise(0.09), "bp", 2100.0, 0.9) * np.sin(np.linspace(0.0, np.pi, int(0.09 * RATE)))
        place(total, norm(slide) * 0.3, 0.0)
        place(total, mix(click(0.03, 3300.0, 0.002, 0.9), modes(0.12, [1900.0, 3350.0, 5200.0], [0.03, 0.02, 0.012], [0.3, 0.2, 0.1], 0.02)), 0.1)
        place(total, thump(0.06, 210.0, 0.014, 0.5), 0.1)
    else:
        place(total, mix(click(0.025, 2600.0, 0.002, 0.7), modes(0.08, [1500.0, 2900.0], [0.02, 0.012], [0.2, 0.12], 0.02)), 0.0)
        slide = biquad(noise(0.1), "bp", 1700.0, 0.9) * np.sin(np.linspace(0.0, np.pi, int(0.1 * RATE)))
        place(total, norm(slide) * 0.3, 0.04)
    return finish(total, -6.0, fade=0.03)


def heartbeat_loop():
    """Two low beats, the second one shorter and a little higher, then the rest of the cycle silent: the loop closes on
    silence"""
    total = np.zeros(int(0.68 * RATE))
    place(total, thump(0.2, 52.0, 0.05, 1.0), 0.02)
    place(total, thump(0.16, 64.0, 0.038, 0.62), 0.25)
    # the skin over it: nothing above 300 Hz
    total = biquad(biquad(total, "lp", 300.0), "lp", 300.0)
    total[-int(0.02 * RATE):] *= np.linspace(1.0, 0.0, int(0.02 * RATE))
    return finish(total, -6.0, fade=0.0)


def describe(name, x):
    print("%-28s %.2f s, peak %.2f, rms %.3f" % (name, len(x) / RATE, np.max(np.abs(x)), np.sqrt(np.mean(x * x))))


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(folder, exist_ok=True)
    sounds = [("SW_SF_Glass_Break_01", glass_break(31)), ("SW_SF_Glass_Break_02", glass_break(32)), ("SW_SF_Glass_Break_03", glass_break(33)),
              ("SW_SF_Drone_Loop", drone_loop()), ("SW_SF_Bomb_Whistle", bomb_whistle()), ("SW_SF_Debris_Fall", debris_fall()),
              ("SW_SF_Rain_Loop", rain_loop()), ("SW_SF_Rain_Metal_Loop", rain_metal_loop()),
              ("SW_SF_Thunder_01", thunder(41)), ("SW_SF_Thunder_02", thunder(42)), ("SW_SF_Harbor_Loop", harbor_loop()),
              ("SW_SF_Weapon_Inspect", weapon_inspect()), ("SW_SF_Armory_Equip", armory_click(True)), ("SW_SF_Armory_Remove", armory_click(False)),
              ("SW_SF_Heartbeat_Loop", heartbeat_loop())]
    only = os.environ.get("SF_SYNTH_ONLY", "")
    if only:
        sounds = [s for s in sounds if s[0] in only.split(",")]
    for name, x in sounds:
        write(folder, name, x)
        describe(name, x)


if __name__ == "__main__":
    main()
