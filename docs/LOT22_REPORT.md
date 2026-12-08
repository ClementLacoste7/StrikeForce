# Rapport du Lot 22, vers un vrai FPS solo contre bots

## En bref

Le lot devait faire passer Strike Force d'une suite d'éléments réussis à un jeu qui tient sur des matchs entiers. Il a été mené en une longue session autonome, jugée sur des parties jouées du début à la fin par un joueur automatique et non plus sur des éléments isolés.

Les bots jouent maintenant en équipe. Ils ont des rôles, se signalent les ennemis, tirent pour fixer, contournent, gardent ce qu'ils tiennent et changent de voie. Les armes ont leurs accessoires visibles, une armurerie, une inspection, deux rechargements distincts. Le fusil et le pistolet du gabarit sont remplacés. La killcam rejoue l'action, la frappe aérienne a son avion, le drone se voit dans le ciel. Les bâtiments de Quarry Outpost R4 ont du relief, des vitres qui cassent et des pièces meublées. Les combattants ont des animations de déplacement armé, de rechargement et de mort. Une deuxième carte complète, Dockside, se joue de nuit sous la pluie. Le menu s'ouvre sur une scène en trois dimensions, un match commence par son titre et finit par un ralenti puis un bilan. Le mixage réagit à l'état du joueur.

En chiffres, avec les règles finales, trente matchs entiers joués par le joueur automatique sur les deux cartes et dans les deux modes. 27 sont serrés. Le temps moyen entre deux combats est de 7 à 8 secondes, la durée de vie moyenne du joueur de 25 à 27,5 secondes selon la carte et le mode. Le jeu tourne hors de l'éditeur, en version de développement et en version Shipping, et un paquet a enchaîné les deux cartes et les deux modes pendant une heure, dix neuf matchs, sans erreur. Avec 9 bots en 1080p, R4 tient 90 à 95 images par seconde en ÉLEVÉ selon ce qui tourne à côté sur le PC, et Dockside 94 à 95. La régression finale, toutes les sondes du lot rejouées sur le dernier binaire, donne 280 contrôles sur 282. Les deux échecs sont ceux de la voie des bâtiments de R4, juste sous leur seuil, 10,8 % des bots dans ce tiers de la carte pour 12 % et 1,9 % du temps à l'étage pour 2 %.

Un point n'est pas tenu. L'équipe du joueur gagne 20 matchs sur 30, soit 67 %, pour une fourchette visée de 35 à 65 %, et 8 sur 10 en match par équipe sur R4. Cinq réglages ont été essayés, deux sont restés. L'écart tient au joueur automatique, meilleur qu'un bot. Deux autres points sont à surveiller. La mémoire réservée par le jeu monte de 0,8 Go en une heure de matchs enchaînés, alors que la mémoire utilisée plafonne et qu'aucun objet ne s'accumule. Et la durée de vie moyenne du joueur sur R4 en match par équipe, 25,1 secondes, est au bord du critère.

Tout ce qui est dit testé ci-dessous a été vu en jeu, par des sondes qui pilotent une vraie partie, par des captures regardées une à une ou par des enregistrements mesurés. Deux réserves valent pour tout le rapport. Aucun son n'a été écouté, le mixage est jugé sur des mesures. Et personne n'a joué à la main, le joueur automatique dit si un match a du rythme et s'il est serré, pas s'il est plaisant.

Aucun asset n'a été téléchargé ni acheté. Le dossier de dépôt `StrikeForce_Import` n'a pas été touché.

## Essayer le lot

Depuis le menu principal, la scène montre l'opérateur choisi avec l'arme de sa classe. ARMURERIE ouvre l'écran des armes, où un accessoire débloqué se monte et se retire d'un clic. JOUER ouvre la configuration, la nouvelle carte DOCKSIDE est la troisième de la liste.

En match, la touche I inspecte l'arme. Un rechargement lancé avec des balles restantes est plus court qu'un rechargement à vide. La touche G utilise la série gagnée, drone d'observation à 3 éliminations, frappe aérienne à 5, drone armé à 7. Après une mort, la killcam rejoue l'action, Espace la passe. Sous 35 % de vie le son s'étouffe et un cœur bat.

Le jeu existe aussi hors de l'éditeur. Les paquets Windows sont sur le disque de stockage, dans le dossier `Work/Lot22` de `StrikeForce_Storage`, et se lancent par `StrikeForce.exe`. `package/Windows` est la version de développement, elle garde ses journaux dans son dossier `StrikeForce/Saved/Logs` et ses réglages à côté d'elle. `package_shipping/Windows` est la version Shipping, sans journaux, qui range ses réglages et sa progression dans le dossier `StrikeForce` des données locales de l'utilisateur, comme un jeu installé. Les deux s'ouvrent sur le menu principal. Les essais automatiques n'y ont rien laissé, ni réglage ni progression. `Tools/Automation/package_game.ps1` refait un paquet, en 11 minutes la première fois puis en 2 à 3 minutes avec `-Iterate`, `-Config Shipping` pour la version Shipping.

Les cartes `Industrial` et `L_QuarryOutpost_R3` n'ont pas été modifiées, leurs empreintes sont identiques au départ du lot. Rien n'a été poussé ni fusionné dans `main`, tout est sur la branche `lot22`.

## Avant et après

