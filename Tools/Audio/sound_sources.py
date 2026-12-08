"""
Lot 9: the source sounds of Strike Force and what Tools/Audio/prepare_sounds.py does with each.
The sources stay outside the repository (licenses: Docs/Audio.md):
- LYRA: waves exported from Epic's Lyra Starter Game (UE only content), by Tools/Audio/export_lyra_waves.py;
- SONNISS: files of the Sonniss GDC 2026 Game Audio Bundle (royalty free, no redistribution as sound effects).
Each entry gives the prepared file name (folder/name), its family (level target), mono or stereo, and optionally an
excerpt (start, length) or automatic slices of the separate hits of a long recording.
Mono: every sound placed in the world (Unreal spatializes mono sources). Stereo: the player's own shots, interface.
"""
import os

# moved to the external SSD (Samsung T7, D:) on 2026-11-05: D:\StrikeForce_Storage\Reports\STORAGE_30GB_REPORT.md
BASE = os.environ.get("SF_AUDIO_SOURCES_ROOT", r"D:\StrikeForce_Storage\AssetSources\Sources_Audio\StrikeForce_AudioSources")
LYRA = os.path.join(BASE, "Lyra_Export")
SONNISS = os.path.join(BASE, "Sonniss_2026", "Extracted")

FILES = []


def lyra(folder, names, family, mono=True, suffix="", keep_level=True, **kw):
    """Lyra waves keep their mixed levels, except where keep_level=False"""
    for n in names:
        FILES.append(dict(name="%s/%s%s" % (folder, n, suffix), root=LYRA, source=n + ".wav", family=family, mono=mono, keep_level=keep_level, **kw))


def sonniss(folder, name, source, family, mono=True, **kw):
    FILES.append(dict(name="%s/%s" % (folder, name), root=SONNISS, source=source, family=family, mono=mono, **kw))


def rng(prefix, a, b):
    return ["%s%02d" % (prefix, i) for i in range(a, b + 1)]


# ---- weapons: the player's own shots (stereo) and the shots of the others (mono, spatialized)
RIFLE_CLOSE = rng("Weapons_Rifle2_Punch_", 1, 13)
RIFLE_MECH = rng("Weapons_Rifle2_Mech_", 1, 13)
RIFLE_BODY = rng("Weapons_Rifle2_Noise-Interior-Close_", 1, 8)
RIFLE_LOW = rng("Weapons_Rifle2_Sweetener_", 1, 4)
RIFLE_BODY_FAR = rng("Weapons_Rifle2_Noise-Interior-Distant_", 1, 12)
RIFLE_DISTANT = rng("Weapons_Rifle_Punch-Distant_", 1, 8)
RIFLE_FAR = rng("Weapons_Rifle_Punch-Far_", 1, 8)
PISTOL_CLOSE = rng("Weapons_Pistol_Punch-Close_", 1, 4)
PISTOL_SWEET = rng("Weapons_Pistol_Sweetener_", 1, 4)
PISTOL_MECH = rng("Weapons_Pistol_Mech_", 1, 3)
PISTOL_BODY = rng("Weapons_Pistol_Noise-Interior-Close_", 1, 7)
PISTOL_BODY_FAR = rng("Weapons_Pistol_Noise-Interior-Distant_", 1, 5)
PISTOL_DISTANT = rng("Weapons_Pistol_Punch-Distant_", 1, 4)
PISTOL_FAR = rng("Weapons_Pistol_Punch-Far_", 1, 5)

lyra("Weapons/Rifle", RIFLE_CLOSE + RIFLE_MECH + RIFLE_BODY + RIFLE_LOW, "gunshot_own", mono=False)
lyra("Weapons/Rifle", RIFLE_CLOSE + RIFLE_BODY + RIFLE_BODY_FAR + RIFLE_DISTANT + RIFLE_FAR, "gunshot", suffix="_M")
lyra("Weapons/Pistol", PISTOL_CLOSE + PISTOL_SWEET + PISTOL_MECH + PISTOL_BODY, "gunshot_own", mono=False)
lyra("Weapons/Pistol", PISTOL_CLOSE + PISTOL_BODY + PISTOL_BODY_FAR + PISTOL_DISTANT + PISTOL_FAR, "gunshot", suffix="_M")

