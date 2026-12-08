# Rapport du Lot 25, la publication

## En bref

Le lot prépare ce qui sort de la machine, un dépôt public propre, une version jouable pour itch.io et une page qui présente le projet et sa méthode. Rien n'a été envoyé, poussé ni mis en ligne. Tout ce qui reste à faire à la main est dans `Docs/A_FAIRE.md`, dans l'ordre, avec les commandes exactes et ce qu'on doit voir à chaque étape.

Chaque asset du projet et chaque fichier suivi par Git a été classé, 3 185 assets et 866 fichiers en quatre catégories, fait pour le projet, contenu des gabarits d'Epic, packs sous licence, origine inconnue (`Docs/LICENSES_AUDIT.md`). Ce qui était d'origine inconnue ou douteuse est sorti du jeu distribué. Les 202 ondes exportées du Lyra Starter Game et les trois tirs fournis sans auteur sont remplacés par des sons synthétisés par script, la musique du menu aussi. La voix de l'annonceur, faite avec la synthèse vocale de Windows, devient un signal radio avec le message écrit à l'écran. L'AK-47, l'AKS-74 et la tenue SWAT, dont l'origine est inconnue, sont retirés, le jeu garde six armes. Une étiquette de cuisson NeverCook les garde hors du paquet, contrôlé sur son manifeste, aucun des 269 assets de la catégorie 4 n'y est.

Le dépôt public est prêt sur le disque de stockage, `D:\StrikeForce_Storage\Work\Lot25\StrikeForce-public`, 1 777 fichiers et 306 Mo, un seul commit. Il contient le code, la configuration, les outils, la documentation et les seuls assets faits pour le projet, sans Git LFS ni vidéo. Il a été compilé et ouvert à part, sans aucun pack. L'éditeur s'ouvre sur une carte de démonstration faite de ce seul contenu, le menu tourne avec sa musique et ses crédits, et un match rapide se lance sans planter, les packs absents listés en un seul avertissement au démarrage.

Le README anglais, sa version française et `docs/METHOD.md` présentent le jeu et la façon dont il a été fait, ouvertement, un auteur qui écrit les briefs et les règles, l'outil de programmation qui les mène seul, et des vérifications dans le jeu en marche. Ils disent aussi sans détour ce qui n'a pas été fait, aucun son écouté pendant le développement, aucune partie jouée à la main pendant les lots. Le code, ses commentaires et les noms de fichiers restent neutres, un script le vérifie avant chaque copie du dépôt public.

Le jeu empaqueté en Shipping est prêt pour itch.io, `StrikeForce_Windows.zip` avec `LISEZMOI.txt` et l'installateur Visual C++ du moteur, et la page itch.io est écrite (`itch_page.md`, couverture 630 × 500). Aucun asset de la catégorie 4 n'est dans le paquet. Le zip extrait se lance et joue, et deux endurances d'une heure ont mené tous leurs matchs à leur fin. La mémoire du jeu monte au fil des matchs quand il tourne depuis le disque externe de stockage. Depuis le disque interne, l'endurance d'une heure du paquet final reste à plat. La cause n'a pas été trouvée, les textes du jeu le disent.

Les cartes `Industrial` et `L_QuarryOutpost_R3` n'ont pas été modifiées, leurs empreintes sont identiques au départ du lot. Aucun asset n'a été téléchargé ni acheté. Rien n'a été poussé ni fusionné dans `main`, tout est sur la branche `lot25`.

## Phase 1, recensement des licences

**Fait.** `Tools/Publish/audit_licenses.py` passe sur chaque asset de `Content/` et chaque fichier suivi par Git, lui donne une catégorie, une source, une licence, le lot qui l'a apporté (premier commit qui l'a ajouté) et dit s'il peut entrer dans le dépôt public. Les règles sont ordonnées, la première qui correspond l'emporte. Le résultat est `Docs/LICENSES_AUDIT.md`, un tableau par catégorie et par dossier, et la liste complète dans `Docs/licenses/assets.csv` et `files.csv`.

