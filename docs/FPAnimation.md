# Animations à la première personne — Strike Force

Ce document décrit le système d'animation des bras à la première personne (Lot 8) :

- les animations disponibles et celles qui sont utilisées ;
- l'architecture : qui fait quoi entre l'Anim Blueprint des armes, la couche d'animation et le composant de ressenti ;
- les réglages, et comment ajouter une arme ;
- les animations qui manquent encore ;
- les tests effectués.

## 1. Inventaire des animations

Le projet ne contient **aucune animation à la première personne**. Il n'a que les animations du mannequin Manny, faites pour la vue à la troisième personne, sur le squelette `SK_Mannequin`. Ce squelette est le même que celui des bras FPS (`SKM_Manny_Simple`) : aucun retargeting n'est nécessaire.

| Famille | Fusil | Pistolet | Utilisée en vue FPS |
|---|---|---|---|
| Idle visée (`MF_*_Idle_ADS`), 8 à 9 s avec respiration | oui | oui | **Oui** : respiration au repos |
| Marche, 8 directions (`MF_*_Walk_*`), environ 300 cm/s | oui | oui | **Oui** : locomotion |
| Jog, 8 directions (`MF_*_Jog_*`), environ 600 cm/s | oui | oui | **Oui** : course et sprint |
| Saut : départ, boucle en l'air | oui | oui | **Oui** |
| Saut : apex, réception (`Fall_Land`) | oui | non | Non : la récupération additive suffit |
| Récupération d'atterrissage additive (`*_Jump_RecoveryAdditive`) | oui | oui | **Oui**, telle quelle |
| Rechargement, tir à vide, tir | oui | oui | Oui, depuis le Lot 5, sans changement |
| Prise en main (`MM_*_Equip`) | oui | oui | Non : faite pour la troisième personne, elle tire l'arme d'un holster dans le dos |
| Visée (aim offsets `AO_*`) | oui | oui | Déjà utilisée par `ABP_TP_*` |
| Sprint | **non** | **non** | — |
| Animations FPS dédiées | **non** | **non** | — |

Les vitesses ont été mesurées à partir du déplacement de la racine des clips. La marche capturée avance à environ 300 cm/s et le jog à environ 600 cm/s, la vitesse de course du jeu : le rythme des pas correspond donc à la capture réelle.

## 2. Ce que fait le template, et pourquoi il fallait une couche

Les bras FPS utilisent `ABP_FP_Weapon` (fusil) ou `ABP_FP_Pistol` (pistolet). Ces Anim Blueprints du template :

1. recopient la pose du corps à la troisième personne (`Copy Pose From Mesh`) ;
2. jouent les montages du slot `Arms` (tir, rechargement, tir à vide) ;
3. passent par le Control Rig `Ctrl_HandAdjusment`, qui place les mains et l'arme dans la vue.

Le corps à la troisième personne (`ABP_TP_Rifle`) tient l'arme avec une pose de visée fixe pour le haut du corps. Une mesure en jeu l'a confirmé : même quand le corps joue un jog, la main et l'arme des bras FPS ne bougent pas de 0,1 mm. Tout le mouvement visible venait du composant procédural `ShooterWeaponFeelComponent`.

## 3. Architecture

```
Personnage (mouvement, entrées, sprint, visée)        -> lus, jamais modifiés
        |
Bras FPS (SKM_Manny_Simple)
  1. ABP_FP_Weapon / ABP_FP_Pistol   : tenue de l'arme, Control Rig, montages (tir, rechargement)
  2. ABP_FP_ArmsLayer (post-process) : locomotion, sprint, saut  <- Data Asset de l'arme
        |
ShooterWeaponFeelComponent          : recul visuel, retard de visée, alignement ADS, prise en main
        |
Caméra (attachée à l'os head des bras, stable)
```

