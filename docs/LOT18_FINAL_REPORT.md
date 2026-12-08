# Lot 18 — Reconstruction de Quarry et polish global du FPS

Ce rapport distingue cinq statuts :
- **Terminé** : implémenté dans le projet.
- **Testé en jeu** : vérifié dans le jeu lancé (`-game`, 1920 × 1080), avec des captures réelles.
- **Testé automatiquement** : contrôlé par un script, dans l'éditeur ou dans le jeu, sans capture.
- **Non testé** : impossible à vérifier automatiquement, à vérifier à la main.
- **Problème restant** : constaté, non résolu.

Aucun commit n'a été créé et rien n'a été poussé. `Config/DefaultEditor.ini` n'a pas été touché. Industrial n'a pas été modifiée.

## 0. État initial et précautions

- **Git** : branche `main`, sans dépôt distant. Les Lots 11 à 17 n'étaient pas encore commités : 198 entrées modifiées ou nouvelles au départ.
- **Sauvegarde** : avant toute modification, une copie de `Source`, `Tools`, `Config`, `Docs`, des maps, de `Content/Variant_Shooter`, de `Content/UI` et des Blueprints et matériaux d'armes a été faite dans `D:\StrikeForce_Storage\Snapshots\Lot18_pre` (239 Mo, avec `git_status.txt`). Elle permet de séparer plus tard le Lot 18 des lots précédents.
- **Machine** :
  - 2,4 à 5 Go de RAM libre selon les moments (IntelliJ, WSL, VS Code et Opera ouverts) ;
  - C: avec 15 Go libres, D: avec 253 Go libres.

  Tous les fichiers de travail volumineux (exports de géométrie, journaux, essais) sont sur D:. Une seule instance d'Unreal a tourné à la fois, et la RAM libre était contrôlée avant chaque lancement.
- **Ton fichier `GameUserSettings.ini`** : sauvegardé au début, puis restauré après chaque exécution du jeu ou de l'éditeur. Tes réglages, dont tes touches, ne sont pas modifiés.
- **Rapport du Lot 17** : il n'existait pas, car la série de tests finale du Lot 17 avait été coupée par le système. Il a été rédigé (`Docs/LOT17_OPERATORS_WEAPONS_LOCOMOTION_AI_REPORT.md`) et ses tests ont été rejoués dans la campagne du Lot 18.

## 1. Quarry Outpost R3 — reconstruction de la map (terminé)

Quarry Outpost est désormais **la map principale**. Elle est en tête du catalogue et sélectionnée par défaut (`StrikeForceGameInstance.cpp`, `FShooterMatchSettings::MapId`). Le menu lance la nouvelle version `L_QuarryOutpost_R3`. R1 et R2 restent dans le projet, intactes. La description complète est dans `Docs/Maps/QuarryOutpost.md`.

### 1.1 Méthode

- **Audit du kit (lecture seule)** : `Tools/MapBuilders/analyze_quarry_kit.py` a exporté la géométrie des 71 pièces Quarry et Warehouse : dimensions, collisions, triangles. Des vues orthographiques ont été rendues pour voir les ouvertures et les étages.
- **Constats** :
  - les hangars du pack (`SM_Warehouse_1..4`) ont leurs fenêtres à plus de 8 m ;
  - les intérieurs du pack ont des mezzanines sans accès propre ;
  - les bungalows (`SM_Container_*`) ont un escalier qui mène à une porte fermée ;
  - le poste OPS de R2 n'était qu'un empilement de blocs.
- **Décision** : construire de vrais bâtiments avec les **pièces modulaires du pack**, dans le bois et les planches de ses hangars :
  - murs `SM_Wall_3` ;
  - planchers `SM_Platform_3` ;
  - escaliers `SM_Stair_1/2/3` ;
  - garde-corps ;
  - poteaux en I métalliques du pack Warehouse.

  Ce ne sont pas des cubes ni des primitives. Les bungalows ne sont gardés qu'en décor, hors des limites, de sorte que leur escalier n'est jamais accessible.
- **Générateur** : `Tools/MapBuilders/build_quarry_outpost_r3.py`. Chaque bâtiment est décrit dans un repère local et placé en miroir pour la moitié nord.

