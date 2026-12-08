# Rapport du Lot 21, vers un ressenti Modern Warfare

## En bref

Le lot devait sortir le jeu de son aspect fade, de la première seconde à la fin d'une session. Il a porté sur l'arme à l'écran, l'image, la densité de Quarry Outpost R4, la boucle de jeu, un nouveau mode et le son.

L'arme tient maintenant sa place dans la vue, éclairée par ses propres lumières, avec une lunette et des bras refaits. L'image a un ciel photographique, un étalonnage commun aux trois cartes et un sol en couches. Les façades de R4 ont reçu 35 pièces modélisées. Une partie rapporte de l'expérience, des niveaux, des armes, des accessoires et des séries d'éliminations, avec une killcam et un écran de fin. Le mode Domination se joue contre les bots sur les trois cartes, un annonceur parle aux moments clés, et les tirs lointains s'entendent sur toute la carte.

La performance finale est de 92,5 images par seconde en ÉLEVÉ et de 78,7 en ULTRA, avec 9 bots en 1080p, la vue la plus lourde restant à 88,6 et 77,4. Le jeu prend 4,3 Go de mémoire vidéo.

Tout ce qui est dit testé ci-dessous a été vu en jeu, par des sondes qui pilotent une vraie partie et par des captures regardées une à une. Deux choses n'ont pas pu être jugées et sont dites à part. Aucun son n'a été écouté, les sondes tournant le son coupé. Et personne n'a joué une session entière à la main, les sondes déclenchent chaque élément mais ne disent pas si l'ensemble est plaisant.

La phase 6 n'a rien intégré, le dossier de dépôt des assets était vide. Elle reprendra avec « reprends » après le dépôt.

## Essayer le lot

Depuis le menu principal, ouvrir la configuration de la partie. Le mode Domination est la carte du milieu de la section des modes, sa limite de score passe à 100 points. La carte Quarry Outpost R4 est la deuxième de la liste, elle n'a pas été mise par défaut.

En match, la touche G utilise la récompense d'une série (drone à 3 éliminations, frappe aérienne à 5). Le niveau du joueur est sur la carte de l'opérateur du menu principal. Les armes et accessoires gagnés apparaissent dans l'écran des classes.

Les cartes `Industrial` et `L_QuarryOutpost_R3` n'ont pas été modifiées, leurs empreintes sont identiques au départ du lot.

## Avant et après

| Mesure | Au départ du lot | À la fin |
|---|---|---|
| Images par seconde en ÉLEVÉ, 9 bots, trois vues | 89,9, et 87,9 au plus bas | 92,5, et 88,6 au plus bas |
| Images par seconde en ULTRA, 9 bots | 67,9, et 66,9 au plus bas | 78,7, et 77,4 au plus bas |
| Mémoire vidéo prise par le jeu | 4,6 Go | 4,3 Go |
| Anticrénelage | aucun, rendu à 100 % | super résolution temporelle, rendu à 70 % en ÉLEVÉ et 80 % en ULTRA |
| Champ de vision de l'arme du SR96 | 100 degrés, arme énorme | 70 degrés |
| Lumières propres à l'arme | 1 appoint | 3 (clé, liseré, appoint), baissées sous un toit |
| Ciel de R4 | nuages volumétriques du moteur | panorama photographique voilé |
| Sol de R4 | un matériau et 13 décals | un matériau en couches réparties selon le plan de la carte |
| Pièces de façade modélisées | 0 | 35 |
| Modes de jeu | 2 | 3, avec Domination |
| Progression | aucune | 30 niveaux, 5 déblocages, sauvegarde |
| Séries d'éliminations | aucune | drone et frappe aérienne |
| Annonceur | aucun | 20 répliques provisoires |
| Distance à laquelle un tir de bot s'entend | 74 m | toute la carte, 25 dB plus bas à 100 m |
| Sons de pas selon la surface | 3 | 4, avec la terre |

L'ULTRA gagne 11 images par seconde malgré les ajouts. Le gain vient surtout du ciel photographique, qui remplace les nuages volumétriques. Il faut aussi savoir que l'image n'est plus calculée à la résolution de l'écran. L'ÉLEVÉ est rendu à 70 % et l'ULTRA à 80 %, puis la super résolution temporelle reconstruit l'image en 1080p. Au départ du lot le jeu était rendu à 100 %, sans anticrénelage.

## Phase 0, état des lieux

**Fait.** Branche `lot21`, fichier de suivi, lanceurs adaptés au lot, liste des assets à récupérer avec leurs critères (`Docs/ASSETS_A_RECUPERER.md`).