| Mesure | Au départ du lot | À la fin |
|---|---|---|
| Façon de juger le jeu | sondes par élément | matchs entiers joués par un joueur automatique, séries de cinq |
| Bots | chacun pour soi | escouades avec rôles, signalements, voies qui tournent |
| Bots dans les trois tiers de R4, match de 6 minutes | centre à 60 ou 70 % avec les premiers ordres | 40 %, 48 % et 13 % |
| Matchs de Domination serrés, série de cinq | 1 sur 5 | 5 sur 5 |
| Victoires de l'équipe du joueur, joueur automatique actif | 13 sur 15 en match par équipe | 20 sur 30, deux cartes et deux modes, 67 % |
| Durée de vie moyenne du joueur sur Dockside | 24,4 et 23,1 secondes | 26,7 et 26,8 secondes |
| Ennemis sortis vivants de la ligne d'une frappe annoncée | 1 sur 3 | 3 sur 3, puis 2 sur 3 |
| Réapparitions à moins de 12 m d'un ennemi | 2 sur 74 | 0 sur 67 sur R4, 0 sur 64 sur Dockside |
| Vie moyenne du joueur automatique, match par équipe sur R4 | 19,0 secondes | 25,1 secondes |
| Fusil et pistolet | modèles du gabarit | carabine avec viseur holographique et main gauche à sa place, pistolet en trois pièces avec son icône |
| Accessoires | effets seulement | modèles montés sur l'arme, armurerie |
| Killcam | vue du tueur en direct | rediffusion de l'élimination |
| Frappe aérienne et drone | explosions et icône | avion, bombes, débris, drone en vol, drone armé en troisième série |
| Bâtiments de R4 | murs lisses, fenêtres vides, pièces nues | 43 reliefs, 46 vitrages, 105 meubles |
| Cartes de combat récentes | 1 | 2, avec Dockside |
| Menu principal | image fixe | scène 3D qui suit la classe et l'opérateur |
| Fin de match | tableau sur un jeu figé | ralenti, titre, bilan du joueur, expérience qui compte |
| Voix de l'annonceur au dessus du reste | 2,0 dB en médiane | 7,3 et 11,5 dB |
| Mixage | fixe, baisse sous la voix | vie basse, explosion, voix renforcée en plein tir |
| Images par seconde sur R4, ÉLEVÉ puis ULTRA | 92,5 et 78,7 | 95,3 et 78,7, 89,8 et 78,5 avec d'autres applications ouvertes |
| Images par seconde sur Dockside, ÉLEVÉ puis ULTRA | sans objet | 93,7 à 95,2 et 76,1 à 77,7 |
| Mémoire vidéo de tout le PC pendant un match | 4,3 Go pour le jeu | 6,0 à 6,6 Go au plus, dont environ 4,5 Go pour le jeu |
| Version hors éditeur | aucune | paquets de développement et Shipping, une heure d'endurance, dix neuf matchs |

## Phase 1, état des lieux et joueur automatique

**Fait.** Branche `lot22`, fichier de suivi, mesures de départ sur les trois cartes. Un joueur automatique écrit en C++ dans le jeu (`UShooterAutoPlayComponent`) joue un match entier à la place du joueur, avec une perception limitée à son champ de vue, un temps de réaction et une erreur de visée. Il tient le journal du match. Des outils en tirent le rythme et l'équilibre, et mesurent le son sur la sortie enregistrée. Les entrées sont testées au niveau des touches.

**Testé en jeu.** 25 contrôles d'entrée sur 25, sauvegarde relue après relance du jeu, premier relevé de deux matchs.

**Trouvé en chemin.** L'accroupissement n'avait aucune touche dans les réglages enregistrés. Une commande sans touche reçoit maintenant la première touche libre.

**Document.** `Docs/AutoPlay.md`.

## Phase 2, bots en équipe

**Fait.** Le sous-système `UShooterSquadSubsystem` donne à chaque équipe des sièges et des rôles, assaut, soutien, flanc, défense. Les bots se signalent les ennemis vus, avec une demi-seconde de retard et jusqu'à 45 m. Le soutien tire sur l'endroit où sa cible a disparu. Un bot blessé attend derrière son couvert que sa vie remonte, puis ressort. Les ennemis quittent la ligne d'une frappe annoncée. En Domination l'équipe attaque un drapeau par vagues, choisit le moins gardé, garde ceux qu'elle tient et reprend celui qu'on lui prend, et son ordre passe avant un ennemi seulement signalé. En match par équipe la voie de poussée change toutes les 40 à 60 secondes.

La vie remonte seule après 4,5 secondes sans dégât, pour tous. Cinq règles gardent le match jouable sans toucher aux dégâts ni à la vie. Un seul bot vise le joueur avec toute sa précision en Normal, deux quand il a 4 éliminations d'avance. L'équipe menée vise un peu mieux, et réagit et repère un peu plus vite. L'équipe d'un joueur inactif est aidée de la même façon. Et en Domination les bots de l'équipe menée reviennent plus vite, de 2,5 à 8 secondes selon l'écart, le délai du joueur ne changeant jamais. Sur une carte de nuit sous la pluie, les bots voient moins loin et repèrent moins vite.

**Testé en jeu.** Les réglages sont jugés sur des séries de cinq matchs entiers joués par le joueur automatique, 9 bots en Normal. Un match est serré quand l'écart final fait moins de 30 % du score du vainqueur. Avec les règles finales, trente matchs.

| Série | Matchs | Serrés | Victoires de l'équipe du joueur | Vie moyenne du joueur |
|---|---|---|---|---|
| Quarry Outpost R4, match par équipe | 10 | 9 | 8 | 25,1 s |
| Dockside, match par équipe | 10 | 10 | 5 | 26,7 s |
| Quarry Outpost R4, Domination | 5 | 5 | 3 | 27,5 s |
| Dockside, Domination | 5 | 3 | 4 | 26,8 s |

Le temps moyen entre deux combats est de 6,8 à 8,0 secondes et la plus longue période sans contact ne dépasse pas 34 secondes. Les critères de rythme sont tenus dans les quatre séries.

Le chemin pour y arriver compte autant que le résultat. En Domination la première série ne donnait qu'un match serré sur cinq, avec des scores de 62 à 30. Les deux équipes y faisaient pourtant autant d'éliminations, 33 contre 29. Depuis que les bots se signalent les ennemis, un bot savait presque toujours qu'un ennemi était quelque part et quittait son drapeau pour aller voir. Trois règles ont été ajoutées l'une après l'autre, chacune mesurée par sa série, l'attaque par vagues, l'ordre de l'équipe qui passe avant un ennemi seulement signalé, puis un délai de réapparition des bots qui suit l'écart de score. La dernière donne cinq matchs serrés sur cinq.

En match par équipe tous les matchs étaient serrés mais l'équipe du joueur en gagnait 13 sur 15. Par bot les deux équipes faisaient jeu égal, 54 éliminations chacune en six minutes sans le joueur. L'avance venait du joueur automatique, deux éliminations pour une mort. Une visée plus large pour ses coéquipiers et un délai de réapparition selon l'écart n'ont rien changé et ont été retirés. Un second bot à pleine visée sur un joueur qui a 4 éliminations d'avance agit sur la cause et reste. Sur Dockside, où l'on se bat à quelques mètres, la visée pèse peu, c'est le premier qui tire qui gagne, et l'équipe du joueur gagnait encore 9 matchs sur 10. Le rattrapage s'étend donc aux réflexes, temps de réaction et vitesse de repérage des bots selon l'écart de score, et Dockside tombe à 5 victoires sur 10. En Domination ces réflexes s'ajoutent au délai de réapparition et corrigeaient trop, 1 victoire sur 5 et 22 secondes de vie, leurs bornes y sont plus étroites.

