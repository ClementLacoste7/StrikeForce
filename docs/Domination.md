# Domination et annonceur

Ce document décrit le mode Domination et la voix de l'annonceur, ajoutés au Lot 21. Le mode s'ajoute au match à mort et au match à mort par équipe. Il se joue contre les bots, sur les trois cartes du jeu.

## Règles

Deux équipes se disputent trois drapeaux, A, B et C. Tenir un drapeau rapporte des points. Les éliminations ne rapportent rien à l'équipe, elles servent à dégager un drapeau ou à le garder.

| Règle | Valeur |
|---|---|
| Zone d'un drapeau | cercle de 4,5 m de rayon autour du mât, tracé au sol |
| Capture d'un drapeau libre | 5 secondes pour un combattant seul dans la zone |
| Capture d'un drapeau tenu par l'ennemi | 8 secondes |
| Plusieurs combattants | chaque combattant en plus accélère la capture de moitié, jusqu'à deux fois plus vite |
| Drapeau contesté | tant que les deux équipes sont dans la zone, rien ne bouge |
| Capture abandonnée | elle retombe à zéro en 3 secondes |
| Score | un point par drapeau tenu, toutes les 5 secondes |
| Fin du match | limite de score (100 points par défaut, de 5 à 100) ou limite de temps. L'équipe qui a le plus de points gagne, l'égalité existe |
| Apparitions | les 12 premières secondes, tout le monde part de sa base. Ensuite personne n'apparaît à moins de 16 m d'un drapeau |
| Expérience du joueur | 150 points pour un drapeau pris, 50 points pour un ennemi éliminé sur un drapeau de son équipe |
| Tableau des scores | 100 points par élimination et 150 par drapeau pris |

Un drapeau pris à l'ennemi passe directement à l'équipe qui le prend, sans étape neutre.

Le mode se choisit sur l'écran de configuration de la partie, entre le match à mort par équipe et le match à mort. En le choisissant, la limite de score passe à 100 points. En revenant à un autre mode, elle revient à 15 éliminations.

## Les drapeaux sur les cartes

Le drapeau est l'acteur `AShooterFlag`. Le mode de jeu pose les drapeaux au début du match, donne les points et entend parler des captures. Le drapeau ne connaît que sa zone, son équipe et sa capture.

Sur Quarry Outpost R4, le script de la carte pose trois points marqués `DominationFlag`, un au milieu de chaque voie, à égale distance des deux bases. A est sur le plateau à côté de la grue, B entre le wagon citerne et le conteneur, C devant la porte est du poste de commandement. La grue est couchée en travers du milieu de la voie A, son drapeau est donc 4 m au nord de l'axe.

Les cartes Quarry Outpost R3 et Industrial n'ont pas ces points et leurs fichiers ne sont pas modifiés. Le jeu y pose trois drapeaux en travers du milieu de la carte, entre les deux bases, sur le sol où les combattants peuvent marcher. Ces positions sont calculées, elles n'ont pas été réglées à la main.

Le drapeau est fait d'un mât sombre de 4,4 m, d'une bannière de tissu, d'une plaque au pied et d'un cercle de tirets au sol. Depuis le Lot 23 la bannière flotte sous le vent de la carte avec un lent balancement, et ses vagues courent du mât vers le bord libre, plus amples vers lui et quand le vent forcit (`SM_SF_FlagBanner`, `M_SF_FlagBanner`). Elle se tournait vers le joueur et restait plate. La bannière prend la couleur de l'équipe qui tient le drapeau, bleu pour celle du joueur, rouge pour l'autre, gris pour personne. Pendant une prise, les tirets du cercle prennent un à un la couleur de l'équipe qui prend le drapeau, comme une jauge.

