# Lot 15 — Nouvelle map Quarry Outpost et corrections du menu

Projet : `C:\Dev\Projects\StrikeForce`, Unreal Engine 5.6.1. Aucun commit, aucun push.

**En bref**
- Nouvelle map `L_QuarryOutpost`, affichée « QUARRY OUTPOST » :
  - construite avec les vrais meshes des packs Quarry Environment (migrés avec l'outil Migrate d'Unreal) et Megascans Warehouse ;
  - posée sur le relief réel du sol de carrière ;
  - environ 1,8 fois la surface d'Industrial ;
  - quatre zones et trois voies, jouable en Match à mort et en Match à mort par équipe.
- Industrial est intacte (fichier non modifié depuis 13:21) et reste sélectionnable.
- Menu principal :
  - le fond est affiché entier à ses proportions, sans zoom ;
  - le slogan est retiré ;
  - le bouton et la page Crédits sont retirés. Les crédits sont conservés dans `Docs/CREDITS.md`.

Légende des statuts dans ce rapport :
- **[TESTÉ]** : vérifié en jeu ou dans l'éditeur par un script, avec un résultat mesuré.
- **[CONSTAT]** : vu sur les captures.
- **[MANUEL]** : reste à vérifier à la main.

---

## 0. État des projets et ressources (mesuré avant le travail)

