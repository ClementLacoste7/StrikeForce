"""
Strike Force - licence audit of every asset of Content/ and every file tracked by Git.

    python Tools/Publish/audit_licenses.py            writes Docs/LICENSES_AUDIT.md and Docs/licenses/*.csv
    python Tools/Publish/audit_licenses.py --summary  prints the count per category, folder and origin

Each file gets one of four categories:
  1  made for the project (scripts of the repository, Blender models, generated textures, synthesized sounds,
     maps built by the builders, project Blueprints, data and code). Publishable in source.
  2  content of the Epic Games templates (First Person, Shooter, Horror, Level Prototyping) and what was copied
     or derived from it. Usable in the packaged game, kept out of the public repository.
  3  Fab and Megascans packs and other licensed third party content (Sonniss GDC bundle), and what was derived
     from them. Usable in the packaged game, never published in source.
  4  unknown or doubtful origin. Replaced or removed before any distribution.

The first commit that added a file tells which lot brought it. The rules are ordered, the first that matches wins.
"""
import collections
import csv
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEMPLATE_COMMIT = "15fb76d"

FAB = "Licence Fab standard, usage dans un projet, pas de redistribution en source"
PACK = {
    "als": ("Advanced Locomotion System V4", "Caleb Longmire (Fab)", FAB),
    "quantum": ("Quantum Modular Character (Free Sample)", "Quantum Assets (Fab)", FAB),
    "quarry": ("Quarry Environment", "FreshCan (Fab)", FAB),
    "warehouse": ("Megascans, collection Warehouse", "Quixel / Epic Games (Fab)", "Licence Fab / Megascans, usage dans un projet Unreal, pas de redistribution en source"),
    "megascans": ("Megascans", "Quixel / Epic Games (Fab)", "Licence Fab / Megascans, usage dans un projet Unreal, pas de redistribution en source"),
    "smg": ("German SMG", "Ironbelly Studios (Fab)", FAB),
    "sr96": ("SR-S96", "StormBringer (Fab)", FAB),
    "fsb": ("FSB Operator", "vendeur Fab", FAB),
    "sonniss": ("GDC 2026 Game Audio Bundle", "Sonniss", "Licence Sonniss GDC, usage commercial dans un jeu, pas de redistribution des sons"),
}
EPIC = "Contrat de licence du contenu Epic, pas de distribution en source à des tiers"
TEMPLATE = ("Gabarits First Person, Shooter, Horror et Level Prototyping", "Epic Games", EPIC)
DERIVED_TEMPLATE = ("Copie ou dérivé d'un asset des gabarits", "Epic Games, modifié par le projet", EPIC)
LYRA = ("Onde exportée du Lyra Starter Game", "Epic Games", "Contenu d'exemple Epic, classé douteux par le projet, à remplacer")
UNKNOWN = "Inconnue, à remplacer ou retirer"
OWN = "Propriété du projet"