La fuite devant une frappe annoncée a été mesurée par la sonde `strikeflee`, trois ennemis posés sur la ligne. Au premier essai un seul en sortait, deux étaient tués. Les bots pesaient l'alerte à leur décision suivante, jusqu'à 1,1 seconde plus tard sur 2,6 secondes d'alerte, et fuyaient le centre du premier cercle trouvé, parfois dans le cercle voisin. Corrigé, trois bots sur trois puis deux sur trois sortent vivants.

**Trouvé en chemin.** Le joueur pouvait commencer un match sans personnage quand son point d'apparition était occupé, corrigé. Les réapparitions pouvaient tomber à 11 m d'un ennemi, un point en vue ou à moins de 15 m passe maintenant après tous les autres. Le joueur automatique est resté 107 secondes bloqué à l'étage d'un bâtiment, par sa propre façon de suivre un chemin et non par la carte, corrigé.

**Document.** Le document des bots du dossier `Docs`, section 8.

**Reste faible.** La part de victoires de l'équipe du joueur, 67 % sur trente matchs et 80 % en match par équipe sur R4, dépasse la fourchette de 35 à 65 %. L'écart tient au joueur automatique, qui fait 1,5 à 1,8 élimination par mort quand un bot en fait une. Un joueur plus faible gagnerait moins souvent. Cinq réglages ont été essayés, il n'y en aura pas d'autre sans juger d'abord manette en main.

L'équilibre repose sur des élastiques, la visée et les réflexes des bots selon le score, un second bot sur le joueur en avance et, en Domination, le délai de réapparition. Ils rendent presque tous les matchs serrés, ce qui peut se sentir comme trop régulier. Le joueur automatique reste un instrument de mesure et non un joueur, il fait plus de 3 éliminations par minute.

## Phase 3, armes

**Fait.** Poignée, silencieux et viseur à point rouge sont modélisés et montés sur chaque arme à des points mesurés. Le menu a une armurerie avec aperçu en trois dimensions. La touche I inspecte l'arme. Le rechargement tactique dure 85 % du temps et saute la culasse, le rechargement à vide finit par un à-coup et son bruit. La visée des deux Kalachnikov est dégagée, l'œil passe de 36 et 28 cm à 14 cm de la hausse et le plan de coupe proche de 5 à 2 cm.

Le pistolet est remodelé en trois pièces posées sur les os de l'ancien. Le fusil de la classe Assaut est remplacé par la carabine du pack d'opérateurs, avec son viseur holographique, une lentille de verre et un réticule.

**Testé en jeu.** Sonde `weaponsheet`, chaque arme à la hanche, en visée, en rechargement et en inspection, avec et sans accessoires. Sonde `armory` sur les six armes. Sonde `tpweapons`, arme portée par les bots mesurée de la poignée à la bouche.

**Trouvé en chemin.** Les bots portaient leur arme sans le socket ni le décalage propres à chaque arme. Les Blueprints des deux Kalachnikov héritent de celui du fusil et s'étaient dessinés comme lui après son remplacement, vu dans l'armurerie et corrigé. Les légendes de l'armurerie débordaient d'un bouton sur l'autre.

Le garde main du nouveau fusil, plus fin que celui du gabarit, passait 1,2 cm au dessus de la paume gauche. Chaque arme a maintenant un décalage de la main gauche (`SupportHandOffset`), et la sonde `lefthand` mesure que la main monte de 1,20 cm sur le fusil sans bouger d'un côté ni de l'autre. L'icône du pistolet dans le HUD était encore celle de l'ancien modèle, elle est redessinée d'après les trois pièces du nouveau et vue dans le HUD.

**Captures.** `phase3_*.jpg`.

**Document.** `Docs/WeaponSystem.md`, section 16.

**Reste faible.** Le chargeur du fusil ne bouge pas pendant le rechargement, le squelette d'origine n'a qu'un os. Le relèvement de la main gauche est mesuré, pas jugé à l'œil, 1,2 cm ne se voit pas sur une capture.

## Phase 4, séries et killcam

**Fait.** La killcam rejoue les 3,4 secondes d'avant la mort avec des marionnettes, vues par dessus l'épaule du tueur. La frappe aérienne a un avion qui traverse la carte, des bombes qui tombent, des débris, une colonne de fumée et une secousse de la vue. Le drone tourne dans le ciel avec son feu et son bruit. Une troisième série, le drone armé, vient à 7 éliminations. Le même appareil tourne plus bas pendant 22 secondes et tire des rafales de quatre balles du fusil sur l'ennemi qu'il voit, au nom du joueur.

**Testé en jeu.** Sonde `replay` 5 sur 5, sonde `streaks` 5 sur 5 depuis la crête. Sonde `armeddrone` 3 sur 3, prêt à la septième élimination et pas à la sixième, 26 balles tirées, trois ennemis à découvert éliminés, série du joueur passée de 7 à 9.

**Captures.** `phase4_*.jpg`.

**Document.** `Docs/Progression.md`, section du Lot 22.

## Phase 5, bâtiments

**Fait.** 48 pièces modélisées par script. Sur Quarry Outpost R4, 43 reliefs de façade, des toits équipés, 46 fenêtres vitrées dont 16 entières qui cassent au tir, 105 meubles dans les pièces. Deux poches où l'on restait coincé sont fermées. Les faces intérieures des murs extérieurs portent des marques d'usure, coulures, peinture écaillée, salissures et rouille sur la tôle, 43 sur R4 et 35 sur Dockside, posées par le builder hors des ouvertures et des meubles.

**Testé en jeu.** Sondes `map` et `los` 127 sur 127. `spawn` et `aimatch` 16 sur 16 sur un match de bots de six minutes le 28 novembre, 14 sur 16 dans la régression finale, où les deux contrôles de la voie des bâtiments passent sous leur seuil. 95,3 images par seconde en ÉLEVÉ et 78,7 en ULTRA avec 9 bots, comme au départ du lot, et 89,8 et 78,5 dans la régression finale, avec d'autres applications ouvertes sur le PC. Sonde `glass` 3 sur 3, une vitre entière ne bloque aucun tracé, casse sous le tir et sous une explosion.