Jusqu'au cycle 41 de la boucle d'amélioration du Lot 24, la bannière était un aplat de couleur, et vue du terrain elle passait pour un panneau rouge ou bleu posé sur un mât. Elle porte maintenant la lettre de sa zone dans un cadre carré aux coins arrondis, la forme des cases du HUD, en clair sur le rouge et le bleu et en sombre sur le gris neutre. Le tissu a un fourreau de 7 cm le long du mât, des ourlets de 2,5 et 3 cm avec leurs coutures, des plis qui partent du mât, un peu de salissure vers le bas et des zones passées. Les textures sont générées par `Tools/AssetSetup/make_lot24_flag_textures.py` à partir de la police Roboto Black du moteur, une par lettre (`T_SF_FlagMarks_A` à `E`, lettre, cadre et ombre du tissu) et une carte de normales commune (`T_SF_FlagCloth_N`). `AShooterFlag` donne à sa bannière la texture de sa lettre. La lettre se lit à l'endroit des deux côtés, la place sur le tissu étant retournée sur la face vue de l'autre côté, et la face arrière est éclairée comme une face à part entière. Le moteur ne retourne pas une normale donnée en espace monde sur la face arrière d'un matériau à deux faces, et le dos de la bannière recevait la lumière de sa face avant. La place sur le tissu se compte depuis le mât. La position d'objet d'un matériau est le milieu de ses bornes et non son pivot, et la lettre était d'abord tombée au bord libre, les vagues partant du milieu. Les sondes `flagcloth` filment les trois drapeaux de chaque carte de face, de dos et de loin sur douze images. La lettre se lit des deux côtés et à 14 m, et les vagues courent du mât au bord libre (`C41b_flag_dock`, `C41b_flag_town`, `C41b_flag_r4`). Au soleil de R4, la face vue à contre jour pâlit, le bleu tirant vers le lavande, comme le reste de l'image vers le soleil. Les textures étaient d'abord chargées par niveaux de détail, et la lettre restait floue sur les premières images de chaque vue. Elles sont maintenant chargées entières (`never_stream`), et la lettre est nette dès la première image (`C41c_gate`).

Au cycle 43, pendant une prise, la plaque et le cercle mélangeaient la couleur du propriétaire et celle de l'équipe qui prenait le drapeau. Du rouge vers le bleu, ce mélange donnait un rose vif puis un violet, et sur le gris neutre un lilas, des couleurs qu'aucune équipe ne porte (film de Dockside, à 102, 146 et 168 s). La plaque et le cercle gardent maintenant la couleur du propriétaire, et les tirets du cercle prennent un à un la couleur de l'équipe qui prend le drapeau, dans l'ordre du tour, comme une jauge posée au sol. Quand la prise retombe, ils reviennent de la même façon. Les tirets pris sont un second composant d'instances (`RingTaken`) et ne sont posés à nouveau qu'au passage d'un tiret, quarante fois au plus pendant une prise de 5 s ou plus. `SF_FLAG_MIX=1` rend l'ancien mélange, pour comparer. L'étape `flagring` de la sonde `motion` donne le premier drapeau à l'ennemi, le fait prendre à 0, 30, 60 et 90 % puis de 0 à 100 % en 31 pas, et lit le nombre de tirets pris. Sur Dockside les 23 tirets du cercle du drapeau A sont pris par 7, 14 et 21 à 30, 60 et 90 %, et sur R4 les 36 tirets par 11, 22 et 33. De 0 à 100 % le nombre de tirets pris ne recule jamais, et il revient à zéro quand la prise est relâchée. Avec `SF_FLAG_MIX=1` aucun tiret n'est pris (`C43_flagring_dock`, `C43_flagring_dock0`, `C43_flagring_r4`). Sur les images la part prise se lit en bleu clair et le reste du tour garde le rouge du propriétaire. Dans le film d'un match de Dockside, pendant la prise du drapeau B tenu par l'ennemi, la part bleue du cercle avance sur le rouge de 139,2 à 143,8 s, du côté opposé au joueur vers lui, et la plaque reste rouge jusqu'à la prise (`film_dock_ac`).

## Les bots

