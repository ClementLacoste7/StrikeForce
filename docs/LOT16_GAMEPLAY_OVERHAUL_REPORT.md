# Lot 16 — Refonte de la map, des bots, du combat et du gameplay

Ce rapport sépare deux types de résultats :
- **Testé** : vérifié en jeu, par une sonde Python dans le jeu lancé en `-game`, ou dans l'éditeur. Les valeurs viennent des journaux de ces tests.
- **Analyse** : déduit du code ou des données, sans test automatique dédié.

Aucun commit n'a été créé et rien n'a été poussé. `Config/DefaultEditor.ini` n'a pas été touché.

## 0. État initial

- Git : branche `main`, aucun dépôt distant. Les Lots 11 à 15 n'étaient pas encore commités.
- Avant toute modification, une copie de `Source`, `Tools`, `Config` et des maps a été faite dans le dossier temporaire de la session (`scratchpad/lot16/pre`). Elle permet de séparer plus tard les changements du Lot 16 de ceux des lots précédents.
- Les projets sources Quarry et Warehouse n'ont été ni ouverts ni modifiés.
- Industrial, les 4 armes, les systèmes de déplacement et les réglages existants sont conservés.
- Espace disque : C: avait 23,5 Go libres au début du lot et en a 23 Go à la fin ; D: (T7) a 253 Go libres. Aucun fichier du projet ne dépend du T7.

## 1. Map — `L_QuarryOutpost_R2` (16.1)

- **Nouvelle map** : `Content/Maps/L_QuarryOutpost_R2.umap`, générée par `Tools/MapBuilders/build_quarry_outpost_r2.py`.
  - Le générateur réutilise les fonctions de celui du Lot 15 (relief, placement sur le terrain, habillage).
  - Il peut être relancé sans risque : il ne remplace que les acteurs tagués `SF_QuarryOutpostR2`.
- **Catalogue** : l'entrée QUARRY OUTPOST du menu lance désormais R2.
  - L'ancienne `L_QuarryOutpost` reste dans le projet, intacte.
  - Industrial reste sélectionnable.
  - La vignette du menu a été recapturée depuis R2.

### Structure en 3 voies

La map est symétrique par rapport à Y = 0. L'équipe 0 apparaît au sud, l'équipe 1 au nord.

- **Voie A — la carrière (ouverte, longue portée)** :
  - plateau haut à +6 m, grue au centre, tas de gravier à l'échelle 0,8 ;
  - gradins avec des murets de bord ;
  - c'est la voie du SR96.
- **Voie B — l'usine de traitement (mixte)** :
  - deux murs centraux à Y = ±6,5 m, qui coupent la vue axiale ;
  - tours de criblage et convoyeurs ;
  - **OPS POST** au centre (X 0 à 11 m) : poste en blocs de béton avec portes et fenêtres, un toit accessible par un escalier et des garde-corps. C'est la position de force du centre.
- **Voie C — la cour et les hangars (rapprochée)** :
  - deux hangars W2 avec racks à l'intérieur, ouverts côté jeu ;
  - ruelle entre les hangars, pour contourner.
- **Connexions** : des passages entre A et B et entre B et C, plus un flanc par la ruelle. Les 13 trajets de navigation de contrôle sont trouvés (voir §8).

### Spawns protégés

Chaque spawn est une cour fermée :
- mur avant continu de 2 rangs de blocs (6,2 m) ;
- murs latéraux percés d'une sortie de 3,5 m près du fond ;
- chicane devant la sortie ouest, pour que la carrière ne voie pas dans la sortie ;
- 8 PlayerStart par équipe.

Pourquoi 2 rangs : le plateau de la carrière est 6 m plus haut, et il voyait par-dessus un mur de 3,1 m.