**Testé en jeu.** 28 vues de référence de la carte, 48 vues des six armes (8 situations chacune), images par seconde et mémoire vidéo de départ.

## Phase 1, présentation de l'arme

**Fait.** Chaque arme a sa place à la hanche, réglée arme par arme et effacée en visée. Le SR96 passe d'un champ de 100 à 70 degrés. L'arme et les bras reçoivent une lumière clé et un liseré en plus de l'appoint, baissés à 45 % sous un toit. Les matériaux de la SMG, du SR96, du fusil et du pistolet sont repris. La lunette a un verre sombre traité à la place de ses disques rouges, et sa vue est redessinée (corps de lunette, réticule fin, décor flou autour). Les bras ont des manches en tissu et des gants sombres pour les six tenues. Le projet tournait sans anticrénelage, il passe à la super résolution temporelle. Les décals du sol ne se projettent plus sur l'arme.

**Testé en jeu.** Les six armes recapturées dans les 8 situations, comparées une à une avec le départ. Images par seconde après la phase, 86,8 en ÉLEVÉ et 69,2 en ULTRA.

**Captures.** `Docs/LOT21_captures`, fichiers `phase1_*.jpg` (12 paires avant et après).

**Reste faible.** L'AK-47 en visée montre beaucoup de son couvre-culasse. Le fusil et le pistolet du gabarit gardent leurs formes simples. Les bras sont toujours ceux du mannequin sous leur nouveau tissu.

## Phase 2, image

**Fait.** Ciel photographique voilé sur un dôme tourné vers le soleil de la carte, brume d'horizon et halo. Soleil plus bas, contraste et saturation repris, pied de courbe relevé. Sol en couches (terre tassée, gravier, béton, asphalte, sable, ornières, terre humide) placées par des masques calculés depuis le plan de la carte. Un étalonnage commun, réglable dans les paramètres du projet, appliqué par la caméra du joueur sur les trois cartes.

**Testé en jeu.** Tour des 28 vues avant et après, étalonnage vu sur R3 et sur Industrial sans toucher à leurs fichiers. Images par seconde après la phase, 95,4 en ÉLEVÉ et 78,5 en ULTRA.

**Captures.** Fichiers `phase2_*.jpg` (13 images).

**Reste faible.** R3 et Industrial gardent leur ciel et leurs lumières d'origine, seul l'étalonnage est commun. Les ornières n'ont pas de relief. Tout le sol extérieur de R4 porte un seul matériau physique, les pas y sonnent partout comme sur la terre, même sur les plaques d'asphalte peintes.

## Phase 3, densité de la carte

**Fait.** Les bâtiments du pack Quarry ont été évalués et gardés en décor de fond, leurs ouvertures et leurs niveaux ne correspondent pas aux bâtiments de jeu. Les bâtiments générés ont été repris avec 35 pièces modélisées dans Blender (fenêtres et portes, corniche, bandes d'angle, nervures, descentes d'eau, poutres, tuyaux). Deux lignes électriques, un camion au milieu du terrain le plus ouvert, deux échafaudages, quatre tas, 614 touffes d'herbe sèche et 56 buissons morts.

