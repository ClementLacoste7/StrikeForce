"""
Lot 9: the sound cues of Strike Force, built by setup_audio.py from the prepared waves (Tools/Audio/prepare_sounds.py).
Files are relative to SF_AUDIO_SOURCE (the prepared folder). Sources and licenses: Docs/Audio.md.

Each cue: name, folder (under /Game/Audio), sound class, attenuation, concurrency group, layers (one random wave per
layer and per play, no immediate repeat), volume and pitch ranges, gain, loop (ambience beds), delay (spaced events).
Distances (cm) on a layer make a distance crossfade: the close shot fades out as the distant one fades in.
Gains set from the recorded game output (Lot 9 tests): the player's own shots -6 dB (their layers summed over full
scale), impacts -4.4 dB. The steps are normalized at preparation (the Lyra ones are mixed very low and were masked
by the ambience), then set about 10 dB under the own shots.
"""


def files(folder, prefix, a, b, suffix=""):
    return ["%s/%s%02d%s.wav" % (folder, prefix, i, suffix) for i in range(a, b + 1)]


def one(folder, name):
    return ["%s/%s.wav" % (folder, name)]


R, P, SH = "Weapons/Rifle", "Weapons/Pistol", "Weapons/Shared"
WEAPON = dict(folder="Weapons", **{"class": "SC_SF_Weapons"})
FOLEY = dict(WEAPON, attenuation="ATT_SF_Foley", concurrency="CON_SF_Foley", pitch=(0.97, 1.03))
OWN_SHOT = dict(WEAPON, concurrency="CON_SF_GunshotOwn", volume=(0.92, 1.0), pitch=(0.97, 1.03), gain=0.5)
OTHER_SHOT = dict(WEAPON, attenuation="ATT_SF_Gunshot", concurrency="CON_SF_GunshotOthers", volume=(0.92, 1.0), pitch=(0.96, 1.04))