Fin du lot : les blocs du pack Quarry sont des empilements de briques chanfreinées, avec des fentes internes et un sommet en escalier. Les colliders invisibles du début sont remplacés par un **noyau de béton visible** de 40 cm, placé dans l'axe de chaque mur :
- matériau `MI_WH_Concrete_Wall` du pack Warehouse ;
- il bouche les fentes, sans « mur invisible » : ce qui arrête une balle se voit.

### Bâtiments, étages et couvertures

- **OPS POST** :
  - fenêtres avec une allège à 105 cm et un linteau à 225 cm ;
  - toit de 4 plateformes, desservi par l'escalier `Stair_3` (échelle 1,24, posé sur le sol réel).
  - Testé : tir depuis l'intérieur par une fenêtre (capture 11) et joueur sur le toit (capture 12).
- **Hangars** : tournés de 180° pour que leur côté ouvert donne sur le jeu. Les intérieurs `Interior_2/4` du Lot 15 ont été retirés : leurs escaliers menaient à des mezzanines sans accès propre.
- **Couvertures** : 40 couvertures de 4 hauteurs (basse, poitrine, double poitrine, pleine), plus des allèges de fenêtre. Elles sont accompagnées de 80 points `BotCover` utilisés par l'IA.
- **Limites** :
  - murs de blocs visibles en périphérie, avec un collider haut de 18 m juste derrière, pour que le joueur ne monte pas par-dessus ;
  - volumes `NavArea_Null` sur les convoyeurs et les socles des tours, pour que les bots ne s'y piègent plus.

## 2. Bots (16.2)

### Diagnostic

- Le StateTree `ST_Shooter` ne s'arrêtait jamais : 0 redémarrage mesuré sur tous les matchs de test.
- Les bots immobiles venaient de **pièges de déplacement**. Un bot restait coincé sur un convoyeur, un socle ou un relief, et sa requête de déplacement ne finissait pas.
- Corrections :
  - côté carte : volumes `NavArea_Null` ;
  - côté code : un « watchdog » dans `AShooterAIController`.

### Watchdog (`ShooterAIController.cpp`, toutes les 0,5 s)

- Il relance le StateTree s'il s'est arrêté.
- **Bot inactif** : sans cible ni mouvement pendant `IdleTimeout`, le bot part vers un point de patrouille éloigné (`HeadForTheFight`).
- **Pas de progrès** : si le bot ne s'est pas éloigné de 1 m en 2×`IdleTimeout`, il est arrêté puis relancé.
- **Bot coincé** : s'il est toujours au même endroit, il fait un petit saut vers le point de navmesh le plus proche.

### Comportement tactique

- **Réaction au tir** : le bot tourne son regard vers le tireur, avec une probabilité qui dépend de la difficulté. Il reçoit un stimulus de vue sur le tireur, ce qui revient à « je sais d'où ça vient ». Ce n'est pas un wallhack : le bot doit ensuite le voir pour tirer.
- **Couverture** : blessé ou en rechargement, le bot rejoint un point `BotCover` caché de la menace, selon une probabilité.
- **Visée** :
  - l'erreur de visée diminue avec le temps passé sur la cible, de l'erreur initiale à l'erreur stabilisée ;
  - une pénalité s'ajoute si la cible bouge ;
  - le tir se fait en rafales ;
  - le bot vise le torse, et la tête seulement selon une probabilité faible ;
  - il n'y a aucun tir parfait instantané.
- **Équité** : aucun bonus de PV ni de dégâts. Les bots ont 100 PV et les mêmes armes que le joueur.

### Difficultés

Les difficultés sont centralisées dans `DA_SF_Balance` (`/Game/Variant_Shooter/Data`), une classe C++ `UShooterBalanceData`.

