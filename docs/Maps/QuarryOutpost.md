# Map Quarry Outpost

Map principale de Strike Force depuis le Lot 18 (créée au Lot 15) : une ancienne carrière reconvertie en base logistique. On y trouve une fosse à gradins, une usine de traitement, une cour logistique avec ses hangars et une zone de maintenance. Elle est conçue pour du 5 contre 5 contre des bots.

## Version R3 (Lot 18) — la map principale

Quarry Outpost est la **map principale** de Strike Force depuis le Lot 18 : elle est en tête du catalogue et sélectionnée par défaut. Le menu lance `L_QuarryOutpost_R3` (`/Game/Maps/L_QuarryOutpost_R3`), générée par `Tools/MapBuilders/build_quarry_outpost_r3.py`. Les versions R1 (`L_QuarryOutpost`, Lot 15) et R2 (`L_QuarryOutpost_R2`, Lot 16) restent dans le projet, intactes.

### Principes

- **Mêmes fondations, architecture repensée** : le terrain (`SM_Base_Quarry`), l'éclairage et les cours de spawn validées au Lot 16 sont repris. Tout le reste est reconstruit.
- **De vrais bâtiments**, construits avec les pièces du pack Quarry dans le bois de ses hangars :
  - murs de planches `SM_Wall_3` ;
  - planchers `SM_Platform_3` ;
  - escaliers `SM_Stair_1/2/3` ;
  - garde-corps `SM_Railing_3` ;
  - poteaux en I métalliques du pack Warehouse.

  Plus aucun bâtiment n'est un empilement de blocs de béton.
- **Les ouvertures sont réelles** :
  - les portes font 1,6 m de large et 2,2 m de haut ;
  - les fenêtres ont une allège à 1 m et un linteau à 2,1 m. On tire debout à travers et on s'abrite accroupi.
- **Contrôle automatique à chaque génération**, dans l'éditeur :
  - le sol au sommet de chaque escalier et le chemin de navigation du bas vers le haut ;
  - le tracé à travers chaque porte et chaque fenêtre ;
  - le chemin depuis chaque spawn vers chaque étage ;
  - 8 trajets entre les zones.

  Le résultat est écrit dans `build_report_checks.json`, avec la géométrie brute. La sonde en jeu s'en sert pour monter réellement chaque escalier.

### Plan

L'axe d'attaque est Y : l'équipe 0 apparaît au sud, l'équipe 1 au nord. La map est symétrique par rapport à Y = 0.

```
 X (m)  −70                −42            −13                          +40
        ├─ VOIE A ──────────┼─ VOIE B ───────┼─ VOIE C ──────────────────┤
 Y +44  │ cour de spawn N (blocs 6,2 m, sorties latérales derrière des chicanes)    │
        │ POSTE DE GUET N  │ tour de crible │ ATELIER N (2 niv.) │ HALL N   │
        │ trémie, gradins  │ maison des     │ cour, camion       │ racks    │
 Y   0  │ GRUE + tas       │ CONVOYEUR sur  │ BÂTIMENT DES       │ ruelle   │
        │ (zigzag)         │ 2 murs         │ OPÉRATIONS (2 niv.)│          │
        │ trémie, gradins  │ pompes         │ cour, camion       │ HALL S   │
        │ POSTE DE GUET S  │ tour, wagons   │ ATELIER S (2 niv.) │ racks    │
 Y −44  │ cour de spawn S                                                    │
        └ plateau +6 m ────┴ talus +2 à 4 m ┴ plateau bas 0 m ──────────────┘
```

| Zone | Rôle tactique | Éléments |
|---|---|---|
| **Voie A — gradins de la carrière** (plateau +6 m) | Longue distance, SR96. La ligne est coupée au centre par la grue et le tas. | Un **poste de guet** par moitié : <ul><li>plateforme à 2,8 m sur une salle de stockage ;</li><li>parapet de planches de 1,1 m ;</li><li>toit sur 4 poteaux ;</li><li>deux escaliers (arrière et côté voie B), donc deux accès et une contre-attaque possible.</li></ul> Aussi : trémies, murets de gradin décalés, tas de gravier, camion-benne. |
| **Voie B — usine de traitement** (talus) | Moyenne distance, dénivelé. | <ul><li>convoyeur principal au-dessus de deux murs qui coupent l'axe ;</li><li>tours de crible ;</li><li>wagons-citernes ;</li><li>**maison des pompes** par moitié : plancher surélevé sur la pente, marches, portes vers les voies B et C, fenêtres vers le centre.</li></ul> |
| **Voie C — cour logistique** (plateau bas) | Courte distance, SMG. Bâtiments et étages. | <ul><li>**Atelier** à 2 niveaux par moitié : escalier intérieur, fenêtres de l'étage vers le centre et la voie B.</li><li>**Bâtiment des opérations** au centre, à 2 niveaux, contesté : 4 portes, 6 fenêtres d'étage tournées vers les deux moitiés, escalier intérieur.</li><li>**Halls** de chargement (`SM_Warehouse_2`) avec des allées de racks.</li><li>Ruelle entre les halls (contournement).</li></ul> |

- **Connexions entre voies** :
  - A ↔ B : au centre, sous le convoyeur, et entre les murets de rebord (Y ±25 m) ;
  - B ↔ C : par l'axe central, par les maisons des pompes (en traversant) et le long des wagons.