**Captures.** `phase5_*.jpg`.

**Document.** `Docs/Maps/QuarryOutpost.md`, section du Lot 22.

**Reste faible.** Plafonds vides, enduit de la même teinte partout, pas de relief rapporté sur la tôle des garages. Les marques d'usure restent discrètes et celles du pied des murs se voient à peine sur les murs sombres. La voie centrale garde l'essentiel des combats, 65 à 76 éliminations sur une centaine en six minutes, et le tiers des bâtiments reçoit 11 à 14 % des bots. Dans la régression finale ce tiers passe sous le seuil de 12 %, et la part du temps des bots à l'étage sous celui de 2 %, deux contrôles qui oscillent d'un match de six minutes à l'autre autour de leur seuil. Une règle qui gardait chaque bot sur sa voie malgré les signalements des autres voies n'y a rien changé et a été retirée. La voie centrale est la voie ouverte à moyenne distance du plan, les combats s'y rejoignent.

## Phase 6, animation des personnages

**Fait.** Une couche d'animation en C++ donne aux bots la marche et la course armées dans huit directions, le rechargement sur les bras, le recul du tir, et une chute choisie selon la direction du coup avant que la physique reprenne le corps. Une explosion projette. Le joueur reçoit une secousse de la vue quand il est touché et un mouvement de caméra pendant un franchissement.

**Testé en jeu.** Sonde `anim`. L'arme d'un bot qui se déplace de côté reste à moins d'un degré de sa ligne de visée dans les huit directions. Sans la couche elle tournait de 80 degrés. Rechargement lu sur les bras, chute par balle puis physique en 0,3 seconde, projection de 2,2 m par une explosion, rechargement tactique en 1,68 seconde contre 2,10 à vide.

**Trouvé en chemin.** L'écusson du pack d'assets se lisait en grandes lettres dans le dos des gilets, en pleine killcam. Il est retiré des trois tenues qui le portaient.

**Captures.** `phase6_*.jpg`.

## Phase 7, deuxième carte

**Fait.** Dockside, un terminal à conteneurs de nuit sous la pluie. Trois voies, le quai et ses grues, le parc à conteneurs, le terminal et ses bâtiments à étage. La carte est générée en entier par son builder, qui réutilise celui de R4 comme une bibliothèque. Quatre pièces sont modélisées pour elle. Un acteur météo fait la pluie autour du joueur, la baisse sous un toit et lance des éclairs.

**Testé en jeu.** Contrôles du builder tous bons. Sondes `map` et `los` 64 sur 64, aucune ligne de vue entre les bases, `spawn` et `aimatch` 16 sur 16 sur un match de bots de six minutes, avec 41 %, 38 % et 21 % des bots dans les trois tiers de la carte dans la régression finale. 93,7 images par seconde en ÉLEVÉ et 76,1 en ULTRA avec 9 bots, 92,4 et 74,6 sur la vue la plus lourde.

Avec les règles finales, dix matchs par équipe et cinq de Domination joués par le joueur automatique. Dix serrés sur dix et cinq victoires en match par équipe, trois serrés et quatre victoires en Domination. Le temps entre deux combats est de 7,7 et 8,0 secondes, la durée de vie moyenne de 26,7 et 26,8 secondes.

**Trouvé en chemin.** La limite ouest était un mur invisible au bord de l'eau. Une clôture la rend visible. Les enseignes et les paniers de sable venaient de la carrière, la carte a maintenant ses enseignes de port et des barrières de béton. Un joueur posté dans la base adverse voyait des ennemis réapparaître à 13 m de lui, la limite est passée à 15 m. On y mourait trop vite, 24,4 et 23,1 secondes de vie moyenne pour 25 visées. De nuit sous la pluie les bots voient maintenant moins loin et repèrent moins vite (`BotSightScale` de l'acteur météo, 0,7), et la vie moyenne est passée à 34,5 et 26,5 secondes avant même les réflexes.

**Captures.** `phase7_*.jpg`.

**Document.** `Docs/Maps/Dockside.md`.

**Reste faible.** L'équipe du joueur gagne encore 4 Dominations sur 5. Ce que la pluie cache vraiment au joueur n'a pas été mesuré, la réduction de vue des bots est un réglage de jeu, pas une mesure de visibilité. La coque du cargo et les grues sont des volumes simples. Le ciel des vues d'ensemble est uniforme.

## Phase 8, présentation

**Fait.** Le menu principal est dessiné par dessus une scène en trois dimensions, l'opérateur choisi sous un lampadaire avec l'arme de sa classe, et la scène suit les choix du joueur. Un match lancé depuis le menu s'ouvre sur le titre de la carte et ses règles. La fin de match est une séquence, dernière seconde au ralenti sous le titre, puis tableau avec le bilan du joueur et l'expérience qui compte. La carte R4 a enfin son image dans la configuration.

**Testé en jeu.** Sondes `menustage` 5 sur 5, `intro`, `endscreen` 6 sur 6.

**Captures.** `phase8_*.jpg`.

## Phase 9, audio

**Fait.** Tirs lointains en couches pour quatre armes de plus. Ambiances par zone sur les deux cartes. Quinze sons synthétisés. Mixage dynamique, monde étouffé et battement de cœur à vie basse, assourdissement après une explosion, voix de l'annonceur renforcée quand un tir vient d'être entendu.

**Mesuré.** Sonde `dynmix` 4 sur 4. Sur les enregistrements, la vie basse retire 10,9 dB au dessus de 4 kHz et une explosion 9,3 dB. Sur deux matchs enregistrés, la voix dépasse le reste de 6 dB sur 90 et 100 % des répliques, sans écrêtage, à -16,5 et -16,1 LUFS. Les trois critères audio tiennent. Ils ne tenaient pas au départ, la voix était à 2 dB.

**Document.** `Docs/Audio.md`, section 14.

**Reste faible.** Rien n'a été écouté.

## Phase 10, version hors éditeur