| Paramètre | Facile | Normal | Difficile |
|---|---|---|---|
| Temps de réaction (s) | 0,6 | 0,35 | 0,2 |
| Erreur de visée initiale → stabilisée (°) | 9 → 3,2 | 7 → 2,0 | 5 → 1,1 |
| Temps de stabilisation (s) | 1,4 | 0,9 | 0,5 |
| Pénalité cible mobile | 4 | 2 | 0,9 |
| Probabilité de viser la tête | 0 | 4 % | 12 % |
| Rafale / pause (s) | 0,9 / 0,6 | 0,6 / 0,4 | 0,45 / 0,25 |
| Délai ajouté entre tirs (s) | 0,25 | 0,1 | 0 |
| Demi-angle de vision (°) | 55 | 65 | 75 |
| Se tourne vers le tireur | 25 % | 60 % | 95 % |
| Va à couvert | 15 % (< 30 % PV) | 45 % (< 45 % PV) | 80 % (< 60 % PV) |
| Inactivité tolérée (s) | 4 | 2,5 | 1,5 |

Classes des bots : tirage pondéré à l'apparition (Assaut 50 %, Éclaireur 35 %, Sniper 15 %).

## 3. Classes (16.3)

| Classe | Arme principale | Arme secondaire |
|---|---|---|
| ASSAUT | Fusil | Pistolet |
| ÉCLAIREUR | SMG | Pistolet |
| SNIPER | SR96 | Pistolet |

- **Données** : les classes sont dans `DA_SF_Balance` → `Classes`. Pour ajouter une classe, il suffit d'y ajouter une ligne.
- **Écran de choix** (`UShooterClassSelectUI`) :
  - il s'ouvre après LANCER dans la configuration de partie ;
  - ses cartes affichent les **vraies** données de l'arme : dégâts, tirs pour éliminer au corps et à la tête, cadence, chargeur, portée.
- **2 emplacements seulement** : touches 1 et 2. Les touches 3 et 4 ne font plus rien en mode classe.
- **Ramassages** : les armes au sol servent de recharge de munitions quand une classe est active.
- **Écran de mort** (`UShooterDeathScreenUI`) :
  - il affiche « ÉLIMINÉ PAR X · HEADSHOT » et le compte à rebours de réapparition ;
  - on peut y choisir une autre classe, appliquée à la réapparition suivante ;
  - le match continue en arrière-plan, sans pause, et le score et le temps sont conservés ;
  - il fonctionne en Match à mort comme en Match à mort par équipe.
- **Délai de réapparition** du joueur : 5 s (`PlayerRespawnDelay`).

## 4. Zones de tir et équilibrage (16.4)

### Détection des zones

La balle teste les **corps du Physics Asset** du personnage le long de sa trajectoire, et non sa capsule. L'os touché donne la zone :
- `head` → **tête** ;
- `upperarm`, `lowerarm`, `hand`, doigts, `thigh`, `calf`, `foot`, `ball` → **membre** ;
- tout le reste → **corps**.

### Dégâts

Le joueur et les bots ont **100 PV**.

| Arme | Corps | Tête | Membre | Atténuation | Tirs pour éliminer (corps / tête) |
|---|---|---|---|---|---|
| Fusil | 26 | 42 | 22 | 35 → 70 m, jusqu'à ×0,8 | 4 / 3 |
| SMG | 18 | 27 | 15 | 15 → 35 m, jusqu'à ×0,7 | 6 / 4 |
| Pistolet | 30 | 48 | 25 | 15 → 40 m, jusqu'à ×0,7 | 4 / 3 |
| SR96 | 55 | 110 | 50 | aucune | 2 / 1 |

### Retour visuel et sonore d'un headshot

- Marqueur de touche orange, agrandi à ×1,45.
- Texte HEADSHOT sous le réticule pendant 0,9 s.
- Son distinct `SW_SF_UI_Headshot`, une copie réglée d'un son existant du projet (`SW_SON_MetalPing`, volume 0,55, hauteur 1,15). Aucun son nouveau n'a été créé ni téléchargé.
- Icône orange dans le fil des éliminations.
- Headshots des bots :
  - un bot qui élimine le joueur à la tête affiche « HEADSHOT » sur l'écran de mort ;
  - les headshots entre bots apparaissent dans le fil des éliminations.

