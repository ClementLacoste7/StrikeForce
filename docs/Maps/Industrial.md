# Map Industrial

Première map de Strike Force, conçue pour du 5 contre 5 : un complexe logistique industriel compact, organisé autour de trois voies.

- **Map** : `Content/Maps/Industrial.umap` (`/Game/Maps/Industrial`).
- **Matériaux du blockout** : `Content/Environment/Industrial/Materials/`.
- **Assets réalistes** : `Content/Environment/Warehouse/` (pack Quixel Megascans *Warehouse*, Lot 6).
- **Générateurs** :
  - `Tools/MapBuilders/build_industrial.py` : le level design (blockout) ;
  - `Tools/MapBuilders/art_pass_industrial.py` : le passage artistique, appliqué par-dessus (section 8).
- **GameMode** : `BP_ShooterGameMode`, défini dans les World Settings de la map.

> **État actuel : blockout habillé (Lot 6).** La géométrie de jeu reste celle du blockout du Lot 4 : murs, conteneurs, passerelles et couvertures sont toujours des formes simples, aux mêmes dimensions et avec les mêmes collisions.
>
> Ce qui a changé :
> - leurs matériaux sont désormais des textures scannées (béton, tôles, métal peint, rouille) ;
> - de nombreux accessoires du blockout ont été remplacés par de vrais modèles 3D : fûts, lampes, établis, casiers, palettes, cargaisons bâchées ;
> - des racks, étagères, équipements électriques, chemins de câbles et décals habillent les bords des zones de jeu.

## 1. Plan

Axe X : axe d'attaque. L'équipe 0, celle du joueur, est à l'ouest (−X) et l'équipe 1, celle des bots, à l'est (+X). La map est symétrique par rapport au plan X = 0 : chaque équipe dispose exactement des mêmes chemins.

```
 Y
 ▲  +3200 ┌───────┬──────────────────────────────────────────────────┬───────┐
 │        │       │ VOIE C — PIPE YARD / CATWALKS                    │       │
 │        │ SPAWN │   tank platform ═ pont ═ catwalk le long du mur  │ SPAWN │
 │        │ ÉQ. 0 │   escaliers : bout, milieu, plateforme           │ ÉQ. 1 │
 │  +1500 │ (BAY  ├──┬─────────── mur nord, porte haute x=0 ──────┬──┤ (BAY  │
 │        │  01)  │  │ VOIE B — WAREHOUSE 03                       │  │  02)  │
 │        │       │  │  conteneurs · racks · presse centrale ·     │  │       │
 │        │ 8 PS  │  │  mezzanine (étage) au nord                  │  │ 8 PS  │
 │  −1500 │       ├──┴─────────── mur sud, 3 portes ──────────────┴──┤       │
 │        │       │ VOIE A — CONTAINER YARD / BUREAUX                │       │
 │        │       │  3 couloirs parallèles, bureau B2 au centre      │       │
 │  −3200 └───────┴──────────────────────────────────────────────────┴───────┘
        −4600   −3200  −2600                    0               2600   3200   4600  → X
                 mur   couloir
               de spawn d'approche
```

Les dimensions jouables sont d'environ **92 m × 64 m**. Il y a environ 82 m entre les deux spawns. Il faut à peu près **7 secondes de course** pour atteindre le milieu de la map, à 600 cm/s.

### Voie A : container yard et bureaux (combats rapprochés, côté gauche de l'équipe 0)

Une rangée centrale de conteneurs et le bureau B2 découpent la voie en **trois couloirs parallèles** :

- **Couloir intérieur**, le long de l'entrepôt : 3,8 à 6,6 m de large, avec une barrière en béton qui réduit le passage.
- **Traversée du bureau** : deux pièces reliées par une porte, avec des portes à l'ouest, à l'est et deux au nord, ainsi que des fenêtres au sud. Bureaux et casiers servent de couverture.
- **Couloir extérieur**, le long du mur d'enceinte : 5 à 7,8 m de large, avec un conteneur plaqué contre le mur, un groupe électrogène, des caisses et des fûts.

