# Progression, séries et fin de match

Ce document décrit la boucle de jeu ajoutée au Lot 21. Elle donne une raison de relancer une partie. Chaque action du joueur rapporte de l'expérience, l'expérience fait monter de niveau, les niveaux débloquent des armes et des accessoires, et les éliminations en série donnent des récompenses pendant le match.

## Expérience et niveaux

La progression vit dans `UShooterProgression`, un sous-système de l'instance de jeu. Elle survit aux changements de carte et elle est enregistrée sur le disque dans l'emplacement de sauvegarde `SF_Progress`, à la fin de chaque match.

| Action | Expérience |
|---|---|
| Élimination | 100 |
| Tir à la tête (en plus) | 25 |
| Assistance | 40 |
| Série de 3 éliminations | 50 |
| Série de 5 éliminations | 100 |
| Série de 7, puis toutes les deux éliminations | 150 |
| Drapeau capturé (mode Domination) | 150 |
| Défense d'un drapeau (mode Domination) | 50 |
| Victoire | 300 |
| Match terminé sans victoire | 100 |

Une assistance est comptée quand un coéquipier élimine un ennemi que le joueur a blessé moins de 6 secondes avant.

Le niveau 2 demande 500 points au total, le niveau 3 en demande 1 500, le niveau 4 en demande 3 000, et ainsi de suite (250 fois le niveau fois le niveau précédent). Le niveau le plus haut est 30. Un match ordinaire rapporte entre 800 et 1 500 points.

Le niveau du joueur et l'expérience qui manque pour le suivant sont affichés sur la carte de l'opérateur dans le menu principal.

## Déblocages

| Niveau | Déblocage | Effet |
|---|---|---|
| 2 | Poignée | recul de la vue réduit de 22 %, recul visuel de l'arme réduit |
| 3 | AK-47 | second fusil de la classe Assaut |
| 4 | Silencieux | détonation plus faible, entendue par les bots à 40 % de la distance, flash réduit et sans lumière, portée maximale réduite de 15 % |
| 5 | AKS-74 | seconde arme de la classe Éclaireur |
| 6 | Viseur reflex | vue en visée plus serrée (14 %), mise en visée 18 % plus rapide, dispersion en visée réduite de 40 % |

Les accessoires se montent sur l'arme principale du joueur dès qu'ils sont débloqués. Une arme à lunette garde sa lunette, le viseur reflex ne s'y monte pas. Dans l'écran des classes, une arme encore verrouillée affiche son niveau et ne peut pas être choisie, et la ligne des accessoires dit lesquels sont montés et à quel niveau viennent les autres.

Le silencieux est visible sur l'arme, un cylindre sombre au bout du canon. La poignée et le viseur n'ont pas encore de modèle, leur effet est réel mais ils ne se voient pas.

## Séries d'éliminations

Les éliminations sans mourir sont comptées par le contrôleur du joueur (`AShooterPlayerController`). La série repart de zéro à la mort du joueur. Une récompense gagnée reste disponible jusqu'à son utilisation, même après une mort.

| Série | Récompense | Effet |
|---|---|---|
| 3 | Drone | pendant 25 secondes, chaque ennemi vivant est une marque rouge sur la boussole, à son cap. Les ennemis hors de la bande attendent à ses extrémités, plus pâles |
| 5 | Frappe aérienne | là où le joueur vise, jusqu'à 90 m. Après 2,6 secondes d'approche, cinq explosions en ligne. Chacune blesse les ennemis qu'elle voit dans un rayon de 6,4 m, 240 points au centre |

La touche G utilise la meilleure récompense disponible (croix directionnelle droite à la manette). C'est une commande fixe, comme le tableau des scores, elle n'est pas dans l'écran de réglage des touches. Le bas de l'écran rappelle la série en cours et la récompense prête.

Les éliminations de la frappe aérienne comptent pour le joueur. Les explosions ne traversent pas les murs et ne blessent ni le joueur ni ses coéquipiers.

## Killcam

À la mort du joueur, la vue passe pendant 2,8 secondes derrière l'épaule de celui qui l'a éliminé, avec un bandeau qui donne son nom, son arme et la vie qui lui reste. L'écran de mort avec le choix de la classe vient ensuite. La vue se rapproche si un mur est dans son dos.

