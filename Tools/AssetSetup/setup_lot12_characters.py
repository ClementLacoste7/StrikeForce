"""
Lot 12 (visual overhaul): looks of the player and of the bots, with the existing mannequin (no character asset of a military
operator exists in the project, see Docs/LOT12_VISUAL_OVERHAUL_REPORT.md for the assets to acquire).

The mannequin material (M_Mannequin) recolors the white shell plates with "Paint Tint" (mask of the material) and keeps the
dark under-suit: the plates get matte military paints, the chest logo becomes a team marker (blue: the player's team,
red: the enemies). Mesh, skeleton, animations, capsules and collisions are not touched.

Creates /Game/Characters/Operators/Materials/MI_SF_Op_<look>_Body (slot 0, parent MI_Manny_01_New) and _Torso (slot 1,
parent MI_Manny_02_New), then:
- BP_ShooterNPC: AppearanceVariants = the four enemy looks (AShooterNPC gives them in turn to the bots that spawn);
- BP_ShooterCharacter: the player look on its third person mesh and on its first person mesh (arms seen in first person).
SF_CHARACTERS_REVERT=1 empties AppearanceVariants and removes the material overrides of the two Blueprints (the
material instances stay).

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/setup_lot12_characters.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
FOLDER = "/Game/Characters/Operators/Materials"
PARENT_BODY = "/Game/Characters/Mannequins/Materials/Manny/MI_Manny_01_New"
PARENT_TORSO = "/Game/Characters/Mannequins/Materials/Manny/MI_Manny_02_New"
NPC_BP = "/Game/Variant_Shooter/Blueprints/AI/BP_ShooterNPC"
PLAYER_BP = "/Game/Variant_Shooter/Blueprints/BP_ShooterCharacter"
REVERT = os.environ.get("SF_CHARACTERS_REVERT", "0") == "1"

# look: plate paint (linear), plate roughness, team marker color, marker emissive power
TEAM0 = (0.10, 0.42, 1.0)
TEAM1 = (1.0, 0.09, 0.05)
LOOKS = {
    # the player's team: ranger green plates
    "Player": ((0.055, 0.07, 0.05), 0.62, TEAM0, 3.0),
    # enemies: four paints of a squad, mid values so that they stay readable in the dark warehouse and in the sun
    "EnemyTan": ((0.32, 0.235, 0.14), 0.68, TEAM1, 6.0),
    "EnemyOlive": ((0.17, 0.175, 0.09), 0.66, TEAM1, 6.0),
    "EnemyUrban": ((0.27, 0.27, 0.26), 0.6, TEAM1, 6.0),
    "EnemySlate": ((0.13, 0.145, 0.17), 0.58, TEAM1, 6.0),
}
ENEMIES = ["EnemyTan", "EnemyOlive", "EnemyUrban", "EnemySlate"]


def log(text):
    unreal.log_warning("[setup_lot12_characters] " + text)


def lc(rgb):
    return unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)


def instance(name, parent_path, paint, roughness, marker=None, power=None):
    path = FOLDER + "/" + name
    mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, FOLDER, unreal.MaterialInstanceConstant,
                                                                                     unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, EAL.load_asset(parent_path))
    MEL.set_material_instance_vector_parameter_value(mi, "Paint Tint", lc(paint))
    MEL.set_material_instance_scalar_parameter_value(mi, "MetalPaintRoughness", roughness)
    MEL.set_material_instance_scalar_parameter_value(mi, "MetalPaintMetallic", 0.0)
    if marker is not None:
        MEL.set_material_instance_vector_parameter_value(mi, "LogoTint", lc(marker))
        MEL.set_material_instance_scalar_parameter_value(mi, "EmissivePower", power)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi, only_if_is_dirty=False)
    return mi


def cdo_of(bp_path):
    bp = EAL.load_asset(bp_path)
    cls = unreal.load_object(None, "%s.%s_C" % (bp_path, bp_path.split("/")[-1]))
    return bp, unreal.get_default_object(cls)


def main():
    materials = {}
    if not REVERT:
        for look, (paint, roughness, marker, power) in LOOKS.items():
            body = instance("MI_SF_Op_%s_Body" % look, PARENT_BODY, paint, roughness)
            torso = instance("MI_SF_Op_%s_Torso" % look, PARENT_TORSO, paint, roughness, marker, power)
            materials[look] = [body, torso]
        log("material instances: %d" % (2 * len(materials)))

    bp, cdo = cdo_of(NPC_BP)
    variants = []
    for look in ([] if REVERT else ENEMIES):
        appearance = unreal.ShooterNPCAppearance()
        appearance.set_editor_property("materials", materials[look])
        variants.append(appearance)
    cdo.set_editor_property("appearance_variants", variants)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp, only_if_is_dirty=False)
    log("BP_ShooterNPC: %d appearance variants" % len(variants))

    bp, cdo = cdo_of(PLAYER_BP)
    for prop in ("mesh", "first_person_mesh"):
        comp = cdo.get_editor_property(prop)
        comp.set_editor_property("override_materials", [] if REVERT else materials["Player"])
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp, only_if_is_dirty=False)
    log("BP_ShooterCharacter: player look %s" % ("removed" if REVERT else "set on the third and first person meshes"))


main()