| Élément | Rôle |
|---|---|
| `UShooterFPArmsAnimInstance` (C++, `Variant_Shooter/Animation`) | Instance d'animation des bras installée en **post-process** sur le mesh FPS. Elle reçoit la pose finale d'`ABP_FP_Weapon` et lui ajoute la locomotion. Elle lit le personnage sur le thread de jeu ; tout le calcul se fait sur le thread d'animation (proxy). |
| `ABP_FP_ArmsLayer` | Anim Blueprint de cette classe. Son graphe est *Input Pose → Output Pose* : le nœud *Input Pose* est ce qui reçoit la pose de l'ABP de l'arme. Le travail est fait en C++. Assigné dans `BP_ShooterCharacter` (`First Person Arms Anim Class`). |
| `UShooterFPAnimSet` (Data Asset) | Animations et réglages d'une arme : `DA_FP_Rifle`, `DA_FP_Pistol`. Assigné dans le Blueprint de l'arme (`First Person Anim Set`). |
| `BS_FP_Rifle_Locomotion`, `BS_FP_Pistol_Locomotion` | Blend Spaces 2D additifs : direction (-180° à 180°) × vitesse (0 à 600 cm/s), 23 échantillons : idle, marche et jog dans 8 directions. |
| `A_FP_<Arme>_*_Add` | Copies additives des clips Manny (les originaux ne sont pas modifiés). Espace local, référence = première image du clip : seul le mouvement est gardé, pas la posture du corps. |
| `ShooterWeaponFeelComponent` | Inchangé pour le recul, le retard de la vue, l'alignement en visée et la prise en main. Avec un Anim Set, il coupe son balancement de pas, sa respiration et sa pose de sprint procédurale : l'animation les remplace. Sans Anim Set, il reprend son ancien comportement. |

### Machine à états des bras

| État | Entrée | Animation |
|---|---|---|
| **Au sol** | Au sol | Blend Space de locomotion, au rythme de la vitesse au sol |
| **Départ du saut** | Quitte le sol avec une vitesse verticale > 50 cm/s | `JumpStart`, qui se fond dans la boucle en l'air |
| **En l'air** | Après le départ, ou chute depuis un rebord | Boucle `AirLoop` |
| **Réception** | Retour au sol | `Land`, plus forte selon la vitesse de chute, estompée avant sa fin |

Les transitions sont toujours fondues : en 0,15 s pour l'air, avec un fondu d'entrée et de sortie pour la réception. Aucune animation ne bloque les commandes : la couche ne fait que lire le personnage.

### Les choix qui comptent

- **Les yeux mènent.** Toutes les animations bougent le haut du corps, tête comprise. Puis tout le haut du corps est recalé rigidement pour remettre la tête, qui porte la caméra, à sa place. Les mains gardent leur mouvement **par rapport aux yeux**, tel que la capture l'a enregistré, et la vue ne tremble jamais. Écart de caméra mesuré en marche, course et sprint : 0,00 cm.
- **Échelle FPS.** Les clips Manny sont des animations à la troisième personne : le coureur tourne le torse de ±35° à chaque foulée en gardant le regard droit. Leur mouvement est conservé avec un poids qui baisse avec la vitesse :
  - 100 % à l'arrêt (respiration) ;
  - 30 % en marche ;
  - 13 % en course ;
  - 20 % en sprint ;
  - 4 % en visée.

  La torsion du torse n'est gardée qu'à 20 % (`Torso Weight`).
- **Main gauche verrouillée.** Après l'animation, la main gauche est replacée par IK à deux os à l'endroit exact où l'ABP de l'arme la mettait par rapport à la main droite. Ce placement vaut aussi pendant un rechargement, où elle part chercher le chargeur. Écart mesuré : moins de 0,1 mm au repos, 0,2 mm en sprint.
- **Pose de sprint par IK.** L'arme est tournée autour d'un pivot réglable (près de la hausse pour le fusil, à la poignée pour le pistolet), puis abaissée. Les deux bras la suivent par IK : les coudes plient, les mains restent sur l'arme. Un ressort donne à l'arme un léger dépassement à l'entrée et à la sortie du sprint, puis la stabilise.
- **Visée prioritaire.** Dès l'appui sur la visée, la pose de sprint s'efface en 0,05 s. Sans cela, l'ABP de l'arme, qui vise un point de la scène pendant la visée, partait d'une arme pointée vers le sol, et le corps entier pivotait (mesuré : jusqu'à 1 m de déplacement).

## 4. Réglages (Data Asset de l'arme)