- **Positions en hauteur**, une par moitié et par type : poste de guet (A), étage de l'atelier (C), plus l'étage contesté du bâtiment des opérations. Chacune a au moins deux accès et se trouve sous le regard d'une autre position.
- **Couvertures** : 40 groupes, chacun avec un rôle écrit dans le générateur (tenir un coin, couper une ligne, première couverture à une sortie de spawn…) :
  - bas (palettes) ;
  - poitrine (cargaisons bâchées, fûts) ;
  - caisses de stockage ;
  - blocs pleins ;
  - murets.

  Ils s'accompagnent de 102 points `BotCover`, dont des points aux fenêtres des étages.

### Limites

La limite est toujours un élément visible :
- à l'ouest, un mur de blocs de 6,2 m qui retient les stocks de la carrière ;
- au sud et au nord, l'enceinte du site (blocs de 3,1 m) devant les hangars de chargement ;
- à l'est, le fond des halls et un mur de blocs à la sortie de la ruelle.

Les collisions invisibles commencent **au sommet** de ces murs : elles empêchent seulement de passer par-dessus, jamais d'avancer dans un espace ouvert.

### Spawns

- **Cours fermées du Lot 16** : 8 `PlayerStart` par équipe, mur avant de 6,2 m, sorties latérales derrière des chicanes. La chicane est du côté de la carrière ; côté est, c'est le hall qui joue ce rôle.
- **Spawns dynamiques** (`AShooterGameMode`, Lot 17, renforcés au Lot 18) :
  - jamais sur un étage, un toit ou un poste de guet : sols marqués `SF_NoSpawn` ;
  - une vague d'apparitions se répartit sur plusieurs zones (pénalité près des apparitions récentes de l'équipe) ;
  - un ennemi qui court est aussi testé depuis sa position une seconde plus tard ;
  - **la réapparition du joueur passe enfin par ce système**. Avant le Lot 18, deux défauts l'en empêchaient :
    - le contrôleur du joueur appelait `SpawnPawnAtPlayerStart` sans se transmettre, si bien que le joueur n'était ni reconnu ni soumis à la rotation de ses propres points ;
    - le comportement par défaut d'Unreal (`ShouldSpawnAtStartSpot`) le renvoyait à son premier point de départ.

    Les deux sont corrigés. Un point situé à moins de 10 m de la dernière apparition du joueur est aussi pénalisé.

### Régénérer R3

Avec l'éditeur fermé :

```
UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities
    -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/MapBuilders/build_quarry_outpost_r3.py" -unattended -nosplash
```

- **Variables d'environnement** :
  - `SF_BUILD_REPORT` (rapport, contrôles dans `<rapport>_checks.json`) ;
  - `SF_SCREENSHOTS` (vues de revue) ;
  - `SF_QUIT_EDITOR=1`.
- **Durée** : environ 5 minutes, navigation et contrôles compris.
- **Test en jeu** : `Tools/Tests/lot18_probe.py`, parties `map` et `los18`.

---

## Versions précédentes

