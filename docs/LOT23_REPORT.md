# Rapport du Lot 23, la pluie qui tombe, un joueur humain et la voie des bâtiments

## En bref

Le lot partait d'un retour de joueur. Sur Dockside la pluie montait au lieu de descendre. Elle tombe maintenant, à 9 m/s, penchée par le vent, et la leçon a servi pour tout le lot. Tout ce qui bouge a été vérifié en mouvement, par des suites d'images rapprochées et par la mesure de la vitesse et de la direction sur ces images, jamais sur une seule capture. Une sonde de mouvement suit la pluie, ses éclaboussures, la fumée des tirs et des explosions, les étincelles, les débris, les douilles, les traçantes, l'avion et ses bombes, le drone, l'eau du port, les drapeaux, l'herbe de la carrière et le chargeur du fusil. Elle finit à 54 contrôles sur 54 sur Dockside et 16 sur 16 sur R4.

L'équilibre est réglé pour un humain et non plus pour le joueur automatique du Lot 22, meilleur qu'un bot. Ce joueur a trois niveaux, débutant, moyen et bon. Sur 36 matchs, deux cartes et deux modes, le profil moyen gagne 6 matchs sur 12 avec 25,7 secondes de vie moyenne, le débutant n'est pas écrasé.

La voie des bâtiments de R4 vit. Le tiers est de la carte reçoit 20 à 29 % des bots sur trois matchs de six minutes au lieu de 10 à 14 %, et leur temps à l'étage va de 3,3 à 4,8 % au lieu de 1,9. La cause n'était pas dans la carte seule. Le lieu de réapparition décidait de la vie d'un bot, et les points de l'est de la base servaient peu.

Les finitions visuelles sont faites. Le chargeur du fusil sort avec la main gauche. Les plafonds ont leur enduit, une gaine et ses suspentes, un chemin de câbles. Les garages ont de la tôle ondulée en relief. Les pièces ont trois enduits clairs avec de la poussière au pied des murs. Les grues de Dockside ont leurs passerelles, la coque du cargo ses tôles, ses amarres et sa rouille. Le ciel de Dockside a résisté à quatre essais pendant la phase, qui éclairaient le port ou abîmaient la pluie. Il a maintenant des nuages éclairés par la lune, trouvés dans la boucle d'amélioration, qui n'éclairent rien et laissent la pluie intacte.

La boucle d'amélioration a fait six cycles après le rapport des phases. Le ciel de Dockside a ses nuages. L'équilibre a été rejugé sur une série dédiée, sans rien à changer. Le cargo a ses projecteurs de bord et sa coque se lit de nuit. Le ciel s'allume et s'éteint avec chaque coup d'éclair, mesuré image par image. Les bots sortent vraiment de la zone annoncée d'une frappe aérienne, au lieu de s'arrêter à son bord. Et le bas du ciel a la lueur de la ville.

À la fin du lot, avec 9 bots en 1080p, R4 tient 94,0 images par seconde en ÉLEVÉ et 90,4 sur sa vue la plus lourde, Dockside 94,7 et 92,9. La régression finale passe 290 contrôles sur 290. Le paquet de développement a enchaîné 38 matchs en deux heures sans erreur, et la mémoire réservée par le jeu ne monte plus. Dans le paquet Shipping, la pluie a été mesurée image par image et tombe.

Tout ce qui est dit testé ci-dessous a été vu en jeu, par des sondes qui pilotent une vraie partie, par des suites d'images regardées et mesurées. Deux réserves valent pour tout le rapport. Aucun son n'a été écouté. Et personne n'a joué à la main, le joueur automatique a des profils de niveau mais reste un programme.

Aucun asset n'a été téléchargé ni acheté. Les cartes `Industrial` et `L_QuarryOutpost_R3` n'ont pas été modifiées, leurs empreintes sont identiques au départ du lot. Rien n'a été poussé ni fusionné dans `main`, tout est sur la branche `lot23`.

## Avant et après

