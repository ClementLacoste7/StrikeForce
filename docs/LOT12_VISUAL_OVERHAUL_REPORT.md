# Lot 12 — Refonte visuelle : rapport

Date : 2026-11-05. Rien n'a été commité.

## 0. Résumé

| Volet | Fait | Limite |
|---|---|---|
| 12.1 Map Industrial | Éclairage et atmosphère retravaillés, 142 décals d'usure et de signalétique, infrastructure sur les murs d'enceinte nus | Aucun nouveau modèle 3D : le projet n'a ni kit modulaire, ni tuyauterie, ni machines. Les grandes formes restent celles du blockout. |
| 12.2 Joueur | Tenue « opérateur » vert ranger avec marqueur d'équipe bleu, identique en 1re et en 3e personne | Le joueur reste le mannequin Manny : il n'existe **aucun personnage militaire** dans le projet ni sur le PC |
| 12.3 Bots | 4 tenues ennemies (tan, olive, urbain, ardoise) avec marqueur rouge, attribuées à tour de rôle à chaque bot qui apparaît | Même limite : ce sont des mannequins repeints, pas des opérateurs |
| 12.4 Performances | Coût GPU inchangé (7,9 ms), FPS identiques à la marge de mesure près | +78 draw calls (décals) |
| 12.5 Tests | Captures avant/après depuis les mêmes points de vue, navigation, références, sonde de non-régression du Lot 11 (38/40, mêmes échecs qu'au Lot 11) | Rien n'a été joué à la main |

Les deux règles qui ont guidé ce lot :
- **ne rien fabriquer avec des primitives** ;
- **ne pas présenter le mannequin repeint comme un opérateur militaire**.

L'amélioration réelle porte sur l'ambiance, l'usure et la lisibilité. Pour obtenir de vrais opérateurs et un vrai décor industriel, il faut des assets à acquérir (section 7).

## 1. Audit (phase 1)

Cet état a été relevé avant toute modification, avec un script Python en lecture seule et une sonde en jeu.

**Map :**
- 1 816 acteurs, dont 1 623 meshes statiques (1 495 visibles), 61 décals, 47 lumières (18 avec ombres), 16 PlayerStarts, 28 points d'errance et 3 bots.
- Éclairage entièrement dynamique (Lumen, ray tracing matériel), avec **exposition fixe** (`r.DefaultFeature.AutoExposure=False`, biais 1).
- Soleil à 4 lux, pitch −38°, yaw 58°.
- Brouillard de hauteur à densité 0,012, sans couleur de diffusion : il ne faisait qu'assombrir le lointain.
- Post-process : saturation 0,92, contraste 1,06.

**Défauts visibles :**
- éclairage plat et presque uniforme : toutes les lampes avaient le même blanc chaud ;
- façades et murs d'enceinte nus ;
- couvertures du blockout unies (caisses olive, conteneurs) ;
- plafond surexposé sous la mezzanine ;
- ciel bleu uniforme ;
- ombres extérieures noires.

**Personnages :**
- Le joueur (`BP_ShooterCharacter`) et les bots (`BP_ShooterNPC`) utilisent tous `SKM_Manny_Simple` avec les matériaux d'origine `MI_Manny_01_New` et `MI_Manny_02_New`. Ce sont des mannequins blancs, identiques pour le joueur et pour les ennemis.
- Le mesh 1re personne est aussi Manny : ce sont les manches blanches qu'on voit à l'écran.
- Capsules : rayon 34, demi-hauteur 96.

**Assets disponibles, vérifiés et pas seulement présents :**
- Pack Megascans *Warehouse* : 65 meshes, et 11 décals non importés au Lot 6 (plaques rouillées, peinture écaillée, ligne au sol, chiffres 0, 4 et 5). Ils ont été examinés un par un ; 9 sont utilisables (le sang et la bande effilochée sont écartés).
- Bras FP des packs d'armes (`SK_Arms`, `SK_FPS_Hands`) : leurs squelettes sont propres à ces bras, distincts de celui de Manny. Ils sont inutilisables tels quels pour le personnage du joueur, qui est piloté par le corps Manny et les animations « view » du Lot 11.
- Projet Lyra présent sur le PC : style science-fiction et mannequins. Rien de militaire.

**Navigation :** NavMesh avec rayon d'agent 35 et hauteur 144. Les 17 trajets de référence sont valides.

**Défaut existant, hors périmètre :** les bots affichent au-dessus d'eux le texte de debug « Searching », produit par la *Debug Text Task* du StateTree `ST_Shooter`. Il n'apparaît pas en build Shipping. Je ne l'ai pas modifié, car cela touche l'IA ; voir la section 8.

## 2. Map Industrial (12.1)

La passe se trouve dans un nouveau script rejouable, `Tools/MapBuilders/visual_pass_industrial.py`. Elle s'exécute après la passe artistique du Lot 6 et en réutilise les garde-fous de placement. Le détail, les commandes et le retour en arrière sont dans `Docs/Maps/Industrial.md`, section 9.

**Éclairage et atmosphère :**
- **Soleil :** même direction, pour garder les taches de lumière des puits de jour. Il est plus chaud, ses ombres sont plus douces, et sa diffusion volumétrique passe à ×2,5.
- **Identité par zone :**
  - entrepôt en blanc chaud ×1,5 ;
  - voie A en sodium orangé ;
  - voie C et bureau en néon froid ;
  - spawns légèrement teintés à la couleur de l'équipe.
- **Correction sous la mezzanine :** les lumières d'appoint sont abaissées et adoucies.
- **Atmosphère :**
  - brume extérieure chaude et légère ;
  - horizon plus doux ;
  - brouillard volumétrique plus dense ;
  - un *Local Fog Volume* qui donne à l'entrepôt un air poussiéreux, avec environ 15 % de voile sur 40 m pour que les ennemis restent lisibles.
- **Post-process :** contraste 1,1, saturation 1,0, ombres froides, hautes lumières chaudes, exposition locale qui limite les hautes lumières, vignettage 0,42, léger grain.
- **Aucune lumière ajoutée, aucune ombre ajoutée.**
- **Itérations :** un premier essai, plus froid et plus exposé, rendait l'image plus plate et délavée (captures de travail non conservées). Il a été abandonné au profit de la version actuelle.

**Usure et signalétique (142 décals) :**
- **12 conteneurs :** coulures depuis le toit, rails rouillés au pied des côtés, peinture écaillée ternie en brun rouille, numéro au pochoir sur une extrémité.
- **16 caisses olive du blockout :** numéro de lot au pochoir et usure. Elles se lisent maintenant comme des caisses de matériel militaire.
- **Sols :** plaques d'acier, taches d'huile, allée piétonne jaune le long des racks sud de l'entrepôt, lignes blanches des quais de spawn.
- **Façades :** peinture écaillée au pied des murs, près des portes. Coulures sur les murs de spawn.

**Infrastructure :** chemins de câbles et boîtes de dérivation sur les murs d'enceinte nord et sud, en hauteur, sans collision. Ce sont des meshes du pack *Warehouse*, rien n'est construit avec des primitives.

**Ce qui n'a pas été fait, volontairement :**
- **Aucun objet avec collision ajouté.** Les couvertures, les chemins et les lignes de vue restent ceux du Lot 6. J'avais prévu des piles de ravitaillement militaire dans les spawns. Après analyse des chemins de sortie des spawns, elles auraient réduit des passages : je les ai retirées.
- Aucun « remplissage » d'espace : chaque décal a une raison d'être (usure d'un conteneur, marquage, plaque, tache sous une machine).

**Nouveaux assets :**
- 18 textures et 10 instances de décals dans `Content/Environment/Warehouse/…/Decals` : `RustPlate_A` à `D`, `PaintPeel`, `FloorLine`, `FloorLine_Yellow`, `Stencil_0`, `Stencil_4`, `Stencil_5`. Textures de 1024 px, et 2048 × 64 pour la ligne.
- Outils d'import :
  - `prepare_warehouse_textures.py` accepte une liste de noms et un recadrage sur l'opacité ;
  - `import_warehouse.py` a un mode `SF_ONLY_DECALS=1`, qui ne touche à aucun asset existant.
- La passe artistique du Lot 6 peut désormais être importée comme bibliothèque, avec `SF_ART_PASS_LIBRARY=1`. Son comportement normal est inchangé.

## 3. Joueur (12.2)

- **Tenue « opérateur » vert ranger mat**, appliquée **au mesh 3e personne et au mesh 1re personne**. Les bras vus en jeu ont donc la même teinte que le corps vu par les autres.
- **Marqueur d'équipe bleu** sur la poitrine.
- **Méthode :**
  - le matériau du mannequin recolore les plaques de coque à travers son masque de peinture (`Paint Tint`) ;
  - la sous-combinaison sombre est conservée ;
  - les plaques passent de brillantes (rugosité 0,1) à mates (0,6 à 0,7).
- **Inchangés :** mesh, squelette, animations (y compris les animations « view » du Lot 11), capsule, caméra FP. Aucune ligne de C++ n'a été modifiée pour le joueur.
- **Assets :**
  - `Content/Characters/Operators/Materials/MI_SF_Op_Player_Body` et `MI_SF_Op_Player_Torso` ;
  - surcharge des matériaux sur les deux meshes de `BP_ShooterCharacter`.
- **Honnêteté :** c'est un mannequin repeint, pas un opérateur avec gilet porte-plaques, casque et équipement. Les captures 19 à 22 montrent le résultat.

## 4. Bots (12.3)

**Code (C++, cosmétique uniquement).** Ajouts à `AShooterNPC` :
- `FShooterNPCAppearance`, la liste des matériaux par slot ;
- la propriété `AppearanceVariants`, catégorie *Appearance* ;
- `ApplyAppearance()`, appelée au `BeginPlay` ;
- le getter `GetAppearanceIndex()`.

Chaque bot qui apparaît prend la tenue suivante de la liste, y compris après une réapparition : une escouade ne montre jamais une seule tenue.

**Aucune modification** de l'IA, du StateTree, des dégâts, des capsules, des collisions ou des animations.

**4 tenues ennemies,** toutes avec un **marqueur rouge** lumineux sur la poitrine pour l'identification d'équipe :

| Variante | Plaques |
|---|---|
| `EnemyTan` | coyote / tan |
| `EnemyOlive` | olive |
| `EnemyUrban` | gris urbain |
| `EnemySlate` | gris ardoise bleuté |

**Lisibilité :**
- Le blanc pur du mannequin offrait un contraste maximal. Une première version des tenues était trop sombre dans l'entrepôt : je l'ai éclaircie et j'ai renforcé le marqueur (puissance 6).
- Dans les captures 16 à 18, les bots restent identifiables à 8, 15 et 25 m, grâce au marqueur rouge.
- **À confirmer en jouant**, voir la section 8.

**Taille :** aucune différence. Même mesh Manny, Quinn exclu, capsule 34 × 96 vérifiée en jeu sur les 3 bots et sur le joueur.

**Script :** `Tools/AssetSetup/setup_lot12_characters.py` crée les 10 instances et renseigne les deux Blueprints. Avec `SF_CHARACTERS_REVERT=1`, il retire les tenues des Blueprints.

## 5. Performances (12.4)

**Conditions de mesure,** identiques avant et après :
- sonde `Tools/Tests/lot12_visual_probe.py` en `-game`, 1920 × 1080, sans son, `t.MaxFPS 0` ;
- même PC de développement (RTX 4060, i7-14700F) ;
- fenêtre non focalisée.

**Deux mesures :**
- 22 vues fixes avec caméra libre ;
- un parcours de 8 zones, 5 s chacune, vue joueur avec les 3 bots en vue, plus un profil CSV (`csvprofile`).

| Mesure | Avant (Lot 11) | Après (Lot 12) |
|---|---|---|
| 22 vues fixes, FPS moyens | 105,6 | 104,6 |
| Parcours 8 zones, FPS moyens | 101,9 | 103,4 |
| Parcours : 99e centile / pire image | 16,4 ms / 34,1 ms | 14,1 ms / 29,6 ms |
| CSV : temps d'image moyen | 9,79 ms | 9,71 ms |
| CSV : **temps GPU** moyen | 7,92 ms | 7,93 ms |
| CSV : draw calls (moyenne) | 247 | 325 (+78) |
| CSV : primitives dessinées | 336 k | 336 k |

**Lecture :**
- **Aucun coût GPU mesurable.** Les écarts de FPS (±1,5) sont du bruit de mesure : sur une série intermédiaire, la même scène a donné 98 FPS, puis 104,6.
- Les +78 draw calls viennent des décals différés.
- L'image est limitée par le thread de rendu (environ 9,7 ms), pas par le GPU. C'est en partie le surcoût de l'exécutable éditeur en `-game` : une build packagée sera plus rapide.

**Budget :**
- aucune nouvelle ombre ;
- textures de décals en 1024 px ;
- meshes Nanite sans ombre portée pour l'infrastructure ;
- un seul volume de brouillard ;
- décals avec `fade_screen_size`, qui les masque au loin.

Les LODs ne sont pas concernés : tous les meshes du pack sont en Nanite, et les personnages n'ont pas changé de mesh.

## 6. Tests (12.5)

### Tests réellement effectués

| Test | Méthode | Résultat |
|---|---|---|
| Navigation | Reconstruction du NavMesh, 17 trajets, 28 points d'errance, 16 PlayerStarts (contrôles de la passe artistique) | Tout valide, à chaque exécution de la passe |
| Références | `Tools/AssetSetup/check_lot12_assets.py` : map, 2 Blueprints, nouveaux matériaux | 35 paquets, **0 référence cassée** |
| Contenu de la map | Même script | 47 lumières dont 18 avec ombres (inchangé), 203 décals, 195 acteurs de la passe |
| Tenues en jeu | Sonde Lot 12, partie *characters* | 3 bots avec 3 tenues différentes (indices 0, 1, 2) ; joueur avec sa tenue sur les meshes 3P et FP ; capsules 34 × 96 |
| Non-régression armes et mouvements | Sonde complète du Lot 11 (`lot11_weapons_probe.py`), sur la map modifiée | **38/40**, exactement les mêmes 2 échecs que la passe finale du Lot 11 (voir sous ce tableau) |
| Captures avant/après | Même sonde, mêmes points de vue, avant toute modification puis à la fin | `Docs/LOT12_captures/`, 22 paires |
| Performances | Voir la section 5 | Pas de régression |

**Détail de la non-régression du Lot 11 :**
- Contrôles réussis :
  - les 4 armes sur les touches 1 à 4 ;
  - le tir automatique du fusil et du SMG ;
  - le pistolet ;
  - les rechargements ;
  - le holster ;
  - la culasse, le zoom et la lunette du SR96 ;
  - le saut et la glissade avec le SMG ;
  - les animations « view » ;
  - les touches fixes ;
  - les réglages.
- Échecs (non déterministes) : « les bots tirent sur le joueur en 20 s » et « une rafale de SMG blesse un bot ». Ils dépendent de la position des bots au moment du test : bot derrière une couverture, hors de vue.

### Captures (`Docs/LOT12_captures/`)

Chaque fichier montre l'image avant à gauche et l'image après à droite.
- **01 à 12 : map.** Entrepôt, mezzanine, voies A et C, spawn, vue d'ensemble.
- **13 à 18 : bots.** Gros plans, groupe, vue joueur à 8, 15 et 25 m dans trois éclairages, visée.
- **19 à 22 : joueur.** Corps 3P de face et de dos, bras FP.

### Vérifications théoriques ou non faites

- **Aucune partie jouée à la main** : ressenti, lisibilité réelle en mouvement, confort visuel du brouillard.
- Les bots ont été **figés** pour les captures, sans contrôleur. Leur rendu en course et en combat n'a pas été capturé. Leur IA n'est pas modifiée, et la sonde du Lot 11, avec des bots actifs, est passée.
- Pas de test sur `Lvl_Shooter` : la passe ne touche que la map Industrial. Les tenues des bots s'y appliquent aussi, puisqu'elles sont dans le Blueprint.
- Rendu des décals vus de très près ou en angle rasant : non contrôlé au-delà des 22 vues.

## 7. Assets manquants (décision d'achat : la vôtre)

Ce qui suit est **ce qui empêche d'atteindre le niveau demandé** avec les ressources actuelles. Aucun achat n'a été fait.

### 7.1 Personnages (priorité 1)

| Besoin | Spécifications techniques |
|---|---|
| Opérateur militaire modulaire, joueur et bots (uniforme, gilet porte-plaques, casque, genouillères, gants, équipement) | Skeletal meshes **sur le squelette UE5 Manny** (`SK_Mannequin`), ou retargetables par IK Retargeter, pour garder toutes les animations actuelles. Pièces séparées (casque, gilet, sacs) pour créer des variantes. LOD0 de 40 à 80 k triangles avec 3 ou 4 LODs, ou Nanite skeletal (UE 5.5+). Textures 2K, 4K tolérée pour le corps. Plusieurs coloris ou camouflages, ou des matériaux recolorables. Taille proche de Manny (180 cm). |
| Bras FP assortis | Soit la même tenue utilisable en 1re personne (mesh complet avec masquage de la tête, comme aujourd'hui), soit des bras FP sur le squelette Manny. **Éviter les bras sur un squelette propriétaire** : ils ne fonctionneraient pas avec les animations « view » du Lot 11. |

**Pistes Fab à vérifier** (noms relevés par une recherche web ; je n'ai ouvert aucune page, rien n'est vérifié) :
- *Special Forces Modular Soldier* : présenté comme modulaire pour UE5 et compatible avec le retarget depuis SK_Manny et SK_Quinn, probablement [cette fiche](https://www.fab.com/listings/24ba78bb-f13c-477e-8ef0-03f644d433b5) ;
- *Modular Soldier / Military Character Pack* ;
- *Mercenary-Soldier Ultimate Modular Character Kit* : présenté comme riggé sur le squelette Epic UE5, avec des camouflages.

Pour les deux derniers, chercher le nom sur fab.com : la recherche a renvoyé d'autres fiches ([1](https://www.fab.com/listings/da89fcd4-5b37-4fc1-8809-55e9a0f9b2ec), [2](https://www.fab.com/listings/501e63eb-5f45-4105-9eb0-57f880b7bcaf)), mais sans que je puisse dire laquelle correspond à quel nom.

**Avant tout achat, vérifier sur la page :**
- la licence : Fab Standard License, avec usage commercial pour un jeu free-to-play ;
- la version d'UE supportée ;
- le squelette ;
- le nombre de triangles et les LODs ;
- la présence de bras FP.

### 7.2 Décor industriel (priorité 2)

| Besoin | Spécifications |
|---|---|
| Kit modulaire d'entrepôt et d'usine : murs, bardage, portes de quai, poteaux, fermes, escaliers, garde-corps | Meshes Nanite ou LODs, sur une grille de 50 ou 100 cm, matériaux PBR 2K, collisions simples fournies. Ce kit remplacerait les cubes du blockout **aux mêmes dimensions**, ce qui préserve le level design. |
| Tuyauteries, vannes, réservoirs, machines-outils, presse hydraulique, chariot élévateur, camion et remorque, conteneurs maritimes 20 et 40 pieds | Ce sont aujourd'hui des formes de blockout retexturées. Nanite, textures 2K, collisions simples. |
| Matériel militaire : caisses de munitions, caisses Pelican, sacs de sable, barrières HESCO, filets de camouflage, jerricans | Pour marquer l'identité militaire des spawns et des couvertures. Nanite et 2K. |

**Pistes Fab à vérifier** (noms relevés par une recherche web ; je n'ai ouvert aucune page, rien n'est vérifié) :
- *New Hell – Modular Nanite Kit-bash Pack* : tuyaux, réservoirs, poutres, plateformes ;
- *Industrial & Tools Pack Vol.1* : props industriels.

Chercher ces noms sur fab.com : la recherche a renvoyé des fiches ([1](https://www.fab.com/listings/11d5b2af-679d-4323-968f-5540af154d0f), [2](https://www.fab.com/listings/70c451a3-729a-4786-833d-79016f1eb205)), mais sans que je puisse dire laquelle correspond à quel nom.

Quixel Megascans, désormais sur Fab, propose aussi des collections industrielles scannées. Le pack *Warehouse* actuel en est une.

### 7.3 Textures et effets (priorité 3)

- Décals de signalétique : flèches, lettres au pochoir, consignes de sécurité.
- Textures de béton, d'asphalte et de tôle peinte supplémentaires, en 2K.
- Particules de poussière en suspension : un petit système Niagara de *dust motes*. Aucun n'existe dans le projet, et je n'ai pas voulu en bricoler un.

## 8. Interventions manuelles à faire dans Unreal Editor

1. **Jouer quelques manches** sur Industrial, en PIE (bouton Play) ou en Standalone. Points à juger :
   - la lisibilité des bots en tenue foncée, surtout dans l'entrepôt et sous la passerelle de la voie C ;
   - la gêne éventuelle du voile de brouillard ;
   - le confort visuel du grain et du vignettage.
2. **Si un bot est jugé trop peu visible :**
   - ouvrir `Content/Characters/Operators/Materials/MI_SF_Op_Enemy*_Torso` (double-clic) ;
   - augmenter `EmissivePower` (marqueur) ou éclaircir `Paint Tint`, dans les deux instances `_Body` et `_Torso` ;
   - ou reporter la valeur dans `setup_lot12_characters.py` et le relancer.
3. **Si l'air de l'entrepôt est trop dense ou trop léger :**
   - World Outliner → `Visual/Atmosphere/WH_Air_LocalFog` → Details → *Height Fog Density* (0,05) ;
   - pour garder la valeur après une relance de la passe, la reporter dans `tune_atmosphere` du script.
4. **Texte « Searching » au-dessus des bots** (antérieur à ce lot) :
   - ouvrir `Content/Variant_Shooter/Blueprints/AI/ST_Shooter` ;
   - sélectionner la tâche *Debug Text* de l'état de recherche et la désactiver.

   Ce texte n'apparaît qu'en build de développement. Je ne l'ai pas changé, car le brief interdit de toucher à l'IA sans nécessité.
5. **Lumen :** la qualité de la lumière indirecte dépend du réglage Global Illumination des paramètres du jeu. Les captures ont été faites avec les réglages actuels de l'utilisateur.

## 9. Fichiers

**Code C++ :**
- `Source/StrikeForce/Variant_Shooter/AI/ShooterNPC.h` et `.cpp` : variantes d'apparence. Les modifications du Lot 11 dans les autres fichiers sont préservées.

**Outils :**
- `Tools/MapBuilders/visual_pass_industrial.py` : nouveau ;
- `Tools/MapBuilders/data/industrial_lighting_lot11.json` : instantané de l'éclairage d'origine ;
- `Tools/MapBuilders/art_pass_industrial.py` : garde `SF_ART_PASS_LIBRARY` ;
- `Tools/AssetSetup/warehouse_catalog.py` : 9 décals ajoutés ;
- `Tools/AssetSetup/prepare_warehouse_textures.py` : sélection par nom, recadrage ;
- `Tools/AssetSetup/import_warehouse.py` : mode décals seuls, teintes et variantes de décals ;
- `Tools/AssetSetup/setup_lot12_characters.py` et `check_lot12_assets.py` : nouveaux ;
- `Tools/Tests/lot12_visual_probe.py` : nouveau. Parties `views`, `characters` et `perf` ; résultats dans `Saved/Lot12/probe_<tag>.json`.

**Contenu :**
- `Content/Maps/Industrial.umap` ;
- `BP_ShooterNPC` et `BP_ShooterCharacter` ;
- `Content/Characters/Operators/Materials/` : 10 instances ;
- 18 textures et 10 instances de décals dans `Content/Environment/Warehouse/`.

**Documentation :**
- `Docs/Maps/Industrial.md` : section 9 ajoutée ;
- ce rapport ;
- `Docs/LOT12_captures/`.

**Aucun asset supprimé.** `Config/DefaultEditor.ini` n'a pas été touché.

**Retour en arrière :**
- **Map :**
  - `visual_pass_industrial.py` avec `SF_VISUAL_REVERT=1` ;
  - une copie de la map d'avant le lot est aussi gardée hors du projet, dans le dossier temporaire de session.
- **Personnages :** `setup_lot12_characters.py` avec `SF_CHARACTERS_REVERT=1`.