> **Lot 16 — version R2.** Le menu lance désormais `L_QuarryOutpost_R2` (`/Game/Maps/L_QuarryOutpost_R2`), générée par `Tools/MapBuilders/build_quarry_outpost_r2.py` : 3 voies (carrière, usine avec l'OPS POST, cour et hangars), cours de spawn fermées par des murs de 6,2 m, couvertures à plusieurs hauteurs, points `BotCover`. La version décrite ci-dessous (`L_QuarryOutpost`) est conservée. Détails et tests : `Docs/LOT16_GAMEPLAY_OVERHAUL_REPORT.md`.

- **Map** : `Content/Maps/L_QuarryOutpost.umap` (`/Game/Maps/L_QuarryOutpost`), nom affiché « QUARRY OUTPOST ».
- **Assets** :
  - `Content/Environment/Quarry/` : pack Quarry Environment, migré avec l'outil Migrate d'Unreal (55 meshes, 216 assets) ;
  - `Content/Environment/Warehouse/` : accessoires et décals Megascans *Warehouse* (Lot 6).
- **Générateur** : `Tools/MapBuilders/build_quarry_outpost.py`. Le script se relance sans risque : il remplace seulement les acteurs tagués `SF_QuarryOutpost`.
- **Relief** : `Tools/MapBuilders/data/quarry_base_height.json`, la surface du sol `SM_Base_Quarry` extraite de ses triangles. Chaque objet est posé sur le vrai terrain grâce à lui.
- **GameMode** : `BP_ShooterGameMode` (World Settings). La map est jouable en Match à mort et en Match à mort par équipe, avec toutes les options de l'écran de configuration.
- **Industrial** reste intacte et sélectionnable.

## Plan

Axe d'attaque Y :
- l'équipe 0 (joueur) apparaît au sud, autour de Y = −40 m ;
- l'équipe 1 apparaît au nord, autour de Y = +40 m.

La map est symétrique par rapport à Y = 0 pour les couvertures et les routes. L'habillage, lui, diffère d'une moitié à l'autre.

```
 X (m)  −76            −42   −36     −12  −8                 +40
        ├── ZONE A ─────┤── ZONE B ────┤── ZONE C / D ───────┤
 Y +46  │ quarry benches│ processing   │ STAGING NORTH (éq.1)│   ← hangar de chargement (hors limites)
        │ trémie, tas,  │ tour de      │ cour, racks, bureau │
        │ camions       │ criblage N   │ HANGAR NORD (W2)    │
 Y   0  │ GRUE + tas    │ CONVOYEUR    │ TOUR OPS · ruelle   │   ← zone D (maintenance)
        │ central       │ principal    │ entre les hangars   │
        │ trémie, tas,  │ tour de      │ HANGAR SUD (W2)     │
 Y −46  │ camions       │ criblage S   │ STAGING SOUTH (éq.0)│
        └ plateau +6 m ─┴ talus +3,5 m ┴ plateau bas 0 m ────┘
```

- **Zone A, la carrière (voie ouverte)** :
  - plateau haut à +6 m, avec gradins, tas de gravier, trémies alimentées par des convoyeurs, camions-bennes et blocs de béton ;
  - lignes de vue de 40 à 70 m (SR96), coupées au centre par la grue sur chenilles et son tas.
- **Zone B, l'usine de traitement (voie équilibrée)** :
  - talus et banquette à +3,5 m ;
  - deux tours de criblage (une par moitié), le grand convoyeur au centre, des convoyeurs secondaires vers la cour, des wagons-citernes et une plateforme de travail en bois ;
  - distances moyennes et dénivelé.
- **Zone C, la logistique (voie rapprochée)** :
  - deux grands hangars avec mezzanines en bois (`SM_Warehouse_2` + `SM_Interior_2`) ;
  - cour avec racks, bureaux de chantier, cargaisons bâchées et camions.
- **Zone D, la maintenance (liaison)** :
  - tour d'opérations au centre (repère, pleine) entourée d'un atelier ;
  - ruelle étroite entre les deux hangars pour passer d'un côté à l'autre de la cour.

Chaque zone porte une inscription d'orientation (QUARRY PIT, PROCESSING, LOGISTICS, MAINTENANCE, STAGING SOUTH/NORTH).

## Régénérer la map

Avec l'éditeur fermé :

```
UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities
    -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/MapBuilders/build_quarry_outpost.py" -unattended -nosplash
```

Variables d'environnement :
- `SF_QUIT_EDITOR=1` : ferme l'éditeur à la fin.
- `SF_SCREENSHOTS=<dossier>` : prend les captures de contrôle.
- `SF_BUILD_REPORT=<fichier>` : écrit le rapport de construction (navigation et chevauchements).
- `SF_OPTIMIZE_ASSETS=1` : limite à 2K les textures des accessoires Quarry. Le sol garde ses textures 4K.

La vignette de l'écran de configuration est produite par deux scripts :
1. `Tools/Tests/lot15_map_preview.py` la capture en jeu ;
2. `Tools/AssetSetup/import_lot15_map_preview.py` l'importe sous `/Game/UI/Menu/T_UI_Map_QuarryOutpost`.

Le test en jeu se lance avec `Tools/Tests/lot15_quarry_probe.py`. Il couvre le menu, la configuration, l'IA, la visite des zones, les armes, les mouvements et le retour au menu.

## Version R4 (Lots 19 et 20), l'avant-poste

`L_QuarryOutpost_R4` reprend le terrain de la carrière et le reconstruit en avant-poste militaire. Elle est proposée dans le menu sous le nom QUARRY OUTPOST R4, la version R3 restant la première de la liste. Le Lot 20 l'a réparée, rééclairée et meublée, le détail est dans `Docs/LOT20_REPORT.md`.

### Plan

Les deux bases sont aux extrémités de l'axe Y et la carte est symétrique de part et d'autre de Y = 0. Trois voies les relient.

| Voie | Où | Ce qu'on y trouve |
|---|---|---|
| A | à l'ouest, sur le plateau de la carrière | deux tours à étage, la grue, des rochers et des nids de sacs de sable, combats rapprochés |
| B | au milieu | le concasseur à étage, le silo, les lignes de tir les plus longues |
| C | à l'est, dans la cour | la caserne à étage, le garage, les containers, le poste de commandement, des contournements |

Les limites entre les voies sont données aux bots par deux points marqués `BotLaneBoundary`, en X = -4330 et X = -1100. Les points d'étage portent le tag `BotHigh`.

### Lumière

Fin d'après-midi, soleil bas, exposition fixe, brouillard volumétrique. Les réglages sont dans le dictionnaire `LOOK` du script de construction.

### Reconstruire

Le script `Tools/MapBuilders/build_quarry_outpost_r4.py` reconstruit toute la carte dans l'éditeur en moins d'une minute, par `Tools/Automation/run_editor.ps1`. Il écrit son rapport dans `Saved/Lot20/build/build_r4.txt` et doit finir par `CHECKS summary` suivi de `all good`. Il contrôle les escaliers, les ouvertures, les chemins d'étage, les meubles, les couvertures, les points des bots, les passages et les lignes de vue entre bases. Après un changement de géométrie, rejouer en jeu les parties `map`, `los`, `spawn` et `aimatch` de `Tools/Tests/lot19_probe.py`.

### Orientation

La boussole du HUD donne l'est en +X et le nord en -Y. Les noms nord et sud employés dans le script de construction sont ceux d'un plan dessiné avec Y vers le haut, ils sont donc inversés par rapport à la boussole.

### Lot 21, ciel, étalonnage et sol

**Ciel.** Le ciel par défaut du moteur (bleu saturé, nuages volumétriques) est remplacé par un ciel photographique voilé. C'est un panorama fourni avec le moteur, copié dans le projet (`T_SF_Sky_Veiled`), affiché sur un dôme très éloigné par le matériau `M_SF_SkyDome`. Le script de construction tourne le panorama pour que son soleil voilé tombe sur le soleil de la carte, ajoute une bande de brume au-dessus de l'horizon (elle cache le sol de la photographie) et un halo autour du soleil. Les réglages sont dans `LOOK`, clés `sky_yaw`, `sky_dome_intensity`, `haze_*` et `glow_*`. La lumière du ciel reste captée en temps réel, le dôme éclaire donc la scène. Les assets se refont avec `Tools/AssetSetup/setup_lot21_sky.py`, lancé avec l'option `-Plugins HDRIBackdrop` de `run_editor.ps1`, le temps de copier le panorama.

**Étalonnage.** Soleil un peu plus bas (23 degrés), source plus large pour des bords d'ombre plus doux, ombres de contact doublées. Saturation ramenée à 0,84, contraste à 1,12, pied de courbe plus marqué pour des noirs denses, ombres légèrement bleues et hautes lumières légèrement chaudes, brume plus dense et moins bleue.

**Étalonnage commun à toutes les cartes.** Les valeurs de couleur, de courbe de film, de vignette et de grain sont aussi un réglage du projet (Project Settings, section Game, page Strike Force Look, classe `UStrikeForceLookSettings`). La caméra du joueur les applique par-dessus le post-traitement de la carte où il se trouve. `Industrial` et R3 reçoivent ainsi le même étalonnage sans que leurs fichiers soient modifiés. Elles gardent leur propre ciel, leur exposition et leurs lumières.

**Sol.** Le sol n'est plus fait de décals posés sur le terrain. Le terrain de R4 porte le matériau `MI_R4_Terrain`, qui reprend le sol du pack de la carrière (blocs, sol pierreux et terre) et mélange par-dessus de vraies couches, terre tassée, gravier, béton, asphalte et sable, chacune se défaisant selon son propre relief aux transitions. S'y ajoutent des ornières, des zones de terre humide plus sombre et une variation de luminosité à grande échelle. Le terrain du pack et son matériau ne sont pas modifiés, les anciennes cartes les gardent.

Trois textures de masques couvrent la zone de jeu. Elles sont calculées à partir du plan de la carte que le script de construction écrit dans `build_r4_layout.json`.

| Couche | D'où elle vient |
|---|---|
| Gravier | au pied des murs et des gros objets, et zones peintes |
| Terre tassée | zones peintes, et sol usé le long des trajets des combattants (chemins de navigation entre les bases et le milieu de chaque voie) |
| Sable | zones peintes, congères du côté abrité du vent derrière les obstacles, poussière dans les angles |
| Béton, asphalte | zones peintes (cour du poste de commandement, route est) |
| Ornières | deux traces le long des trajets assez larges pour un véhicule |

Les zones peintes sont les anciens appels `ground_decal` du script, qui n'ajoutent plus de décal quand le matériau de terrain existe.

**Ordre pour tout refaire après un changement de plan.** Reconstruire la carte (`lookdev.ps1` ou `run_editor.ps1` avec le script de construction), ce qui réécrit le plan. Recalculer les masques avec `python Tools/MapBuilders/make_r4_ground_masks.py Saved/Lot21/build/build_r4_layout.json <dossier des textures>`. Réimporter avec `Tools/AssetSetup/setup_lot21_terrain.py` dans l'éditeur. Le matériau lit les nouvelles textures, il n'est pas nécessaire de reconstruire la carte une seconde fois.

**Mesures, 9 bots, 1080p.** ÉLEVÉ 95,4 images par seconde (94,0 sur la vue la plus lourde), ULTRA 78,5 (77,1), mémoire vidéo du jeu 4,4 Go. Le dôme coûte moins que les nuages volumétriques qu'il remplace.

**Limites.** Les impacts de balle et les pas sur le béton et l'asphalte du sol sonnent comme sur la terre, le terrain n'ayant qu'un seul matériau physique. Les ornières n'ont pas de relief, elles sont plus sombres et plus lisses que la terre autour.

### Lot 21, bâtiments et densité

**Bâtiments.** Les bâtiments de jeu restent générés par le script, avec leurs ouvertures et leurs escaliers validés. Des pièces modélisées dans Blender remplacent ou complètent leurs habillages en boîtes (`Tools/AssetSetup/blender_lot21_kit.py`, import par `import_lot21_assets.py`).

| Pièce | Rôle |
|---|---|
| `SM_R4_Window_<largeur>` | fenêtre complète, encadrement chanfreiné en saillie, appui en pente, châssis d'acier à croisillons en retrait dans l'ébrasement, petits éclats de vitre |
| `SM_R4_DoorFrame_<largeur>` | encadrement de porte, bâti d'acier, seuil |
| `SM_R4_Cornice` | couronnement de l'acrotère avec débord et larmier |
| `SM_R4_CornerTrim` | bande chanfreinée qui enveloppe chaque angle du bâtiment |
| `SM_R4_Pilaster` | nervure sur les pans de mur aveugles des façades sud et nord |
| `SM_R4_Downpipe_<étages>` | descente d'eau avec sa boîte, ses colliers et son coude |
| `SM_R4_CeilingBeam`, `SM_R4_PipeRun` | poutres sous chaque dalle et tuyaux le long d'un mur, à l'intérieur |

Les fenêtres et les portes existent tous les 20 cm de largeur, le script prend la plus proche et l'ajuste. Aucune de ces pièces n'a de collision. Les vitres ne sont que de petits éclats le long des croisillons, parce que ce que le joueur ne voit pas à travers ne doit pas cacher quelqu'un qui peut tirer à travers.

Les bâtiments du pack Quarry (hangars en planches et en tôle) restent en décor de fond. Leurs ouvertures et leurs niveaux ne correspondent pas aux bâtiments de jeu, les y substituer aurait cassé les contrôles de la carte.

**Site.** Deux lignes électriques (poteaux de bois, transformateurs, trois fils) longent la route est et la paroi de la carrière et continuent au-delà des murs. Un camion est laissé en travers du terrain le plus ouvert entre les voies B et C. Une passe de site, lancée après la construction et avant la navigation, pose ce qui demande de vérifier la place par des lancers de rayons. Deux échafaudages contre de longs pans de mur de bâtiments à étage, en gardant 1,8 m de passage devant. Des tas de gravats ou de sacs contre des pans de mur libres. 614 touffes d'herbe sèche et 56 buissons morts sur la terre nue, surtout au pied de ce qui est posé, jamais sur le béton, l'asphalte ni les trajets des combattants, et les mêmes sur les deux moitiés de la carte.

**Vérification en jeu sur la version finale.** Sonde `map` (escaliers montés, portes franchies, fenêtres, limites, couvertures) 126 contrôles sur 126. Sonde `los` 5 sur 5. Sonde `spawn` 7 sur 7 au second passage (au premier, 1 apparition sur 67 en vue d'un ennemi, mesure dépendante du hasard du match). Sonde `aimatch` de 240 secondes 9 sur 9, aucun bot inactif, éliminations dans les trois voies (13, 46 et 17).

**Mesures, 9 bots, 1080p.** ÉLEVÉ 93,2 images par seconde (91,8 sur la vue la plus lourde), ULTRA 79,1 (75,2), mémoire vidéo du jeu 4,6 Go.

**Ce qui reste faible.** Les murs sont des plans lisses et les volumes des boîtes à toit plat, un kit modulaire de bâtiments est en deuxième position de `Docs/ASSETS_A_RECUPERER.md`. Les véhicules sont les camions anciens du pack. Il n'y a ni balcons ni toitures en pente.

**Finition de la phase 7.** Les pièces des étages du concasseur et de la tour, et le garage, restaient presque noires autour de leur sol éclairé. La petite lumière placée sous chaque tube passe de 3,5 à 11 candelas, 85 cm sous le plafond, sans ombre. Les murs se lisent maintenant, les pièces restent nues. Mesures après ce changement, ÉLEVÉ 92,5 images par seconde (88,6 sur la vue la plus lourde), ULTRA 78,7 (77,4), mémoire vidéo du jeu 4,3 Go.

**Vérification en fin de lot.** Sondes `map` et `los` 127 contrôles sur 127, `spawn` et `aimatch` 16 sur 16. Le mode Domination pose trois drapeaux sur cette carte, décrits dans `Docs/Domination.md`.

## Lot 22 sur Quarry Outpost R4, relief des murs, vitrages, intérieurs et ambiances

Le Lot 21 laissait des murs lisses, des fenêtres vides et des pièces nues. Le Lot 22 travaille les bâtiments eux mêmes, sans changer le plan de la carte ni ses lignes de vue.

### Pièces ajoutées

Le script `Tools/AssetSetup/blender_lot22_kit.py` modélise 48 pièces, importées par `import_lot22_assets.py` avec 12 instances de matériau.

| Famille | Pièces | Où le builder les pose |
|---|---|---|
| Relief des murs | enduit tombé qui laisse voir les parpaings, fissures, impacts, pilastres, corniches | 43 emplacements libres des façades, jamais devant une ouverture, une enseigne ou une descente d'eau |
| Toits | abris en tôle de trois longueurs, trappes, aérateurs, panneaux solaires, bâche, groupes de toiture | abris sur les concasseurs et les casernes, le reste sur les toits plats, à l'échelle des bâtiments |
| Vitrages | carreaux entiers et carreaux cassés, pour neuf largeurs de fenêtre | 46 fenêtres, 16 entières au départ |
| Mobilier | lits de camp, bureaux d'acier, casiers, étagères, tables et chaises pliantes, cantines, postes radio, écrans, cartes murales, tableaux, extincteurs | 105 meubles dans les cinq types de bâtiments |

Les meubles sont placés d'après un relevé des pièces de chaque bâtiment (`Tools/MapBuilders/dump_r4_interiors.py`). Le builder refuse un meuble devant une porte, une fenêtre ou un escalier et le note dans son rapport, qui en compte zéro.

Les faces intérieures des murs extérieurs portent des marques d'usure, des décalques posés par la fonction `interior_wear` du builder. Sur chaque face de chaque étage, une marque haute, coulure sous le plafond ou peinture écaillée, et une salissure en pied de mur. Sur la tôle des garages ce sont des traînées de rouille. Une marque haute ne passe pas derrière un meuble haut, casier, étagère ou tableau, une marque basse derrière aucun meuble à moins de 70 cm du mur. La carte en compte 43. Chacune est écrite dans le rapport du builder avec la direction de son mur, et la partie `wearcheck` de la sonde les photographie de face.

### Vitres

Les vitres sont des acteurs `AShooterGlassPane`. Elles ne bloquent rien, ni les balles, ni le regard des bots, ni les tracés des sondes. Une fenêtre se joue de la même façon avec ou sans verre. Une vitre entière casse au premier tir qui la traverse ou à une explosion proche, avec son bruit.

### Passages corrigés

Le joueur automatique se coinçait à deux endroits, la poche entre le mur de base sud et ses sacs de sable, et la bande derrière les silos. Les postes de garde sont maintenant collés au pied du mur et la bande est fermée par des sacs de sable. La vue de travail `p1_lane_b_from_base`, qui se retrouvait dans ce nouveau mur, a été déplacée.

Les panneaux muraux se lisaient à l'envers depuis l'intérieur des pièces, leur décalque traversait les 30 cm du mur. Sa portée passe de 40 à 12 cm.

### Ambiances

La fonction `build_audio` du builder pose une ambiance par zone, vent du plateau en voie A, cour en voie B, vent plus bas entre les bâtiments en voie C, et un ton de pièce fermée dans chaque bâtiment. Les sources ponctuelles sont trois groupes électrogènes, une armoire électrique, les tôles du silo, un conteneur traîné et la grue. Le détail est dans `Docs/Audio.md`, section 14.

### Vérification en jeu

| Contrôle | Résultat |
|---|---|
| Contrôles du builder | tous bons, aucun meuble en conflit |
| Sondes `map` et `los` | 127 sur 127 |
| Sondes `spawn` et `aimatch`, match de bots de 6 minutes | 14 sur 16 |
| Sonde `glass`, vitres entières au départ, casse au tir et à l'explosion | 3 sur 3, 16 vitres entières sur 46 |
| Réapparitions en vue d'un ennemi ou à moins de 12 m de lui | 0 sur 60 |
| Joueur posté dans la base adverse, réapparition la plus proche de lui | 23 m, sur 26 réapparitions |
| Bots présents dans les trois tiers de la carte | 46 %, 43 % et 11 % |
| Éliminations par voie, A, B et C | 30, 65 et 10 |
| Part du temps des bots à l'étage | 1,9 %, 10 bots y sont montés |
| Images par seconde en ÉLEVÉ, 9 bots | 89,8, et 88,0 sur la vue la plus lourde |
| Images par seconde en ULTRA, 9 bots | 78,5, et 75,4 sur la vue la plus lourde |

Ces valeurs sont celles de la régression finale du lot, sur le dernier binaire du 30 novembre, avec d'autres applications ouvertes sur le PC. La régression du 28 novembre, au calme, donnait 95,3 et 78,7 images par seconde. Le relief, les vitres, le mobilier et l'enregistrement de la rediffusion ne coûtent rien de mesurable par rapport à la fin du Lot 21, 92,5 et 78,7 images par seconde alors.

La voie centrale garde l'essentiel des combats, 65 à 76 éliminations sur une centaine en six minutes, et le tiers des bâtiments reçoit 11 à 14 % des bots selon le match. Deux contrôles de la sonde sont au bord de leur seuil et échouent dans cette dernière régression, un tiers de la carte sous 12 % des bots et moins de 2 % du temps des bots à l'étage. Sur quatre matchs de six minutes, ces deux parts sont allées de 10,8 à 16,9 % et de 1,9 à 4,2 %.

### Ce qui reste faible

Les plafonds n'ont rien. Les pièces d'enduit ont la même teinte sable sur tous les murs. Les garages en tôle n'ont pas de relief rapporté à l'extérieur, seulement des traînées de rouille à l'intérieur. Les marques d'usure intérieures restent discrètes, et les salissures en pied de mur se voient à peine sur les murs sombres.

## Lot 23 sur Quarry Outpost R4, la voie des bâtiments et les finitions

### Le poste de commandement à étage

Le poste de commandement, au milieu du complexe de la voie C, a maintenant deux niveaux. Un escalier au milieu de la pièce unique du rez de chaussée monte à l'étage, qui a deux fenêtres sur chacune de ses quatre faces. Celles de l'est regardent le drapeau C, celles de l'ouest la rue, celles du nord et du sud les fenêtres d'étage des deux baraquements, qui le regardent aussi. C'est le point haut de la voie, avec ses contre angles. Les bots y ont un point de passage (`C_CommandPost_UF`) et huit points de couvert aux fenêtres. Le mobilier a été redistribué entre les deux niveaux.

Les néons du plafond du rez de chaussée et le point de contrôle d'étage évitent la trémie de l'escalier quand il est au milieu du bâtiment. Sans cela deux néons pendaient dans le vide de la trémie.

### Les voies pour les bots

La frontière entre la voie centrale et la voie des bâtiments (`BotLaneBoundary_B_C`) passe au front ouest du complexe, à x moins 300, et non plus au pied du talus à x moins 1100. Les réapparitions des bots en match par équipe se répartissent sur les trois voies, comme le décrit la section 9 du document des bots.

### Finitions

Les pièces ont un enduit sur la face intérieure de leurs murs extérieurs et sur leurs cloisons, d'une teinte par bâtiment choisie par son nom parmi trois, une crème, un vert pâle et un gris neutre (`MI_R4_Wall_Interior_Warm`, `_Green` et `_Gray`). L'enduit sombre des lots précédents n'est plus tiré, les salissures ne s'y lisaient pas. L'enduit est une peau de 1 cm sans collision ni ombre, le mur derrière la projette. Les garages en tôle gardent leur métal.

La poussière au pied des murs, que le matériau des murs dessine depuis le sol, part maintenant du plancher de chaque étage. La peau d'enduit reçoit le niveau de son plancher, alors que les murs prenaient le sol extérieur, sous le plancher des étages. Elle monte à 40 cm, avec une force de 1,1 au lieu de 0,6.

Les plafonds ont un enduit sous la dalle, une gaine d'air galvanisée avec ses suspentes tous les 3 m, un chemin de câbles le long du mur nord et une tache. La gaine et le chemin de câbles évitent la trémie et l'espace au dessus de l'escalier.

Les garages ont de la tôle ondulée rapportée sur leur bardage, en bandes de 1 m posées du soubassement au toit entre les ouvertures, 31 bandes par garage. La pièce `SM_R4_CorrugatedSheet` mesure 1 m sur 3 m et a 39 ondes de 18 mm, dans le matériau aligné au monde du bardage. Ses ondes prennent la lumière et portent leur ombre.

Les salissures décalquées au pied des murs intérieurs sont plus grandes, 230 sur 85 cm et 170 sur 70 cm. Elles se lisent sur les enduits clairs.

Deux vues de tournée s'ajoutent, `21_In_CommandPostUp`, l'étage du poste, et `22_In_BarracksCeiling`, un plafond du baraquement vu d'en dessous.

### Vérification en jeu

| Contrôle | Résultat |
|---|---|
| Contrôles du builder | tous bons |
| Bots présents dans le tiers est, trois matchs par équipe de 6 minutes | 22,5 %, 20,4 % et 28,8 %, seuil 12 % |
| Part du temps des bots à l'étage, mêmes matchs | 4,8 %, 3,3 % et 4,2 %, seuil 2 % |
| Vies commencées sur un point de l'est de la base | 45 %, contre 23 % avant |
| Tiers est en Domination, deux matchs | 20,0 % et 20,7 % |
| Part du temps à l'étage en Domination | 3,9 % et 1,8 % |

Avant ces changements, sur neuf matchs par équipe de six minutes, le tiers est allait de 9,5 à 14,5 % avec une fois 27,8 %, et l'étage de 1,8 à 5,2 %. En Domination les bots vont aux drapeaux et montent moins. Le contrôle de la régression porte sur le match par équipe. Le drapeau C n'a pas été déplacé, l'équilibre de ce mode a été réglé au Lot 22.

## Lot 24 sur Quarry Outpost R4, panneaux, murs de pneus et talus du drapeau B

Les panneaux sur deux poteaux n'avaient de collision ni sur leur plaque ni sur leurs poteaux. Le joueur passait à travers les poteaux, et la plaque du panneau du poste de contrôle, 2 m de large entre 1,65 et 2,15 m du sol, traversait la vue à hauteur des yeux à quelques centimètres de la caméra. Depuis le cycle 36 de la boucle d'amélioration, les poteaux bloquent et comptent pour la navigation, et la plaque du poste de contrôle est 50 cm plus haut, au dessus de la tête. Les panneaux étroits, trop étroits pour passer entre leurs poteaux, se contournent. Dans les marches de la sonde `motion`, le joueur passe sous le panneau du poste de contrôle et la plaque reste dans le haut de l'image.

Un mur de pneus est fait de trois colonnes de sept pneus, 1,4 m. Les flancs arrondis des pneus empilés faisaient une échelle de rebords où l'on marche. Un joueur qui marchait dans le bout du mur du poste de contrôle montait en haut sans sauter et redescendait de l'autre côté, un autre restait perché à 55 cm sur les pneus du bas. Une boîte invisible aux faces planes, de la hauteur du mur, entoure maintenant chaque mur de pneus (`climb_guard` dans `build_quarry_outpost_r4.py`). Elle ne bloque que les personnages. L'escalade monte toujours sur le mur, et les tirs, les grenades, la vue et la caméra la traversent jusqu'aux pneus. Les cartes déjà construites l'ont reçue par `Tools/MapBuilders/fix_tyre_walls.py`, et leurs panneaux par `fix_post_signs.py`. Les marches dans les deux bouts du mur et dans son milieu s'arrêtent au sol, à 34 cm de la boîte.

Les battants des portes ouvertes, posés par `wall_storey` depuis le montant à travers l'ouverture, couvraient 92 cm des portes de 160, à 3 cm du mur et sans collision. On les traversait, les tirs aussi, et dans `rev42_6` un combat de 20 s par la porte d'étage du concasseur sud s'est vu à travers un panneau sombre sur la moitié de l'image. Au cycle 38, `Tools/MapBuilders/fix_door_leaves.py` les rabat contre le mur intérieur à côté de leur porte, du côté du gond quand le mur y est continu sur un mètre et que rien n'y est posé ni accroché, sinon de l'autre côté, sinon il les retire. Sur R4, 10 battants restent du côté du gond, 8 passent de l'autre côté et 4 sont retirés, ceux des tours et des portes ouest des concasseurs. Vue de l'intérieur, la porte d'étage du concasseur sud est entièrement dégagée et le battant est à plat contre le mur (sonde `C38_doors_r4`).

Le builder (`dress_building`) accrochait la boîte de jonction de chaque bâtiment à 30 % de son mur ouest, quelle que soit l'ouverture derrière. Depuis le cycle 39 elle va au milieu du pan aveugle le plus proche de ce point, à 45 cm d'une ouverture et plus. Dans les cartes déjà construites, `Tools/MapBuilders/fix_junction_boxes.py` a déplacé 8 boîtes sur 21, les deux des garages de R4 de 1,4 m.

À l'est du drapeau B, le maillage du sol descend d'une marche le long de x -2730 à -2690, en travers du couloir du drapeau entre le wagon citerne et le conteneur, puis au sud du conteneur. Elle fait 60 cm à 41 à 47 degrés au nord du couloir et au sud du conteneur, 93 cm à 54 degrés au milieu du couloir, plus raide que les 44,77 degrés où marchent les personnages. La navigation la franchissait au nord, ses chemins tournaient en haut de la marche, et le joueur automatique y butait puis sautait, 30 fois à son pied dans les journaux du Lot 24, le lieu de déblocage le plus fréquent. Depuis le cycle 40, des rampes invisibles qui ne bloquent que les personnages couvrent la marche par tronçons d'un mètre, là où une pente de 36 degrés au plus passe à moins de 16 cm au dessus du sol visible. Onze tronçons en ont une, de y 50 à 750 et de y -1450 à -1050 (`Tools/MapBuilders/bank_ramps.py`, posées par `fix_r4_bank.py` et par le builder). Les chemins du drapeau vers l'est passent tout droit par une rampe, 5,2 m au lieu de 6,2 m, et aucun chemin mesuré ne se perd. Dans les marches de la sonde `motion` (`C40_walk_bank`), le joueur monte et descend la marche à pleine vitesse sur les quatre lignes qui ont une rampe et reste au pied de la marche du milieu du couloir, qui garde ses 93 cm et que la navigation contourne. Dans deux matchs de Domination sur R4 avec les rampes, aucun déblocage au pied de la marche.

Ces boîtes invisibles, comme celles des murs de pneus du cycle 36, arrêtaient en fait aussi les tirs, la vue et la caméra. Un acteur de maillage statique reprend à chaque chargement la collision de son maillage tant qu'il garde la collision par défaut, et celle du cube du moteur bloque tout. Les scripts qui posaient ces boîtes réglaient leurs réponses sans couper cette collision par défaut, et dans les cartes sauvées une trace de visibilité vers le bas s'arrêtait sur chacune des 17 boîtes de R4, Dockside et Varnovo. `Tools/MapBuilders/fix_hidden_boxes.py` la coupe et remet les réponses, et le builder, `bank_ramps.py` et `fix_tyre_walls.py` la coupent maintenant. Après rechargement des cartes, les traces de visibilité et de caméra traversent les boîtes jusqu'aux pneus et au sol, et les personnages restent bloqués.

Un volet de fenêtre sur onze était ouvert à 78 degrés de son mur, une tôle de 50 à 90 cm qui sortait de la façade de 1 m à 2,1 m du sol, sans collision. Au rez-de-chaussée elle barrait à hauteur des yeux le passage le long du mur. Les joueurs la traversaient, et un joueur qui longeait la façade avait la tôle rouillée sur la moitié de l'image. Depuis le cycle 41, `Tools/MapBuilders/fix_shutters.py` rabat sur son gond, à 4 degrés du mur comme les autres, chaque volet de rez-de-chaussée ou au dessus d'un balcon ouvert à plus de 45 degrés. Il en a tourné 11 sur 324, un sur R4, huit à Varnovo et deux à Dockside, et le builder n'ouvre plus les volets en grand qu'aux étages. Dans les sondes `C41g` et `C41h`, les images prises à 1,2 m devant les neuf volets de rez-de-chaussée montrent la fenêtre dégagée et le volet à plat contre le mur.

La bande de soubassement au pied des murs des bâtiments fait 45 cm de haut et dépasse de 3 cm de chaque côté du mur, avec collision. Le mouvement des personnages monte sur tout ce qui fait 45 cm ou moins. Un joueur ou un bot qui poussait contre un mur, dedans ou dehors, montait sur ce rebord de 3 cm et y restait 25 cm plus haut, la vue montant et descendant le long du mur. Dans les journaux de Dockside, 40 relevés du joueur automatique étaient à cette hauteur, surtout dans la guérite. Depuis le cycle 41, `Tools/MapBuilders/fix_bands.py` interdit aux personnages de prendre les bandes pour une marche (Can Character Step Up On à No), sur les 160 bandes des trois cartes, et le builder fait de même. Elles bloquent toujours et la navigation ne change pas. Dans les marches de la sonde `spots` contre le mur intérieur de la guérite de Dockside, la capsule montait de 24,7 cm avant et ne monte plus après.

Le bout nord du wagon citerne de la voie B (`B_TankWagon`) est bombé, et sa collision simple, celle que rencontrent les personnages, dépasse le bout visible de 50 à 80 cm. Le chemin du drapeau A monte une pente de 29 à 31 degrés le long de ce bout. La navigation, haute de 144 cm, ne voit pas la partie qui avance plus haut, et le joueur automatique y était retenu contre la citerne, le bout sur la moitié de l'image ou sur toute l'image, dans plus de dix matchs depuis le cycle 36. Depuis le cycle 47, six boîtes invisibles qui ne bloquent que les personnages tiennent sous ce bout, une par 60 cm de x -3733 à -3393, chacune 20 cm au delà du point le plus loin de la collision simple dans son tronçon entre le sol et 2 m (`Tools/MapBuilders/tank_end_guard.py`, posées par `fix_r4_tank_end.py` et par le builder). Une capsule de 34 ou 40 cm touchait la citerne en 4 à 8 places des chemins mesurés près du bout et n'en touche plus aucune, sans chemin perdu ni allongé de plus de 5 m. Dans `film_r4_o`, le joueur attiré au drapeau A longe le bout à 13,6 et 85,6 s sans s'arrêter, et dans les matchs `C47c_r4A_a` et `C47c_r4A_b` il passe sept fois près du bout sans déblocage ni reprise de chemin.

Le rocher `A_Outcrop`, à l'est du drapeau A, a une arête qui monte jusqu'à 1,45 m de x -4850 à -4600 et de y -60 à 40. Au nord de cette arête, une lèvre de 16 à 18 cm avance jusqu'à y 80 à 90 vers x -4850, sa face ouest à 43 degrés. La navigation accepte les pentes jusqu'à 44 degrés, et le chemin à l'est du drapeau passait sur cette lèvre, où une capsule posée chevauchait déjà le rocher. Dans `C47c_r4A_a`, le joueur automatique est resté retenu à (-4889, 68) de 215,9 à 220,4 s, avec quatre recherches de chemin sans résultat. Depuis le cycle 48, sept boîtes invisibles qui ne bloquent que les personnages tiennent le long du bord nord, une par 60 cm de x -4953 à -4533, chacune 20 cm au delà du point le plus loin de la collision simple dans son tronçon (`fix_r4_tank_end.py` avec le site `outcrop`, et le builder). Une capsule de 34 ou 40 cm touchait le rocher en 9 à 13 places des chemins mesurés près du bord et n'en touche plus aucune, sans chemin perdu ni allongé de plus de 5 m. Dans `film_r4_r`, le joueur attiré au drapeau A longe le rocher de 146,2 à 146,9 s sans s'arrêter, à 37 à 42 cm des points de son chemin. Dans `C48_r4A_a` et `C48_r4A_b`, attirés au drapeau A, et dans `C48_r4dom`, aucun déblocage ni reprise de chemin près du rocher.