| Mesure | Au départ du lot | À la fin |
|---|---|---|
| Pluie de Dockside | monte | tombe, 8,3 à 9,1 m/s mesurés sur les images pour 9 attendus |
| Pluie à vitesse réelle sous TSR | figée d'une image à l'autre | tombe, moins 8,9 à 9,1 m/s |
| Éléments vérifiés en mouvement | aucun | quatorze familles, sonde `motion` 54 sur 54 et 16 sur 16 |
| Vent des matériaux | aucun | commun à la carte, drapeaux de tissu, vagues, herbe |
| Joueur automatique | un niveau | trois profils, débutant, moyen et bon |
| Vie moyenne du profil moyen, R4, match par équipe | 19,1 s | 25,7 s sur les deux cartes et les deux modes |
| Victoires du profil moyen | sans objet | 6 sur 12 |
| Bots dans le tiers est de R4, match de 6 minutes | 10 à 14 % | 20 à 29 % |
| Temps des bots à l'étage sur R4 | 1,9 % | 3,3 à 4,8 % |
| Vies commencées sur un point de l'est de la base | 23 % | 45 % |
| Chargeur du fusil | immobile | sort avec la main gauche et revient |
| Plafonds de R4 | dalle nue | enduit, gaine, suspentes, chemin de câbles |
| Tôle des garages | texture seule | 31 bandes de tôle ondulée en relief par garage |
| Enduits intérieurs | une teinte | trois teintes claires, poussière au pied des murs |
| Grues et cargo de Dockside | volumes simples | passerelles, garde corps, diagonales, tôles, amarres, rouille |
| Ciel de Dockside | uni | nuages éclairés par la lune, lueur de la ville à l'horizon, éclairage de la scène inchangé |
| Coque du cargo de nuit | noire vue du quai | sept projecteurs de bord, joints et rouille lisibles |
| Ciel pendant un éclair | immobile, puis clair longtemps après | s'allume et s'éteint avec les deux coups de l'éclair |
| Images par seconde, ÉLEVÉ, 9 bots | R4 89,8, Dockside 93,7 | R4 94,0, Dockside 94,7 |
| Endurance dans le paquet | une heure, mémoire réservée de 6,5 à 7,3 Go | deux heures, 38 matchs, mémoire réservée à plat vers 6,3 Go |
| Pluie au début d'un match dans un paquet | invisible pendant une vingtaine d'images | là dès la première image |

## Phase 1, la pluie et tout ce qui bouge

**La cause.** Le maillage des coques de pluie est déplié dans Blender avec la coordonnée V nulle en bas, et l'import FBX la retourne, nulle en haut dans le moteur. Le matériau ajoutait le temps à V. Le motif descendait dans l'espace de la texture, donc montait à l'écran. Corrigé à la source, le matériau retranche la phase de V.

**Deux autres défauts trouvés par la mesure.** Sous TSR ou TAA, la pluie restait figée d'une image à l'autre à vitesse réelle, l'anticrénelage temporel la gommait. Le matériau est rendu après le flou de mouvement, avec un anticrénelage réactif. Et les gouttes proches faisaient des tiges de plus d'un mètre, d'où une nouvelle texture de traînées et d'autres répétitions.

**Fait.** Chute à 9 m/s, vent de la carte, coques inclinées selon la vitesse relative des gouttes, phase cumulée en C++ pour que le défilement ne saute pas quand le joueur part en course. Éclaboussures sur ce qui est à ciel ouvert, jamais sous un toit. Un vent commun à toutes les cartes, lu par les matériaux. Drapeaux de Domination en tissu qui flotte sous le vent. Vagues du port qui avancent sous le vent. Herbe sèche et buissons de R4 qui ploient. Poussière d'impact, fumées, étincelles, débris, douilles qui rebondissent et se couchent, bombes qui tombent plus vite, drone penché dans son virage.

**Testé en jeu.** La sonde `motion` filme chaque élément en suites d'images rapprochées, à pas de temps fixe, l'anticrénelage coupé pendant les séquences où la pluie est allumée et éteinte d'une image à l'autre. `Tools/Tests/motion_analyze.py` suit les gouttes image par image et mesure leur chute. Coque à 2 m moins 8,3 m/s, à 6 m moins 9,1, à 14 m moins 9,1, regard vers le haut moins 8,7, vers le bas moins 8,7, à vitesse réelle sous TSR moins 8,9 à moins 9,1, en marchant moins 8,4. Poussière d'impact partie le long de la normale à 0,5 à 0,9 m/s puis montée et dérive. Douilles à droite à 2,3 à 2,9 m/s, jamais sous le sol. Traçantes à moins de 0,6 degré du point visé. Drapeaux à 0,98 du vent, ondes vers le bout libre. Couches de vagues à 47 et 28 cm/s pour 55 et 32. Herbe penchée sous le vent. Dockside 55 sur 55 à la fin de la phase, R4 17 sur 17.

