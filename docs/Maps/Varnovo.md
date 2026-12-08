# Carte Varnovo

Varnovo est la troisième carte de Strike Force, ajoutée au Lot 24. Une petite ville d'Europe de l'Est un jour couvert de fin d'hiver, ses garages, sa rue commerçante, sa place et ses immeubles de panneaux. Elle est faite pour du 5 contre 5 contre des bots, en match à mort par équipe et en Domination. Le niveau est `/Game/Maps/L_Varnovo`, généré en entier par `Tools/MapBuilders/build_varnovo.py`. Le nom est inventé, la carte ne vise aucune ville réelle.

## Principe

La carte suit la méthode de Dockside. Le builder importe celui de Quarry Outpost R4 comme une bibliothèque (`SF_R4_LIBRARY=1`) et se sert de ses bâtiments à vrais étages et vraies ouvertures, de ses couverts avec leurs points pour les bots, de son kit et de ses contrôles automatiques. Tout ce qui fait la ville est neuf, 27 pièces modélisées par script dans Blender et cinq textures générées.

L'axe d'attaque est l'axe Y. L'équipe 0 part du sud, l'équipe 1 du nord, et les deux moitiés sont le miroir l'une de l'autre, avec un habillage différent, couleurs des voitures, enseignes, épave d'un seul côté.

## Plan

| Voie | Emprise en X | Lieu | Combat |
|---|---|---|---|
| A | de 42 m ouest à 14,5 m ouest | la coopérative de garages | courte distance |
| B | de 14,5 m ouest à 14,5 m est | la rue commerçante et la place | moyenne distance |
| C | de 14,5 m est à 42 m est | les immeubles et leur cour | moyenne distance, fenêtres des étages |

La voie A est une coopérative de garages en rangées. Deux rangées longent le mur ouest, deux autres dos à dos occupent le milieu de la voie. Les allées sont en boue et en neige fondue. Une partie des garages est ouverte, avec une voiture, un établi, des pneus ou un bidon, et une lampe dedans. Dans une cour au centre, une épave brûlée, une benne et des pneus. Le drapeau A est au carrefour des allées.

La voie B est la rue principale. Quatre bâtiments de commerce à étage la bordent, épicerie, bar, pharmacie et boulangerie, chacun avec son enseigne, ses vitrines, une porte sur la rue, une au fond et une au bout. Au dessus de chaque commerce un appartement meublé, desservi par un escalier le long du mur du fond. Des voitures sont garées le long des trottoirs. La rue débouche sur une place pavée avec un monument sur son socle au milieu, un kiosque et un abribus à des coins opposés, des bancs, des arbres nus et des lampadaires. À l'entrée de chaque rue sur la place, un poste de contrôle de trois murs en T, à gauche de l'équipe qui sort de sa rue, coupe la vue d'une rue à l'autre. Le drapeau B est sur la place.

La voie C a un immeuble de panneaux de trois niveaux par moitié. On y entre par la cour. Chaque niveau a trois appartements meublés le long d'un couloir, deux volées d'escalier côte à côte dans ce couloir, et des balcons sur la cour. Les fenêtres ouest des étages voient l'arrière des commerces, celles du nord la cour. Au centre, une petite épicerie d'un niveau à quatre portes, une aire de jeux, des bancs, des bennes et un poste de transformation par moitié. Le drapeau C est dans la cour.

Chaque base est fermée par une ligne de murs en T à six sorties, deux par voie, derrière des chicanes. Aucune ligne de vue ne relie les deux zones de départ. Les huit départs de chaque base sont au fond de la base, à 3 m au moins derrière la rangée de chicanes, entre les voitures, l'abri, les caisses et les tas de neige. Ils étaient à 1,2 à 1,9 m des chicanes jusqu'au cycle 16 de la boucle d'amélioration, et une réapparition sur deux des matchs de revue commençait face à un mur en T à un mètre. Le builder mesure la vue libre devant chaque départ à hauteur des yeux (`SPAWN VIEW`), de 2,75 à 7,25 m.

