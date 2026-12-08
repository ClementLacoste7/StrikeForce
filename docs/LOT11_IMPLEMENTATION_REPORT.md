# Lot 11 — Intégration de la SMG et du SR96 : rapport d'implémentation

Date : 5 novembre 2026. Moteur : Unreal Engine 5.6.1. Aucun commit n'a été créé.

Ce rapport couvre les lots 11.0 à 11.5. Il distingue ce qui a été **mesuré ou exécuté** (marqué « vérifié ») de ce qui est **déduit** ou **reste à contrôler à l'œil ou à l'oreille**. Les captures citées sont dans `Docs/LOT11_captures/`.

---

## 0. Résumé

| | SMG « MP7 SMG » | Sniper « SR-S96 » |
|---|---|---|
| Touche | 3 (`"` en AZERTY) | 4 (`'` en AZERTY) |
| Blueprint | `BP_ShooterWeapon_SMG` (enfant de `BP_ShooterWeaponBase`) | `BP_ShooterWeapon_SR96` (enfant de `BP_ShooterWeaponBase`) |
| Animations | 10 animations du pack retargetées sur le mannequin | 12 animations du pack retargetées sur le mannequin |
| Particularités | Automatique, 923 coups/min, rechargement animé du pack | Culasse manuelle synchronisée, lunette ×4 / ×7 / ×10, vue lunette |
| Tests en jeu | Vérifié (sonde automatisée, 1920 × 1080) | Vérifié (sonde automatisée, 1920 × 1080) |

Le fusil et le pistolet ne sont ni remplacés ni modifiés : leurs Blueprints, leurs animations et leurs réglages sont intacts. Leur comportement a été revérifié en jeu (section 9).

Dernière exécution de la sonde : **38 vérifications réussies sur 40**. Les deux échecs portent sur les bots et ne sont pas déterministes (section 9.4).

---

## 1. Lot 11.0 — Migration sélective

### Méthode

