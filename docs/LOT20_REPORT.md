# Rapport du Lot 20, tranche verticale sur Quarry Outpost R4

## En bref

Le lot a porté sur une seule carte, `L_QuarryOutpost_R4`, en match par équipes contre 9 bots, en 1080p. La carte a été réparée puis validée en jeu, rééclairée, vieillie et meublée. Le tir a reçu ce qui lui manquait autour de l'arme (coup dans la vue, flash dessiné, traçantes, impacts propres à chaque surface, sons de touche, résonance du lieu). Les bots montent maintenant aux étages, prennent des positions derrière les couverts et se répartissent mieux entre les voies. Le HUD a gagné une boussole.

La performance finale est de 92,7 images par seconde en ÉLEVÉ et de 70,5 en ULTRA, avec 9 bots, la vue la plus lourde restant à 88,0 et 68,7.

Tout ce qui est dit testé ci-dessous a été vu en jeu, par des sondes qui pilotent une vraie partie et par des captures regardées une à une. Ce qui n'a pas pu être jugé est dit à part, à la fin de chaque phase et dans la dernière section.

## Lancer la carte

Depuis le menu principal, choisir la partie rapide ou la préparation de match, puis la carte QUARRY OUTPOST R4. La carte R3 reste la première de la liste, R4 n'a pas été mise par défaut. Les cartes `Industrial` et `L_QuarryOutpost_R3` n'ont pas été modifiées, leurs empreintes sont identiques au départ du lot.

## Avant et après