def rule(p, first):
    """(category, what, source, licence) of one asset path relative to Content/."""
    # 4, unknown or doubtful origin
    if p.startswith("Audio/Announcer/SW_SF_VO_"):
        return 4, "Réplique de l'annonceur (Lot 21)", "Synthèse vocale de Windows, voix Microsoft Hortense", "Droit d'usage dans un jeu distribué non vérifié"
    if p.startswith("Audio/Music/MusiqueMenu2"):
        return 4, "Musique du menu (Lot 14)", "Fichier fourni, auteur inconnu", UNKNOWN
    if re.search(r"/SW_(Weapons|Lyra|sfx|SFX)_", p):
        return (4,) + LYRA
    if p.startswith(("Weapons/AK47/", "Weapons/AKS/")):
        if "/Audio/SW_" in p:
            return 4, "Tir de l'arme (Lot 17)", "Sound_AK47.mp3 ou Sound_AKS.wav fournis, auteur inconnu", UNKNOWN
        if "/Audio/" in p:
            return 1, "Cue du tir (Lot 17), joue une onde douteuse", "Fait pour le projet", OWN
        return 4, "Modèle et textures de l'arme (Lot 17)", "FBX fourni, auteur inconnu", UNKNOWN
    if p.startswith("Weapons/SR96/Audio/SW_SF_SR96_Fire"):
        return 4, "Tir du SR96 (Lot 17)", "Sniper_Sound.wav fourni, auteur inconnu", UNKNOWN
    if p.startswith("Characters/Operators/SWAT/"):
        return 4, "Opérateur SWAT (Lot 17)", "FBX fourni, auteur inconnu", UNKNOWN
    if p.startswith("Weapons/Shared/Projectile/SM_SF_Bullet."):
        return 1, "Balle du projectile faite par Geometry Script (Lot 25)", "Tools/AssetSetup/setup_lot25_assets.py", OWN
    if p.startswith("Weapons/Shared/Projectile/") and "Tracer" not in p:
        return 4, "Cartouche 9mm Luger (Lot 16)", "FBX fourni, auteur inconnu", UNKNOWN
    if p.startswith("UI/Menu/ImageDeFondMenuPrincipal"):
        return 4, "Image de fond du menu (Lot 14)", "Image fournie, auteur inconnu", UNKNOWN
    if re.search(r"UI/Textures/Weapons/T_UI_Weapon_(AK47|AKS)\.", p):
        return 4, "Silhouette d'une arme d'origine inconnue", "Tools/AssetSetup/ui_art, tirée du modèle", UNKNOWN

    # 3, licensed packs and what was derived from them
    if p.startswith("AdvancedLocomotionV4/"):
        return (3,) + PACK["als"]
    if p.startswith(("QuantumCharacter/", "__ExternalActors__/QuantumCharacter", "__ExternalObjects__/QuantumCharacter")):
        return (3,) + PACK["quantum"]
    if p.startswith("Environment/Quarry/"):
        return (3,) + PACK["quarry"]
    if p.startswith("Environment/Warehouse/"):
        return (3,) + PACK["warehouse"]
    if p.startswith("Environment/MegaScan/"):
        return (3,) + PACK["megascans"]
    if p.startswith(("Weapons/SMG/Pack/", "Weapons/SMG/Animations/")):
        return (3,) + PACK["smg"]
    if p.startswith(("Weapons/SR96/Pack/", "Weapons/SR96/Animations/")):
        return (3,) + PACK["sr96"]
    if p.startswith("Characters/Operators/FSB/"):
        return (3,) + PACK["fsb"]
    if "/SW_SON_" in p:
        return (3,) + PACK["sonniss"]
    if p.startswith("Audio/UI/Waves/SW_SF_UI_Headshot."):
        return 3, "Copie d'un son Sonniss, le tintement métallique (Lot 16)", "GDC Game Audio Bundle, Sonniss", PACK["sonniss"][2]
    if p.startswith("Characters/Traversal/A_"):
        return 3, "Animation de mantle ou d'accroupissement retargetée", "Advanced Locomotion System V4, Caleb Longmire (Fab)", FAB
    if p.startswith("Weapons/Rifle/Meshes/SM_SF_Rifle_M4"):
        return 3, "Fusil d'assaut, fusil du pack Quantum édité dans l'éditeur (Lots 22 et 23)", "Quantum Modular Character (Fab)", FAB
    if re.search(r"UI/Textures/Weapons/T_UI_Weapon_(SMG|SR96)\.", p):
        return 3, "Silhouette tirée du modèle d'un pack", "Tools/AssetSetup/ui_art sur le modèle du pack", FAB

    # 2, Epic templates
    if first == TEMPLATE_COMMIT:
        return (2,) + TEMPLATE
    if re.search(r"UI/Textures/Weapons/T_UI_Weapon_(Rifle|GrenadeLauncher)\.", p):
        return 2, "Silhouette tirée d'un modèle des gabarits", "Tools/AssetSetup/ui_art sur le modèle du gabarit", EPIC
    if p.startswith(("Characters/Mannequins/", "FirstPerson/", "LevelPrototyping/", "Input/", "Variant_Horror/",
                     "__ExternalActors__/", "__ExternalObjects__/", "Weapons/GrenadeLauncher/")):
        return (2,) + DERIVED_TEMPLATE
    if p.startswith("Variant_Shooter/") and not p.startswith("Variant_Shooter/Data/DA_SF_"):
        return (2,) + DERIVED_TEMPLATE
    if re.search(r"Weapons/(LMG|Shotgun)/Meshes/SKM_SF_\w+_Rig\.", p):
        # copies of the skeletal mesh of the template rifle, with their own sockets (setup_lot24_weapons.py)
        return (2,) + DERIVED_TEMPLATE
    if p.startswith("Weapons/Rifle/") and "/SM_SF_" not in p and "MI_SF_" not in p:
        return (2,) + DERIVED_TEMPLATE

    # 1, made for the project
    if first is None:
        return 1, "Essai raté non suivi par Git (Lot 23), hors dépôt", "Éditeur", OWN
    if p.startswith("Maps/"):
        return 1, "Carte construite par les builders du dépôt, référence des assets des packs", "Tools/MapBuilders", OWN
    if p.startswith("UI/Fonts/"):
        return 1, "Police Roboto", "Christian Robertson / Google", "Apache License 2.0"
    if re.search(r"/SW_SF_|/SW_Impact_|/SW_Weapon_", p):
        return 1, "Son synthétisé par script", "Tools/Audio", OWN
    if p.startswith("UI/Menu/T_UI_Map_") or p.startswith("UI/Textures/Branding/T_UI_MainMenu_Background"):
        return 1, "Capture du jeu", "Sondes et caméras de repérage", OWN
    if p.startswith("Weapons/Pistol/") or p.startswith("Weapons/Shared/Streaks/") or p.startswith("Weapons/Shared/Attachments/"):
        return 1, "Modèle fait par script Blender", "Tools/AssetSetup/blender_lot22_*.py", OWN
    if p.startswith(("Weapons/LMG/", "Weapons/Shotgun/", "Environment/Town/")):
        return 1, "Modèle, texture ou son fait par script", "Tools/AssetSetup/blender_lot24_*.py, make_lot24_*.py, Tools/Audio", OWN
    if p.startswith("Environment/R4Kit/") or p.startswith("Environment/Dock/"):
        return 1, "Kit de bâtiments, textures et matériaux faits par script", "Tools/AssetSetup/blender_lot19_kit.py à blender_lot23_kit.py, make_lot2x_textures.py", OWN
    return 1, "Fait pour le projet (matériau, cue, mix, Blueprint, données)", "Éditeur et scripts de Tools/", OWN