**Fait.** Le projet se construit en paquet Windows par `Tools/Automation/package_game.ps1`, compilation de la cible jeu, cuisson des cinq cartes et des dossiers nommés dans `Config/DefaultGame.ini`, puis assemblage sur le disque de stockage, en version de développement ou Shipping. `Tools/Automation/run_package.ps1` lance un paquet sur une adresse de niveau, relève sa mémoire toutes les 5 secondes et rapatrie les journaux du joueur automatique. Une version Shipping ignore la carte donnée en premier argument, vérifié, le match lui est donc demandé par `-SFAutoMatch`, lu par la fonction `OnStart` de `UStrikeForceGameInstance`. La boucle d'endurance alterne les deux cartes récentes et les deux modes par équipes.

**Testé en jeu.** Paquet de développement construit en 11 minutes la première fois, puis en 2 minutes, 2 711 paquets cuits, 1,9 Go, aucune erreur. Paquet Shipping en 2,7 minutes, 1,71 Go. Un match à mort par équipe joué en entier dans chacun par le joueur automatique, 30 à 27 sur R4 dans le premier, 30 à 28 sur Dockside dans le Shipping, le jeu se ferme seul à la fin. Le Shipping range ses réglages et sa progression dans les données locales de l'utilisateur, l'essai les a remis en l'état.

Deux endurances dans le paquet de développement. La première, de 30,6 minutes, a enchaîné dix matchs. La seconde, de 60,6 minutes après les derniers réglages, en a enchaîné dix neuf, Quarry Outpost R4 et Dockside en alternance, deux matchs à mort par équipe puis deux de Domination, sans erreur fatale ni matériau par défaut dans son journal.

| Match de l'endurance d'une heure | Minute | Mémoire utilisée |
|---|---|---|
| 1, R4, match par équipe | 3,0 | 2 227 Mo |
| 10, Dockside, match par équipe | 30,6 | 2 832 Mo |
| 11, R4, Domination | 34,2 | 2 269 Mo |
| 15, R4, Domination | 47,1 | 2 355 Mo |
| 19, R4, Domination | 60,3 | 2 556 Mo |

La mémoire utilisée monte pendant la première demi heure puis retombe et oscille entre 2,2 et 2,6 Go, avec une crête à 3 188 Mo. La mémoire réservée par le processus passe de 6,5 Go après une minute à 7,3 Go au bout d'une heure.

**Trouvé en chemin.** Les journaux du paquet ont montré deux matériaux que le jeu empaqueté remplaçait par le matériau gris par défaut. Celui des cils d'un opérateur ne compilait pas depuis le Lot 17, sa texture par défaut n'était pas du bon type, et l'éditeur le disait dans un avertissement que personne ne lisait. Celui des débris de la frappe aérienne n'était pas déclaré pour des maillages instanciés, ce que l'éditeur répare seul et que le paquet ne peut pas faire. Les deux sont corrigés, le journal de cuisson n'a plus d'échec de matériau. Les dossiers d'assets que le code charge par leur chemin ont été ajoutés à la cuisson.

**Reste faible.** La mémoire réservée par le jeu monte de 0,8 Go en une heure d'enchaînement de matchs, alors que la mémoire utilisée plafonne vers 2,5 Go. Ce n'est pas une fuite d'objets. Un recensement au début de chaque match, sur six matchs courts de suite, montre que rien ne s'accumule, 61 607 objets au deuxième match et 61 164 au sixième, aucune classe en hausse régulière, aucun niveau gardé après son déchargement, et sur une même carte la mémoire se stabilise dès le troisième match. Ce sont des caches qui se remplissent, textures et ressources de rendu. La cuisson laisse un dossier `Build` à la racine du projet, hors du dépôt, et avertit d'un réglage d'entrée du gabarit pour mobile qui pointe vers un asset absent, sans effet sur PC.

## Boucle d'amélioration

Une fois les phases écrites, le jeu a été rejugé par cycles. Chaque cycle part d'un jugement, séries de matchs, planches de captures, mesures sur enregistrement ou journaux du paquet, corrige ce qu'il trouve de pire puis revérifie en jeu. Treize cycles ont été faits, les six derniers après la reprise du 30 novembre.