C'est une vue en direct du tireur après le tir, pas une rediffusion de l'action. Une vraie rediffusion demanderait d'enregistrer le match, ce que le jeu ne fait pas.

## Écran de fin de match

Sous le tableau des scores, deux panneaux s'ajoutent. À gauche les trois meilleurs joueurs du match, les deux équipes confondues. À droite l'expérience gagnée ligne par ligne, le niveau atteint avec sa barre, et ce que les niveaux franchis ont débloqué.

## Vérification en jeu

La partie `gameloop` de la sonde `Tools/Tests/lot19_probe.py` joue un match complet et déclenche chaque élément. Elle se lance sur un match par équipes avec 5 bots.

| Contrôle | Résultat mesuré |
|---|---|
| Accessoires | même fusil au niveau 1 et au niveau 6, recul 0,55 puis 0,43, volume du tir 1 puis 0,42, distance d'écoute 30 m puis 12 m |
| Élimination tirée pour de vrai | 125 points avec le tir à la tête, deux lignes sur le HUD |
| Assistance | 40 points, la série ne bouge pas |
| Série de 3 | drone prêt, puis 2 marques sur la boussole pour 2 ennemis vivants |
| Série de 5 | frappe prête, 5 explosions, 2 ennemis sur 2 éliminés, série portée à 7 |
| Mort du joueur | killcam de 2,5 secondes, puis écran de mort, série à zéro |
| Fin de match | 3 meilleurs joueurs, 1 365 points affichés, passage du niveau 2 au niveau 3, AK-47 débloqué |
| Sauvegarde | l'expérience relue sur le disque vaut celle d'avant plus celle du match |

Les 11 contrôles passent. Les captures sont dans `Docs/LOT21_captures`, fichiers `phase4_*.jpg`.

Le lanceur `Tools/Automation/run_probe.ps1` met de côté les deux emplacements de sauvegarde du joueur avant une sonde et les remet après, la progression réelle du joueur n'est donc pas touchée par les tests.

## Ce qui reste faible

Les accessoires se montent tout seuls, il n'y a pas encore d'écran pour les retirer (la fonction existe, `SetAttachmentMounted`). La poignée et le viseur n'ont pas de modèle. La killcam n'est pas une rediffusion. Aucun avion n'est montré pendant la frappe, seulement son passage au son et les explosions. Les sons de la frappe et des récompenses sont synthétisés et n'ont pas été écoutés, les sondes tournant le son coupé.

## Lot 22, séries visibles, rediffusion de la killcam et fin de match

Les règles de la progression ne changent pas. Le Lot 22 donne à voir ce qui n'était qu'annoncé, l'avion de la frappe, le drone, l'action qui a éliminé le joueur, et il refait la fin du match.

### Avion de la frappe et drone

La frappe aérienne a maintenant son avion (`AShooterAirstrike`). Il traverse la carte à 65 m du sol et à 150 m par seconde le long de la ligne visée, ses bombes tombent en sifflant, chaque explosion projette 9 débris et laisse une colonne de fumée. La vue du joueur est secouée selon la distance, les vitres proches cassent, et les bots ennemis quittent la ligne dès qu'elle est annoncée.

Le drone d'observation (`AShooterDrone`) se voit dans le ciel. Il arrive, tourne à 75 m de haut sur un cercle de 52 m de rayon avec un feu rouge clignotant et son bruit d'hélice, puis repart à la fin de sa veille.

Les trois modèles, avion, bombe et drone, sont faits par script (`Tools/AssetSetup/blender_lot22_streaks.py`).

### Troisième série, le drone armé

Sept éliminations dans une même vie donnent le drone armé. La touche G le lance, il passe avant la frappe et le drone d'observation s'ils sont prêts aussi. C'est le même appareil, sur un cercle plus bas et plus serré, 42 m de haut et 36 m de rayon au dessus du milieu de la carte, pendant 22 secondes.

Il tire des rafales de quatre balles, une toutes les 1,7 seconde, sur l'ennemi le plus proche qu'il voit de là où il est. Un ennemi sous un toit lui échappe. Ses balles sont celles du fusil, tirées au nom du joueur, avec la même balle, les mêmes dégâts par zone et le même bruit. Les marqueurs de touche, les éliminations, l'expérience et la série en cours sont donc ceux du joueur. Le drone se tait tant que son joueur est mort.

### Rediffusion de la killcam

