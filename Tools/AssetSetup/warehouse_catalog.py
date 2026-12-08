# Strike Force - Quixel Megascans "Warehouse" pack catalog
#
# The pack folders are named with Megascans ids (e.g. "vh1jeck"). This catalog gives every asset kept for the
# project a readable name, a category, a texture resolution and a collision type. It is shared by:
#   - prepare_warehouse_textures.py (outside Unreal): resizes and packs the source textures
#   - import_warehouse.py (inside Unreal): imports the meshes and textures, creates the materials
# Identification: the internal FBX names, the dimensions and preview renders of the geometry (Lot 6 inventory).

import os

PACK_DIR = os.environ.get("SF_WAREHOUSE_PACK", os.path.join(os.path.expanduser("~"), "Documents", "Warehouse"))
PREPARED_DIR = os.environ.get("SF_WAREHOUSE_PREPARED", os.path.join(os.path.expanduser("~"), "Documents", "Warehouse_Prepared"))

CONTENT_ROOT = "/Game/Environment/Warehouse"

# Physical surfaces of the project (Config/DefaultEngine.ini, Lot 5)
PM_CONCRETE = "/Game/Weapons/Shared/Physics/PM_SF_Concrete"
PM_METAL = "/Game/Weapons/Shared/Physics/PM_SF_Metal"
PM_WOOD = "/Game/Weapons/Shared/Physics/PM_SF_Wood"

# ---------------------------------------------------------------------------------------------------------------------
# Meshes. Fields:
#   id         Megascans folder / FBX name
#   name       asset base name: SM_WH_<name>, MI_WH_<name>, T_WH_<name>_D / _N / _ORM
#   category   Structures, Shelving, Storage, Crates, Pallets, Industrial, Furniture, Decoration
#   size       texture resolution after preparation (2048 for large props, 1024 for the others)
#   collision  "box": simple box collision, "none": decoration the player walks over or never reaches
#   pm         physical material of the material instance (impacts)
#   variants   the FBX holds several separate variants centered on the origin: one mesh per variant
#              (otherwise the parts of the FBX are combined into one mesh)
# ---------------------------------------------------------------------------------------------------------------------