Des passages entre les conteneurs (2,5 m et 5 m) permettent de passer d'un couloir à l'autre et de contourner l'adversaire. Les angles de tir restent courts : c'est la voie du pistolet et du fusil à courte distance.

### Voie B : Warehouse 03 (moyenne distance, zone emblématique)

Grand entrepôt de 52 m × 30 m, avec un toit à 11 m, des fermes métalliques, trois bandes de puits de lumière et un pont roulant de 10 tonnes.

- **Presse hydraulique au centre** : elle sépare l'entrepôt en deux routes, au nord et au sud.
- **Lignes de vue cassées** par deux conteneurs et un rack à palettes de chaque côté. On peut tirer à travers les étagères du rack, mais pas le traverser.
- **Couvertures basses** pour traverser les zones ouvertes : barrière en béton, caisses, palettes et chariot élévateur.
- **Mezzanine** au nord, à 4 m de haut. C'est la position dominante sur le sol de l'entrepôt, mais elle reste contestable :
  - elle est **accessible de trois côtés** : deux escaliers intérieurs et la porte haute qui donne sur la passerelle de la voie C ;
  - son parapet arrive à hauteur de poitrine et laisse la tête exposée ;
  - le lance-grenades y est posé : arme forte sur position forte, donc zone de contestation.
- **Entrées** :
  - côté spawn, une grande porte de chargement et une porte de service ;
  - au sud, trois portes vers la voie A ;
  - au nord, deux portes au sol et une porte haute vers la voie C.
- **Spawns protégés** : un camion stationné devant chaque porte de chargement bloque la ligne de vue qui traverse tout l'entrepôt jusqu'au spawn adverse.

### Voie C : pipe yard et passerelles (verticalité, contournement, côté droit de l'équipe 0)

- **Au sol** : allée de tuyauteries, réservoir de stockage avec une poche de contournement derrière, collecteur de tuyaux à hauteur de taille, rack de tuyaux en hauteur, fûts et caisses. Un passage couvert court sous la passerelle principale.
- **En hauteur, à 4 m** :
  - passerelle principale le long du mur de l'entrepôt, de 46 m ;
  - **pont** qui traverse l'allée au centre ;
  - **plateforme des cuves** contre le mur d'enceinte.
- **Accès à l'étage, cinq de chaque côté** :
  1. escalier de bout, depuis le couloir d'approche du spawn ;
  2. escalier du milieu, depuis l'allée ;
  3. escalier de la plateforme des cuves ;
  4. porte haute de la mezzanine, au centre ;
  5. escaliers intérieurs de la mezzanine, au centre.
- **La hauteur procure un avantage sans dominer** :
  - les garde-corps laissent passer les tirs ;
  - le passage sous la passerelle, le rack de tuyaux et les cuves sous la plateforme protègent les joueurs restés au sol ;
  - chaque position haute peut être prise de plusieurs côtés.

### Spawns et couloirs d'approche

- **Zone de spawn** : chaque équipe a une zone de 14 m × 64 m, avec un auvent de quai, un camion stationné, un marquage au sol à la couleur de l'équipe (bleu ou rouge) et un panneau « BAY 01 » ou « BAY 02 ».
- **Mur de spawn** : 3,5 m de haut, on ne peut pas voir par-dessus. Il comporte **4 sorties** : une vers la voie A, deux vers le couloir d'approche central et une vers la voie C.
- **Écrans** : un conteneur ou un mur derrière chaque sortie empêche de tirer dans le spawn depuis l'extérieur.
- **Couloir d'approche** de 6 m entre le mur de spawn et l'entrepôt : il relie les trois voies du côté de chaque équipe, pour les rotations.
- **8 `PlayerStart` par équipe**, tagués `Team0` et `Team1` dans leur propriété *Player Start Tag*. Cela suffit pour le 5 contre 5, avec trois points de marge.

## 2. Gameplay

