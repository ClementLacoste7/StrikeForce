# Strike Force - Lot 22: sounds of the panes, of the kill streaks, of the weapon handling, of the armory and of the second map.
# Run in the full editor (Tools/Automation/run_editor.ps1).
#
#   /Game/Audio/Impacts     SW_SF_Glass_Break_01..03 and the cue SCUE_Impact_Glass (AShooterGlassPane)
#   /Game/Audio/Streaks     SW_SF_Drone_Loop (loop), SW_SF_Bomb_Whistle, SW_SF_Debris_Fall
#   /Game/Audio/Weapons     Waves/SW_SF_Weapon_Inspect
#   /Game/Audio/UI          Waves/SW_SF_Armory_Equip, SW_SF_Armory_Remove
#   /Game/Audio/Ambience    Waves/SW_SF_Rain_Loop, SW_SF_Rain_Metal_Loop, SW_SF_Harbor_Loop (loops), SW_SF_Thunder_01..02, and
#                           the cues SCUE_Amb_Rain, SCUE_Amb_RainMetal, SCUE_Amb_Harbor (loops), SCUE_Evt_Thunder
#   /Game/Weapons/<weapon>/Audio  the shot heard by the others (SCUE_<weapon>_Fire_3P) of the AK-47, the AKS, the SMG and
#                           the SR96 gets the distance layers the rifle has had since Lot 9: its own shot up close, a duller
#                           body and a distant crack from 20 to 40 m, a far crack beyond 50 m (stage layers)
# Sources: Tools/Audio/synth_lot22_sounds.py (same folder).
#
# Environment: SF_LOT22_AUDIO (folder of the WAV files), SF_REPORT (report file), SF_QUIT_EDITOR=1,
#              SF_STAGES (sounds, layers, mix; all by default)
#   /Game/Audio/UI/Waves    SW_SF_Heartbeat_Loop, the heart heard when the health is low, in the interface class: the
#                           dynamic mix that muffles the world leaves it clear (stage mix)
import os
import traceback

import unreal

AUDIO_SRC = os.environ.get("SF_LOT22_AUDIO", "D:/StrikeForce_Storage/Work/Lot22/audio")
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "audio_setup.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "sounds,layers,mix").split(",") if s]
WAVES = "/Game/Audio/Weapons/Waves/"
# the shot of a weapon heard by the others: (cue, [groups of its own waves, one layer each])
W = "/Game/Weapons/"
SMG_WAV = W + "SMG/Pack/ModernWeapons/GermanSMG/SoundWavs/SW_GermanSMG_"
SHOTS = [
    (W + "AK47/Audio/SCUE_AK47_Fire_3P", [[W + "AK47/Audio/SW_SF_AK47_Fire_Mono"]]),
    (W + "AKS/Audio/SCUE_AKS_Fire_3P", [[W + "AKS/Audio/SW_SF_AKS_Fire_Mono"]]),
    (W + "SMG/Audio/SCUE_SMG_Fire_3P", [[SMG_WAV + "Fire_a", SMG_WAV + "Fire_b", SMG_WAV + "Fire_c"], [SMG_WAV + "Tail_a", SMG_WAV + "Tail_b", SMG_WAV + "Tail_c"]]),
    (W + "SR96/Audio/SCUE_SR96_Fire_3P_New", [[W + "SR96/Audio/SW_SF_SR96_Fire_Mono"]]),
]
# the distance layers of the rifle (Lyra set, mono): (prefix, first, last, fade in, fade out, volume)
FAR_LAYERS = [
    ("SW_Weapons_Rifle2_Noise-Interior-Distant_%02d_M", 1, 12, (2000.0, 4000.0), (0.0, 0.0), 0.75),
    ("SW_Weapons_Rifle_Punch-Distant_%02d_M", 1, 8, (2000.0, 4000.0), (5500.0, 8000.0), 0.9),
    ("SW_Weapons_Rifle_Punch-Far_%02d_M", 1, 8, (5000.0, 7500.0), (0.0, 0.0), 1.0),
]
tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
MIX = "/Game/Audio/Mixes"
ATT = "/Game/Audio/Attenuation"
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot22Audio] " + str(text))


def load_or_create(folder, name, cls, factory):
    path = "%s/%s" % (folder, name)
    if eal.does_asset_exist(path):
        return eal.load_asset(path)
    created = tools.create_asset(name, folder, cls, factory)
    if not created:
        raise RuntimeError("could not create " + path)
    return created