MESHES = [
    # Structures
    dict(id="wdkmabe", name="IBeam", category="Structures", size=2048, collision="box", pm=PM_METAL),
    dict(id="vgyidbkaw", name="CableTray", category="Structures", size=2048, collision="none", pm=PM_METAL),
    # Shelving
    dict(id="wbslaikga", name="PalletRack", category="Shelving", size=2048, collision="box", pm=PM_METAL),
    dict(id="vhtmaifaw", name="ShelvingUnit", category="Shelving", size=2048, collision="box", pm=PM_METAL),
    # Storage: drums, barrels, canisters
    dict(id="teraccgda", name="Barrel_Blue", category="Storage", size=1024, collision="box", pm=PM_METAL),
    dict(id="teufceuda", name="Barrel_Green", category="Storage", size=1024, collision="box", pm=PM_METAL),
    dict(id="tewscfuda", name="Barrel_RedCrushed", category="Storage", size=1024, collision="box", pm=PM_METAL),
    dict(id="ui1maewga", name="Barrel_GrayDented", category="Storage", size=1024, collision="box", pm=PM_METAL),
    dict(id="uizhacnga", name="Barrel_Gray", category="Storage", size=1024, collision="box", pm=PM_METAL),
    dict(id="vijnbi3", name="Barrel_OpenA", category="Storage", size=1024, collision="box", pm=PM_METAL),
    dict(id="vijnbjz", name="Barrel_OpenB", category="Storage", size=1024, collision="box", pm=PM_METAL),
    dict(id="vgyiciqaw", name="Drum_PlasticA", category="Storage", size=1024, collision="box", pm=None),
    dict(id="vijnbhf", name="Drum_PlasticB", category="Storage", size=1024, collision="box", pm=None),
    dict(id="virvfjk", name="Canister_Plastic", category="Storage", size=1024, collision="box", pm=None),
    dict(id="vizqehw", name="GasBottle", category="Storage", size=1024, collision="box", pm=PM_METAL),
    dict(id="vktifj1ga", name="JerryCan", category="Storage", size=1024, collision="none", pm=PM_METAL),
    dict(id="vhskccxaw", name="MetalBin", category="Storage", size=1024, collision="none", pm=PM_METAL),
    # Crates and boxes
    dict(id="vgyidauaw", name="StorageChest", category="Crates", size=2048, collision="box", pm=PM_WOOD),
    dict(id="vh3lbfy", name="TarpCargo_A", category="Crates", size=2048, collision="box", pm=PM_WOOD),
    dict(id="vhtibbe", name="TarpCargo_B", category="Crates", size=2048, collision="box", pm=PM_WOOD),
    dict(id="vh2jfg1s", name="PlasticCrate_Bulk", category="Crates", size=1024, collision="none", pm=None),
    dict(id="vifpcdyaw", name="PlasticCrate_A", category="Crates", size=1024, collision="none", pm=None),
    dict(id="vifpceyaw", name="PlasticCrate_B", category="Crates", size=1024, collision="none", pm=None),
    dict(id="vifpcfpaw", name="PlasticCrate_C", category="Crates", size=1024, collision="none", pm=None),
    dict(id="tkwmdexva", name="Cardboard_A", category="Crates", size=1024, collision="none", pm=PM_WOOD, variants=True),
    dict(id="tlbjdbova", name="Cardboard_B", category="Crates", size=1024, collision="none", pm=PM_WOOD, variants=True),
    dict(id="uewlfg2va", name="SmallBox", category="Crates", size=1024, collision="none", pm=PM_WOOD, variants=True),
    dict(id="vh1hehj", name="FlatCase", category="Crates", size=1024, collision="none", pm=PM_WOOD),
    dict(id="vicifcy", name="FlatBox", category="Crates", size=1024, collision="none", pm=PM_WOOD),
    # Pallets
    dict(id="vh1jeck", name="Pallet_Euro", category="Pallets", size=2048, collision="box", pm=PM_WOOD),
    dict(id="vh1icei", name="Pallet_Half", category="Pallets", size=2048, collision="box", pm=PM_WOOD),
    dict(id="vh1jegi", name="Pallet_Board", category="Pallets", size=2048, collision="box", pm=PM_WOOD),
    # Industrial equipment
    dict(id="tdgecegda", name="JunctionBox", category="Industrial", size=1024, collision="none", pm=PM_METAL),
    dict(id="uiohbdnfa", name="ElectricalCabinet", category="Industrial", size=2048, collision="box", pm=PM_METAL),
    dict(id="ujyqaelga", name="BreakerSwitch", category="Industrial", size=1024, collision="none", pm=PM_METAL),
    dict(id="vgyiedcaw", name="FuseBoard", category="Industrial", size=2048, collision="none", pm=PM_METAL),
    dict(id="vgyide1aw", name="PendantLamp", category="Industrial", size=1024, collision="none", pm=PM_METAL),
    dict(id="vgyidebaw", name="FluorescentFixture", category="Industrial", size=1024, collision="none", pm=PM_METAL),
    dict(id="vgyidfpaw", name="BulkheadLamp", category="Industrial", size=1024, collision="none", pm=PM_METAL),
    dict(id="virqcfw", name="HandTruck", category="Industrial", size=2048, collision="none", pm=PM_METAL),
    dict(id="vh2jfjes", name="StepLadder", category="Industrial", size=2048, collision="none", pm=PM_METAL),
    dict(id="wcwsfjbdw", name="Chain", category="Industrial", size=1024, collision="none", pm=PM_METAL),
    dict(id="vgyiea1aw", name="PowerCable", category="Industrial", size=1024, collision="none", pm=None),
    # Furniture
    dict(id="vjhledeaw", name="Locker", category="Furniture", size=2048, collision="box", pm=PM_METAL),
    dict(id="wbuidixga", name="Workbench", category="Furniture", size=2048, collision="box", pm=PM_METAL),
    dict(id="ukknbeyaw", name="Stool", category="Furniture", size=1024, collision="none", pm=PM_METAL),
    # Floor decoration
    dict(id="vieldbo", name="TarpSheet", category="Decoration", size=2048, collision="none", pm=None),
    dict(id="vjvraja", name="CardboardFlat_A", category="Decoration", size=1024, collision="none", pm=None),
    dict(id="vjvrbbb", name="CardboardFlat_B", category="Decoration", size=1024, collision="none", pm=None),
    dict(id="vjwtbd1", name="CardboardFlat_C", category="Decoration", size=1024, collision="none", pm=None),
]