| Élément | Valeur |
|---|---|
| GameMode | `BP_ShooterGameMode` (World Settings → GameMode Override) |
| Spawns de l'équipe 0 (joueur) | 8 `PlayerStart`, tag `Team0`, à l'ouest |
| Spawns de l'équipe 1 (bots) | 8 `PlayerStart`, tag `Team1`, à l'est |
| Bots au départ | 3 `BP_ShooterNPC` dans le spawn de l'équipe 1 |
| Ramassages | Lance-grenades sur la mezzanine, fusils dans les deux pièces du bureau, pistolet dans l'allée de la voie C |

**Spawns par équipe** : ce changement a été ajouté au C++ pendant ce lot, dans `AShooterGameMode`.

- Un `PlayerStart` dont le *Player Start Tag* vaut `Team0` ou `Team1` est réservé à cette équipe.
- L'équipe est lue sur la classe du pion : `TeamByte` de `AShooterCharacter` ou de `AShooterNPC`.
- Les `PlayerStart` situés à moins de `SafeSpawnDistance` (15 m) d'un ennemi vivant ne sont utilisés qu'en dernier recours.
- **Sans `PlayerStart` tagué** pour l'équipe, comme dans `Lvl_Shooter`, tous les `PlayerStart` restent utilisés : le comportement précédent est inchangé.

Pour ajouter un bot : sélectionner un `Bot_Team1_*` dans le World Outliner, puis Ctrl+D pour le dupliquer et le déplacer dans le spawn de l'équipe 1. Les réapparitions utilisent automatiquement les `PlayerStart` `Team1`.

## 3. Navigation des bots

- Un `NavMeshBoundsVolume` couvre toute la zone jouable, du sol jusqu'au-dessus des passerelles, de Z −100 à Z 700.
- **Escaliers** : marches pleines de 20 cm de haut pour 30 cm de profondeur. La pente est de 34°, sous la pente maximale du NavMesh (44°), et la hauteur de marche reste sous la marche maximale du personnage (45 cm).
- **Passages** : 1,5 m minimum. Le rayon de l'agent de navigation est de 34 cm.
- **Collisions sans effet sur la navigation** : les éléments décoratifs (nervures de conteneurs, poteaux de garde-corps, fermes du toit, câbles, lampes) n'ont pas de collision et n'affectent pas la navigation.
- **Objets ronds** (cuves, fûts, tuyaux) : ils bloquent grâce à des boîtes de collision invisibles. Leur forme simple garantit une navigation propre.
- **Rack à palettes** : la première étagère est à 1 m. L'agent de navigation mesure 1,44 m : il ne cherche donc pas à passer dessous, pas plus que le joueur.

Le générateur reconstruit le NavMesh, puis teste 17 trajets entre les spawns et chaque zone de la map. Les résultats sont donnés dans la section « Vérifications ».

### Errance des bots : points `BotRoamPoint`

Le StateTree des bots (`ST_Shooter`) fait errer chaque bot autour de sa position, avec l'EQS `EQS_FindRoamLocation`. Sur Industrial, avec des spawns fermés par un mur, les bots ne quittaient donc jamais leur zone de départ. Les tests en jeu l'ont montré : 11 m de déplacement au maximum en 3 minutes.

Pour corriger cela sans modifier le StateTree ni l'EQS, la map contient **28 `TargetPoint` tagués `BotRoamPoint`** répartis dans les trois voies : au sol, sur la mezzanine, la passerelle, le pont et la plateforme des cuves. Il n'y en a aucun dans les spawns.

`AShooterAIController::MoveTo` redirige vers ces points les déplacements d'errance du StateTree, c'est-à-dire les déplacements vers une position faits sans cible et sans perception d'un ennemi depuis 8 s. Le bot va vers un point tiré au hasard, choisi de préférence à plus de 18 m, avec un écart aléatoire de 4 m. Quand il l'atteint, il en choisit un autre.

