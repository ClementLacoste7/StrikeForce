# Système d'armes — Strike Force

Ce document décrit le système d'armes du Lot 3 : son architecture, la création d'une nouvelle arme et le réglage des armes existantes.

---

## 1. Architecture

Toutes les armes partagent **une seule classe C++** : `AShooterWeapon`. Une arme concrète (fusil d'assaut, pistolet, SMG, sniper, lance-grenades…) est un **Blueprint enfant** configuré dans ses *Class Defaults*. Aucune ligne de code n'est nécessaire pour créer une arme.

```
AShooterWeapon (C++)                  ← tir, munitions, rechargement, dispersion, recul, prise en main
 └─ BP_ShooterWeaponBase (Blueprint)  ← socket de bouche commun ("Muzzle")
     ├─ BP_ShooterWeapon_Rifle        ← arme principale par défaut
     ├─ BP_ShooterWeapon_Pistol       ← arme secondaire par défaut
     └─ BP_ShooterWeapon_GrenadeLauncher

IShooterWeaponHolder (interface C++)  ← ce qu'une arme attend de son porteur
 ├─ AShooterCharacter (joueur)        ← inventaire, emplacements 1/2, molette, visée, entrées
 └─ AShooterNPC (bots)                ← réserve infinie, rechargement automatique

UShooterAimComponent (sur le joueur)  ← recul de la vue et visée (zoom, sensibilité, vitesse)
AShooterProjectile                    ← dégâts et portée fournis par l'arme au tir
UShooterWeaponHUD (widget C++)        ← munitions, rechargement, réticule dynamique, marqueur de touche
```

### Principes

- **Pas de Tick sur les armes ni sur les projectiles.** Le tir, le rechargement et la prise en main utilisent des timers. La dispersion est calculée au moment où on en a besoin.
- **Le composant de visée ne tique** que pendant un recul, son retour ou une transition de visée.
- **Le HUD ne met à jour un texte que si sa valeur a changé.**
- **Les munitions ne sont transférées qu'à la fin du rechargement.** Un rechargement interrompu (changement d'arme, mort) ne fait donc jamais perdre de munitions.
- **Préparé pour le multijoueur, sans réseau pour l'instant.** L'état de l'arme (munitions, rechargement) est déjà regroupé sur l'arme, et les points de passage client/serveur sont commentés dans le code (`OnMatchEnded`, `NotifyHitConfirmed`, `RequestRestartMatch`).

### Fichiers

| Fichier | Rôle |
|---|---|
| `Variant_Shooter/Weapons/ShooterWeapon.h/.cpp` | Classe commune des armes |
| `Variant_Shooter/Weapons/ShooterWeaponHolder.h` | Interface entre une arme et son porteur |
| `Variant_Shooter/Weapons/ShooterAimComponent.h/.cpp` | Recul de la vue et visée |
| `Variant_Shooter/Weapons/ShooterProjectile.h/.cpp` | Projectile : dégâts, portée, confirmation de touche |
| `Variant_Shooter/ShooterCharacter.h/.cpp` | Inventaire, équipement de départ, entrées, visée |
| `Variant_Shooter/AI/ShooterNPC.h/.cpp` | Utilisation des armes par les bots |
| `Variant_Shooter/UI/ShooterWeaponHUD.h/.cpp` | HUD des armes |
| `Variant_Shooter/ShooterPlayerController.h/.cpp` | Création du HUD, marqueur de touche |

---

## 2. Créer une nouvelle arme

1. Dans le **Content Browser**, va dans `Content/Variant_Shooter/Blueprints/Pickups/Weapons`.
2. Fais un clic droit sur `BP_ShooterWeaponBase`, puis choisis **Create Child Blueprint Class**. Nomme-le par exemple `BP_ShooterWeapon_SMG`.
3. Ouvre-le, puis clique sur **Class Defaults** dans la barre d'outils.
4. Renseigne les éléments visuels :
   - **Components** : sélectionne `First Person Mesh` et `Third Person Mesh`, puis choisis le Skeletal Mesh de l'arme dans **Details > Mesh**. Le mesh doit avoir un socket nommé comme `Muzzle Socket Name`.
   - **Animation** : `First Person Anim Instance Class`, `Third Person Anim Instance Class` et `Firing Montage`. Copie les valeurs du fusil ou du pistolet selon la tenue de l'arme.
   - **Ammo > Projectile Class** : `BP_ShooterProjectile_Bullet` pour une arme à balles.
5. Règle les statistiques (voir la section 3) : nom, dégâts, cadence, mode de tir, munitions, dispersion, recul.
6. Clique sur **Compile**, puis sur **Save**.
7. Pour la donner au joueur, deux possibilités :
   - **Au départ** : ouvre `BP_ShooterCharacter`, puis dans **Class Defaults > Weapons > Default Loadout**, remplace ou ajoute l'arme. L'ordre compte : l'index 0 correspond à la touche 1 et l'index 1 à la touche 2.
   - **Par un ramassage** : ajoute une ligne dans `DT_WeaponData`, puis place un `BP_ShooterPickup` qui l'utilise.
8. Pour la donner à un bot : dans `BP_ShooterNPC`, règle **Weapon > Weapon Class**.

---

## 3. Référence des propriétés d'une arme

Elles se règlent dans **Class Defaults** de chaque Blueprint d'arme.

### Weapon

| Propriété | Défaut | Effet |
|---|---|---|
| `Weapon Name` | *(vide)* | Nom affiché sur le HUD. S'il est vide, il est déduit du nom de la classe (`BP_ShooterWeapon_Rifle` donne « RIFLE »). |

### Damage

| Propriété | Défaut | Effet |
|---|---|---|
| `Damage` | 25 | Dégâts par balle. Un projectile explosif (grenade) garde ses propres dégâts. 0 = dégâts du projectile. |
| `Max Range` | 15 000 cm | Portée maximale. Une balle qui ne touche rien est détruite au-delà. |

### Ammo

| Propriété | Défaut | Effet |
|---|---|---|
| `Projectile Class` | — | Projectile tiré |
| `Magazine Size` | 10 | Capacité du chargeur |
| `Reserve Magazines` | 3 | Nombre de chargeurs de réserve. Réserve = `Reserve Magazines` × `Magazine Size`. |
| `Reload Time` | 2,0 s | Durée du rechargement |
| `Auto Reload When Empty` | oui | Recharge seul quand le chargeur est vide |
| `Infinite Reserve Ammo` | non | La réserve ne diminue jamais. Activé automatiquement pour les bots. |

### Refire

| Propriété | Défaut | Effet |
|---|---|---|
| `Full Auto` | non | Tir automatique tant que la gâchette est maintenue |
| `Refire Rate` | 0,5 s | Temps entre deux tirs. La cadence en coups par minute vaut 60 / `Refire Rate` : 0,1 s donne 600 coups/min. |
| `Equip Time` | 0,35 s | Durée de la prise en main lors d'un changement d'arme. Pendant ce temps, on ne peut ni tirer ni recharger. |

### Spread

Les angles sont des **demi-angles de cône**, en degrés.

| Propriété | Défaut | Effet |
|---|---|---|
| `Base Spread` | 0,5° | Dispersion à l'arrêt, sans tirer |
| `Max Spread` | 4,0° | Plafond de la dispersion |
| `Spread Per Shot` | 0,25° | Dispersion ajoutée par chaque tir |
| `Spread Recovery Rate` | 7 °/s | Vitesse de retour à la précision de base |
| `Spread Recovery Delay` | 0,1 s | Délai après un tir avant que la précision ne revienne |
| `Moving Spread Multiplier` | ×2,2 | Multiplicateur à pleine vitesse. Il augmente progressivement avec la vitesse. |
| `Air Spread Multiplier` | ×3,5 | Multiplicateur en l'air |
| `Aiming Spread Multiplier` | ×0,3 | Multiplicateur en visée |
| `Full Spread Movement Speed` | 500 cm/s | Vitesse considérée comme « pleine vitesse » |

### Recoil

| Propriété | Défaut | Effet |
|---|---|---|
| `Recoil Vertical` | 0,55° | Montée de la vue à chaque tir, avec ±10 % de variation |
| `Recoil Horizontal` | 0,22° | Écart latéral maximal par tir |
| `Recoil Horizontal Bias` | 0,2 | Tendance latérale : −1 à gauche, 0 équilibré, 1 à droite |
| `Aiming Recoil Multiplier` | ×0,8 | Multiplicateur en visée |

### Aim

| Propriété | Défaut | Effet |
|---|---|---|
| `Aim Field Of View` | 0 | FOV en visée avec cette arme. 0 = valeur du personnage (65°). Mets environ 30 pour un sniper. |
| `Hide Crosshair While Aiming` | non | Masque le réticule en visée, pour une lunette |
| `Muzzle Socket Name` / `Muzzle Offset` | — | Point de sortie des projectiles |

### Animation et Feedback

| Propriété | Effet |
|---|---|
| `Firing Montage` | Animation de tir des bras. `FP_Rifle_Shoot_Montage` est déjà renseigné sur les armes du template. |
| `Reload Montage`, `Equip Montage` | Facultatifs. Le projet ne contient aucun montage dédié. |
| `Reload Animation` | Animation de rechargement jouée dans le slot `Weapon Animation Slot` (`Arms`), utilisée quand `Reload Montage` est vide. Fusil : `MM_Rifle_Reload`. Pistolet : vide depuis le Lot 8.2, son rechargement est dans son `First Person Anim Set` (voir `Docs/FPAnimation.md`, section 4 ter). |
| `Reload Weapon Animation` | Animation de l'arme elle-même pendant le rechargement (chargeur, culasse), jouée sur son mesh FPS à la progression du rechargement. Pistolet : `A_FP_Pistol_Reload_Weapon`. |
| `Fit Reload Animation To Reload Time` | L'animation dure exactement `Reload Time`, quelle que soit sa longueur d'origine. |
| `Dry Fire Animation` | Animation jouée en appuyant sur la détente avec une arme vide (`MM_Rifle_DryFire`, `MM_Pistol_DryFire`) |
| `Fire Sound` / `Fire Sound Volume` | Son de tir entendu par les autres (bots), spatialisé. Depuis le Lot 9 : `SCUE_Rifle_Fire_3P`, `SCUE_Pistol_Fire_3P` (voir `Docs/Audio.md`). Le son par défaut du C++ reste `FirstPersonTemplateWeaponFire02`. |
| `Fire Sound First Person` | Lot 9 : son de tir du joueur local, en stéréo et sans atténuation, joué **à la place** de `Fire Sound` (jamais les deux). Vide : `Fire Sound` sert aussi au joueur. |
| `Fire Sound Pitch Range` | Variation aléatoire de hauteur de chaque tir (0,96 à 1,04), pour que deux tirs ne sonnent jamais identiques |
| `Fire Sound Attenuation`, `Foley Sound Attenuation` | Atténuation selon la distance des tirs (`ATT_SF_Gunshot`, 90 m) et des manipulations (`ATT_SF_Foley`, 15 m) |
| `Reload Sounds` | Sons placés le long du rechargement, en fraction de `Reload Time` : chargeur retiré, chargeur inséré, culasse |
| `Reload Sound`, `Empty Sound`, `Equip Sound` | Son au début du rechargement (facultatif), tir à vide, prise en main |
| `Shell Casing Class`, `Shell Eject…` | Douille éjectée à chaque tir (voir la section 10) |
| `Feel Settings` | Ressenti en vue à la première personne (voir la section 10) |

---

## 4. Valeurs recommandées

Le C++ fournit par défaut des valeurs de **fusil d'assaut**. Les Blueprints existants ne surchargent que `Magazine Size`, `Refire Rate` et `Full Auto` : 40 balles et 600 coups/min pour le fusil, 10 balles et 0,25 s pour le pistolet. Pour donner une vraie identité à chaque arme, saisis les valeurs ci-dessous dans leurs Class Defaults.

| Propriété | Fusil d'assaut (type AK) | Pistolet (type Glock) | SMG (type Uzi) | Sniper (à verrou) |
|---|---|---|---|---|
| Weapon Name | `AK-74M` | `GLOCK 17` | `UZI` | `SNIPER` |
| Damage | 28 | 22 | 18 | 110 |
| Max Range | 15 000 | 8 000 | 7 000 | 30 000 |
| Full Auto | oui | non | oui | non |
| Refire Rate | 0,1 | 0,18 | 0,06 | 1,2 |
| Magazine Size | 30 | 17 | 32 | 5 |
| Reserve Magazines | 4 | 3 | 4 | 3 |
| Reload Time | 2,3 | 1,6 | 1,9 | 3,0 |
| Equip Time | 0,4 | 0,25 | 0,3 | 0,6 |
| Base Spread | 0,5 | 0,6 | 0,9 | 2,5 (à la hanche) |
| Max Spread | 4,0 | 3,5 | 5,0 | 6,0 |
| Spread Per Shot | 0,25 | 0,5 | 0,2 | 3,0 |
| Aiming Spread Multiplier | 0,3 | 0,4 | 0,45 | 0,02 |
| Recoil Vertical | 0,55 | 0,9 | 0,35 | 3,0 |
| Recoil Horizontal | 0,22 | 0,25 | 0,3 | 0,5 |
| Aim Field Of View | 0 | 0 | 0 | 30 |
| Hide Crosshair While Aiming | non | non | non | oui |

**Repères :** les bots ont 100 PV (`BP_ShooterNPC > Current HP`) et le joueur 500 (`BP_ShooterCharacter > Max HP`). Avec 28 de dégâts, il faut 4 balles pour éliminer un bot.

---

## 5. Recul et visée

Ces réglages se trouvent dans `BP_ShooterCharacter`, composant **Aim Component**.

| Propriété | Défaut | Effet |
|---|---|---|
| `Recoil Kick Duration` | 0,06 s | Durée d'application de chaque à-coup. Plus court = plus sec. |
| `Recoil Recovery Delay` | 0,15 s | Délai avant le retour de la vue. Au-dessus de 0,1 s, le fusil ne revient pas pendant une rafale, ce qui est voulu. |
| `Recoil Recovery Speed` | 8 °/s | Vitesse du retour de la vue |
| `Recoil Recovery Ratio` | 0,8 | Part du recul récupérée automatiquement. Le reste doit être compensé à la souris. |
| `Aim Field Of View` | 65° | FOV en visée, par défaut. Le FOV normal est celui de la caméra. |
| `Aim Transition Time` | 0,15 s | Durée d'entrée et de sortie de la visée |
| `Aim Look Sensitivity Multiplier` | ×0,7 | Sensibilité de la souris en visée |
| `Aim Walk Speed Multiplier` | ×0,65 | Vitesse de marche en visée |

**La compensation à la souris :** en tirant vers le bas pendant une rafale, le joueur réduit la part du recul qui sera récupérée ensuite. S'il a tout compensé, la vue reste exactement là où il l'a placée.

---

## 6. Commandes

| Action | Clavier / souris | Manette |
|---|---|---|
| Tirer | Clic gauche (`IMC_Weapons`) | Gâchette droite |
| Viser | Clic droit (maintenu) | Gâchette gauche |
| Recharger | R (modifiable dans les paramètres depuis le Lot 7) | X / Carré |
| Arme principale | 1, ou `&` en AZERTY | — |
| Arme secondaire | 2, ou `é` en AZERTY | — |
| Arme suivante / précédente | Molette haut / bas | — |
| Changer d'arme (template) | Plus de touche clavier : Maj gauche sert au sprint depuis le Lot 7 | Y / Triangle (`IA_SwapWeapon`) |

> **Lot 7** : les touches clavier viennent désormais des paramètres du joueur ; les contextes assets n'apportent plus que la souris et la manette. Voir `Docs/PlayerControls.md`.

