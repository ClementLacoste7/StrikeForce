"""
Lot 9: catalogue of the Sonniss GDC 2026 Game Audio Bundle archives, and extraction of the files Strike Force uses.
Everything stays outside the repository (license: no redistribution of the raw sounds, see Docs/Audio.md).
    python Tools/Audio/catalog_sonniss.py <folder of the zips> <catalogue.csv> [--extract]
Reads only the WAV headers inside the zips (format, duration, rate, channels); nothing is decompressed for the
catalogue. --extract copies the files listed in Tools/Audio/sound_sources.py to <folder of the zips>/Sonniss_2026/Extracted.
Planned use: the prepared name and family of sound_sources.py, or why a file was set aside.
"""
import csv
import glob
import os
import shutil
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sound_sources import FILES, SONNISS  # noqa: E402

# Files extracted then set aside, with the reason (technical analysis)
REJECTED = {
    "AMBSubn_Electricity Hum, Lightbulb,  Coil Pickup 01_344 Audio_East Coast America.wav":
        "écarté : 99,6 % de l'énergie au-dessus de 20 kHz, presque rien d'audible une fois ramené à 48 kHz",
    "WOODImpt_Hit Blood Spill Splat Wood Impact Light Hit Squelch Small Thump 03_ESM_TDG.wav":
        "candidat impact bois non utilisé : composante « squelch » (éclaboussure) d'après le nom ; WEAPBlnt retenu à la place",
    "EQUISprt_Climbing Gear, Flicking Carabiner On Rope_344 Audio_Climbing Gear Foley Vol 1.wav":
        "candidat bruit d'équipement non utilisé (bruit d'équipement retiré du jeu au Lot 9.2)",
}

# UCS categories (first letters of the CatID at the start of the file names)
UCS = {
    "AERO": "Aéronefs", "AIR": "Air", "AMB": "Ambiance", "ANML": "Animaux", "BOAT": "Bateaux", "BELL": "Cloches",
    "CERM": "Céramique", "CHEM": "Chimie", "CLOTH": "Tissu", "COMP": "Informatique", "CRWD": "Foule", "DEST": "Destruction",
    "DOOR": "Portes", "DSGN": "Design sonore", "ELEC": "Électricité", "EQUI": "Équipement", "EXPL": "Explosions",
    "FIRE": "Feu", "FOLY": "Foley", "FOOT": "Pas", "GEAR": "Mécanismes", "GLAS": "Verre", "GORE": "Gore", "GUNS": "Armes à feu",
    "HORR": "Horreur", "HUM": "Bourdonnements", "IMPT": "Impacts", "LIQ": "Liquides", "MACH": "Machines", "MAGC": "Magie",
    "MECH": "Mécanique", "METL": "Métal", "MOTR": "Moteurs", "MUSC": "Musique", "NATR": "Nature", "OBJ": "Objets",
    "PAPR": "Papier", "PLAS": "Plastique", "RAIN": "Pluie", "ROCK": "Roche", "ROBO": "Robots", "SCFI": "Science-fiction",
    "SPRT": "Sport", "SWSH": "Passages d'air", "TOOL": "Outils", "TOON": "Cartoon", "TRAN": "Transports", "UI": "Interface",
    "USER": "Divers", "VEH": "Véhicules", "VOX": "Voix", "WATR": "Eau", "WEAP": "Armes", "WIND": "Vent", "WOOD": "Bois",
}


def category(name):
    cat_id = name.split("_", 1)[0] if "_" in name else ""
    for length in (5, 4, 3, 2):
        if cat_id[:length].upper() in UCS and cat_id[:length].isupper():
            return "%s (%s)" % (UCS[cat_id[:length].upper()], cat_id)
    return "non classé"


def header(z, info):
    """Channels, rate, bits and duration from the start of the file inside the zip"""
    with z.open(info) as f:
        head = f.read(65536)
    if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
        return None
    pos, fmt, data = 12, None, None
    while pos + 8 <= len(head):
        cid, size = head[pos:pos + 4], struct.unpack("<I", head[pos + 4:pos + 8])[0]
        if cid == b"fmt ":
            fmt = struct.unpack("<HHIIHH", head[pos + 8:pos + 24])
        elif cid == b"data":
            data = size
            break
        pos += 8 + size + (size & 1)
    if not fmt:
        return None
    _, channels, rate, byte_rate, _, bits = fmt
    if data is None:
        data = info.file_size - pos
    return channels, rate, bits, data / float(byte_rate) if byte_rate else 0.0


def main():
    root, out = sys.argv[1], sys.argv[2]
    extract = "--extract" in sys.argv
    uses = {}
    for f in FILES:
        if f["root"] == SONNISS:
            uses.setdefault(f["source"], []).append("%s (%s)" % (f["name"], f["family"]))
    rows, found = [], set()
    for path in sorted(glob.glob(os.path.join(root, "Sonniss.com-GDC2026-GameAudioBundle*of5.zip"))):
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                name = os.path.basename(info.filename)
                folder = info.filename.split("/")[0] if "/" in info.filename else ""
                supplier, _, library = folder.partition(" - ")
                h = header(z, info) if name.lower().endswith(".wav") else None
                if name in uses:
                    use, status = " ; ".join(uses[name]), "retenu"
                elif name in REJECTED:
                    use, status = REJECTED[name], "extrait puis écarté"
                else:
                    use, status = "", "non retenu"
                rows.append({
                    "nom_original": name, "archive": os.path.basename(path), "bibliotheque": library or folder, "editeur": supplier,
                    "format": ("WAV %d bits" % h[2]) if h else os.path.splitext(name)[1].lstrip(".").upper(),
                    "duree_s": "%.2f" % h[3] if h else "", "frequence_hz": h[1] if h else "", "canaux": h[0] if h else "",
                    "taille_mo": "%.1f" % (info.file_size / 1e6), "categorie": category(name), "statut": status, "utilisation_prevue": use})
                if extract and (name in uses or name in REJECTED):
                    os.makedirs(SONNISS, exist_ok=True)
                    with z.open(info) as src, open(os.path.join(SONNISS, name), "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    found.add(name)
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    kept = [r for r in rows if r["statut"] == "retenu"]
    print("%d fichiers catalogués (%d WAV, %.0f Mo) ; %d retenus (%.1f Mo)" % (
        len(rows), sum(1 for r in rows if r["format"].startswith("WAV")), sum(float(r["taille_mo"]) for r in rows),
        len(kept), sum(float(r["taille_mo"]) for r in kept)))
    missing = sorted(set(uses) - {r["nom_original"] for r in rows})
    if missing:
        print("ABSENTS des archives :", missing)
    if extract:
        print("%d fichiers extraits dans %s" % (len(found), SONNISS))


if __name__ == "__main__":
    main()
