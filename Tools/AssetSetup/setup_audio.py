"""
Lot 9: audio of Strike Force. Rerunnable: existing assets are updated, never duplicated.

Run with the Unreal Python API, editor closed, after compiling the C++ module:
    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="Tools/AssetSetup/setup_audio.py"
Environment: SF_AUDIO_SOURCE = folder of the prepared WAV files (Tools/Audio/prepare_sounds.py). Without it, only the
architecture and the footstep notifies are made.

What it makes, in /Game/Audio:
- Mixes/        sound classes (Master > Effects > Weapons, Impacts, Footsteps, UI; Master > Ambience; Master > Music),
                the settings mix whose class volumes follow the audio settings (UStrikeForceAudioSubsystem);
- Attenuation/  distance, low pass and reverb send per family of sounds; concurrency groups that cap the voices;
- Weapons/, Footsteps/, Impacts/, Ambience/, UI/: the imported waves (SW_) and the sound cues (SCUE_) built from them,
  several takes per cue, picked at random without immediate repeat, with small volume and pitch variations;
then Footstep notifies on the locomotion animations, at the foot plants measured on the bones:
- the first person arms (A_FP_*_Walk/Jog_*_Add): the local player's steps follow the arms cycle;
- the Manny unarmed walk and jog (BS_Idle_Walk_Run of the third person body): the steps of the bots.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = "/Game/Audio"
MIX = ROOT + "/Mixes"
ATT = ROOT + "/Attenuation"
SOURCE = os.environ.get("SF_AUDIO_SOURCE", "")
# SF_AUDIO_ONLY = cue names separated by commas: builds only those cues (and their waves), touches nothing else
ONLY = [n for n in os.environ.get("SF_AUDIO_ONLY", "").split(",") if n]

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
AL = unreal.AnimationLibrary


def log(text):
    unreal.log_warning("[setup_audio] " + text)


def load_or_create(folder, name, cls, factory):
    path = "%s/%s" % (folder, name)
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    created = tools.create_asset(name, folder, cls, factory)
    if not created:
        raise RuntimeError("could not create " + path)
    return created


# =====================================================================================================================
# Sound classes and the settings mix
# =====================================================================================================================

CLASS_TREE = [
    ("SC_SF_Master", None),
    ("SC_SF_Effects", "SC_SF_Master"),
    ("SC_SF_Weapons", "SC_SF_Effects"),
    ("SC_SF_Impacts", "SC_SF_Effects"),
    ("SC_SF_Footsteps", "SC_SF_Effects"),
    ("SC_SF_UI", "SC_SF_Effects"),
    ("SC_SF_Ambience", "SC_SF_Master"),
    ("SC_SF_Music", "SC_SF_Master"),
]

classes = {}


def build_classes():
    for name, parent in CLASS_TREE:
        classes[name] = load_or_create(MIX, name, unreal.SoundClass, unreal.SoundClassFactory())
    for name, parent in CLASS_TREE:
        children = [classes[child] for child, p in CLASS_TREE if p == name]
        classes[name].set_editor_property("child_classes", children)
        classes[name].set_editor_property("parent_class", classes[parent] if parent else None)
    # interface sounds keep playing while the game is paused
    props = classes["SC_SF_UI"].get_editor_property("properties")
    props.set_editor_property("is_ui_sound", True)
    classes["SC_SF_UI"].set_editor_property("properties", props)
    for c in classes.values():
        assets.save_loaded_asset(c)

    mix = load_or_create(MIX, "SM_SF_Settings", unreal.SoundMix, unreal.SoundMixFactory())
    adjusters = []
    for name in ("SC_SF_Master", "SC_SF_Effects", "SC_SF_Ambience", "SC_SF_Music"):
        adj = unreal.SoundClassAdjuster()
        adj.set_editor_property("sound_class_object", classes[name])
        adj.set_editor_property("volume_adjuster", 1.0)
        adj.set_editor_property("pitch_adjuster", 1.0)
        adj.set_editor_property("apply_to_children", True)
        adjusters.append(adj)
    mix.set_editor_property("sound_class_effects", adjusters)
    assets.save_loaded_asset(mix)
    log("sound classes %s and SM_SF_Settings" % [n for n, _ in CLASS_TREE])


def build_limiter():
    """Safety limiter of the main output (added at start by UStrikeForceAudioSubsystem): only the loudest peaks"""
    factory = unreal.SoundSubmixEffectFactory()
    factory.set_editor_property("sound_effect_submix_preset_class", unreal.SubmixEffectDynamicsProcessorPreset)
    preset = load_or_create(MIX, "SFX_SF_MasterLimiter", unreal.SubmixEffectDynamicsProcessorPreset, factory)
    settings = unreal.SubmixEffectDynamicsProcessorSettings()
    settings.set_editor_property("dynamics_processor_type", unreal.SubmixEffectDynamicsProcessorType.LIMITER)
    settings.set_editor_property("threshold_db", -1.5)
    settings.set_editor_property("look_ahead_msec", 3.0)
    settings.set_editor_property("attack_time_msec", 1.0)
    settings.set_editor_property("release_time_msec", 120.0)
    settings.set_editor_property("knee_bandwidth_db", 4.0)
    preset.set_settings(settings)
    assets.save_loaded_asset(preset)
    log("SFX_SF_MasterLimiter: limiter at -1.5 dBFS, 3 ms look ahead")


# =====================================================================================================================
# Attenuation and concurrency
# =====================================================================================================================

# name: inner radius, falloff distance (cm), low pass from (Hz at the inner radius) to (Hz at the falloff), reverb send
ATTENUATIONS = {
    # shots of the others: heard across the map (86 m), duller and wetter with the distance
    "ATT_SF_Gunshot": (400.0, 7000.0, 18000.0, 2500.0, True),
    "ATT_SF_Impact": (150.0, 3500.0, 16000.0, 3000.0, True),
    # inner radius 2 m: the player's own feet (1.6 m under the ears) are heard without attenuation
    "ATT_SF_Footsteps": (200.0, 2400.0, 16000.0, 3500.0, False),
    "ATT_SF_Foley": (100.0, 1500.0, 18000.0, 5000.0, False),
    "ATT_SF_AmbienceEmitter": (250.0, 2800.0, 18000.0, 6000.0, False),
}

# name: max voices, resolution rule, volume of the older voices as new ones start (ducking inside the group)
CONCURRENCY = {
    "CON_SF_GunshotOthers": (6, unreal.MaxConcurrentResolutionRule.STOP_FARTHEST_THEN_OLDEST, 0.85),
    "CON_SF_GunshotOwn": (4, unreal.MaxConcurrentResolutionRule.STOP_OLDEST, 1.0),
    "CON_SF_Impacts": (10, unreal.MaxConcurrentResolutionRule.STOP_FARTHEST_THEN_OLDEST, 1.0),
    "CON_SF_Footsteps": (8, unreal.MaxConcurrentResolutionRule.STOP_FARTHEST_THEN_OLDEST, 1.0),
    "CON_SF_Shells": (6, unreal.MaxConcurrentResolutionRule.STOP_OLDEST, 1.0),
    "CON_SF_Foley": (8, unreal.MaxConcurrentResolutionRule.STOP_OLDEST, 1.0),
}

attenuations = {}
concurrency = {}


def setp(struct, name, value):
    try:
        struct.set_editor_property(name, value)
    except Exception as error:
        log("WARNING %s: %s" % (name, error))


def build_attenuation():
    for name, (inner, falloff, lpf_near, lpf_far, reverb) in ATTENUATIONS.items():
        att = load_or_create(ATT, name, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
        s = att.get_editor_property("attenuation")
        setp(s, "attenuate", True)
        setp(s, "spatialize", True)
        setp(s, "attenuation_shape", unreal.AttenuationShape.SPHERE)
        setp(s, "attenuation_shape_extents", unreal.Vector(inner, 0.0, 0.0))
        setp(s, "falloff_distance", falloff)
        setp(s, "distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)
        setp(s, "attenuate_with_lpf", True)
        setp(s, "lpf_radius_min", inner)
        setp(s, "lpf_radius_max", inner + falloff)
        setp(s, "lpf_frequency_at_min", lpf_near)
        setp(s, "lpf_frequency_at_max", lpf_far)
        setp(s, "enable_reverb_send", reverb)
        att.set_editor_property("attenuation", s)
        assets.save_loaded_asset(att)
        attenuations[name] = att
    for name, (count, rule, volume_scale) in CONCURRENCY.items():
        con = load_or_create(ATT, name, unreal.SoundConcurrency, unreal.SoundConcurrencyFactory())
        s = con.get_editor_property("concurrency")
        setp(s, "max_count", count)
        setp(s, "resolution_rule", rule)
        setp(s, "volume_scale", volume_scale)
        setp(s, "limit_to_owner", False)
        con.set_editor_property("concurrency", s)
        assets.save_loaded_asset(con)
        concurrency[name] = con
    log("attenuations %s, concurrency groups %s" % (list(ATTENUATIONS), list(CONCURRENCY)))


# =====================================================================================================================
# Footstep notifies, at the foot plants of the animations
# =====================================================================================================================

FOOTSTEP_TRACK = "Footsteps"
MANNY = "/Game/Characters/Mannequins/Anims"
FP = "/Game/Variant_Shooter/Anims/FirstPerson"
DIRECTIONS = ["Fwd", "Fwd_Left", "Fwd_Right", "Left", "Right", "Bwd", "Bwd_Left", "Bwd_Right"]


def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def quat_rot(q, v):
    x, y, z, w = q
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return (v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx))


def bone_heights(anim, bone):
    """Height of a bone in the space of the mesh, per frame (last frame = first frame of the loop)"""
    chain = [str(b) for b in reversed(AL.find_bone_path_to_root(anim, bone))]
    heights = []
    for frame in range(AL.get_num_frames(anim) + 1):
        poses = AL.get_bone_poses_for_frame(anim, chain, frame, False)
        q, t = (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0)
        for pose in poses:
            lq = (pose.rotation.x, pose.rotation.y, pose.rotation.z, pose.rotation.w)
            lt = (pose.translation.x, pose.translation.y, pose.translation.z)
            r = quat_rot(q, lt)
            t = (t[0] + r[0], t[1] + r[1], t[2] + r[2])
            q = quat_mul(q, lq)
        heights.append(t[2])
    return heights


def contacts(anim, side, on=3.0, off=7.0):
    """Times a foot touches the ground: heel (foot bone) or toes (ball bone) back within 3 cm of their lowest, after
    being lifted by 7 cm or more (hysteresis: one contact per step)"""
    foot, ball = bone_heights(anim, "foot_" + side), bone_heights(anim, "ball_" + side)
    lowest_foot, lowest_ball = min(foot), min(ball)
    height = [min(f - lowest_foot, b - lowest_ball) for f, b in zip(foot, ball)]
    frames = len(height) - 1
    length = anim.get_play_length()
    grounded = True
    times = []
    for lap in range(2):
        for f in range(frames):
            if grounded and height[f] > off:
                grounded = False
            elif not grounded and height[f] < on:
                grounded = True
                if lap == 1:
                    times.append(f * length / frames)
    return times


def alternate(steps, other, length):
    """Between two contacts of the other foot, a foot touches the ground once: keep the contact nearest the middle"""
    if len(other) < 2 or len(steps) <= 1:
        return steps
    kept = []
    for i, start in enumerate(other):
        end = other[i + 1] if i + 1 < len(other) else other[0] + length
        inside = [t for t in steps if start < t <= end or start < t + length <= end]
        if inside:
            middle = (start + end) * 0.5
            kept.append(min(inside, key=lambda t: min(abs(t - middle), abs(t + length - middle))))
    return sorted(set(kept))


def plant_times(anim):
    """Contacts of both feet, cleaned against each other: the foot with fewer contacts is the reference"""
    left, right = contacts(anim, "l"), contacts(anim, "r")
    length = anim.get_play_length()
    if len(left) <= len(right):
        right = alternate(right, left, length)
    else:
        left = alternate(left, right, length)
    return left, right


def set_footstep_notifies(anim, source):
    """Footstep notifies on anim, at the foot plants measured on source (same timing)"""
    try:
        AL.remove_animation_notify_events_by_track(anim, FOOTSTEP_TRACK)
        AL.remove_animation_notify_track(anim, FOOTSTEP_TRACK)
    except Exception:
        pass
    AL.add_animation_notify_track(anim, FOOTSTEP_TRACK)
    count = 0
    left, right = plant_times(source)
    for times, side in ((left, unreal.StrikeForceFoot.LEFT), (right, unreal.StrikeForceFoot.RIGHT)):
        for time in times:
            notify = AL.add_animation_notify_event(anim, FOOTSTEP_TRACK, time, unreal.AnimNotify_StrikeForceFootstep)
            notify.set_editor_property("foot", side)
            count += 1
    assets.save_loaded_asset(anim)
    return "L %s R %s" % (["%.2f" % t for t in left], ["%.2f" % t for t in right])


def build_footstep_notifies():
    done = []
    # bots: legs of the third person body
    for gait in ("Walk", "Jog"):
        for direction in DIRECTIONS:
            path = "%s/Unarmed/%s/MF_Unarmed_%s_%s" % (MANNY, gait, gait, direction)
            anim = unreal.load_asset(path)
            if anim:
                done.append("%s %s" % (anim.get_name(), set_footstep_notifies(anim, anim)))
    # local player: the first person arms cycle, timed on the Manny clip it was made from
    for weapon in ("Rifle", "Pistol"):
        for gait in ("Walk", "Jog"):
            for direction in DIRECTIONS:
                fp_path = "%s/%s/A_FP_%s_%s_%s_Add" % (FP, weapon, weapon, gait, direction)
                src_path = "%s/%s/%s/MF_%s_%s_%s" % (MANNY, weapon, gait, weapon, gait, direction)
                anim, source = unreal.load_asset(fp_path), unreal.load_asset(src_path)
                if anim and source:
                    done.append("%s %s" % (anim.get_name(), set_footstep_notifies(anim, source)))
    log("footstep notifies (seconds): " + " | ".join(done))


# =====================================================================================================================
# Sounds (needs SF_AUDIO_SOURCE)
# =====================================================================================================================

from setup_audio_sounds import SOUNDS, RELOAD_SOUNDS, WEAPON_SOUNDS  # noqa: E402  the cues, next to this script

wave_cache = {}


def import_wave(folder, relative):
    """Imports a prepared wave once, into <folder>/Waves, named SW_<file name>"""
    if relative in wave_cache:
        return wave_cache[relative]
    path = os.path.join(SOURCE, relative)
    if not os.path.isfile(path):
        log("WARNING missing source %s" % path)
        return None
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", folder + "/Waves")
    task.set_editor_property("destination_name", "SW_" + os.path.splitext(os.path.basename(relative))[0])
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    tools.import_asset_tasks([task])
    wave = None
    for p in task.get_editor_property("imported_object_paths"):
        loaded = unreal.load_asset(p)
        if isinstance(loaded, unreal.SoundWave):
            wave = loaded
    wave_cache[relative] = wave
    return wave


def build_sounds():
    if not SOURCE or not os.path.isdir(SOURCE):
        log("no SF_AUDIO_SOURCE: sounds not imported")
        return
    for spec in SOUNDS:
        if ONLY and spec["name"] not in ONLY:
            continue
        folder = ROOT + "/" + spec["folder"]
        layers = []
        for layer in spec["layers"]:
            waves = [w for w in (import_wave(folder, f) for f in layer["files"]) if w]
            for wave in waves:
                wave.set_editor_property("sound_class_object", classes[spec["class"]])
                wave.set_editor_property("looping", bool(spec.get("loop")))
                assets.save_loaded_asset(wave)
            entry = unreal.StrikeForceCueLayer()
            entry.set_editor_property("waves", waves)
            entry.set_editor_property("volume", layer.get("volume", 1.0))
            fade_in, fade_out = layer.get("fade_in", (0.0, 0.0)), layer.get("fade_out", (0.0, 0.0))
            entry.set_editor_property("fade_in_start", fade_in[0])
            entry.set_editor_property("fade_in_end", fade_in[1])
            entry.set_editor_property("fade_out_start", fade_out[0])
            entry.set_editor_property("fade_out_end", fade_out[1])
            layers.append(entry)
        cue = load_or_create(folder, spec["name"], unreal.SoundCue, unreal.SoundCueFactoryNew())
        volume, pitch, delay = spec.get("volume", (1.0, 1.0)), spec.get("pitch", (1.0, 1.0)), spec.get("delay", (0.0, 0.0))
        ok = unreal.StrikeForceAudioEditorLibrary.build_sound_cue(cue, layers, volume[0], volume[1], pitch[0], pitch[1], bool(spec.get("loop")), delay[0], delay[1])
        cue.set_editor_property("sound_class_object", classes[spec["class"]])
        cue.set_editor_property("attenuation_settings", attenuations.get(spec.get("attenuation")))
        con = spec.get("concurrency")
        cue.set_editor_property("concurrency_set", [concurrency[con]] if con else [])
        cue.set_editor_property("volume_multiplier", spec.get("gain", 1.0))
        assets.save_loaded_asset(cue)
        log("cue %s/%s: %d layers, %d waves, ok=%s" % (spec["folder"], spec["name"], len(layers), sum(len(l.get_editor_property("waves")) for l in layers), ok))


def cue(name):
    for spec in SOUNDS:
        if spec["name"] == name:
            return unreal.load_asset("%s/%s/%s" % (ROOT, spec["folder"], name))
    raise KeyError(name)


def configure_gameplay():
    """The weapons, their reloads and the bullet impacts use the new cues"""
    weapons = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/"
    for bp_name, sounds in WEAPON_SOUNDS.items():
        cdo = unreal.get_default_object(unreal.load_object(None, "%s%s.%s_C" % (weapons, bp_name, bp_name)))
        cdo.set_editor_property("fire_sound", cue(sounds["fire"]))
        cdo.set_editor_property("fire_sound_first_person", cue(sounds["fire_fp"]))
        # the cues carry their own attenuation and variations
        cdo.set_editor_property("fire_sound_attenuation", None)
        cdo.set_editor_property("fire_sound_volume", 1.0)
        cdo.set_editor_property("fire_sound_pitch_range", unreal.Vector2D(1.0, 1.0))
        cdo.set_editor_property("foley_sound_attenuation", None)
        cdo.set_editor_property("empty_sound", cue(sounds["dry"]))
        cdo.set_editor_property("equip_sound", cue("SCUE_Weapon_Equip"))
        reload_sounds = []
        for ratio, name, volume in RELOAD_SOUNDS[bp_name]:
            entry = unreal.ShooterTimedSound()
            entry.set_editor_property("time_ratio", ratio)
            entry.set_editor_property("sound", cue(name))
            entry.set_editor_property("volume", volume)
            reload_sounds.append(entry)
        cdo.set_editor_property("reload_sounds", reload_sounds)
        assets.save_asset(weapons + bp_name)
        log("%s: fire %s / %s, dry %s, %d reload sounds" % (bp_name, sounds["fire"], sounds["fire_fp"], sounds["dry"], len(reload_sounds)))

    bullet = "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/BP_ShooterProjectile_Bullet"
    cdo = unreal.get_default_object(unreal.load_object(None, bullet + ".BP_ShooterProjectile_Bullet_C"))
    surface_sounds = {unreal.PhysicalSurface.SURFACE_TYPE1: "SCUE_Impact_Concrete", unreal.PhysicalSurface.SURFACE_TYPE2: "SCUE_Impact_Metal",
                      unreal.PhysicalSurface.SURFACE_TYPE3: "SCUE_Impact_Wood"}
    impacts = cdo.get_editor_property("surface_impacts")
    for surface, name in surface_sounds.items():
        if surface in impacts:
            effect = impacts[surface]
            effect.set_editor_property("sound", cue(name))
            impacts[surface] = effect
    cdo.set_editor_property("surface_impacts", impacts)
    default = cdo.get_editor_property("default_impact")
    default.set_editor_property("sound", cue("SCUE_Impact_Concrete"))
    cdo.set_editor_property("default_impact", default)
    body = cdo.get_editor_property("character_impact")
    body.set_editor_property("sound", cue("SCUE_Impact_Body"))
    cdo.set_editor_property("character_impact", body)
    cdo.set_editor_property("impact_sound_attenuation", attenuations["ATT_SF_Impact"])
    assets.save_asset(bullet)
    log("BP_ShooterProjectile_Bullet: impacts concrete, metal, wood, body")


try:
    build_classes()
    build_limiter()
    build_attenuation()
    if not ONLY:
        build_footstep_notifies()
    build_sounds()
    if SOURCE and not ONLY:
        configure_gameplay()
    log("DONE")
except Exception as error:
    import traceback
    log("FAILED " + traceback.format_exc())