Les nouvelles commandes sont créées **au lancement du jeu, en C++**, dans un contexte d'entrées de priorité 1 qui s'ajoute aux contextes existants sans les modifier. Pour les remplacer par des assets :
1. Crée les Input Actions et un Input Mapping Context.
2. Dans `BP_ShooterCharacter > Input|Weapons`, renseigne **à la fois** `Weapon Mapping Context` et les six actions.

Les touches 1 et 2 sont associées deux fois. En AZERTY, Unreal signale en effet la rangée du haut sous les noms `Ampersand` (`&`) et `E_AccentAigu` (`é`).

---

## 7. Bots

- Les bots utilisent la même classe d'arme, avec une **réserve infinie**.
- Ils respectent la cadence, la capacité du chargeur et le temps de rechargement. Ils rechargent automatiquement et ne tirent pas pendant le rechargement.
- Après un rechargement, leur tir reprend tout seul si la StateTree les maintient en état de tir.
- Leur précision combine la dispersion de l'arme et leur propre imprécision de visée (`BP_ShooterNPC > Aim > Aim Variance Half Angle`, 10° par défaut).
- La StateTree et la perception des bots n'ont pas été modifiées.

---

## 8. Ce qui manque côté assets

Le code prévoit des emplacements pour ces assets. Il suffit de les renseigner une fois les assets disponibles.

Le Lot 5 a comblé une partie de ces manques avec les assets existants, des sons synthétisés et des effets procéduraux (voir la section 10).

| Élément | État après le Lot 5 | Pour aller plus loin |
|---|---|---|
| Animation de rechargement | Fusil : `MM_Rifle_Reload`, à la troisième personne, recadrée dans la vue. Pistolet : **Lot 8.2**, animation keyframée pour la vue FPS, chargeur qui sort et rentre réellement | Fusil : même méthode que le pistolet. Les deux : capture de mouvement ou animation professionnelle |
| Animation de prise en main | **Procédurale** : l'arme remonte depuis le bas | `Equip Montage` |
| Animation de sprint | **Lot 8** : pose réglée en données, portée par les deux bras en IK, plus le cycle de jog capturé (voir `Docs/FPAnimation.md`) | Boucle de sprint à la première personne par arme, dans le Data Asset `First Person Anim Set` |
| Alignement des organes de visée | **Fait**, de façon procédurale (`Sight Rear` / `Sight Front`) | Une pose de visée animée remplacerait l'alignement procédural |
| Sons de rechargement, tir à vide, impacts | **Lot 9** : enregistrements Lyra et Sonniss dans `Content/Audio` (voir `Docs/Audio.md`). Les sons synthétisés du Lot 5 (`Content/Weapons/Shared/Audio`) ne restent que comme valeurs par défaut du C++ | Bibliothèque professionnelle de foley d'armes (chargeurs, douilles) |
| Son de confirmation de touche | Absent | `Hit Confirm Sound` de `BP_ShooterPlayerController` |
| Flash de bouche | **Fait** : quads additifs et lumière brève | Système Niagara (fumée, étincelles) |
| Fumée de canon, particules d'impact | Absentes : seule une bouffée animée par matériau est en place | Systèmes Niagara |
| Modèles AK, Glock, Uzi, sniper | Absents : le fusil et le pistolet du template sont utilisés | Meshes du Blueprint de chaque arme, puis remesurer `Sight Rear` / `Sight Front` |

---

## 9. Évolution multijoueur

À l'arrivée du réseau, il faudra :
- répliquer `CurrentBullets`, `ReserveAmmo` et `bIsReloading`, et faire passer `StartFiring`, `StartReload` et le changement d'arme par des appels serveur (*Server RPC*) ;
- calculer la dispersion et le tir sur le serveur, en gardant un retour visuel local immédiat (recul, son, HUD) ;
- remplacer `NotifyHitConfirmed` par un appel serveur vers le client (*Client RPC*), et `MaxWalkSpeed` en visée par une gestion compatible avec la prédiction de mouvement.
- les effets du Lot 5 sont déjà locaux : le ressenti n'existe que pour le joueur local, le flash et les douilles sont choisis selon la vue (première ou troisième personne). Il faudra déclencher le flash et les impacts chez les autres joueurs à partir du tir répliqué.

---

## 10. Ressenti de l'arme (Lot 5)

### Ce qui se passe à chaque tir

Dans la même image : montage de tir des bras, son de tir avec une hauteur aléatoire, **flash de bouche**, **douille éjectée**, recul de la vue (composant de visée), puis **recul visuel de l'arme** (composant de ressenti). À l'impact, le projectile laisse un **décal** et une **bouffée** selon la surface, joue un **son d'impact**, puis disparaît.

### Composant de ressenti (`UShooterWeaponFeelComponent`, sur le personnage du joueur)

Il déplace les bras à la première personne, par-dessus leur animation, dans l'espace de la caméra. La caméra est attachée à l'os `head` des bras : sa position est compensée, de sorte que seule l'arme bouge. Il ne tourne que pour le joueur local.