**Testé en jeu.** Sondes sur la version de la phase, `map` 126 sur 126, `los` 5 sur 5, `spawn` 7 sur 7 au second passage (6 sur 7 au premier, une apparition sur 67 en vue d'un ennemi), `aimatch` 9 sur 9. Images par seconde, 93,2 en ÉLEVÉ et 79,1 en ULTRA.

**Captures.** Fichiers `phase3_*.jpg` (11 images).

**Reste faible.** Jugement honnête, les bâtiments sont mieux habillés mais restent des boîtes à murs lisses et à toit plat. Le kit modulaire de bâtiments est donc confirmé au deuxième rang de la liste d'achats.

## Phase 4, boucle de jeu

**Fait.** Expérience pour chaque action, 30 niveaux, sauvegarde sur le disque. Cinq déblocages (poignée, AK-47, silencieux, AKS-74, viseur reflex), avec un effet réel sur l'arme. Séries d'éliminations, drone à 3 et frappe aérienne à 5. Killcam, vue de 2,8 secondes derrière l'épaule du tireur. Écran de fin avec les trois meilleurs joueurs, l'expérience ligne par ligne, le niveau et les déblocages. Le détail est dans `Docs/Progression.md`.

**Testé en jeu.** La partie `gameloop` de la sonde joue un match entier et déclenche chaque élément, 11 contrôles sur 11, rejoués sur la version finale. Accessoires mesurés sur la même arme aux niveaux 1 et 6 (recul 0,55 puis 0,43, volume du tir 1 puis 0,42, distance d'écoute 30 m puis 12 m).

**Fait mais non testé.** La touche G elle-même n'a pas été pressée, la sonde appelle l'action qu'elle déclenche. La croix de la manette n'a pas été essayée. Le rythme de la progression sur plusieurs parties n'a pas été joué.

**Captures.** Fichiers `phase4_*.jpg` (11 images).

**Reste faible.** Les accessoires se montent tout seuls, il n'y a pas d'écran pour les retirer. La poignée et le viseur n'ont pas de modèle. La killcam est une vue en direct, pas une rediffusion. Aucun avion n'est montré pendant la frappe.

## Phase 5, modes et audio

**Fait.** Mode Domination, trois drapeaux, capture, score d'un point par drapeau tenu toutes les 5 secondes, bots qui prennent et gardent les drapeaux, affichage complet (cases sous le score, marqueurs, boussole, panneau de capture). Annonceur de 20 répliques, une à la fois, au début du match, aux séries, aux drapeaux, aux changements de tête, à la dernière minute et à la fin. Mixage revu. Les tirs s'entendent sur toute la carte, les pas ont un son de gravier sur la terre, les pas ennemis sont plus forts que ceux des alliés, la voix fait baisser l'ambiance, les tirs et les impacts. Le détail est dans `Docs/Domination.md` et dans la section 13 de `Docs/Audio.md`.

**Testé en jeu.** Partie `domination` de la sonde, 10 contrôles sur 10 sur quatre matches de R4, et sur un match de R3 et d'Industrial. Partie `audiomix`, 4 contrôles sur 4. Sortie du jeu enregistrée puis analysée, un tir à 35, 70 et 100 m arrive 8,5, 17,2 et 26,3 dB sous un tir à 5 m, et les tirs baissent de 2,3 dB quand la voix parle. Écran de configuration capturé avec ses trois modes.

**Défauts trouvés par ces mesures et corrigés.** Un bot ennemi apparu au milieu de la carte tenait un drapeau à 6 secondes. La file de l'annonceur se bloquait quand deux répliques arrivaient ensemble. Les tirs restaient muets au delà de 74 m malgré la nouvelle courbe. La voix ne suivait pas le réglage de volume du joueur.

**Fait mais non testé.** Aucun son n'a été écouté, ni la voix, ni le gravier, ni les tirs lointains. Sur R3 et Industrial les drapeaux sont posés par calcul, leur place a été vérifiée par la sonde mais pas réglée.

**Captures.** Fichiers `phase5_*.jpg` (10 images).

**Reste faible.** La voix est une synthèse vocale de Windows passée dans un traitement radio. Elle est provisoire et le droit de la diffuser n'a pas été vérifié. Les drapeaux sont des formes simples. Les bots choisissent chacun leur drapeau, sans plan d'équipe.

## Phase 6, intégration des assets externes

**En attente.** Le dossier `StrikeForce_Import` du disque externe était vide au début de la phase, le 12 novembre. Rien n'a été intégré et rien n'a été ajouté aux crédits pour cette phase. Relancer avec « reprends » après le dépôt, la phase reprendra par l'inventaire.

## Phase 7, performance et finition

**Fait.** Mesures finales dans les deux modes. Les sons de l'annonceur, des séries et des drapeaux sont chargés au début du match, leur premier chargement en plein combat coûtait une image de 119 ms. Les pièces des étages du concasseur et de la tour, et le garage, presque noires, sont rééclairées. L'AK-47 et l'AKS-74, que leur animation de sprint emportait sous l'écran, restent visibles en bas de la vue.

**Testé en jeu.** ÉLEVÉ 92,5 images par seconde et 88,6 sur la vue la plus lourde, ULTRA 78,7 et 77,4, image la plus longue 36 ms. En Domination, ÉLEVÉ 90,5 et ULTRA 76,3. Mémoire vidéo du jeu 4,3 Go. Sondes rejouées sur la version finale, `map` et `los` 127 sur 127, `spawn` et `aimatch` 16 sur 16, `domination` 10 sur 10, `gameloop` 11 sur 11.

**Captures.** Fichiers `phase7_*.jpg`, cinq paires avant et après et les trois planches du tour final.

**Reste faible.** La visée de l'AK-47 a été essayée avec trois distances, aucune n'est meilleure, elle reste telle quelle. Les pièces sont lisibles mais nues.

## État de chaque point

| Point | État |
|---|---|
| Place, champ de vision et lumières de l'arme | fait et testé en jeu |
| Lunette, bras et gants, anticrénelage | fait et testé en jeu |
| Ciel, étalonnage commun, sol en couches | fait et testé en jeu |
| Pièces de façade, lignes électriques, végétation sèche | fait et testé en jeu |
| Expérience, niveaux, déblocages, sauvegarde | fait et testé en jeu |
| Séries, killcam, écran de fin | fait et testé en jeu |
| Touche G et croix de la manette | fait, action testée, touches non pressées |
| Mode Domination contre les bots, sur les trois cartes | fait et testé en jeu |
| Annonceur, déclenchements et file d'attente | fait et testé en jeu, voix non écoutée |
| Portée des tirs, pas sur la terre, baisse sous la voix | fait, mesuré sur la sortie enregistrée, non écouté |
| Sons de la frappe, des séries et des drapeaux | fait, déclenchement testé en jeu, non écoutés |
| Sprint de l'AK-47 et de l'AKS-74, pièces des étages | fait et testé en jeu |
| Intégration des assets externes | en attente, dossier vide |
| Écran pour retirer un accessoire, modèles de la poignée et du viseur | non fait |
| Avion de la frappe, rediffusion de la killcam | non fait |
| Session entière jouée à la main | non fait |

Aucune étape n'a été abandonnée après trois échecs.

## Ce qui reste faible

Le jeu a maintenant une arme présente, une image tenue et une raison de relancer une partie. Il n'a pas encore le niveau de fabrication d'un Modern Warfare, et ce qui manque ne se règle plus par des réglages.

Les bâtiments restent des boîtes, les pièces sont vides, les véhicules sont ceux du pack. Le fusil et le pistolet sont ceux du gabarit, l'AK-47 se vise mal, les bras sont ceux du mannequin. Ces points attendent les assets de la liste, armes, kit de bâtiments, bras et animations en premier.

Le son est construit sur des mesures. La voix de l'annonceur est une synthèse, plusieurs sons sont fabriqués par calcul, et rien n'a été écouté. Une heure d'écoute dira ce qui est juste et ce qui est à refaire.

Les bots jouent l'objectif, chacun pour soi. La killcam ne rejoue pas l'action. La frappe aérienne n'a pas d'avion.

La marge de performance est bonne, 28 images par seconde au-dessus de 60 en ÉLEVÉ et 17 en ULTRA sur la vue la plus lourde.

## À vérifier à la main

Écouter les sons du lot, dans cet ordre. La voix de l'annonceur, les tirs à moyenne et longue distance, les pas sur la terre, la frappe aérienne, puis la baisse du reste quand la voix parle. Jouer un match de Domination et un match à mort par équipe en entier, en utilisant la touche G. Vérifier que le niveau, les armes et les accessoires gagnés sont toujours là après avoir fermé et relancé le jeu. Déposer les assets récupérés dans le dossier de dépôt, puis relancer avec « reprends ».

## Outils du lot

Les lanceurs sont dans `Tools/Automation` (`run_editor.ps1`, `run_probe.ps1`, `run_commandlet.ps1`, `lookdev.ps1`, `contact_sheet.py`) et prennent le lot en paramètre. La sonde `Tools/Tests/lot19_probe.py` a reçu les parties `weaponview`, `wvtune`, `wvexp`, `wvlook`, `wvfix`, `lookshots`, `gameloop`, `domination`, `audiomix` et `setupshot`.

Les assets se refont avec les scripts de `Tools/AssetSetup` (`setup_lot21_weapons.py`, `setup_lot21_sky.py`, `setup_lot21_terrain.py`, `blender_lot21_kit.py`, `import_lot21_assets.py`, `setup_lot21_audio.py`, `setup_lot21_modes.py`) et de `Tools/Audio` (`synth_lot21_sounds.py`, `make_lot21_announcer.ps1`, `process_lot21_announcer.py`, `make_lot21_steps.py`, `analyze_lot21_mix.py`). Les masques du sol viennent de `Tools/MapBuilders/make_r4_ground_masks.py`, et la carte se reconstruit avec `Tools/MapBuilders/build_quarry_outpost_r4.py`.

Les documents du lot sont `Docs/WeaponSystem.md` (section 15), `Docs/Maps/QuarryOutpost.md`, `Docs/Progression.md`, `Docs/Domination.md`, `Docs/Audio.md` (section 13) et `Docs/ASSETS_A_RECUPERER.md`.