- **Non concernés :** le combat, le placement de tir et l'investigation après perception ne sont jamais redirigés.
- **Sans `BotRoamPoint`,** comme dans `Lvl_Shooter`, le comportement est identique à l'origine.
- **Réglages :** dans `BP_ShooterAIController`, catégorie *Roaming*.
- **Ajouter un point d'errance :** placer un `Target Point` (Place Actors → Basic), puis ajouter le tag `BotRoamPoint` dans Details → Actor → Tags.

## 4. Éclairage et ambiance

Tout l'éclairage est dynamique, avec Lumen, déjà activé dans le projet. Il n'y a aucun light build à faire.

- **Soleil** de fin d'après-midi, chaud, bas et venant du sud-ouest. Il passe par les puits de lumière et les fenêtres hautes de l'entrepôt, et projette l'ombre du mur d'enceinte sur la voie A.
- **Atmosphère** : SkyLight en capture temps réel, SkyAtmosphere et brouillard de hauteur avec brouillard volumétrique léger, pour donner du volume aux rayons de soleil.
- **Lampes suspendues de l'entrepôt** : 16 lampes à 8,6 m de haut, de couleur blanc chaud. **Seules 8 projettent des ombres.**
- **Voie A** : projecteurs au sodium sur le mur sud, et néons froids dans le bureau.
- **Voie C** : néons sous la passerelle, lampes LED froides sur le mur nord et lampe sodium sur la plateforme des cuves.
- **Spawns** : projecteurs sous l'auvent. Couloirs d'approche : lampes de quai.
- **Post-process global** : bloom léger, vignettage et léger étalonnage (saturation 0,92, contraste 1,06, ombres légèrement froides).

**Lot 6** : 6 lumières d'appoint sans ombre ont été ajoutées, deux sous la mezzanine et quatre appliques sur la façade sud de l'entrepôt (couloir intérieur de la voie A). Les abat-jour des lampes suspendues ne projettent pas d'ombre : la lumière sort donc toujours de la lampe.

Les contrastes alternent une voie A ensoleillée, un entrepôt plus sombre éclairé par les lampes et une voie C dans la pénombre sous la passerelle. Les intensités sont choisies pour que les personnages restent visibles partout. **À valider à l'œil en jeu** : si une zone est trop sombre, augmenter l'intensité de la lampe correspondante (dossier `Industrial/…/Lights` du World Outliner).

## 5. Performances

- **Meshes** :
  - `SM_Cube` et `SM_Cylinder` sont des meshes **Nanite** de quelques dizaines de triangles ;
  - le cube centré de l'engine ne sert qu'aux poutres inclinées ;
  - ils sont tous en mobilité **Static**.
- **Collisions** : boîtes simples. Les éléments purement décoratifs n'ont **aucune collision** et sont exclus de la navigation.
- **Ombres** :
  - les petits objets décoratifs (nervures, néons, marquages au sol) ne projettent pas d'ombre ;
  - **18 lumières sur 41 projettent des ombres**, soleil compris ;
  - les lumières sans ombres n'éclairent pas le brouillard volumétrique, ce qui évite les fuites de lumière et réduit le coût.
- **Matériaux** :
  - les instances (`MI_IND_*`) héritent des matériaux existants `M_PrototypeGrid` et `M_FlatCol` ;
  - les deux nouveaux matériaux maîtres sont très simples : `M_IND_Emissive` est unlit, et `M_IND_HazardStripes` génère des bandes procédurales en coordonnées monde, sans texture.