def import_wave(name, folder, sound_class, priority=None, looping=False):
    source = os.path.join(AUDIO_SRC, name + ".wav")
    if not os.path.exists(source):
        log("WARNING missing file %s" % source)
        return None
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    wave = eal.load_asset(folder + "/" + name)
    if not wave:
        log("WARNING sound not imported: " + name)
        return None
    wave.set_editor_property("sound_class_object", unreal.load_asset(MIX + "/" + sound_class))
    wave.set_editor_property("looping", looping)
    if priority is not None:
        wave.set_editor_property("priority", priority)
    eal.save_loaded_asset(wave, False)
    log("sound %-26s %.2f s, class %s%s" % (name, wave.get_editor_property("duration"), sound_class, ", loop" if looping else ""))
    return wave


def cue(folder, name, waves, sound_class, like, volume=(1.0, 1.0), pitch=(1.0, 1.0), loop=False, delay=(0.0, 0.0), level=1.0):
    """A cue of one layer picking one of the waves; class, attenuation and concurrency as the cue `like` when given"""
    waves = [w for w in waves if w]
    if not waves:
        log("WARNING cue %s not built: no wave" % name)
        return None
    layer = unreal.StrikeForceCueLayer()
    layer.set_editor_property("waves", waves)
    layer.set_editor_property("volume", 1.0)
    asset = load_or_create(folder, name, unreal.SoundCue, unreal.SoundCueFactoryNew())
    ok = unreal.StrikeForceAudioEditorLibrary.build_sound_cue(asset, [layer], volume[0], volume[1], pitch[0], pitch[1], loop, delay[0], delay[1])
    asset.set_editor_property("sound_class_object", unreal.load_asset(MIX + "/" + sound_class))
    reference = eal.load_asset(like) if like else None
    if reference:
        asset.set_editor_property("attenuation_settings", reference.get_editor_property("attenuation_settings"))
        asset.set_editor_property("concurrency_set", reference.get_editor_property("concurrency_set"))
    asset.set_editor_property("volume_multiplier", level)
    eal.save_loaded_asset(asset, False)
    log("cue %-22s %d waves, ok=%s, like %s" % (name, len(waves), ok, like.split("/")[-1] if like else "nothing"))
    return asset


def layer(waves, volume, fade_in=(0.0, 0.0), fade_out=(0.0, 0.0)):
    entry = unreal.StrikeForceCueLayer()
    entry.set_editor_property("waves", waves)
    entry.set_editor_property("volume", volume)
    entry.set_editor_property("fade_in_start", fade_in[0])
    entry.set_editor_property("fade_in_end", fade_in[1])
    entry.set_editor_property("fade_out_start", fade_out[0])
    entry.set_editor_property("fade_out_end", fade_out[1])
    return entry


def stage_shot_layers():
    """The shot of each weapon heard from far: its own waves fade out between 25 and 45 m, the distance layers of the
    rifle take over. Class, attenuation, concurrency and level of the cue are kept as they are"""
    far = []
    for pattern, first, last, fade_in, fade_out, volume in FAR_LAYERS:
        waves = [w for w in (eal.load_asset(WAVES + pattern % k) for k in range(first, last + 1)) if w]
        if not waves:
            log("WARNING no wave for the layer " + pattern)
            continue
        far.append((waves, volume, fade_in, fade_out))
    for path, groups in SHOTS:
        asset = eal.load_asset(path)
        if not asset:
            log("WARNING missing cue " + path)
            continue
        layers = []
        for names in groups:
            waves = [w for w in (eal.load_asset(n) for n in names) if w]
            if waves:
                layers.append(layer(waves, 1.0, fade_out=(2500.0, 4500.0)))
        if not layers:
            log("WARNING %s: none of its own waves found, left as it is" % path)
            continue
        for waves, volume, fade_in, fade_out in far:
            layers.append(layer(waves, volume, fade_in, fade_out))
        ok = unreal.StrikeForceAudioEditorLibrary.build_sound_cue(asset, layers, 0.92, 1.0, 0.96, 1.04, False, 0.0, 0.0)
        eal.save_loaded_asset(asset, False)
        log("shot %-24s %d layers (%d of its own, %d of distance), ok=%s, attenuation %s" % (
            path.split("/")[-1], len(layers), len(layers) - len(far), len(far), ok,
            asset.get_editor_property("attenuation_settings").get_name() if asset.get_editor_property("attenuation_settings") else "none"))