| Élément | Constat |
| --- | --- |
| git status | 135 entrées (Lots 11 à 14 non commités) : toutes préservées |
| Espace libre C: | 29,6 Go avant, **23,7 Go** après (2,0 Go d'assets Quarry + caches de shaders et de textures) |
| Espace libre D: (T7) | 255,3 Go avant, 252,4 Go après |
| Pack Quarry (`D:\StrikeForce_Storage\Projects\StrikeForcAssetAudit\Content\QuarryEnv`) | 3,2 Go : 24 Mo de meshes, 12 Mo de matériaux, 2,6 Go de textures, 575 Mo de maps d'exemple |
| Warehouse | `D:\StrikeForce_Storage\AssetSources\Warehouse\Warehouse` (4,5 Go, 85 assets Megascans bruts) et `Warehouse_Prepared` (150 Mo) ; zip `warehouse_high.zip` (4,4 Go). `%USERPROFILE%\Documents\Warehouse*` n'existent plus (déplacés sur le T7 lors du chantier stockage). |

**Warehouse** : il était déjà importé dans le projet depuis le Lot 6 (`Content/Environment/Warehouse`, 363 assets : 63 meshes, matériaux, décals). Il n'a donc pas été réimporté, et le zip n'a pas été extrait.

**Projet source Quarry** : il n'a jamais été ouvert. Son dossier `Content/QuarryEnv` a été copié sur D: dans un projet de travail jetable, `D:\StrikeForce_Storage\Work\QuarryMigrate` (projet sans code). C'est de cette copie que la migration a été faite.

## 1. Assets Quarry utilisés

Le pack contient 55 meshes, 77 matériaux et instances, et 88 textures (85 en 4K). Je les ai inspectés un par un :
- dimensions, LOD (3 ou 4 par mesh), collisions (convexes ou complexes), Nanite (désactivé partout) ;
- une photo de chacun (relevé dans l'éditeur) ;
- la map d'exemple `Map_Quarry` : comment le pack assemble ses bâtiments, et quelle hauteur de plancher a chaque hangar.

La map en utilise 30 :

| Rôle | Meshes |
| --- | --- |
| Sol de carrière (171 × 171 m, deux plateaux et un talus) | `SM_Base_Quarry` |
| Bâtiments | `SM_Warehouse_1` (hangars de chargement derrière les spawns), `SM_Warehouse_2` ×2 (hangars jouables), `SM_Warehouse_3` (hall, décor est), `SM_Warehouse_4` (tour d'opérations) |
| Intérieurs | `SM_Interior_2` (mezzanines des hangars), `SM_Interior_4` (plateformes de travail de l'usine) |
| Traitement | `SM_Silo_1`, `SM_Silo_2` (trémies), `SM_Silo_3`, `SM_Silo_4` (tours de criblage), `SM_Structure_1` à `SM_Structure_4` (convoyeurs) |
| Engins | `SM_Crane_1` (grue sur chenilles), `SM_OldTruck_1`, `SM_OldTruck_2`, `SM_OldTruck_Bed`, `SM_FuelTank` (wagon-citerne), `SM_RailroadBridge` (pont ferroviaire, décor) |
| Couvertures et limites | `SM_ConcreteBlock_1`, `SM_ConcreteBlock_2` (blocs de béton de carrière) |
| Bureaux de chantier | `SM_Container_1`, `SM_Container_2` |
| Relief et détails | `SM_Peak_1`, `SM_Peak_2` (tas de gravier, et couronne de talus à grande échelle), `SM_Stones_2`, `SM_Plant_1` à `SM_Plant_4` |

Meshes non utilisés : les plateformes, escaliers, rampes, garde-corps et murs modulaires en bois, ainsi que les échelles. Je ne les ai pas assemblés en structures nouvelles, faute de pouvoir valider leurs collisions dans le temps du lot.

## 2. Assets Warehouse utilisés

**28 meshes Megascans** déjà présents dans le projet :
- **Fûts et bidons** : Barrel Blue, Gray, GrayDented, Green et RedCrushed ; Drum PlasticA et PlasticB ; JerryCan ; GasBottle.
- **Rangement** : PalletRack, ShelvingUnit ; palettes Euro, Board et Half ; TarpCargo A et B ; Cardboard ; PlasticCrate ; StorageChest ; MetalBin.
- **Atelier** : Workbench, Locker, ElectricalCabinet, FuseBoard, StepLadder, HandTruck.
- **Éclairage** : BulkheadLamp, PendantLamp.

**8 décals** : Grime, Leak A et B, Debris A et B, Crack, ConcretePatch, Papers.

## 3. Dépendances migrées

- **Méthode** :
  1. Dans la copie de travail, déplacement de `/Game/QuarryEnv/{Meshes,Materials,Textures}` vers `/Game/Environment/Quarry/...` (références mises à jour).
  2. `AssetTools.MigratePackages` sur les 55 meshes, dépendances comprises, avec l'option « ignorer les conflits ».
- **Résultat** : **216 assets** dans `Content/Environment/Quarry`, soit 2,0 Go :
  - 55 meshes ;
  - les matériaux maîtres et leurs instances ;
  - 9 fonctions de matériau ;
  - 78 textures.
  - Collisions et LOD sont conservés : ils font partie des meshes.
- **Aucun fichier** n'a été écrit ailleurs dans `Content`, contrôle fait par date. Les armes, les maps d'exemple, `BP_Sky` et les HDR du ciel n'ont pas été migrés.
- **Aucun `.uasset` copié à la main** dans le projet.

## 4. Architecture générale

Le générateur est `Tools/MapBuilders/build_quarry_outpost.py`, documenté dans `Docs/Maps/QuarryOutpost.md` :
- il reconstruit les acteurs tagués `SF_QuarryOutpost` à chaque passage ;
- il pose chaque objet sur le relief réel, connu par `data/quarry_base_height.json` (la surface du sol extraite de ses triangles) ;
- il rapporte les chevauchements d'objets et teste 14 chemins de navigation.

La map compte **182 meshes**, 21 lumières (dont 9 avec ombres), 16 décals, 9 inscriptions, 16 points de spawn, 27 points de patrouille des bots, 4 armes au sol et 5 caméras de revue (utilisées par les tests, jamais par le jeu).

## 5. Dimensions et superficie de jeu

| | Industrial | Quarry Outpost |
| --- | --- | --- |
| Zone jouable (limites) | 92 × 64 m = 5 888 m² | 116 × 92 m = **10 672 m²** (×1,81) |
| Distance spawn à spawn (chemin de navigation) | ~86 m | **90 m** |
| Dénivelé | 4 m (passerelles) | **6 m de terrain** (plateau haut / banquette / plateau bas) et étages des mezzanines |

La surface augmente surtout en largeur (3 voies plus larges). La distance entre spawns ne s'allonge que de 4 m : les rencontres restent rapides.

## 6. Secteurs

- **Zone A, Quarry Pit** (plateau haut +6 m, x −76 à −42 m) :
  - gradins de carrière, une trémie par moitié alimentée par son convoyeur, tas de gravier, camions-bennes, blocs de béton ;
  - au centre, la grue sur chenilles et son tas, qui coupent la grande ligne nord-sud ;
  - mur de blocs de béton le long du rebord ouest.
- **Zone B, Processing Plant** (talus et banquette +3,5 m) :
  - une tour de criblage de 18 m par moitié ;
  - le grand convoyeur de 30 m qui traverse le centre au-dessus du talus, et des convoyeurs secondaires vers la cour ;
  - wagons-citernes, plateformes de travail, armoire électrique.
- **Zone C, Logistics Yard** (plateau bas) :
  - deux hangars de 19 × 37 m avec mezzanines en bois ;
  - cour avec racks, bureaux de chantier, cargaisons bâchées, camions, fûts.
- **Zone D, Maintenance** (centre) :
  - tour d'opérations de 20 m, repère visible de partout, entourée d'un atelier (établis, casiers, armoires, bouteilles de gaz) ;
  - ruelle étroite entre les deux hangars.
- **Décor hors limites** :
  - hangars de chargement derrière chaque spawn, hall à l'est ;
  - pont ferroviaire, grue et tour au loin ;
  - une **couronne de 26 talus**, qui forme les parois de la carrière et ferme l'horizon.

Chaque secteur porte son inscription : QUARRY PIT, PROCESSING, LOGISTICS, MAINTENANCE, STAGING SOUTH/NORTH.

## 7. Routes

Trois voies d'identités différentes, reliées par des liaisons transversales :

1. **Voie ouverte** (zone A) : longues distances, positions en hauteur sur le rebord, peu de couverture entre les tas.
2. **Voie équilibrée** (zone B) : distances moyennes autour des tours. On peut passer sous le convoyeur principal, ou contourner par la banquette ou par la cour.
3. **Voie rapprochée** (zone C) : les hangars et leurs mezzanines, la cour encombrée, la ruelle.

- **Liaisons** : le talus est franchissable partout (pente 14° en moyenne) ; le centre (grue, convoyeur, tour d'opérations) relie les trois voies.
- **Contournements** : par l'extérieur des hangars, l'arrière des trémies, et la banquette entre carrière et usine.

## 8. Couvertures

Toutes les couvertures sont de vrais meshes, avec la collision d'origine des packs :
- blocs de béton de 2,35 m et 3,1 m ;
- camions, wagons-citernes, trémies, tas de gravier, convoyeurs (pieds en A) ;
- bureaux de chantier, racks, cargaisons, fûts.

Le rapport de construction ne signale plus que **2 chevauchements**, volontaires : chaque convoyeur entre dans sa trémie. **[TESTÉ]**

## 9. Spawns

- **Positions** : 8 points par équipe (`Team0` au sud, `Team1` au nord), dans une zone de rassemblement adossée au hangar de chargement.
- **Protection** :
  - deux lignes de blocs de béton aux ouvertures décalées : aucune ligne de vue directe dans le spawn depuis la map ;
  - un bureau de chantier à l'ouest, un camion à l'est.
- **Sorties** : trois, une par voie.
- **Match à mort** : tous les points sont utilisés (comportement existant du GameMode).
- **[TESTÉ]** Le joueur apparaît dans la zone sud (équipe 0).

## 10. NavMesh

- **Volume** : un NavMeshBoundsVolume couvre toute la zone jouable (116 × 92 m, de −5 à +23 m de hauteur), avec les réglages de navigation du projet.
- **Obstacles** : les limites invisibles et les blocs bloquent la navigation, les petits objets sans collision ne la bloquent pas.
- **Chemins testés** dans l'éditeur après génération : **[TESTÉ]** 14 / 14 valides :
  - spawn à spawn, 90 m ;
  - grue, trémie sud, rebord nord-ouest, tour d'usine sud et nord, sous le convoyeur, plateformes ;
  - intérieur des hangars sud et nord, devant la tour d'opérations, ruelle ;
  - trajets depuis le spawn nord.

## 11. Navigation des bots

**[TESTÉ]** en jeu avec l'IA réelle sur 4 parties, et un test final (§16) :
- 9 bots en équipes (×3 parties) et 7 bots en Match à mort ;
- distance parcourue en 60 s : **médiane de 103 à 144 m par bot**, et 68 m lors du passage final à cause des bots immobiles ;
- les bots s'éliminent entre eux dans chaque partie ;
- aucun bot n'est sorti de la map.

**Un défaut à corriger** : dans **2 parties sur 7** sur Quarry Outpost, des bots sont restés **à leur point d'apparition pendant toute la minute, sans cible** :
- 2 bots dans une partie rapide ;
- 3 bots du spawn nord lors du passage final.

Les 5 autres parties, dont les 2 lancées pour diagnostiquer, n'en montrent aucun. Aucun cas observé sur Industrial (1 partie mesurée).

Ce n'est pas un défaut de la map : les bots concernés se trouvent sur des points différents d'une partie à l'autre. Le diagnostic a vérifié la projection sur le NavMesh et un chemin valide jusqu'au centre depuis chaque bot. La logique de recherche de l'IA (StateTree), que le lot ne devait pas modifier, est la piste la plus probable.

## 12. Éclairage

- **Soleil** : fin d'après-midi chaude (4,6 lux, inclinaison 36°), ombres dynamiques jusqu'à 90 m.
- **Ciel** : ciel atmosphérique, nuages volumétriques, Sky Light en capture temps réel.
- **Brume de poussière** : légère, densité 0,0035, à partir de 40 m.
- **Lumières industrielles** :
  - projecteurs au-dessus des zones de rassemblement, de la grue et des tours ;
  - suspensions dans les hangars, hublots sur la tour et dans la ruelle.
- **Post-process** : contraste léger, ombres un peu froides, hautes lumières un peu chaudes, exposition locale réglée pour garder lisibles les zones à l'ombre. L'exposition fixe du projet n'est pas modifiée.

**[CONSTAT]** Les captures en jeu montrent des zones lisibles, sans recoin noir, et des bots visibles à contre-jour comme à l'ombre (§16, captures 18-19).

## 13. Matériaux

Matériaux PBR d'origine des packs :
- **Quarry** : béton, tôle ondulée, métal peint, rouille, bois, asphalte, sol de carrière avec ses chemins de roulement ;
- **Megascans** : props et décals.

La variété vient des instances de matériau du pack Quarry (une soixantaine : une par famille de bâtiment, d'engin et de surface) et de celles des props Megascans. Aucun matériau unique n'est répété sur toute la map. 16 décals ajoutent salissures, fuites, gravats, fissures et rapiéçages.

## 14. LOD et optimisation

- **Textures** : les 68 textures Quarry des bâtiments, engins et props sont limitées à **2K** (taille max, la source est conservée). Les 10 textures du sol et des grandes surfaces gardent leur 4K, parce qu'on les voit de près partout.
- **LOD** : 3 à 4 LOD par mesh Quarry, conservés.
- **Nanite** : **non activé**. Ce sont des meshes de jeu légers, avec leurs LOD ; Nanite n'apporterait rien et ne doit pas être appliqué sans distinction.
- **Distance d'affichage** : les petits accessoires disparaissent au-delà de 45 à 70 m. Les 26 talus de décor ne projettent pas d'ombre.
- **Lumières avec ombres** : 9 au total.

**Mesuré** : la réduction des distances d'affichage n'a pas changé la mesure de façon visible (641 contre 649 appels de rendu). La vue de test, depuis le spawn, regarde surtout des objets proches.

## 15. FPS mesurés

**[TESTÉ]** Conditions :
- jeu lancé depuis l'éditeur en mode `-game`, fenêtre 1920 × 1080, réglages graphiques actuels de l'utilisateur ;
- RTX 4060 / i7-14700F ;
- partie rapide en équipes avec 9 bots, 60 s d'IA réelle, joueur à son spawn.

Deux mesures :
- **compteur du test** : toutes les images, mais avec le coût du script de test ;
- **profil CSV** (`csvprofile`) : un échantillon d'images.

| Map | FPS moyen (compteur) | FPS moyen (CSV) | 1 % low (CSV) | GPU | Thread de rendu | Appels de rendu | Primitives |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Industrial | 87,3 | 83,7 | 61 | 7,5 ms | 11,9 ms | 425 | 257 k |
| **Quarry Outpost** | **82,2 à 92,4** (4 parties) | 85,7 | 54 | 9,4 ms | 11,2 ms | 641 | 869 k |
| Quarry Outpost, Match à mort 7 bots | 85,9 | 77,1 | 50 | 9,0 ms | 12,9 ms | 563 | 553 k |

- **Lecture** :
  - les deux maps sont au même niveau, entre 82 et 87 FPS en moyenne ;
  - Quarry demande plus au GPU (+1,9 ms) pour une scène 1,8 fois plus grande ;
  - l'objectif de 60 FPS minimum en moyenne est tenu ;
  - les 1 % les plus lents descendent vers 50-55 FPS sur Quarry, contre 61 sur Industrial.
- **Par zone** (bots figés, joueur sur place, compteur) : spawn 83,7 · carrière 91,6 à 98,4 · usine 89,9 à 93,6 · cour 86,1 · hangar 98,6 · maintenance 90,4 · ruelle 89,2 FPS.
- **Plus longue image** : 729 ms pendant la phase d'IA du passage final. Ce passage contient des captures d'écran, qui figent chacune une image, et le chargement des armes à la première visée, un à-coup déjà connu.
- **Limite** :
  - le profil CSV n'a enregistré que 80 à 100 images par minute ; ses moyennes sont indicatives ;
  - ce sont des mesures dans l'éditeur, pas dans un jeu packagé.

## 16. Tests en jeu

Tous lancés par `Tools/Tests/lot15_quarry_probe.py` dans le vrai jeu, avec les vrais widgets et les vrais chargements de niveaux. Les réglages de l'utilisateur sont sauvegardés et restaurés à chaque lancement.

| Test | Résultat |
| --- | --- |
| **Parcours complet, passage final** (menu, configuration, Quarry Outpost en équipes 5 contre 5, 60 s d'IA, visite des 11 points, armes, mouvements, retour au menu) | **40 / 41**. Seul échec : 3 bots du spawn nord immobiles (§11). 92,4 FPS en moyenne. |
| Même parcours, passage précédent | 42 / 42 |
| Diagnostic des bots immobiles, 2 parties rapides (20 s chacune) | 0 bot immobile sur 18 |
| Partie rapide en équipes, 9 bots, sur Quarry Outpost (×2) | 5 / 5 puis 4 / 5 (les deux bots immobiles du §11) |
| Partie rapide en équipes, 9 bots, sur Industrial (comparaison) | 5 / 5 |
| Match à mort, 7 bots, sur Quarry Outpost | 5 / 5 |
| Menu en 1280 × 1024 (5:4) | 11 / 11 : image entière, bandes sombres en haut et en bas |
| Menu demandé en 2560 × 1080 | 11 / 11, mais la fenêtre a été réduite en 16:9 par Windows. Le 21:9 n'a donc **pas** été réellement testé. |

**Détail des contrôles**
- **Menu** :
  - le jeu démarre sur MainMenu ;
  - 3 entrées exactement, pas de bouton ni de page Crédits, pas de slogan, nom STRIKE FORCE conservé, aucune mention d'outil de développement ;
  - fond affiché à **1919 × 1080 pour 1920 × 1080** (ratio 1,7768 = 1672/941), échelle de rendu 1 ;
  - musique jouée dans le menu et dans les paramètres.
- **Lancement** :
  - la configuration liste Industrial et Quarry Outpost ; la carte Quarry se sélectionne par sa vignette ;
  - Match à mort par équipe, 9 bots, soit 4 alliés et 5 ennemis ;
  - au LANCER, la musique s'éteint en fondu ; aucune musique pendant la partie.
- **IA** :
  - bots en mouvement (médiane de 103 à 144 m par minute), aucune chute hors de la map, des éliminations ;
  - plus de 60 FPS en moyenne.
- **Visite** :
  - 11 points (spawn, carrière ×3, usine ×2, cour, hangar intérieur, maintenance, ruelle, rebord) atteints, joueur posé au sol ;
  - un sprint de 1,2 s depuis chaque point.
- **Armes sur la map** : fusil, pistolet, SMG et SR96 tirent, visent et rechargent (le chargeur se remplit). Saut de 55 cm. Glissade.
- **Retour au menu** : la musique revient, toujours un seul composant audio.

## 17. Problèmes restants

1. **Bots immobiles au spawn** (§11) : intermittent, 2 parties sur 7 (2 et 3 bots). C'est le principal défaut restant : il faut instrumenter le StateTree `ST_Shooter` (état, tâche active) pour trouver la cause. Je ne l'ai pas modifié.
2. **Tour d'opérations fermée** : `SM_Warehouse_4` n'offre pas de passage praticable au rez-de-chaussée. Elle sert de bloc de repère central ; son intérieur (`SM_Interior_4`) n'est pas jouable.
3. **Inscriptions** : ce sont des TextRender, visibles à l'envers si on les regarde de derrière (rare, sauf depuis les caméras hautes).
4. **Partie ouest** : les plateformes, escaliers et garde-corps modulaires du pack ne sont pas utilisés. Des postes de tir en hauteur sur le plateau ouest seraient une prochaine étape, avec un test des collisions.
5. **Points faibles de fluidité** : les 1 % les plus lents tombent vers 50-55 FPS pendant les combats. À mesurer dans un jeu packagé.
6. **Ultra-large** : le 21:9 n'a pas été vérifié (fenêtre réduite par Windows).
7. **« Searching » / « Shooting »** au-dessus des bots : texte de debug du StateTree, existant avant ce lot.
8. **Auteur du pack Quarry** : non trouvé dans les fichiers (manifeste Fab sans vendeur). Il est à reporter dans `Docs/CREDITS.md` depuis la bibliothèque Fab, de même que l'auteur de MusiqueMenu2.
9. **Copie de travail** `D:\StrikeForce_Storage\Work\QuarryMigrate` (~3,3 Go) : jetable. Tu pourras la supprimer après validation ; je ne l'ai pas fait.

## 18. Modifications du menu

| Point | Correction | Statut |
| --- | --- | --- |
| A1 Fond | **Cause trouvée** : au moment où le menu est construit, la texture est encore en préparation, et l'éditeur renvoie une taille provisoire **carrée**. Le fond était donc traité comme une image carrée, agrandie pour remplir l'écran, d'où l'image étirée et zoomée. Désormais le widget lit la taille de l'image source (1672 × 941) et la dimensionne lui-même à chaque changement de taille d'écran : plus grand rectangle à ce ratio qui tient dans l'écran (scale to fit), centré sur un fond sombre. L'animation de zoom d'ouverture (1,06 → 1) est supprimée ; seul le fondu reste. Ni la texture ni l'image ne sont modifiées. | **[TESTÉ]** 1920 × 1080 et 1280 × 1024 |
| A1 Assombrissement | Le dégradé côté menu passe de 94 % à 86 % d'opacité, sur 940 px au lieu de 1000 : le décor reste plus visible derrière les boutons. | [CONSTAT] |
| A2 Logo | « FPS MILITAIRE TACTIQUE » supprimé. Emblème et nom STRIKE FORCE intacts. | **[TESTÉ]** |
| A3 Menu | Plus de bouton CRÉDITS ni de page Crédits : code supprimé, aucune zone réservée. Restent JOUER, PARAMÈTRES, QUITTER, la carte « Prochaine partie » et les raccourcis. | **[TESTÉ]** |
| A3 Crédits | Nouveau `Docs/CREDITS.md` : toutes les attributions (Epic/UE, template, Megascans, Quarry Environment, Ironbelly, StormBringer, Lyra, Sonniss, Roboto). Aucune mention d'outil de développement dans les textes du jeu. | **[TESTÉ]** (textes) |
| A4 Musique | Menu ✓, paramètres ✓, fondu au lancement ✓, absente en partie ✓, retour au menu ✓, un seul composant ✓. Les volumes Musique et Général pilotent la classe sonore (test du Lot 14, non modifié). | **[TESTÉ]** |

Le test du Lot 14 (`lot14_flow_probe.py`) a été adapté : il exige désormais l'absence de bouton Crédits.

**Code et données modifiés pendant le lot**
- **Menu** : `UI/ShooterMainMenuUI.h/.cpp`.
- **Catalogue des maps** : `StrikeForceGameInstance.cpp` (Quarry Outpost, 11 bots maximum, vignette).
- **Partie rapide** : `ShooterGameMode.cpp`. En partie rapide, la carte jouée est reconnue d'après le niveau, ce qui donne le bon nom au tableau des scores.
- **Compilation** : réussie (`Build.bat`, 2 compilations pendant le lot).

## 19. Vérifications manuelles nécessaires

1. **Ouvrir la map dans l'éditeur** : Content Browser > `Content/Maps/L_QuarryOutpost`, double-clic.
   - Parcourir les dossiers de l'Outliner `QuarryOutpost/...`.
   - Appuyer sur **P** pour afficher le NavMesh en vert, puis **P** à nouveau pour le masquer.
2. **Jouer une vraie partie** : lancer Play depuis MainMenu, puis JOUER > carte QUARRY OUTPOST > LANCER. Jouer une partie complète en équipes et une en Match à mort.
   - Juger les lignes de vue du SR96 depuis le rebord ouest.
   - Juger la lisibilité des bots devant les tas de gravier.
3. **Regarder les bots au démarrage** : vérifier qu'aucun ne reste à son spawn (problème 1).
4. **Explorer les deux hangars à pied** : mezzanines, escaliers, recoins. Signaler les collisions gênantes.
5. **Plein écran 21:9** si un tel écran est disponible : le fond du menu doit avoir des bandes sombres sur les côtés.
6. **Crédits** : compléter dans `Docs/CREDITS.md` le nom du vendeur Fab du pack Quarry et l'auteur de MusiqueMenu2.
7. **Copie de travail** : quand le lot est validé, tu peux supprimer `D:\StrikeForce_Storage\Work\QuarryMigrate` (copie jetable ; le projet source et l'archive ne sont pas concernés).

## Captures

Toutes les captures de `Docs/LOT15_captures/` sont réelles :
- en jeu : test du Lot 15, partie lancée depuis le menu ;
- ou dans l'éditeur : captures du générateur, signalées « EDITEUR ».

| # | Capture | Origine |
| --- | --- | --- |
| 01-03 | Vue générale, vue en jeu depuis la caméra de revue, vue de dessus | éditeur (01, 03), jeu (02) |
| 04-05 | Zone A : gradins, trémie, tas ; grue et convoyeurs | jeu |
| 06-07 | Zone B : usine de traitement ; sous le convoyeur principal | jeu |
| 08 | Zone C : cour logistique | jeu |
| 09 | Zone D : maintenance, tour d'opérations | jeu |
| 10 | Vue depuis le spawn sud | jeu |
| 11 | Combat rapproché : ruelle entre les hangars | jeu |
| 12-13 | Ligne de tir longue depuis le rebord ; SR96 en visée | jeu |
| 14-15 | Intérieur du hangar sud, mezzanine | jeu |
| 16-17 | Extérieurs : usine et zone de rassemblement ; carrière nord | jeu |
| 18-19 | Combat réel avec plusieurs bots, IA active (25 s et 45 s) | jeu |
| 20-21 | Menu corrigé en 1920 × 1080 et en 1280 × 1024 | jeu |
| 22-24 | Paramètres (musique active), configuration avec les deux cartes, chargement de Quarry Outpost | jeu |
| 25 | Menu : Lot 14 (étiré, zoomé) et Lot 15 (corrigé) | jeu |
| 26 | Industrial et Quarry Outpost | jeu |

## Fichiers du lot

- **Nouveaux** :
  - `Content/Environment/Quarry/**` (216 assets migrés) ;
  - `Content/Maps/L_QuarryOutpost.umap` ;
  - `Content/UI/Menu/T_UI_Map_QuarryOutpost.uasset` ;
  - `Tools/MapBuilders/build_quarry_outpost.py`, `Tools/MapBuilders/data/quarry_base_height.json` ;
  - `Tools/AssetSetup/import_lot15_map_preview.py`, `Tools/AssetSetup/data/menu/T_UI_Map_QuarryOutpost.png` ;
  - `Tools/Tests/lot15_quarry_probe.py`, `Tools/Tests/lot15_map_preview.py` ;
  - `Docs/LOT15_MAP_RECONSTRUCTION_REPORT.md`, `Docs/LOT15_captures/`, `Docs/CREDITS.md`, `Docs/Maps/QuarryOutpost.md`.
- **Modifiés** :
  - `Source/StrikeForce/Variant_Shooter/UI/ShooterMainMenuUI.h/.cpp` ;
  - `Source/StrikeForce/Variant_Shooter/StrikeForceGameInstance.cpp` ;
  - `Source/StrikeForce/Variant_Shooter/ShooterGameMode.cpp` ;
  - `Tools/Tests/lot14_flow_probe.py`.
- **Non touchés** :
  - `Content/Maps/Industrial.umap` ;
  - `Config/DefaultEditor.ini`, `Config/DefaultEngine.ini` ;
  - le projet source `StrikeForcAssetAudit` (jamais ouvert) ;
  - les archives et sources Warehouse.