### 1.2 Organisation

- **Voie A, gradins de la carrière** (plateau +6 m, longue distance) :
  - grue et tas au centre, qui coupent la ligne ;
  - un poste de guet par moitié ;
  - trémies, murets de gradin décalés, camion-benne.
- **Voie B, usine** (talus, moyenne distance) :
  - convoyeur au-dessus de deux murs ;
  - tours de crible, wagons-citernes ;
  - une maison des pompes par moitié, qui relie les voies B et C.
- **Voie C, cour logistique** (courte distance) :
  - un atelier à 2 niveaux par moitié ;
  - le bâtiment des opérations au centre, à 2 niveaux et contesté ;
  - deux halls avec allées de racks ;
  - une ruelle de contournement.
- **Connexions** entre voies au centre et à ±25 m.
- **Couvertures** : 40 groupes, chacun avec son rôle noté dans le générateur, de 5 types (bas, poitrine, caisses, plein, muret), plus 102 points de couverture pour les bots.

### 1.3 Bâtiments fonctionnels

| Bâtiment | Nombre | Niveaux | Accès | Ouvertures de tir |
|---|---|---|---|---|
| Poste de guet | 2 | salle basse + plateforme à 2,8 m sous toit | 2 escaliers (arrière, côté voie B) | parapet de 1,1 m sur 3 côtés |
| Maison des pompes | 2 | 1, plancher surélevé sur la pente | 2 portes, marches | 3 fenêtres |
| Atelier | 2 | 2 | 3 portes, escalier intérieur, trémie protégée par des garde-corps | 1 + 5 fenêtres |
| Bâtiment des opérations | 1 | 2 | 4 portes, escalier intérieur | 2 + 8 fenêtres |
| Halls de chargement (pack) | 2 | 1 | façade ouverte | — |

- **Ouvertures** : portes de 1,6 × 2,2 m ; fenêtres avec allège à 1 m et linteau à 2,1 m.
- **Toits** : plats, sans accès. Aucune échelle ni aucun escalier ne laisse croire qu'on peut y monter.
- **Aménagement** : établis, casiers, armoires électriques, rayonnages et caisses à l'intérieur. À l'extérieur, une lampe au-dessus de chaque porte, des boîtiers électriques et des palettes.

### 1.4 Limites

- Chaque limite est un mur visible :
  - blocs de 6,2 m qui retiennent les stocks de la carrière (ouest) ;
  - enceinte du site (sud et nord) ;
  - fond des halls et mur de sortie de la ruelle (est).
- Les collisions invisibles ne commencent qu'au **sommet** de ces murs : on ne peut pas passer par-dessus, mais on ne bute jamais sur un mur invisible dans un espace ouvert. Ce n'était pas le cas sur R2, où les collisions de 18 m se trouvaient 70 cm derrière les murs.

### 1.5 Spawns dynamiques (terminé)

Le système du Lot 17 est conservé. Il fournit déjà :
- 28 points générés sur la navigation ;
- un score selon les ennemis proches, en vue et morts récemment ;
- une rotation des points ;
- une protection de 1,5 s, qui prend fin dès qu'on tire.

Trois ajouts au Lot 18 (`AShooterGameMode`) :
- **Jamais en position de force** : les étages, les toits et les plateformes de guet portent `SF_NoSpawn`, et aucun point n'y est généré.
- **Répartition** : une vague de réapparitions d'une même équipe se répartit sur plusieurs zones. Un point proche (moins de 15 m) d'une apparition de la même équipe dans les 10 dernières secondes est pénalisé.
- **Anticipation** : pour un ennemi qui court à moins de 35 m, la ligne de vue est aussi testée depuis sa position une seconde plus tard. Cela couvre l'ennemi qui s'apprête à passer un angle.
- **Réapparition du joueur.** Elle n'utilisait pas ce système, à cause de deux défauts hérités du Lot 17 :
  - le contrôleur ne se transmettait pas à `SpawnPawnAtPlayerStart` ;
  - le comportement par défaut d'Unreal (`ShouldSpawnAtStartSpot`) renvoyait le joueur à son premier point.

  Les deux sont corrigés. Un point à moins de 10 m de la dernière apparition du joueur est aussi pénalisé. Testé : 4 réapparitions sur 4 points différents, en TDM comme en DM.

