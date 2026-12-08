# Carte Dockside

Dockside est la deuxième carte de Strike Force, ajoutée au Lot 22. Un terminal à conteneurs tenu par un détachement militaire, de nuit et sous la pluie. Elle est faite pour du 5 contre 5 contre des bots, en match à mort par équipe et en Domination. Le niveau est `/Game/Maps/L_Dockside`, généré en entier par `Tools/MapBuilders/build_dockside.py`.

## Principe

La carte reprend ce qui a été validé sur Quarry Outpost R4 et change tout ce qui se voit. Le builder importe celui de R4 comme une bibliothèque (`SF_R4_LIBRARY=1`) et se sert de ses fonctions, bâtiments à vrais étages et vraies ouvertures, couverts avec leurs points pour les bots, pièces du kit, contrôles automatiques. Le sol est un quai plat, la lumière est celle d'une nuit de pluie, et quatre pièces seulement sont modélisées pour elle par script, la grue portique, le mât d'éclairage, la bitte d'amarrage et la coque sur laquelle la pluie est dessinée (`Tools/AssetSetup/blender_lot22_dock.py`).

L'axe d'attaque est l'axe Y. L'équipe 0 part du sud, l'équipe 1 du nord, et les deux moitiés sont le miroir l'une de l'autre, avec un habillage différent.

## Plan

| Voie | Emprise en X | Lieu | Combat |
|---|---|---|---|
| A | de 42 m ouest à 15,5 m ouest | le quai, entre l'eau et le parc | longue distance |
| B | de 15,5 m ouest à 13,5 m est | le parc à conteneurs | courte distance |
| C | de 13,5 m est à 42 m est | le terminal et ses bâtiments | moyenne distance |

La voie A longe l'eau. Un cargo amarré ferme la vue à l'ouest, sa coque coupée par une bande claire, un liston rouillé et une rangée de dalots, deux grues portiques ont leurs pattes dans la voie, des conteneurs sont posés en travers et un camion barre le milieu. Une clôture grillagée de 29 panneaux suit la bordure du quai. C'est elle que le joueur rencontre, le bloqueur invisible qui interdit l'eau est derrière.

La voie B est un parc de neuf blocs de conteneurs par moitié, sur trois rangs décalés. Les allées font 2,9 m et 4,1 m de large, aucune ligne droite ne va d'une base à l'autre. Une rue traverse le milieu de la carte sous un mât d'éclairage de 16 m.

La voie C a trois bâtiments. Un bureau de deux étages par moitié, fenêtres vers le milieu, un atelier à un niveau avec une baie, et le poste de garde au centre, quatre portes et, depuis le Lot 24, un étage. Chacun porte son enseigne, `PORT OFFICE`, `WORKSHOP` et `GATE HOUSE`, dessinée pour la carte par `Tools/AssetSetup/make_lot22_dock_textures.py`. Chaque bureau a un poste de travail par étage, bureau d'acier, écrans et étagère, placés hors du passage des portes.

Au Lot 24 le poste de garde a pris un étage, sur le modèle du poste de commandement de R4 qui occupe la même place dans sa voie, avec les mêmes pièces et les mêmes meubles. Un escalier au milieu de la pièce du rez de chaussée monte à une salle qui a deux fenêtres sur chaque face, vers le drapeau C à 5 m à l'est, la cour, la rue et les bureaux. Les seuls étages de la carte étaient jusque là ceux des bureaux, près des bases et loin des drapeaux. Chaque étage a maintenant deux points hauts pour les bots au lieu d'un.