| Effet | Réglages (`Feel Settings` de l'arme) |
|---|---|
| **Visée** : la ligne de mire (`Sight Rear` puis `Sight Front`, dans l'espace du mesh de l'arme) est amenée au centre de l'écran, l'arme bien droite, à `Aim Eye Distance` de l'œil. La transition est adoucie, avec un léger creux à mi-course (`Aim Transition Dip`) qui donne du poids. | `Align Sights When Aiming`, `Sight Rear`, `Sight Front`, `Aim Eye Distance`, `Aim Transition Time`, `Aim Transition Dip` |
| **Recul visuel** : l'arme part en arrière et se relève, avec un roulis et un décalage aléatoires, puis un ressort amorti la ramène, avec un léger dépassement. Le cumul est limité pendant les rafales, et l'effet est réduit en visée. | `Kick Back`, `Kick Pitch`, `Kick Roll`, `Kick Side`, `Aim Kick Multiplier`, `Kick Stiffness`, `Kick Damping`, `Max Kick Accumulation` |
| **Balancement** : l'arme suit la vue avec un léger retard, oscille en huit à la marche et respire au repos. L'effet est réduit en visée. Depuis le Lot 8, l'oscillation de marche et la respiration ne servent plus qu'aux armes sans `First Person Anim Set` : les animations de locomotion les remplacent. | `Look Sway`, `Max Look Sway`, `Sway Smoothing`, `Bob Vertical`, `Bob Horizontal`, `Bob Frequency`, `Breath Amount`, `Aim Sway Multiplier` |
| **Prise en main** : l'arme remonte depuis le bas, canon baissé, pendant `Equip Time` | `Equip Drop`, `Equip Pitch` |
| **Sprint** (Lot 7) : l'arme est abaissée et tournée en travers du corps, et le balancement est amplifié. Depuis le Lot 8, réservé aux armes sans `First Person Anim Set` ; sinon, la pose de sprint est animée sur les bras (voir `Docs/FPAnimation.md`). | `Sprint Location`, `Sprint Rotation`, `Sprint Bob Multiplier` |

Réglages globaux, dans `BP_ShooterCharacter > Weapon Feel Component` :

| Réglage | Effet |
|---|---|
| `Effects Scale` | Multiplicateur de tous les effets, par exemple pour une option d'accessibilité |
| `Keep Weapon In View During Animations` | Les animations de rechargement et de tir à vide viennent du mannequin à la troisième personne, qui tient l'arme sous la vue. Pendant qu'elles jouent, l'arme est ramenée à sa place de repos dans la vue. La main gauche garde son mouvement par rapport à l'arme. |
| `Animation Rotation Compensation` | Part de l'inclinaison de ces animations qui est retirée |

**Mesurer la ligne de mire d'une nouvelle arme.** Les points sont dans l'espace du mesh à la première personne de l'arme. Pour les trouver :
- ouvrir le mesh, puis placer un socket temporaire sur le cran arrière, puis un autre sur le guidon ;
- ou reprendre la méthode du Lot 5 : profil des sommets du mesh statique.

Pour un viseur point rouge, les deux points sont le centre de la lentille arrière et celui de la lentille avant.

| Arme | `Sight Rear` | `Sight Front` | `Aim Eye Distance` | Remarque |
|---|---|---|---|---|
| Fusil (`SKM_Rifle`) | (0 ; 3 ; 17) | (0 ; 33,5 ; 17) | 20 | Le canon est sur +Y |
| Pistolet (`SKM_Pistol`) | (0 ; −0,5 ; 12,45) | (0 ; 17 ; 12,5) | 34 | Recul visuel plus relevé : `Kick Pitch` 3,5 |

### Effets

| Effet | Classe | Assets (`Content/Weapons/Shared`) | Coût |
|---|---|---|---|
| Flash de bouche | `UShooterMuzzleFlashComponent`, créé sur chaque arme | `M_SF_MuzzleFlash` (additif, unlit, procédural) | 3 quads et 1 lumière ponctuelle sans ombre (15 cd), visibles 45 ms |
| Douilles | `AShooterShellCasing` | `MI_SF_Brass`, cylindre de prototypage | Un petit acteur sans collision par tir. Lot 23, elle rebondit une fois sur le sol trouvé sous elle et y reste 1,6 s couchée. Joueur seulement, par défaut. |
| Impacts | `AShooterImpactFX` (bouffée) et décal de trou de balle | `M_SF_ImpactPuff`, `M_SF_BulletHole` et ses instances béton, métal et bois | Un quad animé par le matériau (aucun Tick), plus un décal estompé après 10 s puis masqué au loin |
| Sons | — | `SW_*`, atténuations `ATT_SF_*` | — |

### Effets en mouvement (Lot 23)

Les bouffées d'impact bougent. La poussière quitte la surface le long de sa normale, ralentit, puis monte un peu et dérive avec le vent de la carte. Le métal projette cinq étincelles, de courtes traînées lumineuses lancées hors de la surface qui retombent en volant. La fumée de bouche part vers l'avant et monte. Les fumées des explosions montent vite puis dérivent sous le vent en gardant leur face tournée vers la caméra. Tout cela passe par `AShooterImpactFX::SetMotion`, l'acteur ne vit que le temps de son effet et ne calcule que sa position. Le vent est celui de `AShooterWeather::GetWorldWind`, celui de l'acteur météo de la carte ou une brise de 1,9 m/s sans météo.

La sonde `motion` mesure ces mouvements sur les acteurs eux mêmes et les filme. Sur Dockside la poussière part à 50 à 92 cm/s le long de la normale, les étincelles sortent toutes de la surface et retombent, les douilles partent à droite à 2,3 à 2,9 m/s et vers le haut à 0,7 à 0,9 m/s et ne passent jamais sous le sol, les balles vont du canon au point visé à moins de 0,6 degré.

### Surfaces

Les types de surface sont déclarés dans `DefaultEngine.ini` :

| Type de surface | Nom |
|---|---|
| `SurfaceType1` | `Concrete` |
| `SurfaceType2` | `Metal` |
| `SurfaceType3` | `Wood` |

Les matériaux physiques `PM_SF_*` sont assignés aux matériaux de la map Industrial :

| Surface | Matériaux | Effet d'impact |
|---|---|---|
| Béton | béton, asphalte, bureaux | Trou sombre et bouffée de poussière grise |
| Métal | aciers, conteneurs, machines, peintures, bandes de sécurité | Petite marque et gerbe d'étincelles orange |
| Bois | palettes, cartons | Trou clair et poussière brune |
| Personnages | — | Bouffée rouge sombre, sans décal |

Les effets par surface se règlent dans le projectile (`Projectile | Impact`) :
- `Default Impact` : utilisé quand le matériau n'a pas de matériau physique, par exemple sur `Lvl_Shooter` ;
- `Surface Impacts` : un effet par type de surface ;
- `Character Impact` : utilisé sur les personnages.

### Décliner sur le SMG et le sniper

- **SMG** : Blueprint enfant de `BP_ShooterWeaponBase`, avec un mesh dédié. Reprendre les valeurs de la section 4. Côté `Feel Settings` : un `Kick Back` faible (0,8), un `Kick Pitch` faible (1,0), un `Kick Roll` plus élevé (1,8), et un `Aim Transition Time` court (0,14).
- **Sniper** : `Aim Field Of View` à 30 et `Hide Crosshair While Aiming` activé. Côté `Feel Settings` : un `Kick Back` important (4) et un `Kick Pitch` important (6), un `Aim Transition Time` de 0,3 et un `Aim Eye Distance` qui dépend de la lunette. Un affichage de lunette en plein écran reste à créer : un widget, affiché quand `Is Aiming` est vrai.

### Régénérer les assets

- `Tools/Audio/synth_weapon_foley.py <dossier>` : regénère les WAV (numpy).
- `Tools/AssetSetup/setup_weapon_feel_assets.py` : crée ou met à jour les matériaux, sons, atténuations et matériaux physiques. Il règle aussi les Blueprints du fusil et du pistolet. À lancer en commandlet, éditeur fermé : la commande est donnée en tête du script.

Un graphe de matériau n'est construit qu'à la création du matériau. Pour le reconstruire, il faut supprimer le matériau.

---

## 11. Lot 11 : SMG et SR96

Rapport complet : `Docs/LOT11_IMPLEMENTATION_REPORT.md`.

- `BP_ShooterWeapon_SMG` (touche 3) et `BP_ShooterWeapon_SR96` (touche 4) sont des enfants de `BP_ShooterWeaponBase`. Leurs valeurs sont dans le rapport (section 6) et dans `Tools/AssetSetup/setup_lot11_weapons.py`.
- Nouvelles propriétés de `AShooterWeapon` (toutes neutres par défaut, le fusil et le pistolet ne changent pas) :

| Propriété | Effet |
|---|---|
| `Holster Time` | Temps pour ranger l'arme avant que la suivante monte. 0 : changement immédiat |
| `Manual Cycle`, `Cycle Delay`, `Cycle Time`, `Cycle Sounds`, `Cycle Shell Eject Ratio` | Culasse manuelle : pas de tir, de rechargement ni de sprint avant la fin du cycle. Un cycle interrompu est rejoué |
| `Aim Zoom Fields Of View` | Niveaux de zoom d'une lunette (molette ou croix de la manette en visée) |
| `Aim Field Of View While Busy` | Zoom pendant un rechargement ou une culasse (l'œil quitte la lunette) |
| `Scope Overlay` | Vue lunette du HUD une fois la visée complète ; les bras et l'arme sont masqués |
| `Fire Weapon Animation`, `Cycle Weapon Animation` | Animations du mesh de l'arme au tir et pendant la culasse |
| `First Person Field Of View` | Champ de vision des bras avec cette arme (0 : celui de la caméra) |
| `First/Third Person Attach Socket/Offset` | Os ou socket du porteur et décalage de l'arme |
| `Attached Parts` | Pièces statiques sur des sockets de l'arme (chargeur, organes de visée) |
| `Holster Sound`, `Aim Start Sound`, `Aim Stop Sound` | Sons de rangement et de visée |
| `Reload Sounds` / `Stop When Interrupted` | Un son long s'arrête si le rechargement est interrompu |


## 12. Lot 17 : AKS et AK47, choix de l'arme dans la classe

- **Blueprints** : `BP_ShooterWeapon_AK47` et `BP_ShooterWeapon_AKS`, enfants de `BP_ShooterWeapon_Rifle`. Ils héritent de ses animations FPS (`DA_FP_Rifle`), de son rechargement, de son projectile et de ses sons de manipulation. Ils ont leurs propres mesh, dégâts, cadence, recul, chargeur, temps de rechargement et d'équipement, ainsi que leurs propres sons de tir.
- **Meshes** : `SKM_SF_AK47` et `SKM_SF_AKS` (`Content/Weapons/AK47|AKS`).
  - Préparés dans Blender par `Tools/AssetSetup/blender_prepare_lot17.py` : bayonette de l'AKS retirée, AKS ramené à 0,94 m.
  - Même repère que `SKM_Rifle` : pivot au point de prise de la main droite, canon vers +Y, bouche 9,9 cm au-dessus.
  - Sockets `Muzzle` et `ShellEject`.
- **Équilibrage** (`DA_SF_Balance`) :

  | Arme | Dégâts corps / tête / membres | Atténuation | Projectile |
  |---|---|---|---|
  | AK47 | 34 / 58 / 28 (3 balles au corps, 2 à la tête) | 30 à 65 m | 280 m/s |
  | AKS | 22 / 34 / 18 (5 balles au corps, 3 à la tête) | 20 à 45 m | 260 m/s |

  - AK47 : 545 coups/min, chargeur de 30, recul 0,78 / 0,34.
  - AKS : 652 coups/min, chargeur de 30, recul 0,52 / 0,30.
- **Classes** : `FShooterClassInfo::PrimaryOptions` donne les armes autorisées.

  | Classe | Armes principales possibles |
  |---|---|
  | Assaut | Fusil ou AK47 |
  | Éclaireur | SMG ou AKS |
  | Sniper | SR96 |

  Le joueur choisit une seule arme principale dans l'écran de classe, avec toujours le pistolet en secondaire. Le choix est gardé dans le profil (`SF_Profile`). Les bots tirent au hasard parmi les armes de leur classe.
- **Silhouettes** : `T_UI_Weapon_AK47` et `T_UI_Weapon_AKS`, rendues par `Tools/AssetSetup/blender_lot17_weapon_icons.py`.


## 13. Lot 18 : matériaux, visée et impacts

### Matériaux (plus aucune arme grise ou blanche)

| Arme | Problème trouvé | Correction |
|---|---|---|
| AK47, AKS | Leurs meshes avaient perdu leurs matériaux au réimport du Lot 17 (correction d'échelle) : le moteur les dessinait avec son matériau gris par défaut. | Les instances du Lot 17 (`MI_SF_AK47_Ak`, `MI_SF_AKS_Aks`, `MI_SF_AKS_Magazine`, textures des packs sources) sont réassignées aux slots du même nom. |
| Fusil (`SKM_Rifle`, template) | Sa seule texture de couleur est claire et grise, et `M_Rifle` ne branche ni rugosité ni métal : un aspect de plastique blanc. | Nouveau matériau `M_SF_WeaponFinish` (`Weapons/Shared/Materials`) et son instance `MI_SF_Rifle_Finish`. <ul><li>Il reprend **les textures d'origine** (`T_Rifle_BC`, `T_Rifle_N`) : la couleur sert de détail et de masque.</li><li>Les parties sombres (rails, culasse, poignée) deviennent du métal (métal 0,7, rugosité 0,36).</li><li>Les plaques claires deviennent un polymère noir mat (rugosité 0,62).</li><li>Une teinte `Tint` (0,12) assombrit l'ensemble.</li></ul> `M_Rifle` est conservé. |
| Pistolet (template) | Sa texture est grise et blanche. | `MI_Weapon_Pistol` : `Team.WeaponTint` réglé sur 0,3 (acier sombre), multiplié par sa propre texture. |
| SMG, SR96 | Aucun : leurs textures de pack sont bien assignées (contrôle en jeu). | — |

Le contrôle est fait en jeu par la sonde (partie `weapons18`). Elle relève les matériaux réellement rendus par chaque arme et échoue sur un matériau par défaut.

### Alignement de la visée

- **Méthode.** Les points de mire sont mesurés sur la **géométrie réelle** du mesh (export des vertex, profils et coupes : `Tools/Tests/lot18_weapon_sight_audit.py`). Le résultat est ensuite vérifié sur des captures en visée, avec le centre de l'écran marqué.
- **Script** : `Tools/AssetSetup/setup_lot18_weapons.py`.

| Arme | Trouvé | Réglage |
|---|---|---|
| AK47 | Ses organes de visée sont à X = +1,30 cm de l'axe du mesh : le cran apparaissait 87 px à gauche du centre. La ligne de mire ne passe que 1 cm au-dessus du couvercle de culasse : avec le plan de coupe proche (5 cm) et l'échelle première personne (0,6), toute pièce à moins de 8,4 cm devant l'œil était tranchée (grandes faces planes en visée). | `Sight Rear` (1,3 ; 22,3 ; 13,1), `Sight Front` (1,3 ; 60,8 ; 13,45), `Aim Eye Distance` 36 cm (le dégagement d'œil d'un AK). |
| AKS | Le guidon est à Y 61 et Z 13,3, pas à Y 60 et Z 13,1. | `Sight Rear` (0 ; 20,8 ; 13,2), `Sight Front` (0 ; 61 ; 13,3), `Aim Eye Distance` 28 cm. |
| SMG | Visée animée par le pack (`Align Sights When Aiming` désactivé). L'image de visée était 21 px trop basse (0,95°), le guidon pourtant centré dans l'œilleton. | Nouveau réglage `Aim View Correction` (`Feel Settings`) : une rotation de l'arme autour de l'œil pendant la visée, pour les armes visées par leurs animations. SMG : tangage +0,95°. |
| SR96 | Il occupait une grande part de l'écran à la hanche. | `First Person Field Of View` 90 → 100 : l'arme et sa lunette rapetissent d'environ 16 %. En visée, c'est la vue lunette qui s'affiche. |
| Fusil, pistolet | Alignés (Lot 5), vérifiés en capture. | Aucun changement. |

### Impacts

- **Matériaux physiques sur Quarry.** Les matériaux de Quarry reçoivent les matériaux physiques du projet : 31 métal (tôles, toits, grue, silos, camions), 9 bois (planches), 11 béton. Les sons et effets d'impact suivent donc la surface touchée.
- **Headshot** (`AShooterProjectile::HeadImpact`) :
  - le choc sur le corps, plus aigu (hauteur ×1,18) ;
  - un claquement métallique superposé (`LayerSound`, volume 0,32) ;
  - une brume rouge sombre à peine plus grande que sur le corps (19 cm, 0,32 s).

  Le marqueur et le son HEADSHOT du tireur (Lot 16) ne changent pas.
- **Effet de sang.** Il reste celui du Lot 9, volontairement discret : une brume rouge sombre de 16 cm, sans décal.
- **Nouvelles propriétés de `FShooterImpactEffect`** : `SoundPitch`, `LayerSound` et `LayerVolume`.
- **Plafond de trous de balle** (`AShooterImpactFX`) : 64 décals au plus en même temps, le plus ancien disparaît en premier. Mesure : avec des bots qui s'arrêtent pour combattre, les trous des 10 dernières secondes ajoutaient chacun un draw call, et un match à 9 bots perdait plusieurs images par seconde.

### Réactions aux impacts (`UShooterHitReactionComponent`)

- **Composant** : présent sur le joueur et sur les bots. Il retient les deux derniers coups reçus : la zone, l'os, la direction et la force (selon les dégâts).
- **Rendu** : la couche d'animation troisième personne (`UShooterTPTraversalAnimInstance`) fait plier les os touchés dans le sens du tir.

  | Zone | Réaction | Amplitude |
  |---|---|---|
  | Corps | La colonne plie | 3 à 3,5° par vertèbre |
  | Tête | Le cou et la tête partent en arrière | 6° et 11° |
  | Bras | L'épaule est repoussée | — |
  | Jambe | Le genou cède un peu | — |

- **Durée** : montée en 60 ms, retour en 0,26 s.
- **Effet sur le jeu** : purement visuel. Ni le déplacement ni la visée ne sont ralentis. Les skins suivent, car ils sont retargetés sur cette pose.

## 14. Lot 20, sensations de tir

Cette passe ne touche ni aux dégâts, ni à la cadence, ni au recul de visée. Les mesures en jeu avant et après donnent les mêmes cadences et la même montée de la vue par coup. Elle ajoute ce qui manquait autour du tir, c'est-à-dire un coup dans la vue, un flash dessiné, des traçantes visibles, des impacts propres à chaque surface, des sons de touche et la résonance du lieu.

### Coup de vue à chaque tir

Chaque tir élargit le champ de vision et fait rouler la vue de quelques dixièmes de degré, puis tout revient en un dixième de seconde. Le centre de l'écran ne bouge pas, donc le réticule reste exactement sur la visée. Le recul qui déplace la visée reste celui de `UShooterAimComponent`. Les valeurs sont dans `FShooterWeaponFeelSettings` (`View Punch Field Of View`, `View Punch Roll`, `Aim View Punch Multiplier`) et le ressort est dans la fonction `UpdateSprintCamera` de `AShooterCharacter`, avec le rebond d'atterrissage et le balancement de sprint. L'élargissement est donné pour une vue de 90 degrés et suit le champ de vision courant, il est donc plus petit en visée et dans la lunette.

| Arme | Élargissement | Roulis | En visée | Mesuré à la hanche | Mesuré en visée |
|---|---|---|---|---|---|
| Rifle | 0,8° | 0,30° | × 0,6 | 0,60° | 0,23° |
| AK47 | 1,1° | 0,42° | × 0,6 | 0,80° | 0,31° |
| AKS | 0,9° | 0,34° | × 0,6 | 0,67° | 0,27° |
| SMG | 0,5° | 0,22° | × 0,6 | 0,44° | 0,17° |
| Pistol | 0,9° | 0,45° | × 0,6 | 0,65° | 0,25° |
| SR96 | 2,6° | 0,90° | × 0,5 | 1,87° | non mesuré |

Les mesures viennent de la sonde `gunfeel`, avec un champ de vision de 99 degrés à la hanche et de 65 en visée. Elles sont lues une fois par image, le sommet réel est un peu plus haut. Le SR96 quitte sa lunette pendant la manœuvre de culasse, la mesure en visée n'a pas de sens pour lui.

### Poids de l'arme quand la vue tourne

Le retard de l'arme sur la vue (`Look Sway`) et la vitesse à laquelle elle la rattrape (`Sway Smoothing`) distinguent maintenant les armes. Une arme lourde traîne davantage et revient plus lentement.

| Arme | Look Sway | Sway Smoothing |
|---|---|---|
| Rifle | 0,012 | 9 |
| AK47 | 0,013 | 8 |
| AKS | 0,012 | 9,5 |
| SMG | 0,010 | 11 |
| Pistol | 0,009 | 12 |
| SR96 | 0,015 | 7 |

### Flash de bouche

Le flash n'est plus un disque flou. Le plan de face dessine une étoile irrégulière (`M_SF_MuzzleFlash`, deux jeux de 5 et 7 pointes) et les deux plans le long du canon une langue de flamme (`M_SF_MuzzleFlashSide`). Chaque tir tire un nombre au hasard que les deux matériaux lisent dans les données de la primitive, si bien que deux flashs ne se ressemblent pas. La lumière du flash passe de 15 à 4,5 candelas par défaut. Sous l'exposition fixe de la carte, 15 candelas blanchissaient tout le sol devant le joueur.

| Arme | Taille | Longueur | Lumière |
|---|---|---|---|
| Rifle | 16 cm | 34 cm | 4,5 cd |
| AK47 | 19 cm | 40 cm | 5,5 cd |
| AKS | 17 cm | 32 cm | 4,5 cd |
| SMG | 12 cm | 22 cm | 3 cd |
| Pistol | 11 cm | 16 cm | 3 cd |
| SR96 | 24 cm | 55 cm | 7 cd |

Un filet de fumée reste à la bouche après chaque tir, pour le joueur seulement (`Muzzle Smoke Color` et `Muzzle Smoke Size` de l'arme). Il part de 7 cm, grossit quatre fois et disparaît en une demi-seconde, avec une opacité de 0,14. Mettre l'opacité à 0 le supprime.

### Traçantes

La traînée lumineuse d'une balle couvre la distance parcourue en 11 millièmes de seconde (`Tracer Time`), soit à peu près une image. Une balle rapide trace une longue ligne et une balle lente un trait court. La traînée n'apparaît qu'à 1,5 m de la bouche (`Tracer Start Distance`) et grandit à partir de là, elle ne traverse donc jamais l'arme ni la vue du tireur. Le matériau `M_SF_Tracer` est vif à la tête et s'éteint vers la queue.

| Arme | Vitesse de la balle | Longueur de la traînée | Épaisseur |
|---|---|---|---|
| Pistol | 180 m/s | 2,0 m | 1,5 cm |
| SMG | 220 m/s | 2,4 m | 1,5 cm |
| AKS | 260 m/s | 2,9 m | 1,5 cm |
| AK47 | 280 m/s | 3,1 m | 1,5 cm |
| Rifle | 300 m/s | 3,3 m | 1,5 cm |
| SR96 | 600 m/s | 6,6 m | 2 cm |

Le modèle de la balle est réduit de moitié (échelle 1,5 au lieu de 3, et 2 au lieu de 4 pour le SR96). La traînée suffit à montrer où elle vole.

### Impacts par surface

Deux types de surface s'ajoutent à Concrete, Metal et Wood dans `Config/DefaultEngine.ini`. Dirt porte le numéro 4 et Soft le numéro 5. Leurs matériaux physiques sont `PM_SF_Dirt` et `PM_SF_Soft`. Dirt est donné au sol de la carrière, aux sacs de sable, à la toile des bastions et aux remblais (7 matériaux). Soft est donné au caoutchouc, au plastique, aux bâches, au filet de camouflage et au carton (21 matériaux). La roche de la carrière, qui n'avait rien, reçoit Concrete.

Un impact se compose maintenant de trois choses. Un nuage face à la caméra, éclairé par la scène (`M_SF_ImpactDust`), donc sombre à l'ombre et clair au soleil. Un jet le long de la normale de la surface (`M_SF_ImpactSpray`), poussière, éclats ou étincelles selon `Spray Streaks`. Un trou, qui reste 18 secondes au lieu de 10, toujours dans la limite de 64 trous. Le jet n'est pas dessiné quand on regarde la surface de face ni au-delà de 60 m. Le trou lui-même est redessiné par un nouveau matériau, `M_SF_BulletCrater`, parent des quatre instances `MI_SF_BulletHole`. Il montre un point sombre au bord déchiqueté au milieu d'un éclat de matière nue, là où l'ancien dessinait un anneau clair qui se lisait comme une bulle.

| Surface | Nuage | Jet | Trou | Son |
|---|---|---|---|---|
| Concrete et défaut | poussière pâle, 16 cm, 0,9 s | poussière, 70 cm, 0,4 s | 7 cm | béton |
| Metal | éclair orange, 10 cm, 0,09 s | étincelles, 60 cm, 0,2 s | 4 cm | métal |
| Wood | poussière brune, 12 cm, 0,6 s | éclats, 48 cm, 0,3 s | 5 cm | bois |
| Dirt | sable, 20 cm, 1,1 s | panache, 95 cm, 0,5 s | 9 cm, `MI_SF_BulletHole_Dirt` | béton plus grave (0,72) et moins fort (0,5) |
| Soft | fumée grise, 10 cm, 0,35 s | aucun | 3,5 cm | bois plus grave (0,7) et moins fort (0,45) |

Les nouvelles propriétés de `FShooterImpactEffect` sont `Spray Color`, `Spray Length`, `Spray Duration` et `Spray Streaks`. Les valeurs par défaut sont dans le constructeur de `AShooterProjectile`, et les Blueprints de balle reprennent ces valeurs.

### Douilles

Une douille vit maintenant jusqu'à ce qu'elle touche le sol, dans la limite d'une seconde et demie. Avant, elle disparaissait en l'air après 0,6 seconde, et depuis la hanche c'était juste avant son tintement. La plupart des douilles ne faisaient donc aucun bruit. Sur le sol de la carrière le tintement est plus sourd et plus faible.

### Sons

Chaque tir est suivi de la réponse du lieu. `SCUE_Tail_Outdoor` est un roulement grave suivi de retours des parois de la carrière, sur 1,9 seconde. `SCUE_Tail_Indoor` est une réponse courte et dense de pièce, sur 0,75 seconde. Le choix se fait par une ligne tirée des yeux du tireur vers le haut sur 6,5 m (`Indoor Ceiling Height`). Un toit, un étage ou une passerelle au-dessus donnent la queue intérieure. Chaque nouveau tir éteint la queue du précédent en 0,08 seconde, une rafale ne résonne donc qu'une fois, après sa dernière balle. Le joueur entend sa queue à 0,55 (`Tail Volume`), celle des autres part à 0,3 (`Tail Volume Others`) et s'atténue avec la distance comme leurs tirs. Au plus six queues sonnent en même temps (`CON_SF_Tails`).

Un tir qui touche un ennemi fait un tic sec (`SW_SF_UI_Hit`, 60 millisecondes). Le tir qui l'élimine ajoute un coup plus grave (`SW_SF_UI_Kill`, 220 millisecondes). Le son de headshot du Lot 16 ne change pas. Le marqueur de touche apparaît 45 % plus grand et reprend sa taille en 0,07 seconde, il est plus large pour une élimination (× 1,3) et pour un headshot (× 1,45).

Tous ces sons sont synthétisés par `Tools/Audio/synth_lot20_gunfeel.py`. Rien n'est enregistré ni téléchargé.

Les matériaux du flash, les queues, les sons de touche et les matériaux des impacts sont chargés quand l'arme et le joueur apparaissent, et gardés pendant la partie. Le premier tir et le premier impact n'attendent donc plus le disque. Avant ce chargement, la première rafale d'une partie faisait tomber l'affichage à 14 images par seconde pendant un instant, il reste maintenant vers 87.

### Vérification en jeu

Deux parties de la sonde `Tools/Tests/lot19_probe.py` servent à cette passe. La partie `gunfeel` tire chaque arme du même endroit et capture huit images par arme (hanche, trois images pendant le tir au ralenti, visée, tir en visée, mur après la rafale, arme pendant un demi-tour rapide). Elle mesure la cadence, la montée de la vue et l'élargissement du champ. La partie `gunfx` tire au fusil d'assaut sur neuf surfaces de la carte et vérifie par le son d'impact que chacune répond avec son effet. Elle capture une traçante de côté et depuis l'œil, le marqueur de touche et d'élimination, et compte dans le journal des sons les tics, le son d'élimination et les queues, dehors puis dans une pièce.

Les sondes tournent le son coupé pour ne pas déranger. Les sons sont donc vérifiés par leur déclenchement, leur volume et leur nombre, pas à l'oreille. Le dosage du mixage reste à juger en jouant.

### Régénérer

Les sons se refont avec `python Tools/Audio/synth_lot20_gunfeel.py <dossier>`. Les assets se refont dans l'éditeur complet avec `Tools/Automation/run_editor.ps1 -Script .../Tools/AssetSetup/setup_lot20_gunfeel.py`. La variable `SF_STAGES` limite le travail à `sounds`, `materials`, `physics` ou `weapons`. Les graphes des matériaux sont reconstruits à chaque passage.

## 15. Lot 21, présentation de l'arme

Le lot a repris ce que le joueur voit de son arme pendant toute la partie. Le système de champ de vision séparé pour les bras et l'arme existait déjà (champ de la scène 99, champ de l'arme 70). Les défauts venaient de la place de l'arme, de ses matériaux, de sa lumière et des bras. Tout ce qui suit a été réglé sur des captures en jeu, arme par arme.

### Place de l'arme à la hanche

Trois réglages s'ajoutent aux `Feel Settings` de chaque arme. `Hip Location` déplace l'arme dans l'espace de la caméra (avant, droite, haut, en cm), `Hip Rotation` la tourne autour de sa hausse, `Hip Sprint Share` dit quelle part de ce déplacement reste en sprint. Le déplacement s'efface à mesure que l'arme vient à l'œil, la visée n'est donc pas modifiée. Il est appliqué par `UShooterWeaponFeelComponent`, avec le recul visuel et le balancement.

La mesure en jeu a montré deux choses. Les armes du gabarit (fusil, AK47, AKS, pistolet) tenaient le bras gauche à l'horizontale 14 cm sous l'œil, ce qui donnait une masse verte en bas de l'écran. Le SR-S96 était tenu à 12 cm de l'œil et dessiné avec un champ de 100 pour paraître moins gros. Les armes du gabarit descendent donc de 10 à 11 cm en plus de s'éloigner, et le SR-S96 revient à un champ de 70 en s'éloignant de 22 cm.

| Arme | Avant, droite, haut (cm) | Tangage, lacet, roulis | Champ de l'arme | Part gardée en sprint |
|---|---|---|---|---|
| Fusil | 16, 4, -11 | 2, -2, -3 | 70 | 0,25 |
| AK47 | 10, 3, -10 | 0, -1, -3 | 70 | 0,25 |
| AKS | 10, 3, -10 | 0, -1, -3 | 70 | 0,25 |
| Pistolet | 12, 4, -8 | 2, -2, -3 | 70 | 0,5 |
| SMG | 10, 4, -5 | 1,5, -2, -3 | 75 | 1 |
| SR-S96 | 22, 5, -8,5 | 2, -2, -3 | 70 | 1 |

La part gardée en sprint existe parce que la pose de sprint des armes du gabarit abaisse déjà l'arme. Avec tout le déplacement de hanche en plus, le fusil sortait de l'écran.

### Cou et tête du mannequin masqués

Les bras à la première personne sont un corps entier. Avec l'arme tenue plus bas et plus loin, le cou et la tête passaient devant la caméra, au-delà de la découpe du matériau, et laissaient un ruban sombre en travers de l'écran pendant les rechargements. Le personnage masque maintenant l'os `neck_01` et ses enfants sur ce maillage (réglage `First Person Hidden Bone`). La caméra reste attachée à l'os de la tête, qui garde sa place.

### Lumières de l'arme

Trois lumières portées par la caméra n'éclairent que le canal 1, celui des bras et de l'arme. Aucune ne projette d'ombre et elles n'existent que dans la vue du joueur.

| Lumière | Rôle | Réglage |
|---|---|---|
| `Arms Fill Light` (Lot 20) | débouche les ombres | point, 1,4 candela, derrière l'épaule gauche |
| `Arms Key Light` | fait lire le métal et le polymère par leurs reflets | panneau de 100 sur 70 cm, 1,2 candela, à gauche de l'arme et un peu au-dessus |
| `Arms Rim Light` | détache les arêtes sur un fond sombre | point, 0,5 candela, devant l'arme à droite |

La lumière clé est placée sur le côté plutôt qu'au-dessus. Au-dessus, les surfaces plates tournées vers le haut (tourelles de la lunette) la renvoyaient en blanc dans l'œil. Sous un toit (ligne de 9 m au-dessus de l'œil, relevée cinq fois par seconde), les trois lumières sont ramenées à 45 % de leur valeur, en fondu. Sans cela l'arme brillait dans les pièces sombres.

### Matériaux

| Arme | Changement |
|---|---|
| SMG | instances du pack, couleur relevée de 60 % et rugosité baissée de 15 %. Le polymère noir devient anthracite et prend la lumière |
| SR-S96 | rugosité multipliée par 1,3, un anodisé mat au lieu d'un métal brillant |
| Lunette du SR-S96 | nouveau matériau `M_SF_ScopeBody`. La carte de couleur du pack marque les deux lentilles par des disques rouges, le matériau les reconnaît et y met un verre sombre traité (presque noir de face, reflet violet en incidence rasante). Les marquages clairs des tourelles sont assombris |
| Fusil | `MI_SF_Rifle_Finish`, teinte 0,032, métal 0,85 sur les parties sombres, un bronzé sombre au lieu du gris clair |
| Pistolet | `MI_Weapon_Pistol`, teinte 0,02, rugosité de 0,3 à 0,7, un acier sombre au lieu du blanc |

L'AK47 et l'AKS gardent leurs textures.

### Bras et gants

Le matériau `M_SF_FPArms` remplace celui du mannequin sur les bras à la première personne. Les six tenues en ont une instance pour chacun des deux emplacements du maillage. Les manches sont en tissu, de la couleur de la tenue, avec une trame en relief et les plaques du mannequin aplaties. Les gants sont unis et sombres, leurs plaques à peine plus claires. Une bande plus sombre marque le poignet.

Le maillage n'a pas d'emplacement séparé pour les mains. Le matériau les trouve dans la pose de référence, tout ce qui est au-delà du poignet le long de l'avant-bras, à moins de 32 cm. La position du poignet et la direction de l'avant-bras sont lues sur le maillage par le script de réglage. Le calcul est fait par sommet.

Limite à connaître, la forme reste celle du mannequin, avec ses doigts en segments. De vrais bras modélisés sont dans la liste `Docs/ASSETS_A_RECUPERER.md`.

### Vue dans la lunette

La vue de la lunette était un cercle sur fond noir avec un réticule épais. Elle montre maintenant le corps de la lunette autour de la lentille (un anneau sombre avec un biseau), l'ombre du tube au bord de la lentille, un reflet léger sur le verre et un réticule fin avec un point tous les sept centièmes du rayon. Autour de l'anneau, le décor reste visible, flou et assombri. C'est le matériau de post-traitement `M_SF_ScopeView`, que le personnage active avec la vue lunette et qui ne coûte rien le reste du temps. Le niveau de zoom se lit dans le panneau de l'arme, en bas à droite.

### Décals et anticrénelage

Deux défauts d'image touchaient l'arme sans venir d'elle. Les décals de saleté du sol se projetaient sur le dessus de l'arme et des bras quand le joueur marchait dessus, ce qui donnait des taches claires à contre-jour. Les maillages des combattants et des armes ne reçoivent plus les décals. Le projet demandait aussi au moteur de ne faire aucun anticrénelage. Il utilise maintenant la super résolution temporelle, avec une part de l'écran dessinée par préréglage (70 % en ÉLEVÉ, 80 % en ULTRA, 75 % sans préréglage) fixée dans `Config/DefaultScalability.ini`.

| Mesure, 9 bots, 1080p | Départ du lot | Fin de la phase |
|---|---|---|
| ÉLEVÉ, moyenne et vue la plus lourde | 89,9 et 87,9 | 86,8 et 84,3 |
| ULTRA, moyenne et vue la plus lourde | 67,9 et 66,9 | 69,2 et 68,0 |
| Mémoire vidéo du jeu | 4,6 Go | 4,2 Go |

### Vérification en jeu

La sonde `Tools/Tests/lot19_probe.py` a quatre nouvelles parties. `weaponview` capture chaque arme dans huit situations (hanche au soleil, regard baissé, visée, sprint, deux moments du rechargement, hanche dans une pièce, hanche à contre-jour). `wvtune` mesure la place de l'arme dans la vue et compare plusieurs poses en une session. `wvexp` compare des variantes sur les mêmes actions. `wvlook` compare des réglages de lumière et de matériau. Les valeurs retenues sont écrites dans les assets par `Tools/AssetSetup/setup_lot21_weapons.py`, étapes `pose`, `materials` et `arms`.

### Sprint de l'AK-47 et de l'AKS-74 (phase 7)

L'animation de sprint des bras emportait ces deux armes sous l'écran. Un réglage de plus, `AnimatedSprintLocation`, s'ajoute à la pose pendant le sprint quand les bras animent eux-mêmes le sprint. Il vaut 8 cm vers le haut pour ces deux armes, qui restent alors couchées en bas de la vue comme le fusil. Deux séries d'essais ont précédé ce choix, 5 cm ne montrait qu'un filet de l'arme et 14 cm remplissait la moitié droite de l'écran. La partie `wvfix` de la sonde compare plusieurs valeurs en une session.

La visée de l'AK-47 a été essayée avec l'œil plus loin de la hausse (28, 36 et 44 cm). Aucune valeur n'est meilleure, le couvre-culasse se trouve entre l'œil et la hausse sur cette arme. Elle reste telle quelle.

### Ce qui reste faible

L'AK47 en visée montre beaucoup de son couvre-culasse, sa ligne de mire ne passe qu'un centimètre au-dessus. Le fusil et le pistolet du gabarit gardent leurs formes simples, seul leur fini a changé. Ces quatre armes sont à remplacer par des modèles au niveau de la SMG et du SR-S96.

## 16. Lot 22, accessoires visibles, armurerie, inspection et rechargements

### Accessoires montés sur l'arme

Les trois accessoires débloqués par la progression ont maintenant un modèle. La poignée, le silencieux et le viseur à point rouge sont modélisés par script (`Tools/AssetSetup/blender_lot22_weapons.py`) et importés dans `/Game/Weapons/Shared/Attachments`. Chaque arme porte trois points de montage, `SightMount`, `GripMount` et `SuppressorMount`, écrits sur son Blueprint par `Tools/AssetSetup/setup_lot22_weapons.py`. Les valeurs sont lues sur des profils gradués de chaque arme (`measure_lot22_weapons.py` puis `weapon_mounts.py`) et gardées dans le tableau `OVERRIDES` de ce dernier script.

Quand un viseur est monté, la ligne de visée passe par son point et les organes de visée rabattables de l'arme sont cachés (`bHideWithSight`). Le silencieux déplace le socket de bouche, la flamme et la fumée partent donc de son extrémité.

| Arme | Viseur | Poignée | Silencieux |
|---|---|---|---|
| Rifle | viseur holographique d'origine gardé | sous le garde main | 4,5 cm derrière la bouche, il couvre le cache flamme |
| AK-47 et AKS-74 | sur le garde main, 13 cm devant la hausse | sous le garde main | à la bouche |
| MP7 | sur le rail, organes rabattables cachés | sous le rail | à la bouche |
| SR-S96 | lunette d'origine gardée | sous le fût | à la bouche |

### Fusil d'assaut

Le fusil de la classe Assaut était celui du gabarit, un seul os et des formes simples. Il est remplacé par le fusil du pack d'opérateurs déjà présent dans le projet, une carabine de type M4 avec ses textures. Le script `Tools/AssetSetup/setup_lot22_rifle.py` fait le travail dans l'éditeur, en quatre étapes.

| Étape | Ce qu'elle fait |
|---|---|
| `dump` | écrit les sommets et les triangles du fusil du pack, pour mesurer ses pièces séparées avec `rifle_islands.py` |
| `build` | copie la géométrie, donne un matériau de verre à la lentille du viseur, dessine le réticule derrière elle, déplace le tout et écrit `SM_SF_Rifle_M4` |
| `setup` | pose la pièce sur l'os du fusil d'origine, cache son maillage, règle la ligne de visée, les points de montage et le socket de bouche |
| `icon` | importe la silhouette du HUD, dessinée par `ui_art/rifle_silhouette.py` |

Le squelette, les sockets, les animations et la place dans les mains restent ceux du fusil d'origine. La pièce est déplacée de 2 cm vers l'arrière et de 6,1 cm vers le bas pour que sa détente et sa poignée viennent où étaient celles de l'ancien fusil. Son garde main est plus fin, il passait 1,2 cm au dessus de la paume gauche. Une propriété de l'arme, `SupportHandOffset`, déplace la main gauche par rapport à la place que lui donnent les bras, dans l'espace du maillage de l'arme, tant qu'elle tient l'arme et pas pendant un rechargement. Le fusil la monte de 1,2 cm. L'étape `hand` du script la règle, et remet zéro sur les deux Kalachnikov qui en héritent.

Le fusil garde le viseur holographique de son modèle. La ligne de visée passe par le milieu de la lentille, l'œil se tient 14 cm derrière elle. Le réticule est un anneau de 3 mm de rayon avec quatre repères et un point, dans le matériau du point rouge. Le viseur reflex de la progression ne se monte pas sur cette arme (`bBuiltInSight`, lu par `HasOwnSight`), l'armurerie l'indique par la mention VISEUR D'ORIGINE. C'est la règle déjà appliquée à la lunette du SR-S96.

Deux pièges sont à connaître. Les Blueprints de l'AK-47 et de l'AKS-74 sont des enfants de celui du fusil, toute valeur qu'ils ne redéfinissent pas est lue sur lui. L'étape `setup` leur redonne donc leurs propres pièces, leur maillage visible et la place de leur silencieux. Et le socket de bouche appartient au squelette `SK_Rifle`, c'est cet asset qu'il faut sauvegarder.

### Visée des deux Kalachnikov

L'œil se tenait 36 et 28 cm derrière la hausse, réglage du Lot 18 qui évitait la coupe par le plan proche de la caméra. L'arrière du boîtier bouchait alors le centre de l'écran. Le plan proche passe de 5 à 2 cm dans `Config/DefaultEngine.ini`, l'œil vient à 14 cm de la hausse et le viseur reflex se monte sur le garde main.

### Pistolet

Le pistolet est remplacé par un modèle fait par script en trois pièces, carcasse, culasse et chargeur (`blender_lot22_pistol.py`). Les pièces sont attachées aux os du pistolet d'origine, dont le maillage ne dessine plus rien (`bHideWeaponMesh` et le matériau `M_SF_Hidden`). Les animations, les mains et les sockets existants sont gardés tels quels.

Son icône du HUD est dessinée d'après ces trois pièces. `Tools/AssetSetup/setup_lot22_pistol_icon.py` écrit leur géométrie (étape `dump`), `ui_art/pistol_silhouette.py` dessine la silhouette, canon à droite et poignée en bas comme les autres icônes, et l'étape `icon` l'importe à la place de l'ancienne.

### Armurerie

Le menu principal a une entrée ARMURERIE. L'écran `UShooterArmoryUI` montre chaque arme en trois dimensions sur une scène de présentation (`AShooterWeaponPreview`, capture dans une cible de rendu), avec ses caractéristiques et ses trois accessoires. Un accessoire débloqué se monte et se retire d'un clic, le choix est gardé par la progression et sert dès la partie suivante. Un son de verrouillage ou de retrait accompagne le geste.

### Inspection

La touche I, ou la croix gauche de la manette, lève l'arme devant les yeux, la montre d'un côté puis de l'autre et la ramène à la hanche en 3,6 secondes (fonction `StartInspect` de `UShooterWeaponFeelComponent`). Viser, courir, recharger ou changer d'arme interrompt le geste.

### Rechargement tactique et rechargement à vide

Un rechargement lancé avec des balles encore dans le chargeur est un rechargement tactique. Il dure 85 % du temps de rechargement de l'arme (`TacticalReloadScale`) et saute les sons de culasse (`BoltSoundsFrom`). Un rechargement lancé chargeur vide prend le temps entier et se termine par la culasse renvoyée vers l'avant, un à-coup de l'arme dans les mains entre 86 et 96 % du geste et son bruit à 88 %. Le nombre de balles ne change pas, il n'y a pas de balle en plus dans la chambre.

| Mesure sur le Rifle | Tactique | À vide |
|---|---|---|
| Durée annoncée par l'arme | 1,70 s | 2,00 s |
| Durée mesurée en jeu | 1,68 s | 2,09 s |

### Arme tenue par les bots

La fonction `AttachWeaponMeshes` de `AShooterNPC` applique maintenant le socket et le décalage propres à chaque arme pour le maillage vu par les autres, comme le fait le joueur depuis le Lot 11.

## 17. Lot 23, le chargeur du fusil sort au rechargement

Le fusil de la classe Assaut était une seule pièce, `SM_SF_Rifle_M4`, son chargeur ne pouvait pas bouger. Le script `Tools/AssetSetup/setup_lot23_magazine.py` repère dans son maillage les morceaux séparés. Le chargeur en est un, de 1814 triangles, sous le boîtier et devant la poignée. Le script en fait deux maillages, `SM_SF_Rifle_M4_Body` et `SM_SF_Rifle_M4_Mag`, par GeometryScript. Le Blueprint du fusil montre le corps à la place de l'arme entière et le chargeur comme une deuxième pièce marquée `bMagazine` (`FShooterWeaponPart`). Les deux Kalachnikov, qui en héritent, gardent leurs propres pièces.

Pendant un rechargement à la première personne, `AShooterWeapon` attache le chargeur à la main gauche des bras (`hand_l`) au moment du son MagOut, en gardant sa place dans la main. Au moment du son MagIn, il surveille la main à chaque image et remet le chargeur dans l'arme dès que la main l'a ramené à moins de 10 cm de son logement (`MagazineReturnDistance`), au plus tard à la fin du rechargement. Un rechargement annulé le remet aussi. Le son passait avant la main, et le chargeur rentrait quand la main était encore sous la vue. Le corps vu par les autres garde son chargeur en place.

La sonde `motion` l'a suivi en jeu (étape `magazine`). Sur un rechargement de 1,7 s, il quitte l'arme à 0,29 s, descend avec la main jusqu'à 98 cm de son logement, revient à 3 cm vers 0,73 s, reste entre 3 et 11 cm pendant que la main l'enfonce, et reprend sa place exacte à 1,05 s, 0,76 s en main en tout. Douze images rapprochées le montrent sorti dans la main gauche puis remis (`Docs/LOT23_captures/magazine_reload.jpg`).

## 18. Lot 24, le fusil à pompe PA-12 et la mitrailleuse légère MLR-46

### Deux armes faites comme le pistolet du Lot 22

`BP_ShooterWeapon_Shotgun` et `BP_ShooterWeapon_LMG` sont des enfants de `BP_ShooterWeapon_Rifle`. Ils gardent ses bras, ses animations à la première personne et son squelette, et le maillage du fusil n'y dessine rien (`bHideWeaponMesh`). Ce qui se voit, ce sont des pièces modélisées par script dans Blender (`Tools/AssetSetup/blender_lot24_weapons.py`), posées sur l'os du fusil dans l'espace de son maillage. Chaque arme a une copie de ce maillage, `SKM_SF_Shotgun_Rig` et `SKM_SF_LMG_Rig`, qui porte ses propres sockets `Muzzle` et `ShellEject` au bout de son canon et à sa fenêtre d'éjection. Le socket de bouche du fusil appartient au squelette, partagé avec le fusil et les deux Kalachnikov, il n'a pas bougé.

Comme pour les Kalachnikov, tout ce qu'un enfant ne redéfinit pas est lu sur le fusil. `Tools/AssetSetup/setup_lot24_weapons.py` donne donc tout aux deux Blueprints, ses étapes étant `audio`, `meshes`, `rigs`, `blueprints`, `balance` et `icons`.

| Pièce | Ce qu'elle porte |
|---|---|
| `SM_SF_Shotgun_Body` | boîte de culasse, canon, tube magasin et son bouchon, crosse et poignée, guidon à fibre, hausse à œilleton sur un rail, porte cartouches à quatre cartouches |
| `SM_SF_Shotgun_Pump` | la pompe et ses barres d'action, qui reculent de 9 cm à chaque tir |
| `SM_SF_Shotgun_Shell` | une cartouche de calibre 12 tirée, coque rouge et culot laiton |
| `SM_SF_LMG_Body` | boîte de culasse, canon et cache flamme, garde main ajouré, bloc gaz, poignée de transport repliée, bipied replié, crosse évidée |
| `SM_SF_LMG_Cover` | le couvercle d'alimentation et la hausse, écrit autour de sa charnière |
| `SM_SF_LMG_Box` | la boîte de 100 coups et le bout de la bande qui monte dans le couloir d'alimentation |

Chaque arme a un atlas de textures de 2048 sur 2048. Les pièces sont dépliées ensemble, puis Cycles cuit cinq passes, la couleur de chaque matériau, son identifiant (métal, rugosité, sorte d'usure), l'occlusion, un masque des arêtes et les normales des arêtes arrondies. `Tools/AssetSetup/make_lot24_weapon_textures.py` en fait la couleur, la normale et l'ORM. L'usure ne vient que sur les vrais angles et là où le bruit le veut, la saleté dans les creux. Le matériau `M_SF_WeaponAtlas` les lit par les UV de l'arme, ses instances sont `MI_SF_Shotgun` et `MI_SF_LMG`.

### Propriétés ajoutées à `AShooterWeapon`

Toutes sont neutres par défaut, les autres armes ne changent pas.

| Propriété | Effet |
|---|---|
| `Pellet Count`, `Pellet Spread` | plombs d'un tir, chacun dans sa direction à l'intérieur d'un cône autour du tir et avec les dégâts du tir. Le son, la flamme et le recul ne se font qu'une fois |
| `Reload Round By Round` et ses temps | les cartouches entrent une à une. La main gauche quitte la pompe pour la fenêtre de chargement, descend chercher une cartouche, la ramène et la pousse. Un tir arrête le rechargement dès qu'une cartouche est entrée, une arme rechargée à vide est pompée une fois chargée, sans douille éjectée |
| `Round Mesh`, `Round In Hand` | la cartouche que la main gauche apporte, vue à la première personne |
| `Reload Animation Window` | part du rechargement où les bras jouent leur animation de rechargement. Avant elle les bras tiennent l'arme, après aussi |
| `Shell Casing Mesh` | une douille modelée au lieu du cylindre de laiton, la cartouche rouge du fusil à pompe |
| `Movement Speed Scale` | vitesse du porteur, marche et course, tant que l'arme est en main |
| `Bot Preferred Range` | distances d'où se bat un bot qui la porte, à la place de celles de son rôle |
| `Accepts Grip` | faux sur le fusil à pompe, la main gauche tient la pompe |

Une pièce (`FShooterWeaponPart`) peut maintenant bouger avec le cycle de l'arme ou avec son rechargement (`Motion`), d'une translation et d'une rotation autour de son origine, en quatre temps, départ, plein, retour, fin. La pompe recule avec le cycle, et la main gauche la suit (`bCarriesSupportHand`). Le couvercle de la mitrailleuse se lève de 62 degrés sur sa charnière au début du rechargement et se rabat à la fin. Les pièces bougent sur les deux maillages de l'arme, un bot pompe aussi son fusil. L'arme ne tique que pendant ces mouvements.

### Rechargement de la mitrailleuse

Le rechargement dure 4,6 s à vide et 4,2 s avec des balles. Le couvercle et sa hausse s'ouvrent dans les premiers 12 %. L'animation de rechargement du fusil se joue ensuite de 18 à 74 % du temps, à sa vitesse. La boîte n'est pas tenue par la main comme le chargeur du fusil, qui avec cette arme partait flotter au dessus d'elle. C'est une pièce mobile du rechargement, qui descend hors de la vue au son `MagOut`, quand la main la retire, et remonte au son `MagIn`. La bande est posée, le couvercle se rabat à 81 % et le levier d'armement est tiré à 90 %, seulement à vide.

### Bots

Le choix d'une arme par un bot ne change pas, il tire au hasard parmi les armes de sa classe. Mais un bot qui porte le fusil à pompe se bat de 3 à 11 m et celui qui porte la mitrailleuse de 15 à 45 m, quel que soit son rôle. Il se rapproche ou recule en tirant pour y rester. La mitrailleuse le ralentit comme elle ralentit le joueur.

### Sons

Les sons sont synthétisés par `Tools/Audio/synth_lot24_weapons.py`, tirs, pompe, cartouches poussées, couvercle, boîte, bande, levier. Ils ont été calés par mesure sur le tir enregistré de l'AK-47 du projet. Les premiers essais étaient trop sourds, plus de 80 % de l'énergie sous 200 Hz, puis trop brillants. Le tir du fusil à pompe a son centre spectral à 1170 Hz, celui de l'AK-47 à 1160 Hz, avec plus de graves. Celui de la mitrailleuse est à 1750 Hz. Le tir entendu de loin reçoit les couches lointaines du fusil, comme les autres armes depuis le Lot 22.

### Le fusil à pompe montre son chargement

La fenêtre de chargement est sous la boîte de culasse, invisible depuis l'œil. Pendant un rechargement cartouche par cartouche, le composant de ressenti monte l'arme de 7 cm, la rapproche du centre de 7 cm et la roule de 50 degrés en 0,25 s, ce qui tourne la fenêtre vers l'œil et montre le porte cartouches. La cartouche de la main suit la main gauche dans l'espace de l'arme, 4 cm devant elle et 3 cm au dessus, le long du tube. Un tir qui arrête le rechargement ramène l'arme dans le même temps.

Les films de démonstration ont montré deux défauts que les sondes ne voyaient pas, parce qu'elles rechargeaient de la hanche. Le joueur automatique, comme un humain, garde souvent la visée en rechargeant. L'alignement du viseur ne cédait que pendant un rechargement animé, et le zoom de la visée restait. Pendant le chargement des cartouches, la pose tournait donc l'arme autour du viseur placé devant l'œil, et le zoom grossissait le tout jusqu'à ce que l'arme couvre la moitié gauche de l'écran, la main gauche passant énorme devant l'œil, le bras tordu. La visée lâche maintenant pendant le chargement, zoom et viseur, et revient ensuite si la touche est toujours tenue (`UpdateWeaponView` de `AShooterCharacter`). La pose elle même, d'abord 9 cm plus haut et 60 degrés, venait trop près de l'œil même de la hanche. Elle se règle en jeu par la variable `sf.Shotgun.LoadPose`, cinq nombres X Y Z en cm et tangage, lacet, roulis en degrés, et l'étape `loadpose` de la sonde `motion` filme un rechargement de la hanche et un en visée pour chaque pose donnée par `SF_LOADPOSES`. Sur onze poses comparées sur planches, 1,5, -7, 7 cm et 8, 12, 50 degrés montre la cartouche dans la main à la fenêtre sans coller l'arme à l'œil, les poses plus plates cachaient la main sous le bord de l'écran. Dans le paquet, filmé en visée, le rechargement se lit ensuite comme il faut.

En visée, la fenêtre d'éjection est juste sous l'œil. Une douille jetée vers le haut traversait l'image de visée, et la cartouche rouge du fusil à pompe passait à 50 cm de l'œil comme une tache orange de 200 pixels. En visée les douilles partent maintenant plus vite vers la droite et vers le bas (`EjectShell` de `AShooterWeapon`).

Au cycle 41 du Lot 24, dans un film de démonstration, une douille du fusil est passée à quelques centimètres de la caméra pendant deux images, en combat, la visée montant, et couvrait un tiers de l'image. Chaque douille du joueur est maintenant suivie dans l'air (`AShooterShellCasing`, mise à jour après celle de la caméra) et n'est plus dessinée à moins de `NearEyeDistance` (20 cm) de l'œil quand elle est plus près que là où elle a été éjectée. Elle est redessinée 4 cm plus loin. Une douille qui sort de la fenêtre d'éjection reste donc visible, seule celle qui revient vers le visage disparaît, et `SF_CASING_NEAREYE=0` rend l'ancien rendu. L'étape `casingeye` de la sonde `motion` tire 0,8 s au ralenti et suit chaque douille jusqu'au sol. Debout ou en pas de côté, les douilles du fusil partent à 59 cm de l'œil depuis la hanche et à 27 cm en visée, celles de la mitrailleuse à 56 et 17 cm, et toutes s'en éloignent, la règle ne cache rien dans ces cas. Au cycle 42, contre le mur ouest de la guérite de Dockside, à 20 cm de la capsule sur la droite (`SF_CASINGEYE_AT`), les douilles du fusil restent à 59 cm de l'œil depuis la hanche et à 27 cm en visée. En pas de côté vers le mur, une douille rebondit et revient jusqu'à 39,5 cm, 38,2 cm sans la règle, jamais sous les 20 cm où elle jouerait. Le cas du film n'a donc pas été reproduit par la sonde, la règle reste en place parce qu'elle ne coûte qu'un test par douille et par image tant que la douille vole.

### Rechargement commencé en visée

Le fusil d'assaut, l'AK-47, l'AKS-74 et la mitrailleuse rechargent avec le clip à la troisième personne du Lot 5, remis dans la vue par le composant de ressenti. Seul le pistolet, qui a un rechargement des bras, lâchait l'alignement des organes de visée pendant le rechargement. Pour les autres, commencé en visée, l'alignement gardait le viseur devant l'œil et cachait tout le geste, la main n'apparaissait qu'à la fin. Dans un film de démonstration, le fusil quittait même l'écran 0,7 s et la manche gauche, coupée par le plan proche de la caméra, remplissait le bas de l'image.

La variable `sf.Weapon.AimReload` règle ce cas. À 0, rien ne change. À 1, tout rechargement par chargeur lâche l'alignement et garde le zoom de la visée. À 2, la visée elle même lâche pendant le rechargement, zoom compris, et revient après si la touche est toujours tenue, comme pour le fusil à pompe (`ReloadLeavesAim` de `AShooterCharacter`). L'étape `adsreload` de la sonde `motion` (`SF_MOTION=adsreload`) filme en 10 images un rechargement à vide commencé en visée dans chaque mode, puis un depuis la hanche, pour le fusil, la mitrailleuse, le SMG et l'AKS-74, avec l'état de la visée, le champ de vision et l'avancement du rechargement.

Les premières images ont montré pire qu'avant aux modes 1 et 2. La crosse, la sangle et la manche remplissaient l'écran pendant tout le rechargement du fusil et de la mitrailleuse. Le composant de ressenti ramène l'arme d'un clip à la troisième personne à sa place de repos dans la vue, et cette place s'apprenait aussi pendant la visée, arme levée contre l'œil. Une fois l'alignement lâché, le clip gardait donc l'arme contre l'œil. La place de repos ne s'apprend plus que depuis la hanche (`ApplyOffsets` de `UShooterWeaponFeelComponent`). Refilmés, les quatre rechargements se lisent aux deux modes. Au mode 1 l'arme descend à droite au zoom de la visée, 65 degrés pour le fusil et 55,9 pour les autres, le chargeur, la main et le couvercle de la mitrailleuse se voient. Au mode 2 l'image est celle de la hanche, mais le champ de vision saute deux fois par rechargement, de 65 à 99 degrés puis retour. Le mode 1 est la valeur par défaut, le zoom reste et le geste se voit, comme dans les jeux récents du genre.

### Tenue de l'arme pendant le changement de chargeur

Le composant de ressenti gardait 35 % des rotations du clip à la troisième personne (`Animation Rotation Compensation` 0,65). Cela suffisait à lever le canon de 40 à 60 degrés. De la hanche, le fusil montait presque à la verticale à droite de l'écran. En visée, il montrait son flanc gauche au milieu de l'image. Dans le film de Dockside au fusil, ce geste occupait près d'une image sur dix. Un jeu du genre incline plutôt l'arme et descend la main gauche au chargeur.

Deux variables le règlent maintenant. `sf.Weapon.ReloadKeepTilt` donne la part des rotations du clip gardée, en dessous de 0 c'est le réglage du composant. `sf.Weapon.ReloadPose` ajoute une pose à la pose de hanche pendant le changement de chargeur, six nombres X Y Z en cm puis tangage, lacet, roulis en degrés, comme `sf.Shotgun.LoadPose`. Cette pose entre sur les 15 premiers % du rechargement et ressort entre 82 et 97 %, en suivant son avancement. Elle ne touche que les armes rechargées par le clip à la troisième personne, le fusil, l'AK-47, l'AKS-74 et la mitrailleuse. Le pistolet et le SMG gardent leur rechargement des bras. La main gauche garde son geste par rapport à l'arme, seule la tenue change.

L'étape `adsreload` de la sonde `motion` filme les poses données par `SF_RELOADPOSES` (`a=-1/0 0 0 0 0 0;c=0.1/0 -2 -3 6 -8 22`, part gardée puis pose), chacune de la hanche et en visée. Cinq variantes ont été comparées sur planches au fusil, à l'AKS-74 et à la mitrailleuse. Avec 10 % des rotations gardées et l'arme inclinée de 22 degrés, levée de 6, tournée de 8 vers le centre, 3 cm plus bas et 2 cm à gauche, on voit le puits du chargeur et la main qui y arrive. Inclinée de l'autre côté, l'arme ressemblait de nouveau au clip. Plus marquée, elle remplissait le milieu de l'écran. Ce sont les valeurs par défaut. Le geste final du rechargement à vide, la main sur le levier d'armement, relève encore l'arme 0,2 à 0,3 s. Dans les films du paquet regardés toutes les 0,1 s, au fusil à Dockside et à la mitrailleuse à Varnovo, l'arme s'incline, la main gauche arrive au chargeur et le canon ne monte plus vers le ciel.

La mitrailleuse, plus longue, gardait avec cette pose le canon levé à 50 degrés vers le haut à gauche pendant 3 s de son changement de bande, dans le film de R4. `sf.Weapon.ReloadPose` accepte donc d'autres entrées après des virgules, la clé d'une arme puis six nombres pour elle seule. La clé est le nom de la classe sans `BP_ShooterWeapon_` ni `_C`, comme pour la progression. Quatre poses de la mitrailleuse seule ont été comparées sur planches. Inclinée de 6 degrés vers le bas au lieu de 6 vers le haut et penchée de 26, elle garde le canon à l'horizontale à la hanche et laisse voir la bande sans remplir l'écran. La valeur par défaut est `0 -2 -3 6 -8 22, LMG 0 -2 -5 -6 -8 26`. Dans un nouveau film de R4 à la mitrailleuse, regardé toutes les 0,15 s, le canon reste bas pendant les 4,1 s du changement de bande, le boîtier ouvert et sa bande passent en bas à droite de l'écran, la main gauche part chercher la nouvelle bande, puis l'arme revient au viseur.

### Arme pointée vers un mur proche

Le Blueprint d'animation des bras des armes, `ABP_FP_Weapon`, vient du modèle de départ. Il trace depuis la caméra dans la direction de la vue et range le point touché dans sa variable `Aim Target`. Un nœud Control Rig oriente ensuite l'arme vers ce point. Contre un mur ou un poteau, ce point n'est qu'à 30 à 40 cm des yeux, et l'arme tenue à la hanche pivotait en trois images vers le haut et en travers de l'écran, canon en haut à gauche. Dans un film de R4, la mitrailleuse a ainsi couvert le milieu de l'écran pendant 0,7 s, le joueur longeant un poteau de béton juste après une élimination. Le fusil faisait de même contre n'importe quel mur.

`UShooterFPArmsAnimInstance`, la couche de post traitement des bras, garde maintenant ce point à au moins 250 cm devant la caméra, le long de la vue. Elle écrit la variable et la broche du nœud qu'elle alimente avant que le Control Rig les lise, car le Blueprint et cette couche passent leur mise à jour sur le fil principal, avant les graphes d'animation. Les deux propriétés sont retrouvées par leur nom, sans toucher au Blueprint, et la correction vaut pour toutes les armes qui l'utilisent. La variable d'environnement `SF_ARMS_AIMCLAMP=0` rend l'ancien comportement, et `SF_LOG_ARMS_BP=1` écrit dans le journal toutes les variables du Blueprint des bras deux fois par seconde.

L'étape `airpose` de la sonde `motion` (`SF_MOTION=airpose`) filme l'arme en 10 à 14 images dans les cas donnés par `SF_AIRPOSE_CASES`. `jump` est un saut sur place, `walkdrop` une marche qui tombe de 75 cm, `drop` une chute de 250 cm, `sprint` une course, `vault` les franchissements trouvés près des couvertures, `inspect` une inspection et `wall` une marche droit sur le mur le plus proche depuis 150 cm. Les armes sont données par `SF_AIRPOSE`, la classe et l'emplacement séparés par une virgule, `Assault,0;Assault,2` pour le fusil et la mitrailleuse.

### Arme dressée à la sortie de la visée

Dans les films, après une longue visée, l'arme se dressait à la verticale au bord droit de l'écran quand le viseur redescendait, puis restait penchée d'environ 45 degrés pendant une demi seconde (`film_towndom_n` à 11,0 et 23,5 s avec la mitrailleuse, `film_dock_n` à 22,2 s avec le fusil). La ligne `pose_off` du journal du joueur automatique, qui écrit l'angle entre l'arme de la pose et sa place de repos, a montré que pendant la visée cet angle grandissait sans cesse, de 2 degrés par dixième de seconde de rafale, jusqu'à 101 degrés après 14 s de combat (`rev36_6`). L'alignement du viseur le cachait tant que la visée était pleine.

Le Control Rig de `ABP_FP_Weapon` lit le point visé dans l'espace du maillage des bras tel qu'il est au moment de l'animation, donc déplacé par les décalages de ressenti de l'image précédente (alignement du viseur, recul, balancement). En visée, cela formait une boucle. L'alignement tournait les bras, le Control Rig voyait le point tourné et orientait l'arme vers lui, l'alignement tournait les bras un peu plus, et chaque recul d'une rafale s'y ajoutait. Depuis le cycle 34 de la boucle d'amélioration, la couche de post traitement donne le point là où il serait vu depuis les bras à leur transformation de base, celle d'où part le composant de ressenti. `SF_ARMS_AIMBASE=0` rend l'ancien comportement.

L'étape `adsfire` de la sonde `motion` (`SF_MOTION=adsfire`) vise 6 s avec chaque arme de `SF_ADSFIRE` dans les cas de `SF_ADSFIRE_CASES` (`bursts` pour une demi seconde de tir toutes les 0,8 s, `still` pour la visée sans tir, `strafe` pour un pas de côté alterné). Elle relève à chaque image l'angle de l'arme à son repos et l'orientation de la main, de la tête et du buste dans la vue, puis filme le relâchement de la visée à 60 images par seconde. Sans le correctif (`C34_adsfire_off`), l'angle monte en 6 s à 85 degrés avec la mitrailleuse en rafales et à 79 avec le fusil, et encore à 30 degrés en visée immobile sans un seul tir, la tête tournant de 12 à 33 degrés dans la vue. Au relâchement, la mitrailleuse passe à la verticale au bord droit pendant deux images. Avec le correctif (`C34_adsfire_on`), l'angle reste sous 2 degrés dans les six cas et l'arme descend directement à sa place de hanche.

Deux cas de plus suivent le joueur automatique de plus près. Dans `follow`, la vue rejoint sa cible par une interpolation, comme celle du joueur automatique, au lieu d'y être posée à chaque image, et le recul s'y ajoute. Dans `sweep`, la vue balaie 25 degrés de côté et 8 en hauteur. Avec la mitrailleuse, sans le correctif (`C34_adsfire_foff`), l'angle monte à 84 à 87 degrés en rafales et à 33 en visée immobile balayée, et l'arme passe de travers au relâchement. Avec lui (`C34_adsfire_fon`), il reste sous 2 degrés en rafales suivies, sous 8 en balayage, et l'arme descend droit.

Les films du paquet suivant (`film_towndom_o` et `film_dock_o`) comptaient pourtant 236 et 170 lignes `pose_off`, de 35 à 49 degrés pendant la visée en mouvement. La trace `SF_LOG_ARMS_AIM`, essayée puis retirée, a relevé deux fois par seconde le point lu et écrit, l'épingle du Control Rig et le même point relu après l'évaluation. Dans l'éditeur comme dans le paquet, la classe était la bonne, la mise à jour parallèle, et le point n'avait pas bougé après l'évaluation. Trois matchs du paquet de 3 min à la mitrailleuse, au profil `good` à pas libre et au pas fixe des films, puis au profil `average`, ont donné 0, 0 et 1 ligne `pose_off`, contre 30 à 162 par match dans les revues `rev36` d'avant le correctif. Les deux films avaient été tournés avec `SF_ARMS_AIMBASE=0`. La variable donnée à la sonde `C34_adsfire_off`, lancée plus tôt dans la même chaîne, était restée dans la session, et le jeu l'avait reçue. `run_probe.ps1`, `run_editor.ps1` et `run_commandlet.ps1` retirent maintenant les variables de `-Env` dès la fin du jeu ou de l'éditeur. Ces deux films valent donc comme films du paquet sans le correctif. Refaits avec lui, `film_towndom_p` et `film_dock_p` n'ont aucune ligne `pose_off`. Regardés image par image, la mitrailleuse relâchée après 12 s de combat (`film_towndom_p` à 69,1 s) et le fusil relâché après une élimination (`film_dock_p` à 21,1 s) descendent en 0,15 s et se posent droit à la hanche.

### Viseur à point rouge vu en visée

Dans chaque image visée des films, le viseur à point rouge du PA-12, de la MLR-46, des deux Kalachnikov et du MP7 montrait trois blocs noirs et brillants empilés sous sa fenêtre. Le boîtier de l'émetteur dépassait le bas de la fenêtre vu de l'œil. Le point, d'une émission de 40, s'étalait sur une trentaine de pixels dans le bloom, et le métal sombre, presque entièrement métallique, donnait des reflets bruités sous un angle rasant. Sous le viseur, le garde main de la mitrailleuse paraissait ondulé, le granité de son polymère faisant une quinzaine de pixels par bosse à cette distance.

Le viseur est refait dans `blender_lot22_weapons.py`. Son corps est un seul bloc incliné, bas à l'arrière et strié de quatre rainures, qui monte vers la fenêtre sans en couvrir le bas. La visière est plus fine, le point mesure 1,1 mm, deux boutons et un bouchon de pile sont posés sur les côtés. La lentille reste à 2,85 cm au dessus de la base (`SightLensHeight`), la visée ne bouge donc pas. Avec `SF_KIT_EYE`, la distance de l'œil en mètres puis le champ en degrés, le rendu Blender ajoute une vue du viseur depuis l'œil, pour juger la fenêtre avant l'import.

`Tools/AssetSetup/lot24_c25_sight.py` importe le modèle dans `Source/SM_SF_Att_RedDot_Source_C25` puis copie sa géométrie dans `SM_SF_Att_RedDot`, le maillage que le jeu charge, en gardant les matériaux par nom d'emplacement. Ses étapes sont `sight`, `materials` et `textures`, choisies par `SF_STAGES`. `M_SF_Att_Metal` devient un aluminium anodisé, de la même base de 0,03 mais métallique à 0,3 au lieu de 0,85 et rugueux à 0,6 au lieu de 0,40, réglable par `SF_C25_METAL`. Un premier essai à 0,052 de base paraissait en plein soleil un plastique gris clair. `M_SF_Att_Dot`, que le réticule holographique du fusil partage, passe d'une émission de 40 à 6 sur le rouge, 0,12 sur le vert et 0,05 sur le bleu, réglable par `SF_C25_DOT`. À 14, le point tournait encore au blanc rosé en plein soleil. Le granité des cartes de normales de la mitrailleuse et du fusil à pompe est ramené au quart par `SF_STIPPLE` de `make_lot24_weapon_textures.py`, leur couleur et leur ORM ne changent pas.

Le cas `adsfire` de l'étape `airpose` filme la visée pendant un tir continu et un pas chassé, en 14 images à 0,08 s, pour voir bouger ensemble le viseur, le point et le recul.

Les armes de `SF_AIRPOSE` peuvent aussi être séparées par une barre verticale, car `run_probe.ps1 -Env` coupe ses paires sur les points virgules, `Assault,2|Scout,2|Assault,1|Scout,0` pour la mitrailleuse, le fusil à pompe, l'AK-47 et le MP7.

### Noms du fusil et du pistolet

Le fusil et le pistolet du modèle de départ n'avaient pas de `WeaponName`. `GetWeaponName` tire alors le nom de la classe, et l'interface, l'armurerie et la caméra de mort affichaient RIFLE et PISTOL à côté de AK-47, PA-12 ou MLR-46. `Tools/AssetSetup/lot24_c28_names.py` donne à leurs Blueprints les noms FA-556 et PS-9, compile et enregistre les deux, puis écrit dans `Saved/Lot24/c28_names.txt` le nom de chaque arme. Le lance grenades reste sans nom, aucune classe ne le porte. Dans le film `film_dock_rl`, le panneau d'arme affiche FA-556 et FUSIL D'ASSAUT à chaque image.

### Main gauche et chargeur des rechargements joués par le clip

Le fusil, l'AK-47, l'AKS-74 et la mitrailleuse changent de chargeur avec `MM_Rifle_Reload`, un clip fait pour le corps à la troisième personne. La main gauche y prend sa place par rapport à la main droite. Dans les films, le bras gauche balayait la gauche de l'écran à hauteur d'épaule, la main ouverte, et le chargeur flottait en grand au milieu de l'image, loin de la main (`film_dock_i` à 51 et 66 s).

La sonde `adsreload` note maintenant la main, l'avant-bras et le chargeur dans la vue et sur l'écran, puis la main, le chargeur et sa place sur l'arme dans l'espace de la main droite. Elle a montré deux choses. Seul le fusil a un chargeur qui se détache, les trois autres armes n'en ont pas. Dans le clip, la main tient le bas du chargeur du fusil de 14 à 16,5 % du rechargement, à 16 cm de la place du chargeur sur l'arme, puis le quitte. Le chargeur était pris au son de sa sortie, à 19 %, la main déjà à 24 cm. Il restait à cette distance de la main jusqu'à son retour, d'où le chargeur qui flotte. Le clip le rapporte vers 45 %, alors que son retour n'était guetté qu'à partir du son de son entrée, à 60 %.

Le chargeur est maintenant pris quand la main le quitte. `WatchMagazineTake` suit la main dès 10 % avant le son et prend le chargeur dès qu'elle s'éloigne de 1,5 cm de plus que le plus près où elle est venue, au son au plus tard. Le retour est guetté dès la prise, le chargeur revient sur l'arme dès qu'il repasse à moins de 10 cm de sa place après s'en être éloigné de 20 cm. `SF_MAG_TAKE=0` rend l'ancien comportement. Dans la sonde, le chargeur est pris à 17 ou 18 % et rendu entre 39 et 46 %, à 19 ou 20 cm de l'os de la main, le bas du chargeur dans la paume.

Pendant le trajet du chargeur, entre sa prise et son retour, la main gauche qui s'éloigne de plus de 18 cm de sa place sur l'arme descend sous le bord bas de l'écran, sous le puits, et remonte quand le clip la ramène. C'est la manière d'un rechargement à la première personne d'aller chercher un chargeur. Avant la prise et après le retour, elle suit le clip, qui manie l'arme et le levier d'armement. Pour les armes sans chargeur détachable, le trajet va du son de sortie au son d'entrée, et la place du chargeur du fusil par rapport à la main droite tient lieu de puits. Quatre variables le règlent, `sf.Arms.ReloadHandBelow` (1, 0 pour le clip seul), `sf.Arms.ReloadWellStart` (18 cm), `sf.Arms.ReloadWellRange` (10 cm) et `sf.Arms.ReloadBelowMargin` (15 cm sous le bord). `SF_ARMS_RELOADVIEW` les donne aux sondes et aux films, séparées par des virgules.

Dans le film `film_dock_rl` (Dockside au fusil), regardé toutes les 0,1 s autour de cinq rechargements, trois à vide et deux tactiques, l'arme s'incline, la main gauche ne passe plus en travers de l'écran et aucun chargeur ne flotte. La main reste visible environ 0,2 s en bas à gauche quand elle va au chargeur et quand elle le repousse. Reste un défaut plus ancien, à la fin d'un rechargement tactique le clip tourne l'arme, rail vers l'œil, au milieu de l'écran pendant 0,15 s, la main ouverte à côté (64,6 s).

Ce défaut venait du poids du montage. Le composant de sensations le lisait par `GetActiveInstanceForMontage`, qui ne rend plus un montage dès qu'il commence à se fondre en sortie. Le poids tombait donc de 1 à 0 d'un coup vers 88 à 90 % du rechargement, la correction qui ramène l'arme à sa place dans la vue s'arrêtait là, et les 0,2 s du fondu montraient le clip tel quel. Depuis le cycle 29 de la boucle d'amélioration, le poids est lu sur toutes les instances du montage, celles qui sortent comprises, et `SF_RELOAD_BLENDOUT=0` rend l'ancienne lecture. La correction s'applique en entier tant que le montage a un poids (cycle 28), puisque la pose du fondu mêle déjà le clip et la tenue, et `SF_RELOAD_FULLCOMP=0` la pondère comme avant. La sonde `adsreload` lit à chaque image le poids et l'angle entre l'arme et sa place de repos dans la vue, avant et après la correction (`GetAnimationCorrection`, clé `feel_corr`). Avec la nouvelle lecture, le poids descend de 0,92 à 0 sur la fin du clip et l'arme reste à moins de 2,2 degrés de sa place. Avec l'ancienne, elle en est à 15 et 16 degrés à 90 % du rechargement, et les images montrent le fusil tourné, rail vers l'œil, là où il reste maintenant à la hanche.

À la fin du clip, la main gauche revenait au garde-main par le bas gauche de l'écran, l'avant-bras en travers, puis attendait ouverte, paume en l'air, à 10 cm de sa place jusqu'au fondu du montage, 0,2 à 0,3 s à chaque changement de chargeur des films. C'est la place de la main du corps à la troisième personne, pas celle de la tenue à la première personne. Depuis le cycle 30 de la boucle d'amélioration, à partir de 72 % du rechargement (`sf.Arms.ReloadEndHold`), la main à plus de 32 cm de sa tenue passe sous l'écran comme pendant le trajet du chargeur, et à moins de 28 cm elle prend la place, la rotation et les doigts de la tenue, en entier à moins de 12 cm. La tenue et ses doigts sont appris hors rechargement. Les premiers poids, de 6 à 18 cm, laissaient la paume ouverte à côté du garde-main, parce que le clip ramène la main vers 20 cm de sa tenue. `SF_ARMS_RELOADVIEW` perdait ses parties vides, et `,,,,0` réglait la première variable au lieu de la cinquième. Il les garde depuis le cycle 31. Dans la sonde `C31_eh_on`, au rechargement du fusil, la main est sous l'écran de 75 à 80 % puis tient le garde-main de 82,6 % à la fin, alors que sans la reprise (`C31_eh_off`) la paume ouverte reste à 15 cm de l'arme jusqu'à 87,5 %. Dans le film `film_dock_c31`, à 60 images par seconde, la main remonte en 0,1 s et se ferme sur le garde-main (53,9 à 54,05 s).

Au début de chaque rechargement de la mitrailleuse, une longue bande olive puis noire traversait la vue de bas en haut pendant 0,6 s, de 3 à 18 % du rechargement. La sonde des os des bras (`C31_bones`) en a donné la cause. Aucun os ne s'étire, mais le montage joue le clip à la troisième personne sur tout le corps, penché sur l'arme, et le post-traitement des bras ne replace que les mains. L'épaule gauche passait donc de 22 cm sous l'œil, en bas à gauche, à 24 cm devant lui, au milieu de l'écran, et le haut du bras, ouvert par la découpe de la tête du matériau, montrait sa tranche jusqu'au coude. Depuis le cycle 31 de la boucle d'amélioration, pendant un rechargement par le clip, le haut du corps est tourné et déplacé d'un bloc pour que les deux épaules restent où elles étaient dans la vue avant le rechargement. Ces places sont apprises hors rechargement, la tête garde la sienne puisqu'elle porte la caméra, le bras de l'arme est résolu vers la main droite du clip et le bras gauche vers sa cible comme avant. La variable `sf.Arms.ReloadShoulderKeep` (1, 0 pour le clip tel quel) est la sixième partie de `SF_ARMS_RELOADVIEW`, et l'effet se relâche en 0,4 s après le rechargement. Dans la sonde `C31_sh_on`, l'épaule gauche reste à 22 cm sous l'œil et 12 cm à sa gauche pendant tout le rechargement de la mitrailleuse et les images n'ont plus de bande, alors que sans la correction (`C31_sh_off`) elle passe à 24 à 26 cm devant lui (13,8 % du rechargement tactique, 18,5 % du rechargement à vide). Dans le film `film_r4_c32` (R4 à la mitrailleuse), regardé à 60 images par seconde, les deux rechargements commencent sans bande (35,05 et 89,2 s), la main gauche passant 0,2 s en bas à gauche.

Dans le film de R4 du cycle 32, le joueur automatique lève la visée pendant deux rechargements de la mitrailleuse commencés à la hanche, un ennemi étant en vue, et le capot ouvert de l'arme couvre le tiers droit de l'écran pendant 2 s (35,9 à 37,9 s et 91,2 à 92,8 s). La place de l'arme à la hanche (16 cm en avant, 4 cm à droite et 11 cm plus bas pour le fusil) est abandonnée à mesure que la visée monte, et l'alignement de la visée la remplace. Pendant un rechargement, cet alignement est suspendu, mais la place à la hanche était abandonnée quand même. L'arme revenait donc de 16 cm vers l'œil et montait de 11 cm dans sa pose de rechargement. Depuis le cycle 32 de la boucle d'amélioration, la place à la hanche est rendue pour la part de la visée que le rechargement suspend, et `SF_RELOAD_HIPKEEP=0` rend l'ancien calcul. Dans la sonde `C32_hk_on`, la visée levée à 15 % d'un rechargement de la mitrailleuse commencé à la hanche, la main de l'arme reste à 33,5 cm devant l'œil et 25 cm plus bas jusqu'à 82 % du rechargement, comme à la hanche, et l'arme reste en bas à droite de l'écran. Sans la correction (`C32_hk_off`), elle passe à 17 cm devant l'œil et 12 cm plus bas, et le capot ouvert couvre le bas droit de l'écran comme dans le film. L'écart est le même pour un rechargement commencé en visant et pour le fusil (main à 36,7 cm de l'œil contre 20,1 cm). Dans le film `film_dock_c32` (Dockside, fusil), pendant le rechargement visé de 104,7 à 106,5 s, l'arme reste à 42 cm devant l'œil et 30 cm plus bas. Dans `film_r4_c32c` (R4, mitrailleuse), les deux rechargements visés de 17,1 et 149,3 s la gardent à 36 à 45 cm, sans plaque sur les images. La revue `rev24` (sept matchs au fusil) compte 173 lignes `aim_reload`, et l'arme n'y passe jamais à moins de 34 cm devant l'œil.

Les revues à la mitrailleuse du cycle 32 montraient encore le capot ouvert en grand dans certains rechargements commencés en visant, quand la bande s'était vidée en rafale à travers le viseur. La ligne `aim_reload` du journal le mesure. Le poids du clip vaut 1, l'arme est ramenée à 3 à 5 degrés de sa place de repos et cette place ne bouge pas, mais l'arme passe de 34 à 10 à 20 cm devant l'œil et va jusqu'à 48 cm sur la droite. Les épaules gardées pendant le rechargement (cycle 31) étaient apprises à chaque image hors rechargement, donc aussi en visée, quand les bras sont avancés pour amener le viseur à l'œil et repoussés par le recul. Depuis le cycle 32, elles ne sont apprises qu'à la hanche, hors visée et hors sprint, et lissées comme la place de repos de l'arme, pour qu'un à-coup du tir à la hanche n'y reste pas. `SF_ARMS_SHOULDERLEARN=1` rend l'ancien apprentissage. La place de repos de l'arme n'est plus apprise pendant le sprint non plus (`SF_REST_SPRINTLEARN=1` pour l'ancien), sauf pour une arme qui n'en a pas encore. Dans les sondes `C32_sl_on` et `C32_sl_off`, la bande vidée en visant puis changée en pas chassé, la main de l'arme reste à 33 à 34 cm de l'œil avec et sans lui, les sondes ne reproduisent pas le défaut. Dans la revue `rev29` (sept matchs à la mitrailleuse), un rechargement commencé en visant pendant un combat amenait encore l'arme à 12 cm de l'œil, de 39 cm à gauche à 50 cm à droite (`rev29_6`, 29,5 à 33,5 s), et la recherche a continué au cycle 33. Au cycle 34, il est apparu que cette revue avait été jouée avec `SF_ARMS_SHOULDERLEARN=1`, donc avec l'ancien apprentissage. La variable donnée à la sonde `C32_sl_off`, lancée juste avant dans la même chaîne, était restée dans la session et le paquet l'avait reçue. `rev29` ne juge donc pas ce changement, et le cas de `rev29_6` ne revient dans aucune revue suivante. `run_probe.ps1`, `run_editor.ps1` et `run_commandlet.ps1` retirent maintenant les variables de `-Env` dès la fin du jeu ou de l'éditeur.

Un rechargement commencé en visée montrait encore, dans ses premières images, une manche olive ou un gant au milieu de l'écran puis le capot ouvert de la mitrailleuse devant l'œil (film `film_r4_l` à 178,9 s). La sonde `adsreload`, avec une image par soixantième de seconde sur la première demi seconde du rechargement (`SF_ADSRELOAD_SPAN`), en a donné deux causes. Le clip entrait par un fondu de 0,15 s depuis la pose de visée, où le corps à la troisième personne tient l'arme autrement. Le mélange des deux poses tournait l'arme de la pose jusqu'à 172 degrés de sa place de repos à la première image du rechargement à vide de la mitrailleuse, 71 pour le fusil, et si le composant de ressenti ramenait l'arme, les bras du mélange passaient devant l'œil. Depuis le cycle 33 de la boucle d'amélioration, ce fondu va de 0,15 s à la hanche à rien en pleine visée, selon la part de la visée (`SF_RELOAD_AIMBLENDIN` donne la durée en pleine visée), et l'écart n'est plus que de 15 à 28 degrés dès la première image. Ensuite, l'alignement du viseur cédait avec une courbe lente au départ. À la quatrième image il n'en avait rendu que 4 à 35 %, et l'arme, déjà dans sa pose de rechargement, tournait encore autour du viseur placé devant l'œil, le capot couvrant la moitié de l'image. Il cède maintenant dès le départ et ralentit à la fin (`SF_RELOAD_RELEASEFAST=0` pour l'ancienne courbe), 43 à 59 % à la quatrième image. Dans la sonde `C33_f2_new`, aux rechargements à vide et tactiques de la mitrailleuse et du fusil, la manche, le gant et le capot ne se voient plus, et une seule image du rechargement tactique montre le dessus de la boîte de culasse sous l'œil, comme la sortie normale d'une visée. Chaque correction retirée seule ramène son défaut, la manche et le gant sans la première (`C33_f2_a0`), le capot aux quatrième et cinquième images sans la seconde (`C33_f2_b0`), et les images suivantes sont les mêmes dans les trois cas. Une troisième piste, ne garder les épaules du cycle 31 que pour la part de la visée déjà lâchée, a été essayée puis retirée, les images étant identiques avec et sans elle (`C33_f2_sa0`). Le cas de la revue `rev29_6`, l'arme à 12 cm de l'œil, ne revient pas dans les revues du cycle 33. Sur 529 lignes `aim_reload` en pose de rechargement complète dans `rev31`, `rev32` et `rev33`, trois seulement placent l'arme à moins de 25 cm de l'œil ou à plus de 30 cm sur un côté, chacune pendant une image longue de 0,08 à 0,09 s. Dans les films du paquet suivant, regardés à 30 images par seconde, le rechargement du fusil commencé en pleine visée de `film_dock_n` (119,5 s) et celui de la mitrailleuse de `film_towndom_n` (179,8 s) font descendre le viseur en 0,1 s, la main gauche va au chargeur et l'arme se pose en bas à droite, sans manche ni capot devant l'œil.

Au cycle 44, le journal des six premières images d'un rechargement commencé en visée (`aim_reload ... tick N`) a montré un dernier saut. À la première image, la pose de rechargement et le clip valent encore 0 mais les épaules gardées du cycle 31 valaient déjà 1, et dans les matchs `C43b` l'arme passait 26 cm derrière l'œil au lieu de 11 cm devant. Le poids des épaules gardées monte maintenant en 0,12 s au lieu d'être pris d'un coup (`SF_ARMS_KEEPRAMP`, en secondes, 0 pour l'ancien comportement), et se relâche toujours en 0,4 s. Dans les sondes `C43_rfirst`, une image toutes les 0,05 s d'un rechargement commencé en visée par la dernière balle, le chemin de l'arme reste le même à 0,3 cm près, et seul le premier échantillon change, les épaules déplacées de 10 cm au lieu de 74 à la mitrailleuse et de 9 au lieu de 33 au fusil. Dans les sondes `C44_rhip`, le rechargement à la hanche est le même à 0,1 cm près avec et sans la montée. Dans les journaux des matchs `C44`, le poids vaut 0,10 à 0,12 à la première image et monte de 0,10 à 0,12 par image, sur les rechargements commencés en visée de R4 à 128,2 s et de Varnovo à 28,7, 203,8 et 230,8 s.

Au cycle 48, il restait une image ratée au début de ces rechargements. Dans le film `film_r4_o` à 170,00 s, le fusil revenait vers l'œil, cabré, le viseur haut, puis l'image suivante était normale. Les sondes, qui prennent une image sur trois, ne l'avaient pas saisie. Un relevé image par image en a donné la cause (`SF_FEEL_FRAMELOG=1`, lignes `[SFFrame]` du journal du jeu, l'arme mesurée contre la vue du gestionnaire de caméra). Le moteur met à jour les caméras avant le groupe `TG_PostUpdateWork`, où travaille le composant de ressenti. L'image d'une trame est donc prise depuis la caméra attachée à l'os `head` des bras, dans la pose de la trame mais avec les bras encore placés comme à la trame précédente. Tant que l'os `head` reste immobile, cet œil est celui pour lequel le composant place l'arme, à 0,1 à 0,5 cm près. À la première image du clip, entré sans fondu en pleine visée depuis le cycle 33, l'os saute, et les bras, déplacés de 10 à 20 cm par l'alignement du viseur, emportent l'œil de l'image à 7,6 cm de celui du composant pour le fusil, 22 à 34 cm pour l'AKS-74 et la mitrailleuse. L'arme paraissait alors vue d'ailleurs pendant une image. Depuis le cycle 48, les bras suivent l'œil de l'image (`ApplyOffsets`, écart pris jusqu'à 60 cm, `SF_FEEL_SHOWNEYE=0` pour l'ancien comportement), et la caméra est toujours remise sur l'œil du composant pour la trame suivante. Dans les sondes `C48_rfirst_on` et `C48_rfirst_off`, un rechargement à vide commencé en visée par la dernière balle pour le fusil, la mitrailleuse, le SMG et l'AKS-74, l'arme sautait de 10,6, 36,7 et 24,3 cm dans la vue à la première image du clip puis revenait à la suivante. Elle avance maintenant de 5 à 8 cm par image, sans retour. À cette image, la mitrailleuse partait en haut à gauche, le canon dans le ciel, et elle descend maintenant du viseur comme aux images suivantes. Le SMG, rechargé par une animation des bras, n'a pas de clip et ne change pas. Dans le film `film_r4_q`, les cinq rechargements du fusil commencés en visée font descendre le viseur à droite, la main gauche vers le chargeur, y compris aux deux premières images du clip prises par le film (14,00 et 35,60 s). Dans `C48_towndom`, à la mitrailleuse, l'écart de 21,6 cm à la première image du clip ne déplace plus l'arme.

