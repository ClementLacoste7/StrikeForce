# Strike Force - Lot 22: measures the output of the game recorded during a match (the autoplay part of the probe with
# SF_AUTO_RECORD=1). Local analysis only (numpy, scipy), nothing is listened to and nothing leaves this PC.
#   peak                  highest sample, and the share of the samples over the threshold of the safety limiter (-1.5 dBFS)
#   integrated loudness   ITU-R BS.1770 (K weighting, gates at -70 LUFS and at 10 LU under the mean), in LUFS
#   loudness range        spread of the loudness over 3 s windows (10th to 95th percentile)
#   voice                 for each line of the announcer, the level of the voice band (300 to 3400 Hz) while the line plays
#                         against the same band in the 3 s before it: how far the voice stands over the rest. The 3 s are
#                         taken where no other line was playing (lines said one after the other were measured against
#                         the voice itself)
# The match is recorded with the general volume lowered (--master, percent) to stay quiet on the speakers. The volume is
# applied to each sound before the mix, so the levels at 100 percent are the recorded ones scaled back: that is what is
# reported. The limiter only works above its threshold, the scaled signal says how often it would.
# Usage: python analyze_match_audio.py <recording.wav> [--master 6] [--probe <probe json with measures.autoplay.voice_timeline>]
#        [--json <file to write>]
import argparse
import json
import wave

import numpy as np
from scipy import signal

RATE = 48000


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
    data = data.reshape(-1, channels)
    if rate != RATE:
        g = np.gcd(RATE, rate)
        data = signal.resample_poly(data, RATE // g, rate // g, axis=0)
    return data


def k_weight(x):
    """The two filters of BS.1770 at 48 kHz: a high shelf for the head, a high pass"""
    x = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585], x, axis=0)
    return signal.lfilter([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621], x, axis=0)


def block_loudness(weighted, seconds, hop):
    n, step = int(seconds * RATE), int(hop * RATE)
    power = np.sum(weighted * weighted, axis=1)
    sums = np.concatenate(([0.0], np.cumsum(power)))
    starts = np.arange(0, len(power) - n + 1, step)
    mean = (sums[starts + n] - sums[starts]) / n
    return -0.691 + 10.0 * np.log10(np.maximum(mean, 1e-12))


def integrated(weighted):
    blocks = block_loudness(weighted, 0.4, 0.1)
    kept = blocks[blocks > -70.0]
    if len(kept) == 0:
        return None
    gate = 10.0 * np.log10(np.mean(10.0 ** (kept / 10.0))) - 10.0
    kept = kept[kept > gate]
    return float(10.0 * np.log10(np.mean(10.0 ** (kept / 10.0))))


def db(v):
    return round(float(20.0 * np.log10(max(float(v), 1e-9))), 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("wav")
    parser.add_argument("--master", type=float, default=6.0)
    parser.add_argument("--probe", default="")
    parser.add_argument("--json", default="")
    args = parser.parse_args()

    x = read(args.wav) * (100.0 / args.master)
    mono = x.mean(axis=1)
    peak = float(np.max(np.abs(x)))
    limiter = 10.0 ** (-1.5 / 20.0)
    weighted = k_weight(x)
    short = block_loudness(weighted, 3.0, 1.0)
    short = short[short > -70.0]
    momentary = block_loudness(weighted, 0.4, 0.1)
    out = {
        "seconds": round(len(x) / RATE, 1), "master_percent_of_the_recording": args.master,
        "peak_dbfs_before_the_limiter": db(peak), "recorded_peak_dbfs": db(peak * args.master / 100.0),
        "share_of_samples_over_the_limiter": round(float(np.mean(np.abs(x) > limiter)), 5),
        "share_of_samples_over_full_scale_before_the_limiter": round(float(np.mean(np.abs(x) > 1.0)), 5),
        "integrated_lufs": round(integrated(weighted), 1) if integrated(weighted) is not None else None,
        "loudest_3_s_lufs": round(float(np.max(short)), 1) if len(short) else None,
        "loudest_400_ms_lufs": round(float(np.max(momentary)), 1),
        "loudness_range_lu": round(float(np.percentile(short, 95) - np.percentile(short, 10)), 1) if len(short) else None,
        "quiet_share_under_minus_50_lufs": round(float(np.mean(momentary < -50.0)), 3),
    }
    timeline = []
    if args.probe:
        try:
            timeline = json.load(open(args.probe, encoding="utf-8"))["measures"]["autoplay"].get("voice_timeline", [])
        except Exception as error:
            out["voice_error"] = str(error)
    if timeline:
        band = signal.sosfilt(signal.butter(4, [300.0, 3400.0], btype="bandpass", fs=RATE, output="sos"), mono)
        rows = []
        spoken = np.zeros(len(band), dtype=bool)
        for name, start, length in timeline:
            # a line, and the half second the mix takes to come back after it
            spoken[max(int((start - 0.1) * RATE), 0):int((start + length + 0.5) * RATE)] = True
        for name, start, length in timeline:
            a, b = int((start + 0.15) * RATE), int((start + length) * RATE)
            if a < 0 or b > len(band) or b - a < RATE // 4:
                continue
            # the last 3 s before the line during which no line was playing
            free = np.flatnonzero(~spoken[:max(int((start - 0.2) * RATE), 0)])
            free = free[-int(2.8 * RATE):]
            if len(free) < RATE // 2:
                continue
            voice = float(np.sqrt(np.mean(band[a:b] ** 2)))
            before = float(np.sqrt(np.mean(band[free] ** 2)))
            rows.append({"line": name, "at_s": start, "voice_band_dbfs": db(voice), "before_dbfs": db(before), "over_the_rest_db": round(db(voice) - db(before), 1)})
        over = [r["over_the_rest_db"] for r in rows]
        out["voice"] = {"lines_measured": len(rows), "median_over_the_rest_db": round(float(np.median(over)), 1) if over else None,
                        "lowest_over_the_rest_db": min(over) if over else None, "share_of_lines_6_db_over_the_rest": round(float(np.mean(np.array(over) >= 6.0)), 2) if over else None,
                        "lines": rows}
    out["criteria"] = {
        "no_clipping": out["share_of_samples_over_full_scale_before_the_limiter"] < 0.0005,
        "loudness_in_range": out["integrated_lufs"] is not None and -30.0 <= out["integrated_lufs"] <= -14.0,
        "voice_over_the_rest": bool(timeline) and out.get("voice", {}).get("share_of_lines_6_db_over_the_rest") is not None and out["voice"]["share_of_lines_6_db_over_the_rest"] >= 0.7,
    }
    print(json.dumps(out, indent=1))
    if args.json:
        json.dump(out, open(args.json, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