Au Lot 24, cycle 47, le camion arrêté à l'est du poste de garde a reculé de 2 m vers l'est, de x 3600 à 3800 (`Tools/MapBuilders/fix_dock_truck.py` pour la carte sauvée, le constructeur le pose au même endroit). Le drapeau C était dans un couloir de 4,1 m entre le mur est du poste de garde et le camion, fermé au nord par l'atelier, et la vue d'un joueur qui le tenait rencontrait un mur ou le camion à moins de 3 m sur la plus grande part de l'image, quelle que soit sa direction. Le couloir fait maintenant 6,1 m et la bande à l'est du camion garde 1,5 m jusqu'au pied des murs en T de la limite. Depuis cinq places de la zone, les directions dégagées passent de 2 à 7 à 8 à 11 et la moyenne des lignes arrêtées à moins de 3 m de 3 à 4,5 à 1 à 1,75, aucun chemin depuis le drapeau n'est perdu ni allongé. Dans deux matchs où le joueur automatique est attiré au drapeau C, 156 et 168 s dans sa zone, les images bouchées à moins de 3 m y tombent de 41 à 13.

Les couverts bas du quai et de la cour du terminal sont des barrières de béton. Les paniers de sable de Quarry Outpost R4 n'avaient rien à faire sur un port.

Chaque base est fermée par un mur à six sorties, deux par voie, chacune derrière une chicane. Aucune ligne de vue ne relie les deux zones de départ. Les huit départs de chaque base sont au fond de la base, à 3 m au moins derrière la rangée de chicanes. Ils étaient à 1,8 à 2,6 m jusqu'au cycle 16 de la boucle d'amélioration du Lot 24, et plus de la moitié des réapparitions des matchs de revue commençaient face à un mur en T. Le builder mesure la vue libre devant chaque départ à hauteur des yeux (`SPAWN VIEW`), de 2,95 à 7,25 m.

## Lumière et météo

La lune donne 0,2 lux, froide, sans disque visible. Le ciel est presque noir et une brume porte la lumière des lampes. Les lampadaires sont au sodium, orange, les projecteurs des grues et du mât sont blancs et froids, les pièces ont leurs lampes chaudes. Le sol est un asphalte mouillé et un béton mouillé, lisses et sombres, qui renvoient les lampes.

L'acteur `AShooterWeather`, posé par le builder, fait le temps qu'il fait. Sa valeur `BotSightScale`, 0,7, dit aussi comment les bots voient sous cette pluie de nuit, une portée de vue et une vitesse de repérage réduites d'autant. Trois coques de traits de pluie entourent l'œil du joueur, à 2 m, 6 m et 14 m. Ce sont des surfaces translucides ordinaires, ce qui se trouve devant une coque la cache, une pièce ne montre donc la pluie qu'à travers ses fenêtres. La coque la plus proche s'efface quand quelque chose couvre la tête du joueur, et le son de la pluie baisse alors. Un éclair tombe toutes les 22 à 50 secondes, une lumière blanche de quelques dixièmes de seconde suivie de son tonnerre. Rien de tout cela ne touche au jeu, ni collision ni effet sur les bots.

### La pluie au Lot 23

Jusqu'au Lot 22 la pluie montait. Le maillage des coques est déplié dans Blender avec la coordonnée V nulle en bas, et l'import FBX la retourne, nulle en haut dans le moteur. Le matériau ajoutait le temps à V, le motif montait donc le long des coques. Le matériau soustrait maintenant le défilement (`setup_lot22_dock.py`, fonction `build_rain`).