# handling, reload, dry fire, equip
lyra("Weapons/Rifle", ["Weapons_Rifle_ClipOut_01", "Weapons_Rifle_ClipIn_01", "Weapons_Rifle_Bolt_01", "Weapons_Rifle_DryFire_01"]
     + rng("sfx_Weapon_AutoRifle_DryClick_", 1, 4), "foley")
lyra("Weapons/Pistol", ["Weapons_Pistol_ClipOut_01", "Weapons_Pistol_ClipIn_01", "Weapons_Pistol_DryFire_01"] + rng("sfx_Weapon_Pistol_DryClick_nl_", 1, 5), "foley")
lyra("Weapons/Shared", rng("Lyra_WeaponSwap_", 1, 3), "foley")
# pistol reload, Lot 8.2: the empty magazine hitting the floor, the palm slap that seats the new one
sonniss("Weapons/Pistol", "SON_MagDrop_Concrete", "GOREMisc_Concrete_MetalPipe02_InMotionAudio_SinisterTextures5.wav", "foley")
sonniss("Weapons/Pistol", "SON_MagSlap_Thunk", "MECHLtch_Click Deep Mechanism Latch Button Nearfield Thunk 02_ESM_HDLM.wav", "foley")
# casings: light metal taps cut from one recording
sonniss("Weapons/Shared", "SON_ShellTap", "METLTonl_Item Spring Wire Impact Flick Top Clatter Light Tap Roll Handling Short 01_ESM_HDLM.wav", "foley",
        slices=dict(count=6, length=0.35, min_gap=0.25))

# ---- footsteps and movement
# the Lyra steps are mixed very low (peaks at -23 dBFS): normalized like the other families, they stay above the ambience
lyra("Footsteps", rng("Lyra_Plyr_Foot_L_", 1, 6) + rng("Lyra_Plyr_Foot_R_", 1, 6), "footstep", keep_level=False)
lyra("Footsteps", rng("Lyra_Plyr_Land_Generic_", 1, 4), "footstep", keep_level=False)
sonniss("Footsteps", "SON_Cloth_Move24", "FOLYClth_ClothMovement24_InMotionAudio_FoleyT-Shirt.wav", "foley", start=0.0, length=0.9)
sonniss("Footsteps", "SON_Cloth_Move29", "FOLYClth_ClothMovement29_InMotionAudio_FoleyT-Shirt.wav", "foley", start=0.0, length=0.9)
sonniss("Footsteps", "SON_Cloth_Pat04", "FOLYClth_SinglePats04_InMotionAudio_FoleyT-Shirt.wav", "foley")
sonniss("Footsteps", "SON_MetalTap", "METLImpt_Metal Old File Impact Tap Against Tire Iron Metallic Hit 01_ESM_HDGM.wav", "footstep")
sonniss("Footsteps", "SON_WoodKnock", "WEAPBlnt_Spear And Stick Impact, Wooden MKH 2_344 Audio_Medieval Weapons Vol 2.wav", "footstep",
        slices=dict(count=6, length=0.30, min_gap=0.3))

# ---- slide, Lot 10. No slide recording in the sources: a light composite, to be replaced by a dedicated recording.
# The cloth of the body going down, a soft contact with the floor, then the friction (a steady, noise like stretch of
# a skid on gravel, low passed, fading over the slide). On metal, the rumble of a metal box dragged, picked up by a
# ground microphone. Not the Lyra foley loops: they are the equipment rattle removed in Lot 9.2
sonniss("Footsteps", "SON_Slide_Cloth", "CLOTHFlp_Action Inventory Open Flip Cloth Canvas Bag Slide Light 02_ESM_FG2.wav", "foley", fade_out=0.15)
sonniss("Footsteps", "SON_Slide_Contact", "OBJLug_CaseDown_Concrete12_InMotionAudio_InstrumentCase.wav", "foley", start=0.0, length=0.45, fade_out=0.2)
sonniss("Footsteps", "SON_Slide_Grit", "VEHSkid_Tire Skids on Gravel 15 06_SNDBTS_CRS-MMM.wav", "foley", start=10.2, length=0.85,
        fade_out=0.55, low_pass=5000.0, peak_db=-6.0)
sonniss("Footsteps", "SON_Slide_MetalRumble", "METLFric_Large Metal Box, Drag, Geofon_344 Audio_Extreme Winds Vol 1.wav", "foley",
        start=11.5, length=0.85, fade_out=0.5, peak_db=-6.0)