Au Lot 21 la killcam montrait le tueur en direct, après coup. Elle rejoue maintenant l'élimination. Le sous-système `UShooterReplaySubsystem` enregistre en continu, 30 fois par seconde et sur 7 secondes, la pose de chaque combattant, son arme, son regard et ses tirs. À la mort du joueur, des marionnettes (`AShooterReplayPuppet`) rejouent les 3,4 secondes d'avant et les 0,7 seconde d'après, vues par dessus l'épaule du tueur. Les combattants réels sont cachés pour le joueur pendant ce temps, le match continue sans lui.

Espace ou le bouton A passent la rediffusion. Si l'enregistrement manque, la vue en direct du Lot 21 sert de repli.

Au Lot 24 la caméra de la rediffusion recule à 1,40 m derrière l'œil du tueur, 50 cm à sa droite et 28 cm au dessus, au lieu de 60, 40 et 20 cm. De plus près, la tête du tueur couvrait un quart de l'image dans cinq rediffusions sur six. Elle balaie chaque épaule avec une sphère et prend la plus libre, et se rapproche si un mur est dans son dos. Dans la revue suivante, sur 42 morts, le tueur tient le bas de l'image et la scène reste lisible dans 39, et un mur proche en masque la moitié dans les trois autres.

Depuis le cycle 28 de la boucle d'amélioration, quand la sphère bute avant 80 % de sa longueur, la caméra essaie aussi deux places plus courtes et plus hautes au dessus de la même épaule, à 60 % du recul et 45 cm plus haut, puis à 35 % et 85 cm plus haut, et garde celle qui va le plus loin. La caméra ne recule plus contre la tête du tueur quand un mur est dans son dos, elle monte et regarde la scène par dessus lui. `SF_KILLCAM_HIGH=0` rend l'ancien placement. La killcam en direct, qui sert de repli sans enregistrement, glisse vers sa place au lieu d'y sauter quand elle en est à moins de 1,5 m. Le journal du joueur automatique compte les images de caméra des rejeux, celles à moins de 1 m de l'œil du tueur et la plus proche, dans son bloc `replay`. Sur deux revues de six matchs dans la même compilation, aucune des 9 213 images de caméra des 33 rejeux n'est à moins de 1 m de l'œil avec les nouvelles places, la plus proche à 1,01 m. Avec l'ancien placement, 110 des 10 853 images des 39 rejeux le sont, la plus proche à 24 cm, dans la tête du tueur. Les images des revues prises juste après une mort montrent le tueur de dos, par dessus l'épaule ou en plan plus large.

Au cycle 34, une image du film film_towndom_n à 149 s était toute beige, la caméra de la killcam dans le mur d'une pièce. Sa place est trouvée par un balayage depuis l'œil du tueur, aucun mur n'est donc entre eux, mais la caméra la rejoint en glissant, et quand la place saute d'un coup, le tueur passant l'angle d'une pièce, le chemin de l'ancienne place à la nouvelle traversait le mur. La caméra s'arrête maintenant là où un balayage de l'œil vers elle rencontre un mur. `SF_KILLCAM_WALLSTOP=0` rend l'ancien comportement. Le bloc `replay` du journal compte ces arrêts (`camera_wall`). Sur la revue rev36 de six matchs, 146 des 10 947 images de caméra des 38 rejeux sont arrêtées ainsi. Dans le film film_towndom_o, aucune image de killcam n'est dans un mur, 20 des 987 images sont arrêtées. La caméra est alors parfois plus près de la tête du tueur, 18 images à moins de 1 m de son œil, la plus proche à 53 cm.