La chute se fait à la vitesse d'une forte pluie, 9 m/s. Le défilement des traînées est une phase que l'acteur ajoute à chaque image, d'après la vitesse des gouttes et la longueur du motif sur chaque coque, ce qui évite tout saut quand la vitesse change. Les coques s'inclinent le long de la vitesse des gouttes vue par le joueur, la chute, le vent de la carte (2,6 m/s vers l'est, depuis la mer) et le mouvement du joueur, si bien qu'un joueur qui court reçoit la pluie de face. Les traînées sont courtes, de 12 à 35 cm sur la coque la plus proche (`T_Dock_RainDrops`), elles faisaient plus d'un mètre. Le matériau est dessiné après l'anticrénelage temporel, qui sinon gardait les traînées des images précédentes et figeait la pluie à l'écran.

Des éclaboussures tombent autour du joueur sur ce qui est à ciel ouvert, 140 anneaux réutilisés qui s'élargissent et s'effacent en 0,45 s, jamais sous un toit. L'eau du port a ses propres vagues (`T_Dock_WaterWaves`), deux couches qui vont sous le vent à 55 et 32 cm/s. Le même vent fait monter et dériver les fumées et pencher les drapeaux et l'herbe sur toutes les cartes, par la collection de paramètres `MPC_SF_Wind`.

La sonde `motion` de `Tools/Tests/lot19_probe.py` filme tout cela en images rapprochées et `Tools/Tests/motion_analyze.py` en mesure le sens et la vitesse. La chute mesurée sur les images va de 8,3 à 9,1 m/s vers le bas selon la coque et le regard, 8,9 m/s à vitesse réelle avec le TSR. Les suites d'images sont dans `Docs/LOT23_captures`. Quand la caméra reste immobile, l'analyse efface les restes du décor que les images de pluie seule gardent au même endroit, un point allumé sur quatre images sur cinq au moins n'étant jamais une goutte. Sans cela, après le détail ajouté à la grue et au cargo, le suivi s'accrochait à ces restes devant la coque proche et lisait une chute presque nulle.

La pluie a aussi été mesurée dans le paquet Shipping, sans l'éditeur, image par image, la vue immobile (`Tools/Tests/package_rain.py`). Elle y tombe dans 99 à 100 % des couples d'images, à 17 ou 18 degrés de la verticale, ce que donnent 2,7 m/s de vent contre 9 m/s de chute. Cette mesure a trouvé un défaut que l'éditeur cachait. Dans un paquet, la texture des traînées arrivait par ses petits niveaux de détail, si flous que la pluie ne se voyait pas, puis apparaissait d'un coup une vingtaine d'images après le début. Elle n'est plus jamais chargée par morceaux (étape `resident` de `setup_lot23_weather.py`, 512 sur 1024), la pluie est là dès la première image. Planches `pluie_paquet_shipping.jpg` et `pluie_debut_de_match_avant_apres.jpg`.

### Les murs sous la pluie au Lot 24

Le sol était mouillé mais les murs en T et les barrières du kit de R4, qui bordent les bases et les couloirs, restaient secs, d'un béton clair et mat sous une pluie battante. Depuis le cycle 41 de la boucle d'amélioration, la collection `MPC_SF_Wind` a une valeur `Wetness`, nulle par défaut. L'acteur météo la règle au début du match d'après la quantité de pluie de la carte, pleine sur Dockside. Le matériau commun des murs du kit, `M_R4_Wall`, assombrit alors le béton et le rend plus lisse, entièrement sur le dessus des murs et dans les coulures qui en descendent, aux sept dixièmes sur le reste des faces (`WetDarken` 0,42, `WetRoughness` 0,28, `WetSide` 0,7). Il est reconstruit par `Tools/AssetSetup/setup_lot24_wet_walls.py` avec la fonction `build_r4_wall` de `import_lot20_assets.py`. Sur R4 et Varnovo, sans pluie, la valeur reste nulle et les murs ne changent pas. Les images de la sonde `spots` dans le couloir de la base montrent des murs sombres qui renvoient les lampes, là où une image de match d'avant montrait un béton beige et sec à côté d'un sol mouillé.

### Le ciel, les grues et la coque au Lot 23

Quatre essais de ciel ont échoué pendant le lot. Le panorama du ciel de jour de R4 en dôme sombre, à 0,03, ne se voyait pas du tout à travers la brume, captures identiques au pixel près avec et sans lui. Plus clair, la lumière du ciel le capture en temps réel et il éclairait tout le port comme un jour couvert. Vu hors de cette capture, avec un second dôme que seule la capture voit pour éviter l'avertissement du moteur à l'écran, ses nuages se voyaient enfin, mais toute la scène sortait d'un tiers plus claire, quelle que soit son intensité, et la pluie perdait son contraste sur les nuages, au point que la sonde `motion` ne retrouvait plus la chute des gouttes. Enfin la lumière de la lune diffusée par la brume vers elle, jusqu'à trois fois plus forte, n'éclaire presque rien, le ciel a peu de brume. La pluie passe avant le ciel. Le builder garde la possibilité des deux dômes (`sky_capture_intensity` de `LOOK`).

Ce qui a marché, dans la boucle d'amélioration, est une couche de nuages qui n'éclaire rien. C'est une sphère de 28 km dans un matériau additif sans éclairage, qui n'est pas un matériau de ciel, sans brouillard et hors de toute capture (`M_SF_CloudLayer`, fonction `build_cloud_layer` du builder de R4, `cloud_layer` et `cloud_intensity` de `LOOK`). Ses nuages viennent du panorama de R4, mais pas de sa luminance brute. Ce panorama de jour en HDR va de 0,5 à 0,9 sur presque tout le ciel et monte à 3 près du soleil, un seuil n'en gardait que le grand halo du soleil, tout un côté clair et l'autre noir. Le panorama n'a pas de niveaux de détail réduits, le matériau ne peut pas le flouter. `Tools/AssetSetup/make_lot23_cloud_texture.py` calcule donc hors du moteur son contraste local, la luminance sur sa version floue, à partir d'un export du panorama (étape `skyexport` de `setup_lot23_weather.py`), et en fait une image grise de l'hémisphère haut, `T_SF_Clouds_Night`, 4096 sur 1024, sans niveaux de détail réduits pour éviter une couture. Seul le ciel du panorama au dessus de 22 degrés sert, étiré jusqu'à l'horizon, car la crête de la photographie montait à 14 degrés et son contour se dessinait dans les nuages. Mesuré sur les vues de la tournée, le tiers haut des vues gagne 3 à 10 niveaux sur 255, les deux tiers bas bougent de moins de 2, la sonde `motion` reste à 54 contrôles sur 54 et les images par seconde à 93,8 en ÉLEVÉ. Les vues d'ensemble plongent de 22 degrés et ne voient que 3 degrés de ciel, le plus clair de la brume, où ces nuages ne ressortent pas. Planche `dockside_ciel_avant_apres.jpg`.

Le même matériau donne au bas du ciel la lueur orangée de la ville, à l'intérieur des terres, que les nuages bas reçoivent aussi (`city_glow` 0,02, `city_glow_yaw` 10 degrés vers l'est, `city_glow_width` 0,05). Elle est entière vers la ville et au quart ailleurs, s'efface sur les premiers degrés de hauteur et descend dans la brume jusqu'à 1,7 degré sous l'horizon. Coupée à l'horizon, elle traçait une ligne droite sur les vues d'ensemble. Le huitième haut de la vue d'ensemble tournée vers la terre gagne 10 niveaux sur 255, celui de la vue tournée vers la mer 3,8, les vues du sol ne bougent pas, la sonde `motion` reste à 54 sur 54. Planche `dockside_lueur_horizon.jpg`.