- **Pas de World Partition** : pour une map compacte en un seul niveau, le streaming n'apporte rien. Le fichier `.umap` contient tous les acteurs.
- **Volume** : environ 1 340 acteurs, dont 1 209 meshes statiques, 18 boîtes de collision invisibles, 41 lumières et 28 points d'errance. La map pèse 3,5 Mo et les matériaux 0,3 Mo.
- **Mesure Lot 4 (blockout)** : 117 FPS en moyenne, sur RTX 4060 et i7-14700F. Le 1 % le plus lent est à 77 FPS et la pire image à 20,8 ms. La mesure a duré 40 s en `-game`, caméra du joueur immobile dans son spawn et bots en mouvement.
- **Lot 6 (après habillage)** :
  - **volume** : 463 acteurs ajoutés (396 meshes, 61 décals, 6 lumières), 47 lumières au total dont toujours 18 avec ombres ;
  - **poids** : la map pèse 4,9 Mo ;
  - **mesure** : environ **111 FPS** en moyenne en 1920 × 1080 (9,0 ms par image, 99e centile 12,5 ms, pire image 17 ms), en `-game` avec les bots. Elle combine 40 s de vue fixe depuis le spawn, puis 8 s dans chacune de sept zones habillées, où le joueur est téléporté. La zone la plus lourde, l'allée des tuyauteries, tourne à 106 FPS.
  - Les meshes du pack sont tous en **Nanite**, et leurs textures sont réduites à 2048 ou 1024 px (section 8).

## 6. Vérifications effectuées

| Vérification | Méthode | Résultat |
|---|---|---|
| Navigation | 17 trajets calculés dans l'éditeur, depuis les spawns vers chaque zone, y compris les niveaux hauts | 17 sur 17 complets, aucun partiel |
| Pathfinding en jeu | Chemins calculés depuis la position des bots, pendant une partie lancée en `-game` | Complets, de 50 à 100 m |
| Cycle de match | Partie de 4 minutes en `-game`, joueur immobile | Match démarré avec `BP_ShooterGameMode`. Un bot tue le joueur : score 0-1, réapparition sur un `PlayerStart` `Team0`, chronomètre en cours |
| Errance des bots | Positions relevées toutes les 5 s pendant 3 à 4 minutes | Les 3 bots passent par les voies A, B et C, la mezzanine et les passerelles, jusqu'à 82 m de leur départ |
| HUD | Captures en jeu (`shot showui`) | Score, chrono, panneau `RIFLE 40 / 120` et réticule affichés |
| Non-régression | Partie de 60 s sur `Lvl_Shooter` | Spawns et errance d'origine inchangés |
| **Lot 6** : navigation | Les 17 trajets, plus un trajet vers chacun des 28 points d'errance et depuis chacun des 16 PlayerStarts, après reconstruction du NavMesh | Tous complets |
| **Lot 6** : errance | Partie de 150 s en `-game` | Les 3 bots parcourent les voies A, B et C, la mezzanine et les passerelles |
| **Lot 6** : performances | `-game` en 1920 × 1080, vue fixe puis tournée de sept zones | 111 FPS en moyenne, pire image 17 ms |

Ces tests ont été faits **sans joueur humain** : le personnage restait immobile dans son spawn. Le tir, la visée, le rechargement, les ramassages, la montée des escaliers par le joueur et les combats dans chaque voie restent à valider manette ou souris en main.

## 7. Regénérer ou modifier la map

**Modification à la main dans l'éditeur.** Les modifications manuelles sont possibles et normales. Les acteurs générés portent le tag `SF_Industrial`.

**Relancer le générateur** reconstruit les acteurs tagués et **conserve ceux ajoutés à la main**. En revanche, toute modification faite sur un acteur tagué est perdue. Pour garder une modification sur un acteur généré, retirer le tag `SF_Industrial` de cet acteur avant de relancer.

Commande, éditeur fermé :

```
"C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe" "C:\Dev\Projects\StrikeForce\StrikeForce.uproject" -EnablePlugins=PythonScriptPlugin -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/MapBuilders/build_industrial.py"
```

Variables d'environnement optionnelles :

- `SF_BUILD_REPORT` : fichier de rapport ;
- `SF_SCREENSHOTS` : dossier des captures de contrôle ;
- `SF_QUIT_EDITOR=1` : ferme l'éditeur à la fin.

Le plugin Python est activé **uniquement en ligne de commande** : le fichier `.uproject` n'est pas modifié.

**Si l'éditeur est déjà ouvert** : activer d'abord le plugin *Python Editor Script Plugin* (Edit > Plugins), puis passer par File > Execute Python Script. L'activation du plugin modifie le fichier `.uproject`.

## 8. Passage artistique (Lot 6)