## Lumière et ciel

Un jour couvert. Le soleil est voilé, une source de 5 degrés de large et d'intensité 5,2, qui pose des ombres douces mais lisibles sous les arbres, les voitures et les auvents. Le ciel est le dôme de R4 désaturé et voilé (`MI_SF_Sky_Overcast`), une brume grise claire ferme le fond. L'étalonnage est froid, 7100 K de balance des blancs, un peu désaturé (0,82) et un peu plus contrasté (1,15). Les lampes des commerces, des garages et des appartements sont chaudes.

Ce réglage vient du cycle 9 de la boucle d'amélioration. La première version, un soleil caché de 18 degrés de large, donnait une ville sans ombres et sans relief, aux façades plates, que les films montraient grise d'un bout à l'autre. Trois réglages ont été comparés sur les mêmes caméras, `SF_TOWN_LOOK` permettant de les essayer sans toucher au builder, et le second a été gardé, le plus lisible sans perdre le temps couvert.

Les boutiques de la rue font 7,5 m de profondeur sur 15 m de long. La bibliothèque de R4 posait un plafonnier au milieu de chaque niveau, ou deux le long du côté de plus de 9 m, et ne regardait que la profondeur. Les bouts de ces boutiques étaient donc à 6,7 m de leur seule lampe, à la limite de sa portée, et un film de Domination montrait le bout côté place presque noir pendant 3 s. Depuis le cycle 20 de la boucle d'amélioration, un bâtiment dont seule la longueur dépasse 9 m reçoit deux plafonniers le long de cette longueur (`concrete_building` dans `build_quarry_outpost_r4.py`), ce qui ne change que les quatre boutiques. Vues de six places dans les boutiques sous quatre caps, la part de l'image presque noire passe de 20 à 89 % à moins de 7 %, sans surexposition. Dans le film de Domination suivant, le joueur traverse deux fois une boutique, et la boutique se lit d'un bout à l'autre, escalier, bureau et papiers au sol compris. Les deux plafonniers de plus coûtent environ 2 images par seconde sur la vue de la rue (87,7 au lieu de 89,9 en ÉLEVÉ), la carte reste à 91,8 en moyenne.

Le sol de la ville est un asphalte sous la neige fondue, avec ses flaques qui renvoient le ciel. Les allées des garages et la cour des immeubles sont en boue sombre, la place est pavée, les trottoirs ont leurs bordures. Des tas de neige sale sont poussés contre les murs et les bordures. Ils ont été refaits au cycle 9, avec des bosses à deux échelles, une croûte irrégulière et des blocs tombés au pied, dans un matériau plus gris et plus rugueux que la neige du sol. Hors des limites, des champs de neige.

Les façades vieillissent. Sous la corniche de chaque bâtiment de la ville, des coulures tous les 3 m environ, une bande de crasse au pied des murs et des écaillures sur l'enduit, 216 décalques en tout (`SF_TOWN_WEATHER=0` construit la carte sans eux). Les peintures vives du kiosque, des aires de jeux et de quelques portes de garage sont remplacées par des peintures de voiture passées et mates, comme les voitures elles mêmes.

En arrière plan, des immeubles de cinq niveaux en volumes simples portent une texture de façade à fenêtres générée, avec une cheminée d'usine.

## Pièces et textures faites pour la carte

