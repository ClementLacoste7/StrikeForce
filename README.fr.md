# Strike Force

![Strike Force, une élimination au viseur holographique sur Dockside, de nuit sous la pluie](docs/Media/gif_dockside_visee.gif)

Un FPS militaire pour Windows, cinq contre cinq contre des bots, fait par une seule personne avec Unreal Engine 5.6 et un assistant de programmation par IA.

**[Jouer, sur itch.io](ITCH_URL)** (Windows, gratuit) · **[La vidéo de 50 secondes](https://youtu.be/3w6Sepseajw)**

| | |
|---|---|
| ![Quarry Outpost R4](docs/Media/images/01_r4_vue_d_ensemble.jpg) | ![Dockside de nuit](docs/Media/images/05_dockside_vue_d_ensemble.jpg) |
| ![Varnovo, un bot sur le drapeau A en Domination](docs/Media/images/10_varnovo_drapeau_a.jpg) | ![La MLR-46 au viseur sur Quarry Outpost R4](docs/Media/images/04_r4_mitrailleuse_visee.jpg) |

Chaque image et chaque GIF vient du jeu empaqueté, dans un vrai match contre neuf bots. Les vues à la première personne sont jouées par le joueur automatique du projet, les autres prises par des caméras de repérage pendant le match. L'interface du jeu est en français.

[English version](README.md)

## Le jeu

| | |
|---|---|
| **Trois cartes de match** | Quarry Outpost R4, une carrière devenue base logistique dans la poussière de fin d'après midi. Dockside, un terminal à conteneurs de nuit sous la pluie, ses grues, son cargo et ses éclairs. Varnovo, une ville inventée d'Europe de l'Est par un jour d'hiver couvert. Deux cartes plus anciennes restent dans le menu (Quarry Outpost et Industrial, le premier prototype) |
| **Six armes** | Fusil d'assaut FA-556, mitrailleuse légère MLR-46 (bande de 100 coups, rechargement en trois temps), pistolet mitrailleur MP7, fusil à pompe PA-12 (chargé cartouche par cartouche, un tir interrompt le rechargement), fusil de précision à verrou SR-S96, pistolet PS-9. Poignée, silencieux et viseur à point rouge. Trois classes |
| **Trois modes** | Match à mort, match à mort par équipe, Domination à trois drapeaux |
| **Des bots** | Quatre difficultés, organisés en escouades (rôles, annonces, tirs de suppression, contournements, voies de poussée). Ils ne voient que ce qui est devant eux, jamais à travers un mur, et leur visée ne devient jamais parfaite |
| **Séries et progression** | Drone d'observation, frappe aérienne, drone armé. Caméra de la mort rejouée par dessus l'épaule du tueur. 30 niveaux et des déblocages |
| **Menus** | Menu principal sur une scène 3D, choix de l'opérateur, armurerie avec aperçu 3D, préparation du match, introduction, écran de fin avec les statistiques du joueur, réglages des commandes (AZERTY ou QWERTY, touches modifiables), des graphismes et du son |
| **Performances** | Sur le PC de développement (Core i7-14700F, RTX 4060 8 Go, 16 Go, 1920 × 1080, neuf bots, vue la plus lourde de chaque carte, mesuré au lot 24), 82 à 86 images par seconde en ÉLEVÉ, 72 à 74 en ULTRA |

## Configuration du jeu empaqueté

Windows 10 ou 11 en 64 bits, une carte graphique DirectX 12 (testé seulement sur une NVIDIA RTX 4060 de 8 Go), 16 Go de mémoire, environ 2 Go sur le disque. Clavier et souris, les commandes de la manette existent mais ont été bien moins testées. L'exécutable n'est pas signé, Windows SmartScreen peut demander une confirmation au premier lancement.

## Comment il a été fait

L'auteur est programmeur mais débutant sur Unreal Engine. Le jeu s'est construit par « lots » successifs. Pour chaque lot l'auteur écrit un brief en phases numérotées avec des règles fixes, et l'assistant de programmation par IA (Claude Code, d'Anthropic) le mène seul pendant de longues sessions, C++ et Python, cartes construites par script, modèles faits par script dans Blender, sons synthétisés par script, paquets et rapports. Les règles de travail sont dans [docs/PROJECT_RULES.md](docs/PROJECT_RULES.md).

Rien n'est tenu pour acquis parce que ça compile. Chaque changement est vérifié dans le jeu en marche par des sondes Python qui pilotent de vrais matchs et lisent l'état du jeu, et par un joueur automatique écrit en C++ qui joue des matchs entiers dans le jeu empaqueté, note ce qui s'y passe et les filme image par image. Les rapports des lots dans `docs/` donnent, point par point, ce qui a été fait, comment cela a été vérifié et ce qui reste faible.

La méthode, ses outils et ses chiffres sont décrits en anglais dans [docs/METHOD.md](docs/METHOD.md).

Ce qui n'a pas été fait, sans détour. **Aucun son n'a été écouté** pendant les sessions de développement, le mixage, les armes et la pluie ont été jugés sur des mesures (niveaux, spectres, synchronisation avec l'image). **Personne n'a joué à la main** pendant les lots, l'équilibrage s'est réglé contre le joueur automatique, qui dit si un match a du rythme et reste serré, pas s'il est amusant. Une courte partie jouée par l'auteur a trouvé un défaut que les sondes n'avaient pas vu (la pluie de Dockside montait). **La mémoire monte pendant les longues sessions** du jeu empaqueté, peu d'un match à l'autre depuis un disque interne, nettement plus depuis un disque externe en USB. Rien de ce que le moteur compte ne s'accumule (objets, sons chargés, cache audio), la cause n'a pas été trouvée. Relancer le jeu après une longue session. Le jeu complet ne peut pas être reconstruit à partir de ce seul dépôt (voir plus bas). Ce dépôt tient en un seul commit, l'historique du développement (environ 150 commits au fil des lots) reste dans le dépôt privé.

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `Source/StrikeForce` | Le C++ du jeu, environ 60 000 lignes, armes, bots et escouades, modes de jeu, joueur automatique, caméra de la mort rejouée, interface construite en C++, son, réglages |
| `Tools/MapBuilders` | Les scripts Python qui construisent les cartes dans l'éditeur et les vérifient (escaliers, portes, fenêtres, lignes de vue, points des bots) |
| `Tools/AssetSetup` | Les scripts Python pour Blender et l'éditeur, modèles, textures, matériaux, sons et Blueprints réglés par le code |
| `Tools/Audio` | La synthèse des sons et l'analyse du mixage |
| `Tools/Tests` | Les sondes en jeu (un script de 55 parties), l'analyse du mouvement, les outils des médias |
| `Tools/Automation` | Les lanceurs PowerShell, éditeur, sondes, paquets, films, séries de matchs |
| `Tools/Publish` | Recensement des licences, crédits, carte de démonstration, test de fumée de ce dépôt |
| `docs` | Les rapports des lots et les documents de conception, le recensement des licences, les crédits |
| `Content` | Seulement les assets faits pour le projet (voir plus bas) |

## Le compiler soi même

**Ce que ce dépôt construit.** Il faut Unreal Engine 5.6.1 et Visual Studio 2022 avec la charge de travail « Développement de jeux en C++ ».

1. Cloner le dépôt (Git LFS n'est pas nécessaire).
2. Clic droit sur `StrikeForce.uproject`, « Generate Visual Studio project files », puis compiler `StrikeForceEditor` en Development, ou lancer
   ```
   "<UE_5.6>\Engine\Build\BatchFiles\Build.bat" StrikeForceEditor Win64 Development -Project="<dépôt>\StrikeForce.uproject" -WaitMutex
   ```
3. Ouvrir `StrikeForce.uproject`. L'éditeur s'ouvre sur `L_PublicDemo`, une cour faite seulement du contenu du projet et de celui du moteur, les armes, les accessoires, le drone, la bombe et l'avion de la frappe aérienne modélisés par script, sur des socles. Play donne une caméra libre.
4. La carte `MainMenu` tourne avec son menu, sa musique et son écran de crédits. Les cartes de match s'ouvrent, mais les maillages et les matériaux qui viennent des packs manquent, le moteur dessine à leur place son matériau en damier et le jeu prend son mode de jeu par défaut.
5. Au démarrage, le journal liste les packs absents en un seul avertissement (`LogStrikeForce Warning Content check`). Rien ne plante, `Tools/Publish/run_public_smoke.ps1` ouvre le projet dans l'éditeur, lance la carte de démonstration, le menu et un match rapide sans les packs, et a été passé sur ce dépôt avant sa publication.

**Ce qu'il ne contient pas.** Le dépôt porte le code et le contenu fait pour le projet, rien d'autre.

| Contenu | Où il va | D'où il vient |
|---|---|---|
| Gabarit First Person d'Epic (mannequins et leurs animations, commandes, Blueprints de la variante Shooter, Level Prototyping) | `Content/Characters/Mannequins`, `Content/Input`, `Content/Variant_Shooter`, `Content/FirstPerson`, `Content/LevelPrototyping` | Un nouveau projet First Person dans Unreal Engine 5.6 |
| Quixel Megascans, collection Warehouse et surfaces | `Content/Environment/Warehouse`, `Content/Environment/MegaScan` | Fab |
| Quarry Environment (FreshCan) | `Content/Environment/Quarry` | Fab |
| Animated German SMG FPS Gun Pack (Ironbelly Studios) | `Content/Weapons/SMG` | Fab |
| Fusil de précision SR-S96 (StormBringer) | `Content/Weapons/SR96` | Fab |
| Quantum Modular Character Free Sample (Quantum Assets) | `Content/QuantumCharacter` | Fab |
| FSB Operator | `Content/Characters/Operators/FSB` | Fab |
| Animations de l'Advanced Locomotion System V4 (Caleb Longmire) | `Content/AdvancedLocomotionV4`, `Content/Characters/Traversal` | Fab |
| GDC Game Audio Bundle (Sonniss) | `Content/Audio/*/Waves/SW_SON_*` | Sonniss |

Le projet a aussi modifié beaucoup d'assets du gabarit d'Epic (les Blueprints de la variante Shooter, les Blueprints d'animation des bras, les correspondances des commandes). Ils dérivent du contenu d'Epic, qui ne peut pas être redistribué en source, ils ne sont donc pas ici non plus. Avec les packs et un gabarit d'origine, le projet compile et s'ouvre, mais le jeu complet a besoin de ces assets modifiés. **Le jeu complet, c'est la version empaquetée.** `docs/LICENSES_AUDIT.md` liste chaque asset du projet privé avec sa catégorie et son origine.

## Crédits

Unreal Engine par Epic Games. Contenu des gabarits par Epic Games. Quixel Megascans. Quarry Environment par FreshCan. Animated German SMG FPS Gun Pack par Ironbelly Studios. SR-S96 par StormBringer. Quantum Modular Character par Quantum Assets. FSB Operator, de Fab. Advanced Locomotion System V4 par Caleb Longmire. GDC Game Audio Bundle par Sonniss. Police Roboto par Christian Robertson (Google), Apache License 2.0. Tout le reste (le code, les trois cartes, les bâtiments et le mobilier de Quarry Outpost R4 et de Varnovo, le PA-12, la MLR-46, le pistolet et les accessoires, le drone et l'avion, les textures, l'interface, les sons synthétisés et la musique du menu) a été fait pour le projet. Crédits complets dans [docs/CREDITS.md](docs/CREDITS.md), affichés aussi dans le jeu (CRÉDITS dans le menu principal).

## Licence

Le code et le contenu faits pour le projet sont sous licence MIT ([LICENSE](LICENSE)). Les fichiers source qui portent l'en-tête de copyright d'Epic Games viennent du gabarit First Person et restent sous le contrat de licence d'Unreal Engine, la police Roboto est sous Apache License 2.0, le détail est dans [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Les packs de tiers ne font pas partie de ce dépôt. Unreal® est une marque déposée d'Epic Games, Inc.
