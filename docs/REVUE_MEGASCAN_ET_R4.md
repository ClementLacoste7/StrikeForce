# Revue de l'audit MegaScan et de Quarry Outpost R4

*Revue réalisée le 10 novembre 2026 sur les fichiers du projet et du pack StrikeForceMegaScan du disque D. Lecture seule, aucun fichier source ni asset Unreal n'a été modifié.*

## 1. Ce qui a été fait et ce qui ne l'a pas été

**Fait sur les fichiers**

1. Recomptage complet du pack (fichiers, tailles, dossiers, identifiants des deux versions du Junkyard).
2. Lecture de l'en tête des 1 853 textures JPEG (résolution réelle de chacune).
3. Lecture de l'en tête des 182 FBX (format, version, présence de collisions UCX).
4. Mesure de la convention des normal maps sur 101 jeux de textures, en comparant chaque normal map au gradient de sa carte de hauteur.
5. Lecture de l'état du projet principal (Git, maps, dossiers d'assets, rapports, scripts du Lot 19).
6. Lecture complète du script qui génère R4 (`Tools/MapBuilders/build_quarry_outpost_r4.py`), du catalogue d'import et du script de sonde.
7. Matrice d'usage des 106 assets du pack, chacun relié à son statut et à une zone de R4 (section 5).

**Pas fait**

1. Aucun test dans Unreal. Unreal et Blender n'ont pas pu être lancés depuis l'environnement de cette revue. Tout ce qui concerne R4 est donc tiré du script et des données, **pas d'une partie jouée**.
2. Aucun nouveau rendu des meshes. Les dimensions de l'audit sont recoupées par le rapport d'import Unreal du Lot 19 pour les 15 meshes importés, pas pour les 78 autres.
3. Le dossier de travail `StrikeForce_Storage\Work` du disque D n'a pas été ouvert. Un rapport de construction de R4 s'y trouve peut être.

## 2. Vérification de l'audit du 7 novembre

| Affirmation de l'audit | Mesure de cette revue | Résultat |
|---|---|---|
| 2 055 fichiers, 16,0 Go | 2 055 fichiers sources, 16,01 Go (hors rapport et planches) | Confirmé |
| Junkyard 95 assets et non 96 | 95 identifiants dans chaque version, listes identiques | Confirmé |
| 182 FBX binaires, 7.7 sauf 6 assets en 7.5 | 170 en 7.7 et 12 en 7.5, soit les 6 assets cités dans leurs deux versions | Confirmé |
| Aucune collision dans les FBX | Aucun objet UCX trouvé | Confirmé |
| Textures 4K en HQ et 8K en brut, décals à la moitié | HQ 857 en 4K et 97 en 2K, brut 802 en 8K et 97 en 4K, aucune image illisible | Confirmé |
| Normal maps toutes en convention OpenGL | 101 jeux sur 101 mesurés OpenGL, 19 avec un signal faible mais du même signe | Confirmé |
| Pivots au centre sur 42 meshes | Recoupé par l'import Unreal (cuve, poutre, tôles et rocher ont un point bas négatif, container et escalier sont au sol) | Confirmé sur l'échantillon importé |
| Dimensions des meshes | Recoupées à quelques millimètres près par l'import Unreal pour les 15 meshes importés | Confirmé sur l'échantillon importé |

**Écarts relevés**

1. Quatre cartes « Fuzz » (rochers) ne sont pas citées dans l'audit. Elles sont inutiles dans Unreal.
2. Le dossier Texture pèse 2,45 Go avec le fichier ZBrush, l'audit donne 1,68 Go sans lui.
3. La section « Top 20 » et la planche `01_top20.jpg` sont une présélection qui ne correspond pas à la demande. **La matrice de la section 5 la remplace** et couvre les 106 assets.
4. Le cadre de stockage `xf3pbgi` est classé B dans l'audit mais exclu au Lot 19 (sa collision ne peut être ni pleine ni vide sans tricher). C'est le seul désaccord de classement.

## 3. État réel du projet au 10 novembre

Le projet est plus avancé que la passation ne le dit.

