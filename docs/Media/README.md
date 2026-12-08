# Images et vidéos de démonstration

Ces fichiers montrent Strike Force tel qu'il tourne dans le jeu empaqueté du Lot 25, celui de la publication, sur ses trois cartes de match, Quarry Outpost R4, Dockside et Varnovo. Le menu propose aussi Quarry Outpost, la version précédente de R4, et Industrial, la première carte prototype, que les médias ne montrent pas. Le carton de fin compte les cinq. Chaque image vient d'un vrai match contre 9 bots en difficulté Normal, joué par le joueur automatique du projet au profil bon, celui qui approche un joueur humain habile. Rien n'est retouché, ni l'image ni le son, en dehors des fondus, du montage et des deux cartons titre.

Tout a été refait au Lot 25. Les médias du Lot 24 montraient un bot armé d'un AK et la tenue SWAT du joueur, deux contenus d'origine inconnue retirés du jeu, et portaient des sons venus du Lyra Starter Game, remplacés depuis par des sons synthétisés. Ceux du Lot 25 viennent de trois films neufs tournés dans le paquet de développement du lot, avec ses sons synthétisés et sans aucun contenu retiré. Personne n'a encore écouté ces sons.

Les vidéos sont en 1920 × 1080 à 60 images par seconde, en H.264 avec le son du jeu en AAC. Elles sont suivies par Git LFS dans le dépôt privé et restent hors du dépôt public, qui ne garde que les GIF et les images.

## Les films

| Film | Carte et mode | Classe et arme du joueur | Durée | Le joueur | Résultat |
|---|---|---|---|---|---|
| `l25_varnovo` | Varnovo, match à mort par équipe | Éclaireur, PA-12, fusil à pompe | 152,7 s | 8 éliminations, 6 morts | gagné 30 à 25 |
| `l25_r4` | Quarry Outpost R4, Domination | Assaut, MLR-46, mitrailleuse légère | 195,0 s | 8 éliminations, 4 morts, 3 drapeaux pris | gagné 60 à 52 |
| `l25_dock` | Dockside, match à mort par équipe | Assaut, FA-556, fusil d'assaut | 171,1 s | 8 éliminations, 6 morts | gagné 30 à 29 |

## Les extraits

| Fichier | Ce qu'on y voit | Durée |
|---|---|---|
| `clip_dockside_nuit.mp4` | la sortie du poste de garde de nuit sous la pluie, deux éliminations au viseur holographique, le panneau STOP CHECKPOINT au viseur, un allié qui passe, le chargeur vidé et changé | 23 s |
| `clip_r4_domination_mitrailleuse.mp4` | du poste de commandement vers le drapeau B entre les conteneurs, un combat au viseur de la MLR-46 au coin de la maison du concasseur, la bande rechargée près du wagon citerne, une élimination et le drone gagné, le drapeau B pris et le match gagné | 28 s |
| `clip_varnovo_fusil_a_pompe.mp4` | la place, une élimination à l'abribus, le PA-12 vide et le pistolet contre deux ennemis, deux éliminations au PA-12 près de la benne, le drone gagné et appelé, le rechargement cartouche par cartouche dans une boutique | 35 s |

## Le montage

`strike_force_montage.mp4`, 50 secondes, enchaîne huit moments des trois films en fondus. Il ouvre sur le poste de garde de Dockside au viseur holographique sous le titre, passe sous les grues de Dockside, au poste de contrôle de Varnovo au viseur du PA-12, au drapeau A de R4 en Domination, sur le quai de Dockside sous la pluie, à la benne de Varnovo, au drapeau B de R4 au viseur de la MLR-46, et finit près du wagon citerne de R4, une élimination et le drone gagné, sous le carton de fin. Les cartons sont écrits en Roboto, la police du jeu.

## Les GIF

Trois boucles de cinq à six secondes de moins de 10 Mo chacune, à 12 images par seconde, en 560 ou 640 pixels de large selon ce que permet la limite de taille, pour une page de présentation qui ne lit pas la vidéo. Celui de Dockside ouvre le README du dépôt public.

| Fichier | Moment | Taille |
|---|---|---|
| `gif_dockside_visee.gif` | le poste de garde au viseur holographique, une élimination, le corps sous la pluie, le panneau STOP CHECKPOINT | 560 px, 8,6 Mo |
| `gif_varnovo_fusil_a_pompe.gif` | le poste de contrôle de la place au viseur du PA-12, une élimination, puis les cartouches chargées une à une | 560 px, 7,2 Mo |
| `gif_r4_mitrailleuse.gif` | le wagon citerne au viseur de la MLR-46, une élimination, le drone gagné, deux autres ennemis | 640 px, 7,7 Mo |