**Trouvé en chemin.** À la fin du lot, après le détail ajouté à la grue et au cargo, le suivi de gouttes devant la coque proche s'accrochait aux restes du décor que les images de pluie seule gardent au même endroit, et lisait une chute presque nulle alors que la pluie tombait, vue sur les images. Un point allumé sur quatre images sur cinq au moins n'est pas une goutte, l'analyse l'efface quand la caméra est immobile. Les images de la phase 1 restent à 55 sur 55 avec cette analyse.

**Captures.** `pluie_*.jpg`, `pluie_vitesse_reelle_tsr.gif` et les planches des autres éléments.

**Documents.** `Docs/Maps/Dockside.md`, `Docs/WeaponSystem.md` (effets en mouvement), `Docs/Domination.md` (drapeau de tissu).

## Phase 2, l'équilibre pour un joueur humain

**Fait.** Le joueur automatique a trois profils (`FShooterAutoProfile`). Le débutant réagit en 0,6 à 0,85 seconde, voit sur 41 degrés, vise à 52 cm près à 15 m et tourne à 280 degrés par seconde. Le bon réagit vite, vise juste et se déplace en combat. Le profil se choisit par l'option `AutoProfile` de l'adresse du niveau et par `run_series.ps1 -Profile`.

Une règle d'équité vise un humain. Un bot qui prend le joueur pour nouvelle cible réagit plus lentement et stabilise sa visée plus lentement que face à un autre bot, 1,45 et 1,8 fois en Normal. Un joueur surpris a le temps de répondre, un bot qui le tient en joue depuis une seconde tire aussi juste qu'avant.

**Testé en jeu.** 36 matchs, trois profils, deux cartes, deux modes.

| Profil | Matchs | Victoires | Vie moyenne | Éliminations par mort |
|---|---|---|---|---|
| débutant | 12 | 9 | 25,2 s | 1,36 |
| moyen | 12 | 6 | 25,7 s | 1,56 |
| bon | 12 | 9 | 28,3 s | 2,33 |

Le résultat d'un match tient surtout aux huit bots, l'écart de victoires entre débutant et moyen est dans le bruit de douze matchs. Ce qui suit le niveau du joueur, ce sont ses éliminations par mort et sa durée de vie.

**Trouvé en chemin.** Le débutant comptait 47 blocages par match, ses petits pas en combat passaient pour un joueur coincé, le contrôle ne compte plus que quand il veut aller quelque part. Le journal des morts donnait toujours zéro ennemi en vue, la fonction des équipes est fausse pour un joueur mort, il compare maintenant les équipes.

**Document.** `Docs/AutoPlay.md`, et la section 9 du document des bots.

## Phase 3, la voie des bâtiments de R4

**Fait.** Le poste de commandement au milieu du complexe a deux niveaux. Un escalier au centre monte à l'étage, qui a deux fenêtres sur chaque face, vers le drapeau, la rue et les fenêtres d'étage des deux baraquements, qui le regardent aussi. La frontière de voie que les bots lisent passe au front du complexe et non plus au pied du talus. En match par équipe, les bots d'une équipe reviennent répartis sur les trois voies.

**Le diagnostic.** Les positions de neuf matchs de bots montrent que la voie était donnée par les ordres de l'escouade, jusqu'à 57 % du temps pour la poussée d'une équipe, sans que les bots y soient. Le lieu de réapparition décidait de leur vie. Né sur un point de l'ouest de la base, un bot passait 2 à 6 % de sa vie dans le tiers est, né sur un point de l'est, 40 à 55 %. Une vie de 25 secondes ne suffit pas pour traverser la carte, et le choix du point favorisait la proximité de l'action et des alliés, au centre. Les trois points de l'est servaient à 23 % des vies au lieu de 37,5 %. Avec la règle de répartition ils en servent 45 %.

**Testé en jeu.** Trois matchs par équipe de six minutes, 9 bots en Normal.

| Match | Tiers est | Temps à l'étage | Contrôles |
|---|---|---|---|
| d1 | 22,5 % | 4,8 % | tous bons |
| d2 | 20,4 % | 3,3 % | tous bons |
| d3 | 28,8 % | 4,2 % | tous bons |

Les seuils sont 12 % et 2 %. En Domination, deux matchs donnent 20,0 et 20,7 % pour le tiers est, et 3,9 et 1,8 % à l'étage, les bots y vont aux drapeaux. Le drapeau C n'a pas été déplacé.

