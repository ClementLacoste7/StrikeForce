# Lot 13 — Refonte complète de l'interface (UI / UX)

Date : 5 novembre 2026. Moteur : Unreal Engine 5.6.1. Aucun commit n'a été créé : tout le lot est dans l'arbre de travail.

Référence visuelle : `C:\Dev\StrikeForce\Docs\ArtDirection\StrikeForce_UI_ArtDirection.png` (planche de direction artistique).

Légende utilisée dans ce rapport :
- **[TESTÉ]** : vérifié en jeu, par une sonde automatique (`-game`, capture d'écran ou contrôle lu dans le jeu).
- **[THÉORIQUE]** : vérifié par lecture du code ou par compilation, mais pas exécuté en jeu.
- **[MANUEL]** : reste à vérifier par toi dans Unreal Editor ou en jeu (voir section 14).

---

## 1. Architecture UI existante

Avant le lot, toute l'interface était déjà construite en **C++ / UMG**. Chaque `UUserWidget` construit son arbre de widgets dans `NativeOnInitialized`, sans Blueprint de widget. Cette approche a été **conservée** :
- elle est lisible ;
- elle se teste avec les sondes Python ;
- elle ne dépend d'aucun `.uasset` de widget fragile.

| Classe | Rôle | Avant | Lot 13 |
|---|---|---|---|
| `ShooterUIStyle` (namespace) | couleurs, polices, fabriques de widgets | constantes de couleurs et `MakeText` / `MakeButton` simples | réécrit, avec un nouveau `.cpp` : palette, polices Roboto, icônes, panneaux, barres, en-têtes, keycaps, badges, boutons, animations d'entrée, surbrillance du focus |
| `UShooterUIButton` | bouton de menu réutilisable | — | **nouveau** : 4 styles (MenuItem, Tab, Primary, Secondary), légende, icône, état sélectionné, survol et focus animés |
| `UShooterMenuUI` | base des menus | panneau centré simple | panneau latéral, flou d'arrière-plan, emblème, entrées animées |
| `UShooterMainMenuUI` | menu principal | titre et boutons | réécrit (section 3) |
| `UShooterPauseMenuUI` | pause | 3 boutons | réécrit (section 7) |
| `UShooterSettingsUI` | paramètres | onglets en haut, 4 pages | refonte visuelle, onglet GRAPHISMES complet, pages défilantes (section 8) |
| `UShooterWeaponHUD` | arme, munitions, réticule | texte simple et compteur du template | refonte (section 5) |
| `UShooterMatchHUD` | score, chrono | barre de score simple | réécrit : score, objectif, fil des éliminations, notifications |
| `UShooterScoreboardUI` | tableau des scores | — | **nouveau** (section 6) |
| `UShooterMatchEndUI` | fin de match | texte du résultat et boutons | bannière du résultat et tableau final |

Données ajoutées côté gameplay (C++, uniquement pour alimenter l'UI avec des **données réelles**) :
- `AShooterGameState` :
  - `FShooterParticipant` : nom, équipe, éliminations, morts, joueur local, vivant ;
  - `FShooterElimination` ;
  - délégué `OnElimination` ;
  - `RegisterParticipant`, `RecordElimination`, `GetParticipants`, `GetTeamName` (ALPHA / BRAVO).
- `AShooterGameMode` :
  - `NotifyElimination` (uniquement pendant le match) ;
  - `GetTargetScore` et `GetMatchDuration`, lus par le menu principal et le HUD.
- `AShooterNPC` et `AShooterCharacter` :
  - le dégât mortel appelle `NotifyElimination` avant la mort ;
  - les bots s'enregistrent au `BeginPlay` ;
  - nouveaux accesseurs `GetCurrentHP` / `GetMaxHP` et `GetWeapon`.
- `AShooterPlayerController` :
  - widget du tableau des scores ;
  - action Tab / bouton View, créée à l'exécution (`IA_Scoreboard_Default`), sans asset ;
  - le joueur est enregistré comme participant ;
  - le compteur de balles Blueprint du template est désactivé (`bShowTemplateBulletCounter = false`), remplacé par le nouveau HUD.
- `UStrikeForceUserSettings` : réglages graphiques (section 8).

Mises à jour **événementielles** : aucune liaison de propriété (« binding ») UMG n'est évaluée à chaque image.
- Les valeurs changent sur des événements : munitions, santé, arme, éliminations, score, réglages.
- Le tableau des scores se rafraîchit toutes les 0,5 s, et seulement quand il est affiché.
- Le `NativeTick` des widgets ne sert qu'aux animations courtes (tweens, fondus du fil d'éliminations, pulsation du score). Les listes concernées sont vides la plupart du temps.

Hors périmètre, non modifiés : carte, géométrie, NavMesh, spawns, décors, matériaux d'environnement, personnages et modèles, IA des bots.

## 2. Identité graphique

- **Palette** (`ShooterUIStyle.h`), reprise de la planche :

  | Rôle | Valeur |
  |---|---|
  | Fond | `#141719` |
  | Surface | `#202529` |
  | Surface claire | `#30383E` |
  | Acier | `#8C969E` |
  | Texte | `#E9EDF0` |
  | Texte atténué | `#9AA4AC` |
  | Accent orange | `#F28C18` |
  | Allié bleu | `#55B8F0` |
  | Ennemi rouge | `#EB654D` |

  Les anciens noms (`AllyColor`, `AccentColor`, `PanelColor`…) restent des alias : le code existant compile sans changement.
- **Typographie** :
  - Roboto (Black, Bold, Bold Condensed, Medium, Regular, Light), importée du dossier de polices du moteur (`Engine/Content/Slate/Fonts`) vers `/Game/UI/Fonts/FF_Roboto_*` ;
  - licence Apache 2.0, fournie avec Unreal ;
  - six rôles : Display, Heading, Bold, Medium, Regular, Light ;
  - Montserrat et Orbitron ne sont pas installées, et aucun achat ni téléchargement de police n'a été fait.
- **Iconographie** (31 textures dans `/Game/UI/Textures`) :
  - 19 icônes dessinées par script (`Tools/AssetSetup/ui_art/make_ui_art.py`) : santé, soldat, munitions, crâne, alerte, info, validation, cible, réticule, engrenage, casque audio, écran, manette, clavier, curseurs, chevron, horloge, trophée, bouclier ;
  - l'emblème Strike Force ;
  - des dégradés, une vignette et des biseaux.
- **Silhouettes d'armes** : générées à partir des **vrais maillages** des armes (Rifle, Pistol, SMG, SR-S96, lance-grenades), avec `weapon_silhouettes.py`.
- **Fond du menu principal** : une capture réelle de la carte Industrial (`T_UI_MainMenu_Background`).
- **Langage visuel** :
  - panneaux sombres semi-opaques, liseré orange en haut des écrans, en-têtes de section avec une barre orange ;
  - « keycaps » pour les touches ;
  - boutons arrondis avec contour orange au survol et au focus ;
  - animations d'entrée de 0,2 à 0,3 s (glissement et fondu).
- **Textures UI** :
  - groupe « UI », sans mipmaps, compression `TC_EDITOR_ICON` (net, sans artefacts) ;
  - fond du menu en `TC_DEFAULT`, pour rester léger.

## 3. Nouveau menu principal

`UShooterMainMenuUI`, carte `MainMenu` :
- Fond : capture de la carte, mise à l'échelle par `ScaleBox`, avec dégradés et vignette.
- Panneau gauche :
  - emblème, titre STRIKE / FORCE, sous-titre « FPS TACTIQUE » ;
  - entrées JOUER (légende « INDUSTRIAL · MATCH À MORT PAR ÉQUIPE CONTRE DES BOTS »), PARAMÈTRES, CRÉDITS, QUITTER.
- **Carte du mode** en bas à droite, avec des **données réelles** lues dans le CDO de `BP_ShooterGameMode` : carte, objectif (15 éliminations), durée (5 min), adversaires (bots).
- **Page CRÉDITS** :
  - sources réelles : moteur, template, pack Warehouse, armes Ironbelly et SR-S96, sons Lyra et Sonniss, police Roboto ;
  - bouton RETOUR ; Échap ou B revient au menu.
- **Écran de chargement** : un voile « CHARGEMENT » s'affiche avant `OpenLevel`, après un délai de 0,2 s pour que le voile ait le temps d'être dessiné.
- Barre du bas : PROTOTYPE · UNREAL ENGINE 5.6, aides ENTRÉE / A et ÉCHAP / B.
- Volontairement absents, parce qu'ils seraient factices : pas de bouton multijoueur, pas de profil, pas de statistiques inventées.

## 4. HUD

- **Barre de score en haut au centre** :
  - bloc ALPHA bleu et bloc BRAVO rouge, avec biseaux ;
  - chrono et ligne « OBJECTIF 15 ÉLIMINATIONS » ;
  - le bloc concerné pulse quand le score change.
- **Fil des éliminations** en haut à droite :
  - tueur, silhouette de l'arme réellement utilisée, victime ;
  - 5 lignes maximum, visibles 6 s, puis fondu ;
  - les lignes qui concernent le joueur ont un accent.
- **Notifications** sous la barre de score (2 maximum, 3,2 s chacune) :
  - match lancé, dernière minute, 30 secondes ;
  - balles de match des deux côtés ;
  - ennemi éliminé par le joueur, joueur éliminé.
- Réticule, marqueur d'impact et lunette : **inchangés**, par choix, pour ne pas toucher au ressenti du tir.
- Bandeau dégradé en bas de l'écran : il améliore la lisibilité des chiffres sur les décors clairs.

## 5. Munitions et santé

**Panneau d'arme**, en bas à droite :
- silhouette, nom, type et mode de tir (« FUSIL D'ASSAUT · AUTO », « FUSIL DE PRÉCISION · À VERROU ») ;
- chargeur en grand (Display 60) et réserve ;
- ligne de lunette « LUNETTE ×4 · NIVEAU 1/3 » ;
- chargeur vide : rappel de la touche de rechargement (la touche réellement configurée) ;
- barre de progression du **rechargement** ;
- animation de glissement au changement d'arme.

**Panneau de santé**, en bas à gauche :
- icône, valeur en PV, barre avec une « traînée » de dégâts ;
- à 25 % ou moins : mention « ÉTAT CRITIQUE » et passage au rouge.

**Vignette de dégâts** rouge :
- pulsation douce quand l'état est critique (0,15 + 0,06 × sin) ;
- adoucie après les premiers essais, qu'elle gênait.

## 6. Scoreboard

`UShooterScoreboardUI`, affiché **tant que Tab, ou View à la manette, est maintenu** :
- Titre, puis deux panneaux d'équipe avec en-tête coloré et score, et au centre le chrono et l'objectif.
- Colonnes : # / JOUEUR / ÉLIM. / MORTS / RATIO, triées par éliminations puis par morts.
- La ligne du joueur local est mise en évidence.
- **Données réelles** issues de `AShooterGameState`. Un bot qui réapparaît reprend la ligne d'un bot mort : les lignes restent stables.
- Une note indique ce qui **n'est pas suivi** : les assistances, le score individuel et le ping. Rien n'est inventé.
- Mode « intégré » réutilisé dans l'écran de fin de match, sans fond et sans rafraîchissement périodique.
- Il est masqué à l'ouverture de la pause et en fin de match.
- **Tab devient une touche fixe** (« TABLEAU DES SCORES ») : il est protégé contre les réassignations, ce qui a été testé.

## 7. Pause

`UShooterPauseMenuUI` :
- Panneau latéral sur le match figé, flouté et assombri.
- Ligne d'état avec les valeurs réelles : « ALPHA 1 – 0 BRAVO · 04:27 RESTANTES · OBJECTIF 15 ».
- Entrées :
  - REPRENDRE ;
  - PARAMÈTRES (légende « GRAPHISMES · AUDIO · GAMEPLAY · COMMANDES ») ;
  - MENU PRINCIPAL (légende « QUITTE LE MATCH EN COURS »), qui devient QUITTER LE JEU s'il n'y a pas de menu principal.
- Aide clavier et manette : ÉCHAP / START = REPRENDRE. P, Échap, Start et B reprennent le match, et la répétition de touche est ignorée.
- Le comportement de pause existant (jeu, chrono et bots figés) est inchangé.

## 8. Paramètres

`UShooterSettingsUI`, panneau de 1440 × 880, avec 4 onglets à icônes sur la gauche :
- **COMMANDES** :
  - disposition AZERTY / QWERTY, touches modifiables, touches fixes en keycaps ;
  - section MANETTE avec les boutons fixes ;
  - la réassignation et la protection contre les conflits sont conservées.
- **GAMEPLAY** : sensibilités, visée, inversion (inchangés sur le fond).
- **GRAPHISMES** (nouveau, branché sur les réglages vidéo natifs d'Unreal `UGameUserSettings`) :
  - champ de vision ;
  - AFFICHAGE : résolution (résolutions de l'écran, à partir de 1280 × 720), mode d'affichage, synchronisation verticale, limite d'images par seconde (illimitée, 30, 60, 120, 144, 165, 240), anticrénelage (réglage du projet, aucun, FXAA, TAA, TSR) ;
  - QUALITÉ : qualité globale, textures, ombres, effets, post-traitement, distance d'affichage ;
  - chaque réglage a des boutons < valeur >.
- **AUDIO** : volumes (inchangés sur le fond).
- **Fonctions conservées** : APPLIQUER, ANNULER LES MODIFICATIONS, RÉINITIALISER (par onglet), confirmation en quittant avec des modifications non appliquées, persistance dans `GameUserSettings.ini`.
- Les réglages graphiques ne sont appliqués (`ApplySettings`) **que s'ils ont changé**. Sinon seul l'enregistrement a lieu, ce qui évite un changement de mode d'écran inutile.
- La **qualité globale** est calculée sur les 11 groupes de scalabilité. Elle affiche PERSONNALISÉE seulement s'ils diffèrent vraiment ; auparavant, elle tenait compte à tort de la qualité de résolution.
- **Correction trouvée par les tests** :
  - Problème : lancé avec `-ResX/-ResY`, le moteur modifie la résolution enregistrée après le chargement des réglages, et l'écran affichait « MODIFICATIONS NON APPLIQUÉES » sans action du joueur.
  - Correctif : `SyncGraphicsFromEngine()` reprend les valeurs du moteur à l'ouverture de l'écran.
  - Retesté en 1280 × 720 : le message n'apparaît plus.
- **Pages défilantes** (`UScrollBox`) :
  - Problème : en 1080p, la colonne de droite de COMMANDES (touches fixes et manette) débordait sur le pied de page.
  - Correctif : chaque page défile, avec une barre discrète. Le focus clavier ou manette fait défiler jusqu'à la ligne focalisée.
- Fond assombri à 84 % : le menu principal ne transparaît presque plus derrière.

## 9. Profil et écrans annexes

- **Profil : non réalisé, volontairement.** Le jeu n'a aucune donnée de joueur persistante (pas de compte, pas de progression, pas de statistiques cumulées). Un écran de profil serait factice, ce que le brief interdit.
- **Crédits** : réalisé (section 3).
- **Fin de match** :
  - bannière « FIN DE MATCH » avec VICTOIRE, DÉFAITE ou ÉGALITÉ, aux couleurs de l'équipe ;
  - score final et temps de jeu ;
  - tableau des scores final intégré ;
  - boutons REJOUER (principal) et RETOUR AU MENU ;
  - le focus est mis sur REJOUER.
- **Chargement** : voile de chargement depuis le menu principal (section 3). Le chargement de la carte est court et synchrone ; il n'y a pas d'écran de chargement en streaming (ce serait un système à part, non nécessaire aujourd'hui).

## 10. Améliorations clavier / manette

- `UShooterUIButton` et `FFocusHighlighter` : le bouton qui a le focus a **le même rendu qu'au survol**. La navigation au clavier, avec les flèches ou Tab, et à la manette, avec la croix directionnelle ou le stick, est donc visible.
- Dans les paramètres, tous les `UButton` de l'écran sont enregistrés dans la surbrillance du focus.
- Le premier bouton de chaque menu reçoit le focus à l'ouverture.
- Échap / B : retour (crédits, paramètres, pause). Start / Échap / P : pause.
- Le tableau des scores est sur Tab et sur le bouton View de la manette.
- Les pages des paramètres défilent pour suivre le focus.
- Aides affichées : keycaps « ENTRÉE / A SÉLECTIONNER », « ÉCHAP / B RETOUR ».
- Sons d'interface (survol, clic, confirmation, annulation) sur tous les nouveaux boutons, avec les sons UI existants du projet.

## 11. Tests réalisés

**Sonde UI** `Tools/Tests/lot13_ui_probe.py`, lancée en `-game` avec captures (lanceur dans le scratchpad) :

| Exécution | Carte | Résolution | Résultat |
|---|---|---|---|
| a3_menu | MainMenu | 1920 × 1080 | 5/5 PASS |
| a4_menu720 | MainMenu | 1280 × 720 | 5/5 PASS |
| a4_game | Industrial | 1920 × 1080 | 3/3 PASS, plus 20 captures |
| a4_game720 | Industrial | 1280 × 720 | 3/3 PASS, plus 20 captures |

Contrôles **[TESTÉ]** :
- le menu principal s'affiche ; les paramètres s'ouvrent depuis le menu et se ferment avec retour au menu ;
- graphismes : un changement (textures ÉPIQUE → HAUTE) est bien « en attente », puis ANNULER restaure ÉPIQUE ;
- commandes : réassigner une action sur Tab est **refusé** (`CONFLICT_WITH_FIXED_CONTROL`) ;
- tableau des scores : affiché puis masqué ; le jeu garde les entrées ; les lignes contiennent les vraies statistiques ;
- pause : ouverture, puis fermeture avec reprise du jeu ;
- le HUD a été capturé dans tous les états suivants : Rifle, Pistol, SMG, SR-S96 à la lunette, rechargement, changement d'arme en cours, dégâts, santé critique, fil des éliminations après une élimination réelle, notifications, fin de match.

Contrôle **[TESTÉ]** propre au diagnostic : sonde de l'état « en attente » en 720p (`pending_probe.py`). Elle a identifié la résolution modifiée par le moteur, puis confirmé le correctif.

**Non-régression du Lot 11** (`Tools/Tests/lot11_weapons_probe.py`), après le Lot 13 : **39 PASS, 1 FAIL**.
- Couvert : inventaire et touches 1 à 4, rechargement sur F, bots armés qui tirent, Rifle (cadence, rechargement), Pistol, SMG (cadence, visée, rechargement, interruption par le sprint, sons), SR-S96 (dégâts, lunette ×4 / ×7 / ×10, cycle du verrou, rechargement automatique), saut, glissade, position des bras, protection des touches 3 et '.
- FAIL : « smg: a burst kills or wounds a bot » (100 → 100 PV). **Échec déjà présent dans l'exécution du Lot 12** (`probe11_lot12.log`, même mesure). Il dépend de la position des bots dans la carte réhabillée au Lot 12, pas de l'UI. Ce n'est pas une régression du Lot 13 (section 13).

Les réglages du joueur (`GameUserSettings.ini`) ont été sauvegardés avant les tests et restaurés après chaque exécution. Le fichier final est identique à la sauvegarde.

## 12. Résultats de compilation

- Cible `StrikeForceEditor Win64 Development` (Build.bat, 4 actions en parallèle).
- Compilation finale : **réussie**, 0 erreur, 0 avertissement du code (19 actions, 42,9 s), après la normalisation des fins de ligne.
- Seul message : « Visual Studio 2022 compiler is not a preferred version », un message d'environnement préexistant.
- Erreurs rencontrées et corrigées pendant le lot :
  - include `SizeBoxSlot.h` manquant ;
  - avertissement C4459 (paramètre `Text` qui masquait `ShooterUIStyle::Text`, renommé `InText`) ;
  - include `Image.h` manquant dans la pause.
- Une compilation a échoué parce que la DLL était **verrouillée** par un processus de test qui se fermait (LNK1104). Relancée après sa fermeture : réussie.
- Fins de ligne : les fichiers C++ réécrits ont été convertis en CRLF, comme le reste de l'arbre de travail (`core.autocrlf=true`).

## 13. Problèmes restant à résoudre

1. **Texte de débogage « Searching »** au-dessus des bots : il vient du StateTree de l'IA. L'IA est hors périmètre et n'a pas été modifiée ; il faut le désactiver côté IA dans un lot dédié.
2. **Test SMG du Lot 11 en échec** (rafale sans toucher de bot) : il existait déjà au Lot 12. Il faut adapter la visée de la sonde à la nouvelle disposition, ou placer un bot cible.
3. **Polices** : Roboto au lieu de Montserrat ou Orbitron. Pour une police d'identité plus marquée, il faudrait en importer une sous licence libre (OFL) ; ce sont 6 assets à remplacer dans `/Game/UI/Fonts`.
4. **Fond du menu** : capture de la carte avec les mannequins du template. Il sera à refaire quand les personnages définitifs existeront (outil : partie `background` de la sonde).
5. **COMMANDES en 1080p** : la section MANETTE est sous la ligne de flottaison. Elle est accessible par défilement, mais une disposition en trois colonnes serait plus confortable.
6. Statistiques absentes, faute de données : assistances, score individuel, ping. C'est indiqué dans le tableau des scores.
7. Pas d'écran de profil (section 9).

## 14. Vérifications manuelles restantes

À faire dans le jeu (menu Play de l'éditeur, en « Standalone Game ») :
1. **Appliquer un réglage graphique** : il n'a pas été testé « en direct » pour ne pas changer la résolution de ton écran pendant les tests automatiques.
   - Onglet GRAPHISMES : change RÉSOLUTION ou MODE D'AFFICHAGE, puis clique APPLIQUER LES CHANGEMENTS.
   - Vérifie que l'écran change, que le réglage est conservé au relancement, et que QUALITÉ GLOBALE suit les sous-réglages.
2. **Manette** (non testé, pas de manette pilotée par les sondes) :
   - navigation dans les menus avec la croix et le stick (le contour orange doit suivre le focus) ;
   - A pour valider, B pour revenir ;
   - Start pour la pause, View maintenu pour le tableau des scores ;
   - défilement de la page COMMANDES jusqu'à la section MANETTE.
3. **Navigation clavier** au Tab et aux flèches dans les menus : le focus doit rester visible.
4. **Sons d'interface** : les sondes tournent en `-nosound`. Écoute le survol, le clic, appliquer et annuler.
5. **Fenêtre redimensionnée et autres formats** (21:9, 16:10) : seuls 1920 × 1080 et 1280 × 720 ont été testés.
6. **Écran de chargement** : clique JOUER et vérifie que le voile « CHARGEMENT » s'affiche avant la carte. Il est trop bref pour la sonde.
7. **Contenu** : dans le Content Browser, ouvre `/Game/UI/Textures` et `/Game/UI/Fonts`, et vérifie que les assets s'ouvrent sans avertissement.
8. **Lisibilité** de la vignette de dégâts et de l'état critique, en vraie partie.

## 15. Comparatif avant / après

Captures dans `Docs/LOT13_captures/`, toutes en 1920 × 1080 sauf indication.

**Comparaisons avant | après :**

| Fichier | Écran |
|---|---|
| `01_compare_main_menu.jpg` | menu principal |
| `02_compare_settings_controls.jpg` | paramètres, onglet COMMANDES |
| `03_compare_settings_gameplay.jpg` | paramètres, onglet GAMEPLAY |
| `04_compare_settings_graphics.jpg` | paramètres, avant : AFFICHAGE avec le seul FOV ; après : GRAPHISMES complet |
| `05_compare_settings_audio.jpg` | paramètres, onglet AUDIO |
| `06_compare_pause.jpg` | pause |
| `07_compare_hud_rifle.jpg` | HUD, Rifle |
| `08_compare_hud_smg_reload.jpg` | HUD, rechargement du SMG |
| `09_compare_hud_sr96_scope.jpg` | HUD, SR-S96 à la lunette |
| `10_compare_hud_damage.jpg` | HUD, dégâts |
| `11_compare_hud_kill_feed.jpg` | HUD, fil des éliminations |
| `12_compare_match_end.jpg` | fin de match |

**Écrans nouveaux (après seulement) :**

| Fichier | Écran |
|---|---|
| `13_after_credits.jpg` | crédits |
| `14_after_settings_graphics_pending.jpg` | graphismes, changement en attente |
| `15_after_scoreboard.jpg` | tableau des scores (Tab) |
| `16_after_hud_critical_health.jpg` | santé critique |
| `17_after_hud_pistol.jpg` | HUD, Pistol |
| `18_after_hud_weapon_switch.jpg` | changement d'arme |

**Adaptation de la résolution (1280 × 720) :** `19` à `22` (menu, commandes, tableau des scores, fin de match). L'interface est mise à l'échelle proportionnellement par la courbe DPI d'Unreal, sans débordement.

Résumé de l'écart : le prototype avait une interface fonctionnelle mais neutre (panneaux gris, texte seul). Il a maintenant une identité cohérente :
- palette sombre avec accent orange et couleurs d'équipe bleu / rouge ;
- typographie hiérarchisée, icônes et silhouettes d'armes ;
- animations courtes ;
- de vrais écrans : crédits, tableau des scores, fin de match détaillée, graphismes complets.

Tout cela sans changer les mécaniques de jeu, comme le confirme la sonde du Lot 11.

---

### Fichiers du lot

**Nouveaux :**
- `Source/StrikeForce/Variant_Shooter/UI/ShooterUIStyle.cpp`
- `Source/StrikeForce/Variant_Shooter/UI/ShooterUIButton.h/.cpp`
- `Source/StrikeForce/Variant_Shooter/UI/ShooterScoreboardUI.h/.cpp`
- `Content/UI/Fonts/*` (6 assets)
- `Content/UI/Textures/*` (31 assets)
- `Tools/AssetSetup/import_lot13_ui_assets.py`, à lancer dans l'éditeur complet (l'import des polices a besoin de Slate)
- `Tools/AssetSetup/ui_art/*`
- `Tools/AssetSetup/data/ui/*.png`
- `Tools/Tests/lot13_ui_probe.py`
- `Docs/LOT13_captures/*`
- ce rapport

**Modifiés :**
- l'UI : `ShooterUIStyle.h`, `ShooterMenuUI`, `ShooterMainMenuUI`, `ShooterPauseMenuUI`, `ShooterSettingsUI`, `ShooterMatchHUD`, `ShooterMatchEndUI`, `ShooterWeaponHUD` ;
- les classes de gameplay qui alimentent l'UI : `ShooterGameState`, `ShooterGameMode`, `ShooterPlayerController`, `ShooterCharacter`, `AI/ShooterNPC` (seulement l'enregistrement et la notification d'élimination ; l'IA n'est pas modifiée) ;
- les réglages : `Settings/StrikeForceUserSettings`.

Aucun commit, aucun push. `Config/DefaultEditor.ini` n'a pas été touché par ce lot.