| Catégorie | Assets | Taille | Fichiers hors Content | Jeu empaqueté | Dépôt public |
|---|---|---|---|---|---|
| 1, fait pour le projet | 948 | 170 Mo | 852 | oui | oui, sauf ce qui ne sert qu'au contenu retiré |
| 2, gabarits d'Epic et leurs copies | 592 | 171 Mo | 3 | oui | non |
| 3, packs Fab et Megascans, sons Sonniss | 1 376 | 3 715 Mo | 3 | oui | non |
| 4, origine inconnue | 269 | 118 Mo | 8 | non | non |

**Règles retenues.** Le contrat du contenu d'Epic autorise sa distribution dans un produit empaqueté, pas en source à des tiers. Les assets des gabarits et leurs copies modifiées restent donc hors du dépôt public, même ceux que le projet a beaucoup changés. Les packs de Fab et le bundle de Sonniss se distribuent compilés dans un jeu, jamais en source. Le code C++ venu du gabarit First Person est publié avec son en-tête Epic, parce que le projet ne compile pas sans lui et qu'il a été réécrit en grande partie. La licence MIT du dépôt public ne couvre que ce qui a été fait pour le projet, `THIRD_PARTY_NOTICES.md` le dit.

**Trouvé en chemin.** `SW_SF_UI_Headshot`, rangé avec les sons faits pour le projet, est une copie d'un son Sonniss du Lot 16, reclassé en catégorie 3. Les maillages `SKM_SF_LMG_Rig` et `SKM_SF_Shotgun_Rig` du Lot 24 sont des copies du maillage du fusil du gabarit, reclassés en catégorie 2. Neuf assets faits pour le projet ne servent qu'au contenu retiré (cues des deux AK, rig et bras du SWAT), ils restent hors du dépôt public.

## Phase 2, ce qui était douteux

**Liste exacte.** `Tools/Publish/dump_references.py` a relevé dans l'éditeur ce qui référence chaque asset de la catégorie 4, pour ne remplacer que ce que le jeu utilise vraiment (`Saved/Lot25/refs.json`).

**Sons.** `Tools/Audio/synth_lot25_sounds.py` synthétise 202 ondes à la place des ondes de Lyra et des trois tirs du Lot 17, tirs, mécanique des armes, pas, impacts, interface, et deux tirs du SR-S96. Chaque nouvelle onde a été mesurée contre celle qu'elle remplace, comme au Lot 24. Leur niveau est à moins de 1,4 dB de l'ancien, et la part de chaque bande de fréquences est à 0,10 près pour 24 familles sur 38. Les cues ont été modifiées sur place (`Tools/AssetSetup/setup_lot25_assets.py`), leurs réglages de mixage, d'atténuation et de variation sont gardés.

**Musique.** Une boucle d'ambiance sobre de 72 s synthétisée par script remplace la musique du menu fournie sans auteur.

**Annonceur.** La synthèse vocale de Windows ne peut pas être redistribuée sans examen et une voix synthétisée par script sonnerait faux. Chaque annonce devient un motif de tonalités radio propre au message, et le texte du message s'affiche trois secondes en bas de l'écran dans un panneau RADIO.

**Modèles et images.** L'AK-47, l'AKS-74 et la tenue SWAT sont retirés du jeu plutôt que remodelés, refaire trois modèles crédibles par script aurait pris la journée. Le PA-12 et la MLR-46 prennent les niveaux 3 et 5 de la progression laissés libres par les deux AK, la tenue par défaut devient l'éclaireur olive. La balle du Lot 17, faite d'une cartouche 9 mm d'origine inconnue, est remplacée par une balle modélisée par script, et l'image de fond du menu du Lot 13 par une image du jeu.

