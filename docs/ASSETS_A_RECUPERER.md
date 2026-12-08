# Assets à récupérer pour Strike Force

## À quoi sert cette liste

Le Lot 21 améliore l'image, l'arme à l'écran et la carte avec ce qui est déjà dans le projet. Une partie de la qualité dépend pourtant de modèles que le projet n'a pas. Cette liste dit quoi chercher sur Fab, avec quels critères, et dans quel ordre d'importance pour le jeu. Rien n'est téléchargé par les outils du projet, chaque pack est récupéré à la main.

Les packs déjà présents fixent le niveau attendu. La SMG (pack German SMG d'Ironbelly Studios) et le SR-S96 (StormBringer) sont bons. L'AK47, l'AKS, le fusil d'assaut du gabarit et le pistolet sont nettement en dessous et sont les premiers à remplacer.

## Où déposer ce qui est récupéré

Tout va dans le dossier `StrikeForce_Import` à la racine du disque D. Les originaux de ce dossier ne sont jamais modifiés, l'intégration travaille sur des copies.

Pour un pack au format Unreal, créer dans ce dossier un projet vide en version 5.6 (par exemple `ImportProject`), puis ajouter le pack à ce projet depuis l'Epic Games Launcher. Ce projet est ouvert seul, jamais en même temps que Strike Force.

Pour un pack en FBX ou en glTF, déposer le dossier du pack tel quel, dans un sous-dossier au nom du besoin (`Armes`, `Bras`, `Vehicules`, `Vegetation`, `Voix`, `Batiments`).

## Ordre d'importance

| Rang | Besoin | Ce que le jeu y gagne |
|---|---|---|
| 1 | Quatre armes au niveau de la SMG et du SR-S96 | L'arme occupe un quart de l'écran pendant toute la partie, c'est le premier défaut visible |
| 2 | Kit modulaire de bâtiments | Confirmé à la fin de la phase 3 du lot. Les bâtiments générés ont reçu des fenêtres, des encadrements, des corniches et des bandes d'angle modélisés, ils restent des volumes simples à côté d'un jeu récent |
| 3 | Bras et gants | Visibles en permanence avec l'arme |
| 4 | Animations d'arme en vue subjective | Seulement si les packs d'armes n'en contiennent pas |
| 5 | Véhicules modernes | Remplir les cours et couper les lignes de vue avec des objets crédibles |
| 6 | Végétation sèche | Casser les grandes surfaces de terre nue |
| 7 | Voix d'annonceur | Rythme de la partie, début, séries, drapeaux, fin |
| 8 | Ciel photographique | Facultatif, le lot règle un ciel de nuages volumétriques avec ce que le moteur fournit |

## 1. Armes

### Ce qu'il faut

| Emplacement dans le jeu | Arme actuelle | Type à chercher |
|---|---|---|
| Fusil d'assaut de la classe Assaut | Rifle du gabarit | Fusil d'assaut occidental moderne, type M4, HK416 ou SCAR |
| Second fusil de la classe Assaut | AK47 | Fusil de type AK moderne, AKM ou AK-74 |
| Second choix de la classe Éclaireur | AKS | Carabine courte, AKS-74U ou équivalent compact |
| Arme secondaire de toutes les classes | Pistolet du gabarit | Pistolet de service 9 mm, type Glock, M9 ou P226 |

Quatre armes du même vendeur valent mieux que quatre armes de quatre vendeurs. Elles partagent alors le même squelette, le même style de textures et les mêmes animations de bras.

### Critères

| Critère | Valeur attendue |
|---|---|
| Format | Projet Unreal, version 5.3 ou plus récente de préférence. Un pack de la génération 4.2x s'ouvre le plus souvent en 5.6 mais demande plus de travail |
| Maillage | Maillage squelettique, avec des os séparés pour le chargeur, la culasse ou le levier d'armement, la détente et le sélecteur |
| Points d'attache | Os ou sockets pour la bouche du canon, la fenêtre d'éjection et la ligne de visée |
| Triangles | 15 000 à 60 000 pour l'arme vue de près, avec des niveaux de détail |
| Textures | PBR complètes (couleur, normale, rugosité, métal, occlusion), 2K ou 4K. Le jeu les ramène à 2K |
| Matériaux | Corps, chargeur et optique séparés, pour pouvoir régler l'usure et les reflets pièce par pièce |
| Animations de l'arme | Tir, rechargement, culasse, chargeur |
| Animations des bras | Repos, tir, rechargement tactique et à vide, sortie et rangement de l'arme, visée. Squelette du mannequin Unreal (UE5 Manny, ou mannequin UE4 qui se convertit) |
| Accessoires | Viseur point rouge, silencieux et poignée fournis en maillages séparés si possible, la phase 4 du lot ajoute des accessoires débloquables |
| Sons | Un plus, pas une condition |
| Licence | Licence Fab standard, usage commercial dans un jeu. Écarter les licences personnelles ou éditoriales |

### Pistes sur Fab

Recherches utiles, en anglais, avec le filtre Unreal Engine et le filtre de version 5.x. `animated fps weapons`, `fps weapon pack arms animations`, `assault rifle animated first person`, `pistol animated first person`, `AK animated fps`.

Vendeurs à regarder en premier, puisque leurs packs sont déjà au bon niveau dans le projet. Ironbelly Studios (pack de démarrage avec AK47, XM8, SKS, pistolets, et packs de fusils d'assaut et de pistolets, plusieurs datent de la génération 4.x et certains ne sont accessibles que depuis la bibliothèque du Launcher) et StormBringer Studios.

Fiches repérées, à vérifier sur leur page avant tout achat (version du moteur, licence, contenu exact).

| Fiche Fab | Ce qu'elle annonce |
|---|---|
| `fab.com/listings/70ce0c19-5efc-486a-bbef-b5a79e382953` | Gabarit d'armes réalistes animées, AK, fusil à pompe, MAC-10, M14, pistolet, pour le squelette UE5 |
| `fab.com/listings/53aab4c3-efd9-4cf1-8ce2-683847a16325` | M4A1 avec 13 animations de mains et 7 animations d'arme, mains sur le squelette UE5 Manny |
| `fab.com/listings/57e4a0d3-d8fe-4d4c-ab55-6cae93f2ff53` | Lot d'animations de fusil et de pistolet avec bras et gants tactiques modulaires, version 5.3 et suivantes |

Le pack Tactical Shooter Pack de KINEMATION (pistolet, fusil d'assaut, fusil à pompe, fusil de précision, squelette Epic) est une autre piste.

## 2. Kit modulaire de bâtiments (confirmé en phase 3)

Les bâtiments de la carte R4 sont générés par script. La phase 3 du lot leur a ajouté des pièces modélisées (fenêtres à croisillons avec des restes de vitrage, encadrements de portes, corniches, bandes d'angle chanfreinées, nervures, descentes d'eau, poutres de plafond). Les captures de fin de phase montrent des bâtiments plus crédibles, mais leurs murs restent des plans lisses et leurs volumes des boîtes à toit plat. Les bâtiments du pack Quarry déjà présent sont des hangars en planches et en tôle dont les ouvertures ne correspondent pas aux bâtiments de jeu validés, ils restent en décor de fond. Un kit modulaire est donc le second achat le plus utile, juste après les armes.

| Critère | Valeur attendue |
|---|---|
| Thème | Avant-poste, site industriel ou bourg sec. Béton, parpaing, enduit, tôle |
| Construction | Modulaire, murs avec épaisseur, encadrements de portes et de fenêtres, toitures, acrotères, escaliers. Intérieurs praticables |
| Grille | 100, 200 ou 400 cm si possible, la carte est construite sur des murs de 4 m de haut par étage |
| Rendu | Compatible Nanite et Lumen, textures 2K ou 4K |
| Poids | Moins de 6 Go installé |
| Licence | Licence Fab standard |

Recherches utiles. `modular military base`, `modular middle east buildings`, `modular industrial buildings`, `outpost environment modular`. Fiches repérées, à vérifier. `fab.com/listings/1f78efb0-1deb-441d-9c35-f8e7f9ad7284` et `fab.com/listings/6465a5cb-b66c-4f24-bc35-7634cfe874d8` (kits d'architecture du Moyen-Orient), `fab.com/listings/61202d6c-1bc2-4e5d-b2d5-d005ea8b7c67` (bâtiments de base militaire).

## 3. Bras et gants

| Critère | Valeur attendue |
|---|---|
| Format | Projet Unreal 5.x, ou FBX avec textures |
| Squelette | Bras skinnés sur les os du mannequin UE5 (clavicule, bras, avant-bras, main et tous les doigts aux noms standards). Les animations du projet se jouent alors sans conversion |
| Style | Gants tactiques sobres, unis (noir, gris, sable ou vert olive), manches de treillis. Pas de motif à grosses taches |
| Triangles | 10 000 à 30 000 pour la paire de bras |
| Textures | PBR 2K ou 4K, tissu et cuir lisibles de près |
| Modularité | Gants et manches séparés, plusieurs teintes, un plus |
| Licence | Licence Fab standard |

Recherches utiles. `fps arms`, `first person arms gloves`, `tactical gloves arms rigged`, `modular fps arms`. Fiches repérées, à vérifier. `fab.com/listings/1ae7dcc1-2e85-4967-8673-3030bb7a59d4` (bras et gants militaires sur le squelette Unreal standard), la série Modular FPS Arms Pack de Davlet.

## 4. Animations d'arme en vue subjective

À récupérer seulement si les armes choisies arrivent sans animations de bras.

| Critère | Valeur attendue |
|---|---|
| Squelette | Mannequin UE5, ou UE4 convertible |
| Contenu par famille d'arme | Repos, marche, sprint, visée, tir, rechargement tactique et à vide, sortie, rangement |
| Familles | Fusil d'assaut, pistolet, pistolet-mitrailleur, fusil de précision à verrou |
| Cadence | 30 ou 60 images par seconde |
| Licence | Licence Fab standard |

Recherches utiles. `fps animation pack`, `first person animations rifle pistol`, `fps arms animation bundle`.

## 5. Véhicules modernes

| Critère | Valeur attendue |
|---|---|
| Types | Pick-up, 4x4 militaire, camion de transport, une épave ou une version endommagée |
| Usage | Décor fixe, la conduite n'est pas nécessaire |
| Triangles | 50 000 à 150 000 avec niveaux de détail, ou maillage Nanite |
| Textures | PBR 2K ou 4K, peinture sable ou verte, poussière |
| Intérieur | Visible à travers les vitres |
| Licence | Licence Fab standard |

Recherches utiles. `military vehicle`, `pickup truck game ready`, `humvee`, `military truck static`, `wrecked vehicle`. Le contenu d'exemple d'Epic contient aussi des véhicules civils réutilisables (City Sample Vehicles), lourds mais de bonne qualité.

## 6. Végétation sèche

| Critère | Valeur attendue |
|---|---|
| Types | Touffes d'herbe sèche, buissons morts, arbustes épineux, un ou deux arbres secs |
| Format | Projet Unreal 5.x, feuillage avec niveaux de détail ou Nanite |
| Textures | 2K, avec masque d'opacité |
| Vent | Animation de vent dans le matériau, un plus |
| Licence | Licence Fab standard, les plantes Megascans de Quixel conviennent |

Recherches utiles. `dry grass megascans`, `dead bush`, `desert shrub`, `dry vegetation pack`, `tumbleweed`.

## 7. Voix d'annonceur

| Critère | Valeur attendue |
|---|---|
| Langue | Anglais militaire, ou français si un pack existe |
| Phrases | Début de partie, victoire, défaite, temps restant, série d'éliminations, drone en ligne, frappe aérienne en approche, drapeau capturé, drapeau perdu, pour les drapeaux A, B et C |
| Format | WAV 44,1 ou 48 kHz, une phrase par fichier |
| Licence | Usage commercial. Les fichiers sont analysés sur ce PC et jamais envoyés à un service en ligne |

Recherches utiles. `fps announcer voice pack`, `military announcer voice`, `multiplayer announcer`.

Depuis la phase 5 du Lot 21, une voix de synthèse provisoire tient cette place. Les 20 répliques attendues et le nom de leurs fichiers sont dans `Docs/Domination.md`. Un pack en français est préférable, l'interface du jeu étant en français.

## 8. Ciel photographique (facultatif)

Une image HDRI de ciel de fin d'après-midi, voilé de poussière, soleil bas. 8K au moins pour le ciel, format HDR ou EXR, licence libre d'usage commercial. Sans elle, le lot utilise les nuages volumétriques du moteur réglés pour le même ciel.