## Les images fixes

Douze images en 1920 × 1080 dans `images`, quatre par carte. Les vues sans interface sont prises par les caméras de repérage que les builders posent dans chaque carte, pendant un match en cours, les bots qu'on y voit se battent vraiment. Les trois vues à la première personne sont des images des films, avec l'interface du jeu.

| Fichier | Contenu | Source |
|---|---|---|
| `01_r4_vue_d_ensemble.jpg` | Quarry Outpost R4 vu du sud ouest, le complexe dans sa carrière | visite de R4 |
| `02_r4_centre_combat.jpg` | un bot qui vise près des sacs de sable de la maison verte, au centre de R4 | visite de R4 |
| `03_r4_rue_du_poste_de_commandement.jpg` | un bot qui sort en courant de la rue du poste de commandement | visite de R4 |
| `04_r4_mitrailleuse_visee.jpg` | un ennemi dans le viseur de la MLR-46 devant le drapeau B | film `l25_r4`, 67,0 s |
| `05_dockside_vue_d_ensemble.jpg` | le port de nuit sous la pluie, le cargo sous les grues | visite de Dockside |
| `06_dockside_quai_sous_les_grues.jpg` | un bot qui vise depuis les conteneurs, sous une grue | visite de Dockside |
| `07_dockside_quai_sous_la_pluie.jpg` | un bot qui vise le long du cargo, le camion et la pluie | visite de Dockside |
| `08_dockside_visee_holographique.jpg` | le viseur holographique sous les grues, deux ennemis qui tirent sous la pluie | film `l25_dock`, 81,5 s |
| `09_varnovo_rue_commercante.jpg` | la rue commerçante, ses berlines et le poste de contrôle à l'entrée de la place | visite de Varnovo |
| `10_varnovo_drapeau_a.jpg` | le drapeau A de la cour des garages disputé, un bot qui tire depuis le cercle | visite de Varnovo |
| `11_varnovo_fusil_a_pompe.jpg` | un ennemi dans le viseur du PA-12 près du kiosque de la place | film `l25_varnovo`, 110,25 s |
| `12_varnovo_cour_sous_la_neige.jpg` | la cour enneigée, un bot qui tire en la traversant, le drapeau C au fond | visite de Varnovo |

## Comment ils sont faits

Un écran éteint ne donne aucune image à un enregistreur du bureau. Le match est donc filmé par le jeu lui même. `Tools/Automation/film_match.ps1` lance le paquet de développement à pas de temps fixe de 1/60 s et le joueur automatique prend une capture JPEG à chaque image, aussi lentement qu'elles soient dessinées. Le rendu se fait hors écran en 1920 × 1080. Le son passe par le périphérique audio hors temps réel du moteur, celui de Movie Render Queue, qui rend à la fin de chaque image le son de la durée de jeu de cette image. Le son enregistré suit donc les images. Le journal du match note chaque tir du joueur avec le numéro de son image, et la corrélation de ces tirs avec les montées du son donne un écart de 0, 1 et 2 images sur les trois films, 33 ms au plus.

`Tools/Tests/make_media.py` découpe les fenêtres avec le son, fait les planches d'images qui servent à les regarder, le montage, les GIF et les cartons. `Tools/Tests/make_lot25_media.py` fixe les fenêtres, les images et la couverture de la page itch.io retenues après lecture des planches, chacune décrite dans le script. L'option `-Tour` de `film_match.ps1` fait passer la vue par les caméras de repérage pour les images fixes.

## Les refaire

1. Un paquet de développement à jour, `Tools/Automation/package_game.ps1 -Lot Lot25 -Out <dossier>`.
2. Les films, par exemple `Tools/Automation/film_match.ps1 -Map L_Varnovo -Mode TDM -Class Scout -Primary 1 -Tag l25_varnovo -Lot Lot25 -Out <dossier du paquet>`, environ 15 minutes pour un match de 4 minutes et 3 à 4 Go d'images sur le disque de stockage.
3. Les visites des caméras, `film_match.ps1 -Map L_Dockside -Tour 2 -Tag l25_tour_dock -Lot Lot25 -Out <dossier du paquet>`.
4. `python Tools/Tests/make_lot25_media.py`, après avoir ajusté ses fenêtres et ses images aux nouveaux films.

## Réserves

Le joueur des vidéos est le joueur automatique et non un humain. Il vise et se déplace comme le profil bon du Lot 23, ce qui donne des mouvements de caméra plus nets qu'à la souris. Le son a été vérifié par la mesure, pas à l'oreille. Dans le film de R4, le joueur automatique est resté bloqué deux fois quelques secondes contre un bâtiment, vers 94 s, hors des moments retenus.