## 5. Projectile FBX (16.5)

- **Fichier source** : `C:\Dev\StrikeForce\Docs\ArtDirection\9mm Luger.fbx`, non modifié.
  - Une copie de référence est dans `Tools/AssetSetup/data/projectile/`.
  - L'import se trouve dans `Content/Weapons/Shared/Projectile/Source/SM_SF_9mmLuger_Source`.
- **Meshes dérivés** (Geometry Script, `Tools/AssetSetup/setup_lot16_assets.py`) :
  - `SM_SF_Cartridge_9mm` : la cartouche complète ;
  - `SM_SF_Bullet_9mm` : l'ogive seule, coupée au collet, pointe vers +X.
- **Textures** : réduites à 512 px. Matériau `M_SF_Bullet_9mm` ; traceur additif `M_SF_Tracer` / `MI_SF_Tracer`.
- **Acteur** (`AShooterProjectile`) :
  - mouvement par `ProjectileMovement` ;
  - balayage continu (sweep) contre le monde ;
  - test des corps des personnages image par image.
- **Vitesses** :

  | Arme | Vitesse |
  |---|---|
  | Fusil | 300 m/s |
  | SMG | 220 m/s |
  | Pistolet | 180 m/s |
  | SR96 | 600 m/s |

  Ces vitesses sont volontairement réduites par rapport au réel, pour que le projectile reste visible et que l'anticipation compte.
- **Pool** : `UShooterProjectilePool` (un sous-système du monde). Les balles sont réutilisées au lieu d'être recréées à chaque tir.
- **Multijoueur** : les dégâts ne sont appliqués que par l'autorité (`HasAuthority()`), avec `ApplyPointDamage` et l'os touché. Le réseau n'est pas implémenté ; le code est seulement préparé pour.
- **Grenades** : comportement d'origine inchangé.

## 6. Graphismes (16.6)

- **Presets** :

  | Preset | Niveau de scalabilité du moteur |
  |---|---|
  | FAIBLE | 0 |
  | MOYEN | 1 |
  | ÉLEVÉ | 2 |
  | ULTRA | 3 (« Epic ») |

  Le niveau Cinematic n'est pas proposé : il est trop lourd pour une RTX 4060.
- **Options détaillées** : textures, ombres, distance de vue, effets, post-traitement, anticrénelage, plus les nouvelles options ÉCLAIRAGE (illumination globale) et RÉFLEXIONS. Modifier une option fait passer le preset à PERSONNALISÉ.
- **Appliquer / Annuler / Confirmer** : le flux du Lot 14 est conservé ; les réglages sont sauvegardés dans `GameUserSettings.ini`.
- **Afficher les FPS** :
  - nouvelle option du joueur, sauvegardée (`bShowFPS`) ;
  - le compteur « FPS : 85 » s'affiche en haut à gauche ;
  - il est rafraîchi toutes les 0,5 s par un timer (moyenne du moteur `GAverageFPS`).

## 7. Performances (testé)

Mesures prises dans l'éditeur en mode `-game`, en 1920 × 1080 fenêtré, sur la machine de développement.

| Mesure | FPS |
|---|---|
| Preset FAIBLE (même vue) | 244 |
| Preset MOYEN | 152 |
| Preset ÉLEVÉ | 108 |
| Preset ULTRA | 79 |
| Match TDM 10 joueurs, 60 s, R2 (runs E1 à G2) | 85 à 89 |
| Match TDM 10 joueurs, 60 s, R2 final (run G3) | 105,7 |

L'écart entre G3 et les runs précédents vient probablement des différences de vue et de combat entre les matchs. Aucune optimisation n'a été faite entre les deux.

## 8. Tests exécutés (en jeu, sondes `Tools/Tests/lot16_probe.py`)

### Run FA — menu, mort, graphismes : 26/26