| Groupe | Réglages |
|---|---|
| Locomotion | `Locomotion` (Blend Space), `Locomotion Max Speed`, `Idle Weight`, `Walk Weight`, `Walk Speed`, `Run Weight`, `Aim Locomotion Weight`, `Torso Weight`, `Direction Smoothing`, `Speed Smoothing` |
| Sprint | `Sprint Locomotion Weight`, `Sprint Weapon Offset`, `Sprint Pivot`, `Sprint Weapon Rotation`, `Sprint Pose Stiffness`, `Sprint Pose Damping`, `Sprint Pose Aim Clear Time` |
| Saut | `Jump Start`, `Air Loop`, `Land`, `Air Weight`, `Air Blend Time`, `Full Landing Speed`, `Land Weight`, `Land Play Rate` |
| Bras gauche (Lot 8.1) | `Support Elbow Direction`, `Support Elbow Weight`, `Support Arm Clearance` |
| Glissade (Lot 10) | `Slide Weapon Offset`, `Slide Pivot`, `Slide Weapon Rotation`, `Slide Procedural Weight`, `Slide Animation`, `Slide Animation Weight`, `Slide Pose Stiffness`, `Slide Pose Damping` |
| Caméra | `Camera Follow` : part du mouvement de tête des animations gardée par la caméra (0 par défaut) |

Valeurs propres au pistolet : marche 0,25, course 0,10 et sprint 0,15, car le jog pistolet balance davantage le bras armé. Sa pose de sprint pivote à la poignée.

**Modifier un réglage** : ouvrir `Content/Variant_Shooter/Anims/FirstPerson/<Arme>/DA_FP_<Arme>`, changer la valeur, enregistrer. Le changement se voit en jeu au lancement suivant (*Play*).

**Régénérer les assets** : `Tools/AssetSetup/create_fp_animations.py`, après compilation du C++. Le script peut être relancé : il met à jour les assets existants. Attention, il remet les valeurs qu'il fixe lui-même (poses de sprint, poids du pistolet).

## 4 bis. Lot 8.1 : bras gauche et saut

### Bras gauche « transparent »

**Cause.** Le matériau du mannequin (`M_Mannequin`) découpe, sur les primitives à la première personne, tout ce qui passe près de la caméra. Il utilise pour cela le paramètre `Head Cutout` (16,4 cm) et la fonction `CameraDepthFade`, en mode *Masked*. Le but est de cacher l'intérieur de la tête, où se trouve la caméra.

La tenue du template place le coude gauche haut et vers l'intérieur. L'axe du bras supérieur passe alors à 17 cm de l'œil et sa surface, environ 5 cm plus près encore, dans la zone découpée. On voyait la coque ouverte, et le décor au travers. Pendant le rechargement pistolet, l'avant-bras passait même à 2 cm de l'œil.

**Correction** (dans la couche, sans toucher au matériau ni masquer quoi que ce soit) :