### 1.6 Navigation (terminé, testé automatiquement)

- **Reconstruite à chaque génération.** Les bots ne montent ni sur les convoyeurs, ni sur les socles de tours, ni sur les wagons : des volumes `NavArea_Null` l'interdisent.
- **Contrôles du générateur** (tous passés à la dernière génération) :
  - 9 escaliers sur 9 : un sol au sommet, à la hauteur attendue, et un chemin de navigation du bas vers le haut ;
  - 44 portes et fenêtres sur 44 dégagées ;
  - 11 étages ou planchers accessibles depuis les **deux** spawns ;
  - 8 trajets entre les zones (spawn à spawn, grue, sous le convoyeur, ruelle, fond des halls, trémies).

## 2. IA (terminé)

Le détail est dans `Docs/AI.md`, qui contient le tableau complet des quatre difficultés.

- **Nouveaux comportements** (`ShooterAITactics.cpp`) :
  - **Arrêt au contact** : un bot en patrouille, en vérification ou en soutien s'arrête pour combattre. Avant, il tirait en marchant et ne se repositionnait jamais.
  - **Couverture sous le feu** : touché, même en bonne santé, le bot rompt la ligne de vue.
  - **Pas latéral en tirant** (*Strafe*).
  - **Punition** (*Push*) : il se rapproche d'un ennemi qu'il a blessé ou qu'il entend recharger, et le poursuit quand il se cache.
  - **Recherche** (*Search*) : il cherche une cible perdue dans la direction où elle allait, sur deux points, puis l'oublie. Il ne tire jamais à travers un mur.
  - **Réponse à la mort d'un allié** (*Trade*) : les alliés proches apprennent où est le tireur (ils ont entendu l'échange) et le prennent sous un autre angle.
  - **Voies** : chaque bot reçoit une voie (A, B ou C), la moins occupée de son équipe, et préfère ses points de patrouille.
  - **Points de couverture de la map**, fenêtres d'étage comprises, utilisés comme positions de combat. L'accès à pied est vérifié.
- **Difficultés** : 6 nouveaux paramètres par difficulté. Les réglages de visée et de réaction du Lot 17 sont conservés. Il n'y a aucun bonus de PV ni de dégâts.

## 3. Armes (terminé)

Le détail est dans `Docs/WeaponSystem.md`, section 13.

- **Armes grises ou blanches.**
  - **AK47 et AKS** : leurs meshes n'avaient plus aucun matériau. Le moteur affichait son matériau gris par défaut depuis le réimport du Lot 17. Les instances sont réassignées.
  - **Fusil** : le matériau `M_SF_WeaponFinish` reprend ses propres textures (détail, masque métal ou polymère) avec une teinte sombre.
  - **Pistolet** : sa propre texture est assombrie par la teinte de son matériau.
  - Aucune texture n'est remplacée et aucun matériau générique n'est utilisé.
- **Visée**, mesurée sur la géométrie réelle et vérifiée sur capture :
  - **AK47** : ligne de mire à X = +1,3 cm, recalée sur le cran et le guidon ; œil à 36 cm, ce qui supprime les faces tranchées.
  - **AKS** : points recalés au millimètre.
  - **SMG** : nouvelle correction `Aim View Correction` de +0,95°.
  - **SR96** : champ de vision des bras porté à 100.
  - **Fusil et pistolet** : déjà justes.

## 4. Locomotion et animations (partiel)

- **Rien de réécrit** : sans nouvelle animation disponible, le système existant n'a pas été réécrit. Il couvre déjà :
  - la locomotion FPS par Blend Space : marche, course, sprint ;
  - la pose de sprint, le saut et la récupération à l'atterrissage (Lots 8 à 11) ;
  - l'accroupi et le franchissement ALS à la troisième personne (Lot 17).
- **Ce lot apporte** :
  - les réactions aux impacts sur la couche troisième personne (section 5) ;
  - la correction de visée des armes animées par leur pack.
- **Non fait** : de nouvelles animations de transition (démarrage, arrêt, demi-tour) et des animations FPS dédiées aux AK. Les AK utilisent celles du fusil (voir section 11).

## 5. Impacts (terminé)

