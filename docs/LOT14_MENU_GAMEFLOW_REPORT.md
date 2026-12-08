# Lot 14 — Menus, parcours de partie et expérience UI

Date : 5 novembre 2026. Moteur : Unreal Engine 5.6.1. Aucun commit, aucun push : tout le lot est dans l'arbre de travail.

**Références visuelles**, dans `C:\Dev\StrikeForce\Docs\ArtDirection\`, examinées une par une à leur résolution :
- `MenuPrincipal.png` ;
- `HUD.png` ;
- `Paramètres.png` ;
- `Scoreboard.png`.

**Éléments fournis**, au même endroit, importés au début du lot (ils n'étaient pas encore dans le Content Browser) :
- `ImageDeFondMenuPrincipal.png` ;
- `MusiqueMenu2.wav`.

Les références sont des captures d'autres jeux. Leur **composition** a été reprise : placement, proportions, hiérarchie, transparences, densité. Leurs logos, noms et éléments de marque ne l'ont pas été : tout reste à l'identité Strike Force (palette, emblème, polices).

Légende :
- **[TESTÉ]** : vérifié en jeu par une sonde automatique (`-game`, vrais widgets, vrais chargements de niveau, vrais événements de dégâts) ;
- **[THÉORIQUE]** : vérifié par lecture du code et par compilation seulement ;
- **[MANUEL]** : à vérifier par toi (section 21).

---

## 1. Architecture existante

Avant ce lot :
- **Démarrage** :
  - `GameDefaultMap = MainMenu`, mais `EditorStartupMap = Industrial` : l'éditeur s'ouvrait sur Industrial, et Play lançait directement une partie.
  - `GameInstanceClass` était le GameInstance par défaut d'Unreal.
- **MainMenu** : `AShooterMenuGameMode` et `AShooterMenuPlayerController`, qui affichait `UShooterMainMenuUI` (Lot 13). JOUER ouvrait Industrial directement.
- **Industrial** : `BP_ShooterGameMode` (`AShooterGameMode`). Les règles étaient fixes : match à mort par équipe, 15 éliminations, 5 minutes.
- **Bots** : 3 bots placés dans la carte, tous ennemis.
  - L'IA (StateTree) ne visait que les acteurs portant le tag `Player` : les bots ne se battaient jamais entre eux, et il n'existait aucun bot allié.
- **GameState** (Lot 13) : participants, éliminations, scores d'équipe.
- **Audio** : `UStrikeForceAudioSubsystem` (sous-système de GameInstance) appliquait déjà les volumes. La classe de son `SC_SF_Music` existait, mais aucune musique.

## 2. Nouveaux widgets et classes

| Fichier | Rôle |
|---|---|
| `Variant_Shooter/ShooterMatchTypes.h` (nouveau) | `EShooterMatchMode` (Deathmatch, TeamDeathmatch), `EShooterBotDifficulty`, `FShooterBotDifficultyParams`, `FShooterMapInfo`, `FShooterMatchSettings` (bornes et répartition des équipes) |
| `Variant_Shooter/StrikeForceGameInstance.h/.cpp` (nouveau) | GameInstance du projet : catalogue des cartes jouables, réglages de la prochaine partie (conservés entre les cartes), `LaunchMatch`, `ReturnToMainMenu`, libellés des modes et difficultés |
| `UI/ShooterMatchSetupUI.h/.cpp` (nouveau) | écran CONFIGURATION DE PARTIE |
| `UI/ShooterMainMenuUI` (réécrit) | menu principal sur `ImageDeFondMenuPrincipal`, configuration, crédits, chargement |
| `UI/ShooterScoreboardUI` (réécrit) | tableau des scores d'après la référence, deux modes |
| `UI/ShooterUIButton` (étendu) | styles `Hero`, `HeroPrimary` (entrées du menu principal) et `Card` (choix de la configuration) |
| `UI/ShooterMatchHUD`, `ShooterMatchEndUI`, `ShooterSettingsUI` | adaptés (sections 11, 13 et 17) |
| `Audio/StrikeForceAudioSubsystem`, `StrikeForceAudioSettings` | musique de menu persistante |
| `ShooterGameMode`, `ShooterGameState`, `ShooterPlayerController`, `ShooterMenuGameMode`, `ShooterCharacter`, `AI/ShooterNPC`, `AI/ShooterAIController`, `AI/ShooterStateTreeUtility` | règles, bots, hostilité, musique |

Toute l'interface reste construite en C++ / UMG. Les valeurs sont mises à jour par événements ou par des minuteries courtes (HUD 0,2 s, tableau des scores 0,5 s et seulement quand il est affiché). Aucune liaison de propriété (« binding ») n'est évaluée à chaque image. Les `NativeTick` ne servent qu'aux animations courtes et aux marqueurs des alliés (projection de quelques positions).

## 3. Menu principal

`UShooterMainMenuUI` :
- **Trois entrées principales** sur la droite, dans la zone libre de l'image, sans toucher le soldat :
  - **JOUER** (orange plein, légende « PARTIE CONTRE DES BOTS ») ;
  - **PARAMÈTRES** ;
  - **QUITTER**.
- Chaque entrée a une case d'icône, un séparateur et un grand libellé, comme dans la référence. États : normal, survolé, focus clavier/manette (contour orange), sélectionné, désactivé.
- **Logo existant réutilisé** : l'emblème Strike Force (`T_UI_Emblem`, Lot 13) et le nom STRIKE FORCE, en haut à gauche.
- **Carte « PROCHAINE PARTIE »** sous les entrées, à la place des « daily challenges » de la référence. Elle affiche les vrais réglages mémorisés : carte, mode, équipes, difficulté, fin de partie.
- **CRÉDITS** : lien discret en bas à gauche, comme les liens secondaires de la référence.
- **Aides** ENTRÉE / A et ÉCHAP / B en bas à droite.
- **Supprimé** :
  - la mention « PROTOTYPE · UNREAL ENGINE 5.6 » ;
  - toute référence technique interne ;
  - la carte « mode disponible » du Lot 13.
- **Animations** :
  - l'image sort du noir avec un léger dézoom (1,06 → 1,0 en 1,6 s) ;
  - les éléments glissent à l'apparition.
- **QUITTER** : `QuitGame`. En build, il ferme le jeu ; en PIE, il arrête la session [MANUEL].

## 4. Intégration d'ImageDeFondMenuPrincipal

- Importée en `/Game/UI/Menu/ImageDeFondMenuPrincipal` (Texture2D, 1672 × 941) par `Tools/AssetSetup/import_lot14_menu_assets.py` :
  - groupe UI, sans mipmaps, jamais streamée, compression par défaut ;
  - source copiée dans `Tools/AssetSetup/data/menu/`.
- Affichage plein écran par `ScaleBox` « ScaleToFill » : jamais étirée ni déformée, recadrée seulement si le format diffère du 16:9.
- Traitement cinématique léger : dégradé sombre à droite (derrière le menu), bandeaux haut et bas, vignette. Le soldat reste le sujet.
- Aucun mannequin devant l'image.
- Tous les textes et boutons sont de vrais widgets UMG, indépendants de l'image.

## 5. Intégration de MusiqueMenu2

- **Source** : WAV PCM 16 bits, stéréo, 48 kHz, **186,3 s**.
  - Elle commence doucement et se termine par un fondu (−43 dBFS à la fin) : elle boucle sur le morceau entier, sans coupure brutale.
- **Import** : `/Game/Audio/Music/MusiqueMenu2` (SoundWave), en boucle, dans la classe `SC_SF_Music`. Les volumes **Musique** et **Général** s'appliquent donc.
  - Le fichier WAV reste hors du dépôt, comme les autres sources audio. Variable `SF_MENU_MUSIC` ; défaut : `C:/Dev/StrikeForce/Docs/ArtDirection/MusiqueMenu2.wav`.
- **Lecture** : `UStrikeForceAudioSubsystem::PlayMenuMusic` / `StopMenuMusic`.
  - Un **seul** composant audio pour tout le jeu, créé une fois, persistant entre les cartes (`CreateSound2D` avec `bPersistAcrossLevelTransition`).
  - Un nouvel appel pendant la lecture ne relance jamais le morceau : il annule seulement un fondu de sortie.
  - Fondus d'entrée et de sortie.
- **Déclenchement** :

  | Moment | Effet |
  |---|---|
  | Menu principal | fondu d'entrée 2 s |
  | LANCER | fondu de sortie 0,9 s pendant l'écran de chargement |
  | Début de partie | arrêt (fondu 1 s) si elle joue encore |
  | Écran de résultats | reprise (fondu 2,5 s) |
  | REJOUER | fondu de sortie |
  | Retour au menu | elle continue, sans nouvelle instance |

- Paramètres configurables : *Project Settings > Game > Strike Force Audio > Menu Music*.
- [TESTÉ] :
  - un seul composant sur tout le parcours (compteur = 1) ;
  - aucune musique pendant les parties ;
  - reprise sur les résultats ;
  - le volume Musique pilote bien la classe (prévisualisation à 40 %, puis retour à 70 %).

## 6. Configuration de partie

`UShooterMatchSetupUI`, ouvert par JOUER, sur le même fond que le menu :
- **CARTE** :
  - les cartes du catalogue du GameInstance. Seule **Industrial** est jouable ; Quarry n'est pas proposée ;
  - miniature réelle de la carte, sans personnage (`/Game/UI/Menu/T_UI_Map_Industrial`, capturée par `Tools/Tests/lot14_map_preview.py`) ;
  - la carte choisie a un cadre orange ;
  - une ligne indique que d'autres cartes viendront ; aucune fausse carte n'est affichée.
- **MODE DE JEU** : MATCH À MORT PAR ÉQUIPE, MATCH À MORT, avec une description.
- **BOTS** :
  - boutons – / +, curseur et grande valeur ;
  - répartition affichée (« 3 ALLIÉ(S) · 4 ENNEMI(S) — 4 CONTRE 4 » ou « 5 ADVERSAIRE(S) — CHACUN POUR SOI »).
- **DIFFICULTÉ DES BOTS** : FACILE, NORMAL, DIFFICILE, avec une description.
- **FIN DE PARTIE** : limite de score et limite de temps, chacune activable avec – / +.
- **Barre du bas** : RETOUR, ÉCHAP / B, résumé des choix, **LANCER**.
- Chaque changement est écrit tout de suite dans le GameInstance : RETOUR conserve les choix, et ils sont retrouvés en revenant.
- **Double clic sur LANCER** : un seul chargement [TESTÉ].
- **Chargement** : écran opaque sur la miniature de la carte (nom, mode, bots, difficulté, barre animée). Le niveau s'ouvre 0,95 s plus tard, une fois l'écran affiché et la musique éteinte.

**Bornes choisies** :

| Réglage | Plage | Défaut |
|---|---|---|
| Bots | 1 à 11 (8 points d'apparition par équipe ; 6 contre 6 au plus pour garder la fluidité) | 9, soit 5 contre 5 en équipe |
| Score | 5 à 100, par pas de 5 | 15 |
| Temps | 1 à 30 min | 5 min |

## 7. Deathmatch

- Chacun pour soi : tous les bots sont des adversaires du joueur **et entre eux**. [TESTÉ] : des bots s'éliminent entre eux, en 16 s sur le dernier passage.
- Classement individuel aux éliminations. La partie s'arrête quand un participant atteint la limite de score ou à la fin du temps.
- Vainqueur : le seul participant en tête. S'il y a égalité en tête, c'est une **ÉGALITÉ** si le joueur en fait partie, une **DÉFAITE** sinon.
- Points d'apparition : tous, les plus éloignés des ennemis en premier.
- Aucun score d'équipe n'est affiché en Deathmatch.

## 8. Team Deathmatch

- Comportement actuel conservé : un point d'équipe par ennemi éliminé, et l'équipe qui atteint la limite gagne.
- **Nouveau : des bots alliés.** Le joueur compte dans son équipe, et l'ennemi reçoit le bot en trop d'un nombre impair. 9 bots donnent 4 alliés et 5 ennemis (5 contre 5) ; 7 bots, 3 alliés et 4 ennemis.
- Les bots ne ciblent que l'autre équipe. [TESTÉ] : 18 cibles relevées en 12 s, aucune dans la même équipe ; un allié ne vise jamais le joueur.
- **Pas de tir allié** : les dégâts entre coéquipiers sont ignorés, pour le joueur comme pour les bots. Sans cela, des alliés bots auraient pu s'entretuer. [TESTÉ] : 50 PV avant et après un tir du joueur sur un allié.
- **HUD** : un marqueur bleu (nom et chevron) au-dessus de chaque allié vivant, atténué avec la distance.

## 9. Bots et difficultés

- Les bots sont créés par le GameMode au début de la partie, au nombre choisi.
  - Les 3 bots placés dans Industrial servent seulement à connaître leur classe : ils sont retirés **à l'exécution**, au lancement du niveau. La carte n'est pas modifiée.
  - Équipe et difficulté sont fixées avant le `BeginPlay` du bot.
- **Réapparition** : le bot garde son équipe. Les statistiques sont rattachées à une entrée par position, comme au Lot 13.
- **Hostilité** :
  - `ShooterTeams::AreEnemies` (équipe et mode) remplace le tag `Player` dans `ShooterAIController` et la perception du StateTree ;
  - les acteurs hors partie gardent l'ancienne règle par tag ;
  - un mort est oublié par les bots qui le visaient, qui ne tirent donc plus sur les corps.
- **Difficultés** (`FShooterBotDifficultyParams`, modifiables dans `BP_ShooterGameMode`, catégorie *Bots*). Seules la visée et les réactions changent : ni les points de vie, ni les dégâts.

  | | Facile | Normal | Difficile |
  |---|---|---|---|
  | Cône de visée | × 1,7 | × 1 (comportement actuel) | × 0,55 |
  | Temps de réaction (nouvelle cible) | 0,7 s | 0 | 0 |
  | Pénalité contre une cible mobile | + 6° à 6 m/s | 0 | 0 |
  | Pause entre deux tirs semi-auto | + 0,3 s | 0 | 0 |
  | Hauteur de visée | −10 cm | 0 | +25 cm (buste) |

  **Normal reproduit exactement le comportement actuel** (multiplicateur 1, délais nuls). [TESTÉ] : multiplicateurs relus sur chaque bot (1,7 en Facile, 0,55 en Difficile). La différence de ressenti en partie reste à juger [MANUEL].

## 10. Limites de score et de temps

- Deux réglages indépendants : la première limite atteinte termine la partie. [TESTÉ] : limite de score en DM et en TDM.
- Sans limite de temps :
  - le chrono compte le **temps de jeu** ;
  - pas d'alertes « dernière minute ».
- Sans limite de score :
  - « SANS LIMITE DE SCORE » ;
  - les barres comparent les deux camps.
- Sans aucune limite, la partie continue jusqu'à ce que le joueur la quitte par la pause. [THÉORIQUE]
- Valeurs [TESTÉ] : DM 5 éliminations et 3 min (temps restant lu : 176,6 s) ; TDM 5 éliminations et 3 min.

## 11. HUD

Harmonisé avec la référence du HUD :
- **En haut au centre** :
  - à gauche, le score allié dans une case encadrée de bleu, avec une fine barre de progression vers la limite ;
  - au centre, le chrono et l'objectif ;
  - à droite, la même chose pour les ennemis, en rouge.
  - En Deathmatch : **VOUS** contre **MEILLEUR ADVERSAIRE**, sans score d'équipe.
- **Fil des éliminations** en haut à droite. En Deathmatch, le joueur est en bleu et les autres en rouge.
- **Notifications** adaptées au mode et aux limites.
- **Marqueurs des alliés** (TDM).
- Santé, munitions, arme, rechargement, zoom du SR96 : panneaux du Lot 13, inchangés.
  - [TESTÉ] : HUD capturé avec les quatre armes et au zoom ×4 du SR96 (« LUNETTE x4 · NIVEAU 1/3 »).
- Le centre de l'écran reste libre.

## 12. Tableau des scores

D'après la référence, maintenu sur Tab ou View :
- **TDM** : trois panneaux.
  - À gauche, **ALLIÉS** (teinte bleue) : nom, très grand score, total des éliminations, objectif.
  - Au centre, la **miniature de la carte** avec la carte, le mode, le temps restant (ou joué), la limite, les bots et la difficulté.
  - À droite, **ENNEMIS** (teinte rouge), même contenu.
- **DM** : panneau d'informations et **CLASSEMENT** individuel (rang, trophée au meneur).
- **Colonnes** : JOUEUR (étiquette BOT pour les bots), ÉLIM., MORTS, K/D, SCORE.
  - **Score** = 100 points par élimination, la seule action qui rapporte des points dans ces modes. La règle est écrite sous le tableau.
  - **K/D** = éliminations / morts. Sans aucune mort, il vaut le nombre d'éliminations ; sans élimination ni mort, « — ». Pas de division par zéro.
  - **Ping et assistances** : non affichés. Le ping n'existe pas en partie locale, et les assistances ne sont pas suivies. C'est indiqué sous le tableau ; rien n'est inventé.
- Joueur local : ligne orange et nom « VOUS ».
- [TESTÉ] : ouverture et fermeture, valeurs réelles, captures des deux modes.

## 13. Écran de fin

- Bannière **VICTOIRE / DÉFAITE / ÉGALITÉ** aux couleurs du résultat, score final et temps de jeu.
  - Selon le mode, la légende indique « ALLIÉS – ENNEMIS » ou « VOS ÉLIMINATIONS – MEILLEUR ADVERSAIRE ».
- Tableau des performances : **le même composant** que le tableau en partie (élim., morts, K/D, score pour le joueur et chaque bot).
- Deux actions : **REJOUER** et **RETOUR AU MENU**.
- Jeu en pause et contrôles du personnage désactivés ; la musique de menu revient.
- [TESTÉ] :
  - VICTOIRE en DM, quand le joueur atteint la limite ;
  - DÉFAITE en DM, quand un bot l'atteint (ses éliminations sont créditées par de vrais événements de dégâts) ;
  - VICTOIRE en TDM.

## 14. Système REJOUER

- `RestartGame` recharge le niveau. Les réglages restent dans le GameInstance et sont réappliqués par le GameMode.
- Scores, statistiques, bots, équipes et widgets sont recréés avec le niveau : aucune référence aux anciens acteurs n'est gardée.
- Double clic : les boutons sont désactivés dès le premier clic.
- [TESTÉ], après REJOUER :
  - mêmes règles ;
  - 5 bots, 6 participants à 0 élimination et 0 mort ;
  - pas de résultat ;
  - un seul HUD de match, aucun écran de fin ;
  - pas de musique.

## 15. Retour au menu

- `UStrikeForceGameInstance::ReturnToMainMenu` oublie la partie demandée et ouvre MainMenu.
  - Une carte de match rouverte sans passer par le menu renvoie donc au menu.
- Utilisé par l'écran de fin et par la pause (MENU PRINCIPAL).
- [TESTÉ] depuis l'écran de fin :
  - le menu s'affiche, sans bot ni HUD de match ;
  - la musique joue toujours avec un seul composant.
- Depuis la pause : même fonction [THÉORIQUE pour ce chemin].

## 16. Crédits corrigés

- L'ancienne phrase de crédit, qui citait un outil de développement, est remplacée par **« Strike Force — FPS militaire indépendant. »**
- Attributions **conservées et précisées** :
  - Unreal Engine 5.6, Epic Games (marque Unreal®) ;
  - template First Person d'Epic Games ;
  - Quixel Megascans, collection « Warehouse » (Fab), Epic Games ;
  - **German SMG, Ironbelly Studios** ;
  - **SR-S96, StormBringer** ;
  - Lyra Starter Game, Epic Games ;
  - Sonniss, GDC 2026 Game Audio Bundle ;
  - Roboto, Christian Robertson / Google, licence Apache 2.0.
- Autres textes nettoyés :
  - « PROTOTYPE · UNREAL ENGINE 5.6 » retiré du menu ;
  - note des commandes : « P ouvre la pause dans l'éditeur, où Échap arrête la partie » devient « P ouvre aussi le menu pause » ;
  - note audio : « Le jeu n'a pas encore de musique » est remplacé par la description de la musique des menus.
- [TESTÉ] : aucun texte affiché du menu ni des crédits ne cite d'outil de développement.
- **L'auteur de MusiqueMenu2 n'est pas connu** : aucune attribution n'a été inventée. À ajouter si nécessaire (section 20).

## 17. Paramètres préservés

Refonte visuelle d'après la référence :
- **Écran plein**, sans fenêtre encadrée.
- **En haut** : « PARAMÈTRES » en petit, le nom de la catégorie en très grand.
- **À gauche** : catégories en rectangles (la sélection a un fond clair et une barre orange).
- **Au centre** : la page.
- **À droite** : panneau d'information sur la catégorie, avec ÉCHAP / B RETOUR.

Fonctionnement inchangé :
- APPLIQUER, ANNULER, RÉINITIALISER ;
- confirmation en quittant ;
- persistance dans `GameUserSettings.ini` ;
- réassignation avec protection des conflits ;
- graphismes et audio.

Correction : dans COMMANDES, les libellés de la section MANETTE ne débordent plus sur leurs touches (champs de touches réduits).

[TESTÉ] :
- quatre onglets capturés ;
- prévisualisation puis annulation d'un volume ;
- refus des réassignations sur 3 et ' (non-régression) ;
- ta touche de rechargement **R** relue et conservée.

Tes réglages (`GameUserSettings.ini`, sauvegardé au début du lot) ont été restaurés après chaque test ; le fichier final est identique à la sauvegarde.

## 18. Démarrage en menu

- `Config/DefaultEngine.ini` :
  - `EditorStartupMap = /Game/Maps/MainMenu` : l'éditeur s'ouvre sur le menu ;
  - `GameInstanceClass = /Script/StrikeForce.StrikeForceGameInstance`.
  - `GameDefaultMap` (MainMenu, jeu packagé et standalone) était déjà correct.
- **Industrial ouvert sans partie demandée** (Play dans l'éditeur sur Industrial, ou carte ouverte à la main) :
  - écran noir dès la connexion du joueur ;
  - aucun match, aucun personnage, aucun bot, aucun HUD ;
  - envoi au menu à l'image suivante.
- Pour les tests automatiques seulement : l'option d'URL `?QuickMatch` (ou `-SFQuickMatch`) lance une partie directe. Options possibles : `Mode=DM|TDM`, `Bots`, `Difficulty`, `Score`, `Time`, `NoAllies`.
- [TESTÉ] en `-game` :
  - arrivée sur MainMenu, menu affiché, curseur visible ;
  - aucun personnage, aucun bot, musique lancée.
- La redirection depuis Industrial en PIE est [THÉORIQUE] : elle n'a été testée qu'à travers le code (section 21).

## 19. Résultats des tests

**Compilation** : `StrikeForceEditor Win64 Development` réussie, 0 erreur, 0 avertissement du code. Seul message : la version de Visual Studio, un message préexistant.

**Sonde du parcours** `Tools/Tests/lot14_flow_probe.py`, dernier passage complet en 1920 × 1080 : **38 / 38 PASS**.

| Test | Contenu vérifié |
|---|---|
| A — Démarrage | menu d'abord, pas de partie, musique, curseur, 3 entrées, crédits corrigés avec les attributions, paramètres, volume Musique |
| B — Configuration DM | par les boutons : DM, 5 bots, Facile, 5 éliminations, 3 min ; RETOUR conserve ; LANCER (double clic) ; règles réellement appliquées en partie ; pas de musique ; un seul HUD ; bots qui se battent entre eux |
| D — Fin de partie | victoire, écran VICTOIRE, pause, musique ; REJOUER : tout est remis à zéro ; défaite, écran DÉFAITE ; RETOUR AU MENU, musique sans doublon |
| C — Team Deathmatch | 3 alliés et 4 ennemis, Difficile appliqué, cibles uniquement adverses, pas de tir allié, HUD avec les 4 armes et le zoom, tableau des scores, VICTOIRE |
| E — Armes (contrôle déterministe) | vrais tirs du joueur sur un ennemi immobile : SR96 100 → mort ; SMG 100 → 81 PV |

**Résolution inférieure** : passage A + B en **1280 × 720**, **22 / 22 PASS**. L'interface suit la mise à l'échelle DPI d'Unreal, sans débordement après correction de la page COMMANDES.

**Performance** : environ **108 images/s**, en TDM avec 7 bots, fenêtre 1080p sur ta machine. C'est un comptage d'images par la sonde, indicatif.

**Non-régression du Lot 11** (`lot11_weapons_probe.py`, lancée par `?QuickMatch?Mode=TDM?Bots=3?NoAllies`) : **38 PASS, 2 FAIL**.
- Passent : fusil, pistolet, SMG, SR96 (cadence, rechargement, interruption par le sprint, zoom ×4 / ×7 / ×10, cycle du verrou), saut, glissade, ADS, sons, bras, remappage.
- Les 2 échecs sont les deux tests de tir sur un **bot IA en mouvement** :
  - « sr96 : un tir met un bot à 0 » : le projectile part bien vers un bot à environ 38 m, qui bouge ;
  - « smg : bot en vue » : non vérifié.
- Les bots apparaissent désormais aux points d'apparition de l'équipe adverse au lieu des 3 positions fixes de la carte, et ils tuent le joueur de test pendant ces essais. Le test SMG échouait déjà aux Lots 12 et 13.
- Les dégâts réels du SR96 et de la SMG sont confirmés par le test E (cible immobile, résultat déterministe).
- Correction du harnais seulement : la sonde du Lot 11 suit désormais un joueur réapparu.

## 20. Problèmes restants

1. **Texte de débogage « Searching »** au-dessus des bots : il vient de l'asset StateTree `ST_Shooter`. Il n'a pas été modifié, faute d'outil sûr pour éditer cet asset par script. On peut le retirer dans l'éditeur (tâche de texte de débogage).
2. **Auteur de MusiqueMenu2 inconnu** : à ajouter aux crédits si la licence l'exige.
3. **Tests de tir sur bot mobile du Lot 11** : à réécrire avec une cible immobile, comme le test E.
4. **Alliés et ennemis ont les mêmes tenues** (variantes du Lot 12) : seuls les marqueurs du HUD les distinguent. Une tenue par équipe serait plus lisible ; les personnages étaient hors périmètre.
5. **Égalité de score en tête de DM** : traitée comme ÉGALITÉ (joueur dans le peloton de tête) ou DÉFAITE. C'est un choix de règle, à confirmer.
6. **Statistiques d'un bot qui réapparaît** : elles sont rattachées à une entrée par position, et non à un bot persistant.
7. La **manette** n'a pas été testée (aucune manette pilotable par les sondes).
8. Un fichier `HUD.png` non suivi se trouve à la racine du projet. C'est une copie identique de ta référence, créée à 17 h 32, avant ce lot ; il n'a pas été touché.

## 21. Vérifications manuelles nécessaires

1. **Play dans l'éditeur** (Selected Viewport) :
   - Si l'éditeur s'ouvre encore sur Industrial (préférence « Load Level at Startup » sur « Last Opened »), ouvre `Content/Maps/MainMenu` une fois.
   - Lance Play : tu dois arriver sur le menu.
   - Ouvre ensuite Industrial et lance Play : tu dois être renvoyé au menu sans voir la partie (écran noir bref).
2. **QUITTER** en PIE : la session s'arrête. Dans un jeu packagé, l'application se ferme.
3. **Musique** :
   - écoute le fondu d'entrée au menu et l'arrêt progressif sur LANCER ;
   - vérifie qu'elle ne joue pas en partie, qu'elle revient sur l'écran de résultats et qu'il n'y a jamais de doublon ;
   - vérifie la boucle à 3 min 06 et l'effet des volumes Musique et Général.
4. **Difficultés** : joue une partie en FACILE puis en DIFFICILE pour juger l'écart. Les réglages se trouvent dans `BP_ShooterGameMode` > Class Defaults > Bots.
5. **Manette** : navigation dans le menu, la configuration (cartes, – / +, curseur) et les paramètres ; A / B ; Start ; View pour le tableau des scores.
6. **Pause > MENU PRINCIPAL** pendant une partie : retour au menu, musique, nouvelle partie possible.
7. **Partie sans limite** : désactive les deux limites, joue, puis quitte par la pause.
8. **Persistance des paramètres** après un redémarrage de l'éditeur.
9. **Content Browser** : vérifie que `/Game/UI/Menu` (image de fond et miniature) et `/Game/Audio/Music/MusiqueMenu2` s'ouvrent normalement.

---

## Captures

`Docs/LOT14_captures/`, 35 images, toutes issues du jeu réel :

| N° | Contenu |
|---|---|
| 01 – 02 | menu principal, crédits |
| 03 – 05 | configuration par défaut, DM, TDM |
| 06 | chargement |
| 07 – 11 | HUD fusil, pistolet, SMG, SR96, SR96 en visée (TDM, avec un marqueur d'allié) |
| 12 | HUD Deathmatch |
| 13 – 14 | tableaux des scores TDM et DM |
| 15 – 18 | paramètres graphismes, audio, commandes, gameplay |
| 19 – 21 | victoire TDM, victoire DM, défaite DM |
| 22 | navigation après la défaite (retour au menu) |
| 23 | menu avec la prochaine partie mémorisée |
| 24 – 26 | 1280 × 720 (menu, configuration, commandes) |
| 27 – 31 | avant / après par rapport au Lot 13 (menu, paramètres, HUD, tableau, fin de partie) |
| 32 – 35 | comparaison avec les quatre références |

## Fichiers du lot

**Nouveaux** :
- `Source/StrikeForce/Variant_Shooter/ShooterMatchTypes.h`
- `Source/StrikeForce/Variant_Shooter/StrikeForceGameInstance.h/.cpp`
- `Source/StrikeForce/Variant_Shooter/UI/ShooterMatchSetupUI.h/.cpp`
- `Content/UI/Menu/ImageDeFondMenuPrincipal`, `Content/UI/Menu/T_UI_Map_Industrial`
- `Content/Audio/Music/MusiqueMenu2`
- `Tools/AssetSetup/import_lot14_menu_assets.py`, `Tools/AssetSetup/data/menu/*`
- `Tools/Tests/lot14_flow_probe.py`, `Tools/Tests/lot14_map_preview.py`
- `Docs/LOT14_captures/*`
- ce rapport

**Modifiés** :
- `Config/DefaultEngine.ini` : 2 lignes ;
- l'audio : `StrikeForceAudioSettings.h`, `StrikeForceAudioSubsystem.*` ;
- le gameplay : `ShooterGameMode.*`, `ShooterGameState.*`, `ShooterPlayerController.*`, `ShooterMenuGameMode.cpp`, `ShooterCharacter.cpp` (tir allié, oubli des cibles) ;
- l'IA : `AI/ShooterNPC.*`, `AI/ShooterAIController.*`, `AI/ShooterStateTreeUtility.cpp` ;
- l'interface : `UI/ShooterMainMenuUI.*`, `UI/ShooterScoreboardUI.*`, `UI/ShooterMatchHUD.*`, `UI/ShooterMatchEndUI.*`, `UI/ShooterSettingsUI.*`, `UI/ShooterUIButton.*` ;
- les tests : `Tools/Tests/lot11_weapons_probe.py` (suit un joueur réapparu).

**Non modifiés** :
- la carte Industrial (les bots placés sont retirés seulement à l'exécution) ;
- le level design ;
- les armes, dégâts d'armes, animations FPS, recul, sprint, saut, glissade ;
- `Config/DefaultEditor.ini`.

Aucun asset n'a été supprimé.