### Pipeline des assets

Le pack Quixel Megascans *Warehouse* contient les éléments ci-dessous. Depuis le 2026-11-05, il se trouve sur le SSD externe : `D:\StrikeForce_Storage\AssetSources\Warehouse\Warehouse`, auparavant `Documents\Warehouse`. Les outils le trouvent grâce à la variable d'environnement utilisateur `SF_WAREHOUSE_PACK` :

- 56 modèles FBX ;
- 29 jeux de textures seules : surfaces tileables et décals.

Ses dossiers portent des identifiants Megascans opaques. Les modèles ont été identifiés grâce à leurs noms internes, leurs dimensions et des rendus de leur géométrie. Le catalogue `Tools/AssetSetup/warehouse_catalog.py` donne à chaque asset retenu un nom lisible, une catégorie, une résolution et un type de collision. Il liste aussi les assets écartés et la raison de chaque exclusion.

1. **`prepare_warehouse_textures.py`** (Python, hors Unreal). Ce script prépare les textures :
   - il réduit les sources 4K à 2048 px (grands objets, surfaces) ou 1024 px (petits objets, décals) ;
   - il inverse le vert des normal maps : le pack suit la convention OpenGL, Unreal la convention DirectX ;
   - il regroupe occlusion, rugosité et métal dans une texture `ORM` (R, G et B) ;
   - pour les décals, il range l'opacité dans l'alpha de la couleur.

   Les fichiers produits vont dans `D:\StrikeForce_Storage\AssetSources\Warehouse\Warehouse_Prepared`, hors du projet. Ce chemin est donné par la variable d'environnement utilisateur `SF_WAREHOUSE_PREPARED` ; sans elle, c'est `Documents\Warehouse_Prepared`.
2. **`import_warehouse.py`** (éditeur complet). Ce script fait l'import et la configuration :
   - il importe les textures en réglant pour chacune l'espace colorimétrique et la compression : sRGB pour la couleur, `Normalmap`, et `Masks` pour l'ORM ;
   - il importe les meshes avec l'importeur FBX classique, en activant Nanite ;
   - il ajoute une collision simple en boîte, ou aucune collision pour la décoration ;
   - il crée les matériaux et les instances.

   L'import est découpé en étapes réparties sur plusieurs frames, avec une sauvegarde à chaque étape : tout importer d'un coup saturait la mémoire du PC de développement.

| Contenu de `Content/Environment/Warehouse` | Nombre |
|---|---|
| Meshes `SM_WH_*` (50 FBX, dont 3 lots de variantes séparées), en `Meshes/<catégorie>` | 65 |
| Textures `T_WH_*`, en `Textures/Props`, `Surfaces` et `Decals` | 186 |
| Matériaux maîtres, en `Materials/` | 3 |
| Instances `MI_WH_*`, en `MaterialInstances/` (50 props, 19 surfaces, 12 décals) | 81 |

### Matériaux

- **`M_WH_Prop`** est le matériau des modèles scannés. Il combine couleur, normal map et ORM, avec une teinte et des facteurs de rugosité et de métal.
- **`M_WH_Surface`** habille les cubes du blockout. Leurs UV sont étirées par l'échelle des cubes, donc le matériau calcule lui-même ses coordonnées à partir de la position monde, projetée sur le plan de l'axe dominant de la normale (*box mapping*). Cela ne coûte qu'une lecture par texture. Il permet aussi :
  - de **repeindre** une texture en gardant son détail : `PaintColor` est modulé par la luminance de la texture, divisée par sa moyenne. C'est ainsi que la tôle verte des conteneurs devient bleue ou grise ;
  - de **varier la luminosité** à grande échelle grâce à un bruit, contre les répétitions visibles ;
  - d'ajouter de la **saleté au pied des murs** (`GrimeStrength`, `GrimeHeight`).
- **`M_WH_Decal`** est un décal différé translucide : couleur, opacité et, en option, une normal map.

Les instances de surfaces reçoivent les matériaux physiques du Lot 5 (béton, métal, bois) : les impacts restent adaptés à la surface.