| Élément | Constat |
|---|---|
| Lot 19 | Réalisé le 8 novembre, **sans rapport**. Le dossier `Docs/LOT19_captures` est vide. |
| Map R4 | `Content/Maps/L_QuarryOutpost_R4.umap` (5,2 Mo), reconstruction complète, R3 laissée intacte |
| Version de la map | La map a été enregistrée à 17 h 29, le script de construction modifié pour la dernière fois à 17 h 33. **La map ne reflète peut être pas la dernière version du script.** |
| Assets MegaScan importés | 15 meshes, 4 surfaces et 5 décals dans `Content/Environment/MegaScan`, versions HQ, Nanite, textures 2K ou 1K, normales converties, textures ORM |
| Kit R4 | `Content/Environment/R4Kit`, 8 meshes modélisés avec collisions (murs en T de 3,6 m et 2,4 m, bloc Jersey de 0,81 m, sacs de sable de 0,75 m, 1,15 m et en angle, escaliers d'un étage et d'un demi étage) |
| Tests de R4 | **Aucun.** Seule la mesure de comparaison sur R3 existe (`Saved/Lot19/probe_R3_ANA.json`). |
| Git | Dernier commit le 3 novembre. 152 fichiers non suivis et 72 modifiés, dont `Industrial.umap` (art pass du Lot 12) et tout le travail du Lot 19. |
| Disque C | 31 Go libres sur 450 Go (94 % utilisés) |

## 4. Analyse de R4 par rapport aux exigences de la refonte

Tout ce qui suit est lu dans le script. **Rien n'est validé en jeu.**

### Plan général

Zone jouable de 104 m (est ouest) sur 88 m (nord sud). L'équipe 0 apparaît au sud, l'équipe 1 au nord. La carte est **symétrique** par rapport à la ligne centrale, seul l'habillage change entre les deux moitiés.

| Voie | Largeur | Distance d'engagement | Contenu |
|---|---|---|---|
| A, gradins de la carrière (ouest) | 27 m | Longue | Plateau surélevé de 6 m, grue sur chenilles et rocher au centre qui coupent la ligne droite, une tour de contrôle à étage par équipe (fenêtres de tir vers le nord seulement), rochers, murs en T, sacs de sable, palettes, poutres |
| Rebord entre A et B | | | Rangées de murs en T bas avec trois passages de 4,5 m, un nid de sacs de sable par moitié |
| B, cour du concasseur (centre) | 32 m | Moyenne | Wagon citerne et container au centre, un bâtiment de concasseur à étage par équipe (portes sur les quatre côtés, fenêtres vers le centre), silos comme repères |
| C, camp militaire (est) | 45 m | Courte | Une caserne à étage et un garage par équipe, allée de containers, poste de commandement au centre, checkpoint sur la route est |
| Bases | | | Ligne de murs en T et de containers empilés, **cinq sorties par base**, chacune masquée par un mur écran. Huit points d'apparition par équipe répartis sur les trois voies. |

### Bâtiments (d'après le script)

| Bâtiment | Nombre | Étages | Portes | Fenêtres |
|---|---|---|---|---|
| Tour de contrôle | 2 | 2 | 2 chacune | 5 chacune |
| Concasseur | 2 | 2 | 4 chacun | 6 chacun |
| Caserne (deux pièces par étage) | 2 | 2 | 5 chacune | 10 chacune |
| Garage | 2 | 1 | 3 et une grande baie | 1 chacun |
| Poste de commandement | 1 | 1 | 4 | 2 |
| **Total** | **9** | 6 à étage | 32 portes et 2 baies | 46 |

Murs de 30 cm, portes de 1,6 m sur 2,2 m, fenêtres avec appui à 1 m et linteau à 2,1 m. Un escalier intérieur par bâtiment à étage (6), qui débouche dans l'étage par une trémie bordée de garde corps. Quatre volées de marches extérieures par concasseur. Toits fermés par un acrotère, **sans accès**, donc pas de point dominant sur les toits.

### Conformité aux exigences