# ---- impacts
lyra("Impacts", rng("Lyra_ImpactPlaster_", 1, 10) + rng("Lyra_ImpactPlasterDebris_", 1, 7) + rng("SFX_BulletImpact_", 1, 8) + rng("Lyra_Plyr_BulletImpact_", 1, 6), "impact")
sonniss("Impacts", "SON_MetalPing", "METLImpt_Metal Old File Impact Tap Against Tire Iron Metallic Hit 01_ESM_HDGM.wav", "impact")
sonniss("Impacts", "SON_MetalPipe", "GOREMisc_Concrete_MetalPipe02_InMotionAudio_SinisterTextures5.wav", "impact")
sonniss("Impacts", "SON_WoodHit", "WEAPBlnt_Spear And Stick Impact, Wooden MKH 2_344 Audio_Medieval Weapons Vol 2.wav", "impact",
        slices=dict(count=6, length=0.45, min_gap=0.3))

# ---- interface (stereo, not spatialized)
lyra("UI", ["Lyra_UI_SubMenu_Highlight_01", "Lyra_UI_SubMenu_Highlight_02"], "ui", mono=False)
lyra("UI", ["Lyra_EndOfRound-Victory_01", "Lyra_EndOfRound-Defeat_01", "Lyra_EndOfRound_01"], "ui", mono=False, peak_db=-6.0)
sonniss("UI", "SON_UI_Click", "UIClick_UI Button Analog Vintage Double Click Neutral Dry Press 11_ESM_BG.wav", "ui", mono=False)
sonniss("UI", "SON_UI_Switch", "MECHClik_USALightSwitch_On05_InMotionAudio_USAHotel.wav", "ui", mono=False)
sonniss("UI", "SON_UI_Dial", "SBvr_Mode Select Wheel 006.wav", "ui", mono=False)
sonniss("UI", "SON_UI_Deny", "Deny Muted.wav", "ui", mono=False)

# ---- ambience: long beds (seamless loops) and spaced events (slices)
sonniss("Ambience", "SON_Amb_FactoryRoomtone", "AMBRoom_Factory Loop Heavy Machinery Tonal Roomtone Dark Wind Vent_ESM_SGA3.wav", "ambience_bed", mono=False)
sonniss("Ambience", "SON_Amb_WindMetalRattle", "WINDInt_Wind Strong Metal Rattle_The Noisery_City Rain.wav", "ambience_bed", mono=False)
sonniss("Ambience", "SON_Amb_HollowWind", "WINDInt_ChimneyWind05_InMotionAudio_ChimneyWind.wav", "ambience_bed", mono=False, start=10.0, length=90.0)
sonniss("Ambience", "SON_Amb_ElectricHum", "MACHAppl_Deep Fridge Hum, Buzz, Electric Tone, Deep_Jake Fielding_Fridge Hums Pt2.wav", "ambience_bed", start=20.0, length=90.0)
sonniss("Ambience", "SON_Amb_DieselIdle", "BOATMotr_Diesel Engine Boat Idle Steady Rpm Hum Motor Mic One 01_ESM_CPS.wav", "ambience_bed")
lyra("Ambience", rng("Lyra_RoomTone_", 1, 3), "ambience_bed", mono=False, keep_level=False)
sonniss("Ambience", "SON_Evt_MetalBang", "METLImpt_Metal Bangs, Metal Hits, Banging On Doors_344 Audio_Haunting Ambiences Vol 3.wav", "ambience_event",
        slices=dict(count=8, length=2.5, min_gap=3.0))
sonniss("Ambience", "SON_Evt_MetalThud", "DSGNImpt_Metal Hit Thud Thump Low Ring Geofon 1_The Noisery_Moaning Metal.wav", "ambience_event")
sonniss("Ambience", "SON_Evt_MetalDrag", "METLFric_Large Metal Box, Drag, Geofon_344 Audio_Extreme Winds Vol 1.wav", "ambience_event",
        slices=dict(count=4, length=4.0, min_gap=6.0))
sonniss("Ambience", "SON_Evt_Crane", "MACHInd_Crane Onboard Ride Squeaks Motors_CW.wav", "ambience_event",
        slices=dict(count=3, length=10.0, min_gap=20.0), fade_out=1.5)
sonniss("Ambience", "SON_Evt_MetalDoor", "DOORMetl_StairWellDoor01_InMotionAudio_USAHotel.wav", "ambience_event")
