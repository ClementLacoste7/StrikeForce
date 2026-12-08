# Contrôles, sprint et paramètres — Strike Force

Ce document décrit le Lot 7 :

- les contrôles clavier, souris et manette ;
- le sprint ;
- le menu Paramètres et la sauvegarde des réglages ;
- le menu principal et le menu pause ;
- depuis le Lot 10 : la glissade tactique (§ 3 bis).

## 1. Contrôles par défaut

| Action | Clavier AZERTY | Clavier QWERTY | Manette | Modifiable |
|---|---|---|---|---|
| Avancer | Z | W | Stick gauche | Oui |
| Reculer | S | S | Stick gauche | Oui |
| Gauche | Q | A | Stick gauche | Oui |
| Droite | D | D | Stick gauche | Oui |
| Sauter | Espace | Espace | A / Croix | Oui |
| Sprint (maintenu) | Maj gauche | Maj gauche | Clic du stick gauche (une pression) | Oui (clavier) |
| Recharger | R | R | X / Carré | Oui (clavier) |
| Glissade (Lot 10, en sprint) | Ctrl gauche | Ctrl gauche | B / Rond | Oui (clavier) |
| Tirer | Clic gauche | Clic gauche | Gâchette droite, RB | Non |
| Viser (maintenu) | Clic droit | Clic droit | Gâchette gauche | Non |
| Arme 1 | 1 (`&`) | 1 | — | Non |
| Arme 2 | 2 (`é`) | 2 | — | Non |
| Arme suivante / précédente | Molette | Molette | Y / Triangle | Non |
| Regarder | Souris | Souris | Stick droit | — |
| Pause | Échap, P | Échap, P | Start | Non |

- **Flèches du clavier** : elles déplacent toujours le personnage, en plus des touches choisies.
- **P** : il ouvre aussi la pause. Il est utile dans l'éditeur, où Échap arrête la partie (PIE).
- **Maj gauche** : il servait à changer d'arme (`IA_SwapWeapon` dans `IMC_Weapons`). Il sert désormais au sprint ; on change d'arme avec 1, 2, la molette ou Y à la manette.

### AZERTY et QWERTY

Unreal nomme les touches de lettres d'après le caractère qu'elles tapent : sur un clavier AZERTY, la touche sous l'annulaire gauche s'appelle `Z`, sur un QWERTY `W`.

- **Premier lancement** : le jeu demande à Windows quelle lettre donne cette touche (code de position 0x11), et choisit ZQSD ou WASD en conséquence. Une disposition inconnue (Dvorak…) donne ZQSD.
- **Paramètres** : les boutons `ZQSD · AZERTY` et `WASD · QWERTY` changent les quatre touches de déplacement d'un coup.
- **Personnalisation** : chaque touche peut aussi être changée une par une.

## 2. Architecture

| Élément | Rôle |
|---|---|
| `UStrikeForceUserSettings` (`Source/StrikeForce/Settings`) | Paramètres du joueur : sensibilités, FOV, touches. Hérite de `UGameUserSettings`, déclarée dans `DefaultEngine.ini` (`GameUserSettingsClassName`). Valide chaque valeur et diffuse `OnSettingsChanged`. Sépare les valeurs en cours (prévisualisées) des valeurs enregistrées (voir § 4). |
| `UShooterCharacterMovementComponent` | Mouvement du joueur avec l'état de sprint (vitesse, accélération progressive, direction). Remplace le `CharacterMovementComponent` du seul `AShooterCharacter` ; les bots gardent celui d'origine. |
| `AShooterCharacter` | Règles du sprint (visée, tir, rechargement, mort), effets de caméra, application des paramètres, contextes d'entrées des touches du joueur. |
| `UShooterAimComponent` | Champ de vision de base (réglage du joueur) et zoom de visée ; sensibilité de visée. |
| `UShooterWeaponFeelComponent` | Pose d'arme du sprint et balancement de course. |
| `AShooterPlayerController` | Contextes d'entrées des assets (souris et manette), menu pause. |
| `UShooterSettingsUI`, `UShooterPauseMenuUI`, `UShooterMainMenuUI`, `UShooterMenuUI` | Menus, construits en C++ comme le reste de l'interface. |
| `AShooterMenuGameMode`, `AShooterMenuPlayerController` | Map `MainMenu`, carte de démarrage du jeu. |