| Cycle | Jugé sur | Trouvé | Corrigé | Revérifié |
|---|---|---|---|---|
| 1, son | deux matchs enregistrés | la voix de l'annonceur à 2 dB au dessus du reste, loin des 6 dB visés, et une mesure qui comparait deux répliques entre elles | volume de base, renfort quand un tir vient d'être entendu, baisse plus profonde du reste, mesure refaite | 7,3 et 11,5 dB en médiane, 6 dB tenus sur 90 et 100 % des répliques |
| 2, armes et menus | planches des armes, de l'armurerie et de la configuration | visée médiocre du nouveau fusil, Kalachnikov dessinées comme lui, légendes qui débordent, carte R4 sans image, écusson du pack d'assets dans le dos des gilets, arme des bots jamais mesurée | viseur holographique du pack, valeurs propres rendues aux Kalachnikov, légendes, image, écusson retiré, mesure de la poignée à la bouche | sondes `weaponsheet`, `armory`, `tpweapons`, `menustage` |
| 3, rythme et équilibre | seize séries de cinq matchs | joueur automatique 107 secondes bloqué à un étage, Domination serrée 1 fois sur 5, match par équipe gagné 13 fois sur 15 | suivi de chemin du joueur automatique, vagues, ordre avant l'ennemi signalé, délai de réapparition en Domination, second bot sur le joueur en avance, deux réglages sans effet retirés | 20 matchs serrés sur 20, 10 gagnés |
| 4, Dockside | planches, sondes de la carte | enseignes et paniers de sable venus de la carrière, bureaux vides, coque du cargo plate, tissu des paniers trop clair, ennemis qui réapparaissent à 13 m d'un joueur posté dans leur base | enseignes du port, barrières de béton, postes de travail, bande et liston, teinte, dernier recours des réapparitions porté de 12 à 15 m | builder tous contrôles bons, `map` et `los` 64 sur 64, réapparition la plus proche à 17 m dans la régression finale |
| 5, paquet | journal de cuisson, journaux du jeu empaqueté, mémoire | matériau des cils d'un opérateur qui ne compilait pas depuis le Lot 17, matériau des débris de la frappe non déclaré pour des maillages instanciés, tous deux remplacés par le matériau par défaut dans le paquet, endurance prévue sur une seule carte, réglages et progression de test laissés dans le paquet | texture par défaut du bon type, indicateur d'usage, boucle d'endurance qui alterne les deux cartes et les deux modes, lanceur qui laisse le paquet comme il l'a trouvé | paquet refait, journal de cuisson sans échec de matériau, 30,6 minutes d'endurance sur dix matchs, un dernier match joué sur Dockside dans le paquet final, captures regardées, journal sans avertissement de matériau |
| 6, outils et régression | toutes les sondes du lot rejouées sur le binaire du 28 novembre | sauvegarde de profil du joueur laissée modifiée par un lancement interrompu, variable d'une série qui passait à la suivante, deux contrôles qui basculaient d'un match court à l'autre | profil remis en place, lanceur qui se répare seul et qui nettoie ses variables, match de bots de 6 minutes pour ces contrôles | 278 contrôles sur 279 en 14 lancements, le dernier tenait à l'ordre de deux tests et passe une fois rejoué seul |
| 7, mémoire | endurance de 30 minutes, recensement des objets au début de six matchs | 446 Mo de plus en dix matchs dans le paquet | rien à corriger, aucun objet ne s'accumule et la mémoire se stabilise au troisième match sur une même carte | `Tools/Tests/objects_growth.py` sur le journal d'une série lancée avec `SF_SERIES_OBJECTS=1` |
| 8, Dockside | deux séries de cinq matchs | vie moyenne de 24,4 et 23,1 secondes, sous le critère | les bots voient moins loin et repèrent moins vite sous la pluie de nuit | 34,5 et 26,5 secondes |
| 9, voies de R4 | matchs de bots de six minutes | 70 éliminations sur 97 dans la voie centrale | une règle gardant chaque bot sur sa voie malgré les signalements, sans effet, retirée | 76 sur 101, rien de mesurable |
| 10, équilibre | trente matchs | l'équipe du joueur gagne 9 matchs par équipe sur 10 sur Dockside | les réflexes des bots suivent l'écart de score, bornes plus étroites en Domination | 5 sur 10 sur Dockside, 20 sur 30 en tout, vie au dessus de 25 secondes partout |
| 11, armes | captures, mesure de la main | main gauche 1,2 cm sous le garde main du fusil, icône du pistolet ancienne | décalage de la main par arme, icône redessinée d'après le modèle | main montée de 1,20 cm sans autre déplacement, icône vue dans le HUD |
| 12, bâtiments | planches des intérieurs | l'étage des concasseurs, un mur uni avec ses fenêtres | marques d'usure sur les faces intérieures, 43 sur R4 et 35 sur Dockside | photographiées de face par la sonde `wearcheck` |
| 13, frappe aérienne | sonde `strikeflee` | un ennemi sur trois sort de la ligne d'une frappe annoncée | décision avancée à l'alerte, sortie la plus proche de toutes les zones, avant l'accroupissement | 3 sur 3 puis 2 sur 3 sortis vivants |
| fin | régression sur le binaire final, 17 lancements | deux contrôles de la voie des bâtiments de R4 sous leur seuil | rien, la faiblesse est connue et décrite | 280 contrôles sur 282 |

Ce que la boucle n'a pas touché est dans la section des points faibles.

## État de chaque point

Chaque point du prompt, dans son ordre. « Vu en jeu » veut dire vu par une sonde qui pilote une partie ou par une capture regardée. « Mesuré » veut dire chiffré sur une série de matchs ou sur un enregistrement.

| Point | État | Preuve |
|---|---|---|
| 1.1 Branche, suivi, compilation | fait | branche `lot22`, `Saved/Lot22/PROGRESS.md` |
| 1.2 Références des trois cartes | fait, mesuré | images par seconde et mémoire vidéo au départ |
| 1.3 Joueur automatique | fait, vu en jeu | matchs entiers joués, dans l'éditeur et dans le paquet |
| 1.4 Mesures de rythme et d'équilibre | fait | `Tools/Tests/autoplay_metrics.py` |
| 1.5 Mesures audio | fait | `Tools/Audio/analyze_match_audio.py` |
| 1.6 Premier relevé | fait, mesuré | deux matchs de départ |
| 1.7 Sauvegarde et entrées | fait, vu en jeu | 3 contrôles sur 3 après relance, 25 sur 25 au niveau des touches |
| 2.1 Rôles par escouade | fait, mesuré | parts des rôles dans chaque série |
| 2.2 Domination en équipe | fait, mesuré | vagues, ordres tenus, série `P2_dom5i` |
| 2.3 Contournements, sorties de couvert, suppression | fait, mesuré | compteurs des séries |
| 2.4 Signalements, réactions aux séries | fait, mesuré | signalements comptés dans chaque série, fuite devant une frappe 3 sur 3 puis 2 sur 3 |
| 2.5 Critères de rythme et d'équilibre | fait, mesuré, un critère non tenu | 30 matchs, 27 serrés, rythme et vie tenus ; 67 % de victoires pour 35 à 65 % visés |
| 2.6 Cinq matchs par mode | fait | dix par mode et par carte en match par équipe, cinq en Domination, joueur actif ; séries à joueur inactif sur R4 |
| 3.1 Visée des Kalachnikov | fait, vu en jeu | planches `phase3_*` |
| 3.2 Fusil et pistolet | fait, vu en jeu, mesuré | sondes `weaponsheet`, `tpweapons` et `lefthand` |
| 3.3 Accessoires visibles | fait, vu en jeu | planches par arme |
| 3.4 Armurerie | fait, vu en jeu | sonde `armory` |
| 3.5 Inspection, changement d'arme | fait, vu en jeu | inspection vue sur chaque arme, le changement d'arme garde son geste d'avant |
| 3.6 Planches des armes | fait | 40 captures |
| 4.1 Killcam rediffusée | fait, vu en jeu | sonde `replay` |
| 4.2 Avion de la frappe | fait, vu en jeu | sonde `streaks` |
| 4.3 Drone visible | fait, vu en jeu | sonde `streaks` |
| 4.4 Troisième série | fait, vu en jeu | sonde `armeddrone` |
| 5.1 Relief des murs | fait, vu en jeu | planches `phase5_*` |
| 5.2 Toits | fait, vu en jeu | planches `phase5_toits` |
| 5.3 Vitrage | fait, vu en jeu | sonde `glass` |
| 5.4 Intérieurs meublés | fait, vu en jeu | 105 meubles, aucun devant une porte, marques d'usure sur les murs |
| 5.5 Sondes et images par seconde | fait, mesuré | `map`, `los`, `spawn`, `perf` |
| 6.1 Animation des bots | fait, vu en jeu | sonde `anim` |
| 6.2 Animation du joueur | fait, vu en jeu | sonde `anim` |
| 7.1 Plan, builder, kit de Dockside | fait | contrôles du builder tous bons |
| 7.2 Lumière, pluie, ambiance | fait, vu en jeu, pluie non écoutée | planches `phase7_*` |
| 7.3 Sondes, rythme, images par seconde | fait, mesuré | sondes à 100 %, quinze matchs, vie moyenne 26,7 et 26,8 s |
| 7.4 Menu et planche | fait | carte DOCKSIDE dans la configuration |
| 8.1 Menu avec scène 3D | fait, vu en jeu | sonde `menustage` |
| 8.2 Aperçus, écran de chargement | fait, vu en jeu | la scène suit la classe et l'opérateur |
| 8.3 Introduction, fin de match, transitions | fait, vu en jeu | sondes `intro` et `endscreen` |
| 9.1 Tirs en couches, manipulations | fait, mesuré, non écouté | couches de distance sur quatre armes |
| 9.2 Ambiances, sons des séries | fait, non écouté | sources posées par les builders |
| 9.3 Mixage dynamique, critères audio | fait, mesuré, non écouté | sonde `dynmix`, enregistrements |
| 10.1 Paquet Windows | fait, développement et Shipping | 1,9 et 1,71 Go, journal de cuisson sans erreur, un match joué dans chacun |
| 10.2 Partie jouée dans le paquet | fait, vu en jeu | match complet, fermeture du jeu par lui même |
| 10.3 Endurance de 30 minutes | fait, mesuré | 30,6 puis 60,6 minutes, 19 matchs, mémoire utilisée qui plafonne vers 2,5 Go |
| 11.1 Rapport et captures | fait | ce document, `Docs/LOT22_captures` |
| Boucle d'amélioration | treize cycles | section précédente |