Les bots jouent l'objectif avec le cerveau tactique existant (`AShooterAIController`), auquel deux intentions s'ajoutent, prendre un drapeau et garder un drapeau.

Un bot sans ennemi en vue choisit un drapeau. Il préfère un drapeau à prendre, proche, dans sa voie, où peu de coéquipiers vont déjà. Un drapeau de son équipe attaqué passe avant tout. Arrivé dans la zone, il y reste jusqu'à la capture et regarde vers la base adverse. S'il sait qu'un ennemi est proche sans le voir, il reste sur le drapeau et surveille l'endroit, au lieu de partir le chercher. Quand son équipe tient les drapeaux qui l'intéressent, il en garde un pendant quelques secondes une fois sur deux, sinon il patrouille comme dans les autres modes.

Le combat garde la priorité. Un bot qui voit un ennemi se bat avec les comportements des lots précédents, et continue vers le drapeau s'il était en route.

Depuis le Lot 24, un bot qui garde un drapeau calme de son équipe le fait une fois sur deux depuis un étage qui le domine, quand la carte en a un. Il cherche les points hauts du niveau à moins de 30 m du drapeau et 2 m au moins au dessus de lui, puis la fenêtre de cet étage d'où un bot debout voit le drapeau et qu'aucun coéquipier n'occupe. Arrivé à la fenêtre, il regarde le drapeau et au delà pendant 10 à 16 s (`FindHighGuardPost` de `AShooterAIController`). Avant cela les drapeaux gardaient les bots au sol, ils passaient 1,8 à 3,9 % d'un match à l'étage sur R4. Mesuré sur un match de 6 minutes, c'est 14,5 % sur R4, l'étage du poste de commandement au dessus du drapeau C parmi les plus occupés, et 3,5 % sur Dockside, surtout à l'étage du poste de garde ajouté au même lot.

## Affichage

Sous la barre de score, trois cases portent les lettres des drapeaux, encadrées de la couleur de l'équipe qui les tient. Une fine barre sous chaque case montre la capture en cours.

Dans le monde, un marqueur flotte au dessus de chaque drapeau en vue, avec sa lettre et sa distance. Sur la boussole, la lettre de chaque drapeau est à son cap, et attend au bout de la bande quand le drapeau est derrière le joueur.

Quand le joueur est dans une zone, un panneau sous le viseur dit ce qui s'y passe (capture en cours avec sa barre, objectif contesté, objectif tenu, objectif à défendre). Chaque changement de main d'un drapeau donne un message, un son et une réplique de l'annonceur.

## Annonceur

La voix du match est le sous-système `UStrikeForceAnnouncer`. Elle dit une seule réplique à la fois. Une réplique demandée pendant qu'une autre joue attend son tour, et elle est abandonnée si son tour vient plus de 6 secondes après. Les répliques de fin de match coupent tout le reste.

| Moment | Réplique |
|---|---|
| Début d'un match à mort par équipe | Match à mort par équipe. Éliminez l'ennemi. |
| Début d'un match à mort | Match à mort. Chacun pour soi. |
| Début d'un match de Domination | Domination. Prenez et tenez les objectifs. |
| Série de 3 éliminations | Drone de reconnaissance disponible. |
| Série de 5 éliminations | Frappe aérienne disponible. |
| Drone lancé | Drone en ligne. |
| Frappe appelée | Frappe aérienne en approche. |
| Drapeau pris par l'équipe du joueur | Objectif Alpha capturé (Bravo, Charlie). |
| Drapeau pris par l'ennemi | L'ennemi tient l'objectif Alpha (Bravo, Charlie). |
| Les trois drapeaux à l'équipe | Tous les objectifs sont à nous. |
| L'équipe passe devant au score | Nous prenons la tête. |
| L'ennemi passe devant | L'ennemi prend la tête. |
| Dernière minute | Plus qu'une minute. |
| Fin du match | Victoire. Beau travail. Ou Défaite. Mission échouée. Ou Égalité. |