def rule_file(p):
    """(category, what, source, licence, public) of one tracked file outside Content/."""
    name = os.path.basename(p)
    if p == "Tools/AssetSetup/data/menu/ImageDeFondMenuPrincipal.png":
        return 4, "Image de fond du menu", "Image fournie, auteur inconnu", UNKNOWN, "non"
    if p.startswith("Tools/AssetSetup/data/projectile/"):
        return 4, "Modèle et textures de la cartouche 9mm Luger", "Fichiers fournis, auteur inconnu", UNKNOWN, "non"
    if re.search(r"data/ui/T_UI_Weapon_(AK47|AKS)\.png$", p):
        return 4, "Silhouette d'une arme d'origine inconnue", "Tools/AssetSetup/ui_art", UNKNOWN, "non"
    if re.search(r"data/ui/T_UI_Weapon_(SMG|SR96)\.png$", p):
        return 3, "Silhouette tirée du modèle d'un pack", "Tools/AssetSetup/ui_art", FAB, "non"
    if re.search(r"data/ui/T_UI_Weapon_(Rifle|GrenadeLauncher)\.png$", p):
        return 2, "Silhouette tirée d'un modèle des gabarits", "Tools/AssetSetup/ui_art", EPIC, "non"
    if p == "Tools/MapBuilders/data/quarry_base_height.json":
        return 3, "Hauteurs du sol tirées du maillage SM_Base_Quarry du pack", "Quarry Environment (Fab)", FAB, "non"
    if p == "Tools/AssetSetup/data/fp_pistol_reload_source.json":
        return 2, "Poses tirées d'une animation du gabarit", "Epic Games", EPIC, "non"
    if p.startswith("Docs/Media/") and p.endswith(".mp4"):
        return 1, "Vidéo du jeu, son avec des ondes de la catégorie 4 avant le Lot 25", "Tools/Automation/film_match.ps1", OWN, "non, vidéo"
    if p == "Tools/Publish/make_public_repo.py":
        return 1, "Outil qui fait le dépôt public à partir du dépôt privé (liste des motifs cherchés)", "Projet", OWN, "non, outil du dépôt privé"
    if p.startswith("Docs/A_FAIRE_PAR_"):
        return 1, "Étapes de publication laissées à l'auteur (comptes, commandes à lancer)", "Projet", OWN, "non, étapes privées de l'auteur"
    if p.startswith("Tools/Publish/package/"):
        return 1, "Textes du zip du jeu et de la page itch.io", "Projet", OWN, "non, ils vont dans le zip et sur la page du jeu"
    if p == "PROJECT_RULES.md":
        return 1, "Règles de travail du projet", "Projet", OWN, "oui, sous docs/PROJECT_RULES.md"
    if p.startswith("Source/"):
        return 1, "Code C++ du jeu (en-tête Epic sur les fichiers venus du gabarit)", "Projet, à partir du gabarit First Person", "MIT pour le code du projet, contrat d'Epic pour ce qui vient du gabarit", "oui"
    if p.startswith("Config/DefaultEditor"):
        return 1, "Réglages de l'éditeur", "Projet", OWN, "non, réglages locaux"
    if p.startswith(("Config/", "StrikeForce.uproject", ".gitattributes", ".gitignore", ".vsconfig")):
        return 1, "Configuration du projet", "Projet", OWN, "oui"
    if p.startswith("Tools/"):
        return 1, "Script ou donnée générée par script", "Projet", OWN, "oui"
    if p.startswith("Docs/") and re.search(r"\.(png|jpg|gif)$", p, re.I):
        return 1, "Capture du jeu", "Sondes et films du jeu", OWN, "oui"
    if p.startswith("Docs/"):
        return 1, "Documentation et rapports de lots", "Projet", OWN, "oui"
    return 1, "Fichier du projet", "Projet", OWN, "oui"


