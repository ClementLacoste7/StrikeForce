# PROJECT_RULES.md — Strike Force

## 1. Présentation du projet

**Strike Force** est un FPS militaire moderne développé avec Unreal Engine 5.6.1.

L'objectif est de créer un jeu de tir à la première personne avec une identité visuelle réaliste et cinématographique, un gameplay nerveux et des sensations de tir particulièrement soignées.

Le projet est développé progressivement, en solo, avec l'aide de Claude Code.

### Vision du jeu

- FPS militaire contemporain.
- Combats en équipes de 5 contre 5.
- Cartes compactes favorisant les affrontements rapprochés et à moyenne distance.
- Équilibre entre dynamisme arcade et réalisme.
- Bots pour commencer, avec une architecture préparant une éventuelle évolution multijoueur.
- Version PC envisagée pour Steam.
- Modèle économique envisagé : free-to-play.

## 2. Configuration technique

- Moteur : Unreal Engine 5.6.1.
- Langages : C++ et Blueprints.
- IDE : Visual Studio 2022.
- Éditeur de code : Visual Studio Code.
- Assistant de développement : Claude Code.
- Modélisation : Blender.
- Versionnement : Git et Git LFS.
- Plateforme cible initiale : Windows PC.

### Configuration matérielle de développement

- CPU : Intel Core i7-14700F.
- GPU : NVIDIA RTX 4060 8 Go.
- RAM : 16 Go DDR4.
- Résolution cible : 1920 × 1080.
- Fréquence cible : 60 FPS.

Le projet doit rester raisonnablement optimisé pour cette configuration. Ne pas supposer que des ressources très lourdes peuvent être utilisées sans conséquence.

## 3. Direction artistique

L'identité visuelle recherchée est celle d'un FPS militaire moderne, immersif et crédible.

Principes :
- Environnements détaillés, mais lisibles en combat.
- Éclairage cinématographique maîtrisé.
- Matériaux réalistes.
- Effets de particules et de fumée utilisés avec modération.
- Animations fluides et crédibles.
- Interface moderne, sobre et professionnelle.
- Attention particulière aux sons des armes, aux impacts et à l'ambiance.

Éviter les environnements génériques, les effets excessifs et les interfaces surchargées.

## 4. Gameplay

Le gameplay doit privilégier :
- Une prise en main accessible.
- Des déplacements fluides.
- Des armes avec une identité propre.
- Un recul perceptible et maîtrisable.
- Des impacts convaincants.
- Des animations de rechargement et de manipulation crédibles.
- Une bonne lisibilité des affrontements.

Le ressenti des armes est une priorité majeure du projet.

Ne pas ajouter de systèmes complexes avant d'avoir un prototype de tir satisfaisant.

## 5. Première carte

La première carte prototype est un entrepôt industriel.

Elle doit comporter trois axes principaux :

- **Voie gauche :** combats rapprochés, couvertures et espaces étroits.
- **Voie centrale :** affrontements à moyenne distance, visibilité plus importante.
- **Voie droite :** passerelles, couloirs et possibilités de contournement.

L'objectif est de créer une carte compacte, équilibrée et facile à tester avec des bots.

## 6. Architecture et bonnes pratiques

- Utiliser C++ pour les systèmes structurants et la logique centrale.
- Utiliser les Blueprints pour l'assemblage, les réglages et les éléments de gameplay adaptés.
- Privilégier les systèmes natifs d'Unreal Engine lorsqu'ils répondent déjà au besoin.
- Utiliser Enhanced Input pour les contrôles.
- Garder les différentes fonctionnalités indépendantes autant que possible.
- Préparer les systèmes importants à une future utilisation multijoueur.
- Éviter les dépendances inutiles entre les classes.
- Respecter les conventions de nommage Unreal Engine.
- Ne pas créer de systèmes complexes sans besoin concret.

Ne pas réécrire un système Unreal existant sans raison technique valable.

## 7. Règles de travail pour Claude Code

### Avant toute modification

1. Examiner les fichiers concernés.
2. Comprendre l'architecture déjà présente.
3. Identifier les dépendances et les éventuelles conséquences.
4. Proposer une approche simple avant une modification importante.

### Pendant le développement

- Travailler progressivement, fonctionnalité par fonctionnalité.
- Privilégier du code lisible et maintenable.
- Éviter les solutions inutilement complexes.
- Ne pas dupliquer des fonctionnalités existantes.
- Ne pas supprimer ou remplacer des ressources Unreal sans justification.
- Ne jamais modifier des fichiers générés inutilement.
- Ne pas inventer de classes, fonctions ou API Unreal sans vérifier leur existence.
- Commenter le code lorsque cela apporte une réelle valeur.
- Expliquer les modifications importantes en français.

### Après chaque modification

- Vérifier la cohérence du code.
- Compiler lorsque cela est pertinent.
- Signaler les erreurs et avertissements.
- Indiquer précisément les vérifications à effectuer dans Unreal Editor.
- Ne jamais prétendre qu'une fonctionnalité fonctionne si elle n'a pas été testée.

### Protection du projet

- Ne jamais supprimer des dossiers ou ressources sans autorisation.
- Ne jamais lancer de commande destructive sans expliquer son effet et obtenir l'accord.
- Ne jamais modifier les paramètres Git ou les fichiers de configuration importants sans justification.
- Préserver les ressources `.uasset` et `.umap`.
- Ne pas toucher aux dossiers `Binaries`, `Intermediate`, `Saved` ou `DerivedDataCache` sauf nécessité technique précise.
- Ne jamais effectuer de commit Git sans demande explicite.

## 8. Gestion des performances

Toujours prendre en compte la configuration matérielle de développement.

- Éviter les textures inutilement volumineuses.
- Contrôler le nombre de lumières dynamiques.
- Utiliser les effets visuels avec modération.
- Surveiller l'utilisation de la mémoire vidéo.
- Éviter les systèmes coûteux lorsqu'une alternative plus légère existe.
- Tester régulièrement les performances dans les conditions réelles de jeu.

La qualité visuelle doit être élevée sans sacrifier la fluidité.

## 9. Méthode de développement

Le projet doit avancer par étapes validées.

Ordre général envisagé :

1. Stabilisation du projet Unreal et de son architecture.
2. Prototype de déplacement et de caméra.
3. Système de tir et première arme.
4. Sensations de tir : recul, impacts, sons et animations.
5. Première carte industrielle.
6. Bots et comportement des adversaires.
7. Système de manches et équipes 5 contre 5.
8. Interface et menu principal.
9. Optimisation et amélioration visuelle.
10. Étude de la préparation multijoueur.

Cet ordre est indicatif. Ne pas développer les étapes suivantes tant que les fondations nécessaires ne sont pas suffisamment stables.

## 10. Communication

L'utilisateur est encore débutant sur Unreal Engine, mais possède des connaissances en programmation.

Claude Code doit :
- Expliquer les notions Unreal importantes simplement.
- Donner des instructions précises pour les manipulations dans l'éditeur.
- Éviter de supposer que l'utilisateur connaît les menus ou les outils.
- Distinguer clairement ce qui est automatisable par le code et ce qui nécessite une intervention dans Unreal Editor.
- Avancer étape par étape.
- Ne pas multiplier les changements simultanément.

**Principe fondamental : construire un FPS solide, propre et jouable avant de chercher à multiplier les fonctionnalités.**