`Tools/AssetSetup/blender_lot24_town.py` modélise les pièces dans Blender, en arrière plan, et les exporte en FBX. Les voitures sont une berline des années 1980 et son épave. Leur caisse a été refaite au cycle 10 de la boucle d'amélioration, une section tous les 3 cm avec des épaules arrondies, un bas de caisse rentré et des passages de roue ronds, un vitrage qui se resserre vers le toit. La première version était une simple extrusion de profil aux passages de roue en rectangles sombres, qui faisait jouet au premier plan des films. Au cycle 17 la berline a reçu ses détails. Ses vitres sont un verre sale translucide plus sombre que celui du kiosque (`MI_R4_Glass_Car`), avec derrière deux sièges, la banquette, la planche de bord et le volant. Devant, deux phares ronds par côté dans un anneau chromé, une calandre à lames, des clignotants orange et une plaque ; derrière, des feux rouges et orange dans un cadre noir et une plaque. Viennent ensuite des baguettes de portes, des gouttières, des joints, des essuie glaces, un pot d'échappement, et des roues dont la jante d'acier sombre est en retrait dans un pneu en anneau. Les vitres opaques la faisaient lire comme un jouet de près. Nanite ne prend pas les matériaux translucides, la berline et l'épave sont donc des maillages ordinaires, quelques milliers de triangles. Le reste est fait des portes de garage fermées et ouvertes, du kiosque, de l'abribus, du monument, d'un banc, de deux arbres nus, de trois tas de neige, d'une aire de jeux, d'une benne, d'une clôture basse, d'un panneau de rue, d'un balcon et des meubles des appartements, canapé, lit, armoire, cuisine, table, chaise, téléviseur, radiateur et réfrigérateur.

Les volets d'acier des fenêtres des boutiques, des barres d'immeubles et de l'épicerie étaient peints dans l'acier de cadre presque noir du kit de R4. Ouverts à angle droit du mur, sous le ciel couvert, ils se lisaient comme des panneaux noirs plantés dans les façades, quatre fois dans un seul film de démonstration. Depuis le cycle 19 de la boucle d'amélioration ils sont en peinture sable et en acier rouillé, une teinte par bâtiment (`SHUTTER_PAINTS` dans `build_varnovo.py`), comme sur les bâtiments de R4. La peinture olive de R4, essayée d'abord, restait presque noire sur les faces à l'ombre.

Les battants des portes ouvertes étaient dans le même acier de cadre. Ouverts contre le mur intérieur, ils remplissaient la moitié de l'image d'une plaque presque noire quand le joueur passait la porte d'une boutique, dans un film de Domination. Depuis le cycle 21 ils prennent la peinture des volets de leur bâtiment (`leaf_paint` des styles, lu par `wall_storey` dans `build_quarry_outpost_r4.py`, les autres cartes gardant l'acier de cadre). Vues de quatre places près des portes sous quatre caps, la part presque noire de l'image passe de 6,0 à 2,7 % en moyenne, et de 19,2 à 3,7 % sur la pire vue.

Ces battants n'étaient pas contre le mur. `wall_storey` les posait depuis le montant à travers l'ouverture, 92 cm d'une porte de 160, à 3 cm du mur et sans collision. On passait au travers, les tirs aussi, et la vue d'un joueur sur le seuil tombait sur un panneau peint. Au cycle 38, `Tools/MapBuilders/fix_door_leaves.py` les rabat dans les trois cartes contre le mur intérieur à côté de leur porte, du côté du gond quand le mur y est continu sur un mètre et que rien n'y est posé ni accroché, sinon de l'autre côté, sinon il les retire. À Varnovo, 13 battants sur 16 restent du côté du gond, un passe de l'autre côté et deux sont retirés, aux portes nord des barres d'immeubles entre une cloison et un tas de neige. Une seconde passe du script trouve chaque battant restant contre un mur. Le constructeur suit la même règle pour les murs et les ouvertures, et le script se relance après une construction complète pour les meubles et les objets accrochés.

`Tools/AssetSetup/make_lot24_town_textures.py` génère les textures, neige, neige fondue, boue, pavés et façade, en couleur, normale et ORM, et les cinq enseignes écrites en Roboto. `Tools/AssetSetup/import_lot24_town.py` importe le tout dans `/Game/Environment/Town` et crée les instances `MI_R4_*` sur le matériau maître du pack Warehouse.