SOUNDS = [
    # ---- assault rifle (Lyra Rifle2 set, interior perspective: heavy punch, mechanism, warehouse body, low sweetener)
    dict(OWN_SHOT, name="SCUE_Rifle_Fire_FP", layers=[
        dict(files=files(R, "Weapons_Rifle2_Punch_", 1, 13)),
        dict(files=files(R, "Weapons_Rifle2_Mech_", 1, 13)),
        dict(files=files(R, "Weapons_Rifle2_Noise-Interior-Close_", 1, 8)),
        dict(files=files(R, "Weapons_Rifle2_Sweetener_", 1, 4))]),
    dict(OTHER_SHOT, name="SCUE_Rifle_Fire_3P", layers=[
        dict(files=files(R, "Weapons_Rifle2_Punch_", 1, 13, "_M"), fade_out=(1500, 3000)),
        dict(files=files(R, "Weapons_Rifle2_Noise-Interior-Close_", 1, 8, "_M"), fade_out=(1500, 3000)),
        dict(files=files(R, "Weapons_Rifle2_Noise-Interior-Distant_", 1, 12, "_M"), fade_in=(1000, 2500)),
        dict(files=files(R, "Weapons_Rifle_Punch-Distant_", 1, 8, "_M"), fade_in=(1000, 2500), fade_out=(4500, 6500)),
        dict(files=files(R, "Weapons_Rifle_Punch-Far_", 1, 8, "_M"), fade_in=(4000, 6000))]),
    dict(FOLEY, name="SCUE_Rifle_MagOut", layers=[dict(files=one(R, "Weapons_Rifle_ClipOut_01"))]),
    dict(FOLEY, name="SCUE_Rifle_MagIn", layers=[dict(files=one(R, "Weapons_Rifle_ClipIn_01"))]),
    dict(FOLEY, name="SCUE_Rifle_Bolt", layers=[dict(files=one(R, "Weapons_Rifle_Bolt_01"))]),
    dict(FOLEY, name="SCUE_Rifle_DryFire", layers=[dict(files=one(R, "Weapons_Rifle_DryFire_01") + files(R, "sfx_Weapon_AutoRifle_DryClick_", 1, 4))]),

    # ---- pistol (Lyra Pistol set: sharper, shorter, sweetener for the snap)
    dict(OWN_SHOT, name="SCUE_Pistol_Fire_FP", layers=[
        dict(files=files(P, "Weapons_Pistol_Punch-Close_", 1, 4)),
        dict(files=files(P, "Weapons_Pistol_Sweetener_", 1, 4)),
        dict(files=files(P, "Weapons_Pistol_Mech_", 1, 3)),
        dict(files=files(P, "Weapons_Pistol_Noise-Interior-Close_", 1, 7))]),
    dict(OTHER_SHOT, name="SCUE_Pistol_Fire_3P", layers=[
        dict(files=files(P, "Weapons_Pistol_Punch-Close_", 1, 4, "_M"), fade_out=(1200, 2500)),
        dict(files=files(P, "Weapons_Pistol_Noise-Interior-Close_", 1, 7, "_M"), fade_out=(1200, 2500)),
        dict(files=files(P, "Weapons_Pistol_Noise-Interior-Distant_", 1, 5, "_M"), fade_in=(800, 2000)),
        dict(files=files(P, "Weapons_Pistol_Punch-Distant_", 1, 4, "_M"), fade_in=(800, 2000), fade_out=(4000, 6000)),
        dict(files=files(P, "Weapons_Pistol_Punch-Far_", 1, 5, "_M"), fade_in=(3500, 5500))]),
    dict(FOLEY, name="SCUE_Pistol_MagOut", layers=[dict(files=one(P, "Weapons_Pistol_ClipOut_01"))]),
    dict(FOLEY, name="SCUE_Pistol_MagDrop", volume=(0.45, 0.55), pitch=(1.05, 1.2), layers=[dict(files=one(P, "SON_MagDrop_Concrete"))]),
    dict(FOLEY, name="SCUE_Pistol_MagIn", layers=[dict(files=one(P, "Weapons_Pistol_ClipIn_01"))]),
    dict(FOLEY, name="SCUE_Pistol_Slap", volume=(0.8, 0.9), layers=[dict(files=one(P, "SON_MagSlap_Thunk"))]),
    dict(FOLEY, name="SCUE_Pistol_DryFire", layers=[dict(files=one(P, "Weapons_Pistol_DryFire_01") + files(P, "sfx_Weapon_Pistol_DryClick_nl_", 1, 5))]),

    # ---- shared handling and casings
    dict(FOLEY, name="SCUE_Weapon_Equip", layers=[dict(files=files(SH, "Lyra_WeaponSwap_", 1, 3))]),
    dict(FOLEY, name="SCUE_Shell_Floor", concurrency="CON_SF_Shells", volume=(0.5, 0.7), pitch=(1.0, 1.2), layers=[dict(files=files(SH, "SON_ShellTap_", 1, 3))]),
    dict(FOLEY, name="SCUE_Shell_Metal", concurrency="CON_SF_Shells", volume=(0.6, 0.8), pitch=(1.25, 1.45), layers=[dict(files=files(SH, "SON_ShellTap_", 1, 3))]),

    # ---- footsteps (Lyra steps; metal and wood: the same steps with a surface layer). No equipment rattle (Lot 9.2)
    dict(folder="Footsteps", name="SCUE_Step_Concrete", gain=1.0, attenuation="ATT_SF_Footsteps", concurrency="CON_SF_Footsteps", pitch=(0.95, 1.05),
         volume=(0.9, 1.0), layers=[dict(files=files("Footsteps", "Lyra_Plyr_Foot_L_", 1, 6) + files("Footsteps", "Lyra_Plyr_Foot_R_", 1, 6))], **{"class": "SC_SF_Footsteps"}),
    dict(folder="Footsteps", name="SCUE_Step_Metal", gain=1.0, attenuation="ATT_SF_Footsteps", concurrency="CON_SF_Footsteps", pitch=(0.92, 1.05),
         volume=(0.9, 1.0), layers=[dict(files=files("Footsteps", "Lyra_Plyr_Foot_L_", 1, 6) + files("Footsteps", "Lyra_Plyr_Foot_R_", 1, 6)),
                                    dict(files=one("Footsteps", "SON_MetalTap") + one("Impacts", "SON_MetalPipe"), volume=0.12)], **{"class": "SC_SF_Footsteps"}),
    dict(folder="Footsteps", name="SCUE_Step_Wood", gain=1.0, attenuation="ATT_SF_Footsteps", concurrency="CON_SF_Footsteps", pitch=(0.88, 0.98),
         volume=(0.9, 1.0), layers=[dict(files=files("Footsteps", "Lyra_Plyr_Foot_L_", 1, 6) + files("Footsteps", "Lyra_Plyr_Foot_R_", 1, 6)),
                                    dict(files=files("Footsteps", "SON_WoodKnock_", 1, 6), volume=0.15)], **{"class": "SC_SF_Footsteps"}),
    dict(folder="Footsteps", name="SCUE_Jump", attenuation="ATT_SF_Footsteps", concurrency="CON_SF_Footsteps", pitch=(0.95, 1.05), volume=(0.5, 0.6),
         layers=[dict(files=one("Footsteps", "SON_Cloth_Move24") + one("Footsteps", "SON_Cloth_Move29") + one("Footsteps", "SON_Cloth_Pat04"))], **{"class": "SC_SF_Footsteps"}),
    dict(folder="Footsteps", name="SCUE_Land", gain=0.7, attenuation="ATT_SF_Footsteps", concurrency="CON_SF_Footsteps", pitch=(0.95, 1.05),
         layers=[dict(files=files("Footsteps", "Lyra_Plyr_Land_Generic_", 1, 4))], **{"class": "SC_SF_Footsteps"}),

    # ---- slide, Lot 10: once at the start of the slide, about its length (provisional composite, see sound_sources.py)
    dict(folder="Footsteps", name="SCUE_Slide_Concrete", gain=0.7, attenuation="ATT_SF_Footsteps", concurrency="CON_SF_Footsteps", pitch=(0.96, 1.04),
         layers=[dict(files=one("Footsteps", "SON_Slide_Cloth"), volume=0.7), dict(files=one("Footsteps", "SON_Slide_Contact"), volume=0.4),
                 dict(files=one("Footsteps", "SON_Slide_Grit"), volume=0.45)], **{"class": "SC_SF_Footsteps"}),
    dict(folder="Footsteps", name="SCUE_Slide_Metal", gain=0.7, attenuation="ATT_SF_Footsteps", concurrency="CON_SF_Footsteps", pitch=(0.96, 1.04),
         layers=[dict(files=one("Footsteps", "SON_Slide_Cloth"), volume=0.7), dict(files=one("Footsteps", "SON_Slide_Contact"), volume=0.25),
                 dict(files=one("Footsteps", "SON_Slide_Grit"), volume=0.35), dict(files=one("Footsteps", "SON_Slide_MetalRumble"), volume=0.45),
                 dict(files=one("Footsteps", "SON_MetalTap"), volume=0.12)], **{"class": "SC_SF_Footsteps"}),

    # ---- bullet impacts
    dict(folder="Impacts", name="SCUE_Impact_Concrete", attenuation="ATT_SF_Impact", concurrency="CON_SF_Impacts", gain=0.6, pitch=(0.94, 1.06),
         layers=[dict(files=files("Impacts", "Lyra_ImpactPlaster_", 1, 10)), dict(files=files("Impacts", "Lyra_ImpactPlasterDebris_", 1, 7), volume=0.5),
                 dict(files=files("Impacts", "SFX_BulletImpact_", 1, 8), volume=0.6)], **{"class": "SC_SF_Impacts"}),
    dict(folder="Impacts", name="SCUE_Impact_Metal", attenuation="ATT_SF_Impact", concurrency="CON_SF_Impacts", gain=0.6, pitch=(0.9, 1.15),
         layers=[dict(files=files("Impacts", "SFX_BulletImpact_", 1, 8), volume=0.8), dict(files=one("Impacts", "SON_MetalPing") + one("Impacts", "SON_MetalPipe"), volume=0.7)],
         **{"class": "SC_SF_Impacts"}),
    dict(folder="Impacts", name="SCUE_Impact_Wood", attenuation="ATT_SF_Impact", concurrency="CON_SF_Impacts", gain=0.6, pitch=(0.94, 1.06),
         layers=[dict(files=files("Impacts", "SON_WoodHit_", 1, 6)), dict(files=files("Impacts", "Lyra_ImpactPlasterDebris_", 1, 7), volume=0.25)], **{"class": "SC_SF_Impacts"}),
    dict(folder="Impacts", name="SCUE_Impact_Body", attenuation="ATT_SF_Impact", concurrency="CON_SF_Impacts", gain=0.6, pitch=(0.95, 1.05),
         layers=[dict(files=files("Impacts", "Lyra_Plyr_BulletImpact_", 1, 6))], **{"class": "SC_SF_Impacts"}),

    # ---- interface (not spatialized, played while paused: SC_SF_UI)
    dict(folder="UI", name="SCUE_UI_Navigate", volume=(0.45, 0.5), layers=[dict(files=files("UI", "Lyra_UI_SubMenu_Highlight_", 1, 2))], **{"class": "SC_SF_UI"}),
    dict(folder="UI", name="SCUE_UI_Select", layers=[dict(files=one("UI", "SON_UI_Click"))], **{"class": "SC_SF_UI"}),
    dict(folder="UI", name="SCUE_UI_Confirm", layers=[dict(files=one("UI", "SON_UI_Switch"))], **{"class": "SC_SF_UI"}),
    dict(folder="UI", name="SCUE_UI_Cancel", layers=[dict(files=one("UI", "SON_UI_Deny"))], **{"class": "SC_SF_UI"}),
    dict(folder="UI", name="SCUE_UI_Apply", layers=[dict(files=one("UI", "SON_UI_Dial"))], **{"class": "SC_SF_UI"}),
    dict(folder="UI", name="SCUE_UI_Victory", volume=(0.7, 0.7), layers=[dict(files=one("UI", "Lyra_EndOfRound-Victory_01"))], **{"class": "SC_SF_UI"}),
    dict(folder="UI", name="SCUE_UI_Defeat", volume=(0.7, 0.7), layers=[dict(files=one("UI", "Lyra_EndOfRound-Defeat_01"))], **{"class": "SC_SF_UI"}),
    dict(folder="UI", name="SCUE_UI_Draw", volume=(0.7, 0.7), layers=[dict(files=one("UI", "Lyra_EndOfRound_01"))], **{"class": "SC_SF_UI"}),

    # ---- ambience: beds (looping waves, attenuation set per placed sound) and spaced events (one take every few seconds)
    dict(folder="Ambience", name="SCUE_Amb_Warehouse", loop=True, layers=[dict(files=one("Ambience", "SON_Amb_FactoryRoomtone"))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Amb_OutdoorA", loop=True, layers=[dict(files=one("Ambience", "SON_Amb_HollowWind"))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Amb_OutdoorC", loop=True, layers=[dict(files=one("Ambience", "SON_Amb_WindMetalRattle"))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Amb_Office", loop=True, layers=[dict(files=one("Ambience", "Lyra_RoomTone_02"))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Amb_ElectricHum", loop=True, attenuation="ATT_SF_AmbienceEmitter", layers=[dict(files=one("Ambience", "SON_Amb_ElectricHum"))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Amb_Generator", loop=True, attenuation="ATT_SF_AmbienceEmitter", layers=[dict(files=one("Ambience", "SON_Amb_DieselIdle"))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Evt_MetalBangs", attenuation="ATT_SF_AmbienceEmitter", delay=(14.0, 35.0), volume=(0.45, 0.8), pitch=(0.9, 1.05),
         layers=[dict(files=files("Ambience", "SON_Evt_MetalBang_", 1, 8) + one("Ambience", "SON_Evt_MetalThud"))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Evt_Crane", attenuation="ATT_SF_AmbienceEmitter", delay=(50.0, 110.0), volume=(0.6, 0.8),
         layers=[dict(files=files("Ambience", "SON_Evt_Crane_", 1, 3))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Evt_MetalDrag", attenuation="ATT_SF_AmbienceEmitter", delay=(30.0, 70.0), volume=(0.4, 0.6), pitch=(0.92, 1.05),
         layers=[dict(files=files("Ambience", "SON_Evt_MetalDrag_", 1, 4))], **{"class": "SC_SF_Ambience"}),
    dict(folder="Ambience", name="SCUE_Evt_MetalDoor", attenuation="ATT_SF_AmbienceEmitter", delay=(40.0, 90.0), volume=(0.5, 0.7), pitch=(0.95, 1.05),
         layers=[dict(files=one("Ambience", "SON_Evt_MetalDoor"))], **{"class": "SC_SF_Ambience"}),
]

# reload sounds of the weapons: (fraction of the reload time, cue, volume). Rifle: timed on MM_Rifle_Reload (Lot 5).
# Pistol: on the Lot 8.2 first person reload (2 s): magazine out 0.21 s, empty magazine on the floor 0.80 s,
# new magazine in 1.14 s, palm slap 1.19 s
RELOAD_SOUNDS = {
    "BP_ShooterWeapon_Rifle": [(0.17, "SCUE_Rifle_MagOut", 1.0), (0.60, "SCUE_Rifle_MagIn", 1.0), (0.72, "SCUE_Rifle_Bolt", 1.0)],
    "BP_ShooterWeapon_Pistol": [(0.105, "SCUE_Pistol_MagOut", 1.0), (0.40, "SCUE_Pistol_MagDrop", 1.0), (0.57, "SCUE_Pistol_MagIn", 1.0), (0.595, "SCUE_Pistol_Slap", 1.0)],
}

WEAPON_SOUNDS = {
    "BP_ShooterWeapon_Rifle": dict(fire="SCUE_Rifle_Fire_3P", fire_fp="SCUE_Rifle_Fire_FP", dry="SCUE_Rifle_DryFire"),
    "BP_ShooterWeapon_Pistol": dict(fire="SCUE_Pistol_Fire_3P", fire_fp="SCUE_Pistol_Fire_FP", dry="SCUE_Pistol_DryFire"),
}