**Exclusion du paquet.** Les assets douteux ne sont ni déplacés ni supprimés. Une étiquette `PrimaryAssetLabel` (`/Game/Publish/PAL_SF_Excluded`) leur donne la règle de cuisson NeverCook, sans l'appliquer à leurs dépendances partagées. Le manifeste du paquet de développement du lot a été comparé à la liste, 0 des 269 assets de la catégorie 4 y est, pour 2 337 assets des autres catégories trouvés par la même méthode.

**Crédits.** `Docs/CREDITS.md` a été complété, et `Tools/Publish/make_credits.py` en fait `Content/Credits/CREDITS.txt`, posé en clair à côté du jeu empaqueté et affiché par un écran CRÉDITS dans le menu principal.

**Vu en jeu.** La sonde `publishmenu` a vu la nouvelle musique jouer dans le menu, l'écran des crédits s'ouvrir sur ses 44 lignes et se fermer, six armes sans AK dans l'équilibrage et les classes, aucune tenue SWAT et les déblocages aux bons niveaux (6 contrôles sur 6). La sonde `publishmatch` a suivi un match entier, 1 138 sons lancés sur 114 ondes, aucune onde douteuse, les ondes synthétisées jouées, trois annonces radio et leurs messages à l'écran (3 sur 3).

**Trouvé en chemin.** Les cues gardaient 1 282 lecteurs d'ondes orphelins, laissés dans les paquets par les reconstructions des lots précédents. Ils ne jouaient rien mais tenaient une référence dure vers les ondes de Lyra et de Sonniss. `PurgeOrphanCueNodes` les sort de 59 cues, et chaque reconstruction de cue l'appelle désormais. Les 89 cues ont été contrôlées depuis leur racine, aucune entrée vide, aucun lecteur sans onde.

**Faible.** Les sons ont été mesurés, pas écoutés. C'est la première chose à faire avant de mettre la page en ligne (étape 0 de `A_FAIRE.md`).

## Phase 3, le dépôt public

**Fait.** `Tools/Publish/make_public_repo.py` copie dans le dossier du dépôt public ce que le recensement marque publiable, les assets de la catégorie 1, le code, la configuration sans les réglages locaux de l'éditeur, les outils, la documentation (`Docs` devient `docs`, les règles du projet deviennent `docs/PROJECT_RULES.md`, sans les vidéos), et les fichiers propres au dépôt public, README, licence MIT, note des tiers, `.gitignore` et `.gitattributes` sans LFS. Il retire ce qui n'est plus dans la liste et laisse `Binaries`, `Intermediate`, `Saved` et `DerivedDataCache`. Il cherche ensuite dans chaque fichier texte un dossier d'utilisateur, une adresse e-mail, une clé ou un jeton, et le nom de l'outil de programmation hors des README, de la méthode et des règles du projet, et dans chaque asset un chemin d'utilisateur. Il s'arrête sur la liste des lignes trouvées. Le dernier passage a donné 1 777 fichiers, 306 Mo, aucun fichier au dessus de 20 Mo, 0 problème. Le nom du fichier des étapes privées de l'auteur porte son prénom, l'outil le remplace par `Docs/A_FAIRE.md` dans les copies publiques et s'arrête sur ce prénom ailleurs.

Quatorze assets gardaient dans leurs données d'import le chemin complet du fichier source sur le disque de l'auteur. Ces chemins ont été remplacés par des chemins neutres dans l'éditeur.

**Sans les packs.** Le code ne plante pas quand un pack manque. Un sous-système du moteur, `UStrikeForceContentCheck`, cherche au démarrage un asset témoin de chacun des neuf packs et liste ceux qui manquent en un seul avertissement, avec ce que cela change (matériau par défaut, maillage absent non dessiné, son muet) et un renvoi au README. La carte `L_PublicDemo` (`Tools/MapBuilders/build_public_demo.py`) est faite du seul contenu du projet et du moteur, une cour aux textures de Varnovo sur un petit matériau maître du projet, les armes, les accessoires, le drone, la bombe et l'avion de la frappe aérienne posés sur des socles avec leur nom. Les décors du jeu ne pouvaient pas servir, ils dépendent presque tous du matériau maître du pack Warehouse (`Tools/Publish/public_closure.py`, 583 des 942 assets publiés tiennent seuls).