- Le catalogue lance R2 ; LANCER ouvre l'écran de classe ; les 3 classes s'affichent avec leurs vraies données. Par exemple, le SMG affiche « 6 AU CORPS · 4 À LA TÊTE · 923 COUPS/MIN ».
- Clic sur ÉCLAIREUR → le joueur apparaît avec SMG + pistolet. Les touches 3 et 4 ne changent rien.
- Un bot Assaut tire réellement à la tête du joueur → élimination en 4 tirs.
- Écran de mort : « ÉLIMINÉ PAR VIPÈRE · HEADSHOT ». Le match n'est pas en pause et l'élimination est enregistrée comme headshot.
- SNIPER choisi sur l'écran de mort :
  - le joueur réapparaît avec SR96 + pistolet, 3,7 s après le choix ;
  - le temps et le score sont conservés ;
  - le joueur a 100 PV.
- Les presets FAIBLE à ULTRA appliquent les niveaux 0 à 3.
- Le compteur affiche « FPS : 80 ». L'ini contient `bShowFPS=True` et `sg.ShadowQuality=3`. Le compteur disparaît quand on désactive l'option.

### Run FB — combat et projectiles : 11/13

| Test | Résultat |
|---|---|
| SR96, 1 tir à la tête | éliminé ✔ |
| SR96, 2 tirs au corps | 45 PV après le 1er, éliminé au 2e ✔ |
| Headshot du joueur | compteur +1, texte HEADSHOT affiché ✔ |
| Fusil corps / tête / membre | 4 / 3 / 5 tirs (26, 42, 22 par tir) ✔ |
| SMG corps / membre | 6 tirs (18) / 15 par tir ✔ |
| SMG tête | ✘ 5 tirs dont 1 manqué (dispersion de l'arme) ; 27 par tir touché, comme prévu |
| Pistolet corps | ✘ 5 tirs dont 1 manqué (dispersion) ; 30 par tir touché, comme prévu |
| Balle FBX en vol | vue ✔ |
| Tir dans un mur | aucune balle restante ✔ |
| Pool | 2 balles créées, 39 réutilisées ✔ |

Les 2 échecs viennent de tirs manqués à cause de la dispersion normale de l'arme. Ce ne sont pas des erreurs de dégâts.

### Run FC2 — lignes de vue, sur la map finale avec noyaux de béton : succès

- Entre les deux cours de spawn : **0** ligne de vue sur 441 paires de points, à 3 hauteurs.
- Le test porte sur 1 121 positions **réellement accessibles**, c'est-à-dire reliées à un spawn par la navmesh.
- Aucune position du milieu ni de la moitié adverse ne voit l'intérieur d'une cour de spawn. Les 84 et 64 positions qui voient une cour sont dans la moitié de cette même équipe.

### Matchs IA de 60 s sur R2

| Run | Mode | Distance médiane parcourue | Bots coincés > 10 s | Éliminations | FPS |
|---|---|---|---|---|---|
| E1 | TDM Normal | 130 m | 1 (socle de tour, corrigé ensuite) | 8 | 86 |
| E2 | TDM Difficile | 130 m | 0 | 12 | 89 |
| F1 | TDM Normal | 121 m | 0 | 9 | 87 |
| F2 | TDM Facile | 103 m | 2 (sous un convoyeur, corrigé ensuite) | 9 | 85,5 |
| G1 | TDM Facile (code final) | 245 m | 0 | 4 | 87 |
| G2 | TDM Normal (code final) | 166 m | 1 (près de l'escalier de l'OPS POST) | 6 | 88 |
| **G3** | **TDM Normal (map finale)** | **157 m** | **0** | **9** | **105,7** |
| D3 | Match à mort, 7 bots | 49 m | 1 | 18 | 89 |

- Le StateTree n'a jamais été relancé : il tournait chez tous les bots vivants.
- Le watchdog a fait 6 à 14 relances de bots inactifs par match.
- Des bots des 3 classes ont été observés : G3 a compté 3 Assaut, 6 Éclaireur et 2 Sniper apparus.

### Navigation (testé dans l'éditeur, après chaque génération)

Les 13 trajets de contrôle sont tous trouvés, sans trajet partiel :
- d'un spawn à l'autre ;
- vers la grue et les trémies ;
- vers une tour de l'usine et le passage sous un convoyeur ;
- à l'intérieur et au fond des hangars ;
- dans la ruelle ;
- à l'intérieur et sur le toit de l'OPS POST, depuis les deux équipes.

## 9. Ce qui n'a pas été vérifié automatiquement (analyse ou manuel)

- **Différences de difficulté en duel** : la mesure automatique a échoué. Le bot, figé par la sonde pour le placer, ne s'engageait plus. Les différences reposent pour l'instant sur les paramètres ci-dessus (analyse) et sur les statistiques de match (testé). Il faut vérifier à la main.
- **SR96 des bots** : aucun bot Sniper n'a tiré pendant le test FB. Les dégâts du SR96 sont testés pour le joueur seulement.
- **Son du headshot** : il est joué par le code, mais un test automatique ne peut pas confirmer qu'il est audible.
- **Captures en jeu** : celles des voies, des bots et de la fenêtre ont été prises avant l'ajout des noyaux de béton. Les noyaux sont presque entièrement cachés dans les blocs, et les captures éditeur 01 à 15 montrent la version finale.

## 10. Problèmes restants

- **Bots coincés** : il en reste au plus 1 par match dans les derniers runs (zone de l'usine, pied de l'escalier de l'OPS POST). Le watchdog finit par le dégager, mais pas toujours avant 10 s.
- **Panneaux de spawn** : ils ont été retirés, car leur texte se voyait inversé à travers les murs.
- **Hangars** : sans mezzanines (`Interior_2/4` retirés).
- **Pas de capture HUD SMG** : la capture prévue faisait face à un mur. Le HUD fusil, pistolet et SR96 est capturé.
- **Ramassages** : en mode classe, les armes au sol ne donnent plus de 3e arme, seulement des munitions.
- **Multijoueur** : non implémenté. Les dégâts sont seulement préparés côté autorité.
- **Crédits** : l'auteur du modèle `9mm Luger.fbx` est inconnu. Il est à préciser dans `Docs/CREDITS.md`.

## 11. Vérifications manuelles à faire dans Unreal Editor

1. **Lancer une partie** : Menu → JOUER → QUARRY OUTPOST, TDM, 9 bots en Normal → LANCER. Choisir une classe, puis LANCER LA PARTIE.
2. **Ressenti des 3 classes** : vérifier le recul et le rythme de chaque arme, et confirmer que les touches 3 et 4 ne font rien.
3. **Duels de difficulté** : jouer une partie en Facile puis une en Difficile. Les bots en Difficile doivent réagir et toucher nettement plus vite, sans viser la tête à coup sûr.
4. **Son du headshot** : à l'écoute, il doit se distinguer de la touche normale sans être agressif.
5. **Balle visible** : vérifier sa taille et son traceur en tir normal, sans ralenti. Les réglages sont dans `BP_ShooterProjectile_Bullet` / `_SniperBullet`, catégorie *Projectile|Bullet*.
6. **Escaliers, toit et fenêtres de l'OPS POST** : monter sur le toit, tirer depuis une fenêtre, vérifier qu'aucun endroit ne bloque le joueur.
7. **Spawns** : depuis la carrière haute et depuis le toit de l'OPS POST, vérifier qu'on ne voit pas dans la cour adverse.
8. **Graphismes** : Options → GRAPHISMES → ULTRA → APPLIQUER puis CONFIRMER. Relancer le jeu et vérifier que le preset est conservé. Faire de même avec « Afficher les FPS ».
9. **Noyaux de béton** : en vue de près, vérifier que la bande de béton visible entre les blocs des cours est acceptable sur le plan visuel.

## 12. Captures (`Docs/LOT16_captures/`)

Les 32 captures sont toutes réelles, prises dans l'éditeur ou en jeu.

| # | Fichier | Contenu |
|---|---|---|
| 01–03 | `overview_editor`, `topdown_editor`, `overview_ingame` | Vue d'ensemble |
| 04–06 | `lane_a_quarry`, `lane_b_processing`, `lane_c_yard` | Les 3 voies |
| 07–08 | `spawn_south_courtyard`, `spawn_exit_baffle` | Cour de spawn et sortie derrière la chicane |
| 09–10 | `ops_post`, `ops_post_stair` | OPS POST et son escalier |
| 11 | `window_usable` | Fenêtre utilisable (tir depuis l'intérieur) |
| 12 | `roof_accessible` | Étage accessible (joueur sur le toit) |
| 13–15 | `covers_lane_a/b/c` | Couvertures |
| 16–17 | `bots_moving_b/c` | Bots en déplacement (IA réelle) |
| 18–20 | `class_assault/scout/sniper` | Écran de classe |
| 21–23 | `hud_rifle`, `hud_pistol`, `hud_sr96` | HUD par arme |
| 24–25 | `headshot_zoom`, `death_screen_headshot` | Retour headshot (joueur et bot) |
| 26–27 | `bullet_in_flight`, `bullet_in_flight_2` | Projectile FBX en vol (ralenti) |
| 28 | `graphics_ultra` | Preset ULTRA |
| 29–30 | `fps_counter`, `fps_counter_zoom` | Compteur FPS |
| 31–32 | `graphics_faible_vs_ultra`, `graphics_moyen_vs_eleve` | Comparaison des presets |

## 13. Fichiers du lot

### Nouveaux fichiers C++

- `Variant_Shooter/ShooterBalanceData.h/.cpp`
- `Weapons/ShooterProjectilePool.h/.cpp`
- `UI/ShooterClassSelectUI.h/.cpp`

### Fichiers C++ modifiés

- Cœur du jeu : `ShooterMatchTypes.h`, `ShooterCharacter`, `ShooterGameMode`, `ShooterGameState`, `ShooterPlayerController`, `StrikeForceGameInstance`.
- Armes : `Weapons/ShooterWeapon`, `Weapons/ShooterProjectile`.
- IA : `AI/ShooterNPC`, `AI/ShooterAIController`.
- Interface : `UI/ShooterWeaponHUD`, `UI/ShooterMatchHUD`, `UI/ShooterMainMenuUI`, `UI/ShooterSettingsUI`.
- Réglages : `Settings/StrikeForceUserSettings`.

### Assets

- Map : `Content/Maps/L_QuarryOutpost_R2.umap`.
- Données : `Content/Variant_Shooter/Data/DA_SF_Balance`.
- Projectile : `Content/Weapons/Shared/Projectile/`.
- Son : `Content/Audio/UI/Waves/SW_SF_UI_Headshot`.
- Valeurs par défaut des Blueprints de projectile, modifiées par script Python.

### Outils

- `Tools/AssetSetup/setup_lot16_assets.py`
- `Tools/MapBuilders/build_quarry_outpost_r2.py`
- `Tools/Tests/lot16_probe.py`
- Retouches de `lot14_flow_probe.py`, `lot15_map_preview.py` et `build_quarry_outpost.py`.

### Régénérer R2

Avec l'éditeur fermé :

```
UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities
    -ExecCmds="py C:/Dev/Projects/StrikeForce/Tools/MapBuilders/build_quarry_outpost_r2.py" -unattended -nosplash
```

Variables d'environnement facultatives :
- `SF_BUILD_REPORT` : fichier du rapport de génération ;
- `SF_SCREENSHOTS` : dossier des captures de revue ;
- `SF_QUIT_EDITOR=1` : ferme l'éditeur à la fin.
