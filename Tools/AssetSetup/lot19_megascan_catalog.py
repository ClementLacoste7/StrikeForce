# Strike Force - Lot 19: the assets of the Megascans pack D:\StrikeForceMegaScan kept for Quarry Outpost R4
#
# The audit of the pack (D:\StrikeForceMegaScan\AUDIT_MEGASCAN_STRIKEFORCE.md) ranked its 106 assets. Only the ones the
# R4 layout really uses are imported, in their "high quality" version (5 000 to 40 000 triangles, Nanite), never the raw
# versions (1 to 6.5 million triangles, 8K). Textures reduced to 2K or 1K, normal maps converted from OpenGL to DirectX
# (green channel flipped), ambient occlusion / roughness / metalness packed in one ORM texture.
# Shared by prepare_lot19_megascan.py (outside Unreal) and import_lot19_megascan.py (inside Unreal).
# Assets already in the project through the Warehouse pack (same Megascans ids: the four 200 L drums, the U profile,
# the jerrican vktifj1ga) are not imported again.

import os

PACK_DIR = os.environ.get("SF_MEGASCAN_PACK", r"D:\StrikeForceMegaScan")
PREPARED_DIR = os.environ.get("SF_MEGASCAN_PREPARED", r"D:\StrikeForce_Storage\Work\Lot19\megascan_prepared")
JUNK = os.path.join("Junkyard (96 asset dedans)", "high quality")

CONTENT_ROOT = "/Game/Environment/MegaScan"
PREFIX = "MS"

PM_CONCRETE = "/Game/Weapons/Shared/Physics/PM_SF_Concrete"
PM_METAL = "/Game/Weapons/Shared/Physics/PM_SF_Metal"
PM_WOOD = "/Game/Weapons/Shared/Physics/PM_SF_Wood"

# Fields: id, folder (relative to the pack), name (SM_MS_<name>), category, size (texture), collision:
#   box      one simple box (props with a box shape: projectiles and traces use it too)
#   complex  the render geometry (irregular shapes walked on: stairs, rocks)
#   none     decoration walked over or never reached
# paint (optional): parameters of the repaint material (MI variants), see import_lot19_megascan.py
MESHES = [
    dict(id="ujchdgxmw", folder=os.path.join("Objets", "Industrial Construction Container Shipping Metal Blue 01", "high quality"),
         name="Container", category="Structures", size=2048, collision="box", pm=PM_METAL),
    dict(id="ujcgdgifa", folder=os.path.join("Objets", "Dusty Concrete Stairs", "high quality"),
         name="ConcreteStairs", category="Structures", size=2048, collision="complex", pm=PM_CONCRETE),
    dict(id="plFhY", folder=os.path.join("Texture", "Mossy Rock Formation", "High Quality"),
         name="RockFormation", category="Nature", size=2048, collision="complex", pm=PM_CONCRETE),
    dict(id="xiwcfassc", folder=os.path.join(JUNK, "xiwcfassc"), name="TarpPallet", category="Cover", size=2048, collision="box", pm=PM_WOOD),
    dict(id="wdlifhrs", folder=os.path.join(JUNK, "wdlifhrs"), name="Stillage", category="Cover", size=2048, collision="box", pm=PM_METAL),
    dict(id="wdklears", folder=os.path.join(JUNK, "wdklears"), name="FuelTank", category="Industrial", size=2048, collision="box", pm=PM_METAL),
    dict(id="wdlmfbbaw", folder=os.path.join(JUNK, "wdlmfbbaw"), name="IBeamRusty", category="Structures", size=1024, collision="box", pm=PM_METAL),
    dict(id="vb1kfhv", folder=os.path.join(JUNK, "vb1kfhv"), name="SheetRusty", category="Structures", size=1024, collision="none", pm=PM_METAL),
    dict(id="vb1lafx", folder=os.path.join(JUNK, "vb1lafx"), name="SheetGalvanized", category="Structures", size=1024, collision="none", pm=PM_METAL),
    dict(id="vj1wdcq", folder=os.path.join(JUNK, "vj1wdcq"), name="SteelPlate", category="Ground", size=2048, collision="none", pm=PM_METAL),
    dict(id="vj2meecs", folder=os.path.join(JUNK, "vj2meecs"), name="Tyre", category="Debris", size=1024, collision="box", pm=None),
    dict(id="wdlmdgebw", folder=os.path.join(JUNK, "wdlmdgebw"), name="ManholeCover", category="Ground", size=1024, collision="none", pm=PM_METAL),
    dict(id="wcvodge", folder=os.path.join(JUNK, "wcvodge"), name="DrainGrate", category="Ground", size=1024, collision="none", pm=PM_METAL),
    dict(id="vh2mecws", folder=os.path.join(JUNK, "vh2mecws"), name="JerryCanBlack", category="Storage", size=1024, collision="none", pm=PM_METAL),
    dict(id="wdkkaar", folder=os.path.join(JUNK, "wdkkaar"), name="Trestle", category="Industrial", size=1024, collision="none", pm=PM_METAL),
]