def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def first_commits():
    out = git("log", "--diff-filter=A", "--no-renames", "--name-only", "--format=@@%h", "HEAD")
    first, commit = {}, None
    for line in out.splitlines():
        if line.startswith("@@"):
            commit = line[2:]
        elif line.strip():
            first[line.strip()] = commit  # newest first, the last write is the oldest commit
    return first


def lot_labels():
    labels, seen = {}, set()
    for branch, label in [("main", "Lots 1 à 10"), ("lot20", "Lot 20"), ("lot21", "Lot 21"), ("lot22", "Lot 22"),
                          ("lot23", "Lot 23"), ("lot24", "Lot 24"), ("HEAD", "Lot 25")]:
        for h in git("rev-list", "--abbrev-commit", branch).split():
            if h not in seen:
                labels[h] = label
                seen.add(h)
    labels[TEMPLATE_COMMIT] = "création du projet"
    labels[git("rev-parse", "--short", "0a04ede").strip()] = "Lots 11 à 19"
    return labels


WITHDRAWN_ONLY = re.compile(r"(^|[/_])(AK47|AKS|SWAT)([/_.]|$)")
PUBLIC = {1: "oui", 2: "non, gabarit Epic", 3: "non, pack sous licence", 4: "non, retiré ou remplacé"}
TITLES = {1: "Catégorie 1, fait pour le projet", 2: "Catégorie 2, contenu des gabarits d'Epic",
          3: "Catégorie 3, packs Fab et Megascans et autres contenus sous licence", 4: "Catégorie 4, origine inconnue ou douteuse"}


def collect():
    first, labels = first_commits(), lot_labels()
    assets = []
    for dirpath, _, files in os.walk(os.path.join(ROOT, "Content")):
        for f in files:
            if not f.endswith((".uasset", ".umap")):
                continue
            full = os.path.join(dirpath, f)
            rel = os.path.relpath(full, os.path.join(ROOT, "Content")).replace("\\", "/")
            c = first.get("Content/" + rel)
            cat, what, source, licence = rule(rel, c)
            public = PUBLIC[cat] if c else "non, non suivi"
            if public == "oui" and WITHDRAWN_ONLY.search(rel):
                # made for the project, but only for a withdrawn weapon or skin (its cues, its retarget rig)
                public = "non, sert seulement un contenu retiré"
            assets.append({"path": "Content/" + rel, "category": cat, "what": what, "source": source, "licence": licence,
                           "lot": labels.get(c, "?") if c else "non suivi par Git", "public": public,
                           "size_kb": round(os.path.getsize(full) / 1024)})
    assets.sort(key=lambda r: (r["category"], r["path"]))
    others = []
    for p in git("ls-files").splitlines():
        if p.startswith("Content/") or not p.strip():
            continue
        cat, what, source, licence, public = rule_file(p)
        others.append({"path": p, "category": cat, "what": what, "source": source, "licence": licence,
                       "lot": labels.get(first.get(p), "?"), "public": public})
    others.sort(key=lambda r: (r["category"], r["path"]))
    return assets, others