## Décisions prises seul

Le prompt demandait de ne poser aucune question. Voici les choix faits, chacun avec sa raison. Le détail est dans `Saved/Lot22/PROGRESS.md`.

| Décision | Raison |
|---|---|
| Joueur automatique écrit en C++ dans le jeu | il doit tourner dans le paquet, où l'outil Python de l'éditeur n'existe pas |
| La vie remonte seule après 4,5 secondes | règle du genre visé, elle donne un sens au couvert et rapproche la durée de vie du critère |
| Équilibrage par la visée des bots selon le score | tenir des matchs serrés sans toucher à la vie ni aux dégâts |
| Un seul bot à pleine visée sur le joueur en Normal | le joueur mourait sous un feu croisé sans pouvoir répondre |
| Difficulté Normal adoucie | la moitié des morts venait moins de 2,5 secondes après le premier contact |
| Poussée qui change de voie, second assaut sur la troisième voie | les deux équipes restaient au centre tout le match |
| Point de réapparition vu ou à moins de 15 m d'un ennemi en dernier recours | la pénalité de distance était presque nulle à 11 m, et à 12 m un joueur posté dans une base voyait encore des ennemis apparaître à 13 m |
| Drone armé en troisième série, qui tire les balles du fusil au nom du joueur | il réutilise l'appareil, la balle et les dégâts existants, et ses éliminations comptent comme celles du joueur sans règle nouvelle |
| En Domination, l'ordre de l'équipe passe avant un ennemi seulement signalé | les bots quittaient leur drapeau pour aller voir, une équipe gagnait les combats et perdait le match |
| Attaque d'un drapeau par vagues | envoyés un par un, les attaquants tombaient un par un devant les gardes |
| Enseignes et barrières propres au port sur Dockside | les enseignes et les paniers de sable venaient de la carrière |
| En Domination, délai de réapparition des bots selon l'écart de score | le score vient des drapeaux tenus, donc du nombre de bots près d'eux, et la visée seule ne ramenait pas une équipe |
| Un second bot à pleine visée sur un joueur qui a 4 éliminations d'avance | l'équipe du joueur gagnait 13 matchs par équipe sur 15, par lui seul, c'est le seul levier qui agit sur la cause |
| Deux réglages d'équilibre retirés après mesure | coéquipiers moins précis puis délai de réapparition en match par équipe, sans effet ou pire, un réglage qui ne fait rien n'a pas à rester |
| Pas de réglage sur la part de victoires d'une série de cinq | cinq matchs décidés à 3 points près relèvent du hasard, trois essais avaient déjà été faits |
| Pas de réglage propre à Dockside | les règles sont communes aux cartes et venaient d'être mesurées, la vie moyenne y manque le critère d'une à deux secondes |
| Match de bots de 6 minutes dans la régression | sur 150 secondes deux contrôles basculaient d'un match à l'autre autour de leur seuil |
| Paquet posé sur le disque de stockage, endurance sur les deux cartes et les deux modes | garder le disque C libre, et charger puis décharger chaque carte plusieurs fois |
| Shipping laissé de côté | il ignore la carte donnée en ligne de commande, le joueur automatique n'aurait pas pu y prouver un match |
| Vitres qui ne bloquent rien | une fenêtre doit se jouer pareil avec ou sans verre |
| Plan de coupe proche à 2 cm | permettre à l'œil de se tenir au dessus du boîtier des Kalachnikov |
| Reprise du 30 novembre, continuer la boucle sur les points faibles du rapport | l'utilisateur a demandé de finir ce qui avait été demandé |
| Vue des bots réduite sous la pluie de Dockside | un réglage propre à la carte qui ne touche ni la vie ni les dégâts et agit sur les combats rapprochés |
| Réflexes des bots selon l'écart de score, bornes plus étroites en Domination | la visée seule ne ramenait pas une équipe là où l'on se bat à quelques mètres, et en Domination le délai de réapparition fait déjà le travail |
| Arrêt des réglages sur la part de victoires | cinq essais faits, l'écart restant tient au joueur automatique, à juger manette en main |
| Règle de voie des signalements retirée | aucun effet mesurable, un réglage sans effet n'a pas à rester |
| Fuite vers la sortie la plus proche de toutes les zones d'une frappe | les cinq zones se chevauchent le long de la ligne, fuir le centre d'une zone pouvait mener dans la suivante |
| Décalage de la main gauche propre à chaque arme | le nouveau fusil a un garde main plus fin, sans toucher au placement des autres armes |
| Usure intérieure posée par le builder | un réglage du builder vaut pour les deux cartes et se refait avec elles |
| Match du Shipping demandé par `-SFAutoMatch` | le Shipping ignore la carte en premier argument, vérifié |
| Pistolet en pièces sur les os de l'ancien | garder animations, mains et sockets |
| Fusil du pack d'opérateurs, avec son viseur holographique | un cran de mire ajouté à la main donnait une visée médiocre, le viseur d'origine donne la visée attendue |
| Animations des bots dans la couche C++ | un graphe d'animation ne se modifie pas par script |
| Dockside, port de nuit sous la pluie | l'ambiance la plus éloignée de la carrière avec le moins de pièces nouvelles |
| Clôture le long du quai | une limite de carte doit se voir |
| Dernière seconde au ralenti, plus aucun dégât après la fin | le résultat tombait sur un jeu figé |
| Voix de l'annonceur renforcée en plein tir | une seule valeur ne tenait pas le critère sans être trop forte au calme |
| Écusson du pack retiré des gilets | le nom d'un pack d'assets ne doit pas se lire dans le jeu |