- **Coude d'appui** : tant que la main gauche tient l'arme, le coude est orienté vers le bas et l'extérieur, sous le garde-main (`Support Elbow Direction`).
- **Rechargement** : quand la main quitte l'arme pour le chargeur, le coude suit de nouveau l'animation de rechargement. Il revient progressivement à mesure que la main retrouve sa prise.
- **Dégagement** (`Support Arm Clearance`, 24 cm sur l'axe des os) :
  - si le bras supérieur s'approche trop de l'œil, la clavicule abaisse et recule l'épaule, le coude est repris vers le bas, puis la main est replacée sur l'arme ;
  - si c'est l'avant-bras d'une main libre (rechargement), la main garde ses distances avec le visage ;
  - une main qui tient l'arme n'est jamais déplacée.

### Saut flottant

La physique est dans le composant de mouvement du joueur, `ShooterCharacterMovementComponent`. Les bots, la gravité du monde et les autres personnages ne changent pas.

| Paramètre | Avant | Après |
|---|---|---|
| `JumpZVelocity` | 420 cm/s | 380 cm/s |
| `Standing Jump Z Velocity` (Lot 10.1) : saut **à l'arrêt complet au sol** (moins de 20 cm/s, `Standing Jump Max Speed`) | — | 397 cm/s : 55,0 cm mesurés au lieu de 50,4 |
| `GravityScale` | 1,0 (980 cm/s²) | 1,45 (1 421 cm/s²) |
| Gravité une fois le sommet atteint ou en chute (`Falling Gravity Multiplier`, sous 60 cm/s de vitesse verticale) | ×1 | ×1,7 (2 416 cm/s²) |
| `AirControl` (`Jump Air Control` du personnage) | 0,5 | 0,35 |
| `Air Blend Time` (bras) | 0,15 s | 0,1 s |
| `Land Play Rate` (bras) | 1 | 1,4 |

S'y ajoute un léger enfoncement de la caméra à l'atterrissage : jusqu'à 2,5 cm et 1,2°, selon la vitesse de chute, en retour élastique d'environ 0,25 s, et réduit de moitié en visée.

## 4 ter. Lot 8.2 : rechargement du pistolet à la première personne

### Ressources disponibles

Le projet ne contient aucune animation de rechargement faite pour la vue FPS. Seule `MM_Pistol_Reload` existe : du Manny à la troisième personne, en 2 s. Les autres projets Unreal du PC sont vides, et le moteur n'en fournit pas d'autre.

En vue FPS, cette animation fait passer l'épaule et l'avant-bras gauches en haut à gauche de l'écran.

Le pistolet du template (`SKM_Pistol`) a de vrais os `Magazine` et `Slide`. Le chargeur est court : 6,7 cm de géométrie, logés dans le bas de la poignée.

### Méthode : une animation keyframée sur le squelette du jeu

`Tools/AssetSetup/create_fp_pistol_reload.py` crée deux séquences d'animation ordinaires. On peut les ouvrir, les prévisualiser et les retoucher dans Unreal, par exemple dans Sequencer avec un Control Rig.

| Asset | Contenu |
|---|---|
| `A_FP_Pistol_Reload` (SK_Mannequin, 2 s, 30 i/s) | Les bras. La première et la dernière image sont la tenue du pistolet capturée en jeu. |
| `A_FP_Pistol_Reload_Weapon` (SK_Pistol) | Le chargeur sort, tombe et disparaît sous l'écran. Le nouveau chargeur apparaît dans la main gauche quand elle est à la ceinture, hors champ, puis entre dans la poignée. |

L'animation est construite comme un animateur pose ses clés :

- **Le pistolet** est posé dans la vue : il est déplacé et tourné autour de sa poignée.
- **La main gauche** est posée par rapport au pistolet quand elle le touche (poignée, chargeur), et dans la vue quand elle est libre (ceinture, sous l'écran).
- **Le coude gauche** a une direction par clé.
- **Les doigts** passent par la tenue du jeu et par deux poses de main tirées de la capture `MM_Pistol_Reload` : main ouverte et main qui tient le chargeur. Le pouce droit presse l'arrêtoir de chargeur.
- **Les bras** sont résolus en IK, et la torsion de l'avant-bras est répartie sur les os de torsion.

Le timing des phases reprend celui de la capture Manny.

La pose de départ (`data/fp_pistol_reload_source.json`) est la tenue capturée en jeu : pose des os, caméra, socket de l'arme, os du pistolet.

**Prévisualisation sans Unreal :**

```
python Tools/AssetSetup/create_fp_pistol_reload.py --preview sheet.png
```

Cette commande produit une planche vue par la caméra FPS, avec ces contrôles :

- distance des bras à l'œil ;
- bras dans le centre de l'écran ;
- portée de l'IK.

| Temps | Geste |
|---|---|
| 0 – 0,2 s | Le pistolet monte un peu, se tourne vers l'intérieur, canon relevé, et le pouce droit presse l'arrêtoir. La main gauche quitte la poignée. |
| 0,2 – 0,5 s | Le chargeur glisse hors de la poignée, puis tombe. La main gauche descend sous l'écran, vers la ceinture. |
| 0,54 s | La main gauche saisit le chargeur neuf, hors champ. |
| 0,54 – 0,92 s | La main remonte par le bas-gauche, chargeur dans l'axe du puits. |
| 0,92 – 1,16 s | Insertion, puis claque de la paume : le pistolet cède un peu. |
| 1,22 – 1,7 s | La main gauche revient à la poignée, le pistolet revient en position de tir avec un léger dépassement. |
| 1,7 – 2 s | Tenue. |

Les trois sons de rechargement du pistolet sont recalés sur ces instants : 0,21 s, 1,14 s et 1,19 s.

**Pas de culasse tirée par-dessus.** Cette manipulation fait traverser l'écran par l'avant-bras gauche : le premier essai, en aperçu, l'a montré, et le brief l'interdit.

### Lecture en jeu

| Élément | Rôle |
|---|---|
| `DA_FP_Pistol` → `Reload`, `Reload View`, `Reload Blend Time` | L'animation des bras, la caméra pour laquelle elle a été faite, et un fondu de 0,12 s. |
| `ABP_FP_ArmsLayer` (`UShooterFPArmsAnimInstance`) | Joue l'animation à la progression du rechargement de l'arme. |
| `BP_ShooterWeapon_Pistol` → `Reload Weapon Animation` | Animation du pistolet, calée chaque image sur la même progression. `Reload Animation` (MM_Pistol_Reload) est vidée. |
| `ShooterWeaponFeelComponent` | En visée, relâche l'alignement des organes de visée pendant ce rechargement, puis le rétablit à 97 % de la progression. Le zoom reste. |

La couche joue le mouvement par rapport à la vue, comme la pose de sprint :

- la main droite bouge dans la vue comme dans la vue de l'animation, à partir de sa position du moment (visée, pas, regard haut ou bas) ;
- la main gauche prend sa place par rapport à la main droite ;
- les coudes vont vers ceux de l'animation ;
- les doigts et les os de torsion sont copiés.

**Interruptions.** Le sprint et le changement d'arme annulent le rechargement. Les munitions ne bougent pas. Les bras repartent en fondu depuis la dernière pose jouée, et le pistolet revient au repos, chargeur en place.

Deux corrections de synchronisation ont été nécessaires :

- **Le pistolet** joue son animation à la progression du rechargement, et non à sa propre horloge.
- **Les entrées de la couche** sont transmises au thread d'animation dès leur lecture. Avant, elles l'étaient une image plus tard, et le chargeur s'écartait de la main de 1,5 cm.

**Le fusil n'est pas modifié.** Il garde `MM_Rifle_Reload` dans le slot `Arms` et la remise en vue du Lot 5. Son Data Asset n'a pas de `Reload`.

### Tests (Lot 8.2)

En jeu, en 1920 × 1080, avec de vraies touches. Chaque phase a été vérifiée à l'image, au ralenti (`slomo 0.25`), avec une capture tous les 5 % du rechargement : à l'arrêt, en visée, regard à −40° et à +40°.

| Cas | Résultat |
|---|---|
| À l'arrêt | Chargeur rempli. Bras gauche à 24,6 cm de l'œil au plus près. Aucun point des bras dans le centre de l'écran. Arme revenue à sa place, à 0,3 cm près (la respiration seule fait 1,6 cm). |
| En marchant | Rempli, 24,7 cm, centre libre |
| En visée | L'arme quitte la ligne de mire (jusqu'à 14,8 cm), puis revient alignée à 0,01 cm près. Bras à 23,3 cm de l'œil au plus près, quand la main est à la ceinture, hors champ. |
| Après un sprint | Rempli, 24,7 cm, centre libre |
| Interrompu par un sprint | Annulé, munitions inchangées, bras revenus en 0,3 s, chargeur en place. Le rechargement suivant aboutit. |
| Changement d'arme pendant le rechargement | Munitions inchangées, chargeur en place. Le rechargement suivant aboutit. |
| Chargeur neuf dans la main | 6,7 à 7,0 cm de la main sur 250 images (7,0 cm prévus) |
| Fusil | Rechargement inchangé ; la couche de rechargement reste à 0 |

### Limites

- **Animation keyframée.** C'est une animation keyframée faite ici, sans référence vidéo ni capture de mouvement. Le timing et les poses de doigts viennent de la capture Manny, mais elle n'a pas la qualité d'une capture de mouvement ou d'un animateur FPS professionnel.
- **Chargeur peu visible.** Celui du pistolet du template est court et noir, comme les gants : sa chute et son insertion sont brèves et en partie couvertes par les mains. Un pistolet avec un vrai chargeur long rendrait le geste bien plus lisible.
- **Un seul rechargement**, qu'il reste des balles ou non : pas de version « à vide » avec culasse bloquée.

## 4 quater. Lot 10 : glissade et cadence des pas

### Glissade : pose procédurale

Ni Manny ni Lyra n'ont d'animation de glissade, et aucune n'a été achetée. La glissade est donc une **pose procédurale**, du même type que la pose de sprint. Elle est lisible, mais **ce n'est pas une animation professionnelle**.

- **La pose** : l'arme est abaissée, ramenée vers soi et inclinée autour d'un pivot, puis les deux bras la suivent par IK. Elle s'applique après la pose de sprint et en prend le relais. Un ressort (`Slide Pose Stiffness` 200, `Slide Pose Damping` 24) donne une entrée et une sortie souples.
- **La locomotion** : elle s'efface pendant la glissade, car les pieds ne font plus de pas.
- **La vue** : elle descend de 25 cm, davantage sous un plafond. Tout le haut du corps des bras descend avec elle : la position des bras par rapport à l'œil ne change pas.

| Arme | Décalage | Pivot | Rotation (tangage, lacet, roulis) |
|---|---|---|---|
| Fusil | (−1 ; 1 ; −7) cm | (14 ; 0 ; 6) cm | −9°, −7°, −18° |
| Pistolet | (−4 ; 0,5 ; −5) cm | (6 ; 0 ; 4) cm | −7°, −5°, −15° |

Le fusil n'est ramené que de 1 cm : avec 3 cm et un roulis de −20°, le haut du bras gauche passait à 21,4 cm de l'œil, sous le seuil de 22 cm du Lot 8.1. Ces valeurs sont écrites par `Tools/AssetSetup/setup_slide_pose.py`.

**Pour une vraie animation plus tard** : un clip additif fait comme ceux de la locomotion, placé dans `Slide Animation` de l'Anim Set de l'arme. Il est lu en boucle pendant la glissade avec le poids `Slide Animation Weight`. Mettre ensuite `Slide Procedural Weight` à 0 pour retirer la pose. Le code n'a pas à changer.

### Cadence des pas : un cycle commun

Avant le Lot 10, les pas du joueur venaient des notifies des clips, lus de plus en plus vite avec la vitesse : 2,53 pas/s en marche, 3,79 en course et 5,72 en sprint. Désormais :

- **Un cycle de pas unique** (`StepPhase`) avance au rythme réglé dans `UStrikeForceFootstepComponent` : 1,3 pas/s à 300 cm/s, 1,65 à 600 cm/s, 1,85 à la vitesse de sprint (875 cm/s depuis le Lot 10.1), interpolé entre ces vitesses. Chaque nombre entier franchi est un appui, alternativement gauche et droite.
- **Les clips suivent ce cycle.** Les notifies `Footstep` de chaque échantillon du Blend Space servent de repères : chaque clip est lu à l'instant correspondant à la phase. Tous les échantillons mélangés restent donc calés sur les mêmes appuis.
- **Le cycle s'arrête** en l'air, pendant une glissade et à l'arrêt.
- **Le mouvement de caméra du sprint** suit aussi ce cycle (`Sprint Step Frequency` a été supprimé).
- **Les sons de pas ont leur propre horloge depuis le Lot 10.1** (`SoundStepPhase`), plus rapide : 1,9 / 2,7 / 3,8 pas/s. Elle avance seulement quand le cycle des bras avance (au sol, en mouvement, hors glissade). Le cycle des bras garde exactement sa cadence : 1,283 / 1,632 / 1,835 appuis/s mesurés avant et 1,283 / 1,632 / 1,835 après. Le son ne tombe donc plus sur chaque appui visible des bras ; voir `Docs/Audio.md`, section 9 quater.

**Conséquence visible** : les clips de marche et de jog capturés sont lus plus lentement qu'à l'origine. Par exemple, le jog de Manny fait environ 3,4 pas/s et il est maintenant lu à 1,65 pas/s en course. Le balancement des bras est donc plus ample et plus lent qu'avant. Les nouvelles cadences ont été mesurées ; le ressenti visuel est à juger en jeu.

**Bots** : ils ne sont pas modifiés. Leurs pas viennent des notifies de leur animation à la troisième personne, la seule visible pour eux, d'où environ 3,4 pas/s à 600 cm/s. Ralentir leurs sons sans ralentir leur animation désynchroniserait les pieds et les pas.

### Tests (Lot 10)

Distance la plus courte entre l'œil et un os de bras (haut du bras ou avant-bras, gauche et droit). La découpe de tête du matériau est à 16,4 cm.

| Situation | Fusil | Pistolet | Main gauche sur l'arme |
|---|---|---|---|
| Repos | 23,5 cm | 22,8 cm | référence |
| Sprint | 23,6 cm | 22,0 cm | 0,01 cm |
| Glissade | 23,6 cm | 22,5 cm | 0,02 cm au plus |
| Marche accroupie sous un plafond (vue −74 cm) | 22,7 cm | 22,5 cm | 0,24 cm au plus |
| Visée après la glissade | visée active | visée active | — |

## 5. Ajouter une arme (SMG, sniper)

1. Choisir des animations : celles du fusil conviennent au SMG ; le sniper peut partir de celles du fusil avec des poids plus faibles.
2. Ajouter une entrée dans `WEAPONS` du script `create_fp_animations.py`, puis le relancer. Il crée les additifs, le Blend Space et le Data Asset, et l'assigne au Blueprint de l'arme.
3. Régler la pose de sprint dans le Data Asset.

Le code n'a pas à changer.

## 6. Ce qui manque encore

Ces animations sont à créer ou à acquérir. Rien n'a été inventé à leur place.

| Manque | Solution provisoire actuelle | Ce qu'il faudrait |
|---|---|---|
| **Sprint à la première personne** | Pose réglée en données (IK des deux bras), plus le cycle de jog capturé, calé depuis le Lot 10 sur la cadence des pas (1,85 pas/s). Lisible, mais ce n'est pas une animation de sprint. | Boucle de sprint FPS par arme à 1,85 pas/s, arme basse, avec entrée et sortie d'environ 0,2 s. Elle prendrait la place de la pose dans le Data Asset (nouvel échantillon de Blend Space ou nouvel état). |
| **Glissade FPS** (Lot 10) | Pose procédurale par arme (section 4 quater) | Clip additif de glissade par arme → `Slide Animation` ; à la troisième personne, une glissade pour le corps |
| **Animations FPS de locomotion** | Mouvement capturé à la troisième personne, mis à l'échelle | Idle, marche et course faits pour la vue FPS (amplitude, cadrage) |
| **Saut et réception FPS** | Clips à la troisième personne, à 40 % et 30 % | Départ, boucle et réception faits pour la vue FPS |
| **Prise en main et changement d'arme** | Montée procédurale du Lot 5 (l'arme remonte depuis le bas) | Montages *Equip* et *Holster* FPS → `Equip Montage` de l'arme |
| **Rechargement FPS du fusil** | Clip à la troisième personne recadré dans la vue (Lot 5) | Animation FPS avec chargeur détaché, comme le pistolet (section 4 ter) |
| **Rechargement FPS du pistolet** | **Lot 8.2** : animation keyframée pour la vue FPS (section 4 ter) | Capture de mouvement ou animation professionnelle, avec une version à vide |