def folder_of(path, depth):
    parts = path.split("/")
    return "/".join(parts[:min(depth, len(parts) - 1)]) or path


def write_doc(assets, others):
    out = []
    w = out.append
    w("# Recensement des licences")
    w("")
    w("Ce document classe chaque asset de `Content/` et chaque fichier suivi par Git dans une des quatre catégories du Lot 25, avec sa source. "
      "Il est produit par `python Tools/Publish/audit_licenses.py`, qui écrit aussi la liste complète en CSV dans `Docs/licenses/assets.csv` "
      "et `Docs/licenses/files.csv`. Le lot d'origine est celui du premier commit qui a ajouté le fichier.")
    w("")
    w("Les quatre catégories et leur règle de publication.")
    w("")
    w("| Catégorie | Contenu | Jeu empaqueté | Dépôt public |")
    w("|---|---|---|---|")
    w("| 1 | fait pour le projet, par les scripts du dépôt, Blender, les builders de cartes, l'éditeur | oui | oui |")
    w("| 2 | contenu des gabarits d'Epic (First Person, Shooter, Horror, Level Prototyping) et ses copies | oui | non |")
    w("| 3 | packs Fab et Megascans, sons Sonniss, et ce qui en est tiré | oui | non |")
    w("| 4 | origine inconnue ou douteuse | non, remplacé ou retiré au Lot 25 | non |")
    w("")
    w("## Règles de licence retenues")
    w("")
    w("**Gabarits d'Epic.** Le contrat de licence du contenu Epic autorise l'usage du contenu dans un projet et sa distribution dans un produit "
      "empaqueté, mais pas sa distribution en format source à des tiers. Le contrat du moteur réserve le contenu en source aux autres titulaires "
      "de la licence. Décision prudente, aucun asset des gabarits ni aucune copie modifiée n'entre dans le dépôt public. Ils restent dans le jeu "
      "empaqueté. Qui compile le projet public les retrouve en créant un projet First Person dans Unreal Engine 5.6. Le code C++ venu du gabarit "
      "est publié avec son en-tête Epic, parce que le projet ne compile pas sans lui et qu'il a été réécrit en grande partie. La licence MIT "
      "du dépôt public ne couvre que le code écrit pour le projet.")
    w("")
    w("**Packs Fab et Megascans.** La licence standard de Fab permet d'utiliser le contenu acheté dans un projet et de le distribuer dans un "
      "produit compilé, jamais en source. Les maillages, textures, animations et sons des packs, et ce qui en est tiré (animations retargetées, "
      "fusil d'assaut édité, silhouettes du HUD tirées des modèles, hauteurs du sol de la carrière), restent hors du dépôt public. Les assets du "
      "projet qui pointent vers un pack (instances de matériaux, cartes, Blueprints) sont publiables, ils ne contiennent que la référence.")
    w("")
    w("**Sons Sonniss.** La licence du GDC 2026 Game Audio Bundle permet l'usage commercial dans un jeu sans attribution, mais interdit de "
      "redistribuer les sons. Ils sont traités comme un pack.")
    w("")
    w("**Origine inconnue ou douteuse.** Les fichiers fournis sans auteur connu (trois tirs, musique du menu, modèles AK47, AKS, opérateur SWAT, "
      "cartouche 9mm Luger, image de fond du menu), la voix de l'annonceur faite avec la synthèse vocale de Windows et les ondes exportées du "
      "Lyra Starter Game sortent du jeu distribué. Les sons sont remplacés par des sons synthétisés par script au Lot 25 "
      "(`Tools/Audio/synth_lot25_sounds.py`, échangés en place dans les cues par `Tools/AssetSetup/setup_lot25_assets.py`), l'annonceur devient "
      "un signal radio avec le texte à l'écran, les modèles sont retirés du jeu distribué (l'AK47, l'AKS et l'opérateur SWAT ne sont plus "
      "proposés, la balle est refaite par Geometry Script). Les fichiers restent dans le dépôt privé, ni déplacés ni supprimés. L'étiquette "
      "`/Game/Publish/PAL_SF_Excluded` leur donne la règle de cuisson NeverCook, à eux et aux assets qui ne servent qu'eux (rigs et bras du SWAT, "
      "Blueprints et cues des deux AK), et le cuiseur les laisse hors du paquet même dans les dossiers toujours cuits.")
    w("")
    w("## Résumé")
    w("")
    count = collections.Counter(r["category"] for r in assets)
    size = collections.Counter()
    for r in assets:
        size[r["category"]] += r["size_kb"]
    w("| Catégorie | Assets de Content | Taille | Fichiers hors Content |")
    w("|---|---|---|---|")
    ocount = collections.Counter(r["category"] for r in others)
    for c in (1, 2, 3, 4):
        w("| %d | %d | %.0f Mo | %d |" % (c, count[c], size[c] / 1024, ocount[c]))
    w("| total | %d | %.0f Mo | %d |" % (len(assets), sum(size.values()) / 1024, len(others)))
    w("")
    for c in (1, 2, 3, 4):
        rows = [r for r in assets if r["category"] == c]
        w("## " + TITLES[c])
        w("")
        groups = collections.OrderedDict()
        for r in rows:
            key = (folder_of(r["path"], 3), r["what"], r["source"], r["licence"])
            groups.setdefault(key, []).append(r)
        w("Par dossier.")
        w("")
        w("| Dossier | Assets | Contenu | Source | Licence | Lots |")
        w("|---|---|---|---|---|---|")
        for (folder, what, source, licence), items in groups.items():
            lots = ", ".join(sorted(set(i["lot"] for i in items)))
            w("| `%s` | %d | %s | %s | %s | %s |" % (folder, len(items), what, source, licence, lots))
        w("")
        w("<details><summary>Les %d assets de la catégorie %d</summary>" % (len(rows), c))
        w("")
        w("| Chemin | Contenu | Lot |")
        w("|---|---|---|")
        for r in rows:
            w("| `%s` | %s | %s |" % (r["path"], r["what"], r["lot"]))
        w("")
        w("</details>")
        w("")
    w("## Fichiers suivis hors de Content")
    w("")
    w("| Dossier | Fichiers | Catégorie | Contenu | Dépôt public |")
    w("|---|---|---|---|---|")
    groups = collections.OrderedDict()
    for r in others:
        key = (folder_of(r["path"], 2), r["category"], r["what"], r["public"])
        groups.setdefault(key, []).append(r)
    for (folder, c, what, public), items in groups.items():
        w("| `%s` | %d | %d | %s | %s |" % (folder, len(items), c, what, public))
    w("")
    w("<details><summary>Les %d fichiers suivis hors de Content</summary>" % len(others))
    w("")
    w("| Chemin | Catégorie | Dépôt public |")
    w("|---|---|---|")
    for r in others:
        w("| `%s` | %d | %s |" % (r["path"], r["category"], r["public"]))
    w("")
    w("</details>")
    w("")
    return "\n".join(out)


def main():
    assets, others = collect()
    if "--summary" in sys.argv:
        groups = collections.Counter((r["category"], folder_of(r["path"], 3), r["what"][:60], r["lot"]) for r in assets)
        for k, n in sorted(groups.items()):
            print(n, *k, sep=" | ")
        print(collections.Counter(r["category"] for r in assets), collections.Counter(r["category"] for r in others))
        return
    os.makedirs(os.path.join(ROOT, "Docs", "licenses"), exist_ok=True)
    for name, rows in (("assets.csv", assets), ("files.csv", others)):
        with open(os.path.join(ROOT, "Docs", "licenses", name), "w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            wr.writeheader()
            wr.writerows(rows)
    with open(os.path.join(ROOT, "Docs", "LICENSES_AUDIT.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(write_doc(assets, others))
    print(len(assets), "assets", dict(collections.Counter(r["category"] for r in assets)), len(others), "files",
          dict(collections.Counter(r["category"] for r in others)))


if __name__ == "__main__":
    main()
