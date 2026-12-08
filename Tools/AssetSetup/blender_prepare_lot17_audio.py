"""
Lot 17: gunshot sounds of Docs/ArtDirection converted for Unreal, with the audio library of Blender (Audaspace, FFmpeg).
The sources are only read; working copies go to <output>/audio (D:/StrikeForce_Storage/Work/Lot17_Prepared/audio):
- Sound_AK47.mp3: Unreal does not import MP3 -> 16 bit WAV, 48 kHz, stereo (first person) and mono (heard by the others);
- Sound_AKS.wav: copy in stereo (first person) and a mono version (heard by the others, spatialized);
- Sniper_Sound.wav: already mono, converted to 16 bit WAV as is (first person and others).
    blender.exe -b --factory-startup --python Tools/AssetSetup/blender_prepare_lot17_audio.py -- <ArtDirection> <output>
"""
import sys, os, json
import aud

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], os.path.join(argv[1], "audio")
os.makedirs(OUT, exist_ok=True)
report = {}


def write(sound, name, rate, channels):
    path = os.path.join(OUT, name + ".wav")
    s = sound.resample(rate, False) if rate else sound
    if channels == 1 and sound.specs[1] == 2:
        # the downmix adds the two channels: half gain, or the louder shots clip
        s = s.volume(0.5)
    s = s.rechannel(channels)
    s.write(path, rate=rate, channels=channels, format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    report[name] = {"rate": rate, "channels": channels, "bytes": os.path.getsize(path)}


# Sound_AK47.mp3 is a burst of about ten shots (one every 106 ms, measured by the autocorrelation of its envelope): played at
# each shot it would sound like a burst per round. The last shot of the burst, with its natural tail, is used (1.07 s to the
# end), with a 5 ms fade in. The two other files are single shots
SEGMENTS = {"Sound_AK47.mp3": (1.07, 2.0)}

for src, base, rate in [("Sound_AK47.mp3", "SW_SF_AK47_Fire", 48000), ("Sound_AKS.wav", "SW_SF_AKS_Fire", 44100),
                        ("Sniper_Sound.wav", "SW_SF_SR96_Fire", 44100)]:
    snd = aud.Sound(os.path.join(SRC, src))
    specs = snd.specs
    report[src] = {"source_rate": specs[0], "source_channels": specs[1], "length_s": round(snd.length / specs[0], 3) if snd.length > 0 else None}
    if src in SEGMENTS:
        start, end = SEGMENTS[src]
        # the last shot of the burst is quieter than the attack of the file: brought to a 0.97 peak (measured: 0.594)
        snd = snd.limit(start, end).fadein(0.0, 0.005).volume(0.97 / 0.594)
        report[src]["segment_s"] = [start, end]
    write(snd, base + "_Stereo", rate, 2)
    write(snd, base + "_Mono", rate, 1)
json.dump(report, open(os.path.join(OUT, "audio_report.json"), "w"), indent=1)
print("LOT17 AUDIO DONE")
