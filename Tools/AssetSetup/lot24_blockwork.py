# Strike Force - Lot 24, improvement loop, cycle 15: the concrete blocks where the render fell off the walls.
# MI_R4_Blockwork (Lot 22) covered the concrete of its world aligned master with 90 % of a flat paint: the blocks of the
# patches (SM_R4_PlasterBreak_*) and of the blocked windows read as a drawing, flat beige courses with dark joints, the
# more so under the sodium lights of Dockside (review matches of the cycle 12, the wall of the Workshop). The paint lets
# the concrete through, its large scale variation shows more, and the color is a little greyer and darker, as concrete
# blocks are. The mortar behind them is not changed (it draws the cracks and the bullet holes too). Compared on close-ups
# of Dockside at night and of R4 by day: paint 0.5 and color 0.13 still read light under the lamps of the Workshop, kept
# 0.3 and 0.10.
# Run in the commandlet: Tools/Automation/run_commandlet.ps1 -Script <this file>.
# SF_BLOCK_VALUES="PaintAmount=0.3,MacroStrength=0.9,DetailStrength=1.0" and SF_BLOCK_COLOR="0.10,0.097,0.092" override
# the values below; SF_BLOCK_APPLY=0 only prints the current values.
import os

import unreal

PATH = "/Game/Environment/R4Kit/Materials/MI_R4_Blockwork"
MEL = unreal.MaterialEditingLibrary
VALUES = {"PaintAmount": 0.3, "MacroStrength": 0.9, "DetailStrength": 1.0}
COLOR = (0.10, 0.097, 0.092)

for item in [s for s in os.environ.get("SF_BLOCK_VALUES", "").split(",") if s]:
    key, value = item.split("=")
    VALUES[key.strip()] = float(value)
if os.environ.get("SF_BLOCK_COLOR"):
    COLOR = tuple(float(v) for v in os.environ["SF_BLOCK_COLOR"].split(","))

mi = unreal.load_asset(PATH)
if not mi:
    print("BLOCKWORK ERROR: no %s" % PATH)
else:
    for name in list(VALUES) + ["RoughnessAdd"]:
        print("BLOCKWORK before %s = %s" % (name, MEL.get_material_instance_scalar_parameter_value(mi, name)))
    print("BLOCKWORK before PaintColor = %s" % MEL.get_material_instance_vector_parameter_value(mi, "PaintColor"))
    if os.environ.get("SF_BLOCK_APPLY", "1") != "0":
        for name, value in VALUES.items():
            MEL.set_material_instance_scalar_parameter_value(mi, name, value)
        MEL.set_material_instance_vector_parameter_value(mi, "PaintColor", unreal.LinearColor(COLOR[0], COLOR[1], COLOR[2], 1.0))
        MEL.update_material_instance(mi)
        unreal.EditorAssetLibrary.save_loaded_asset(mi, False)
        for name in VALUES:
            print("BLOCKWORK after %s = %s" % (name, MEL.get_material_instance_scalar_parameter_value(mi, name)))
        print("BLOCKWORK after PaintColor = %s" % MEL.get_material_instance_vector_parameter_value(mi, "PaintColor"))
print("BLOCKWORK done")
