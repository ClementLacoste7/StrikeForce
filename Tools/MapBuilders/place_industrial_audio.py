# Strike Force - Industrial map ambience (Lot 9)
#
# Places the ambient sounds of /Game/Maps/Industrial, in the three lanes. Every placed sound is tagged SF_Audio and sits in
# the 06_Audio folder of the outliner: running the script again replaces them, nothing else of the map is touched.
# Needs the cues of Tools/AssetSetup/setup_audio.py. Runs in the full editor, with the editor closed:
#   UnrealEditor.exe StrikeForce.uproject -ExecutePythonScript="<path>/place_industrial_audio.py" -unattended -nosplash
#
# Layers, all on the Ambience volume of the settings:
# - one bed per space, not spatialized, full inside its box and fading out over a few meters around it:
#   lane B warehouse (machinery room tone), lane A (hollow wind outside, room tone in the offices), lane C (wind on metal);
# - point sources, spatialized: the warehouse machine (electric hum), the two diesel generators of lane A, the pumps of
#   the tanks of lane C;
# - spaced events, one take every 15 s to 2 min, from a few places: metal hits high in the warehouse and on the
#   catwalks, the gantry crane, containers dragged in lane A, a metal door near the offices.
# The beds sit low (about -26 dBFS RMS before the volume below): the shots, the steps and the impacts stay on top.

import os
import unreal

MAP_PATH = "/Game/Maps/Industrial"
AUDIO = "/Game/Audio/Ambience/"
TAG = "SF_Audio"
FOLDER = "06_Audio"
REPORT = os.environ.get("SF_AUDIO_REPORT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "place_industrial_audio_report.txt"))

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
lines = []


def log(text):
    lines.append(text)
    unreal.log("[IndustrialAudio] " + text)


# beds: (label, cue, center, box half size, fade out distance, volume)
BEDS = [
    ("Bed_LaneB_Warehouse", "SCUE_Amb_Warehouse", (0, 0, 550), (2600, 1500, 550), 600, 0.45),
    ("Bed_LaneA_Outdoor", "SCUE_Amb_OutdoorA", (0, -2450, 400), (4700, 800, 600), 500, 0.35),
    ("Bed_LaneA_Offices", "SCUE_Amb_Office", (0, -2350, 160), (600, 350, 180), 150, 0.4),
    ("Bed_LaneC_Outdoor", "SCUE_Amb_OutdoorC", (0, 2450, 500), (4700, 800, 700), 500, 0.3),
]

# point sources and events: (label, cue, location, volume)
POINTS = [
    ("Emitter_LaneB_Machine", "SCUE_Amb_ElectricHum", (0, 100, 300), 0.45),
    ("Emitter_LaneA_Generator_W", "SCUE_Amb_Generator", (-1160, -3055, 120), 0.55),
    ("Emitter_LaneA_Generator_E", "SCUE_Amb_Generator", (1160, -3055, 120), 0.55),
    ("Emitter_LaneC_TankPump_W", "SCUE_Amb_ElectricHum", (-1950, 2780, 200), 0.25),
    ("Emitter_LaneC_TankPump_E", "SCUE_Amb_ElectricHum", (1950, 2780, 200), 0.25),
    ("Event_LaneB_MetalRoof_W", "SCUE_Evt_MetalBangs", (-1800, -900, 950), 0.4),
    ("Event_LaneB_MetalRoof_E", "SCUE_Evt_MetalBangs", (1800, 900, 950), 0.4),
    ("Event_LaneB_Crane", "SCUE_Evt_Crane", (-900, 0, 850), 0.5),
    ("Event_LaneA_Containers_W", "SCUE_Evt_MetalDrag", (-2000, -2200, 100), 0.35),
    ("Event_LaneA_Containers_E", "SCUE_Evt_MetalDrag", (2000, -2700, 100), 0.35),
    ("Event_LaneA_OfficeDoor", "SCUE_Evt_MetalDoor", (0, -1980, 120), 0.4),
    ("Event_LaneC_Catwalk", "SCUE_Evt_MetalBangs", (0, 2600, 450), 0.3),
]


def place(label, cue_name, location, volume, box=None, falloff=0.0):
    cue = unreal.load_asset(AUDIO + cue_name)
    if not cue:
        log("WARNING missing cue %s" % cue_name)
        return
    actor = eas.spawn_actor_from_class(unreal.AmbientSound, unreal.Vector(*location), unreal.Rotator(0, 0, 0))
    actor.set_actor_label(label)
    actor.set_folder_path(FOLDER)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    component = actor.get_editor_property("audio_component")
    component.set_editor_property("sound", cue)
    component.set_editor_property("volume_multiplier", volume)
    if box:
        # a bed: the same level everywhere inside its box, not panned, fading out around it
        component.set_editor_property("override_attenuation", True)
        settings = component.get_editor_property("attenuation_overrides")
        settings.set_editor_property("attenuate", True)
        settings.set_editor_property("spatialize", False)
        settings.set_editor_property("attenuation_shape", unreal.AttenuationShape.BOX)
        settings.set_editor_property("attenuation_shape_extents", unreal.Vector(*box))
        settings.set_editor_property("falloff_distance", falloff)
        settings.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.LINEAR)
        component.set_editor_property("attenuation_overrides", settings)
    log("%-28s %-22s at %s volume %.2f%s" % (label, cue_name, location, volume, " box %s fade %d cm" % (box, falloff) if box else ""))


def main():
    world = unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    removed = 0
    for actor in eas.get_all_level_actors():
        if unreal.Name(TAG) in actor.tags:
            eas.destroy_actor(actor)
            removed += 1
    log("removed %d previous ambient sounds" % removed)
    for label, cue, center, box, falloff, volume in BEDS:
        place(label, cue, center, volume, box, falloff)
    for label, cue, location, volume in POINTS:
        place(label, cue, location, volume)
    ok = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH)
    log("map saved: %s" % ok)


try:
    main()
except Exception:
    import traceback
    log("FAILED " + traceback.format_exc())
with open(REPORT, "w", encoding="utf-8") as report:
    report.write("\n".join(lines) + "\n")