Au cycle 49, la killcam d'un tueur posté à une fenêtre. En Domination, les bots gardent les drapeaux depuis les fenêtres des étages et se tiennent d'un côté de la fenêtre. Placée 50 cm à côté de l'œil du tueur, la caméra regardait à travers le mur voisin de la fenêtre, qui couvrait 60 % de l'image, le tueur et la fenêtre dans un coin (`film_r4_r` de 155,0 à 157,5 s). La ligne de la place de la caméra vers le point à 3 m devant l'œil du tueur doit maintenant être libre. Sinon la caméra se rapproche de la ligne de l'œil, à la moitié puis au septième du décalage d'épaule, 5 et 10 cm plus haut, la tête du tueur restant dans le bas de l'image, et une épaule dont la ligne est libre passe avant l'autre. `SF_KILLCAM_SIGHT=0` rend l'ancien placement. Dans `film_r4_s`, les deux killcams tirées depuis la même pièce montrent la fenêtre au milieu de l'image et le tueur en bas à droite (137,5 à 138,5 s et 163,8 à 165,3 s). Le bloc `replay` du journal compte les images de caméra dont cette ligne touche un mur alors que la ligne de l'œil du tueur est libre (`camera_blind`). La première version de ce compte prenait aussi les tueurs dans une pièce visant un mur proche, et a été corrigée. Dans `C49b_r4_off` (3 killcams, match coupé à 1,7 min par un redémarrage du poste) et `C49b_r4_on` (7 killcams), aucune image de ce cas, avec ou sans la règle. Le cas du tueur à une fenêtre est rare et l'effet n'est établi que par les deux killcams de `film_r4_s`.

### Fin de match

Le résultat ne tombe plus d'un coup sur un jeu figé. Quand le match se termine, plus personne ne peut être blessé et la dernière seconde est jouée au ralenti, au cinquième de la vitesse, pendant 1,6 seconde. Le titre du résultat vient seul au milieu de l'écran. Puis le jeu s'arrête, le titre monte à sa place et le tableau entre.

Le tableau garde le classement du Lot 13 et les deux panneaux du Lot 21. Un troisième panneau, VOTRE MATCH, dit ce que le joueur a fait.

| Ligne | D'où vient la valeur |
|---|---|
| Ratio éliminations sur morts | tableau des scores |
| Précision | tirs qui ont blessé un ennemi sur tirs partis |
| Éliminations à la tête | tirs confirmés à la tête qui ont éliminé |
| Meilleure série | plus longue suite d'éliminations dans une même vie |
| Tir le plus lointain | distance de la plus lointaine élimination par balle |
| Drapeaux pris | en Domination seulement |

Ces valeurs sont comptées par le contrôleur du joueur (`FShooterPlayerMatchStats`). L'expérience gagnée compte de zéro jusqu'à son total en 1,2 seconde et la barre de niveau se remplit avec elle.

REJOUER et RETOUR AU MENU ferment un voile noir en 0,3 seconde avant de charger. Pour une nouvelle partie le voile nomme la carte en chargement.

### Vérification en jeu

| Sonde | Résultat |
|---|---|
| `streaks`, depuis la crête de Quarry Outpost R4 | 5 sur 5, drone vu à 94 m puis reparti, avion suivi sur 781 m, 45 débris au plus, groupe éliminé |
| `armeddrone`, depuis la crête de Quarry Outpost R4 | 3 sur 3, prêt à la septième élimination et pas à la sixième, vol à 43 m au dessus du joueur, 26 balles tirées, trois ennemis à découvert éliminés au nom du joueur, série passée de 7 à 9 |
| `replay` | 5 sur 5, 10 pistes, rediffusion de 4,4 secondes, 11 marionnettes, 59 tirs rejoués, écran de mort ensuite |
| `endscreen` | 6 sur 6, titre seul sous un ralenti à 0,2, pause ensuite, compteur de 0 à 400, précision affichée égale à la précision mesurée, nouvelle partie après REJOUER |

## Lot 24, deux armes de plus

Le Lot 24 ajoute deux déblocages après le viseur reflex du niveau 6. Le fusil à pompe PA-12 vient au niveau 7, comme troisième arme de la classe Éclaireur. La mitrailleuse légère MLR-46 vient au niveau 8, comme troisième arme de la classe Assaut. Les deux se débloquent comme l'AK-47 et l'AKS-74, en montant de niveau, et l'écran des classes les montre verrouillées avec leur niveau tant qu'il n'est pas atteint.

| Niveau | Déblocage | Effet |
|---|---|---|
| 7 | PA-12 | fusil à pompe de la classe Éclaireur, huit plombs, mortel de près, faible au delà de 15 m |
| 8 | MLR-46 | mitrailleuse légère de la classe Assaut, bande de 100 coups, plus lente à porter et à épauler |

Le viseur reflex et le silencieux se montent sur les deux. La poignée se monte sur la mitrailleuse mais pas sur le fusil à pompe, dont la main gauche tient la pompe, et l'armurerie l'écrit MAIN SUR LA POMPE.