- **Réactions** (`UShooterHitReactionComponent` et la couche troisième personne) :
  - corps, tête, bras, jambe ;
  - selon la direction du tir et la force du coup ;
  - montée en 60 ms, retour en 0,26 s ;
  - aucun ralentissement du déplacement ni de la visée.
- **Sang** : l'effet du Lot 9 est conservé, une brume rouge sombre de 16 cm sans décal. Le headshot a une brume à peine plus grande (19 cm).
- **Sons d'impact** :
  - les matériaux de Quarry ont maintenant leur matériau physique (31 métal, 9 bois, 11 béton) ;
  - le headshot superpose au choc du corps, joué plus aigu, un claquement métallique ;
  - aucun nouveau fichier son n'a été ajouté.

## 6. HUD (terminé)

- **Indicateur de direction des dégâts** : un arc de 3 segments autour du réticule, orienté vers le tireur par rapport à la vue. Il dure 1,6 s.
- **Alerte munitions faibles** : à 25 % du chargeur, « MUNITIONS FAIBLES · RECHARGER [touche] » en orange. Le message chargeur vide reste en rouge.
- **Classe affichée** au-dessus de l'arme : « CLASSE ASSAUT ».
- **Type des AK** : « FUSIL D'ASSAUT ».
- **Badge de protection de réapparition** au-dessus des PV.
- **Notification d'élimination** : « ENNEMI ÉLIMINÉ · NOM · HEADSHOT ».
- **Identité visuelle** : anthracite, blanc et orange. Aucun logo n'a été ajouté.

## 7. Performances (testé en jeu)

Les mesures sont prises en 1920 × 1080 fenêtré, sur la machine de développement (RTX 4060), en match à 9 bots, joueur compris dans la partie. Les FPS sont la moyenne sur 25 s (presets) ou sur 120 s (matchs).

| Mesure | Quarry R3 | Industrial |
|---|---|---|
| Preset ÉLEVÉ, 9 bots | **84,9** | **80,8** |
| Preset ULTRA, 9 bots | **70,1** | **70,8** |
| Match de 120 s, preset du joueur, Normal | 73,4 | — |
| Match de 120 s, preset du joueur, Élite | 77,5 | 70,3 |

- **Plafond de décals.** Quand les bots ont commencé à s'arrêter pour combattre (section 2), R3 en ULTRA est passée sous les 60 FPS (59,5). Le profil CSV montrait un fil de rendu chargé et plus de draw calls ; l'IA, elle, ne coûtait presque rien. Le plafond de 64 trous de balle a ramené R3 à 70 FPS en ULTRA.
- **Mesures plus anciennes.** Les matchs Facile et Difficile du graphique (62 et 63 FPS) ont été mesurés avant ce plafond.
- **À-coups.** Les à-coups ponctuels (image la plus longue de 43 à 130 ms) apparaissent au premier tir de chaque arme et à la première apparition des effets. C'est la compilation des shaders, déjà connue depuis le Lot 8.
- **Taille de la map** : R3 compte 836 meshes, 25 lumières (8 avec ombres) et 7 bâtiments. L'éclairage intérieur se fait par lampes sans ombres.

## 8. Tests exécutés

Toutes les exécutions passent par la sonde `Tools/Tests/lot18_probe.py`, dans le jeu réel (`-game`, 1920 × 1080), **une seule instance à la fois** :
- elle reprend les tests du Lot 17 (notés `17.x`) et ajoute ceux du Lot 18 (notés `18.x`) ;
- tes réglages (`GameUserSettings.ini`) sont restaurés après chaque exécution.

Quatre séries ont été lancées. Les séries suivantes ont corrigé les défauts trouvés, dans le jeu comme dans la sonde.

**Résultat de la dernière exécution de chaque test : 200 contrôles réussis, 1 échec.**