| Mesure | Au départ du lot | À la fin |
|---|---|---|
| Contrôles du script de carte en échec | 12 (2 escaliers, 2 portes, 8 chemins d'étage) | 0 |
| Couvertures qui ne cachent pas un joueur accroupi | 33 groupes sur 50 | 0, et 1 groupe caché d'un seul côté |
| Images par seconde en ÉLEVÉ, 9 bots | 96,4 au point d'apparition | 92,7 sur trois vues chargées, 88,0 au plus bas |
| Images par seconde en ULTRA, 9 bots | 85,4 au point d'apparition | 70,5 sur trois vues chargées, 68,7 au plus bas |
| Mémoire vidéo prise par le jeu | non mesurée | 4,4 Go sur 8 |
| Lumière du flash de bouche | 15 candelas, tout le sol blanchi | 3 à 7 candelas selon l'arme |
| Surfaces d'impact distinctes | 3 | 5 |
| Avertissements de script par apparition du joueur | 2 | 0 |
| Temps passé par les bots à l'étage | 0,3 % | 3,2 % |
| Éliminations par voie A, B, C sur 300 s | 2, 70, 29 | 10, 55, 35 |
| Bot inactif plus de 10 s | 0 à 1 selon le match | 0 |

Les deux mesures d'images par seconde du départ ont été prises joueur immobile à son point d'apparition, les mesures finales depuis trois vues de combat. La première mesure sur ces trois vues date de la fin de la phase 2 et donnait 94,0 en ÉLEVÉ et 71,8 en ULTRA. Le coût visible du lot est donc de 1 à 2 images par seconde depuis cette mesure, et l'essentiel de l'écart avec le départ en ULTRA vient du brouillard volumétrique.

## Phase 0, sécurité et état des lieux

**Fait.** Branche `lot20`, premier commit de l'état des Lots 11 à 19, compilation, captures et mesures de référence.

**Testé en jeu.** Mesure des images par seconde avec 9 bots aux deux préréglages, 12 captures de référence.

## Phase 1, valider et réparer R4

**Fait.** Les étages du concasseur et de la caserne étaient inaccessibles aux bots (palier d'un mètre en haut de l'escalier), ils sont rouverts. 25 meubles gênaient des portes, des fenêtres ou des escaliers. 33 groupes de couverture sur 50 ne cachaient pas un joueur accroupi, de nouvelles pièces de 1,37 m les remplacent. Les décals de sol ne coulent plus sur les soubassements. Les blocages invisibles des limites suivent le sommet des murs. Les sorties de base font 4 m exactement et plus aucune position du milieu de carte ne voit un point d'apparition.

**Testé en jeu.** Sonde `map`, le joueur monte à pied 27 escaliers et rampes, franchit 34 portes, passe devant 46 fenêtres et bute sur les 5 limites, soit 131 contrôles sur 131 avec les parties `body`, `covers` et `los`. Sonde `spawn`, 7 sur 7 sur 73 apparitions. Sonde `aimatch` de 300 secondes, 8 sur 8. Ces sondes ont été rejouées à la fin du lot sur la version finale, avec le même résultat.

**Reste faible.** Un groupe de couverture, `A_C3_N`, ne cache que d'un côté, le terrain n'y est pas symétrique.

## Phase 2, direction artistique et lumière

**Fait.** Ambiance de fin d'après-midi dans la poussière. Soleil bas, exposition fixe, brouillard volumétrique, plaine jusqu'à l'horizon, un projecteur par plafonnier, lampes de porte, lampes chaudes dans les casernes et le poste de commandement. Six tours de réglage, chacun jugé sur les 28 mêmes vues.

**Testé en jeu.** Captures avant et après des 20 caméras de revue et des 8 vues du joueur, lecture des combattants à 10, 20, 32 et 45 m, mesure des images par seconde.

**Captures.** `Docs/LOT20_captures`, fichiers `phase2_lumiere_*.jpg`.

**Reste faible.** Les plafonds restent nus et il n'y a pas de poussière en mouvement dans l'air.

## Phase 3, matériaux et densité de détail

**Fait.** Un matériau de mur qui vieillit selon la hauteur (enduit tombé, salissures, poussière au pied, coulures sous l'acrotère), 17 pièces modélisées (bastions, groupe électrogène, caisses, volets, auvents, climatiseurs, mât radio, lampadaires, grillage, barbelés, filet de camouflage), 25 objets et 4 décals de la bibliothèque déjà présente sur le disque, 10 panneaux peints. La carte compte 2 631 maillages, 102 lumières dont 17 avec ombres et 122 décals.

**Testé en jeu.** Mêmes 28 vues avant et après, sondes de carte et de match rejouées car des couvertures avaient changé, mémoire vidéo relevée pendant la mesure en ULTRA.

**Captures.** Fichiers `phase3_decor_*.jpg`.

**Reste faible.** Les camions anciens ne sont pas repeints, le sol de la voie C varie peu, les intérieurs restent sobres, il n'y a pas de vitrage.

## Phase 4, sensations de tir

**Fait.** Coup de vue à chaque tir, qui élargit le champ et fait rouler la vue sans déplacer la visée. Flash en étoile irrégulière, différent à chaque tir, avec une lumière ramenée à ce que l'exposition fixe supporte. Traçantes dont la longueur suit la vitesse de la balle. Douilles qui vivent jusqu'au sol. Deux nouvelles surfaces, la terre et les matières souples, et pour chaque surface un nuage éclairé par la scène, un jet le long de la normale et un trou redessiné. Tic de touche, son d'élimination, marqueur qui claque. Queue du tir différente dehors et sous un toit. Poids propre à chaque arme quand la vue tourne. Le détail des réglages est dans `Docs/WeaponSystem.md`, section 14.

**Testé en jeu.** Sonde `gunfeel`, chaque arme tirée du même endroit, 8 captures par arme, cadence, montée de la vue et élargissement du champ mesurés avant et après. Les cadences et la montée de la vue sont inchangées, l'élargissement mesuré va de 0,44 degré pour le SMG à 1,87 pour le SR96. Sonde `gunfx`, 9 surfaces de la carte répondent chacune avec son effet, vérifié par le son d'impact et sur capture, traçante vue de côté et depuis l'œil, 4 tics et 1 son d'élimination comptés sur un bot, queue extérieure dehors et queue intérieure dans la caserne.

**Captures.** Fichiers `phase4_*.jpg`, une paire avant et après par arme, les impacts par surface, le mur après une rafale, la traçante, les marqueurs.

**Fait mais non jugé.** Les sondes tournent le son coupé. Les sons sont donc vérifiés par leur déclenchement, leur volume et leur nombre, pas à l'oreille, et le dosage du mixage reste à écouter. Le filet de fumée à la bouche ne se voit pas sur une image fixe. Le poids des armes est capturé au milieu d'un demi-tour, il n'a pas été jugé en mouvement.

**Reste faible.** Le flash est caché par l'arme en visée. Les trous de balle sont de petits éclats sans relief. Le bois véritable n'a pas été testé, la couverture nommée palettes est en réalité une bâche.

## Phase 5, animation et caméra du joueur

**Fait.** L'avertissement répété de `ABP_FP_Weapon` venait de la classe d'animation des bras donnée avant que le joueur ait un contrôleur. Le personnage attend maintenant le contrôleur. Un matériau des opérateurs qui échouait à compiler à chaque démarrage est corrigé. Une lumière d'appoint faible, qui n'éclaire que les bras et l'arme, rend l'arme lisible à l'ombre. Détail dans `Docs/FPAnimation.md`, section Lot 20.

**Testé en jeu.** Journal de jeu sans aucun avertissement de script sur toutes les apparitions des sondes finales. Sonde `states`, 16 captures de la vue du joueur (immobile, marche, sprint, glissade, saut, atterrissage, accroupi, visée, rechargement, changement d'arme, pistolet), avec la vitesse, la hauteur de l'œil et le champ de vision relevés.

**Captures.** Fichiers `phase5_*.jpg`.

**Reste faible.** Les mouvements de caméra existants n'ont pas été retouchés, seulement mesurés.

## Phase 6, bots

**Fait.** Les bots ne montaient jamais, un point de patrouille étant jugé atteint depuis le pied de l'escalier. Ils montent, vont à une fenêtre et y guettent. Au contact ils cherchent une position de tir derrière un couvert bas et se baissent quand ils y sont touchés. Les voies de côté se remplissent avant celle du milieu. Leur capsule passe de 55 à 40 cm de rayon, ce qui les empêche de se coincer contre le pied d'un rocher, et un bot retenu sur place saute de côté après une seconde et demie. Détail et tableau dans `Docs/AI.md`, section 7.

**Testé en jeu.** Sonde `aimatch` de 300 secondes sur la version finale, 9 contrôles sur 9, aucun bot inactif, aucun mort dans les 3 secondes après son apparition, aucun bot hors navigation, des éliminations dans les trois voies, 96,5 images par seconde. Le même match a été joué avec les nouveaux comportements coupés pour comparer.

**Captures.** `phase6_bots_en_combat.jpg`.

**Essayé puis retiré.** Fermer la navigation autour du pied des rochers. Cela fermait aussi le passage le long de la paroi ouest et un trajet entre les bases.

**Reste faible.** La voie du milieu reste la plus disputée et la répartition varie beaucoup d'un match à l'autre (17, 32 et 40 éliminations dans un match, 10, 55 et 35 dans le suivant). La part du combat passée à couvert ne bouge pas de façon mesurable, les combats en difficulté Normal étant trop courts pour que le bot atteigne souvent son couvert. Cinq sauts de déblocage subsistent sur 300 secondes, à des endroits isolés dont un revient deux fois sans cause identifiée.

## Phase 7, HUD

**Fait.** Le HUD avait déjà la barre de score, le fil des éliminations, la direction des dégâts, la vie avec sa traînée et l'alerte de munitions. Une boussole est ajoutée au-dessus de la barre de score, et le voile rouge des dégâts est adouci, il montait aux trois quarts du rouge sur les bords après deux touches.

**Testé en jeu.** Sonde `hud`, la boussole lue aux quatre caps, puis 7 captures en combat (sous le feu, en touchant, à l'élimination, munitions basses, rechargement).

**Captures.** Fichiers `phase7_*.jpg`.

**Non fait.** Pas de mini-carte ni d'emplacements d'armes.

## Phase 8, performance et finition

**Fait.** Mesures finales, sondes de carte et d'apparition rejouées sur la version finale, tour complet de 28 captures. Aucune vue ne passant sous 60 en ÉLEVÉ, aucune correction n'a été nécessaire.

**Testé en jeu.** ÉLEVÉ 92,7 images par seconde et 88,0 sur la vue la plus lourde, ULTRA 70,5 et 68,7, mémoire vidéo du jeu 4,4 Go. Sonde `map` 131 sur 131, sonde `spawn` 7 sur 7.

**Captures.** Fichiers `phase8_depart_et_final_*.jpg`, six vues prises au départ du lot et à la fin.

## État de chaque point

| Point | État |
|---|---|
| Réparation et validation de R4 | fait et testé en jeu |
| Lumière et ambiance | fait et testé en jeu |
| Matériaux, pièces modélisées, objets | fait et testé en jeu |
| Coup de vue, flash, traçantes, impacts, douilles | fait et testé en jeu |
| Sons de touche, d'élimination et queues du tir | fait, déclenchement testé en jeu, non écoutés |
| Poids des armes, fumée à la bouche | fait, non jugé en mouvement |
| Erreur de l'Anim Blueprint des bras | fait et testé en jeu |
| Lumière d'appoint de l'arme | fait et testé en jeu |
| Bots aux étages, voies, déblocage | fait et testé en jeu |
| Bots à couvert | fait, effet non mesurable en difficulté Normal |
| Boussole, voile de dégâts | fait et testé en jeu |
| Zones sans navigation autour des rochers | essayé puis retiré |
| Mini-carte, vitrage, poussière en mouvement | non fait |

## Ce qui reste faible

La carte est cohérente et dense, mais ses bâtiments restent des volumes simples, sans plafonds travaillés ni vitrage, et l'air est immobile. Le tir a maintenant une présence, mais personne n'a encore écouté le mixage des nouveaux sons ni joué assez longtemps pour juger le poids de chaque arme. Les bots sont plus crédibles dans leurs déplacements que dans leurs combats, qui restent courts et debout. La marge en ULTRA est de 8 à 10 images par seconde au-dessus de 60 sur la vue la plus lourde, tout ajout visuel lourd devra être mesuré.

## Outils du lot

Les lanceurs sont dans `Tools/Automation` (`run_editor.ps1`, `run_probe.ps1`, `run_commandlet.ps1`, `lookdev.ps1`, `contact_sheet.py`). La carte se reconstruit avec `Tools/MapBuilders/build_quarry_outpost_r4.py`, qui contrôle lui-même escaliers, ouvertures, étages, couvertures, points des bots et passages. La sonde `Tools/Tests/lot19_probe.py` regroupe les parties `body`, `covers`, `map`, `los`, `spawn`, `aimatch`, `perf`, `tour`, `readability`, `gunfeel`, `gunfx`, `states` et `hud`. Les assets du tir se refont avec `Tools/Audio/synth_lot20_gunfeel.py` puis `Tools/AssetSetup/setup_lot20_gunfeel.py`. `Tools/Tests/lot20_nav_map.py` imprime la navigation d'une zone pour chercher où un bot s'arrête.