L'éclair de la pluie est une seconde lumière directionnelle. Pendant un éclair, elle et la lune se disputaient la place de lumière principale de la translucidité et du brouillard, et le moteur l'écrivait en orange à l'écran dans l'éditeur. L'éclair a maintenant la priorité, ce que le moteur choisissait déjà à la luminosité, et l'avertissement ne s'affiche plus (étape `flash` de la sonde, `Tools/Tests/screen_warning.py`).

Filmé image par image, le ciel ne suivait pas l'éclair. Les murs s'allumaient et s'éteignaient avec lui, mais les nuages, sans éclairage, ne bougeaient pas. Et le brouillard volumétrique devant eux, éclairé par l'éclair, gardait 90 % de ses images précédentes, si bien que le ciel restait clair entre les deux coups et encore 0,6 s après. Les nuages s'allument maintenant avec l'éclair. L'acteur météo retrouve la couche par son tag `SF_CloudLayer` et pousse à chaque image la part de l'éclair dans le paramètre `Flash` de son matériau, qui rend les nuages six fois plus clairs au plus fort et éclaire un peu les trouées. Pendant l'éclair, et 0,15 s après, l'historique du brouillard passe de 0,9 à 0,3 (`r.VolumetricFog.HistoryWeight`), puis reprend sa valeur, aussi à la fin de la partie. Le brouillard reste lissé le reste du temps. La sonde `flash` filme un éclair entier à pas fixe, la vue levée vers le ciel, et `Tools/Tests/flash_sky.py` le mesure. Le ciel monte de 46 niveaux au premier coup, redescend entre les deux, remonte au second et revient à la nuit, à 0,976 de corrélation avec la lumière de l'éclair. Planche `dockside_eclair_ciel.jpg`.

