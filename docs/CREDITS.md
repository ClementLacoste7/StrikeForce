# Strike Force, crédits et mentions légales

Strike Force, FPS militaire indépendant développé en solo avec Unreal Engine 5.6.

Ces mentions sont reprises telles quelles dans l'écran CRÉDITS du menu principal et dans le fichier `Content/Credits/CREDITS.txt` du dossier du jeu, tous deux faits à partir de ce document par `Tools/Publish/make_credits.py`. Le détail asset par asset, avec la catégorie de licence de chacun, est dans `Docs/LICENSES_AUDIT.md`.

## Moteur et police

| Ressource | Auteur ou éditeur | Licence |
| --- | --- | --- |
| Unreal Engine 5.6 | Epic Games | Contrat de licence Unreal Engine. Unreal® est une marque déposée d'Epic Games, Inc. |
| Police Roboto | Christian Robertson, Google | Apache License 2.0 |

## Contenu d'Epic Games

| Ressource | Auteur ou éditeur | Licence |
| --- | --- | --- |
| Template First Person (mannequins et leurs animations, pistolet, lance-grenades, Variant Shooter, Level Prototyping) | Epic Games | Contenu d'exemple Unreal Engine |
| Quixel Megascans, collection Warehouse et surfaces et objets des cartes | Quixel, Epic Games (Fab) | Licence Fab, Megascans |

## Packs Fab

| Ressource | Auteur ou éditeur | Licence |
| --- | --- | --- |
| Quarry Environment (Industrial Factory Area, Quarry Factory, Factory area), décor de Quarry Outpost | FreshCan | Licence Fab standard |
| Animated German SMG FPS Gun Pack, pistolet-mitrailleur MP7 | Ironbelly Studios Inc | Licence Fab standard |
| SR-S96, fusil de précision | StormBringer | Licence Fab standard |
| Quantum Modular Character Free Sample, tenues des opérateurs et fusil d'assaut FA-556 retouché dans l'éditeur | Quantum Assets | Licence Fab standard |
| FSB Operator, opérateur FSB (modèle glTF converti par Fab, rig Mixamo) | Vendeur Fab, nom à reporter depuis la bibliothèque Fab du propriétaire du projet | Licence de la page Fab du modèle |
| Advanced Locomotion System V4, animations de franchissement et d'accroupissement retargetées | Caleb Longmire (LongmireLocomotion) | Licence Fab standard |

## Sons

| Ressource | Auteur ou éditeur | Licence |
| --- | --- | --- |
| GDC 2026 Game Audio Bundle, ambiances, pas sur gravier, impacts, sons d'interface et chutes de chargeurs | Sonniss | Licence Sonniss GDC, libre de droits, usage commercial |
| Tirs, manipulations, pas, impacts, interface, fins de manche et ambiance de pièce (Lot 25), à la place des sons exportés du Lyra Starter Game et des trois tirs d'origine inconnue | Fait maison, synthétisés par script (`Tools/Audio/synth_lot25_sounds.py`) | Propriété du projet |
| Tirs, pompe, cartouches, boîte, bande et levier du PA-12 et de la MLR-46 (Lot 24) | Fait maison, synthétisés par script (`Tools/Audio/synth_lot24_weapons.py`) | Propriété du projet |
| Signaux radio de l'annonceur (Lot 25), un motif de tonalités par message, le texte du message à l'écran | Fait maison, synthétisés par script (`Tools/Audio/synth_lot25_sounds.py`) | Propriété du projet |
| Musique du menu (Lot 25), boucle d'ambiance militaire de 72 secondes | Fait maison, synthétisée par script (`Tools/Audio/synth_lot25_sounds.py`) | Propriété du projet |

## Fait pour le projet

| Ressource | Auteur ou éditeur | Licence |
| --- | --- | --- |
| Pièces de la ville de Varnovo (Lot 24), berline et son épave, portes de garage, kiosque, abribus, monument, banc, arbres nus, tas de neige, aire de jeux, benne, clôture, panneau de rue, balcon et meubles d'appartement | Fait maison, modélisées par script Blender (`Tools/AssetSetup/blender_lot24_town.py`) | Propriété du projet |
| Textures de Varnovo (Lot 24), neige sale, neige fondue, boue, pavés, façade à fenêtres et enseignes des boutiques | Fait maison, générées par script (`Tools/AssetSetup/make_lot24_town_textures.py`), enseignes écrites avec la police Roboto | Propriété du projet, police sous Apache License 2.0 |
| Matériaux de Varnovo (Lot 24), peintures des voitures, bronze, bois verni, tissus, tas de neige et verre des voitures | Instances du matériau maître du pack Warehouse, sur ses textures ou sur les textures faites maison | Licence Fab, Megascans pour le maître et ses textures |
| Kit de bâtiments de Quarry Outpost R4 (murs, fenêtres, escaliers, mobilier de bureau), repris par Varnovo | Fait maison (Lots 19 à 23) | Propriété du projet |
| Toile des drapeaux de Domination (Lot 24), lettres des zones, ourlets, coutures, salissures et plis | Fait maison, générées par script (`Tools/AssetSetup/make_lot24_flag_textures.py`), lettres écrites avec la police Roboto Black | Propriété du projet, police sous Apache License 2.0 |
| Fusil à pompe PA-12 et mitrailleuse légère MLR-46 (Lot 24), pièces séparées, cartouche de calibre 12, boîte et bande | Fait maison, modélisés par script Blender (`Tools/AssetSetup/blender_lot24_weapons.py`) | Propriété du projet |
| Textures et icônes du HUD des deux armes (Lot 24) | Fait maison, cuites dans Blender puis composées par script (`Tools/AssetSetup/make_lot24_weapon_textures.py`) | Propriété du projet |
| Balle du projectile (Lot 25), à la place de la cartouche 9mm Luger d'origine inconnue | Fait maison, construite par Geometry Script (`Tools/AssetSetup/setup_lot25_assets.py`) | Propriété du projet |
| Code C++, cartes construites par script, matériaux, interface, emblème, données de jeu, sondes et joueur automatique | Fait maison | Propriété du projet |

## Retiré du jeu distribué

L'AK-47, l'AKS-74, l'opérateur SWAT, la cartouche 9mm Luger, l'image de fond du menu du Lot 14, la musique du menu du Lot 14, les trois tirs du Lot 17 et les répliques de l'annonceur en synthèse vocale de Windows sont d'origine inconnue ou de droit d'usage non vérifié. Ils restent dans le dépôt privé pour mémoire mais n'entrent plus dans le jeu empaqueté (étiquette `PAL_SF_Excluded`, règle de cuisson NeverCook) ni dans le dépôt public.