- **Outil** : Migrate d'Unreal (`IAssetTools::MigratePackages`), lancé depuis le projet d'audit `StrikeForcAssetAudit` (UE 5.6.1) vers `StrikeForce/Content`, une fois par pack. Les dépendances sont incluses ; un asset déjà présent n'est jamais écrasé.
- **Rangement** : les deux dossiers migrés ont été déplacés dans Strike Force avec l'éditeur (`rename_directory`), qui corrige les références. Aucun redirecteur n'est resté.
  - `/Game/IronbellyStudios` devient `/Game/Weapons/SMG/Pack` (structure d'origine conservée).
  - `/Game/SR_S96` devient `/Game/Weapons/SR96/Pack`.
- **Intégrité** :
  - Le projet d'audit est inchangé : les hashes SHA-1 de ses 161 fichiers `Content` sont identiques avant et après (vérifié).
  - `AssetAudit55` n'a pas été ouvert.
  - Aucun fichier existant de Strike Force n'a été modifié par la migration (liste des fichiers comparée avant et après, vérifié).

### Ce qui a été transféré

| Pack | Fichiers | Taille | Contenu |
|---|---|---|---|
| SMG | 52 | 130 Mo | Mesh de l'arme et ses matériaux et textures ; organes de visée (static mesh) ; douille ; 10 animations des bras ; 3 animations de l'arme ; 10 ondes sonores ; bras du pack (`SK_Arms`, source du retargeting) |
| SR96 | 71 | 161 Mo | Mesh du fusil, chargeur et balles ; 12 animations des mains ; 3 animations de l'arme ; ondes et cues du pack ; mains du pack (`SK_FPS_Hands`, source du retargeting) |

**Exclus** : cartes et Blueprints de démonstration, montages, Anim Blueprints du pack, mallette, inspection d'arme, silencieux. Le silencieux est quand même arrivé avec les dépendances (mesh statique inutilisé).

### Effet Cascade et références `/Game/MP7`

Ces références cassées étaient entraînées par un seul asset, l'animation `AS_Weapon_SR_S96_Shoot`, via son notify `PlayParticleEffect`. Mesure faite : cette animation ne déplace que la détente, sur 1,4 cm. Elle **n'a pas été transférée**, et l'effet Cascade, ses matériaux et ses textures ne sont donc jamais entrés dans Strike Force.

Contrôle final (`Tools/AssetSetup/check_lot11_assets.py`, vérifié) : 187 paquets examinés, **0 référence cassée, 0 référence à `/Game/MP7`**.

Le flash de bouche des deux armes est celui du jeu (`UShooterMuzzleFlashComponent`, Lot 5), le même système que pour le fusil et le pistolet.

### Seule modification d'un asset du pack

`SK_SR_96` n'a pas de socket au bout du canon. Le socket `Muzzle` lui a été ajouté, à la position mesurée sur les 684 sommets de l'extrémité du canon (98 cm). Ce socket appartient au mesh, pas au squelette ; les animations n'en dépendent pas.

Toutes les autres adaptations sont des **copies distinctes** (voir section 3).

---

## 2. Organisation du contenu

```
Content/Weapons/
  Shared/Retarget/   IK_SF_Manny_FP, IK_SF_Ironbelly_Arms, IK_SF_SR96_Hands,
                     RTG_SF_Ironbelly_To_Manny, RTG_SF_SR96_To_Manny
  SMG/
    Pack/            contenu du pack Ironbelly (inchangé)
    Animations/      A_FP_SMG_* (10, retargetées), DA_FP_SMG
    Animations/Weapon/  A_SMG_Weapon_Reload, A_SMG_Weapon_Fire (copies sans notify)
    Audio/           SCUE_SMG_Fire_FP, SCUE_SMG_Fire_3P, SCUE_SMG_Reload
    Blueprints/      BP_ShellCasing_SMG
  SR96/
    Pack/            contenu du pack SR-S96 (+ socket Muzzle)
    Animations/      A_FP_SR96_* (12, retargetées), DA_FP_SR96
    Animations/Source/  copies des animations du pack sans la piste root (source du retargeting)
    Animations/Weapon/  A_SR96_Weapon_Bolt, A_SR96_Weapon_Reload (copies sans notify)
    Audio/           11 cues SCUE_SR96_*
    Blueprints/      BP_ShellCasing_SR96
Content/Variant_Shooter/Blueprints/Pickups/
  Weapons/BP_ShooterWeapon_SMG, BP_ShooterWeapon_SR96
  Projectiles/BP_ShooterProjectile_SniperBullet
```

---

## 3. Lot 11.3 — Retargeting et animations FPS

### IK Rigs et IK Retargeters

Ils sont créés par `Tools/AssetSetup/retarget_lot11_weapons.py`.

- **Rigs** : définitions de retargeting générées automatiquement (UE4 et UE5 Manny reconnus). Le rig du mannequin a en plus un solveur IK corps entier.
- **Retargeters** :
  - opérations par défaut d'UE 5.6, sans Root Motion ;
  - pose de retargeting de la cible alignée sur la source ;
  - bras pilotés vers les mains du pack (Blend To Source = 1) ;
  - IK des jambes désactivée.
- **Animations retargetées** : seules les 22 utilisées par le jeu.

### Deux problèmes rencontrés et leur correction

1. **Racine tournée du SR96.**
   - Constat : toutes les animations du SR96 tournent l'os `root` de −90°. Retargetées telles quelles, le mannequin finit tordu et les mains sont à 18–27 cm de leur place (mesuré).
   - Correction : des copies sans la piste root (`Animations/Source/*_NoRoot`) servent de source. Le mouvement est le même, le corps fait face à +Y comme le mannequin. Les originaux du pack ne sont pas modifiés.
2. **Précision des mains.**
   - Constat : même ainsi, l'IK du retargeter laissait les mains jusqu'à 7 cm de leur place pour le SR96 (2 cm pour la SMG). L'orientation de la main dérivait jusqu'à 20°, alors qu'une main porte l'arme.
   - Correction : une passe « mains » réécrit chaque animation retargetée à 30 i/s, avec une IK à deux os. Main à la position exacte du pack, coude vers celui du pack, rotation de la main égale à celle du pack (à un décalage constant près). Les doigts, les os de torsion et la colonne restent ceux du retargeter.

### Fidélité mesurée (`check_lot11_retarget.py`, vérifié)

| | Avant la passe mains | Après |
|---|---|---|
| Mains SMG (boucles / rechargement) | 0,2–0,6 cm / 2 cm | 0,0 cm / 0,24 cm (clavicule tournée de 6,5° au plus, une main étant hors de portée) |
| Mains SR96 | 3,6–9,6 cm | 0,0 cm |
| Dérive de l'arme sur la main qui la porte | jusqu'à 1,9 cm et 20° | 0,0 à 0,24 cm et 0,1° |

**Écarts de coude** (normaux, car le mannequin n'a pas les mêmes longueurs d'os) :
- 3 à 5 cm pour la SMG ;
- coude gauche du SR96 : 1,3 à 9 cm ;
- coude droit du SR96 : 11 à 37 cm. Le coude est orienté vers celui du pack, mais les bras du pack SR96 sont très écartés. **À vérifier à l'œil** (section 10).

### Lecture en jeu : les « animations de vue »

Les packs sont des animations FPS complètes, faites pour une caméra. Le système existant (Lot 8) ajoute du mouvement à la tenue du template. Une **branche séparée** de la couche `UShooterFPArmsAnimInstance` a donc été ajoutée. Elle n'est active que si le Data Asset de l'arme renseigne `View Idle` ; le fusil et le pistolet passent par le code inchangé.

- **Placement** : tout le corps des bras est placé tel qu'il est par rapport à la caméra de l'animation (`View Camera`), sauf la tête, qui porte la caméra et reste où le template la met.
- **Échelle des écarts** : seulement les bras laissait les épaules loin du torse, et seulement le haut du corps laissait la taille étirée de 71 à 77 cm en regardant en haut ou en bas. Les deux étirements étaient visibles en capture. La seule jonction restante est au cou (5 cm pour la SMG, 12 cm pour le SR96, mesurés), à l'intérieur de la découpe de tête du matériau.
- **Dégagement des bras** (repris du Lot 8.1, 24 cm) : un bras trop près de l'œil est écarté par la clavicule, puis la main est replacée exactement, donc l'arme ne bouge pas. Distance œil–bras mesurée : **26,4 à 26,6 cm**, à niveau, à −70° et à +60° (seuil du Lot 10 : 22 cm).
- **Composition** : comme un Anim Graph, en espace local.
  - idle + marche selon la vitesse ;
  - sprint ;
  - visée par le blend de visée, avec, pour le SR96, le trajet de `AimIn` / `AimOut` ajouté ;
  - tir en mouvement additif depuis la première image, avec fondu enchaîné d'un tir à l'autre en automatique ;
  - rechargement et culasse à la progression de l'arme ;
  - prise en main et rangement sur `Equip Time` / `Holster Time`.
- **Petits mouvements procéduraux** : saut, réception, et pose de glissade du fusil.
- **Kick et balancement** : le composant de ressenti agit toujours, car les bras sont placés par rapport à la caméra *sans* ses décalages.
- **Sons** : les copies retargetées n'ont aucun notify, et les animations de l'arme sont des copies sans notify, jouées sans déclencher de notify. Tous les sons passent par le système audio du jeu : **aucun son ne peut être joué deux fois** (vérifié, section 9).

---

## 4. Nouveaux Blueprints et Data Assets

| Asset | Rôle |
|---|---|
| `BP_ShooterWeapon_SMG`, `BP_ShooterWeapon_SR96` | Armes, enfants de `BP_ShooterWeaponBase`. Anim Blueprints : `ABP_FP_Weapon` / `ABP_TP_Rifle` (la tête et le corps à la troisième personne restent ceux du fusil) |
| `DA_FP_SMG`, `DA_FP_SR96` | `UShooterFPAnimSet` : animations de vue, caméra du pack, réglages de glissade et de saut repris du fusil |
| `BP_ShellCasing_SMG` (0,8 × 2,6 cm), `BP_ShellCasing_SR96` (1,4 × 8 cm) | Douilles (classe du Lot 5) |
| `BP_ShooterProjectile_SniperBullet` | Enfant de la balle du jeu, à 40 000 cm/s |

**Attaches.**
- La SMG est portée par la **main droite** (`hand_r`) ; le SR96 par la **main gauche** (`hand_l`), comme dans les packs (socket `GripPoint`). Les décalages sont mesurés sur les animations (`First Person Attach Socket/Offset`).
- La troisième personne utilise `HandGrip_R`, avec le décalage qui reproduit la tenue de l'idle FPS. **Non vérifié à l'œil** : aucun bot ne porte ces armes et le mesh à la troisième personne du joueur lui est caché.

---

## 5. Lot 11.4 — Modifications C++

Toutes sont **additives** : chaque nouvelle propriété a une valeur par défaut qui reproduit l'ancien comportement (0, None ou false).

| Fichier | Modification |
|---|---|
| `ShooterWeapon.h/.cpp` | **Rangement** (`Holster Time`, `StartHolster`) ; **culasse manuelle** (`bManualCycle`, `Cycle Delay`, `Cycle Time`, `Cycle Sounds`, douille éjectée pendant le cycle, cycle interrompu rejoué à la reprise) ; **niveaux de zoom** (`Aim Zoom Fields Of View`, `ChangeAimZoom`), champ de vision pendant rechargement et culasse (`Aim Field Of View While Busy`), vue lunette (`bScopeOverlay`) ; **animations du mesh de l'arme** au tir et pendant la culasse, unifiées avec celle du rechargement (`UpdateWeaponMeshAnimation`, remplace `SetWeaponReloadAnimationPlaying`, même comportement pour le pistolet) ; **attache** par arme (socket et décalage, 1re et 3e personne) ; **pièces statiques** sur sockets (`Attached Parts` : chargeur, organes de visée) ; **FOV des bras** par arme ; sons de visée et de rangement ; accesseurs de progression pour l'animation |
| `ShooterWeaponTypes.h` | `FShooterTimedSound::bStopWhenInterrupted` (un son long coupé si l'action est interrompue) ; `FShooterWeaponPart` |
| `ShooterCharacter.h/.cpp` | Touches 3 / `"` et 4 / `'` ; zoom à la molette en visée (sinon changement d'arme comme avant) et à la croix haut / bas de la manette ; changement d'arme avec rangement (arme en attente modifiable, même arme reprise) ; pas de sprint pendant une culasse ou un rangement ; zoom du SR96 suivi sans à-coup ; vue lunette (bras et arme masqués) ; FOV des bras par arme ; attache par arme ; SMG et SR96 ajoutés au paquetage par défaut |
| `ShooterAimComponent.h/.cpp` | Transition douce entre deux zooms (`Zoom Change Speed`) ; sensibilité ramenée au zoom au-delà du zoom de visée normal (`bScaleSensitivityWithZoom`). Le fusil et le pistolet visent à 65° : aucun changement pour eux |
| `ShooterFPAnimSet.h` | Section « View Animations » |
| `ShooterFPArmsAnimInstance.h/.cpp` | Branche « animations de vue » (section 3), entrées de l'arme, accesseurs de test |
| `ShooterWeaponFeelComponent.h` | Accesseurs des transformations de base |
| `ShooterWeaponHUD.h/.cpp` | Lunette : masque circulaire et réticule duplex dessinés en mémoire au démarrage (aucun asset), grossissement affiché (×4 1/3) |
| `ShooterPlayerController.cpp` | Le HUD d'arme est créé en premier, pour que la lunette passe sous la vie et les scores. Un Z-order négatif n'avait aucun effet (constaté en capture) |
| `StrikeForceUserSettings.cpp`, `ShooterSettingsUI.cpp` | ARME 3, ARME 4 et ZOOM LUNETTE dans les touches fixes : le remappage refuse ces touches. Aide manette complétée |
| `ShooterAnimationEditorLibrary.h/.cpp` | Outil d'éditeur `AddMeshSocket` (le nom d'un socket ne peut pas être fixé depuis Python) |

**Pourquoi du C++ plutôt que des Blueprints** :
- la synchronisation de la culasse doit bloquer le tir, le rechargement et le sprint, et survivre aux changements d'arme : c'est la logique de `AShooterWeapon`, déjà en C++ ;
- la lecture des animations de vue se fait dans le proxy d'animation existant (thread d'animation).

---

## 6. Lot 11.5 — Paramètres et équilibrage

### Point de départ (mesuré)

- **Fusil et pistolet** : 25 de dégâts chacun.
- **Balle** : 8 000 cm/s (le Blueprint de la balle remplace les 3 000 cm/s du C++), gravité nulle, durée de vie = portée / vitesse.
- **Bots** : 100 PV, armés du **pistolet** (et non du fusil, contrairement à ce qu'indiquait la doc du Lot 3).
- **Joueur** : 500 PV.

Le système de points de vie n'a pas été modifié.

| Paramètre | Fusil (inchangé) | Pistolet (inchangé) | **SMG** | **SR96** |
|---|---|---|---|---|
| Dégâts | 25 | 25 | **19** (6 balles pour un bot) | **110** (1 balle pour un bot) |
| Cadence | 600 coups/min | 0,25 s | **0,065 s, 923 coups/min**, automatique | culasse : **1,77 s entre deux tirs** (0,3 + 1,467) |
| Chargeur / réserve | 40 / 120 | 10 / 30 | **40 / 160** | **5 / 20** |
| Rechargement | 2,0 s | 2,0 s | **3,72 s** (durée de l'animation et du son du pack) | **1,95 s** |
| Prise en main / rangement | 0,35 s / 0 | 0,35 s / 0 | **0,32 s / 0,30 s** | **0,80 s / 0,60 s** |
| Portée | 150 m | 150 m | **70 m** | **300 m** |
| Projectile | balle, 8 000 cm/s | balle | balle, 8 000 cm/s | **balle de sniper, 40 000 cm/s** |
| Dispersion base / max / par tir | 0,5 / 4 / 0,25 | idem | 0,8 / 5 / 0,18 | 2,5 (hanche) / 6 / 3 |
| Dispersion en visée | ×0,3 | ×0,3 | ×0,45 | ×0,01 |
| Dispersion en mouvement | ×2,2 | ×2,2 | ×1,6 | ×2,5 |
| Recul vertical / latéral | 0,55 / 0,22 | idem | 0,32 / 0,28 | 3,2 / 0,6 |
| Zoom | 65° | 65° | 65° | **×4 / ×7 / ×10** (28,07° / 16,26° / 11,42° pour un champ de 90°) ; 55° pendant rechargement et culasse |
| FOV des bras | 70° | 70° | 75° (caméra du pack) | 90° (caméra du pack) |

**Vitesse du sniper.** À 8 000 cm/s, une balle met 0,6 s à traverser l'allée de 48 m de la carte Industrial. La balle du SR96 est donc une classe à part, à 40 000 cm/s (0,12 s), sans changer celle des autres armes. Le moteur balaie la trajectoire à chaque image, ce qui évite qu'elle traverse une cible.

**Hors périmètre** : ni headshots ni chute des dégâts, conformément au brief.

**Modifier un réglage** : *Class Defaults* du Blueprint de l'arme, ou dictionnaires `SMG` / `SR96` en bas de `Tools/AssetSetup/setup_lot11_weapons.py`. Le script peut être relancé.

---

## 7. Commandes

| Action | Clavier / souris | Manette |
|---|---|---|
| SMG | 3, ou `"` en AZERTY | Y (arme suivante, comme avant) |
| SR96 | 4, ou `'` en AZERTY | Y |
| Zoom de la lunette (en visée) | Molette haut / bas | Croix haut / bas |
| Arme suivante / précédente | Molette, hors visée avec la lunette | Y |

Vérifié en jeu :
- les touches sont bien associées aux actions ;
- le remappage refuse 3 et `'` pour une autre action (`ConflictWithFixedControl`) ;
- les touches existantes ne changent pas (rechargement sur F, glissade sur C pour ce joueur).

La manette n'a pas été testée avec une vraie manette : seul l'association des boutons est vérifiée.

---

## 8. Optimisations

- **Textures** : les 13 textures 4K des armes réellement affichées sont limitées à 2048 px en jeu (`Max In-Game Size`), soit environ un quart de la mémoire vidéo. Les données source sont conservées et ce réglage est réversible. Effet sur la qualité : **à juger à l'œil**.
- **Pas de Scene Capture** : la lunette est un réglage de FOV plus un masque 2D. Pendant la vue lunette, les bras et l'arme ne sont plus dessinés.
- **Fréquence d'images** (sans bots, 1920 × 1080, fenêtre non active, vérifié) : fusil 109,7 i/s, pistolet 109,7, SMG 110,4, SR96 108,7. Aucun écart mesurable.
- **Contenu non utilisé en jeu** : bras des packs, leurs textures 4K, sources du retargeting et cues du pack. Ils ne sont référencés que par les sources. Ils seront empaquetés si le packaging inclut tout `Content`. **Recommandation** : ajouter `/Game/Weapons/SMG/Pack/FirstPersonArms` et les sources aux *Directories to never cook* au moment du packaging. Non fait : c'est un fichier de configuration du projet.

---

## 9. Résultats de compilation et de tests

### 9.1 Compilation

`Build.bat StrikeForceEditor Win64 Development` : **12 compilations**, toutes réussies sauf une. Celle-ci a échoué sur une erreur de syntaxe que j'avais introduite (chaîne de l'aide manette), corrigée et recompilée aussitôt. Aucun avertissement du code du projet ; seule la note habituelle sur la version de Visual Studio apparaît.

Le projet ne contient **aucun test d'automatisation Unreal** ; les 7 erreurs « Condition failed » de `LogAutomationTest` au démarrage existaient déjà.

### 9.2 Outils de test créés

| Outil | Ce qu'il vérifie |
|---|---|
| `Tools/AssetSetup/check_lot11_retarget.py` | Fidélité du retargeting, image par image |
| `Tools/AssetSetup/check_lot11_assets.py` | Références cassées, valeurs des Blueprints relues depuis le disque, textures |
| `Tools/Tests/lot11_weapons_probe.py` | Sonde en jeu sur la carte Industrial : actions par les fonctions du personnage, sans clavier ni souris ; mesures, sons et captures |

### 9.3 Tests réussis en jeu (dernière exécution, vérifiés)

| Domaine | Résultat |
|---|---|
| Inventaire | 4 armes sur les emplacements 1 à 4 |
| SMG | Prise en main ; animations de vue actives ; **16 coups/s** ; tir visé ; rechargement complet (munitions prises dans la réserve) ; rechargement interrompu par le sprint sans perte de munitions ; sprint ; saut (55,1 cm) ; glissade |
| SMG, sons | Son de tir FPS joué à chaque tir ; ondes du pack jamais jouées seules ; **un son de rechargement par rechargement** (3/3) |
| Changement d'arme | La SMG est rangée avant que le SR96 monte (0,32 s) ; **aucun tir pendant le rangement** |
| SR96 | Vue lunette en visée ; zoom ×4 → ×7 → ×10, butée à ×10, retour à ×7 ; un tir, puis la gâchette ne tire rien pendant la culasse ; cycle de **0,31 s à 1,77 s** après le tir ; vue lunette masquée pendant le cycle puis rétablie ; rechargement automatique après le dernier cycle ; culasse interrompue par un changement d'arme, rejouée à la reprise (1,37 s), avant tout tir |
| SR96, sons | Aucun cue du pack déclenché par une animation ; une ouverture et une fermeture de culasse par cycle (7 cycles, 7 + 7) ; chargeur retiré et inséré une fois par rechargement |
| Dégâts | SR96 : bot de 100 à −10 PV en un tir, soit exactement 110 (5 exécutions sur 7 ; dans les 2 autres, les tirs ont manqué une cible en mouvement) ; SMG (exécutions précédentes) : 100 → 81, 100 → 62, 100 → 43, par paliers de 19 |
| Régressions | Fusil : 10 coups/s, rechargement complet, bras hors animations de vue. Pistolet : 3 tirs coup par coup, rechargement avec son animation d'arme (le chemin refactorisé). Touches et remappage |
| Bras | 26,4 à 26,6 cm de l'œil à niveau, vers le bas et vers le haut ; jonction au cou de 5 cm (SMG) et 12 cm (SR96) |
| Lunette | Masque sous la vie, les scores et les munitions (capture) |

### 9.4 Tests non réussis ou non déterministes

- **« Les bots tirent sur le joueur »** :
  - réussi dans 4 des 7 exécutions de la partie bots, échoué dans 3 (aucun tir dans le délai) ;
  - dans les premières exécutions, sans retrait des bots, ceux-ci ont tiré jusqu'à 55 fois pendant les tests et tué le joueur ;
  - les bots n'ont pas été modifiés : leur pistolet passe par le même code, sans culasse ni rangement ;
  - leur comportement dépend de leur position et de leur perception au lancement.
- **« Une rafale de SMG blesse un bot »** : 4 réussites et 3 échecs. La cible bouge et la balle à 8 000 cm/s met environ 0,2 s à l'atteindre ; quand la rafale touche, les dégâts sont exacts.

### 9.5 Défauts trouvés pendant les tests et corrigés

- **Étirement du maillage en regardant vers le bas** (épaules, puis taille) : corrigé en faisant suivre la caméra à tout le corps (section 3).
- **Lunette recouvrant la vie** et laissant une fine bande claire en haut et en bas : corrigé (bandes sur les 4 côtés, ordre des widgets).
- **Libellé « ZOOM DE LA LUNETTE (EN VISÉE) »** débordant sur la colonne des touches : raccourci en « ZOOM LUNETTE ».

---

## 10. Problèmes restants et limites

1. **Défaut préexistant du fusil** : en regardant vers le bas, des « rubans » de maillage s'étirent à gauche (capture `rifle_look_down.jpg`). Il existait avant le Lot 11 et le fusil n'a pas été touché. La correction appliquée aux nouvelles armes ne vaut que pour les animations de vue.
2. **Le joueur subit les dégâts même avec `CanBeDamaged = false`** : `AShooterCharacter::TakeDamage` ne vérifie pas ce drapeau. C'est préexistant et sans effet en jeu normal ; c'est noté parce que cela empêche un mode « dieu » de test.
3. **Coude droit du SR96** : jusqu'à 37 cm plus près du corps que dans le pack, les bras du pack étant très écartés. Les mains sont exactes ; l'allure des bras est **à juger à l'œil**.
4. **Animations accélérées pour le jeu** :
   - prise en main du SR96 ×1,46 (1,167 s jouées en 0,8 s) ;
   - rangement du SR96 ×1,94 (1,167 s jouées en 0,6 s).
   Le rechargement de la SMG garde sa durée d'origine (3,72 s) pour rester synchronisé avec l'enregistrement du pack (une seule onde de 3,16 s).
5. **Visée en marchant** : animée (SMG : `WalkADS` du pack), mais **non contrôlée à l'image**. Le SR96 n'a pas d'animation de marche visée : la pose visée reste fixe, et la lunette couvre l'écran.
6. **Troisième personne** : décalage calculé, **non vérifié à l'œil** (aucun bot ne porte ces armes).
7. **Sons** :
   - **aucun n'a été écouté** ;
   - les tirs « 3P » réutilisent les ondes du pack, qui sont **stéréo**, alors que le Lot 9 prépare des ondes mono pour la spatialisation ;
   - le gain des tirs FPS (×0,5, comme le fusil) n'a pas été mesuré sur la sortie audio.
8. **Pas de version « à vide » des rechargements** (une seule animation par pack).
9. **Effet de bouche** : le flash procédural du jeu. Il n'y a ni fumée ni étincelles, comme pour les autres armes.

---

## 11. Contrôles manuels à faire dans Unreal Editor

Lancer la partie : ouvrir `Content/Maps/Industrial`, cliquer sur **Play**, puis :

1. **Touche 3 (SMG)** :
   - regarder la prise en main et l'idle ;
   - marcher en visant (clic droit maintenu + déplacement) ;
   - tirer en rafale à la hanche puis en visée ;
   - recharger (touche **F** pour ce joueur) ;
   - sprinter, sauter, glisser.
   À juger : la tenue, le recul (animation + recul de la vue), le rythme.
2. **Touche 4 (SR96)** :
   - viser (clic droit) et regarder le trajet de la lunette vers l'œil ;
   - tourner la molette (×4, ×7, ×10), tirer ;
   - regarder la culasse et le rechargement à la hanche.
   À juger : l'allure du **bras droit** pendant la culasse (point 3 de la section 10) et la vitesse de prise en main et de rangement (point 4).
3. **Changer d'arme** rapidement (1, 2, 3, 4, molette) pendant un rechargement et pendant une culasse : aucune arme ne doit tirer pendant un rangement, et les munitions doivent rester les mêmes.
4. **Écouter** :
   - le niveau des tirs de la SMG et du SR96 par rapport au fusil ;
   - les sons de culasse et de rechargement ;
   - le rendu des tirs entendus de loin (stéréo, point 7).
5. **Netteté des armes** : avec les textures limitées à 2048 px, ouvrir une texture `MP7A1_*` ou `T_SR_S96_*`, mettre **Max In-Game Size** à 0, et comparer.
6. **Manette** : croix haut / bas en visée avec le SR96, Y pour changer d'arme.
7. **Paramètres > Commandes** : relire la liste des touches fixes et l'aide manette.

Pour relancer les vérifications automatiques, voir l'en-tête de `Tools/Tests/lot11_weapons_probe.py`. La sonde écrit `Saved/Lot11/probe.json` et des captures dans `Saved/Screenshots`.

---

## 12. Régénérer les assets

Éditeur fermé, C++ compilé, dans cet ordre :

1. `retarget_lot11_weapons.py` :
   - étape `adapt`, puis étape `retarget`, dans l'éditeur complet (`UnrealEditor.exe ... -ExecutePythonScript=...`) ;
   - puis étape `hands`, en commandlet.
   Les commandes exactes sont en tête du script. Le retargeting par lot plante en commandlet, et retargeter une copie créée dans la même session bloque l'éditeur, d'où les deux lancements.
2. `check_lot11_retarget.py` (commandlet) : contrôle, et écrit les valeurs lues par l'étape suivante.
3. `setup_lot11_weapons.py` (commandlet, avec `GeometryScripting`) : animations d'arme, socket, sons, douilles, balle, Data Assets, Blueprints, textures.
4. `check_lot11_assets.py` (commandlet) : références et valeurs.

---

## 13. Bilan des lots 11.0 à 11.5

| Lot | Statut | Commentaire |
|---|---|---|
| 11.0 Migration sélective | **Fait, vérifié** | Outil Migrate, 123 fichiers, rangés dans `Weapons/SMG` et `Weapons/SR96`. 0 référence cassée, Cascade et `/Game/MP7` exclus. Projet d'audit intact |
| 11.1 SMG jouable | **Fait, testé en jeu** | Automatique 923 coups/min, toutes les animations demandées (idle, marche, sprint, tir, visée, marche visée, tir visé, rechargement, prise en main, rangement), transitions de visée fondues, sons du pack sans doublon |
| 11.2 SR96 jouable | **Fait, testé en jeu** | Culasse synchronisée et bloquante, lunette à 3 zooms avec transitions douces, vue lunette sans Scene Capture, rechargement, sons, munitions |
| 11.3 Retargeting | **Fait, mesuré** | IK Rigs et Retargeters, 22 animations, mains exactes après la passe de correction ; animations de vue isolées aux deux armes. Le fusil et le pistolet gardent leur système |
| 11.4 Extensions C++ | **Fait, compilé** | Culasse, rangement, zoom, animations de vue, lunette ; additives, sans régression mesurée sur le fusil et le pistolet |
| 11.5 Équilibrage et optimisation | **Fait (valeurs initiales)** | Paramètres documentés et modifiables, sniper à 40 000 cm/s, textures limitées à 2048 px, fréquence d'images inchangée. L'équilibrage reste à éprouver en partie réelle |

**Reste à faire par l'utilisateur** :
- les contrôles visuels et auditifs de la section 11 ;
- le choix final des valeurs d'équilibrage après quelques parties.