**Vu.** Le dépôt public a été compilé à part sur D, sans aucun pack, en 95 s et sans avertissement. `Tools/Publish/run_public_smoke.ps1` l'a ouvert trois fois. Dans l'éditeur, le projet s'ouvre sur `L_PublicDemo` et l'avertissement liste les neuf packs. En jeu, la carte de démonstration montre ses 30 maillages sur 30 et la caméra libre du moteur, le menu tourne avec sa musique et ses 44 lignes de crédits, et un match rapide sur R4 tourne 40 s, les maillages des packs absents et le mode de jeu par défaut du moteur à la place des Blueprints du gabarit, sans plantage. Les deux erreurs « Failed to find » des objets par défaut et les sept lignes « Condition failed » du moteur sont aussi dans le projet privé.

**Faible.** Avec les packs et un gabarit d'origine, le projet public compile et s'ouvre, mais le jeu complet a besoin des assets du gabarit que le projet a modifiés, qui ne peuvent pas être publiés. Le README le dit, le jeu complet est la version empaquetée.

## Phase 4, README et méthode

**Fait.** `README.md` en anglais, dans l'ordre demandé, titre, GIF d'accroche, une phrase, lien itch.io, quatre images, ce que contient le jeu, la configuration, comment il a été fait, le compiler soi même avec la liste des packs et leur dossier, crédits, licence. `README.fr.md` en est la version française. `docs/METHOD.md` décrit la méthode pour un lecteur qui ne connaît pas le projet, les rôles de l'auteur et de l'outil, le déroulé d'un lot du brief au rapport, les règles qui rendent une longue session sans surveillance sûre, la façon dont un changement est vérifié (sondes en jeu, builders qui se contrôlent, joueur automatique, comparaisons dans un même build), le défaut de la pluie qui montait et ce qu'il a changé, les boucles d'amélioration, les outils et les chiffres, et ce qui n'a jamais été vérifié.

Ces trois documents nomment l'outil de programmation utilisé, c'est leur objet, et ce sont les seuls avec les règles du projet. Les liens vers itch.io et la vidéo sont des marques `ITCH_URL` et `YOUTUBE_URL`, à remplacer par l'auteur une fois la page et la vidéo en ligne.

**Médias.** Tous les médias de démonstration du Lot 24 sont refaits, aucun n'est remixé. L'image 02 montrait un bot armé d'un AK, le joueur portait la tenue SWAT et les films portaient les sons de Lyra. Trois films neufs ont été tournés dans le paquet de développement du lot, avec ses sons synthétisés et sans contenu retiré, Varnovo en match à mort par équipe au PA-12 (152,7 s, gagné 30 à 25), Quarry Outpost R4 en Domination à la MLR-46 (195 s, trois drapeaux pris, gagné 60 à 52) et Dockside de nuit au FA-556 (171,1 s, gagné 30 à 29), puis une visite des caméras de repérage de chaque carte. Le son suit les images à 0, 1 et 2 images près selon le film. Les fenêtres ont été choisies sur des planches d'images, aucun AK et aucune tenue SWAT n'y paraît, l'écran des classes montre les six armes du jeu.