| Exigence de la refonte | Ce que fait R4 | Statut |
|---|---|---|
| Voies principales, secondaires et rotations | Trois voies, trois passages au rebord, flanc étroit le long du rebord en B, allée et rue ouest en C | Conforme sur le papier |
| Aucune ligne de vue entre les spawns | Contrôle par traçage entre tous les points d'apparition à 0,6, 1,1 et 1,7 m, prévu dans le script | À tester |
| Plusieurs sorties de spawn, rotation sûre | Cinq sorties masquées par base | Conforme sur le papier |
| Tour vers la base adverse | Calcul de cette revue, depuis l'étage de la tour l'œil est à 5 m au dessus du plateau, le mur adverse fait 3,6 m. La ligne passe au dessus du mur mais reste à plus de 3,4 m de haut derrière lui, donc au dessus d'un joueur debout. | Pas de vue sur le spawn d'après le calcul, à confirmer en jeu |
| Bâtiments réellement jouables | Sols, plafonds, escaliers vers des pièces, ouvertures dégagées, contrôles automatiques prévus (sol en haut de chaque escalier, chemin de navigation, traçage dans chaque ouverture) | À tester |
| Positions à plusieurs hauteurs sans point dominant | Étages des tours, concasseurs et casernes, chacun orienté vers une seule voie, toits inaccessibles | Conforme sur le papier, part de carte vue depuis ces positions à mesurer |
| Couvertures crédibles et utilisables | Kit avec collisions simples, palettes, caisses palettes, cuves, containers | Hauteurs à vérifier, voir risques |
| Limites visibles et crédibles | Murs en T de 3,6 m sur trois côtés, front de taille avec rochers à l'ouest, blocage invisible seulement au dessus des murs | Conforme sur le papier |
| Lecture et repères | Grue, silos, antenne du poste de commandement, containers de cinq couleurs, bâtiments numérotés | Conforme sur le papier |
| Assets cohérents avec la direction Modern Warfare | Kit militaire et scans industriels cohérents. Les camions `SM_OldTruck` du pack Quarry sont des véhicules anciens. | Décision à prendre |

### Risques relevés

