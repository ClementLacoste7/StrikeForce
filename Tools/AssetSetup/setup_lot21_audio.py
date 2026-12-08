# Strike Force - Lot 21: sounds of the kill streaks, of the objectives and of the announcer, and the mix of the lot.
# Run in the full editor (Tools/Automation/run_editor.ps1).
#
#   /Game/Audio/Streaks     SW_SF_Explosion, SW_SF_Airstrike_Approach (weapons class), SW_SF_Streak_Ready (UI class)
#   /Game/Audio/Objectives  SW_SF_Flag_Captured, SW_SF_Flag_Lost (UI class)
#   /Game/Audio/Announcer   SW_SF_VO_<line> (announcer class), every file of the announcer folder
#   /Game/Audio/Mixes       SC_SF_Announcer (under Effects, plays in pause) and SM_SF_AnnouncerDuck, the mix it pushes while a
#                           line plays: ambience, shots, impacts and music lower
#   /Game/Audio/Attenuation ATT_SF_Gunshot and ATT_SF_Footsteps: ranges and curves for the distances of Quarry Outpost
#   /Game/Audio/Footsteps   SCUE_Step_Dirt: the generic step and a layer of gravel, for the dirt ground (SurfaceType4)
# Sources: Tools/Audio/synth_lot21_sounds.py, make_lot21_announcer.ps1 then process_lot21_announcer.py, make_lot21_steps.py
# (same output folder). The priorities: the announcer first, then the sounds of the objectives and of the streaks.
#
# Environment: SF_LOT21_AUDIO (folder of the WAV files), SF_REPORT (report file),
#              SF_STAGES (sounds, announcer, mix, steps, cues; all by default)
import os
import traceback

import unreal

AUDIO_SRC = os.environ.get("SF_LOT21_AUDIO", "D:/StrikeForce_Storage/Work/Lot21/audio")
REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "Lot21", "audio_setup.txt"))
STAGES = [s for s in os.environ.get("SF_STAGES", "sounds,announcer,mix,steps,cues").split(",") if s]
tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
MIX = "/Game/Audio/Mixes"
ATT = "/Game/Audio/Attenuation"
STEPS = "/Game/Audio/Footsteps"
WEAPONS_CLASS = MIX + "/SC_SF_Weapons"
UI_CLASS = MIX + "/SC_SF_UI"
ANNOUNCER_CLASS = MIX + "/SC_SF_Announcer"

# what the announcer lowers while it speaks
DUCK = (("SC_SF_Ambience", 0.55), ("SC_SF_Weapons", 0.75), ("SC_SF_Impacts", 0.75), ("SC_SF_Music", 0.6))

# name: inner radius (cm), falloff distance (cm), attenuation at the end of the falloff (dB), low pass at the end (Hz)
# Shots: 74 m and -60 dB before (a rifle 35 m away came 27 dB under a close one, the far side of Quarry was silent); now a
# shot is heard across the map (136 m corner to corner), 9 dB down at 35 m, 18 dB at 70 m, duller with the distance.
# Steps: 26 m and -60 dB before (20 dB down at 10 m); now 10 dB down at 10 m, 22 dB at 20 m.
ATTENUATIONS = {
    "ATT_SF_Gunshot": (500.0, 16000.0, -42.0, 2200.0),
    "ATT_SF_Footsteps": (200.0, 3200.0, -40.0, 3500.0),
}
PRIORITIES = {"announcer": 10.0, "objective": 5.0, "streak": 3.0}
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot21Audio] " + str(text))


def load_or_create(folder, name, cls, factory):
    path = "%s/%s" % (folder, name)
    if eal.does_asset_exist(path):
        return eal.load_asset(path)
    created = tools.create_asset(name, folder, cls, factory)
    if not created:
        raise RuntimeError("could not create " + path)
    return created


def import_wave(name, folder, sound_class, priority=None, asset_name=None):
    source = os.path.join(AUDIO_SRC, name + ".wav")
    if not os.path.exists(source):
        log("WARNING missing file %s" % source)
        return None
    asset_name = asset_name or name
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    wave = eal.load_asset(folder + "/" + asset_name)
    if wave:
        wave.set_editor_property("sound_class_object", unreal.load_asset(sound_class))
        if priority is not None:
            wave.set_editor_property("priority", priority)
        eal.save_loaded_asset(wave, False)
        log("sound %-30s %.2f s, class %s, priority %.0f" % (asset_name, wave.get_editor_property("duration"), sound_class.split("/")[-1],
                                                             wave.get_editor_property("priority")))
    else:
        log("WARNING sound not imported: " + name)
    return wave