Les portiques ont leurs passerelles le long des deux poutres de la flèche, avec garde corps, une traverse à mi hauteur et ses diagonales, des bandes jaunes et noires au pied des jambes, les mains courantes de leurs escaliers, une porte, des fenêtres, un garde corps et une lampe à la cabine de machinerie, et les boucles du câble du chariot (`Tools/AssetSetup/blender_lot22_dock.py`, 1180 triangles).

La coque du cargo a ses joints de tôles, ses marques de tirant d'eau, son ancre dans l'écubier, sa lisse et ses montants, les ponts et le canot de la passerelle, les bandes de la cheminée, le mât du radar, quatre amarres jusqu'aux bollards, des coulures et des plaques de rouille. Deux grues de pont en boîtes ont été essayées puis retirées, deux blocs jaunes au dessus des piles en vue d'ensemble.

De nuit, la tôle sombre cachait tout cela vu du quai. Dans la boucle d'amélioration, le cargo a reçu ses projecteurs de bord, sept lampes sur le pavois côté quai, une tous les 21 m (`hull_lights` de `LOOK`, 1 par défaut). Leur lumière vient de 4 m hors du bordé et vise 5 m sous le pont, 200 cd chacune, sans ombres. Sur un mur, la lumière décroît comme la distance au bordé sur le cube de la distance à la lampe. Placée à 1,5 m, la lampe brûlait une tache blanche sous le pont, 35 fois plus claire que la coque 8 m plus bas. À 4 m l'écart tombe à 8 fois, et chaque tache descend jusqu'à la lisse. Les joints, les plaques et les coulures de rouille se lisent maintenant dans ces taches, le bas de la coque reste sombre entre elles. Images par seconde inchangées, 93,8 en ÉLEVÉ. Planche `dockside_coque_projecteurs.jpg`.

### Le bas de la coque et le ciel au Lot 24

Six projecteurs bas éclairent le bas de la coque entre les taches des projecteurs de bord, comme le ferait la lumière des lampes du quai renvoyée par l'eau (`hull_low_lights` de `LOOK`, 1 par défaut). Ils sont posés au ras de l'eau à 4,5 m du bordé, entre les lampes de pont, et visent la tôle vers le haut à 70 degrés, 150 cd chacun, orangés, 20 m de portée, sans ombres. Un premier essai à 60 cd et 3 m du bordé n'éclairait que la bande de flottaison. Comparé dans la même session, avec et sans eux, la moitié basse de la vue du cargo passe de 53,9 à 59,8 niveaux sur 255 et 12 % de ses pixels gagnent plus de 10 niveaux. La bande rouge de flottaison et une lueur chaude se lisent, les tôles du milieu restent plus sombres que sous les projecteurs de pont.

Les deux vues d'ensemble plongent de 14 degrés au lieu de 22, elles voient maintenant le ciel nuageux sur le haut de l'image au lieu de 3 degrés de brume.

Dans les films de démonstration, les flancs des conteneurs à l'ombre de la cour remplissaient souvent la moitié de l'image d'un noir sans détail, 15,6 % de la bande entre les barres de l'interface sous 14 niveaux sur 255 sur tout un match, contre 3 à 5 % à Varnovo et à R4. L'exposition est manuelle et le contraste local des ombres valait 0,8 (`local_shadow` de `LOOK`). Au cycle 20 de la boucle d'amélioration, trois réglages ont été comparés au réglage d'alors, la carte reconstruite pour chacun et regardée à cinq places de la cour et du quai sous quatre caps. Avec 0,8, 30,4 % de la bande de ces vues est presque noire, 12,9 % avec 0,6, 4,4 % avec 0,45, et 10,7 % avec 0,6 et une lumière du ciel de 18 au lieu de 12. Le réglage gardé est 0,45. Les tôles montrent leurs ondes et leur rouille, un bot se lit devant un conteneur rouge, les places éclairées ne gagnent que quelques niveaux et le ciel comme la pluie restent bleu nuit. Dans le film de Dockside suivant, la part presque noire tombe à 3,3 % et aucune image ne dépasse 30 %, contre 15 % des images avant. La sonde `motion` suit toujours la chute de la pluie à 8,4 à 9,1 m/s, et la carte tourne à 89,1 images par seconde en ÉLEVÉ.