# Assets of the pack left out on purpose
EXCLUDED_MESHES = {
    "vidrear": "respirator, 13 cm: unreadable at FPS distance",
    "vigvahd": "roll of tape, 14 cm: unreadable at FPS distance",
    "villceo": "small cable spool, 16 cm: unreadable at FPS distance",
    "vimrdhl": "compartment tray, 6 cm high: no use in the map",
    "vlsqei0": "concrete chip, 7 cm: unreadable at FPS distance",
    "wdqqeae": "coiled hose: duplicate of the coiled power cable",
}

# ---------------------------------------------------------------------------------------------------------------------
# Tiling surfaces, applied with world aligned box mapping on the blockout geometry
# ---------------------------------------------------------------------------------------------------------------------

SURFACES = [
    dict(id="tixmdgdcw", name="Concrete", size=2048),
    dict(id="ufouccbo", name="MetalPanels", size=2048),
    dict(id="vccochnew", name="RustedMetal", size=2048),
    dict(id="tmnobhhya", name="CorrugatedMetal", size=2048),
    dict(id="vd3kcjs", name="CorrugatedPainted", size=2048),
]

EXCLUDED_SURFACES = {
    "ukwteiiaw": "pile of wood scraps: too busy to tile on crates or walls",
}

# ---------------------------------------------------------------------------------------------------------------------
# Decals: base color with the opacity in alpha, normal map when the pack has one
# ---------------------------------------------------------------------------------------------------------------------

DECALS = [
    dict(id="tdcafitc", name="Leak_A", size=1024),
    dict(id="tdfedjwc", name="Leak_B", size=1024),
    dict(id="tlgmehog", name="ConcretePatch", size=1024),
    dict(id="ugcmfivcw", name="Crack", size=1024),
    dict(id="shhlqth", name="Debris_A", size=1024),
    dict(id="shhnouh", name="Debris_B", size=1024),
    dict(id="sm1ocso", name="PaintWorn_Yellow", size=1024),
    dict(id="ud0kfdch", name="Papers", size=1024),
    dict(id="wbhtagkv", name="Grime", size=1024),
    dict(id="ukpocglfw", name="Stencil_1", size=1024),
    dict(id="ukpodcofw", name="Stencil_2", size=1024),
    dict(id="ukpodeifw", name="Stencil_3", size=1024),
    # Lot 12 (visual overhaul): wear and signage. "crop": the texture is cut to the bounds of its opacity before the
    # resize, so that the decal size is the size of the visible mark (the line is a thin band across a 4K square).
    # The stencil digits stay uncropped, like Stencil_1 to 3, so that the digits of a number share the same scale
    dict(id="smsq2el", name="RustPlate_A", size=1024),
    dict(id="smsqo0n", name="RustPlate_B", size=1024),
    dict(id="smtk3qn", name="RustPlate_C", size=1024),
    dict(id="smtmsan", name="RustPlate_D", size=1024),
    dict(id="udknbjjg", name="PaintPeel", size=1024),
    dict(id="veumeebcw", name="FloorLine", size=2048, crop=True),
    dict(id="ukpnfemfw", name="Stencil_0", size=1024),
    dict(id="ukppai3fw", name="Stencil_4", size=1024),
    dict(id="ukppdj2fw", name="Stencil_5", size=1024),
]

EXCLUDED_DECALS = {
    "sgeoahup": "blood splatter: out of the art direction",
    "sfxpvcg": "frayed strip: no use in the map",
}


def mesh_by_name(name):
    for entry in MESHES:
        if entry["name"] == name:
            return entry
    raise KeyError(name)