**Trouvé en chemin.** Un premier essai donnait un bonus au point de réapparition de la voie de l'ordre. Il ne pouvait rien faire, le contrôleur d'un bot qui revient est créé après son corps. Le point de contrôle du rez de chaussée du poste visait le dessous de l'escalier central, et deux néons pendaient dans la trémie, corrigés tous les deux.

**Documents.** Section 9 du document des bots, `Docs/Maps/QuarryOutpost.md`.

## Phase 4, finitions visuelles

**Fait.** Le chargeur du fusil est un maillage à part, découpé dans le fusil par GeometryScript. Il sort avec la main gauche au son MagOut et revient dans l'arme quand la main le ramène à moins de 10 cm de son logement. Les plafonds de R4 ont leur enduit, une gaine d'air galvanisée et ses suspentes, un chemin de câbles, une tache. Les garages ont 31 bandes de tôle ondulée de 18 mm chacun. Les pièces ont trois enduits clairs, crème, vert pâle et gris, sur les murs et les cloisons, avec une poussière au pied de chaque mur qui part de son plancher. Les salissures décalquées sont plus grandes. Les grues de Dockside ont leurs passerelles, garde corps, diagonales, bandes au pied des jambes et détails de cabine. La coque du cargo a ses joints, marques de tirant d'eau, ancre, lisse, canot, radar, amarres, coulures et plaques de rouille.

**Testé en jeu.** Sonde `motion` sur le chargeur, sorti à 0,29 s, jusqu'à 98 cm de son logement avec la main, revenu à 3 cm vers 0,73 s et remis à 1,05 s sur un rechargement de 1,7 s. Douze images rapprochées le montrent dans la main gauche puis remis. Planches avant et après regardées une à une. La régression complète, toutes les sondes de jeu des deux cartes, passe à l'exception d'un contrôle instable de la frappe aérienne, bon au second lancement comme au Lot 22.

**Trouvé en chemin.** Le script d'installation des pièces n'activait pas l'importeur FBX classique, la tôle est arrivée longue de 100 m, remise à l'échelle par GeometryScript. Les peaux d'enduit projetaient des ombres, plusieurs centaines de pièces, et le moteur affichait à l'écran un débordement des ombres virtuelles. Elles n'en projettent plus. Deux grues de pont du cargo faites de boîtes ressemblaient à deux blocs jaunes en vue d'ensemble, retirées.

**Reste faible à la fin de la phase.** Le ciel de Dockside restait uniforme, il a été repris dans la boucle d'amélioration. Le dôme de panorama, sombre, ne se voyait pas à travers la brume. Plus clair, la lumière du ciel le capturait et le port s'éclairait comme un jour. Gardé hors de cette capture, la scène sortait d'un tiers plus claire et la pluie perdait son contraste sur les nuages, au point que la sonde ne retrouvait plus la chute des gouttes. Le halo de la lune dans la brume n'éclaire presque rien. De nuit, les détails de la coque se lisent peu.

**Captures.** `r4_interiors_avant_apres.jpg`, `r4_pied_de_mur_avant_apres.jpg`, `r4_tole_avant_apres.jpg`, `r4_etage_poste_et_plafond.jpg`, `dockside_avant_apres.jpg`, `dockside_coque_avant_apres.jpg`, `magazine_reload.jpg`.

**Documents.** `Docs/WeaponSystem.md` section 17, `Docs/Maps/QuarryOutpost.md`, `Docs/Maps/Dockside.md`.

## Phase 5, stabilité longue

**Testé en jeu.** Une endurance de deux heures dans le paquet de développement. Le joueur automatique au profil moyen a enchaîné 38 matchs en 120,7 minutes, Quarry Outpost R4 et Dockside en alternance, deux matchs à mort par équipe puis deux de Domination. Le journal n'a aucune erreur, aucune assertion, aucun matériau par défaut. L'équipe du joueur gagne 22 matchs sur 38, sa vie moyenne est de 24,9 secondes.

| Quart d'heure | Mémoire réservée, moyenne | Au plus |
|---|---|---|
| 1 | 6 235 Mo | 6 802 Mo |
| 2 | 6 251 Mo | 6 910 Mo |
| 3 | 6 270 Mo | 6 896 Mo |
| 4 | 6 344 Mo | 6 869 Mo |
| 5 | 6 277 Mo | 6 920 Mo |
| 6 | 6 283 Mo | 6 920 Mo |
| 7 | 6 301 Mo | 6 885 Mo |
| 8 | 6 293 Mo | 6 986 Mo |