def stage_sounds():
    import_wave("SW_SF_Explosion", "/Game/Audio/Streaks", WEAPONS_CLASS, PRIORITIES["streak"])
    import_wave("SW_SF_Airstrike_Approach", "/Game/Audio/Streaks", WEAPONS_CLASS, PRIORITIES["streak"])
    import_wave("SW_SF_Streak_Ready", "/Game/Audio/Streaks", UI_CLASS, PRIORITIES["objective"])
    import_wave("SW_SF_Flag_Captured", "/Game/Audio/Objectives", UI_CLASS, PRIORITIES["objective"])
    import_wave("SW_SF_Flag_Lost", "/Game/Audio/Objectives", UI_CLASS, PRIORITIES["objective"])


def stage_announcer():
    """The class of the voice, the mix it pushes while it speaks, then the lines"""
    effects = eal.load_asset(MIX + "/SC_SF_Effects")
    voice = load_or_create(MIX, "SC_SF_Announcer", unreal.SoundClass, unreal.SoundClassFactory())
    # the parent takes the class in its children as soon as the parent is set: it is saved in every case (left unsaved, the
    # voice was outside the tree on disk and did not follow the volume settings: seen on the recorded output)
    voice.set_editor_property("parent_class", effects)
    children = list(effects.get_editor_property("child_classes"))
    if voice not in children:
        children.append(voice)
        effects.set_editor_property("child_classes", children)
    eal.save_loaded_asset(effects, False)
    log("children of SC_SF_Effects: %s" % sorted(c.get_name() for c in effects.get_editor_property("child_classes") if c))
    props = voice.get_editor_property("properties")
    props.set_editor_property("is_ui_sound", True)
    voice.set_editor_property("properties", props)

    mix = load_or_create(MIX, "SM_SF_AnnouncerDuck", unreal.SoundMix, unreal.SoundMixFactory())
    adjusters = []
    for name, volume in DUCK:
        adj = unreal.SoundClassAdjuster()
        adj.set_editor_property("sound_class_object", eal.load_asset(MIX + "/" + name))
        adj.set_editor_property("volume_adjuster", volume)
        adj.set_editor_property("pitch_adjuster", 1.0)
        adj.set_editor_property("apply_to_children", True)
        adjusters.append(adj)
    mix.set_editor_property("sound_class_effects", adjusters)
    mix.set_editor_property("initial_delay", 0.0)
    mix.set_editor_property("fade_in_time", 0.15)
    mix.set_editor_property("duration", -1.0)
    mix.set_editor_property("fade_out_time", 0.45)
    eal.save_loaded_asset(mix, False)

    modifier = unreal.PassiveSoundMixModifier()
    modifier.set_editor_property("sound_mix", mix)
    modifier.set_editor_property("min_volume_threshold", 0.0)
    modifier.set_editor_property("max_volume_threshold", 10.0)
    voice.set_editor_property("passive_sound_mix_modifiers", [modifier])
    eal.save_loaded_asset(voice, False)
    log("class SC_SF_Announcer under SC_SF_Effects, passive mix SM_SF_AnnouncerDuck %s, fade 0.15 s in and 0.45 s out" % (list(DUCK),))

    voices = sorted(f[:-4] for f in os.listdir(AUDIO_SRC) if f.startswith("SW_SF_VO_") and f.endswith(".wav")) if os.path.isdir(AUDIO_SRC) else []
    for name in voices:
        import_wave(name, "/Game/Audio/Announcer", ANNOUNCER_CLASS, PRIORITIES["announcer"])
    log("announcer lines: %d" % len(voices))


def set_first(struct, names, value):
    for name in names:
        try:
            struct.set_editor_property(name, value)
            return name
        except Exception:
            continue
    log("WARNING none of %s could be set" % (names,))
    return None