## Sons

La pluie est un son joué par l'acteur météo. Le builder pose des sources ponctuelles, le port le long du quai, la pluie sur la tôle des conteneurs, les groupes électrogènes, des bruits de grue et de conteneur traîné, et un ton de pièce fermée dans chaque bâtiment. Tous ces sons sont synthétisés par `Tools/Audio/synth_lot22_sounds.py`.

## Points de jeu

Huit départs par équipe derrière chaque mur de base. Trois drapeaux de Domination, un au milieu de chaque voie et à égale distance des deux bases. 108 points de couvert et 36 points de passage pour les bots, dont ceux des étages du bureau. Deux repères `BotLaneBoundary` donnent aux bots les limites entre les voies.

## Construire la carte

Trois étapes, dans cet ordre, chacune avec une seule instance d'Unreal ou de Blender.

1. Les pièces, dans Blender en ligne de commande, avec `blender_lot22_dock.py` et le dossier de sortie en argument.
2. Les matériaux et l'import, dans l'éditeur, avec `Tools/AssetSetup/setup_lot22_dock.py`.
3. La carte, avec `Tools/Automation/lookdev_dock.ps1 -Name v1 -Phase phase7`, qui lance le builder puis une tournée de captures et fait les planches.

Le builder écrit son rapport dans `Saved/Lot22/build/build_dock.txt` et ses contrôles dans `build_dock_checks.json`, que la sonde en jeu relit.

## Contrôles du builder

| Contrôle | Résultat |
|---|---|
| Escaliers, sol au sommet et chemin de navigation | 2 sur 2 |
| Ouvertures traversées par un tracé | 51 sur 51 |
| Points des bots et départs libres et sur la navigation | 163 sur 163 |
| Couverts qui cachent un joueur accroupi | 50 sur 50 |
| Routes entre les bases et les lieux de la carte | 8 sur 8 |
| Passages qui doivent rester ouverts | 12 sur 12 |
| Lignes de vue entre les deux zones de départ | 0 sur 576 |
| Meubles devant une porte, une fenêtre ou un escalier | 0 |

## Mesures en jeu

Mesures de la sonde `Tools/Tests/lot19_probe.py` sur la carte finale, 9 bots en difficulté Normal, 1080p. Ce sont celles de la régression finale du lot (`Tools/Automation/regression_lot22.ps1`).

| Contrôle | Résultat |
|---|---|
| Parties `map` et `los` de la sonde, escaliers montés, ouvertures traversées, limites, lignes de vue | 64 sur 64 |
| Les quatre limites arrêtent le joueur par quelque chose de visible | 4 sur 4 |
| Lignes de vue entre les deux zones de départ | 0 sur 576 |
| Positions du milieu ou du côté adverse qui voient une zone de départ | 0 sur 835, pour chaque équipe |
| Réapparitions en vue d'un ennemi ou à moins de 12 m de lui | 0 sur 66 |
| Joueur posté dans la base adverse, réapparition la plus proche de lui | 19 m, sur 28 réapparitions |
| Bots présents dans les trois tiers de la carte, match de 6 minutes | 41 %, 38 % et 21 % |
| Éliminations par voie, A, B et C, match de 6 minutes | 48, 46 et 10 |
| Part du temps des bots à l'étage, bureaux et poste de garde (Lot 24) | 2,7 % en match par équipe, 13 bots y sont montés, et 3,5 % en Domination |
| Bots bloqués ou hors de la navigation | aucun |
| Images par seconde en ÉLEVÉ | 93,7, et 92,4 sur la vue la plus lourde |
| Images par seconde en ULTRA | 76,1, et 74,6 sur la vue la plus lourde |
| Dix matchs à mort par équipe joués par le joueur automatique, règles finales | 10 serrés sur 10, 5 gagnés |
| Cinq matchs de Domination, règles finales | 61-26 et 61-41 non serrés, 60-57, 61-59, 55-62, 4 gagnés |
| Temps moyen entre deux combats, par mode | 7,7 et 8,0 secondes |
| Plus longue période sans contact, par mode | 33,8 et 24,9 secondes |
| Durée de vie moyenne du joueur automatique, par mode | 26,7 et 26,8 secondes |

