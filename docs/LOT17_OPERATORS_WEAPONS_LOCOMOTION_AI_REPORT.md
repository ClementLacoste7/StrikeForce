# Lot 17 — Opérateurs, armes AK, locomotion ALS et IA tactique

> Ce rapport a été rédigé pendant le Lot 18. Au Lot 17, la série de tests finale avait été interrompue par le système, faute de mémoire, avant le rapport. Ses tests ont été rejoués pendant la campagne du Lot 18, sur la version R3 de Quarry Outpost et sur Industrial. Leurs résultats sont dans `Docs/LOT18_FINAL_REPORT.md`, section 9 : les numéros `17.x` désignent les tests du Lot 17.

Aucun commit n'a été créé et rien n'a été poussé.

## 1. Ce qui a été fait

### Opérateurs (skins)

- **6 skins jouables** :
  - SWAT et FSB : modèles fournis dans `ArtDirection`, préparés dans Blender ;
  - 4 variantes du personnage Quantum, déjà présent dans le projet et non réimporté : Contractor, Recon, Urban, Light.
- **Principe** :
  - le mannequin d'origine, caché, reste animé (zones de tir, sockets d'armes) ;
  - chaque skin est un mesh enfant qui le suit par retargeting à l'exécution (`RetargetPoseFromMesh`, IK Retargeters `RTG_SF_Manny_To_*`).
- **Écran OPÉRATEUR** dans le menu principal :
  - aperçu 3D réel, rendu en studio ;
  - boutons précédent, suivant et confirmer.

  Le choix est sauvegardé dans le profil (`SF_Profile`).
- **Bots** : skins variés, avec des brassards d'équipe bleus (alliés) ou rouges (ennemis).
- **Bras à la première personne** : teintés aux couleurs de la tenue choisie.

### Armes AK47 et AKS

- Blueprints `BP_ShooterWeapon_AK47` et `BP_ShooterWeapon_AKS`. Ils ont leurs propres dégâts, cadence, recul et sons de tir. Voir `Docs/WeaponSystem.md`, section 12.
- **Choix d'arme dans la classe**, gardé après la mort et dans le profil :
  - Assaut : fusil ou AK47 ;
  - Éclaireur : SMG ou AKS.
- **Sons** :
  - tirs de l'AK47 (un seul coup extrait de la rafale du fichier source) et de l'AKS ;
  - nouveau tir du SR96, qui garde ses autres sons.

### Locomotion

- **Accroupi** : touche C, ou clic du stick droit à la manette.
- **Franchissement** (`UShooterTraversalComponent`) :
  - vault : jusqu'à 1,25 m de haut ;
  - mantle : jusqu'à 1,45 m ;
  - escalade : jusqu'à 2,35 m.

  Animations Advanced Locomotion System V4, migrées depuis une copie de travail sur D: (le projet source n'a pas été touché) et retargetées.
- **Couche d'animation troisième personne** : `UShooterTPTraversalAnimInstance`.

### IA

- **Cerveau tactique** :
  - perception progressive (vue, ouïe, mémoire) ;
  - intentions : engager, contourner, se repositionner, se couvrir, soutenir, enquêter ;
  - rôles selon la classe.
- **Difficulté ÉLITE.**
- **Spawns dynamiques** : 28 points générés sur la navigation et notés selon leur sécurité.
- **Documentation** : `Docs/AI.md` (Lot 18).

## 2. Testé au Lot 17, avant l'interruption

- **Menu** : 19 contrôles sur 19.
- **Skins** : 6 skins actifs sur les bots, brassards.
- **AK47 et AKS** :
  - tir, recul, rechargement, son de tir propre à chaque arme ;
  - AK47 : 34 dégâts au corps.
- **SR96** : nouveau son de tir.
- **Changement de classe après la mort** : il fonctionne.
- **Spawn dynamique** : 28 points générés sur R2.

## 3. Défauts trouvés et corrigés au Lot 18

- **AK47 et AKS gris** : leurs meshes avaient perdu leurs matériaux au réimport (correction d'échelle). C'est corrigé.
- **Visée de l'AK47** : la ligne de mire était décalée de 1,3 cm et des faces étaient tranchées par le plan de coupe proche. C'est corrigé.
- **Visée de l'AKS** : les points de mire étaient recalés au millimètre près. C'est corrigé.

Détails : `Docs/LOT18_FINAL_REPORT.md`.