# Lot 20: the assets marked "proposed" in the review of the pack that serve the dressing of R4 (interiors, garages,
# yards). Small props: 1K textures. (id, name, category, texture size, collision, physical material)
_LOT20 = [
    ("uiujbcxva", "PlasticDrumBlue", "Storage", 1024, "box", None), ("wdlkaces", "CageLow", "Cover", 1024, "box", PM_METAL),
    ("vj1tfaj", "SteelPlatePierced", "Ground", 1024, "none", PM_METAL), ("wcljdev", "FanBlade", "Industrial", 1024, "none", PM_METAL),
    ("wdktaj0aw", "UProfileThin", "Structures", 1024, "none", PM_METAL), ("wdljebz", "IBeamShort", "Structures", 1024, "box", PM_METAL),
    ("xf3pbjy", "AirTankSmall", "Industrial", 1024, "box", PM_METAL), ("wclhfco", "DriveShaft", "Vehicle", 1024, "none", PM_METAL),
    ("wcvoahp", "Muffler", "Vehicle", 1024, "none", PM_METAL), ("wcvodcw", "SteeringWheel", "Vehicle", 1024, "none", None),
    ("wcvodhd", "TruckAirTank", "Vehicle", 1024, "none", PM_METAL), ("xf3mfak", "TowBar", "Vehicle", 1024, "none", PM_METAL),
    ("tl1rbitfa", "PropaneBottle", "Storage", 1024, "box", PM_METAL), ("udmkdejqx", "GasBottleRed", "Storage", 1024, "box", PM_METAL),
    ("ufghbgyfa", "TrashCan", "Storage", 1024, "box", PM_METAL), ("wdljaaqbw", "GasBottleLying", "Storage", 1024, "box", PM_METAL),
    ("wdlmdexbw", "ConcreteRing", "Structures", 1024, "box", PM_CONCRETE), ("wdqqeae", "HoseCoil", "Debris", 1024, "none", None),
    ("xkzlae1", "CanBlue", "Storage", 1024, "none", None), ("vgyieacaw", "PlasticBinGreen", "Storage", 1024, "none", None),
    ("wcvoadt", "KhakiBox", "Storage", 1024, "box", PM_METAL), ("wdlmaco", "SteelCover", "Ground", 1024, "none", PM_METAL),
    ("vdjkbfmiw", "Stones", "Nature", 1024, "none", PM_CONCRETE),
]
MESHES += [dict(id=i, folder=os.path.join(JUNK, i), name=n, category=c, size=sz, collision=col, pm=pm) for (i, n, c, sz, col, pm) in _LOT20]
MESHES += [
    dict(id="xlnjfgys", folder=os.path.join("Texture", "Forest European Broadleaf Ground Rock M 04", "High_Quality"),
         name="RockFlat", category="Nature", size=2048, collision="complex", pm=PM_CONCRETE),
    dict(id="yd0lfcq", folder=os.path.join("Texture", "Military Trenches Ground Patch Rock S 04", "high quality"),
         name="RockPatch", category="Nature", size=1024, collision="none", pm=PM_CONCRETE),
]

# Tiling surfaces: world aligned box mapping (M_WH_Surface) and the ground decal master of this lot
SURFACES = [
    dict(id="omCh20", folder=os.path.join(JUNK, "omCh20"), name="MudGravel", size=2048, pm=PM_CONCRETE),
    dict(id="xdhhdit", folder=os.path.join(JUNK, "xdhhdit"), name="PackedDirt", size=2048, pm=PM_CONCRETE),
    dict(id="xboiccd", folder=os.path.join(JUNK, "xboiccd"), name="CompactedSand", size=2048, pm=PM_CONCRETE),
    dict(id="vckieff", folder=os.path.join(JUNK, "vckieff"), name="RustedMetal", size=2048, pm=PM_METAL),
]

# Decals: base color with the opacity in alpha (cropped to the visible mark), normal map
DECALS = [
    dict(id="sdjmigi", folder=os.path.join(JUNK, "sdjmigi"), name="OilPuddle", size=2048, crop=True),
    dict(id="semlsbi", folder=os.path.join(JUNK, "semlsbi"), name="OilTrails", size=2048, crop=True),
    dict(id="slxnyfd", folder=os.path.join(JUNK, "slxnyfd"), name="Rubble", size=2048, crop=True),
    dict(id="phlvmjp2", folder=os.path.join(JUNK, "phlvmjp2"), name="SandPile", size=2048, crop=True),
    dict(id="skiubhzc", folder=os.path.join(JUNK, "skiubhzc"), name="RustStreaks", size=2048, crop=True),
    # Lot 20
    dict(id="shmjayh", folder=os.path.join(JUNK, "shmjayh"), name="Papers", size=1024, crop=True),
    dict(id="shnnqwh", folder=os.path.join(JUNK, "shnnqwh"), name="Trash", size=1024, crop=True),
    dict(id="sljljad", folder=os.path.join(JUNK, "sljljad"), name="WoodChips", size=1024, crop=True),
    dict(id="slxoadd", folder=os.path.join(JUNK, "slxoadd"), name="MudCables", size=2048, crop=True),
]

EXCLUDED = {
    "Modular Concrete Median": "raw version only (1 M triangles, 8K): would need a decimation first; the curbs of R4 are built",
    "Military Trenches Storage Crate Wood S 02": "raw version only (1 M triangles)",
    "xf3pbgi": "open steel cradle: its collision would either block the view through it or let bullets pass",
    "teufceuda, teraccgda, tewscfuda, ui1maewga, vktifj1ga, wdkmabe": "already in the project (Warehouse pack, same Megascans ids)",
    "Vehicule": "medieval wagon: out of the art direction",
    "Kitbash ZBrush .ztl": "not an Unreal format",
}