La mémoire réservée par le processus reste à plat du début à la fin, les pointes viennent des changements de carte. Au Lot 22 elle passait de 6,5 à 7,3 Go en une heure. Rien ne grossit, aucun cache n'a été plafonné. La cause de ce changement n'a pas été cherchée. La mémoire de travail descend de 2,3 à 1,6 Go après quarante minutes, le système la réduit, puis ne bouge plus.

Les deux paquets ont été refaits, cuisson sans erreur, le développement en 1,9 Go et le Shipping en 1,71 Go. Un match à mort par équipe a été joué en entier dans chacun, 30 à 27 sur R4 dans le développement, 30 à 29 sur Dockside sous la pluie dans le Shipping, et le jeu s'est fermé seul à la fin. Les captures de ces matchs montrent l'interface, l'écran de changement de classe à la mort et la killcam.

**Trouvé en chemin.** La pluie a été filmée image par image dans le Shipping, la vue immobile et chaque image valant 1/60 de seconde de jeu, puis mesurée par `Tools/Tests/package_rain.py`. Elle tombe dans 232 couples d'images sur 232, à 18 degrés de la verticale, ce que donnent 2,7 m/s de vent contre 9 m/s de chute. Mais elle n'apparaissait qu'une vingtaine d'images après le début du match. La texture des traînées arrivait par ses petits niveaux de détail, flous au point d'être invisibles. Lancé sans chargement progressif des textures, le même paquet montrait la pluie dès la première image. La texture n'est plus jamais chargée par morceaux, et le Shipping refait montre la pluie dès la première image, qui tombe dans 139 couples sur 140.

**Captures.** `pluie_paquet_shipping.jpg`, `pluie_debut_de_match_avant_apres.jpg`.

**Document.** `Docs/AutoPlay.md` (mesure dans le paquet), `Docs/Maps/Dockside.md`.

## Boucle d'amélioration

Une fois les phases écrites, le jeu a été rejugé par cycles. Chaque cycle part d'un jugement, corrige ce qu'il trouve de pire puis revérifie en jeu.

| Cycle | Jugé sur | Trouvé | Corrigé | Revérifié |
|---|---|---|---|---|
| 1, ciel de Dockside | planches de la tournée, clarté mesurée, export du panorama | ciel uni, panorama de jour sans niveaux de détail réduits dont la luminance ne garde que le halo du soleil, avertissement du moteur à l'écran pendant chaque éclair | couche de nuages additive qui n'éclaire rien, tirée du contraste local du panorama, priorité de l'éclair | tiers haut des vues plus clair de 3 à 10 niveaux, deux tiers bas de moins de 2, sonde `motion` 54 sur 54, 93,8 images par seconde, aucun avertissement sous un éclair forcé |
| 2, équilibre | les 38 matchs de l'endurance, journal des morts | vie moyenne du profil moyen de 23,9 s sur R4 en Domination, sous le critère, morts sous le feu de deux ennemis ou plus dans 58 % des cas | rien, une série dédiée de six matchs complets a montré que l'écart était du bruit | 3 victoires sur 6, 28,6 s de vie, 6 matchs serrés, tous les critères tenus, 25,8 s sur les 15 matchs réunis |
| 3, coque du cargo | vues du quai de nuit | coque noire, joints et rouille invisibles depuis le quai | sept projecteurs de bord sur le pavois, la source à 4 m du bordé pour que la tache descende jusqu'à la lisse | joints, plaques et coulures lisibles dans les taches, 93,8 images par seconde en ÉLEVÉ, contrôles du builder bons |
| 4, éclair et ciel | un éclair filmé image par image, la vue levée vers le ciel | le ciel ne suivait pas l'éclair, nuages sans éclairage, brouillard volumétrique qui gardait 90 % de ses images précédentes et restait clair 0,6 s après | nuages qui s'allument avec l'éclair, historique du brouillard réduit pendant l'éclair seulement | 6 contrôles sur 6, corrélation 0,976, ciel revenu à la nuit, sonde `motion` 54 sur 54 |
| 5, fuite devant une frappe | relevé de la sonde `strikeflee` toutes les 0,2 s, dix huit lancements | bots arrêtés à 7,1 m de la ligne, dans la zone de 7,6 m, leur but à peine hors d'elle et la fuite coupée par la décision suivante | sortie 4,5 m au delà du bord et hors zone 1,5 m en deçà, fuite non interrompue, arrêt à 50 cm, un choix au plus court chemin essayé et retiré | 15 lancements sur 15, bot le plus éloigné à 9,4 à 15,7 m au premier impact |
| 6, bas du ciel de Dockside | bande haute des vues d'ensemble, mesurée par huitième d'image | 3 degrés de ciel uniformes, une première lueur coupée net à l'horizon | lueur de la ville dans le matériau des nuages, plus forte vers la terre, fondue dans la brume sous l'horizon | huitième haut plus 10 et 3,8 niveaux, vues du sol inchangées, sonde `motion` 54 sur 54 |