| Exécution | Ce qui est testé | Résultat |
|---|---|---|
| M1 (menu, Lot 17) | 3 entrées du menu, écran opérateur, 6 skins en aperçu 3D, profil sauvegardé, ÉLITE dans la configuration, choix d'armes par classe, AK47 + pistolet et skin FSB en partie | 19 / 19 |
| P1 | Relance du jeu : skin et arme de classe relus depuis le profil | 2 / 2 |
| W3 (armes) | Les 6 armes : matériau réellement rendu (aucun matériau par défaut), rechargement, captures hanche / visée / tir / rechargement / sprint | 19 / 19 (*) |
| WR (armes, Lot 17) | AK47 : tir, recul (3,75°), son propre à chaque tir, rechargement. AKS : tir, recul, son. SR96 : nouveau son et sons de culasse. Classe changée après la mort. Fusil et pistolet inchangés | 12 / 13 (**) |
| H1 (impacts) | Réaction corps, tête, bras et jambe ; son corps, son du headshot superposé ; impacts bois, métal et béton ; indicateur de dégâts | 11 / 11 |
| MAP (R3) | 9 escaliers montés à pied jusqu'à leur étage, 14 portes franchies, 30 fenêtres (vue dégagée depuis le joueur), 4 limites poussées en sautant pendant 4 s | 57 / 57 |
| LOS (R3) | Lignes de vue vers les cours de spawn depuis 1 319 positions accessibles, dont 63 en hauteur ; part de la map vue depuis les positions fortes | 4 / 4 |
| SP_TDM / SP_DM | Points dynamiques ; camping de la base ennemie ; rotation ; réapparitions du joueur | 6 / 6 et 6 / 6 |
| D_* (4 duels) | Repérage dans le champ de vision, pas d'acquisition instantanée, jamais 100 % de précision | 3 / 3 par difficulté |
| AI_* (5 matchs) | Bots en mouvement, aucun bot immobile plus de 10 s, cerveau actif, éliminations, FPS ≥ 60, répartition sur les 3 voies | 6 / 6 par match |
| L1 / L2 (locomotion) | R3 et Industrial : accroupi, sprint, saut, glissade ; **vault, mantle et escalade réels** depuis la touche de saut | 10 / 10 et 8 / 8 |
| PERF_R3 / PERF_Ind | 60 FPS ou plus en ÉLEVÉ et en ULTRA, 9 bots | 2 / 2 et 2 / 2 |

- (*) Le contrôle « ligne de mire au centre en visée » est **tautologique**. Le composant de ressenti aligne exactement les points configurés, qui tombent donc toujours au centre. L'alignement réel sur la géométrie a été vérifié **sur les captures** (capture 10).
- (**) Dégâts de l'AK47 : 28 sur un membre et 34 au corps ont été observés, conformes au réglage. Le tir visé à la tête a touché le corps à cause de la dispersion de l'arme : **les 58 dégâts à la tête n'ont pas été observés dans ce test.**

### Mesures des bots (capture 18)

| Mesure | FACILE | NORMAL | DIFFICILE | ÉLITE |
|---|---|---|---|---|
| Duel : repérage (moyenne de 4 essais) | 1,21 s | 0,53 s | 0,32 s | 0,21 s |
| Duel : premier coup au but | 1,59 s | 1,43 s | 0,93 s | 0,54 s |
| Duel : précision | 28 % | 26 % | 25 % | 26 % |
| Match : éliminations par minute (9 bots) | 22,0 | 22,0 | 23,5 | 25,5 |
| Match : contournements | 0 | 5 | 6 | 6 |
| Match : poussées | 1 | 2 | 3 | 3 |
| Match : réponses à la mort d'un allié | 0 | 1 | 3 | 1 |
| Match : bots immobiles plus de 10 s | 0 | 0 | 0 | 0 |

**Lecture honnête de ces mesures :**
- **Ce qui distingue nettement les difficultés** : la vitesse de repérage et le délai avant le premier coup au but (×3 entre Facile et Élite), ainsi que les décisions (contournements, poussées).
- **La précision mesurée en duel ne se distingue pas** : à 20 m, la dispersion de l'arme domine l'erreur de visée.
- **Les nouveaux comportements se déclenchent rarement en match de 120 s** : pas latéraux de 0 à 1, couvertures sous le feu de 0 à 2, recherches 0. Un échange se règle souvent en moins d'une seconde, avant la décision suivante du bot (0,45 s en Élite). Le code est en place et testé par compilation ; sa fréquence d'apparition reste à régler (section 12).

### Défauts trouvés et corrigés par les tests