## 7. Tests effectués

Les tests ont été faits en `-game`, en 1920 × 1080, avec de vraies touches et de vrais clics envoyés par Windows. Les mesures sont prises image par image. Les valeurs ci-dessous sont des amplitudes crête à crête de l'arme dans le repère de la caméra.

| Situation | Arme (position / rotation) | Caméra | Main gauche |
|---|---|---|---|
| Repos, fusil | 0,8 cm / 1,3° (respiration) | immobile | fixe |
| Marche (300 cm/s) | 2,8 cm / 2,7° | immobile | fixe |
| Course (600 cm/s) | 3,3 cm / 5,0° | immobile | fixe |
| Sprint (900 cm/s), pose comprise | 4,6 cm / 8,4° autour de la pose | immobile | 0,2 mm |
| Visée en mouvement | 0,0 cm / 0,1° | immobile | — |
| En l'air | 3,0 cm / 4,7° | immobile | fixe |
| Pistolet en course / en sprint | 3,5 cm / 3,6° ; 5,3 cm / 5,3° | immobile | fixe |

Fréquence d'images : 105 à 120 FPS sans bots. Avec 3 bots, 113,6 FPS de moyenne contre 116,5 au Lot 7.

## 8. Lot 11 : animations de vue (SMG, SR96)