def stage_sounds():
    if True:
        glass = [import_wave("SW_SF_Glass_Break_%02d" % k, "/Game/Audio/Impacts/Waves", "SC_SF_Impacts") for k in (1, 2, 3)]
        cue("/Game/Audio/Impacts", "SCUE_Impact_Glass", glass, "SC_SF_Impacts", "/Game/Audio/Impacts/SCUE_Impact_Concrete", (0.9, 1.0), (0.94, 1.06))
        import_wave("SW_SF_Drone_Loop", "/Game/Audio/Streaks", "SC_SF_Weapons", 3.0, looping=True)
        import_wave("SW_SF_Bomb_Whistle", "/Game/Audio/Streaks", "SC_SF_Weapons", 3.0)
        import_wave("SW_SF_Debris_Fall", "/Game/Audio/Streaks", "SC_SF_Impacts", 3.0)
        import_wave("SW_SF_Weapon_Inspect", "/Game/Audio/Weapons/Waves", "SC_SF_Weapons")
        import_wave("SW_SF_Armory_Equip", "/Game/Audio/UI/Waves", "SC_SF_UI")
        import_wave("SW_SF_Armory_Remove", "/Game/Audio/UI/Waves", "SC_SF_UI")
        amb = "/Game/Audio/Ambience"
        like = amb + "/SCUE_Amb_OutdoorA"
        rain = import_wave("SW_SF_Rain_Loop", amb + "/Waves", "SC_SF_Ambience", looping=True)
        metal = import_wave("SW_SF_Rain_Metal_Loop", amb + "/Waves", "SC_SF_Ambience", looping=True)
        harbor = import_wave("SW_SF_Harbor_Loop", amb + "/Waves", "SC_SF_Ambience", looping=True)
        thunder = [import_wave("SW_SF_Thunder_%02d" % k, amb + "/Waves", "SC_SF_Ambience") for k in (1, 2)]
        cue(amb, "SCUE_Amb_Rain", [rain], "SC_SF_Ambience", like, loop=True)
        cue(amb, "SCUE_Amb_RainMetal", [metal], "SC_SF_Ambience", amb + "/SCUE_Amb_Generator", loop=True)
        cue(amb, "SCUE_Amb_Harbor", [harbor], "SC_SF_Ambience", like, loop=True)
        cue(amb, "SCUE_Evt_Thunder", thunder, "SC_SF_Ambience", amb + "/SCUE_Evt_Crane", (0.7, 1.0), (0.9, 1.08))


# what the mix of the announcer lowers while a line plays (Lot 21: 0.55, 0.75, 0.75, 0.6): the shots and the impacts go
# lower, the voice was not clear enough over a firefight. The steps are still left alone
DUCK = (("SC_SF_Ambience", 0.5), ("SC_SF_Weapons", 0.55), ("SC_SF_Impacts", 0.55), ("SC_SF_Music", 0.6))


def stage_mix():
    """The sound of the dynamic mix (the heart of a badly hurt player) and the mix pushed by the voice of the announcer"""
    import_wave("SW_SF_Heartbeat_Loop", "/Game/Audio/UI/Waves", "SC_SF_UI", 4.0, looping=True)
    mix = eal.load_asset(MIX + "/SM_SF_AnnouncerDuck")
    if not mix:
        log("WARNING SM_SF_AnnouncerDuck missing: run Tools/AssetSetup/setup_lot21_audio.py")
        return
    adjusters = []
    for name, volume in DUCK:
        adj = unreal.SoundClassAdjuster()
        adj.set_editor_property("sound_class_object", eal.load_asset(MIX + "/" + name))
        adj.set_editor_property("volume_adjuster", volume)
        adj.set_editor_property("pitch_adjuster", 1.0)
        adj.set_editor_property("apply_to_children", True)
        adjusters.append(adj)
    mix.set_editor_property("sound_class_effects", adjusters)
    eal.save_loaded_asset(mix, False)
    log("mix SM_SF_AnnouncerDuck %s" % (list(DUCK),))


def main():
    try:
        if "sounds" in STAGES:
            stage_sounds()
        if "mix" in STAGES:
            stage_mix()
        if "layers" in STAGES:
            stage_shot_layers()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