| Défaut | Correction |
|---|---|
| AK47 et AKS gris (matériaux perdus au réimport du Lot 17) | Matériaux réassignés |
| Cran de mire de l'AK47 décalé de 87 px, faces tranchées en visée | Points recalés, œil à 36 cm |
| Visée du SMG 21 px trop basse | `Aim View Correction` +0,95° |
| Le joueur réapparaissait toujours au même point (deux défauts hérités du Lot 17) | Contrôleur transmis, `ShouldSpawnAtStartSpot` désactivé, point proche du dernier pénalisé |
| Les bots tiraient en marchant et ne se repositionnaient jamais | Arrêt au contact |
| Temps de repérage moyen des bots faux (compteur du Lot 17) | Corrigé |
| Meubles devant 5 fenêtres d'étage | Déplacés, map régénérée |
| R3 sous 60 FPS en ULTRA avec les nouveaux bots | Plafond de 64 décals |

Plusieurs tests du Lot 17 étaient eux-mêmes faux et n'avaient jamais pu tourner jusqu'au bout : rotation des spawns, franchissements réels, duel, reprise du mouvement. Ils ont été corrigés et ont tous tourné.

## 9. Ce qui n'a pas pu être testé automatiquement

- **Ressenti** : poids des déplacements, recul agréable, lisibilité des combats et des sons. Cela relève du jeu à la main.
- **Les sons à l'oreille.** La sonde vérifie le **son joué** (journal audio), pas son rendu.
- **L'effet de sang** : il est visible sur les captures de réaction (13), mais son « juste niveau » est une appréciation.
- **Les manettes.**
- **Industrial** : aucun test spécifique à sa géométrie n'a été lancé, puisqu'elle n'a pas été modifiée. Les essais génériques y passent tous : locomotion, match Élite, performances.
- **Les menus d'options graphiques** : les presets ont été appliqués par la console du moteur, pas par le menu (testé au Lot 16).

## 10. Captures (`Docs/LOT18_captures/`)

Toutes les captures sont réelles : vues de revue du générateur dans l'éditeur, ou captures en jeu de la sonde.

| # | Fichier | Contenu |
|---|---|---|
| 01–02 | `r3_overview`, `r3_topdown` | R3 vue d'ensemble et vue de dessus |
| 03 | `r3_lanes` | Les 3 voies et le hall |
| 04 | `r3_buildings` | Poste de guet, maison des pompes, atelier (extérieur, escalier intérieur) |
| 05 | `r3_ingame_floors` | En jeu : arrivée en haut des escaliers, étages, tir par une fenêtre |
| 06 | `r3_limits` | Les 4 limites, joueur poussé contre elles |
| 08 | `dynamic_spawn` | Spawns réels d'une partie, puis camping de la base ennemie |
| 09 | `weapons_materials_hip` | Les 6 armes à la hanche, avec leurs matériaux |
| 10 | `weapons_ads_center` | Visée des 6 armes, centre de l'écran agrandi |
| 11 | `weapons_before_after` | Fusil blanc (Lot 16) et AK47 décalé (début du lot), puis corrigés |
| 12 | `weapons_states` | Tir en visée, rechargements, sprint |
| 13 | `hit_reactions` | Réaction à un tir au corps et à un headshot (ralenti ×0,15) |
| 14 | `impacts_surfaces` | Impacts bois, métal, béton |
| 15 | `hud_damage_indicator` | HUD : indicateur de dégâts, classe, PV |
| 16–17 | `bots_by_difficulty`, `bots_cover` | Bots en combat, de Facile à Élite, et sur Industrial |
| 18 | `ai_stats` | Graphique des mesures par difficulté |
| 19 | `performance` | Graphique des FPS |
| 20 | `locomotion` | Accroupi (vue FPS et troisième personne), vault, mantle |
| 21 | `menu_non_regression` | Menu : opérateur FSB, classe Assaut avec AK47 |

La vignette de Quarry dans le menu a été recapturée depuis R3 (`T_UI_Map_QuarryOutpost`).

## 11. Ce qui donne encore une impression de prototype (analyse)

Constats tirés du jeu et des captures, par ordre d'impact :