La part du temps à l'étage du Lot 23, 3,1 %, était mesurée contre le relief de la carrière de R4, que la sonde appliquait à toutes les cartes. Mesurée contre le sol plat du port, elle valait 1,2 % en match par équipe et 0,3 % en Domination avant l'étage du poste de garde.

## Ce qui reste faible

On mourait trop vite sur Dockside avant que la pluie ne gêne les bots. Les premières séries donnaient 24,4 secondes de vie moyenne en match à mort par équipe et 23,1 en Domination, pour un critère de 25 à 60 secondes. La carte est plus petite que R4, 84 m sur 86, et le parc à conteneurs met les combattants à quelques mètres les uns des autres. Depuis que l'acteur météo réduit la vue des bots (`BotSightScale`, 0,7), la vie moyenne dépasse 25 secondes dans les deux modes. La météo ne change rien pour le joueur, ce que la pluie lui cache vraiment n'a pas été mesuré.

L'équipe du joueur gagnait 9 matchs à mort par équipe sur 10. Depuis que les réflexes des bots suivent l'écart de score, elle en gagne 5 sur 10. En Domination elle en gagne encore 4 sur 5.

Les faces intérieures des murs portent des marques d'usure posées par le builder, 35 sur la carte, discrètes. De nuit, les détails de la coque du cargo se lisent surtout dans les taches de ses projecteurs de bord ; depuis le Lot 24 le bas de la coque a sa lueur et sa bande de flottaison, les tôles du milieu restent plus sombres.

De nuit, les vagues du port ne se voient qu'aux reflets des lampes et pendant les éclairs.

## Panneaux et mur de pneus (Lot 24)

Les poteaux des panneaux du poste de contrôle de la voie C bloquent depuis le cycle 36 de la boucle d'amélioration, et leur plaque de 2 m est 50 cm plus haut. Elle traversait la vue à hauteur des yeux, à quelques centimètres de la caméra, quand le joueur passait dessous (film `film_dock_s`, 149,6 s). Le mur de pneus de la bande est (C_C5) a une boîte invisible aux faces planes qui ne bloque que les personnages, car les flancs arrondis des pneus empilés se gravissaient en marchant. Les deux sont posés dans la carte par `fix_post_signs.py` et `fix_tyre_walls.py`, et dans le builder pour la prochaine construction (`Docs/Maps/QuarryOutpost.md`, Lot 24). Jusqu'au cycle 40 cette boîte arrêtait aussi les tirs et la vue, la collision par défaut de son maillage reprenant le dessus à chaque chargement. `fix_hidden_boxes.py` l'a corrigée.

Les battants des portes ouvertes des bureaux traversaient leur porte, sans collision, comme à R4 et Varnovo. Depuis le cycle 38 ils sont rabattus contre le mur à côté de la porte par `Tools/MapBuilders/fix_door_leaves.py`, quatre du côté du gond, deux de l'autre côté, et quatre sont retirés faute de mur libre.

La boîte de jonction de chaque atelier pendait devant sa porte ouest, à hauteur des yeux, comme celles des garages de R4 et des boutiques de Varnovo. Depuis le cycle 39 elle est 1,4 m plus loin sur le même mur, avec sa descente de gaine, posée par `Tools/MapBuilders/fix_junction_boxes.py` sur un mur plein 70 cm de chaque côté.