### Ce que fait `art_pass_industrial.py`

| Étape | Détail |
|---|---|
| Matériaux | 1 084 slots passent des `MI_IND_*` aux `MI_WH_*` : béton du sol et des murs, tôle ondulée du bardage, métal peint des structures, tôle des conteneurs, caisses olive, cargaisons en toile. Hachures et émissifs sont conservés. |
| Remplacements | 110 éléments du blockout sont remplacés par de vrais meshes : fûts, abat-jour des lampes, établis, casiers, palettes, cargaisons bâchées. Ceux qui bloquaient le joueur **restent des collisions invisibles** (10 ont été recalées sur la taille du nouveau mesh). Le gameplay est donc identique. |
| Voie B | Racks à palettes garnis contre le mur sud, étagères au nord-ouest, zone de réception le long des murs de chargement, tableau électrique et casiers sous la mezzanine, chemins de câbles en hauteur, bâches sur les conteneurs, numéros de quai au sol. |
| Voie A | Bureaux et casiers scannés dans le bureau, armoires électriques et bouteilles de gaz contre le mur d'enceinte, palette bâchée, appliques éclairant le couloir intérieur. |
| Voie C | Tableaux électriques sous la passerelle, néons avec leur luminaire, poutrelles, palette, fûts et escabeau dans le coin mort près du portail, chariot de manutention. |
| Spawns | Coffre, cargaison et fût dans les coins. |
| Décals | 61 au total : taches, fissures, débris et saleté au sol, coulures sur les murs. |

**Garde-fous de placement.** Chaque objet est testé avant d'être posé. Il ne doit pas chevaucher :

- une porte ou un portail de spawn ;
- un escalier ou son palier ;
- une zone de spawn, un PlayerStart, un point d'errance ou un ramassage ;
- la collision existante.

En cas de conflit, l'objet n'est pas posé et le rapport le signale. Les objets bas sans collision (cartons à plat, câbles) n'influencent pas la navigation.

**Relancer le passage** : il supprime ses propres acteurs (tag `SF_IndustrialArt`), restaure le blockout masqué (tag `SF_ArtHidden`), puis refait tout. Il faut l'exécuter **après** `build_industrial.py` si celui-ci est relancé. Il termine par la reconstruction du NavMesh et les contrôles de navigation.

```
"C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe" "C:\Dev\Projects\StrikeForce\StrikeForce.uproject" -EnablePlugins=PythonScriptPlugin -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/MapBuilders/art_pass_industrial.py"
```

Variables d'environnement : `SF_ART_REPORT`, `SF_SCREENSHOTS` (18 captures à hauteur de joueur), `SF_SHOTS=03,16` (ne refaire que certaines captures) et `SF_QUIT_EDITOR=1`.

### Limites

- **Pas de kit modulaire** : le pack ne contient ni murs, ni sols, ni portes, ni structures porteuses. Les grands volumes restent donc les cubes du blockout, texturés. Les murs d'enceinte et les façades des voies A et C sont encore assez nus.
- **Projection par axe dominant** : la normal map des surfaces n'est pas exactement alignée sur certaines faces. C'est discret, mais visible de très près.
- **Objets du blockout sans équivalent** dans le pack, gardés et seulement retexturés : conteneurs, camions, chariot élévateur, presse centrale, réservoirs, tuyaux.

## 9. Passe visuelle (Lot 12)

Script : `Tools/MapBuilders/visual_pass_industrial.py`. Il s'exécute **après** `art_pass_industrial.py`, éditeur fermé :

```
"C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe" "C:\Dev\Projects\StrikeForce\StrikeForce.uproject" -EnablePlugins=PythonScriptPlugin -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/MapBuilders/visual_pass_industrial.py"
```

Variables d'environnement : `SF_VISUAL_REPORT` (fichier de rapport), `SF_QUIT_EDITOR=1`, et `SF_VISUAL_REVERT=1`, qui restaure l'éclairage du Lot 11 et retire les acteurs de la passe sans rien ajouter.