## Ce qui reste faible

Par ordre d'importance pour un joueur.

Rien n'a été écouté. Le mixage, la voix, la pluie, les tirs lointains sont jugés sur des mesures.

Personne n'a joué à la main. Le joueur automatique fait plus de 3 éliminations par minute, c'est un instrument de mesure. Les règles d'équilibre ont été réglées contre lui et rendent presque tous les matchs serrés, ce qui peut se sentir comme trop régulier.

L'équipe du joueur gagne deux matchs sur trois, au dessus de la fourchette visée, et quatre sur cinq en match par équipe sur R4. Le second bot qui vise un joueur en avance et les réflexes qui suivent le score sont les règles à juger en premier manette en main.

La durée de vie moyenne du joueur sur R4 en match par équipe, 25,1 secondes, est au bord du critère depuis les réflexes.

La mémoire réservée par le jeu monte de 0,8 Go en une heure de matchs enchaînés. La mémoire utilisée plafonne vers 2,5 Go et aucun objet ne s'accumule, mais une session de plusieurs heures n'a pas été mesurée.

Côté image, le chargeur du fusil ne bouge pas pendant le rechargement. Les plafonds sont vides, la tôle des garages n'a pas de relief rapporté, les marques d'usure des murs sont discrètes. La coque du cargo et les grues de Dockside sont des volumes simples. Les cils de l'opérateur SWAT n'ont pas pu être vus, il porte une cagoule et des lunettes de vision nocturne, leur correction est attestée par le journal de cuisson seulement.

La voix de l'annonceur reste celle du synthétiseur de Windows, provisoire, comme au Lot 21.

## À vérifier à la main

Trois choses ne se jugent qu'à la main, par ordre d'importance.

Écouter. Le niveau de la voix de l'annonceur, relevé de 8 dB pendant le lot pour tenir un critère mesuré, est le premier point. Viennent ensuite le battement de cœur et l'étouffement à vie basse, l'assourdissement après une explosion, la pluie de Dockside et son passage sous un toit, les tirs lointains des quatre armes refaites.

Jouer un match entier de chaque mode sur chaque carte récente, en regardant trois choses. Le fusil d'assaut en main, sa visée dans le viseur holographique et la place de la main gauche sous le garde main. La séquence de fin, ralenti, titre, tableau. Et le comportement des bots, qui attaquent par vagues en Domination, gardent leur drapeau, dont un second vise juste quand on a 4 éliminations d'avance, et qui réagissent plus vite quand leur équipe est menée. Ce sont les règles à juger en premier, elles ont été réglées contre un joueur automatique. Sur Dockside, dire si la pluie gêne autant le joueur qu'elle gêne maintenant les bots.

Regarder la scène du menu en changeant de classe et d'opérateur, et l'armurerie arme par arme. Lancer aussi une fois chaque paquet Windows, développement et Shipping, ils n'ont été vus que par leurs journaux et par les captures du joueur automatique.

## Outils du lot

Les lanceurs sont dans `Tools/Automation`. `run_series.ps1` joue une série de matchs automatiques, `lookdev_dock.ps1` reconstruit Dockside et fait ses planches, `package_game.ps1` fait le paquet Windows, de développement ou Shipping, `run_package.ps1` le lance et relève sa mémoire (`-Shipping` pour la version Shipping), `regression_lot22.ps1` rejoue toutes les sondes du lot et donne une ligne par lancement. `run_probe.ps1`, `run_editor.ps1` et `lookdev.ps1` servent comme aux lots précédents.

La sonde `Tools/Tests/lot19_probe.py` a reçu les parties `autoplay`, `autoseries`, `inputkeys`, `savecheck`, `armory`, `weaponsheet`, `replay`, `closeups`, `streaks`, `armeddrone`, `anim`, `tpweapons`, `menustage`, `intro`, `endscreen`, `dynmix`, `glass`, `spots`, `faces`, `strikeflee`, `lefthand` et `wearcheck`. `Tools/Tests/objects_growth.py` compare les recensements d'objets d'une série lancée avec `SF_SERIES_OBJECTS=1`.

Les assets se refont avec `Tools/AssetSetup` (`blender_lot22_weapons.py`, `blender_lot22_pistol.py`, `blender_lot22_streaks.py`, `blender_lot22_kit.py`, `blender_lot22_dock.py`, `import_lot22_weapons.py`, `import_lot22_assets.py`, `setup_lot22_weapons.py`, `setup_lot22_rifle.py`, `setup_lot22_pistol_icon.py` avec `ui_art/pistol_silhouette.py`, `make_lot22_dock_textures.py`, `setup_lot22_dock.py`, `setup_lot22_look.py`, `setup_lot22_audio.py`), `Tools/Audio` (`synth_lot22_sounds.py`, `analyze_match_audio.py`, `analyze_lot22_mix.py`) et les builders de `Tools/MapBuilders` (`build_quarry_outpost_r4.py`, `build_dockside.py`).

Les documents du lot sont `Docs/AutoPlay.md`, le document des bots (section 8), `Docs/WeaponSystem.md` (section 16), `Docs/Progression.md`, `Docs/Maps/Dockside.md`, `Docs/Maps/QuarryOutpost.md` et `Docs/Audio.md` (section 14).