### Entrées

Il n'existe qu'un seul système d'entrées, Enhanced Input. Les touches sont réparties ainsi :

- **Contextes d'entrées assets** (`IMC_Default`, `IMC_Weapons`, `IMC_MouseLook`) : ils ne sont pas modifiés. Le contrôleur en ajoute une **copie sans les touches du clavier** : ils n'apportent plus que la souris et la manette.
- **Contexte `IMC_PlayerKeys`** : il est construit par le personnage à partir des paramètres et contient les déplacements (avec les modificateurs *Swizzle* et *Negate* de `IMC_Default`), le saut et le sprint.
- **Contexte des armes** : déjà construit en C++ au Lot 5, il prend la touche de rechargement des paramètres.
- **Changement de touche** : le personnage reconstruit ses contextes, puis demande au sous-système Enhanced Input de recalculer les touches.

Toute touche clavier ajoutée plus tard dans un contexte asset sera donc ignorée : il faut l'ajouter dans les paramètres, ou dans les contextes construits en C++.

## 3. Sprint

### Règles

| Situation | Comportement |
|---|---|
| Maj maintenu en avançant | Sprint. Il démarre quand le personnage atteint 150 cm/s : un départ arrêté est donc quasi immédiat. |
| Reculer, se déplacer de côté | Pas de sprint. L'angle maximal entre la direction et le regard est de 50° : les diagonales avant sont autorisées. |
| Diagonale avant | Sprint, toujours plafonné à la vitesse de sprint (l'entrée de mouvement est limitée à une longueur de 1). |
| Contre un mur | Le sprint s'arrête sous 150 cm/s. |
| Viser | Le sprint s'arrête aussitôt. Il reprend en relâchant la visée si Maj est toujours maintenu. |
| Tirer | Le sprint s'arrête aussitôt. Le premier tir part après le temps de remontée de l'arme (0,12 s depuis un sprint complet). Une pression brève tire quand même une balle. Le sprint ne reprend que 0,3 s après le dernier tir. |
| Recharger pendant le sprint | Le sprint s'arrête et le rechargement se fait. Maj doit être relâché puis pressé à nouveau pour sprinter. |
| Sprinter pendant un rechargement | Le rechargement est interrompu, sans perte de munitions : elles ne passent dans le chargeur qu'à la fin. |
| Sauter en sprint | L'élan est conservé en l'air, et le sprint reprend à l'atterrissage. |
| Saut (Lot 8.1) | Saut court et net : environ 50 cm, 0,45 s en l'air, descente plus rapide que la montée. Détails dans `Docs/FPAnimation.md`. |
| Saut à l'arrêt (Lot 10.1) | Un peu plus haut : 55 cm, 0,48 s en l'air. Seulement si le personnage est au sol et quasi immobile (moins de 20 cm/s). En marche, en course, en sprint, en sortie de glissade ou en freinant, le saut reste à 50 cm. |
| Mort, fin de match, pause, perte du contrôle | L'état est remis à zéro : vitesse, champ de vision, caméra, tir en attente. |
| Manette | Une pression sur le stick gauche lance le sprint. Il dure jusqu'à l'arrêt du personnage, et une seconde pression l'arrête. |

### Valeurs par défaut

| Réglage | Valeur | Où |
|---|---|---|
| Vitesse de marche | 600 cm/s (inchangée) | `BP_ShooterCharacter > Character Movement > Max Walk Speed` |
| Vitesse de sprint | 875 cm/s (900 jusqu'au Lot 10). Le composant de pas en garde une copie pour son volume et sa cadence : changer les deux ensemble | `Character Movement > Sprint > Sprint Speed`, et `Footsteps > Sprint Speed` |
| Saut à l'arrêt | 397 cm/s sous 20 cm/s (le saut normal est à 380) | `Character Movement > Jump > Standing Jump Z Velocity`, `Standing Jump Max Speed` |
| Montée en vitesse | 0,35 s | `Sprint Blend In Time` |
| Retour à la marche | 0,18 s | `Sprint Blend Out Time` |
| Angle maximal | 50° | `Max Sprint Angle` |
| Champ de vision en sprint | +8° | `BP_ShooterCharacter > Sprint > Sprint Field Of View Boost` |
| Délai sprint → tir | 0,12 s | `Sprint To Fire Delay` |
| Délai tir → sprint | 0,3 s | `Sprint After Fire Delay` |
| Mouvement de caméra | 0,35 cm vertical, 0,25 cm latéral, 0,4° de roulis, au rythme des pas (Lot 10 : `Sprint Step Frequency` supprimé, la caméra suit le cycle de pas des bras) | `Sprint Camera Bob…`, `Sprint Camera Roll` |
| Pose de l'arme | (−1 ; −1 ; −6) cm, (−24° ; −34° ; −30°) | `Feel Settings > Sprint` de chaque arme |
| Balancement en course | ×2,2 | `Feel Settings > Sprint Bob Multiplier` |

### Effets visuels

- **Champ de vision** : l'élargissement du sprint passe par le décalage additif de la caméra (`AddAdditiveOffset`). Le champ de vision réglé par le joueur n'est donc jamais modifié, et les bras gardent leur propre champ de vision.
- **Réticule** : il s'efface pendant le sprint.
- **Mouvement de caméra** : il est volontairement discret, pour garder la vue lisible en course.

### Animation de sprint : ce qui manque

Le projet ne contient **aucune animation de sprint** : seulement des marches et des courses légères (`Jog`) à la troisième personne, et aucune animation à la première personne.

**Depuis le Lot 8**, le sprint est animé sur les bras. Une pose réglée en données est portée par les deux bras en IK, et le cycle de jog capturé est accéléré au rythme du sprint (voir `Docs/FPAnimation.md`). Ce n'est toujours pas une vraie animation de sprint.

L'animation à produire :

- **une boucle de sprint à la première personne par arme** (fusil, pistolet), pour les bras `SKM_Manny` avec l'arme en main :
  - arme basse, canon vers le bas et la gauche ;
  - cycle de deux pas calé sur le cycle des bras (1,85 appui par seconde à 875 cm/s). Les sons de pas vont plus vite, 3,8 par seconde : une vraie animation devra choisir l'une ou l'autre cadence ;
- **des transitions d'entrée et de sortie**, environ 0,2 s chacune ; la sortie doit être plus courte que `Sprint To Fire Delay` ;
- **intégration** : dans le Data Asset `First Person Anim Set` de l'arme (Lot 8), à la place de la pose ;
- **troisième personne** : une course de sprint pour `ABP_TP_Rifle`. Elle n'est visible qu'en multijoueur, ou si les bots sprintent un jour.

## 3 bis. Glissade tactique (Lot 10)

Une glissade courte, lancée depuis le sprint : le personnage se baisse et glisse sur son élan, puis repart en course, en sprint ou en saut.

### Règles

| Situation | Comportement |
|---|---|
| Ctrl gauche en sprint, au sol, à 550 cm/s ou plus, en avançant | Glissade. Elle part à la vitesse réelle du sprint (875 cm/s depuis le Lot 10.1, 900 au plus) et dure 0,75 s. La décélération augmente au fil de la glissade : environ 520 cm parcourus sur sol plat (530 avec l'ancien sprint à 900). |
| Sans sprint, en marche, en reculant, en l'air | Rien. Une pression faite juste avant de remplir les conditions est gardée 0,12 s. |
| Légèrement de côté (jusqu'à 50° du regard) | Glissade moins efficace : jusqu'à 80 % de l'élan à 50°. |
| Diriger pendant la glissade | Léger : 40°/s au plus, jamais de demi-tour. |
| Pente montante / descendante | Plus courte en montée (475 cm mesurés pour 12°) ; en descente, le gain de vitesse est limité à +100 cm/s et jamais au-delà de 900 cm/s. |
| Mur | La glissade s'arrête contre lui, sans traverser ni téléporter. |
| Plafond bas | La glissade passe dessous. À la fin, le personnage reste accroupi tant que la place manque, marche accroupi à 250 cm/s puis se relève dès que possible. Jamais bloqué accroupi. |
| Sauter pendant la glissade | Termine la glissade et saute, si la place permet de se relever. |
| Sprint maintenu | Le sprint reprend dès la fin de la glissade (0,02 s mesurés). |
| Répéter la glissade | 0,6 s d'attente entre deux glissades : enchaîner les glissades n'est pas plus rapide que sprinter. |
| Viser, tirer, recharger pendant la glissade | Rien pendant les 0,45 premières secondes. Ensuite, l'action termine la glissade et se fait. Une gâchette ou une visée maintenues depuis le début prennent effet à ce moment. |
| Rechargement en cours au départ | Interrompu comme par le sprint, sans perte de munitions. |
| Mort, fin de match, perte du contrôle | Tout est remis à zéro : glissade, capsule, caméra, son. |
| Pause | La glissade est figée, puis se termine normalement à la reprise. |

### Caméra

- **Descente** : 25 cm, avec un léger roulis de 2,5° et +5° de champ de vision en plus de celui du sprint. Entrée en 0,1 s, retour progressif en 0,3 s.
- **Sous un plafond bas** : la vue descend davantage pour rester sous l'obstacle, avec 12 cm de marge. Des sondes partent de la caméra et regardent devant elle, à une distance qui dépend de la vitesse, pour que la vue soit déjà basse en arrivant dessous. Elle descend à 400 cm/s et remonte à 150 cm/s.

### Valeurs par défaut

| Réglage | Valeur | Où |
|---|---|---|
| Vitesse minimale / maximale | 550 / 900 cm/s | `Character Movement > Slide > Min Slide Speed`, `Slide Max Speed` |
| Durée | 0,75 s | `Slide Duration` |
| Vitesse de sortie visée | 350 cm/s (60 % de l'entrée au plus) | `Slide Exit Speed` |
| Arrêt sous | 220 cm/s | `Slide Stop Speed` |
| Angle maximal, efficacité à cet angle | 50°, 80 % | `Slide Max Entry Angle`, `Slide Angled Efficiency` |
| Direction | 40°/s | `Slide Steering` |
| Pentes | 50 % de la gravité, +100 cm/s au plus | `Slide Slope Gravity Scale`, `Slide Max Slope Gain` |
| Attente entre deux glissades | 0,6 s | `Slide Cooldown` |
| Demi-hauteur de la capsule | 34 cm (capsule de 68 cm) | `Slide Half Height` |
| Caméra | 25 cm, 2,5°, +5° | `BP_ShooterCharacter > Slide > Slide Camera Drop`, `Slide Camera Roll`, `Slide Field Of View Boost` |
| Actions bloquées | 0,45 s | `Slide Action Lock Time` |
| Plafonds | 12 cm de marge, 400 / 150 cm/s | `Ceiling Clearance`, `View Drop Speed Down / Up` |

La capsule ne peut pas descendre à 55 cm comme demandé : avec un rayon de 34 cm, une capsule mesure au moins 68 cm.

### Architecture

- **Mouvement** : `UShooterCharacterMovementComponent` porte l'état de glissade au-dessus de la marche du moteur. La capsule est baissée par l'accroupissement du moteur, qui vérifie la place avant de relever le personnage. Il n'existe pas de touche d'accroupissement : on n'est accroupi qu'après une glissade sous un plafond bas. `CalcVelocity` gère l'élan, la décélération, la pente et la direction.
- **Personnage** : `AShooterCharacter` gère l'action `IA_Slide` (créée en C++, liée à la touche des paramètres et au bouton B / Rond), les règles des actions, la caméra et les plafonds.
- **Bras** : pose procédurale par arme, voir `Docs/FPAnimation.md`.
- **Son** : `UStrikeForceFootstepComponent`, voir `Docs/Audio.md`.

### Limites

- **Pas de vraie animation de glissade.** Les bras prennent une pose procédurale. À la troisième personne, le corps garde son animation de course, ce qui se voit dans l'ombre du joueur et le serait en multijoueur.
- **Une seule glissade à la fois**, pas de glissade en l'air ni d'atterrissage en glissade.

## 4. Menu Paramètres

Le menu est accessible depuis le menu principal et depuis le menu pause.

- **COMMANDES** :
  - dispositions AZERTY / QWERTY ;
  - touches modifiables : cliquer sur une touche, puis appuyer sur la nouvelle. Échap annule, et un clic gauche annule aussi ;
  - liste des touches fixes et des commandes de la manette.
- **SOURIS ET VISÉE** :
  - sensibilités horizontale et verticale, de 0,10 à 5,00 (1,00 = sensibilité d'origine) ;
  - inversion de l'axe vertical ;
  - sensibilité en visée, de 0,10 à 2,00 (0,70 par défaut, comme avant), qui multiplie la sensibilité pendant la visée, à la souris comme à la manette.
- **AFFICHAGE** : champ de vision horizontal, de 70° à 110° (90° par défaut). La visée utilise le zoom de l'arme, sans dépasser ce champ de vision.

Chaque curseur affiche sa valeur. Tout changement est **prévisualisé immédiatement**, en jeu comme dans le menu, mais reste **en attente** tant qu'il n'est pas appliqué (Lot 7.1). Au-dessus des boutons, une ligne indique l'état : MODIFICATIONS NON APPLIQUÉES, PARAMÈTRES APPLIQUÉS (pendant 2,5 s après une application) ou AUCUNE MODIFICATION EN ATTENTE.

| Bouton | Effet |
|---|---|
| **RÉINITIALISER** | Met les valeurs par défaut de l'onglet affiché, en attente comme un autre changement. |
| **ANNULER LES MODIFICATIONS** | Revient aux derniers réglages enregistrés, touches comprises. Désactivé s'il n'y a rien en attente. |
| **APPLIQUER LES CHANGEMENTS** | Enregistre les changements en attente dans `GameUserSettings.ini`. Désactivé s'il n'y a rien en attente. |
| **RETOUR** (ou Échap, B ou Start à la manette) | Ferme le menu. S'il reste des changements en attente, une confirmation s'affiche d'abord. |

La confirmation propose :

- **APPLIQUER ET QUITTER** : enregistre puis ferme ;
- **ABANDONNER LES MODIFICATIONS** : revient aux réglages enregistrés puis ferme ;
- **CONTINUER LES PARAMÈTRES** : reste dans le menu, les changements toujours en attente. Échap ou B font la même chose.

Pendant la confirmation, le reste du menu est grisé et ne réagit plus. Le focus clavier et manette est placé sur CONTINUER, le choix sans conséquence.

### Conflits de touches

| Cas | Résultat |
|---|---|
| La touche est libre | Elle est attribuée. |
| La touche sert à une autre action modifiable | Les deux actions **échangent** leurs touches, et un message l'indique. Aucune action ne reste sans touche. |
| La touche est réservée (tir, visée, armes, molette, pause, console, flèche d'une autre direction) | Refusée, avec un message. Le menu attend une autre touche. |
| Touche de manette, axe de souris, Échap | Refusée. |

### Sauvegarde et validation

Les paramètres sont enregistrés dans `GameUserSettings.ini`, section `[/Script/StrikeForce.StrikeForceUserSettings]`, dans `Saved/Config/<plateforme>`. Ce fichier est propre à chaque joueur et n'est pas versionné.

- **Quand** : uniquement par APPLIQUER LES CHANGEMENTS ou APPLIQUER ET QUITTER. Déplacer un curseur ou changer une touche n'écrit rien sur le disque.
- **Deux jeux de valeurs** dans `UStrikeForceUserSettings` :
  - les valeurs **en cours**, lues par le jeu et modifiées par le menu ;
  - les valeurs **enregistrées** : les propriétés `config`, écrites dans le fichier.

  `ApplyPlayerSettings` copie les premières dans les secondes puis enregistre. `RevertPlayerSettings` fait l'inverse. `HasUnappliedPlayerSettings` les compare.
- **Le moteur enregistre aussi ce fichier de lui-même**, notamment à la fermeture du jeu (`UGameEngine::PreExit`). Il n'écrit que les valeurs enregistrées : un changement non appliqué n'est jamais écrit à l'insu du joueur.
- **Fermeture du jeu pendant que le menu est ouvert** (Alt+F4, croix de la fenêtre) : les changements non appliqués sont perdus, comme si le joueur les abandonnait. Le jeu repart avec les derniers réglages enregistrés.
- **Au chargement**, les valeurs sont contrôlées :
  - une valeur hors limites est ramenée dans sa plage ;
  - une valeur non numérique est remplacée par sa valeur par défaut ;
  - une touche en double, réservée ou manquante est remplacée par celle par défaut ;
  - un avertissement est écrit dans le log, avec le détail de ce qui a été réparé.

  **Lot 10** :
  - une commande ajoutée depuis l'écriture du fichier, comme GLISSADE, reçoit sa touche par défaut si elle est libre. Ce n'est pas une erreur : le log l'indique sans avertissement. Les autres réglages du joueur sont conservés ;
  - l'avertissement apparaissait à chaque lancement depuis le Lot 9 sans rien réparer : la relecture d'une sensibilité comme 0,54 différait de son arrondi au dernier bit près. Un écart inférieur à 0,001 n'est plus compté comme une réparation.

## 5. Menus principal et pause

- **Map de démarrage** : la map `Content/Maps/MainMenu` est la carte de démarrage du jeu (`GameDefaultMap`). La carte de démarrage de l'éditeur reste `Industrial` : *Play* dans l'éditeur lance donc directement un match.
- **Menu principal** : JOUER (ouvre `Industrial`), PARAMÈTRES, QUITTER. Il est volontairement minimal ; les modes de jeu viendront plus tard.
- **Menu pause** : Échap, P ou Start, uniquement pendant le match. Il propose :
  - REPRENDRE ;
  - PARAMÈTRES ;
  - MENU PRINCIPAL.

  En solo, le jeu est mis en pause : chrono, bots et temps de réapparition sont figés, et le match reprend exactement où il était. Les touches maintenues (tir, visée, sprint) sont relâchées à l'ouverture.
- **Fin de match** : le bouton RETOUR AU MENU mène désormais au menu principal.

## 6. Tests

Les tests ont été faits en `-game` par des scripts Python. Ils envoient de **vraies frappes clavier et souris** via Windows (`SendInput`), uniquement quand la fenêtre du jeu est au premier plan et sous le curseur. Les scripts sont dans le dossier de travail du Lot 7 ; ils ne font pas partie du dépôt.

À vérifier à la main dans Unreal :

- le ressenti du sprint et de sa pose provisoire ;
- une vraie manette (navigation dans les menus, clic du stick) ;
- les sensibilités avec ta souris ;
- l'écran de paramètres en 2560 × 1440 et en plein écran.

## 7. Évolution multijoueur

Le sprint est aujourd'hui local, ce qui suffit en solo. En réseau :

- `bWantsToSprint` devra passer par les mouvements sauvegardés du composant de mouvement (*compressed flags*), comme l'accroupissement du moteur ;
- la glissade aussi (demande, temps écoulé, vitesse d'entrée), et une animation à la troisième personne sera nécessaire ;
- la pause deviendra un simple menu, sans figer la partie.