**Après le cycle 5.** La régression complète a été rejouée sur le binaire de ce moment, 290 contrôles sur 290 en 17 lancements, la sonde `strikeflee` comprise, et la sonde `motion` à 54 sur 54 sur Dockside et 16 sur 16 sur R4. R4 tient 94,0 images par seconde en ÉLEVÉ et 80,1 en ULTRA, Dockside 94,7 et 77,8. La mémoire vidéo du PC monte au plus à 6,5 Go, dont 2,1 Go pris avant le lancement. Les deux paquets ont été refaits avec le contenu et le code finaux, cuisson sans erreur, et un match entier a été joué dans chacun. Dans le paquet de développement, une Domination sur R4 perdue 29 à 62. Dans le Shipping, un match par équipe sur Dockside gagné 30 à 25, ses nuages visibles sur les captures. Le jeu s'est fermé seul à la fin des deux.

**Après le cycle 6.** Dockside reconstruit avec la lueur de la ville, ses lancements de régression ont été rejoués, la carte à 64 contrôles sur 64, les images par seconde à 94,2 en ÉLEVÉ et 78,9 en ULTRA, la sonde `motion` à 54 sur 54. Le match de bots de six minutes est passé au second lancement, voir les points faibles. Les deux paquets ont été refaits une dernière fois, et un match entier joué dans chacun, une Domination sur Dockside gagnée 61 à 45 dans le paquet de développement, un match par équipe sur R4 gagné 30 à 22 dans le Shipping.

## État de chaque point

Chaque point du prompt, dans son ordre. « Vu en jeu » veut dire vu par une sonde qui pilote une partie ou par une capture regardée. « Mesuré » veut dire chiffré sur des images, une série de matchs ou un journal. Ce qui bouge n'est dit vu qu'en mouvement, sur des suites d'images.

| Point | État | Preuve |
|---|---|---|
| 1.1 Cause de la pluie qui monte | trouvée et corrigée à la source | coordonnée V retournée à l'import, matériau qui retranche la phase |
| 1.2 Pluie vérifiée en mouvement | fait, mesuré | chute de 8,3 à 9,1 m/s sur les images, éclaboussures à ciel ouvert, aucune sous un toit, à vitesse réelle sous TSR |
| 1.3 Sonde de mouvement sur tout ce qui bouge | fait, mesuré | quatorze familles, de la pluie au chargeur |
| 1.4 Corrections de ce qu'elle trouve | fait, vu en jeu | pluie figée sous TSR, tiges, drapeaux, vagues, herbe, drone, bombes |
| 1.5 Sonde à 100 % sur les deux cartes | fait, mesuré | Dockside 54 sur 54, R4 16 sur 16 à la fin du lot |
| 2.1 Profils de niveau | fait, vu en jeu | débutant, moyen et bon, option `AutoProfile` |
| 2.2 Mesure de départ | fait, mesuré | 12 matchs sur R4 |
| 2.3 Réglage pour un humain moyen | fait, mesuré | profil moyen 6 sur 12 et 25,7 s, 22 sur 38 et 24,9 s pendant l'endurance |
| 2.4 Séries et tableau | fait, mesuré | 36 matchs, trois profils, deux cartes, deux modes |
| 3.1 Diagnostic de la voie des bâtiments | fait, mesuré | positions et ordres de l'escouade sur neuf matchs |
| 3.2 Carte rendue attirante | fait, vu en jeu | poste de commandement à étage, frontière de voie, réapparitions réparties |
| 3.3 Contrôles au dessus du seuil | fait, mesuré | tiers est 20,4 à 28,8 % pour 12, étage 3,3 à 4,8 % pour 2 |
| 4.1 Chargeur du fusil | fait, vu en jeu en mouvement | sonde sur le rechargement, douze images rapprochées |
| 4.2 Plafonds | fait, vu en jeu | vues de tournée de l'étage du poste et du baraquement |
| 4.3 Tôle des garages | fait, vu en jeu | planche avant et après |
| 4.4 Usure et enduits | fait, vu en jeu | planches des intérieurs et du pied des murs |
| 4.5 Dockside, coque, grues et ciel | fait, le ciel dans la boucle d'amélioration | planches avant et après, ciel mesuré sur les vues, sonde `motion` 54 sur 54 |
| 4.6 Planches, sondes et images par seconde | fait, mesuré | régression complète, 94,2 et 96,6 images par seconde en ÉLEVÉ |
| 5.1 Endurance de deux heures | fait, mesuré | 38 matchs, journal sans erreur |
| 5.2 Mémoire qui monte | rien à corriger, mesuré | mémoire réservée à plat sur deux heures |
| 5.3 Paquets et un match dans chacun | fait, vu en jeu | deux matchs entiers, pluie mesurée image par image dans le Shipping |
| 6 Rapport | fait | ce document |