À la fin de chaque rechargement du PA-12 dans le film `film_town_m`, la manche gauche, noire et olive, remplissait le bas gauche de l'écran. La pose de chargement, l'arme roulée de 50 degrés, ne ressortait qu'une fois le rechargement fini, en 0,25 s, alors que la main gauche revient au garde-main pendant ses 0,3 dernières secondes. L'arme tournait donc autour d'une main déjà en place et l'avant bras gauche passait devant l'œil. Depuis le cycle 33, la pose ressort dès que la dernière cartouche est entrée, au moment où la main repart vers le garde-main (`IsRoundReloadEnding` de `AShooterWeapon`, `SF_SHOTGUN_ENDUNROLL=0` pour l'ancien moment). Dans la sonde `C33_pa_on`, deux rechargements de la hanche filmés en 90 images, l'arme est à sa place de hanche quand le rechargement finit et ne bouge plus ensuite, sans manche à l'image. Sans le changement (`C33_pa_off`), la manche couvre le bas gauche de l'écran de 87 à 99 % du rechargement, et l'arme tourne encore 0,2 s après la fin. Dans le film `film_town_n`, les fins de rechargement de 20,1 et 67,3 s ramènent l'arme à la hanche sans manche.

### Arme lâchée par un bot éliminé

L'arme d'un bot éliminé restait dans la main du corps couché. Depuis le cycle 29 de la boucle d'amélioration, la mort du bot (`Die` de `AShooterNPC`) la remplace par un acteur `AShooterWeaponDrop` né à sa place. Il copie le maillage à la troisième personne de l'arme, ses matériaux et les pièces montées sur ses sockets (chargeur, viseur, pièces d'une arme refaite), puis l'arme d'origine est cachée. Il tombe poussé comme le corps, 110 cm/s pour une balle et 350 cm/s pour une explosion, plus 120 cm/s vers le haut, s'arrête de glisser contre un mur et se couche sur le côté le plus mince de sa boîte, sa longueur gardant la direction qu'elle avait dans les mains. Il tourne vers cette pose pendant sa chute, et les 0,14 dernières secondes l'amènent de la pose où il touche le sol à la pose couchée. Il n'a pas de collision et ne compte pas pour la navigation. Il reste 25 s, huit au plus dans le monde, le plus ancien partant le premier.

Une sphère de 80 cm autour de lui sert au ramassage. Un joueur vivant qui la touche remplit la réserve de chacune de ses armes, sauf celles qui sont pleines ou sans limite, entend le son de prise en main de son arme, et l'arme au sol disparaît. C'est la règle des armes au sol de Call of Duty. `TakeDroppedAmmo` de `AShooterWeapon` remplit une arme, celle de `AShooterCharacter` remplit toutes les armes du personnage et compte les ramassages (`GetDroppedAmmoTaken`). `SetReserveAmmo` est appelable depuis les Blueprints et les sondes. `SF_WEAPON_DROP=0` rend l'ancien comportement.

La partie `anim` de la sonde suit l'arme image par image après l'élimination d'un bot, sa hauteur, le moment où elle est posée, l'écart au sol et la distance au corps, la regarde au sol à 2,5 m et à 1,2 m, puis pose le joueur dessus avec une réserve vide. Dans la sonde `C29_drop_c` sur R4, l'arme d'un bot tué d'une balle se couche à 35 cm de son corps et celle d'un bot tué par une explosion à 62 cm, posées sur le sol. Le joueur posé sur l'arme avec une réserve vide la prend en 0,06 s, sa réserve revient à 120 et l'arme au sol disparaît. Dans le film `film_dock_c29`, les armes lâchées se voient couchées près des corps, et la réserve du joueur passe de 88 à 120 quand il marche sur l'une d'elles.

La chute avance par pas d'au plus 1/30 s, jusqu'à 0,5 s par image, depuis le cycle 30. Un pas plafonné à 0,05 s ralentissait la chute pendant une image longue, et dans la sonde, où chaque capture fait une image longue, l'arme n'était pas encore posée 1,3 s après sa naissance. Dans la sonde `C30_drop`, elle est posée 0,94 s au plus après sa naissance, à 0,5 cm du sol, après une chute de 120 cm. À 60 images par seconde, rien ne change.

### Arme d'un autre personnage devant l'œil

Un allié qui se tourne à côté du joueur fait passer son arme par la caméra. Dans le film `film_dock_q` à 105,9 s, le canon puis la crosse et le boîtier d'un AK entraient par la gauche et couvraient toute l'image pendant cinq images. Depuis le cycle 35 de la boucle d'amélioration, à chaque image, le personnage qui tient la vue d'un joueur mesure la distance de son œil à la boîte du maillage à la troisième personne de chaque arme des autres personnages, prise dans le repère de l'arme, une boîte longue et mince qui suit l'arme là où la boîte du monde autour d'un fusil penché est à moitié vide. À moins de 30 cm, l'arme et ce qui y est monté sortent de la passe principale et de la passe de profondeur du rendu, leur ombre restant, jusqu'à ce qu'elle soit à plus de 40 cm (`UpdateNearWeapons` de `AShooterCharacter`). Sortie de la seule passe principale, l'arme restait dans la passe de profondeur, que le moteur garde par défaut, et le film `film_dock_r` montrait à sa place un canon tout noir en travers du coin bas gauche de l'image pendant 0,3 s, le décor derrière lui caché et rien d'éclairé. Elles reviennent aussi quand le joueur meurt ou quitte la partie. Seule la vue de ce joueur change, et la visibilité des armes reste au code qui les range. `SF_NEARGUN_HIDE=0` garde l'arme dessinée tout en la mesurant. Le journal du joueur automatique compte les images où une arme est à moins de 30 cm (`near_gun`) et ses arrivées, chacune avec sa distance. Sur trois matchs de 4 min du profil bon, cela arrive une fois par match à Dockside, pendant 6 et 9 images, et jamais à Varnovo. Dans le film `film_dock_s`, quatre arrivées regardées image par image ne montrent ni arme en travers de l'image ni silhouette noire. À 149 s, un allié passe tout près devant le joueur, son arme n'est plus dessinée pendant les trois images où elle est à moins de 30 cm, et seul son visage reste près de la caméra.

Depuis le cycle 39, le corps d'un autre personnage suit une règle voisine. Dans la revue `rev43_1` à 80,8 s, l'image était un flou gris vert sans rien de la carte, la caméra dans le dos d'un personnage collé au joueur. À chaque image, pour chaque autre personnage dont la sphère du maillage passe à moins de 20 cm de l'œil, la distance de l'œil au point le plus proche de ses formes physiques est mesurée (`GetClosestPointOnPhysicsAsset`). À moins de 20 cm, le corps et ce qui appartient à ce personnage sortent des passes principale et de profondeur, et ils reviennent au delà de 30 cm, à la mort du joueur ou quand il quitte la partie (`UpdateNearBodies` de `AShooterCharacter`). `SF_NEARBODY_HIDE=0` garde le corps dessiné tout en le mesurant, et le journal du joueur automatique note chaque arrivée avec sa distance (`near_body`). Le cas est rare. Aucun des trois matchs de vérification ni le film `film_town_k` n'en compte, et la règle n'a donc pas encore été vue agir à l'image.

### Deux pièges rencontrés

Dans l'espace du maillage du fusil, le canon suivant +Y, l'axe +X est la gauche de l'arme et non sa droite. Les deux armes, dessinées avec la droite en +X, sont sorties en miroir, la fenêtre d'éjection à gauche. Les pièces sont maintenant retournées en X dans Blender avant leur dépliage, les sockets d'éjection sont en X négatif.

Un paramètre de texture d'un matériau sans texture par défaut empêche le matériau de compiler, et le moteur dessine alors son matériau par défaut, blanc. `M_SF_WeaponAtlas` a les textures du fusil à pompe par défaut.

Un projectile bloque les autres projectiles. Les huit plombs d'un tir, nés au même point au même instant, se bloquaient dès leur premier mouvement et restaient sur place. Pendant les premières séries, les bots armés du fusil à pompe ont tiré 102 puis 152 fois sans tuer personne, et le renfort des dégâts n'y changeait rien. Le nombre de projectiles du dernier tir, lu par la sonde, a montré que les huit naissaient bien. Les plombs d'un même tir s'ignorent maintenant (`IgnoreSiblings` de `AShooterProjectile`).

### Vérification en jeu

| Mesure | Résultat |
|---|---|
| Planche de chaque arme, hanche, visée avec et sans accessoires, rechargement, inspection | 4 contrôles sur 4, poignée refusée sur le fusil à pompe, viseur et silencieux montés sur les deux |
| Pompe, sonde `motion` | recule de 9,0 cm de 0,10 à 0,32 s après le tir, revenue à 0,57 s, la main gauche avec elle |
| Chargement du fusil à pompe | une cartouche à la fois, 0,5 s chacune, main de la fenêtre à la poche (23 cm plus bas) et retour, cartouche visible dans la main, un tir arrête le rechargement |
| Douilles | cartouches rouges et douilles de 5,56 jetées à droite à 2,3 à 2,7 m/s, couchées au sol, jamais dessous |
| Rechargement de la mitrailleuse | couvercle et hausse ouverts en 0,5 s, boîte descendue de 34,5 cm de 1,19 à 1,55 s et remontée de 1,95 à 2,25 s, couvercle refermé de 3,45 à 3,8 s, 4,23 s avec des balles |
| Bots, match de 5 minutes sur Varnovo, 11 bots, partie `botweapons` | fusil à pompe 9 éliminations à 7,4 m en médiane, mitrailleuse 29 à 13,1 m, fusil d'assaut 26 à 14,2 m, SMG 12 à 7,8 m |
| Rechargement à vide commencé en visée, sonde `motion` étape `adsreload`, 10 images par cas | fusil, mitrailleuse, SMG et AKS-74 aux modes 0, 1 et 2 et depuis la hanche, au mode 1 la visée reste (65 et 55,9 degrés) et l'arme descend à droite avec la main au chargeur, plus de crosse ni de manche devant l'œil |
| Marche droit sur un mur depuis 150 cm, sonde `motion` étape `airpose` cas `wall`, 14 images à 0,15 s | fusil et mitrailleuse en bas à droite jusqu'au mur, l'avant caché par le mur, sans pivot (avant la correction, l'arme pivotait vers le haut et en travers de l'écran à moins de 40 cm) |
| Viseur à point rouge en visée, planche `weaponsheet` avant et après, puis sonde `motion` étape `airpose` cas `adsfire`, 14 images à 0,08 s en tir continu et pas chassé | mitrailleuse, fusil à pompe, AK-47 et MP7, la fenêtre entière au dessus d'un corps sombre et mat, le guidon de l'arme au travers, un point rouge de 10 pixels environ qui suit le recul sans s'étaler, la flamme de bouche visible dans la fenêtre, le garde main de la mitrailleuse sans ondulation |
| Rechargement par le clip, sonde `motion` étape `adsreload`, 30 images par cas, puis film `film_dock_rl` regardé toutes les 0,1 s | chargeur du fusil pris à 17 ou 18 % du rechargement, rendu entre 39 et 46 %, tenu par le bas (avant, pris à 19 % à 24 cm de la main), main gauche sous l'écran pendant le trajet, plus de bras en travers de l'écran dans le film |