1. **Le fusil et le pistolet du template.** Ce sont des modèles stylisés aux formes simples. Leur finition sombre les rend sobres, mais ils restent nettement moins détaillés que l'AK47, l'AKS, le SMG et le SR96. Les remplacer demande de nouveaux modèles, ce que le lot excluait (aucun achat).
2. **Les animations FPS des AK.** Ils empruntent celles du fusil : tenue et rechargement. Le rechargement ne correspond pas exactement à leur chargeur courbe.
3. **Les transitions de locomotion.** Il n'existe ni démarrage, ni arrêt, ni changement d'appui animés. Le poids vient des réglages de mouvement et des effets procéduraux, pas d'animations dédiées.
4. **Les bâtiments construits.** Leurs murs, planchers et escaliers sont réels, mais leurs toits sont plats, en planches. Ils sont propres, mais vus de loin, ce sont des volumes simples (voir la vignette du menu).
5. **Les halls du pack.** Ils restent de grands volumes d'un seul niveau, avec un quai de chargement et des fenêtres hautes décoratives.
6. **L'exposition automatique.** Sous le toit du poste de guet, face au ciel, l'arme paraît très claire (capture 05). C'est l'adaptation de l'exposition, pas un matériau ; un réglage de post-process par zone reste à faire.

## 12. Défauts restants et points ouverts

- **Comportements Élite rares.** Le pas latéral, la couverture sous le feu, la recherche et la réponse à un allié existent, mais se déclenchent 0 à 3 fois par match de 2 minutes. Les combats se règlent trop vite pour qu'un bot décide entre deux tirs. Une suite logique : évaluer ces réactions sur l'événement (tir reçu, cible perdue) plutôt qu'au rythme des décisions.
- **Précision des bots.** À 20 m, elle ne varie pas avec la difficulté (25 à 28 %), car la dispersion de l'arme domine. L'écart de difficulté vient surtout de la vitesse de repérage et de réaction.
- **Dégâts de l'AK47 à la tête** : non observés dans le test automatique, à cause de la dispersion. Les dégâts au corps (34) et aux membres (28) sont observés.
- **Un bot coincé hors de la navigation** a été vu une fois sur R3 : le watchdog l'a dégagé par petits sauts répétés. Sa position est désormais écrite dans le journal (`stuck off the navigation at X,Y,Z`), pour localiser l'endroit et le corriger.
- **À-coups au premier tir de chaque arme** (compilation des shaders), connus depuis le Lot 8.
- **Fichier de profil.** `Saved/SaveGames/SF_Profile.sav` a été écrit par les tests (skin FSB, AK47). Il a été supprimé à la fin du lot, après une copie dans `D:\StrikeForce_Storage\Snapshots\Lot18_pre\SF_Profile.test.sav`. Le jeu repartira donc des choix par défaut.
- **Multijoueur** : non concerné par ce lot.

## 13. À vérifier toi-même dans le jeu

1. **Menu.**
   - JOUER : QUARRY OUTPOST est la première carte, avec sa nouvelle vignette.
   - Lance une partie en TDM, 9 bots, ÉLITE, puis une en FACILE. La différence doit se sentir : repérage, premier coup au but, contournements.
2. **Bâtiments.**
   - Monte à l'étage d'un atelier et du bâtiment des opérations, puis sur un poste de guet.
   - Tire par les fenêtres.
   - Vérifie qu'aucun escalier ne mène au vide et qu'aucune fenêtre n'est bouchée.
3. **Limites** : longe le mur ouest de la carrière et la sortie de la ruelle ; aucun mur invisible ne doit se trouver dans un espace ouvert.
4. **Spawns** : meurs plusieurs fois. Tu dois réapparaître à des endroits différents, jamais face à un ennemi.
5. **Armes**, l'une après l'autre (classe Assaut : fusil, puis AK47 ; classe Éclaireur : SMG, puis AKS ; Sniper : SR96 ; pistolet) :
   - visée : le cran et le guidon doivent être alignés au centre ;
   - AK47 : l'arrière du couvercle occupe le bas de l'écran, c'est voulu ;
   - SR96 : sa taille à l'écran ;
   - couleurs : plus aucune arme blanche ou grise.