`Docs/Media` contient trois extraits (23, 28 et 35 s), un montage de 50 s en huit moments, trois GIF de 7,2 à 8,6 Mo et douze images, neuf prises par les caméras de repérage pendant un match et trois tirées des films. La couverture de la page itch.io (630 × 500) vient de l'image 08, la vue au viseur holographique sous les grues de Dockside, choisie parmi quatre essais parce qu'elle dit tout de suite qu'il s'agit d'un FPS. `Tools/Tests/make_lot25_media.py` fixe chaque fenêtre et chaque image, et `Docs/Media/README.md` décrit chaque fichier et sa source. Les anciens fichiers remplacés sont sortis avec `git rm`, ils restent dans l'historique et dans une copie sur le disque de stockage (`Work\Lot25\media_lot24_backup`). Le dépôt public ne garde que les GIF et les images, sans vidéo.

## Phase 5, la version jouable

**Fait.** `Tools/Automation/package_game.ps1` fait le paquet Shipping avec l'installateur Visual C++ du moteur (`-prereqs`), que le lanceur du jeu propose quand les bibliothèques manquent. `Tools/Publish/check_package.py` compare son manifeste à la liste des licences. Le paquet final contient 0 des 269 assets de la catégorie 4, 913 des 948 de la catégorie 1, les six cartes, `CREDITS.txt` et l'installateur. `Tools/Publish/make_zip.py` en fait `StrikeForce_Windows.zip`, sans les symboles de débogage ni le dossier `Saved` qu'une course laisse, avec `LISEZMOI.txt` (en français puis en anglais, lancement, SmartScreen, configuration, touches, ce qu'il faut savoir, licences), et le relit en entier. `Tools/Publish/package/itch_page.md` donne les champs de la page, son texte en anglais, la raison de la déclaration de contenu généré et l'ordre des captures.

Le zip final vient d'un paquet Shipping construit sur les sources finales du lot, sur le disque interne (`Saved/Lot25/package_shipping`), pour que le jeu distribué corresponde au code publié. Il pèse 1,71 Go pour 27 fichiers. Il passe par butler, l'outil d'envoi d'itch.io, l'envoi par le navigateur étant limité à 1 Go.

**Testé en jeu.** Le joueur automatique a joué un match entier dans le premier paquet Shipping, Varnovo en Domination, gagné 60 à 56 en 215 s. Le premier zip, extrait dans un dossier vide, a été lancé par son `StrikeForce.exe` et a enchaîné 7 matchs en 20 minutes, tous menés à leur fin. Le zip final, extrait de même, a joué un match entier, Dockside en Domination, gagné 62 à 57 en 210 s avec quatre drapeaux pris. L'endurance d'une heure du premier paquet, depuis le disque de stockage, a joué 20 matchs en 62,1 minutes sur la rotation des trois cartes et des deux modes, tous finis, aucun blocage, 13 gagnés. L'endurance d'une heure du paquet final, depuis le disque interne, a joué 20 matchs en 62,1 minutes, tous finis, aucun blocage, 16 gagnés. Sa mémoire est restée à plat, mémoire privée de 5,9 à 6,1 Go en moyenne par quart d'heure et 6,7 Go au plus haut, objets sans tendance d'un tour de rotation à l'autre.

**Trouvé en chemin, la mémoire.** Pendant la première endurance, la mémoire utilisée du jeu est passée de 2,2 Go après le premier match à 4,8 Go après le vingtième, sa mémoire privée de 6,2 à 10,6 Go. Huit courses de 20 minutes sur la même rotation l'ont cherchée, comparées du premier au septième match, qui ont la même carte et le même mode.