def stage_mix():
    for name, (inner, falloff, db_at_max, lpf_far) in ATTENUATIONS.items():
        att = eal.load_asset(ATT + "/" + name)
        if not att:
            log("WARNING missing attenuation " + name)
            continue
        s = att.get_editor_property("attenuation")
        before = (s.get_editor_property("attenuation_shape_extents").x, s.get_editor_property("falloff_distance"))
        s.set_editor_property("attenuation_shape_extents", unreal.Vector(inner, 0.0, 0.0))
        s.set_editor_property("falloff_distance", falloff)
        used = set_first(s, ("d_b_attenuation_at_max", "db_attenuation_at_max"), db_at_max)
        s.set_editor_property("lpf_radius_min", inner)
        s.set_editor_property("lpf_radius_max", inner + falloff)
        s.set_editor_property("lpf_frequency_at_max", lpf_far)
        att.set_editor_property("attenuation", s)
        eal.save_loaded_asset(att, False)
        check = att.get_editor_property("attenuation")
        log("attenuation %s: inner %.0f, falloff %.0f (before %.0f and %.0f), %s = %.1f dB, low pass at the end %.0f Hz" % (
            name, check.get_editor_property("attenuation_shape_extents").x, check.get_editor_property("falloff_distance"), before[0], before[1],
            used, check.get_editor_property(used) if used else 0.0, check.get_editor_property("lpf_frequency_at_max")))


def stage_steps():
    """SCUE_Step_Dirt: the steps of Lyra, lower, under a crunch of gravel"""
    folder = STEPS + "/Waves"
    crunch = []
    for k in range(1, 7):
        wave = import_wave("SON_GravelCrunch_%02d" % k, folder, MIX + "/SC_SF_Footsteps", asset_name="SW_SON_GravelCrunch_%02d" % k)
        if wave:
            crunch.append(wave)
    steps = [eal.load_asset("%s/SW_Lyra_Plyr_Foot_%s_%02d" % (folder, side, k)) for side in ("L", "R") for k in range(1, 7)]
    steps = [w for w in steps if w]
    if not crunch or not steps:
        log("WARNING SCUE_Step_Dirt not built: %d crunch waves, %d step waves" % (len(crunch), len(steps)))
        return
    layers = []
    for waves, volume in ((steps, 0.6), (crunch, 0.75)):
        entry = unreal.StrikeForceCueLayer()
        entry.set_editor_property("waves", waves)
        entry.set_editor_property("volume", volume)
        layers.append(entry)
    cue = load_or_create(STEPS, "SCUE_Step_Dirt", unreal.SoundCue, unreal.SoundCueFactoryNew())
    ok = unreal.StrikeForceAudioEditorLibrary.build_sound_cue(cue, layers, 0.9, 1.0, 0.9, 1.03, False, 0.0, 0.0)
    reference = eal.load_asset(STEPS + "/SCUE_Step_Concrete")
    cue.set_editor_property("sound_class_object", eal.load_asset(MIX + "/SC_SF_Footsteps"))
    cue.set_editor_property("attenuation_settings", reference.get_editor_property("attenuation_settings"))
    cue.set_editor_property("concurrency_set", reference.get_editor_property("concurrency_set"))
    cue.set_editor_property("volume_multiplier", 1.0)
    eal.save_loaded_asset(cue, False)
    log("cue SCUE_Step_Dirt: %d steps at 0.6 and %d crunches at 0.75, ok=%s, attenuation %s" % (
        len(steps), len(crunch), ok, reference.get_editor_property("attenuation_settings").get_name()))


def stage_cues():
    """A sound cue keeps the farthest distance it is heard at, computed in the editor when the cue is loaded. The game reads
    the saved value: after a change of an attenuation, every cue that uses it is loaded and saved again (the shots of the
    bots stopped at 74 m, the old range, until their cues were saved again)"""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    wanted = set(ATTENUATIONS)
    done = []
    for data in registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "SoundCue"), True):
        path = str(data.package_name)
        if not path.startswith("/Game/"):
            continue
        cue = eal.load_asset(path)
        att = cue.get_editor_property("attenuation_settings") if cue else None
        if att and att.get_name() in wanted:
            eal.save_loaded_asset(cue, False)
            reach = att.get_editor_property("attenuation")
            done.append("%s (%s, %.0f cm)" % (cue.get_name(), att.get_name(), reach.get_editor_property("attenuation_shape_extents").x + reach.get_editor_property("falloff_distance")))
    log("cues saved again with their new range: %d" % len(done))
    for entry in sorted(done):
        log("  " + entry)


def main():
    try:
        for stage, fn in (("sounds", stage_sounds), ("announcer", stage_announcer), ("mix", stage_mix), ("steps", stage_steps), ("cues", stage_cues)):
            if stage in STAGES:
                fn()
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