## Construire la carte

1. Les pièces, avec Blender en arrière plan et `blender_lot24_town.py`, puis les textures avec `make_lot24_town_textures.py`.
2. L'import, dans l'éditeur, avec `Tools/Automation/run_editor.ps1` et `import_lot24_town.py`.
3. La carte, avec `Tools/Automation/lookdev_town.ps1 -Name v1 -Phase p1`, qui lance le builder puis une tournée de 24 captures et fait trois planches.

Le builder écrit son rapport dans `Saved/Lot24/build/build_town.txt` et ses contrôles dans `build_town_checks.json`, que la sonde en jeu relit.

## Contrôles du builder

| Contrôle | Résultat |
|---|---|
| Escaliers, sol au sommet et chemin de navigation | 8 sur 8 |
| Étages atteints par les deux équipes | 15 sur 15 |
| Ouvertures traversées par un tracé | 141 sur 141 |
| Points des bots et départs libres et sur la navigation | 196 sur 196 |
| Couverts qui cachent un joueur accroupi | 37 sur 37 |
| Lignes de vue entre les deux zones de départ | 0 sur 576 |
| Meubles devant une porte, une fenêtre ou un escalier | 0 |

## Mesures en jeu

Mesures de la sonde `Tools/Tests/lot19_probe.py` sur la carte finale, 9 bots en difficulté Normal, 1080p (lancements `town_map`, `town_spawn` et `town_perf` de `Tools/Automation/regression_lot22.ps1`, sonde `motion` en Domination).

| Contrôle | Résultat |
|---|---|
| Parties `map` et `los` de la sonde, escaliers montés, portes traversées, limites, lignes de vue | 155 sur 155 |
| Réapparitions en vue d'un ennemi ou à moins de 12 m de lui | 0 sur 65 |
| Joueur posté dans la base adverse, ennemis réapparus à plus de 15 m et hors de sa vue | 21 sur 21 |
| Bots présents dans les trois tiers de la carte, match de 6 minutes | 32 %, 44 % et 24 % |
| Éliminations par voie, A, B et C, match de 6 minutes | 20, 58 et 16 |
| Part du temps des bots aux étages | 3,15 %, 12 bots y sont montés |
| Bots tués moins de 3 s après leur réapparition, bloqués ou hors de la navigation | aucun |
| Images par seconde en ÉLEVÉ | 91,9, et 89,5 sur la vue la plus lourde |
| Images par seconde en ULTRA | 78,2, et 75,9 sur la vue la plus lourde |
| Mémoire vidéo du PC au plus haut pendant la mesure | 5,5 Go |
| Sonde `motion`, impacts, fumée, douilles, traçantes, chargeur, drapeaux, séries | 17 sur 17 |

Les lignes de la sonde en match sont celles de la carte avec ses postes de contrôle, relancée dans la boucle d'amélioration (lancements `C4_town_map` et `C4_town_spawn`). Un bot y est resté 10 s coincé entre une voiture et un lampadaire devant les garages ouest, ce qui n'était jamais arrivé avant sur cette géométrie. Les images par seconde sont celles d'avant les postes de contrôle. La part du temps aux étages est celle de la sonde corrigée en fin de lot. La première mesure, 2,6 %, comparait la hauteur des bots au relief de la carrière de R4, que la sonde appliquait à toutes les cartes ; la ville est plate.

## Séries du profil moyen

Le joueur automatique au profil moyen, celui qui sert de référence pour un humain depuis le Lot 23, a joué trois séries de cinq matchs dans chaque mode, 9 bots en Normal. La dernière, avec les deux armes du Lot 24 entre les mains des bots et le fusil à pompe réparé, donne ceci.