Les changements de tête ne sont annoncés qu'une fois toutes les 20 secondes, et jamais pour le premier point du match.

Les 20 répliques sont provisoires. Elles sont dites par la synthèse vocale de Windows (voix française Hortense), puis traitées comme une voix de radio (bande de 300 à 3 400 Hz, compression, souffle, clic de fin). Elles tiennent la place d'une vraie voix enregistrée, à trouver dans la liste `Docs/ASSETS_A_RECUPERER.md`. Le droit d'utiliser cette voix de synthèse dans un jeu distribué n'a pas été vérifié, elle doit donc être remplacée avant toute diffusion.

Pour refaire les répliques, lancer `Tools/Audio/make_lot21_announcer.ps1`, puis `Tools/Audio/process_lot21_announcer.py`, puis `Tools/AssetSetup/setup_lot21_audio.py` dans l'éditeur. Le texte des répliques est dans `Tools/Audio/lot21_announcer_lines.json`. Une voix enregistrée se pose au même endroit, un fichier par réplique, nommé `SW_SF_VO_` suivi du nom de la réplique.

## Vérification en jeu

La partie `domination` de la sonde `Tools/Tests/lot19_probe.py` joue un match entier, avec 9 bots et une limite de 40 points. Le joueur prend le drapeau B seul, élimine un ennemi dessus, puis reste dans sa base pendant que les bots jouent. Son équipe joue donc à 4 contre 5.

| Contrôle | Résultat mesuré sur Quarry Outpost R4 |
|---|---|
| Drapeaux | trois drapeaux sur les points de la carte, à personne au départ |
| Affichage | trois cases sous le score, deux à trois marqueurs de drapeaux en vue depuis la base |
| Capture par le joueur | drapeau pris en 5,1 à 6,3 secondes, panneau de capture affiché, barre montante |
| Expérience | 150 points pour le drapeau, 150 points pour l'ennemi éliminé dessus (100 et 50) |
| Bots | 6 à 15 changements de main par match, des captures par les deux équipes, 42 à 51 % de leur temps à prendre ou garder un drapeau |
| Score | le score suit les drapeaux tenus (37 et 40 points pour 34 et 39,5 attendus), sans lien avec les éliminations (24 et 20) |
| Fin | match terminé à 40 points en 108 à 143 secondes, l'équipe qui a le plus de points gagne |
| Annonceur | 12 à 21 répliques par match, la première au début, la dernière à la fin, jamais deux à la fois, aucune abandonnée |

Les 10 contrôles passent sur trois matches de suite sur R4, et sur un match sur R3 et sur Industrial (limite de 20 points). L'écran de configuration est vérifié par la partie `setupshot`. Le match à mort par équipe est rejoué après ces changements, la boucle de jeu passe ses 11 contrôles et le match de bots ses 9 contrôles.

Le premier match de test a montré un défaut, corrigé depuis. Un bot ennemi apparu au milieu de la carte tenait le drapeau A six secondes après le début. D'où la règle des apparitions.

Les captures sont dans `Docs/LOT21_captures`, fichiers `phase5_*.jpg`.

## Ce qui reste faible

La bannière flotte par le seul décalage de ses sommets, sans simulation de tissu, et ne réagit ni aux tirs ni aux personnages qui la frôlent. Les bots choisissent chacun leur drapeau, l'équipe n'a pas de plan d'ensemble, elle ne décide pas de tenir deux drapeaux et de défendre. Les apparitions ne tiennent pas compte des drapeaux tenus, seulement des bases et des points sûrs de la carte. Sur R3 et Industrial, les drapeaux sont posés par calcul et leurs lettres ne suivent pas forcément celles des voies. La voix de l'annonceur est provisoire et n'a pas été écoutée, les sondes tournant le son coupé. Dans les trois matches de test, l'équipe du joueur a perdu, le joueur restant inactif dans sa base.