1. **Couvertures basses.** La caisse palette seule (0,76 m), le bloc Jersey (0,81 m) et les sacs bas (0,75 m) ne cachent pas entièrement un joueur accroupi si sa capsule fait autour de 1,2 m. La hauteur réelle de la capsule accroupie n'a pas été mesurée.
2. **Collision du rocher et de l'escalier MegaScan.** Elles sont réglées en « complexe utilisé comme simple ». Sur un mesh Nanite, la collision complexe vient du maillage de repli, qui peut être très simplifié et ne plus suivre la forme visible. Le rocher est aussi agrandi jusqu'à 3,3 fois sur la limite ouest.
3. **Map peut être en retard sur le script** (4 minutes d'écart). Il faut reconstruire avant de tester.
4. **Rien n'est commité.** Le Lot 19 entier dépend d'une seule copie sur le disque C, qui est presque plein.
5. **Symétrie stricte.** Équitable contre des bots, mais les deux moitiés se jouent de la même façon.
6. **Pente entre le plateau et la cour.** Le passage du plateau de la voie A (6 m plus haut) vers la voie B dépend du terrain. Le contrôle de navigation « vers le passage nord du rebord » est prévu mais n'a pas tourné.

## 5. Matrice d'usage des 106 assets

Chaque asset du pack est relié à son statut actuel, à un rôle en jeu et à une zone de R4. Aucun quota, aucune présélection. La classe est celle de l'audit du 7 novembre (A indispensable, E à écarter).

| Statut | Nombre | Sens |
|---|---|---|
| Placé dans R4 | 20 | Importé et posé par le script de R4 |
| Importé, non placé | 4 | Dans le projet mais pas encore utilisé dans R4 |
| Déjà dans le projet (pack Warehouse) | 6 | Même scan Megascans, déjà importé avec le pack Warehouse |
| Proposé | 43 | Utilisable en version HQ, zone proposée |
| Proposé après décimation | 3 | N'existe qu'en version brute, à réduire avant import |
| Écarté | 30 | Raison dans la colonne Note et en section 6 |
| **Total** | **106** | |

Zones de R4 utilisées dans le tableau, A (gradins de la carrière), B (cour du concasseur), C (camp militaire), Bases (zones de spawn), Intérieurs (tours, concasseurs, casernes, garages, poste de commandement).

### Junkyard, couvertures (9)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `wdklears` | Réservoir à carburant horizontal galvanisé (2,2 m) | A | Placé dans R4 | Couverture basse longue | Bases, B |  |
| `wdlifhrs` | Caisse palette métallique rouillée (1,2 × 0,9 × 0,76 m) | A | Placé dans R4 | Couverture accroupie, empilable | B flanc, C, intérieurs |  |
| `xiwcfassc` | Palette chargée sous bâche verte sanglée (1,5 × 1 × 1 m) | A | Placé dans R4 | Couverture à hauteur de taille | Bases, A, C, intérieurs |  |
| `teraccgda` | Fût métallique bleu et jaune (200 L) | B | Déjà dans le projet (pack Warehouse) | Groupe de fûts, couverture faible | A, B, C | posé dans R4 via les fûts du pack Warehouse |
| `teufceuda` | Fût métallique vert et jaune (200 L) | B | Déjà dans le projet (pack Warehouse) | Groupe de fûts, couverture faible | A, B, C | posé dans R4 via les fûts du pack Warehouse |
| `tewscfuda` | Fût métallique rouge écrasé (200 L) | B | Déjà dans le projet (pack Warehouse) | Groupe de fûts, couverture faible | A, B, C |  |
| `ui1maewga` | Fût métallique blanc cabossé (200 L) | B | Déjà dans le projet (pack Warehouse) | Groupe de fûts, couverture faible | A, B, C | posé dans R4 via les fûts du pack Warehouse |
| `uiujbcxva` | Fût plastique bleu ouvert (0,9 m) | B | Proposé | Habillage, couverture très faible | B concasseur |  |
| `wdlkaces` | Caisse palette ajourée basse (1 × 0,8 × 0,43 m) | B | Proposé | Couverture accroupie basse (43 cm, à empiler par deux) | B flanc du rebord, garage C |  |

### Junkyard, industriel (13)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `vj1wdcq` | Tôle d'acier sale (2,5 × 3,7 m) | B | Placé dans R4 | Rapiéçage de route | C route est | sans collision |
| `wdkkaar` | Tréteau en acier (2 m × 0,92 m) | B | Placé dans R4 | Établi, support de poutres | A, garage C |  |
| `wdlmfbbaw` | Poutre en I rouillée (3,1 m) | B | Placé dans R4 | Couverture basse en pile, décor d'atelier | A, garage C |  |
| `wdkmabe` | Profilé en U rouillé (3,6 m) | B | Déjà dans le projet (pack Warehouse) | Pile de profilés | Garage C |  |
| `vj1tfaj` | Tôle d'acier claire percée (1,9 × 3,1 m) | B | Proposé | Tôle percée au sol ou contre un mur | B, C |  |
| `wcljdev` | Hélice de ventilateur rouillée (0,6 m) | D | Proposé | Ventilation murale | Intérieur concasseur |  |
| `wcvoefi` | Crochet de levage sur platine (0,2 m) | D | Proposé | Détail de levage | Intérieur garage |  |
| `wcvoegp` | Raccord en T rouillé (0,2 m) | D | Proposé | Tuyauterie, détail d'établi | Intérieur concasseur |  |
| `wcvoeht` | Manchette de tuyau à brides (0,2 m) | D | Proposé | Tuyauterie, détail d'établi | Intérieur concasseur |  |
| `wdktaj0aw` | Profilé en U fin rouillé (2,2 m) | C | Proposé | Pile de profilés | Garage C |  |
| `wdljebz` | Poutre en I courte rouillée (1,4 m) | C | Proposé | Pile de poutres courtes | Garage C, B |  |
| `xf3pbjy` | Petit réservoir d'air rouillé (0,8 m) | C | Proposé | Décor d'atelier | Garage C |  |
| `xf3pbgi` | Berceau / chevalet de stockage en acier (2,3 × 1,1 m) | B | Écarté |  |  | collision impossible à rendre juste (cadre ouvert), exclu au Lot 19 |

### Junkyard, construction (2)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `vb1kfhv` | Tôle ondulée rouillée (2,1 × 0,8 m) | B | Placé dans R4 | Décor de sol, tôle appuyée | C | sans collision |
| `vb1lafx` | Tôle ondulée galvanisée (2,1 × 0,8 m) | B | Placé dans R4 | Décor de sol, tôle appuyée | C | sans collision |

### Junkyard, pièces de véhicules (20)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `vj2meecs` | Pneu de voiture sur jante (0,63 m) | B | Placé dans R4 | Barricade de pneus au checkpoint | C checkpoint, garage |  |
| `wclhfco` | Arbre de transmission (0,7 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcljejz` | Arbre de roue / demi arbre (0,8 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcvoaas` | Petit réservoir noir (0,4 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcvoagh` | Tube d'échappement avec catalyseur (1 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcvoahp` | Silencieux / tube rouillé (0,8 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcvoaje` | Ligne d'échappement avec catalyseur (1 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcvodcw` | Volant de voiture (0,56 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcvodee` | Colonne de direction avec volant (1,2 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcvodhd` | Réservoir d'air de camion (0,8 m) | C | Proposé | Réservoir de camion | Garage C |  |
| `wcvodih` | Réservoir noir et bleu (0,7 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `xf3mfak` | Timon / barre de remorquage tordue (1,7 m) | D | Proposé | Pièce détachée au sol ou sur établi | Garage C |  |
| `wcliegz` | Ressort hélicoïdal (0,16 m) | E | Écarté |  |  | trop petit pour être lu en jeu (16 cm) |
| `wcljagy` | Couronne / tambour de frein (0,4 m) | E | Écarté |  |  | pièce mécanique sans rôle, lourde pour sa taille |
| `wcljbdb` | Carter mécanique (0,15 m) | E | Écarté |  |  | trop petit pour être lu en jeu (15 cm) |
| `wcljcaa` | Moyeu de roue (0,18 m) | E | Écarté |  |  | trop petit pour être lu en jeu (18 cm) |
| `wcljea1` | Boîtier de filtre à huile (0,18 m) | E | Écarté |  |  | trop petit pour être lu en jeu (18 cm) |
| `wcvoca1` | Catalyseur (0,4 m) | E | Écarté |  |  | pièce mécanique sans rôle, lourde pour sa taille |
| `xh2kbey` | Mécanisme d'embrayage (0,28 m) | E | Écarté |  |  | pièce mécanique sans rôle, lourde pour sa taille |
| `xkzhcih` | Volant moteur (0,4 m) | E | Écarté |  |  | pièce mécanique sans rôle, lourde pour sa taille |

### Junkyard, petits objets (36)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `vh2mecws` | Jerrican noir étiqueté (0,47 m) | A | Placé dans R4 | Habillage militaire | Intérieurs caserne et garage |  |
| `wcvodge` | Grille de caniveau rouillée (0,5 m) | B | Placé dans R4 | Détail de sol | C |  |
| `wdlmdgebw` | Plaque d'égout en fonte (0,64 m) | B | Placé dans R4 | Détail de sol | C |  |
| `vktifj1ga` | Jerrican métallique rouge (0,38 m) | B | Déjà dans le projet (pack Warehouse) | Habillage militaire | Intérieurs |  |
| `tl1rbitfa` | Bouteille de propane rouillée (0,87 m) | C | Proposé | Bouteille de propane | Caserne, garage |  |
| `tlomdibiw` | Boîte de conserve / pot rouillé (0,2 m) | D | Proposé | Pot rouillé sur établi | Intérieurs |  |
| `tlzkdilva` | Bidon plastique blanc et jaune (0,25 m, 6 pièces) | C | Proposé | Bidons, habillage | Garage C | 52 000 triangles pour 25 cm, Nanite obligatoire |
| `udmkdejqx` | Bouteille de gaz rouge haute (1,24 m) | B | Proposé | Bouteille de gaz, habillage | Garage C, concasseur |  |
| `ufghbgyfa` | Poubelle métallique galvanisée avec couvercle (0,6 m) | B | Proposé | Poubelle, habillage de rue | C rue ouest et allée |  |
| `vgyieacaw` | Bac plastique vert sale (0,4 m) | D | Proposé | Bac plastique | Garage C |  |
| `vizqehw` | Petite bouteille de gaz verte (0,45 m) | C | Proposé | Petite bouteille de gaz | Intérieurs |  |
| `wcvoadt` | Boîtier cylindrique kaki rouillé (0,5 m) | C | Proposé | Boîtier kaki | Tour, PC |  |
| `wcvocea` | Disque d'acier percé rouillé (0,85 m) | D | Proposé | Disque d'acier au sol | Garage C |  |
| `wdljaaqbw` | Bouteille de gaz industrielle couchée (1,4 m) | C | Proposé | Bouteille couchée | Garage C |  |
| `wdlmaco` | Couvercle / tampon d'acier rouillé (0,9 m) | C | Proposé | Tampon d'acier au sol | C cour |  |
| `wdlmdexbw` | Anneau de béton / regard (0,8 m) | C | Proposé | Regard en béton | C cour, B |  |
| `wdqqeae` | Tuyau / câble enroulé (0,32 m) | C | Proposé | Câble enroulé | Intérieurs, garage |  |
| `xf3pcdc` | Grille demi lune rouillée (0,9 m) | D | Proposé | Grille d'aération | Intérieur concasseur | risque de scintillement à distance |
| `xkzlae1` | Bidon plastique bleu 30 L (0,44 m) | B | Proposé | Bidon, habillage | Intérieurs, bases |  |
| `wclicd1` | Bague / douille (4 cm) | E | Écarté |  |  | trop petit pour être lu en jeu (4 cm) |
| `wclida0` | Pignon conique (5 cm) | E | Écarté |  |  | trop petit pour être lu en jeu (5 cm) |
| `wclidiw` | Engrenage hélicoïdal (0,13 m) | E | Écarté |  |  | trop petit pour être lu en jeu (13 cm) |
| `wcliee1` | Petit pignon (7 cm) | E | Écarté |  |  | trop petit pour être lu en jeu (7 cm) |
| `wclifak` | Couronne dentée (0,21 m) | E | Écarté |  |  | engrenage redondant avec les autres pièces rondes |
| `wclifde` | Pignon (0,2 m) | E | Écarté |  |  | engrenage redondant avec les autres pièces rondes |
| `wcliffv` | Bride annulaire (0,2 m) | E | Écarté |  |  | engrenage redondant avec les autres pièces rondes |
| `wclifiq` | Poulie à gorges (0,16 m) | E | Écarté |  |  | engrenage redondant avec les autres pièces rondes |
| `wcljdbi` | Arbre à bride (0,11 m) | E | Écarté |  |  | trop petit pour être lu en jeu (11 cm) |
| `wcvocfe` | Plaque jaune percée (0,25 m) | E | Écarté |  |  | disque ou crochet plat, redondant et peu lisible |
| `wcvocfz` | Disque de tôle striée (0,32 m) | E | Écarté |  |  | disque ou crochet plat, redondant et peu lisible |
| `wcvodba` | Lame de scie circulaire rouillée (0,38 m) | E | Écarté |  |  | disque ou crochet plat, redondant et peu lisible |
| `wcvoef3` | Crochet métallique (0,25 m) | E | Écarté |  |  | disque ou crochet plat, redondant et peu lisible |
| `wdlnah1aw` | Pied d'arrosage / support rouillé (0,33 m) | E | Écarté |  |  | support peu lisible |
| `xdcgdbrh` | Boîte de conserve déchirée (0,12 m) | E | Écarté |  |  | trop petit pour être lu en jeu (12 cm) |
| `xdcgdgbh` | Canette écrasée rouillée (0,12 m) | E | Écarté |  |  | trop petit pour être lu en jeu (12 cm) |
| `xf4fdex` | Pièce dentée rouillée (guide de chaîne, 0,6 m) | E | Écarté |  |  | forme peu lisible |

### Junkyard, rochers et sols (2)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `vdjkbfmiw` | Lot de pierres (5 pièces, 0,17 m) | D | Proposé | Cailloux de surface | A |  |
| `vdqidbfiw` | Lot de branches / bois mort (5 pièces, 0,29 m) | E | Écarté |  |  | branches de 29 cm pour 42 000 triangles, aucun rôle |

### Junkyard, surfaces et décals (13)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `omCh20` | Sol de terre et gravier boueux (tuilable) | A | Placé dans R4 | Sol de piste et de cour | Bases, rebord, B | MI_MS_Ground_MudGravel |
| `sdjmigi` | Grande flaque d'huile / goudron (décal) | A | Placé dans R4 | Lecture du sol, crédibilité | B wagon, garages C |  |
| `semlsbi` | Traînées d'huile (décal) | B | Placé dans R4 | Lecture du sol | C route est |  |
| `slxnyfd` | Gravats et débris divers (décal) | B | Placé dans R4 | Gravats au pied des murs | B silos |  |
| `xboiccd` | Sable compacté clair (tuilable) | A | Placé dans R4 | Sol de fond de carrière | A | MI_MS_Ground_Sand |
| `xdhhdit` | Terre battue avec petits cailloux (tuilable) | A | Placé dans R4 | Sol de cour | Bases, B, C | MI_MS_Ground_PackedDirt |
| `phlvmjp2` | Tas de sable / poussière (décal) | B | Importé, non placé | Poussière au pied des parois | A pied des gradins, rebord |  |
| `skiubhzc` | Coulures de rouille (décal, couleur + opacité seulement) | B | Importé, non placé | Coulures sur murs de béton | Murs en T, façades |  |
| `vckieff` | Métal rouillé (tuilable) | B | Importé, non placé | Surface de métal rouillé tuilable | Toits et bardages des garages |  |
| `shmjayh` | Bande de papiers et cartons (décal) | C | Proposé | Papiers au sol | C camp, caserne |  |
| `shnnqwh` | Détritus mélangés (décal) | C | Proposé | Détritus au sol | C camp |  |
| `sljljad` | Éclats et copeaux de bois (décal) | C | Proposé | Copeaux de bois | Garage C, caserne |  |
| `slxoadd` | Boue avec câbles et fils (décal) | C | Proposé | Boue et câbles | B concasseur |  |

### Objets (6)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `Industrial Construction Container Shipping Metal Blue 01` | Container maritime 20 pieds, bleu, rouillé | A | Placé dans R4 | Couverture haute, mur de cour, empilement qui ferme une ligne de vue | Bases, B, C, arrière plan | 5 teintes par instance de matériau |
| `Dusty Concrete Stairs` | Escalier en béton poussiéreux (9 marches, 1,35 m) | A | Importé, non placé | Accès vertical court (1,35 m) | B quai le long du concasseur | R4 utilise les escaliers du kit |
| `Military Trenches Storage Crate Wood S 02` | Caisse à munitions en bois (petite, 46 cm) | B | Proposé après décimation | Caisse à munitions sur palette | Tour, caserne, PC | version brute seulement (1 M triangles pour 46 cm) |
| `Modular Concrete Median` | Terre plein / bordure de béton modulaire (6,5 × 2 m, 15 cm) | B | Proposé après décimation | Bordure, dalle de quai | C rues, B quai | version brute seulement (1 M triangles, 8K) |
| `Residential European Rural Furniture Table Wood Low 02` | Grande table de ferme en bois (3,17 m) | D | Proposé après décimation | Table de réfectoire | Caserne rez de chaussée | style rustique, marginal |
| `Wooden Chair` | Chaise ancienne en bois sculpté, assise rouge | E | Écarté |  |  | chaise du XIXe siècle, hors direction artistique, 1 M triangles |

### Vehicule (1)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `Historic Medieval Farm Wagon Wood 02` | Charrette de ferme médiévale en bois (3,1 m) | E | Écarté |  |  | charrette médiévale, hors direction artistique |

### Texture (4)

| Asset | Ce que c'est | Classe audit | Statut | Rôle gameplay | Zone R4 | Note |
|---|---|---|---|---|---|---|
| `Mossy Rock Formation` | Formation rocheuse (3,3 m × 1,4 m de haut) | A | Placé dans R4 | Couverture naturelle, limite ouest crédible | A, falaise ouest |  |
| `Forest European Broadleaf Ground Rock M 04` | Rocher plat moussu (1,7 m, 39 cm de haut) | C | Proposé | Rocher bas, couverture accroupie | A, rebord | mousse à désaturer |
| `Military Trenches Ground Patch Rock S 04` | Plaque de sol caillouteux (82 cm) | B | Proposé | Sol caillouteux semé en groupes | A, rebord |  |
| `Forest Terrain` | Plaque de sol forestier (aiguilles, racines, 2,5 m) | D | Écarté |  |  | sol de forêt de pins, incohérent dans une carrière |

## 6. Assets inadaptés

Les 30 assets marqués « Écarté » dans la matrice, regroupés par raison.

| Raison | Assets |
|---|---|
| Hors direction artistique | `Historic Medieval Farm Wagon Wood 02` (charrette médiévale), `Wooden Chair` (chaise du XIXe siècle), `Forest Terrain` (sol de forêt de pins) |
| Trop petits pour être lus en jeu (18 cm au plus) | `wclicd1`, `wclida0`, `wcliee1`, `wcljdbi`, `wclidiw`, `xdcgdbrh`, `xdcgdgbh`, `wcliegz`, `wcljcaa`, `wcljea1`, `wcljbdb` |
| Redondants entre eux (engrenages, brides, disques, crochets) | `wclifak`, `wclifde`, `wcliffv`, `wclifiq`, `wcvocfe`, `wcvocfz`, `wcvodba`, `wcvoef3` |
| Sans rôle et lourds pour leur taille | `wcljagy`, `xh2kbey`, `xkzhcih`, `wcvoca1`, `vdqidbfiw` |
| Peu lisibles | `xf4fdex`, `wdlnah1aw` |
| Collision impossible à rendre juste | `xf3pbgi` (cadre ouvert) |

Le fichier ZBrush `xlnjfgys.ztl` (736 Mo) et les versions brutes de tous les assets ne sont pas importables tels quels. Les versions brutes ne servent que de source.

## 7. Ce qui manque encore pour une map Modern Warfare crédible

Le kit R4 a comblé les murs en T, les blocs Jersey et les sacs de sable. Il manque toujours, ni dans le pack ni dans le projet d'après les dossiers d'assets.

| Manque | Effet en jeu |
|---|---|
| Véhicules militaires ou modernes (pick up, camion, engin de chantier) | Les seuls camions sont anciens, la direction réaliste en souffre |
| Clôtures, grillages, barbelés, portails | Les limites et le checkpoint n'utilisent que des murs en T |
| Échelles, passerelles, échafaudages | Toute la verticalité passe par des escaliers intérieurs |
| Filets de camouflage, HESCO | Habillage militaire limité aux sacs et aux murs |
| Poteaux, lampadaires, signalétique | L'antenne et les lampes sont des formes simples |

Rien n'a été acheté ni téléchargé.

## 8. Plan de test de R4

Une seule instance Unreal à la fois, fermer les autres programmes lourds avant, attendre que chaque commande se termine. Toutes les commandes se lancent dans une invite de commandes ouverte dans le dossier du projet.

### Étape 1, reconstruire R4 depuis le script actuel

```
set SF_BUILD_REPORT=%CD%\Saved\Lot19\build_r4.txt
set SF_CHECKS_JSON=%CD%\Saved\Lot19\build_r4_checks.json
set SF_QUIT_EDITOR=1
UnrealEditor.exe StrikeForce.uproject -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -ExecCmds="py %CD%\Tools\MapBuilders\build_quarry_outpost_r4.py" -unattended -nosplash
```

Critères de réussite dans `build_r4.txt`
1. Aucune ligne « EXCEPTION » ni « WARNING missing asset ».
2. Toutes les lignes « STAIR » à OK.
3. « OPENINGS » avec 0 ouverture bloquée.
4. Toutes les lignes « FLOOR » à OK pour les deux équipes.
5. Toutes les lignes « NAV » à OK.
6. « SPAWN LOS OK » avec 0 ligne dégagée.

### Étape 2, sonde en jeu, une partie par lancement

Pour chaque partie dans l'ordre map, los, spawn, analyze, aimatch, perf, tour

```
set SF_PROBE_PARTS=map
set SF_PROBE_TAG=R4_map
set SF_CHECKS=%CD%\Saved\Lot19\build_r4_checks.json
set SF_AI_SECONDS=300
UnrealEditor.exe StrikeForce.uproject "/Game/Maps/L_QuarryOutpost_R4?QuickMatch?Mode=TDM?Bots=9" -game -windowed -ResX=1920 -ResY=1080 -EnablePlugins=PythonScriptPlugin -ExecCmds="py %CD%\Tools\Tests\lot19_probe.py"
```

| Partie | Critère de réussite |
|---|---|
| map | Chaque escalier monté, chaque porte franchie, chaque fenêtre dégagée, chaque limite tient (100 % des contrôles à PASS) |
| los | 0 ligne de vue entre les zones de spawn, 0 position atteignable hors des bases qui voit l'intérieur d'une zone de spawn. Critère proposé à valider, aucune position en hauteur ne voit plus de 25 % des positions atteignables. |
| spawn | Aucune mort dans les 3 secondes qui suivent une apparition |
| analyze | Plus longue ligne de vue nord sud la plus grande en A et la plus courte en C, comparaison avec `probe_R3_ANA.json` |
| aimatch | Aucun bot bloqué plus de 10 secondes, aucun bot hors navigation, des éliminations dans les trois voies |
| perf | Au moins 60 FPS moyens en ÉLEVÉ en 1080p avec 9 bots (objectif du projet), mesure ULTRA relevée. Pour mémoire R3 faisait 84,9 et 70,1. |
| tour | 12 captures des caméras de revue, à regarder par l'utilisateur |

### Étape 3, vérifications à la main

1. S'accroupir derrière chaque type de couverture basse (caisse palette, Jersey, sacs bas) et noter si la tête dépasse.
2. Monter à l'étage de chaque tour et regarder vers la base adverse.
3. Longer le rocher agrandi de la limite ouest et vérifier qu'on ne s'accroche pas dans le vide.
4. Tirer dans le rocher et dans l'escalier MegaScan pour vérifier que les impacts suivent la surface visible.

Une compilation ou une construction réussie ne vaut pas validation. Seules ces trois étapes permettent de dire que R4 est jouable.

## 9. Décisions attendues

1. Valider la direction de R4 (symétrique, trois voies, neuf bâtiments) ou demander des changements avant les tests.
2. Autoriser la reconstruction de R4 et la sonde, qui écrivent dans `L_QuarryOutpost_R4.umap` et `Saved/Lot19`.
3. Décider d'un commit de sauvegarde du Lot 19 et des 224 changements en attente.
4. Garder ou remplacer les camions anciens.
5. Autoriser la lecture du dossier `StrikeForce_Storage\Work\Lot19` du disque D pour retrouver un éventuel rapport de construction.
6. Choisir quels assets « Proposé » intégrer dans un lot suivant.