| Mesure | Match à mort par équipe | Domination |
|---|---|---|
| Victoires de l'équipe du joueur | 4 sur 5 | 4 sur 5 |
| Matchs serrés | 3 sur 5 | 5 sur 5 |
| Temps moyen entre deux combats | 7,4 s | 6,6 s |
| Plus longue période sans contact | 23,1 s | 22,5 s |
| Vie moyenne du joueur | 32,7 s | 26,8 s |
| Éliminations par minute du joueur | 4,3 | 4,2 |

Les critères de rythme tiennent dans les deux modes. La part de victoires sort de sa plage de 35 à 65 %, comme sur l'ensemble des trois séries, 12 victoires sur 15 en match par équipe et 11 sur 15 en Domination, quand R4 et Dockside donnaient 6 sur 12 au Lot 23. Les matchs restent serrés, mais le profil moyen gagne plus souvent sur Varnovo qu'ailleurs.

Trois réglages sont venus de ces mesures. Les garages qui abritent une voiture ne se traversent pas, la voiture remplit le garage, ce sont des ouvertures sans passage pour les contrôles. Les points d'étage de l'immeuble ne finissaient pas par `UF` ou `Up`, les bots ne les lisaient pas comme des points hauts et passaient 0,5 % de leur temps aux étages. Une voiture garée en travers du bas de la rue couvre les deux sorties de chaque base sur la voie B, d'où un bot avait été tué 2,9 s après sa réapparition.

## Les combats de loin et les postes de contrôle

Dans la boucle d'amélioration, le journal du joueur automatique a reçu la distance de chaque élimination. Sur trois matchs à mort par équipe de chaque carte, le joueur moyen tuait à 25,5 m de médiane sur Varnovo, la moitié de ses éliminations au delà de 25 m, contre 16,2 m sur R4. Ses morts restaient proches, 12 m sur Varnovo et 8,3 m sur R4, et les bots s'éliminaient entre eux à 11,7 et 8,4 m. Il était en contact 53 % du temps sur Varnovo contre 30 % sur R4. Depuis le bas de chaque rue on voyait à travers la place jusqu'au bas de l'autre, de 30 à 60 m. Le piédestal du monument n'a que 1,8 m de large, et une estimation en plan à hauteur des yeux laissait 72 % des lignes d'une rue à l'autre libres. Entre 20 et 30 m un bot repère le joueur une fois et demie à deux fois et demie moins vite qu'à 8 m, et son erreur de visée de départ contre le joueur, 8,5 degrés, fait 3 m à 20 m, quand le joueur automatique voit tout ennemi de son champ de vision et vise à un degré près.

Un poste de contrôle de trois murs en T, 4,5 m, ferme maintenant une partie de l'entrée de chaque rue sur la place, en symétrie centrale comme le reste de la place, 7 m de rue restant ouverts à côté. L'estimation en plan laisse 21 % des lignes d'une rue à l'autre libres. `SF_TOWN_CHECKPOINTS=0` construit la carte sans eux.

Les rangées de murs en T des bases et des limites ont depuis le cycle 10 une bande sans navigation de 1,1 m de chaque côté, qui garde les chemins hors du pied de 46 cm. Les postes de contrôle, faits avant, n'en avaient pas. Dans un film de Domination, le joueur automatique est monté sur le pied du poste sud, a glissé trois fois le long du mur et s'est coincé. Depuis le cycle 21 les deux postes ont la même bande, leurs points de couverture restant à 1,6 m du mur.

| Mesure, profil moyen | Avant, 3 matchs à mort par équipe | Après, 5 matchs à mort par équipe | Après, 5 matchs de Domination |
|---|---|---|---|
| Éliminations du joueur, médiane | 25,5 m | 20,2 m | 19,1 m |
| Part au delà de 25 m | 52 % | 29 % | 29 % |
| Éliminations entre bots, médiane | 11,7 m | 9,3 m | 10,2 m |
| Part du temps en contact | 53 % | 49 % | 51 % |
| Victoires de l'équipe du joueur | 3 sur 3 | 5 sur 5 | 4 sur 5 |