**Ce que fait la passe :**

| Domaine | Détail |
|---|---|
| Soleil | Même direction qu'avant, pour garder les taches de soleil des puits de lumière. Couleur plus chaude de fin d'après-midi, ombres un peu plus douces, diffusion volumétrique ×2,5 pour les rais de lumière. |
| Lampes | Entrepôt en blanc chaud, ×1,5. Voie A en sodium orangé (projecteurs et appliques). Voie C en néon froid sous la passerelle. Bureau en néon froid. Spawns légèrement teintés à la couleur de l'équipe (bleu à l'ouest, rouge à l'est). Les lumières d'appoint sous la mezzanine sont abaissées et adoucies. **Aucune lumière ajoutée, aucune ombre ajoutée.** |
| Atmosphère | Brume extérieure légère et chaude, horizon un peu plus doux. Le brouillard volumétrique est plus dense que le brouillard de hauteur. Un *Local Fog Volume* (`WH_Air_LocalFog`) remplit l'entrepôt d'un air poussiéreux, avec environ 15 % de voile sur 40 m, pour que les ennemis restent lisibles. |
| Post-process | Contraste 1,1, saturation 1,0, ombres légèrement froides, hautes lumières chaudes, exposition locale qui limite les hautes lumières (0,8), vignettage 0,42, léger grain. **L'exposition fixe du projet ne change pas.** |
| Usure | 12 conteneurs : coulures depuis le toit, rails rouillés au pied des côtés, peinture écaillée, numéro au pochoir sur une extrémité. 16 caisses olive : numéro de lot au pochoir et usure, ce qui leur donne l'allure de caisses militaires. Au sol : plaques d'acier, taches d'huile, allée piétonne jaune le long des racks sud, lignes blanches des quais de spawn. Façades : peinture écaillée en bas des murs, près des portes. |
| Murs d'enceinte | Chemins de câbles et boîtes de dérivation sur les murs nord et sud, en hauteur, sans collision. |
| Bilan | 142 décals, 56 meshes sans collision, 1 volume de brouillard. Le rapport du script donne le détail. |

**Règles respectées :**
- aucun objet avec collision n'est ajouté ;
- les couvertures, les chemins, les spawns et les points d'errance sont ceux du Lot 6 ;
- la passe reconstruit le NavMesh puis lance les contrôles de navigation de la passe artistique : les 17 trajets, les 28 points d'errance et les 16 PlayerStarts sont tous valides.

**Retour en arrière.** Au premier passage, les valeurs d'origine de tout ce que la passe modifie ont été enregistrées dans `Tools/MapBuilders/data/industrial_lighting_lot11.json` : lumières, soleil, ciel, brouillards, atmosphère, post-process.
- Chaque exécution repart de ces valeurs : on peut donc relancer la passe autant de fois qu'on veut.
- `SF_VISUAL_REVERT=1` remet ces valeurs d'origine en place et retire les acteurs ajoutés par la passe.

**Ordre de regénération :** `build_industrial.py` → `art_pass_industrial.py` → `visual_pass_industrial.py`.

Si l'on relance la passe artistique, il faut relancer la passe visuelle ensuite. Les nouveaux décals (`RustPlate_A` à `D`, `PaintPeel`, `FloorLine`, `FloorLine_Yellow`, `Stencil_0`, `4`, `5`) viennent du même pack Megascans. On les ajoute avec :
1. `prepare_warehouse_textures.py <noms>` ;
2. `import_warehouse.py` avec `SF_ONLY_DECALS=1`.

**Réglages à l'œil dans l'éditeur :**
- les lumières se trouvent dans le World Outliner, dossier `Industrial/…/Lights` ;
- le volume de brouillard est dans le dossier `Visual/Atmosphere` ;
- le post-process est l'acteur `PostProcess_Global`.

Une valeur réglée à la main est écrasée si l'on relance la passe. Pour la conserver, reportez-la dans le script, fonctions `tune_lights`, `tune_atmosphere` ou `tune_post_process`.