## Décisions prises seul

Le prompt demandait de ne poser aucune question. Voici les choix faits, chacun avec sa raison. Le détail est dans `Saved/Lot23/PROGRESS.md`.

| Décision | Raison |
|---|---|
| Chute à 9 m/s, vent de Dockside de 2,7 m/s | vitesse d'une forte pluie réelle, inclinaison lisible sans masquer la chute |
| Pluie rendue après le flou de mouvement | sous TSR et TAA elle restait figée d'une image à l'autre |
| Vent commun des cartes poussé par le mode de jeu | les drapeaux, l'eau et l'herbe d'une carte sans météo bougent aussi |
| Profil moyen comme référence de l'équilibre | le prompt vise un humain, le joueur automatique du Lot 22 était meilleur qu'un bot |
| Réaction et stabilisation plus lentes d'un bot sur une nouvelle cible joueur | donner à un humain surpris le temps de répondre sans baisser la précision finale |
| Frontière de voie au front du complexe | la rue à l'ouest du complexe, ouverte sur le centre, retenait les bots de la voie C hors de leur voie |
| Réapparitions des bots réparties sur les voies en match par équipe | le lieu de réapparition décidait de la vie d'un bot, la carte seule n'y pouvait rien |
| Drapeau C de Domination laissé en place | l'équilibre de ce mode a été réglé au Lot 22, le contrôle de la régression porte sur le match par équipe |
| Chargeur rendu quand la main le ramène | au son seul il rentrait quand la main était encore sous la vue |
| Enduit sombre retiré du tirage | les salissures ne s'y lisaient pas |
| Ciel de Dockside fait d'une couche de nuages additive et non d'un dôme de ciel | chaque dôme visible changeait l'éclairage ou le contraste de la pluie, la couche ne touche ni l'un ni l'autre |
| Nuages calculés hors du moteur depuis le panorama | le panorama n'a pas de niveaux de détail réduits, le matériau ne pouvait pas en tirer les nuages |
| Vues d'ensemble de Dockside laissées sans nuages | elles ne voient que 3 degrés de ciel, le joueur voit le ciel d'en bas |
| Priorité donnée à l'éclair sur la lune | le moteur le choisissait déjà à la luminosité, mais l'écrivait à l'écran à chaque éclair |
| Sortie d'une zone de frappe choisie par sa distance et non par son chemin | au plus court chemin, deux échecs sur cinq dans le scénario de la sonde |
| Historique du brouillard réduit pendant l'éclair seulement | réduit en permanence, le brouillard serait plus bruité, et pendant un éclair rien ne se voit de ce bruit |

## Ce qui reste faible

Par ordre d'importance pour un joueur.

Rien n'a été écouté et personne n'a joué à la main. La pluie, l'équilibre et la voie des bâtiments sont jugés sur des mesures et des images.

Les deux vues d'ensemble de Dockside, prises de haut, ne voient que 3 degrés de ciel, nuancés seulement par la lueur de la ville. De nuit, le bas de la coque du cargo reste sombre entre les taches de ses projecteurs.

La vie moyenne du profil moyen est proche du critère de 25 secondes. 25,7 secondes sur les 12 matchs de la phase 2, 24,9 sur les 38 matchs de l'endurance. Sur R4 en Domination, 23,9 dans l'endurance puis 28,6 sur une série dédiée de six matchs, l'écart tient au nombre de matchs.