Les combats sont plus courts et la voie centrale redevient une voie de moyenne distance, mais la part de victoires ne baisse pas. Le joueur se bat maintenant surtout sur la place même, à 20 m environ, un terrain ouvert où les handicaps des bots contre le joueur, réglés au Lot 22 sur des cartes plus fermées (réaction 1,45 fois plus lente, visée 1,8 fois plus longue à se poser), coûtent plus qu'ailleurs. Il y meurt à peu près autant que sur R4, 1,7 fois par minute contre 1,8, et tue 3,7 ennemis par minute contre 2,1. Les matchs restent serrés, 9 sur 10 à quelques points.

## Les abribus de la place

Sur les 55 journaux de Varnovo relevés au cycle 8, les deux abribus étaient le premier lieu de blocage du joueur automatique, 28 blocages sur 164. Il entrait dans la poche de 95 cm devant le banc, ouverte d'un seul côté, montait sur le banc ou accrochait le bout du mur du fond. Un volume de navigation nulle couvre maintenant chaque abribus et 20 cm autour. Sur les six matchs du cycle 9, il n'est plus coincé là une seule fois, ses 11 arrêts sont dispersés sur toute la carte.

## Les arbres

Les dix arbres nus de la zone de jeu, deux dans la voie des garages, quatre sur la place et quatre dans les cours, n'ont pour collision que leur tronc, 42 cm de large, et leurs branches partent à 1,5 m. Les chemins de navigation frôlaient le tronc. Dans un film de match par équipe, le joueur automatique s'y est accroché deux fois, à 60 cm du milieu du tronc, et la caméra est restée dans les branches basses ou contre l'écorce une dizaine de secondes. Depuis le cycle 21 de la boucle d'amélioration, chaque arbre est posé par `town_tree` avec une zone sans navigation de 1,8 m de côté autour du tronc, comme les abribus, et les bots comme le joueur automatique passent à 0,9 m au moins du tronc. La collision n'a pas été agrandie, elle arrêterait des balles dans le vide. La sonde des départs et du match de bots passe comme avant, 16 contrôles sur 17 avec l'échec connu de la part des étages, et aucun bot ne s'est coincé.

## Ce que la bibliothèque de R4 a appris

L'immeuble est le premier bâtiment de trois niveaux de la bibliothèque. Elle empilait la volée de chaque étage au même endroit, ce qui convient à deux niveaux. Avec trois, la seconde volée fermait la hauteur sous plafond de la première, et l'étage n'était plus atteignable. Le paramètre `stair` de `concrete_building` accepte maintenant une liste, une volée par étage, et les puits, l'éclairage, les poutres et les points de contrôle suivent la volée de chaque étage. L'appel avec une seule volée ne change pas.

## Les murs de pneus

Le mur de pneus de la voie A (A_C2) a depuis le cycle 36 de la boucle d'amélioration une boîte invisible aux faces planes qui ne bloque que les personnages. Les flancs arrondis des pneus empilés se gravissaient en marchant, comme sur R4. L'escalade monte toujours dessus (`Docs/Maps/QuarryOutpost.md`, Lot 24). Jusqu'au cycle 40 cette boîte arrêtait aussi les tirs et la vue, la collision par défaut de son maillage reprenant le dessus à chaque chargement. `fix_hidden_boxes.py` l'a corrigée.

La boîte de jonction de la boutique ouest pendait à 31 cm devant sa porte ouest, à hauteur des yeux, et couvrait toute l'image d'un joueur dans l'embrasure pendant 4 s (revue rev42_2, 106 à 110 s). Depuis le cycle 39 les quatre boutiques ont la leur sur un pan de mur plein, 2,2 à 2,5 m plus loin, posées par `Tools/MapBuilders/fix_junction_boxes.py`. Les murs des boutiques est n'offrent que 45 cm de mur plein de chaque côté de la boîte, entre deux ouvertures.