| Course | Disque | Du match 0 au match 6 |
|---|---|---|
| paquet de développement du lot | interne | +13 Mo |
| le même, lancé comme le Shipping (menu d'abord) | interne | +60 Mo |
| Shipping du Lot 24 | externe | +341 Mo |
| Shipping du lot, sans le son | externe | +273 Mo |
| Shipping du lot | externe | +764 Mo |
| le même, copié sur le disque interne | interne | +295 Mo |
| le zip extrait | interne | +95 Mo |
| Shipping des sources finales, avec le relevé | interne | +83 Mo |

Le disque externe (le SSD de stockage, en exFAT et en USB) fait l'essentiel de la montée, le son en fait une part, et d'une course à l'autre le même paquet varie du simple au triple. L'endurance finale d'une heure, depuis le disque interne, est restée à plat (plus haut). Le Shipping n'a ni console ni rapport de mémoire, le joueur automatique compte donc lui même, à 20 s de chaque match d'une endurance, les objets de chaque classe, la taille des ondes chargées et l'état du cache de streaming audio (`<tag>_objects.csv`). Rien de ce que le moteur compte ne s'accumule, 38 000 à 44 600 objets sans tendance, 0,7 Mo d'ondes chargées, 2,4 Mo de cache audio. La mémoire qui monte est hors des comptes du moteur, du côté de la lecture des fichiers ou des pilotes, ce qui ne se mesure pas sans un outil de profilage du système. La piste du cache de PSO, propre au Shipping, est écartée, son fichier ne prend que 36 Ko en une heure. Le jeu n'a pas été changé. `LISEZMOI.txt`, la page itch.io et le README conseillent d'installer le jeu sur un disque interne et de le relancer après une longue session, ce qui ne coûte rien et couvre ce que les courses courtes du disque interne ont encore montré.

## Phase 6, les restes du Lot 24

**Non appliquée, par décision.** Deux restes du Lot 24 étaient prévus si le temps le permettait, le correctif du cycle 50 (le regard du joueur automatique qui reste sur un mur dans un coin) et les deux endroits de R4 où il se bloquait. Ils ne devaient passer dans le paquet final que s'ils étaient vus en jeu avant. Les journaux du lot ont été relus d'abord. Les images de visée prises face à un mur dans un coin sont 2 sur 62 dans les matchs du Lot 25, contre 29 sur 252 au Lot 24, rien ne justifie de changer le joueur automatique juste avant la publication. Le correctif reste de côté (`Saved/Lot24/cycle50_cornerflick.patch`).

Sur les 104 matchs joués pendant le lot (films, visites, matchs Shipping, deux endurances d'une heure et essais de mémoire), les deux endroits du Lot 24 ne sont jamais revenus. Deux autres sont apparus sur R4, vers (-1894, -2199) dans deux matchs (6 s, puis 1 s, contre le même maillage) et vers (-5231, -1247) dans un seul (3 s). Dans les deux cas le joueur automatique est monté sur une corniche à environ 75 cm au dessus du chemin et n'en trouve plus pour redescendre. Un joueur saute ou descend sans y penser, le défaut est celui du joueur automatique, pas de la carte. Deux arrêts d'un instant, sur Varnovo et pendant un rechargement en combat à Dockside, sont sortis aussitôt. Ils sont notés pour un lot suivant, ni la navigation ni les cartes ne changent avant la publication.

## Phase 7, rapport et étapes à la main

Ce rapport, et `Docs/A_FAIRE.md`, qui reste dans le dépôt privé. Il donne dans l'ordre l'essai du zip avec le son, la création du dépôt GitHub, les commandes exactes pour le pousser (avec la déclaration du dossier de D comme sûr pour Git, et le commit remis au nom de l'auteur et à son adresse noreply de GitHub), la vidéo sur YouTube et son lien dans les deux README, la page itch.io et l'envoi du zip avec butler, le lien itch.io dans les README, et l'épinglage du dépôt sur le profil.

## État à la fin du lot

Branche `lot25`, 16 commits depuis `lot24`, les deux derniers sont ceux de ce rapport et du recensement qui le compte. Elle n'est ni fusionnée dans `main` ni poussée, rien n'est sorti de la machine. Les fichiers laissés hors des commits comme aux lots précédents (`Config/DefaultEditor.ini`, les images et le son posés à la racine, `Build/`, les deux matériaux du ciel de nuit) n'ont pas été touchés. Les empreintes d'`Industrial.umap` et de `L_QuarryOutpost_R3.umap` sont celles du début du lot.

| Où | Quoi |
|---|---|
| `D:\StrikeForce_Storage\Work\Lot25\StrikeForce-public` | le dépôt public, un seul commit sur `main` |
| `Saved/Lot25/release` | le zip, `itch_page.md`, la couverture et une copie de `A_FAIRE.md` |
| `Saved/Lot25/package_shipping` | le paquet Shipping final, celui du zip |
| `Docs/Media` | les médias de démonstration du lot, décrits dans leur README |
| `Saved/Lot25/PROGRESS.md` | le journal du lot, chaque décision avec son heure et sa raison |

## Décisions prises seul

Chacune est notée avec son heure et sa raison dans `Saved/Lot25/PROGRESS.md`. Les principales.

| Décision | Raison |
|---|---|
| Le contenu des gabarits d'Epic reste hors du dépôt public, même modifié | le contrat du contenu d'Epic autorise sa distribution dans un produit empaqueté, pas en source à des tiers |
| L'AK-47, l'AKS-74 et la tenue SWAT sont retirés plutôt que remodelés | origine inconnue, et refaire trois modèles crédibles par script aurait pris la journée |
| L'annonceur devient un signal radio avec le message écrit à l'écran | la voix de la synthèse vocale de Windows ne se redistribue pas sans examen, une voix synthétisée par script sonnerait faux |
| Les assets douteux sortent du paquet par une étiquette NeverCook, sans être déplacés ni supprimés | le brief interdit de supprimer, et l'étiquette ne touche pas leurs dépendances partagées |
| Une carte de démonstration propre au dépôt public | les décors du jeu dépendent presque tous du matériau maître d'un pack, ils ne s'ouvrent pas sans lui |
| `make_public_repo.py` reste dans le dépôt privé | il contient la liste des noms qu'il cherche, ce qui irait contre la règle d'un code qui ne nomme pas l'outil de programmation |
| Les médias sont tous refaits, aucun n'est remixé | les anciens montraient un AK, la tenue SWAT et portaient les sons de Lyra |
| Le zip passe par butler | il pèse 1,71 Go, au dessus de la limite de 1 Go de l'envoi par le navigateur, et couper le jeu pour passer dessous changerait le jeu décrit partout |
| Sur itch.io, la déclaration de contenu généré coche les quatre cases | les modèles, textures, sons et textes viennent de scripts écrits par l'outil de programmation, la page dit comment |
| L'endurance d'une heure tourne dans le paquet Shipping du zip | c'est le jeu que les joueurs recevront |
| Le cache de compilation du dépôt public sur D est effacé et le zip va sur C | D était tombé à 1,9 Go libres après les films, le cache se refait à la compilation |
| `README.fr.md` suit les règles de style du projet, le README anglais garde ses listes | les listes sont la forme attendue d'un README sur GitHub |
| La montée de la mémoire n'est pas corrigée, elle est dite dans les textes du jeu | rien de ce que le moteur compte ne s'accumule, la cause n'a pas pu être isolée sans outil de profilage du système, et changer le moteur audio ou la lecture des fichiers à la veille de la publication aurait été plus risqué que le défaut |
| Le zip final vient d'un paquet Shipping refait sur les sources finales, sur le disque interne | le jeu distribué correspond au code publié, et D n'avait plus la place d'un second paquet |
| La phase 6 n'est pas appliquée | le défaut du cycle 50 ne se voit presque plus (2 images sur 62) et les blocages du Lot 24 ne sont pas revenus en 104 matchs |

## Ce qui reste faible

La mémoire du jeu monte au fil des matchs quand il tourne depuis un disque externe en USB, sans cause trouvée. Depuis le disque interne, le paquet final est resté à plat sur une heure, mais des courses de 20 minutes de l'ancien paquet y montaient encore de 95 à 295 Mo (phase 5).

Le joueur automatique au profil moyen a gagné 16 matchs sur 20 pendant l'endurance finale, le jeu reste plus facile que prévu contre lui, comme au Lot 24.

Aucun son n'a été écouté. Les 202 ondes synthétisées, les signaux radio et la musique du menu ont été mesurés contre les anciens, pas entendus.

Personne n'a joué à la main pendant le lot. Le zip a été essayé par le joueur automatique, pas par une personne.

Le joueur automatique se bloque encore sur deux corniches de R4 (phase 6).

Le jeu complet ne se reconstruit pas depuis le dépôt public, les assets des gabarits d'Epic que le projet a modifiés ne peuvent pas y être. Le dépôt public compile et s'ouvre sans les packs, la version complète est le zip.

Le vendeur du modèle FSB Operator n'est écrit nulle part sur le disque, les crédits disent « FSB Operator, de Fab ». La publication des fichiers du gabarit avec leur en-tête d'Epic suit l'usage courant, le contrat n'a pas été lu par un juriste.

## À vérifier à la main

Écouter le jeu. Aucun son n'a été entendu, ni les 202 ondes synthétisées du lot, ni la musique du menu, ni les signaux radio. Une partie de dix minutes avec un casque suffit à dire si un son est faux, trop fort ou manque.

Jouer chaque carte avec chaque arme au clavier et à la souris, et une partie à la manette.

Regarder le montage et les GIF sur un vrai écran, avec le son.

Lire la page itch.io et le README sur GitHub une fois en ligne, les images et le GIF doivent s'afficher.

## Outils du lot

| Outil | Rôle |
|---|---|
| `Tools/Publish/audit_licenses.py` | classe chaque asset et chaque fichier suivi en quatre catégories, écrit `Docs/LICENSES_AUDIT.md` et les listes CSV |
| `Tools/Publish/dump_references.py` | relève dans l'éditeur ce qui référence chaque asset douteux |
| `Tools/Audio/synth_lot25_sounds.py` | synthétise les 202 ondes de remplacement et la musique du menu |
| `Tools/AssetSetup/setup_lot25_assets.py` | importe les nouvelles ondes et les branche dans les cues, purge les lecteurs orphelins, fait la balle, retire les AK et la tenue SWAT des données, pose l'étiquette NeverCook |
| `Tools/Publish/make_credits.py` | fait `Content/Credits/CREDITS.txt` depuis `Docs/CREDITS.md` |
| `Tools/Publish/clean_import_paths.py` | remplace les chemins du disque de l'auteur gardés dans les données d'import |
| `Tools/Publish/make_public_repo.py` | copie l'arbre public et y cherche les données personnelles et les mentions interdites |
| `Tools/Publish/public_closure.py` | dit quels assets publiés tiennent sans les packs |
| `Tools/MapBuilders/build_public_demo.py` | construit la carte `L_PublicDemo` du dépôt public |
| `Tools/Publish/run_public_smoke.ps1` | ouvre une copie du projet sans les packs, éditeur, carte de démonstration, menu et match rapide |
| `Tools/Publish/check_package.py` | compare le manifeste d'un paquet à la liste des licences |
| `Tools/Publish/make_zip.py` | fait le zip d'itch.io avec `LISEZMOI.txt` |
| `Tools/Tests/make_lot25_media.py` | fixe les fenêtres, les images et la couverture des médias |
| `Tools/Automation/package_game.ps1` | le paquet Shipping embarque désormais l'installateur Visual C++ du moteur (`-prereqs`) |
| `Tools/Automation/run_package.ps1` | `-AutoMatch` lance un paquet de développement comme le Shipping (menu d'abord), avec son journal |
| `UShooterAutoPlayComponent` | à 20 s de chaque match d'une endurance, compte les objets de chaque classe, la taille des ondes chargées et l'état du cache audio (`<tag>_objects.csv`), ce qui marche aussi en Shipping |