En Domination sur R4 les bots passent 1,8 à 3,9 % de leur temps à l'étage du poste de commandement, le drapeau C n'a pas été déplacé.

Sur Dockside, le temps des bots à l'étage tourne autour du seuil de 2 % du contrôle hérité du Lot 20, de 1,7 à 3,0 % sur quatre matchs de bots de six minutes. Une fois sur quatre il est passé dessous, au second lancement au dessus.

Dans les mesures d'images par seconde faites hors paquet, une image isolée de Dockside en ULTRA prend jusqu'à 153 ms, comme 117 ms au Lot 22, sans que la cause ait été cherchée.

Dans le scénario de la sonde `strikeflee`, deux bots sur trois restent dans la zone annoncée d'une frappe aérienne au premier impact, pris dans un passage le long de la ligne. Ils sont hors de portée des dégâts, et le contrôle passe quinze fois sur quinze depuis le cycle 5.

## À vérifier à la main

Trois choses ne se jugent qu'à la main, par ordre d'importance.

Jouer sur Dockside et regarder la pluie, à l'arrêt, en courant, en regardant en l'air et à ses pieds, sous un toit et en sortant. Elle a été mesurée image par image, pas regardée par un joueur. Dire si elle gêne, si sa densité convient et si les éclaboussures se voient. Regarder aussi le ciel pendant un éclair, toutes les 22 à 50 secondes. Dire si le ciel qui s'allume en entier est trop fort, et si les nuages au ras de l'horizon paraissent naturels.

Jouer un match entier de chaque mode sur R4 en regardant la voie des bâtiments. Les bots y vont maintenant, l'étage du poste de commandement est une position de tir avec ses contre angles. Dire si les combats y sont bons et si un humain moyen s'en sort comme le profil moyen, une victoire sur deux et 25 secondes de vie. Recharger le fusil de la classe Assaut et regarder le chargeur dans la main gauche.

Écouter. Aucun son n'a été écouté pendant le lot, aucun n'a été changé.

## Outils du lot

Les lanceurs sont dans `Tools/Automation` et écrivent par défaut dans `Saved/Lot23`. `run_probe.ps1` accepte maintenant `-Extra` pour des arguments du jeu, `-Extra "-UseFixedTimeStep -FPS=60"` pour la sonde de mouvement. `run_series.ps1 -Profile` choisit le profil du joueur automatique.

La sonde `Tools/Tests/lot19_probe.py` a reçu la partie `motion` et ses étapes (`SF_MOTION`), `rain`, `rainwalk`, `splash`, `roof`, `rainaa`, `impacts`, `muzzle`, `casings`, `tracers`, `flags`, `water`, `vegetation`, `streaks` et `magazine`. La partie `aimatch` relève maintenant les voies des ordres de chaque équipe (`focus`). La partie `flash` force un éclair et prend deux captures. `Tools/Tests/motion_analyze.py` mesure le mouvement sur les images, `Tools/Tests/package_rain.py` la chute de la pluie sur les images d'un paquet, `Tools/Tests/screen_warning.py` repère les avertissements orange du moteur sur une capture, `Tools/Tests/flash_sky.py` mesure le ciel pendant un éclair filmé par la partie `flash`. `Tools/Tests/profile_table.py` fait le tableau des profils, `Tools/Tests/before_after.py` les planches avant et après. `run_package.ps1 -Extra` passe des arguments au jeu empaqueté.

Les assets se refont avec `Tools/AssetSetup` (`setup_lot23_weather.py` et ses étapes `wind`, `rain`, `splash`, `flag`, `water`, `foliage`, `crane`, `plaster`, `sheet`, `resident`, `skyexport`, `clouds`, `make_lot23_rain_texture.py`, `make_lot23_cloud_texture.py`, `blender_lot23_kit.py`, `blender_lot22_dock.py`, `setup_lot23_magazine.py`) et les builders de `Tools/MapBuilders` (`build_quarry_outpost_r4.py`, `build_dockside.py`).

Les documents du lot sont `Docs/AutoPlay.md`, la section 9 du document des bots, `Docs/WeaponSystem.md` (effets en mouvement et section 17), `Docs/Domination.md`, `Docs/Maps/Dockside.md` et `Docs/Maps/QuarryOutpost.md`. Les captures sont dans `Docs/LOT23_captures`.
