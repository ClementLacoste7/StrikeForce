"""
Lot 9: exports the Lyra sound waves used by Strike Force to WAV, outside the repository (Lyra content: Unreal Engine
only, never redistributed on its own, see Docs/Audio.md). Read-only for the Lyra project: nothing is saved there.
Run in the editor of the Lyra project (downloaded from Fab / the Epic launcher), command line:
    UnrealEditor-Cmd.exe <Lyra>/Lyra.uproject -run=pythonscript -script="<StrikeForce>/Tools/Audio/export_lyra_waves.py" -unattended -nullrhi
Output: SF_LYRA_EXPORT, by default D:/StrikeForce_Storage/AssetSources/Sources_Audio/StrikeForce_AudioSources/Lyra_Export. Then
Tools/Audio/prepare_sounds.py prepares them with the Sonniss files (Tools/Audio/sound_sources.py).
"""
import os

import unreal

OUT = os.environ.get("SF_LYRA_EXPORT", r"D:\StrikeForce_Storage\AssetSources\Sources_Audio\StrikeForce_AudioSources\Lyra_Export")
os.makedirs(OUT, exist_ok=True)


def rng(prefix, a, b, pad=2):
    return [prefix + str(i).zfill(pad) for i in range(a, b + 1)]
W = "/Game/Audio/Sounds/Weapons/"
SEL = []
SEL += [W + "Rifle2/" + n for n in rng("Weapons_Rifle2_Punch_", 1, 13) + rng("Weapons_Rifle2_Mech_", 1, 13) + rng("Weapons_Rifle2_Noise-Interior-Close_", 1, 8)
        + rng("Weapons_Rifle2_Noise-Interior-Distant_", 1, 12) + rng("Weapons_Rifle2_Sweetener_", 1, 4)]
SEL += [W + "Rifle/" + n for n in rng("Weapons_Rifle_Punch-Distant_", 1, 8) + rng("Weapons_Rifle_Punch-Far_", 1, 8)
        + ["Weapons_Rifle_ClipIn_01", "Weapons_Rifle_ClipOut_01", "Weapons_Rifle_Bolt_01", "Weapons_Rifle_DryFire_01"]]
SEL += [W + "Pistol/" + n for n in rng("Weapons_Pistol_Punch-Close_", 1, 4) + rng("Weapons_Pistol_Sweetener_", 1, 4) + rng("Weapons_Pistol_Mech_", 1, 3)
        + rng("Weapons_Pistol_Noise-Interior-Close_", 1, 7) + rng("Weapons_Pistol_Noise-Interior-Distant_", 1, 5) + rng("Weapons_Pistol_Punch-Distant_", 1, 4)
        + rng("Weapons_Pistol_Punch-Far_", 1, 5) + ["Weapons_Pistol_ClipIn_01", "Weapons_Pistol_ClipOut_01", "Weapons_Pistol_Slide_01", "Weapons_Pistol_DryFire_01"]]
SEL += ["/Game/Audio/SoundWaves/Weapons/" + n for n in rng("sfx_Weapon_AutoRifle_DryClick_", 1, 4) + rng("sfx_Weapon_Pistol_DryClick_nl_", 1, 5) + rng("SFX_BulletImpact_", 1, 8)]
SEL += ["/Game/Audio/Sounds/Foley_Misc/" + n for n in rng("Lyra_WeaponSwap_", 1, 3) + rng("Lyra_FoleyStep_", 1, 9)]
SEL += ["/Game/Audio/Sounds/Footsteps/" + n for n in rng("Lyra_Plyr_Foot_L_", 1, 6) + rng("Lyra_Plyr_Foot_R_", 1, 6) + rng("Lyra_Plyr_Land_Generic_", 1, 4)]
SEL += ["/Game/Audio/Sounds/Impacts/" + n for n in rng("Lyra_ImpactPlaster_", 1, 10) + rng("Lyra_ImpactPlasterDebris_", 1, 7) + rng("Lyra_Plyr_BulletImpact_", 1, 6)]
SEL += ["/Game/Audio/Sounds/UI/" + n for n in ["Lyra_UI_SubMenu_Highlight_01", "Lyra_UI_SubMenu_Highlight_02", "Lyra_UI_SubMenu_Back"]]
SEL += ["/Game/Audio/Sounds/SFX/" + n for n in ["Lyra_EndOfRound-Victory_01", "Lyra_EndOfRound-Defeat_01", "Lyra_EndOfRound_01"]]
SEL += ["/Game/Audio/Sounds/Ambience/" + n for n in rng("Lyra_RoomTone_", 1, 3)]
ok, failed = 0, []
for path in SEL:
    name = path.rsplit("/", 1)[1]
    wave = unreal.load_asset(path)
    if not isinstance(wave, unreal.SoundWave):
        failed.append(path + " (not found)")
        continue
    task = unreal.AssetExportTask()
    task.object = wave
    task.filename = os.path.join(OUT, name + ".wav")
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    task.exporter = unreal.SoundExporterWAV()
    if unreal.Exporter.run_asset_export_task(task) and os.path.isfile(task.filename):
        ok += 1
    else:
        failed.append(path)
unreal.log_warning("EXPORT selected %d, exported %d, failed %s" % (len(SEL), ok, failed))