6. **Impacts**, en tirant sur un bot :
   - la petite réaction du corps ;
   - la brume rouge discrète ;
   - le son d'un headshot, différent d'un tir au corps ;
   - les sons sur bois (ateliers), métal (tours, camions) et béton (blocs).
7. **HUD** :
   - l'indicateur de dégâts en arc autour du réticule ;
   - « MUNITIONS FAIBLES » sous 25 % du chargeur ;
   - « CLASSE … » au-dessus de l'arme ;
   - « PROTECTION DE RÉAPPARITION » au moment d'apparaître.
8. **Industrial** : une partie rapide, pour confirmer que rien n'a changé.

## 14. Fichiers du lot

### Nouveaux fichiers

- **C++** :
  - `Animation/ShooterHitReactionComponent.h/.cpp`.
- **Outils** :
  - `Tools/MapBuilders/build_quarry_outpost_r3.py` (générateur R3) ;
  - `Tools/MapBuilders/analyze_quarry_kit.py` (audit du kit) ;
  - `Tools/AssetSetup/setup_lot18_assets.py` (matériaux des AK, finition du fusil, matériaux physiques de Quarry) ;
  - `Tools/AssetSetup/setup_lot18_weapons.py` (visée, SR96, pistolet).
- **Tests** :
  - `Tools/Tests/lot18_probe.py` ;
  - `lot18_weapon_material_audit.py` ;
  - `lot18_weapon_sight_audit.py` ;
  - `lot18_read_feel.py` ;
  - `lot18_map_preview.py`.
- **Assets** :
  - `Content/Maps/L_QuarryOutpost_R3.umap` ;
  - `Weapons/Shared/Materials/M_SF_WeaponFinish` ;
  - `Weapons/Rifle/Materials/MI_SF_Rifle_Finish`.
- **Documentation** :
  - `Docs/AI.md` ;
  - `Docs/LOT18_FINAL_REPORT.md` ;
  - `Docs/LOT18_captures/` ;
  - `Docs/LOT17_OPERATORS_WEAPONS_LOCOMOTION_AI_REPORT.md`.

### Fichiers modifiés

- **C++** :
  - `AI/ShooterAITactics.cpp`, `AI/ShooterAIController.h/.cpp` ;
  - `ShooterMatchTypes.h`, `ShooterBalanceData.cpp` ;
  - `ShooterGameMode.h/.cpp` ;
  - `ShooterPlayerController.cpp` ;
  - `ShooterCharacter.h/.cpp`, `AI/ShooterNPC.h/.cpp` ;
  - `Animation/ShooterTPTraversalAnimInstance.h/.cpp` ;
  - `Weapons/ShooterWeaponTypes.h`, `Weapons/ShooterWeaponFeelComponent.h/.cpp`, `Weapons/ShooterImpactFX.cpp`, `Weapons/ShooterProjectile.h/.cpp` ;
  - `UI/ShooterWeaponHUD.h/.cpp`, `UI/ShooterMatchHUD.cpp` ;
  - `StrikeForceGameInstance.cpp`.
- **Assets** :
  - `SKM_SF_AK47` et `SKM_SF_AKS` (slots de matériaux) ;
  - `SKM_Rifle` et `SM_Rifle` (finition) ;
  - `MI_Weapon_Pistol` (teinte) ;
  - `BP_ShooterWeapon_AK47`, `_AKS`, `_SMG`, `_SR96` (réglages de visée) ;
  - les instances de matériaux de `Environment/Quarry/Materials` (matériau physique) ;
  - `UI/Menu/T_UI_Map_QuarryOutpost` (vignette).
- **Documentation** :
  - `Docs/Maps/QuarryOutpost.md` ;
  - `Docs/WeaponSystem.md` (section 13) ;
  - `Docs/FPAnimation.md` ;
  - `Docs/Audio.md` (section 12).

### Non modifié

- Industrial.
- `L_QuarryOutpost` (R1) et `L_QuarryOutpost_R2`.
- `Config/DefaultEditor.ini`.
- Les sources des packs (Quarry, Warehouse, ALS).

### Régénérer R3

Avec l'éditeur fermé :

```
UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities
    -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/MapBuilders/build_quarry_outpost_r3.py" -unattended -nosplash
```

La génération dure environ 5 minutes, navigation et contrôles compris.