Les deux nouvelles armes utilisent des animations FPS complètes, venues de packs et retargetées sur le mannequin. Elles sont lues par une branche séparée de `UShooterFPArmsAnimInstance`, active quand le Data Asset de l'arme renseigne `View Idle`. Le fusil et le pistolet ne passent pas par cette branche.

- Tout le corps des bras est placé tel qu'il est par rapport à la caméra de l'animation (`View Camera`). Seule la tête reste où le template la met, car elle porte la caméra.
- Le dégagement des bras du Lot 8.1 (24 cm) s'applique : les mains, et donc l'arme, ne bougent pas.
- La pose de glissade, le saut (petit mouvement procédural) et la descente de la vue s'appliquent aussi.

Détails, mesures et limites : `Docs/LOT11_IMPLEMENTATION_REPORT.md`, section 3. Retargeting : `Tools/AssetSetup/retarget_lot11_weapons.py`.


## Lot 18

- **Correction de visée des armes animées par leur pack** (`Aim View Correction`, dans les `Feel Settings` de l'arme). Quand `Align Sights When Aiming` est désactivé, c'est l'animation du pack qui pose l'arme devant l'œil. Ce réglage ajoute, pendant la visée, une petite rotation autour de l'œil qui ramène l'image de visée au centre de l'écran. Valeur du SMG : +0,95° de tangage, mesurée sur capture. Code : `UShooterWeaponFeelComponent::ApplyOffsets`.
- **Points de mire de l'AK47 et de l'AKS** : remesurés sur la géométrie (voir `Docs/WeaponSystem.md`, section 13).
- **Réactions aux impacts** : elles sont dessinées à la troisième personne par la couche `UShooterTPTraversalAnimInstance`, d'après `UShooterHitReactionComponent`. Les bras à la première personne ne réagissent pas : la visée du joueur n'est jamais déviée par un coup reçu. Le HUD affiche à la place la direction du tireur.

## Lot 20

### Erreur de l'Anim Blueprint des bras à chaque apparition

À chaque apparition du joueur, le journal recevait deux avertissements `Accessed None trying to read property CallFunc_GetController_ReturnValue` venant de `ABP_FP_Weapon`. La première arme est sortie pendant `BeginPlay`, donc avant que le joueur ne soit possédé par son contrôleur. Donner à ce moment la classe d'animation des bras déclenchait une première mise à jour de l'Anim Blueprint, qui lit le contrôleur sans vérifier qu'il existe.

L'Anim Blueprint n'est pas modifié. Le personnage attend d'avoir un contrôleur pour donner aux bras la classe d'animation de l'arme. `OnWeaponActivated` note que la classe est en attente quand il n'y a pas encore de contrôleur, et `NotifyControllerChanged` la donne un instant plus tard, dans la même image. Le maillage à la troisième personne reçoit sa classe tout de suite, comme avant. Vérification en jeu, sur les deux apparitions de la sonde `states`, le journal ne contient plus aucun avertissement de script (il y en avait deux par apparition).

### Lumière d'appoint des bras et de l'arme

Sous l'exposition fixe des cartes, une arme sombre tenue à l'ombre n'était plus qu'une forme noire. Le personnage du joueur porte maintenant une lumière faible (`Arms Fill Light`), attachée à la caméra, 60 cm en arrière, 70 cm à gauche et 80 cm au-dessus. Elle n'éclaire que le canal d'éclairage 1, que seuls les bras, l'arme à la première personne et ses pièces écoutent. Le décor n'en reçoit rien. Elle vaut 1,4 candela, soit un peu moins d'un lux sur l'arme, un huitième du soleil de la carte. Elle ne projette pas d'ombre et n'existe que dans la vue du joueur qui tient l'arme.

Le premier essai, une lumière de 1,2 candela placée à 30 cm, donnait plus que le soleil sur les bras et rendait l'arme grise et plate. La distance compte plus que l'intensité, il faut une source lointaine pour un éclairage égal sur toute l'arme. Le réglage se fait sur le composant, dans le Blueprint du personnage.

### États capturés

La partie `states` de la sonde `Tools/Tests/lot19_probe.py` capture la vue du joueur dans chaque état, depuis une vue de la carte avec une ligne droite dégagée. Elle note la vitesse, la hauteur de l'œil et le champ de vision à chaque capture.

| État | Vitesse | Hauteur de l'œil | Champ de vision |
|---|---|---|---|
| Immobile | 0 | 159 cm | 99° |
| Marche | 600 cm/s | 159 cm | 99° |
| Sprint | 875 cm/s | 159 cm | 107° |
| Glissade | 820 cm/s | 134 cm | 112° |
| Saut | 0 | 159 cm | 99° |
| Accroupi | 0 | 107 cm | 99° |
| Marche accroupie | 210 cm/s | 107 cm | 99° |
| Visée | 0 | 159 cm | 65° |
| Marche en visée | 390 cm/s | 159 cm | 65° |

Les images sont dans `Docs/LOT20_captures`, sous les noms `phase5_etats_deplacement.jpg`, `phase5_etats_arme.jpg` et `phase5_arme_sans_et_avec_appoint.jpg`.

## Lot 24

### Main gauche des rechargements joués par le clip à la troisième personne

Le fusil, l'AK-47, l'AKS-74 et la mitrailleuse n'ont pas de rechargement des bras. Le clip `MM_Rifle_Reload` y place la main gauche par rapport à la main droite. Pendant le trajet du chargeur, entre le moment où il est pris et celui où il revient sur l'arme, la couche de post traitement des bras (`UShooterFPArmsAnimInstance`) descend la main gauche sous le bord bas de l'écran dès qu'elle s'éloigne de plus de 18 cm de la place du chargeur, au lieu de la laisser balayer la gauche de l'écran. Le moment de la prise et du retour du chargeur est réglé dans l'arme. Le détail et les mesures sont dans `Docs/WeaponSystem.md`, section Main gauche et chargeur des rechargements joués par le clip.
