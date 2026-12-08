# Audio — Strike Force (Lots 9 et 10)

Ce document décrit le son du jeu : son architecture, la provenance et la licence des sons, le catalogue des sons intégrés, les réglages du mix, les outils pour tout regénérer et les limites connues. Le Lot 10 a ajouté le son de glissade et refait la cadence des pas du joueur (section 9 ter) ; le Lot 10.1 a séparé la cadence des sons de pas de celle des bras (section 9 quater).

> **Important.** Les sons ont été choisis et réglés à partir de **mesures** (niveaux, crêtes, spectre, durée, enregistrement de la sortie réelle du jeu) et des noms des fichiers. Aucun n'a été **écouté** pendant les Lots 9 et 10, glissade comprise. La qualité perçue reste à valider à l'oreille (sections 9 et 9 ter).

## 1. Architecture

```
GameUserSettings.ini (MasterVolume, EffectsVolume, AmbienceVolume, MusicVolume)
        │  UStrikeForceUserSettings : aperçu, APPLIQUER, ANNULER (Lot 7.1)
        ▼
UStrikeForceAudioSubsystem (GameInstance)
        │  ─ mix SM_SF_Settings poussé une fois par carte ; volume de chaque classe
        │  ─ limiteur SFX_SF_MasterLimiter sur la sortie principale (ajouté une seule fois)
        │  ─ PlayInterfaceSound : sons d'interface, non spatialisés
        ▼
SC_SF_Master ─┬─ SC_SF_Effects ─┬─ SC_SF_Weapons   (tirs, rechargements, douilles)
              │                 ├─ SC_SF_Impacts   (impacts de balles)
              │                 ├─ SC_SF_Footsteps (pas, saut, réception)
              │                 └─ SC_SF_UI        (interface ; jouée aussi en pause)
              ├─ SC_SF_Ambience (lits, émetteurs, événements de la carte)
              └─ SC_SF_Music    (vide pour l'instant)
```

| Fichier | Rôle |
|---|---|
| `Source/StrikeForce/Audio/StrikeForceAudioSettings.h` | **Project Settings > Game > Strike Force Audio** : mix, limiteur, classes, sons d'interface |
| `Source/StrikeForce/Audio/StrikeForceAudioSubsystem.h/.cpp` | Applique les volumes au mix, ajoute le limiteur, joue les sons d'interface |
| `Source/StrikeForce/Audio/StrikeForceFootstepComponent.h/.cpp` | Pas selon la surface (matériau physique), saut et réception. Depuis le Lot 10 : cadence des pas du joueur (`Footsteps\|Cadence`) et son de glissade |
| `Source/StrikeForce/Audio/AnimNotify_StrikeForceFootstep.h/.cpp` | Notify placé sur les animations de marche et de course (pied gauche ou droit) |
| `Source/StrikeForce/Audio/StrikeForceAudioEditorLibrary.h/.cpp` | Construction des Sound Cues depuis Python (outil d'éditeur) |
| `Source/StrikeForce/Audio/StrikeForceAudioTestLibrary.h/.cpp` | Tests : enregistrement de la sortie du jeu, comptage des sons actifs, journal des sons démarrés, muet de débogage (section 9 bis) |
| `Content/Audio/{Weapons, Footsteps, Impacts, Ambience, UI, Mixes, Attenuation}` | Cues `SCUE_*`, ondes `Waves/SW_*`, classes, mix, limiteur, atténuations, concurrences |

`Config/DefaultEngine.ini` fait de `SC_SF_Effects` la classe par défaut : un son sans classe suit donc le volume **Effets**.

## 2. Événements de gameplay connectés

| Événement | Son | Déclencheur |
|---|---|---|
| Tir du joueur | `SCUE_Rifle_Fire_FP`, `SCUE_Pistol_Fire_FP` (stéréo, non spatialisé) | `AShooterWeapon` : `Fire Sound First Person`, joué **à la place** de `Fire Sound` |
| Tir d'un bot | `SCUE_Rifle_Fire_3P`, `SCUE_Pistol_Fire_3P` (mono, spatialisé, couches proche / lointain / très lointain) | `Fire Sound`, atténuation `ATT_SF_Gunshot`, concurrence `CON_SF_GunshotOthers` |
| Tir à vide | `SCUE_Rifle_DryFire`, `SCUE_Pistol_DryFire` | `Empty Sound` |
| Rechargement fusil | `MagOut` 17 %, `MagIn` 60 %, `Bolt` 72 % du rechargement | `Reload Sounds` de `BP_ShooterWeapon_Rifle` |
| Rechargement pistolet | `MagOut` 10,5 %, `MagDrop` 40 %, `MagIn` 57 %, `Slap` 59,5 % (calés sur l'animation du Lot 8.2) | `Reload Sounds` de `BP_ShooterWeapon_Pistol` |
| Changement d'arme | `SCUE_Weapon_Equip` | `Equip Sound` |
| Douille au sol | `SCUE_Shell_Floor` (béton), `SCUE_Shell_Metal` (métal) | `AShooterShellCasing` : une seule trace, son joué au temps de chute |
| Impact de balle | `SCUE_Impact_Concrete`, `_Metal`, `_Wood`, `_Body` | `AShooterProjectile`, selon le matériau physique |
| Pas | `SCUE_Step_Concrete`, `_Metal`, `_Wood`, selon la surface. Aucun bruit d'équipement depuis le Lot 9.2 | Bots : notifies des animations ; joueur : horloge de pas sonore des bras FPS (`ShooterFPArmsAnimInstance`), à la cadence du Lot 10.1 |
| Glissade (Lot 10) | `SCUE_Slide_Concrete`, `SCUE_Slide_Metal` selon la surface ; le bois et les autres surfaces jouent le béton | `AShooterCharacter` au début de la glissade, via `UStrikeForceFootstepComponent::PlaySlideStart` : un seul son, attaché au personnage. Fondu de sortie de 0,15 s à la fin de la glissade |
| Saut, réception | `SCUE_Jump`, `SCUE_Land` | `UStrikeForceFootstepComponent` (mode de déplacement, `Landed`) |
| Interface | `SCUE_UI_Navigate`, `Select`, `Confirm`, `Cancel`, `Apply` | Survol et clic des boutons (`ShooterUIStyle`) |
| Fin de manche | `SCUE_UI_Victory`, `Defeat`, `Draw` | Écran de fin de manche |
| Ambiance | lits, émetteurs, événements espacés | Acteurs `AmbientSound` de `Industrial` (dossier `06_Audio`, tag `SF_Audio`) |

Aucun son n'est déclenché deux fois : les animations `MM_*` de rechargement, de tir et de tir à vide ne contiennent aucun notify sonore, et le pas du joueur local ne vient que des bras FPS (le notify du corps est ignoré pour lui). Un anti-rebond, qui dépend de la vitesse, empêche aussi deux pas trop rapprochés.

**Surfaces.** `SurfaceType1` béton, `SurfaceType2` métal, `SurfaceType3` bois. Tout autre matériau joue le béton.

## 3. Ambiance de la carte Industrial

| Voie | Lit (non spatialisé, boîte) | Émetteurs (spatialisés) | Événements espacés |
|---|---|---|---|
| A (gauche) | vent creux extérieur, ton de pièce dans les bureaux | 2 groupes électrogènes diesel | conteneurs traînés (30 à 70 s), porte métallique des bureaux (40 à 90 s) |
| B (centre) | ton de pièce d'usine (machines, ventilation) | bourdonnement électrique de la machine | coups métalliques en hauteur (14 à 35 s), pont roulant (50 à 110 s) |
| C (droite) | vent fort sur tôle | 2 pompes des cuves (bourdonnement) | coups métalliques sur les passerelles |

Placement : `Tools/MapBuilders/place_industrial_audio.py` (relançable, ne remplace que les acteurs `SF_Audio`).

## 4. Mix

| Réglage | Valeur |
|---|---|
| Limiteur de sécurité | −1,5 dBFS, anticipation 3 ms, sur la sortie principale |
| Tirs du joueur | gain 0,5 (−6 dB) : leurs quatre couches additionnées dépassaient la pleine échelle |
| Impacts | gain 0,6 (−4,4 dB) |
| Pas | normalisés, gain 1,0 ; réception 0,7 ; pas du joueur à 0,8 |
| Lits d'ambiance | préparés à −26 dBFS RMS, puis 0,3 à 0,45 dans la carte |
| Sons Lyra | niveaux d'origine conservés (−2 dB après le filtre passe-haut), sauf les pas |

| Atténuation | Rayon plein (cm) | Distance de chute (cm) | Usage |
|---|---|---|---|
| `ATT_SF_Gunshot` | 400 | 7000 | tirs des bots |
| `ATT_SF_Impact` | 150 | 3500 | impacts |
| `ATT_SF_Footsteps` | 200 | 2400 | pas, saut, réception |
| `ATT_SF_Foley` | 100 | 1500 | rechargements, douilles, tir à vide |
| `ATT_SF_AmbienceEmitter` | 250 | 2800 | émetteurs et événements d'ambiance |

| Concurrence | Voix max | Quand c'est plein |
|---|---|---|
| `CON_SF_GunshotOthers` | 6 | coupe le plus lointain puis le plus ancien ; chaque tir simultané ×0,85 |
| `CON_SF_GunshotOwn` | 4 | coupe le plus ancien |
| `CON_SF_Impacts` | 10 | plus lointain puis plus ancien |
| `CON_SF_Footsteps` | 8 | plus lointain puis plus ancien |
| `CON_SF_Shells` | 6 | plus ancien |
| `CON_SF_Foley` | 8 | plus ancien |

Toutes utilisent la courbe de chute naturelle et un filtre passe-bas avec la distance.

**Réglages du joueur.** Onglet **AUDIO** des paramètres : Général, Effets, Ambiance, Musique (0 à 100 %). Le curseur s'entend tout de suite (aperçu). **APPLIQUER** enregistre dans `GameUserSettings.ini`, **ANNULER** revient aux valeurs enregistrées. Disponible depuis le menu principal et le menu pause.

## 5. Provenance et licences

Les sources brutes ne sont **jamais** dans le dépôt Git. Seuls les assets importés, préparés et intégrés au jeu (`Content/Audio`, environ 39 Mo) y sont.

### Lyra Starter Game (Epic Games)

- **Origine :** projet Lyra (Fab / Epic Games Launcher), copie locale `D:\StrikeForce_Storage\AssetSources\Sources_Audio\Lyra_Audio_Source` (SSD externe Samsung T7 depuis le 2026-11-05 ; avant : `C:\Dev\Projects\AudioSources\Lyra_Audio_Source`), ouverte en lecture seule avec UE 5.6.
- **Licence :** contenu réservé à Unreal Engine (CLUF Unreal Engine / licence Fab « UE-Only »). Ce contenu ne peut être utilisé que dans un produit fait avec Unreal Engine, ici Strike Force. Il ne doit **pas** être redistribué seul, ni sous forme de bibliothèque sonore indépendante.
- **Inventaire :** 832 ondes sonores dans le projet. **186** ont été exportées en WAV hors du dépôt. **172** sont utilisées. 14 exportées ne servent pas :
  - `Lyra_UI_SubMenu_Back` et `Weapons_Pistol_Slide_01` ;
  - depuis le Lot 9.2, les 9 `Lyra_FoleyStep` (bruit d'équipement retiré) ;
  - depuis le Lot 10, `Movement_Foley-Loop_01`, `Lyra_FoleyLoop_01` et `Movement_Foley-Step_01`. Ces candidats pour la glissade ont été écartés : ce sont des bruits d'équipement de la même famille que celui retiré au Lot 9.2.
- **Familles :** tirs du fusil (`Rifle2`, `Rifle`) et du pistolet (punch, mécanique, corps intérieur, sweetener, distant, très lointain), chargeurs, culasse, tirs à vide, changement d'arme, pas, réception, impacts (plâtre, débris, balles, corps), interface, fins de manche, tons de pièce.

### Sonniss — GDC 2026 Game Audio Bundle

- **Origine :** 5 archives `Sonniss.com-GDC2026-GameAudioBundle1of5.zip` à `5of5.zip` (7,47 Go compressés), téléchargées par l'utilisateur, conservées **hors du dépôt**.
- **Licence :** licence Sonniss GDC v2.0 (fournie dans les archives). Elle autorise un usage commercial, sans redevance et sans attribution obligatoire, dans des œuvres comme un jeu. Elle interdit :
  - de redistribuer ou de revendre les sons seuls ;
  - de les publier comme bibliothèque sonore ;
  - de les utiliser pour entraîner ou améliorer une IA ou un modèle d'apprentissage.
- **Règles du projet :** aucun fichier Sonniss n'a été envoyé à un service externe. L'analyse a été faite localement, avec Python, numpy et scipy.
- **Inventaire :** 362 fichiers, dont 347 WAV (8,0 Go décompressés). **30** ont été extraits hors du dépôt. **25** sont utilisés, dont 3 nouveaux au Lot 10 pour la glissade (le frottement de métal servait déjà) ; 5 ont été écartés, dont 2 candidats de glissade (voir le catalogue).
- **Éditeurs des sons retenus :** 344 Audio, Epic Stock Media, InMotionAudio, The Noisery, Jake Fielding, Victor Ermakov, Cinematic Sound Design, Sonic Bat, SoundBits.

### Sons synthétisés du Lot 5

Les sons synthétisés (`Content/Weapons/Shared/Audio`, `Tools/Audio/synth_weapon_foley.py`) ne sont plus utilisés par les deux armes. Ils restent les valeurs par défaut du C++ de `AShooterWeapon`, pour une arme sans sons propres. Ils n'ont pas été supprimés.

## 6. Catalogue des sons intégrés

`Lyra` : onde exportée de Lyra. `SON` : extrait d'un fichier Sonniss (nom d'origine dans le catalogue CSV, section 8).

| Cue | Couches (sources) |
|---|---|
| `SCUE_Rifle_Fire_FP` | Lyra `Weapons_Rifle2_Punch` ×13, `Mech` ×13, `Noise-Interior-Close` ×8, `Sweetener` ×4 |
| `SCUE_Rifle_Fire_3P` | Lyra `Rifle2_Punch` et `Noise-Interior-Close` (proche), `Rifle2_Noise-Interior-Distant` ×12, `Rifle_Punch-Distant` ×8, `Rifle_Punch-Far` ×8 (mono) |
| `SCUE_Rifle_MagOut`, `MagIn`, `Bolt` | Lyra `Weapons_Rifle_ClipOut_01`, `ClipIn_01`, `Bolt_01` |
| `SCUE_Rifle_DryFire` | Lyra `Weapons_Rifle_DryFire_01`, `sfx_Weapon_AutoRifle_DryClick` ×4 |
| `SCUE_Pistol_Fire_FP` | Lyra `Weapons_Pistol_Punch-Close` ×4, `Sweetener` ×4, `Mech` ×3, `Noise-Interior-Close` ×7 |
| `SCUE_Pistol_Fire_3P` | Lyra `Pistol_Punch-Close`, `Noise-Interior-Close`, `Noise-Interior-Distant` ×5, `Punch-Distant` ×4, `Punch-Far` ×5 (mono) |
| `SCUE_Pistol_MagOut`, `MagIn` | Lyra `Weapons_Pistol_ClipOut_01`, `ClipIn_01` |
| `SCUE_Pistol_MagDrop` | SON `GOREMisc_Concrete_MetalPipe02` (InMotionAudio, Sinister Textures 5), aigu et bas |
| `SCUE_Pistol_Slap` | SON `MECHLtch_Click Deep Mechanism Latch … Thunk 02` (Epic Stock Media) |
| `SCUE_Pistol_DryFire` | Lyra `Weapons_Pistol_DryFire_01`, `sfx_Weapon_Pistol_DryClick_nl` ×5 |
| `SCUE_Weapon_Equip` | Lyra `Lyra_WeaponSwap` ×3 |
| `SCUE_Shell_Floor`, `SCUE_Shell_Metal` | SON `METLTonl_Item Spring Wire Impact … Tap` (Epic Stock Media), 6 tranches, hauteurs différentes |
| `SCUE_Step_Concrete` | Lyra `Lyra_Plyr_Foot_L/R` ×12 |
| `SCUE_Step_Metal` | Lyra pas + SON `METLImpt_Metal Old File Impact Tap` et `MetalPipe02` (12 %) |
| `SCUE_Step_Wood` | Lyra pas (plus graves) + SON `WEAPBlnt_Spear And Stick Impact, Wooden` (344 Audio), 6 tranches (15 %) |
| `SCUE_Jump` | SON `FOLYClth_ClothMovement24/29`, `SinglePats04` (InMotionAudio, Foley T-Shirt) |
| `SCUE_Land` | Lyra `Lyra_Plyr_Land_Generic` ×4 |
| `SCUE_Slide_Concrete` (Lot 10) | SON `CLOTHFlp_… Canvas Bag Slide Light 02` (Epic Stock Media, tissu, 0,7) + `OBJLug_CaseDown_Concrete12` (InMotionAudio, contact au sol, 0,4) + `VEHSkid_Tire Skids on Gravel 15 06` (SoundBits, 0,85 s filtrées à 5 kHz, frottement, 0,45) |
| `SCUE_Slide_Metal` (Lot 10) | Mêmes tissu (0,7), contact (0,25) et frottement (0,35) + SON `METLFric_Large Metal Box, Drag` (344 Audio, grondement du métal, 0,45) + une touche de `SON_MetalPing` (0,12) |
| `SCUE_Impact_Concrete` | Lyra `Lyra_ImpactPlaster` ×10, `ImpactPlasterDebris` ×7, `SFX_BulletImpact` ×8 |
| `SCUE_Impact_Metal` | Lyra `SFX_BulletImpact` ×8 + SON `METLImpt … Tire Iron`, `MetalPipe02` |
| `SCUE_Impact_Wood` | SON `WEAPBlnt … Wooden`, 6 tranches + Lyra débris |
| `SCUE_Impact_Body` | Lyra `Lyra_Plyr_BulletImpact` ×6 |
| `SCUE_UI_Navigate` | Lyra `Lyra_UI_SubMenu_Highlight_01/02` |
| `SCUE_UI_Select` | SON `UIClick_UI Button Analog Vintage Double Click … 11` (Epic Stock Media) |
| `SCUE_UI_Confirm` | SON `MECHClik_USALightSwitch_On05` (InMotionAudio, USA Hotel) |
| `SCUE_UI_Cancel` | SON `Deny Muted` (Cinematic Sound Design, UI Interaction Elements) |
| `SCUE_UI_Apply` | SON `SBvr_Mode Select Wheel 006` (Sonic Bat, Vintage Radio) |
| `SCUE_UI_Victory`, `Defeat`, `Draw` | Lyra `Lyra_EndOfRound-Victory_01`, `-Defeat_01`, `_01` |
| `SCUE_Amb_Warehouse` | SON `AMBRoom_Factory Loop Heavy Machinery Tonal Roomtone` (Epic Stock Media), boucle |
| `SCUE_Amb_OutdoorA` | SON `WINDInt_ChimneyWind05` (InMotionAudio), 90 s en boucle |
| `SCUE_Amb_OutdoorC` | SON `WINDInt_Wind Strong Metal Rattle` (The Noisery, City Rain), boucle |
| `SCUE_Amb_Office` | Lyra `Lyra_RoomTone_02`, boucle |
| `SCUE_Amb_ElectricHum` | SON `MACHAppl_Deep Fridge Hum, Buzz, Electric Tone` (Jake Fielding), 90 s en boucle |
| `SCUE_Amb_Generator` | SON `BOATMotr_Diesel Engine Boat Idle` (Epic Stock Media), boucle |
| `SCUE_Evt_MetalBangs` | SON `METLImpt_Metal Bangs … Banging On Doors` (344 Audio), 8 tranches + `DSGNImpt_Metal Hit Thud` (The Noisery) |
| `SCUE_Evt_Crane` | SON `MACHInd_Crane Onboard Ride Squeaks Motors` (Victor Ermakov), 3 tranches de 10 s |
| `SCUE_Evt_MetalDrag` | SON `METLFric_Large Metal Box, Drag` (344 Audio), 4 tranches |
| `SCUE_Evt_MetalDoor` | SON `DOORMetl_StairWellDoor01` (InMotionAudio, USA Hotel) |

Chaque lecture tire une prise au hasard par couche, sans répétition immédiate, avec une légère variation de volume et de hauteur.

## 7. Préparation des sons

`Tools/Audio/prepare_sounds.py`, selon la table `Tools/Audio/sound_sources.py` :

- rééchantillonnage en 48 kHz, 16 bits ;
- mono pour tout son placé dans le monde, stéréo pour les tirs du joueur et l'interface ;
- filtre passe-haut à 25 Hz ;
- coupe des silences et fondus courts ;
- boucles sans raccord audible pour les lits d'ambiance (fondu enchaîné à puissance constante, vérifié par la mesure du raccord) ;
- découpe automatique des coups séparés d'un long enregistrement ;
- niveaux cibles par famille.

Un rapport détaille chaque fichier : crête, RMS, coupures, DC et raccord de boucle.

## 8. Regénérer

Les dossiers de travail sont hors du dépôt, par défaut `D:\StrikeForce_Storage\AssetSources\Sources_Audio\StrikeForce_AudioSources\` (SSD externe Samsung T7 depuis le 2026-11-05 ; avant : `%USERPROFILE%\Downloads\StrikeForce_AudioSources\`). La variable d'environnement `SF_AUDIO_SOURCES_ROOT` permet d'en changer :

| Dossier | Contenu |
|---|---|
| `Sonniss.com-GDC2026-GameAudioBundle*of5.zip` | Archives d'origine (ne pas déplacer dans le dépôt) |
| `Sonniss_2026\Extracted` | Les 25 fichiers Sonniss extraits |
| `Lyra_Export` | Les 183 ondes Lyra exportées (172 utilisées) |
| `Prepared` | Les fichiers préparés (48 kHz) importés dans Unreal |
| `Preecoute` | Sélection d'écoute (voir la section 9) |
| `Catalogue_Sonniss_GDC2026.csv` | Catalogue complet des archives |

Ordre, éditeur Unreal **fermé** pour les étapes 4 et 5 :

1. `UnrealEditor-Cmd.exe <Lyra>\Lyra.uproject -run=pythonscript -script="<StrikeForce>\Tools\Audio\export_lyra_waves.py" -unattended -nullrhi` exporte les ondes Lyra.
2. `python Tools/Audio/catalog_sonniss.py <dossier des zips> <catalogue.csv> --extract` catalogue les archives et extrait les fichiers utilisés.
3. `python Tools/Audio/prepare_sounds.py <dossier Prepared> --report rapport.txt` prépare les fichiers.
4. Avec `SF_AUDIO_SOURCE=<dossier Prepared>`, après compilation du C++, lancer `UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<StrikeForce>\Tools\AssetSetup\setup_audio.py"`. Le chemin du script doit être **absolu** : le commandlet ne trouve pas un chemin relatif (corrigé au Lot 10, l'ancienne version de ce document était fausse). Cette étape importe les ondes, crée les classes, le mix, le limiteur, les atténuations, les concurrences et les cues, et règle les armes et les projectiles.
   - Pour ne refaire que certaines cues (Lot 10), ajouter `SF_AUDIO_ONLY=<noms séparés par des virgules>`, par exemple `SCUE_Slide_Concrete,SCUE_Slide_Metal`. Seules ces cues et leurs ondes sont reconstruites ; notifies et réglages des armes ne sont pas touchés.
5. `place_industrial_audio.py` (voir l'en-tête du script) place l'ambiance de la carte.
6. Facultatif : `python Tools/Audio/render_preview.py <Prepared> <Preecoute> [<enregistrements>]`.

## 9. Tests effectués et écoute à faire

**Mesuré en jeu** (sortie réelle enregistrée, volumes à 100 %) :

| Scénario | Crête | RMS |
|---|---|---|
| Fusil coup par coup / rafale | −6,7 / −4,0 dBFS | −24 / −19 dBFS |
| Pistolet coup par coup | −3,8 dBFS | −24 dBFS |
| Rechargement fusil / pistolet | −5,2 / −10,1 dBFS | −31 / −33 dBFS |
| Impacts sur béton | −3,9 dBFS | −24 dBFS |
| Combat de bots (jusqu'à 6 tirs simultanés, 1 à 25 m) | −2,1 dBFS | −27 dBFS |
| Pas (marche, course, sprint, passerelle) | −19 à −14 dBFS | −37 à −33 dBFS |
| Lits d'ambiance des voies A, B, C | −28 à −18 dBFS | −40 à −35 dBFS |
| Interface | −13 à −12 dBFS | — |

Aucune coupure numérique. Les pas se déclenchent sur béton et sur métal, au rythme de 3, 6 et 8 pas en 1,6 s (marche, course, sprint) et jamais en l'air. Le réglage audio passe 8 vérifications sur 8, plus 3 sur 3 après un redémarrage. En jeu : 113 images/s en moyenne, sans avertissement audio dans le journal.

**Préécoute** : `D:\StrikeForce_Storage\AssetSources\Sources_Audio\StrikeForce_AudioSources\Preecoute\` (usage interne, ne pas redistribuer). Le fichier `INDEX.txt` liste tout. Contenu :

- `01_Armes` à `05_Interface` : chaque cue rendu hors moteur, 3 prises, et pour les tirs des bots, les versions proche, lointaine et très lointaine (sans l'atténuation de distance) ;
- `04_Ambiance` : les 20 premières secondes de chaque lit et chaque prise d'événement ;
- `06_EnJeu` : la sortie réelle du jeu enregistrée pendant les tests.

**À écouter en priorité**, car ces choix reposent sur les noms des fichiers et sur des mesures :

1. Le caractère des tirs : le fusil doit paraître puissant, le pistolet plus sec et compact.
2. La chute du chargeur (`MagDrop`, un tuyau métallique sur béton joué plus aigu) et la frappe (`Slap`).
3. Les douilles : des coups de fil métallique.
4. Les couches métal et bois des pas, qui sont des mélanges.
5. Les impacts sur le bois.
6. Les sons d'interface.
7. La propreté des boucles d'ambiance, sur une longue durée.
8. Le rendu des tirs de bots au-delà de 40 m : aucun n'a eu lieu à cette distance pendant les tests.

## 9 bis. Diagnostic d'un son entendu en jeu (Lot 9.1)

`UStrikeForceAudioTestLibrary` (utilisable depuis Python en `-game`) :

- `StartSoundLog`, puis `ReadSoundLog` à chaque image. La fonction liste chaque son qui démarre : cue, ondes choisies, acteur propriétaire, position, volume, classe. L'horloge est donnée par `GetSoundLogClock`.
- `SetDebugMuteSoundCue(Nom, true)` coupe temporairement tous les cues dont le nom contient `Nom`, pour les comparaisons A/B. `ClearDebugMutes` remet tout. Ces fonctions passent par le débogueur audio des builds de développement : rien n'est enregistré, aucun asset ni mix n'est modifié.

**Lot 9.1, bruit parasite en déplacement.**

- **Source :** `SCUE_Step_Gear`, qui joue les ondes Lyra `Lyra_FoleyStep_01` à `_09`. Ce sont des frottements d'équipement très aigus, avec 63 à 71 % de l'énergie au-dessus de 3 kHz, et longs de 0,43 à 0,58 s.
- **Déclencheur :** `UStrikeForceFootstepComponent::PlayStep`, à chaque pas des bras FPS.
- **Cause de la répétition :** l'ancien code le jouait sur **chaque** pas de sprint, soit environ 5,7 fois par seconde. Les sons se superposaient, puisque chacun dure plus longtemps que l'intervalle entre deux pas (0,16 s). En course, il partait sur 40 % des pas.
- **Correction du Lot 9.1 (remplacée par le Lot 9.2) :** l'équipement avait reçu son propre rythme. La probabilité dépendait de la vitesse, avec au moins 0,5 s entre deux sons. Les pas eux-mêmes n'avaient pas changé.

**Résultats mesurés, sur la même sonde avant et après :**

| Mesure | Avant | Après |
|---|---|---|
| Sprint | 39 sons d'équipement pour 42 pas | 13 pour 43 pas |
| Écart minimal entre deux sons d'équipement | 0,15 s | 0,51 s |
| Énergie au-dessus de 5 kHz en sprint | −46,7 dB | −54,7 dB (−65 dB sans équipement) |
| Pulsation aiguë au rythme des pas (autocorrélation) | 0,58 à 0,69 | 0,15 à 0,23 |

**Lot 9.2, bruit d'équipement supprimé.** Même espacé, il paraissait artificiel et répétitif. Il ne correspondait pas à la direction sonore du jeu.

- **Code :** `GearSound` est retiré de `UStrikeForceFootstepComponent`, avec ses probabilités, son intervalle et son volume. Aucun son n'accompagne plus les pas, ni pour le joueur, ni pour les bots, qui passent par le même composant.
- **Assets :** `SCUE_Step_Gear` et ses 9 ondes `SW_Lyra_FoleyStep_*` ont été supprimés de `Content/Audio/Footsteps`. Avant la suppression, l'Asset Registry a confirmé qu'aucune autre ressource ne les référençait. Les WAV d'origine restent dans `Lyra_Export` et `Prepared`, hors du dépôt.
- **Outils :** le cue est retiré de `setup_audio_sounds.py` et les ondes de `sound_sources.py`, pour qu'ils ne soient pas recréés.

**Résultats mesurés.** Le journal des sons n'a enregistré aucun son d'équipement, ni pour le joueur ni pour les bots :

- joueur : 13 scénarios (immobile, marche lente, course, sprint, arrêt brutal, et trois fois marche → course → sprint → arrêt) ;
- bots : 30 s de déplacements, environ 300 pas joués.

Les pas du joueur n'ont pas changé : 7 en 4 s de marche lente, 8 à 9 par segment de course ou de sprint, aucun à l'arrêt. Les vérifications générales du Lot 9 passent toujours, 4 sur 4 : béton, cadence, saut sans pas parasite, passerelle métallique.

## 9 ter. Lot 10 : cadence des pas et glissade

### Cadence des pas du joueur

Elle est réglée dans `UStrikeForceFootstepComponent`, catégorie **Footsteps > Cadence**, et appliquée par le cycle de pas des bras FPS (voir `Docs/FPAnimation.md`, section 4 quater). **Depuis le Lot 10.1, ces intervalles ne règlent plus que le cycle des bras ; les sons ont leur propre cadence (section 9 quater).**

| Vitesse | Réglage | Intervalle | Cible | Mesuré avant | Mesuré après |
|---|---|---|---|---|---|
| Marche, 300 cm/s | `Walk Step Interval` | 0,77 s | 1,30 pas/s | 2,53 | **1,29** |
| Course, 600 cm/s | `Run Step Interval` | 0,606 s | 1,65 pas/s | 3,79 | **1,64** |
| Sprint, 900 cm/s | `Sprint Step Interval` | 0,54 s | 1,85 pas/s | 5,72 | **1,84** |
| 60 cm/s (sous la marche) | `Slowest Step Interval` | 1,0 s | — | — | — |

- **Entre ces vitesses**, l'intervalle est interpolé. Sous 60 cm/s (`Min Step Speed`), aucun pas.
- **`Min Step Gap`** (0,2 s, le double pour le même pied) remplace les anciennes constantes. C'est seulement une garde contre un pas envoyé deux fois ou juste après une réception. Plus courte que tous les intervalles, elle ne retire jamais un vrai pas.
- **Régularité** : sur 10 s, l'écart minimal entre deux pas est presque égal à l'écart médian (0,764 / 0,771 s en marche, 0,533 / 0,540 s en sprint). Rien n'est retiré au hasard, et il n'y a ni pas en l'air ni pas à l'arrêt.
- **Saut et réception** : ils gardent leur propre couche de pied, au décollage et à l'atterrissage exactement.
- **Volume** : il n'a pas été baissé. Crête médiane d'un pas avant / après : −23,5 / −23,7 dBFS en marche, −19,7 / −19,7 en course, −17,3 / −17,3 en sprint. Seul le niveau moyen baisse, parce qu'il y a moins de pas.
- **Bots** : ils sont **inchangés**. Leurs pas suivent les notifies de leur animation visible : environ 3,4 pas/s à 600 cm/s (3,42, 3,34 et 3,37 pour les 3 bots, 45 s de jeu). Les ralentir sans ralentir leur animation désynchroniserait les pieds et les sons. Pour leur donner la cadence du joueur, il faudrait aussi ralentir leurs animations de course, donc changer leur allure visible.

### Glissade

- **Un seul son par glissade**, joué au départ et attaché au personnage. Il n'y a pas de boucle : chaque couche est un extrait unique de moins d'une seconde, avec son propre fondu. S'il dure encore à la fin de la glissade, un fondu de sortie de 0,15 s le termine.
- **Sources** : uniquement Sonniss (section 6). Les boucles de foley de Lyra ont été écartées : ce sont des bruits d'équipement, la famille supprimée au Lot 9.2. `SCUE_Step_Gear` n'a pas été réintroduit.
- **Surfaces** : béton et métal ont chacun leur cue. **Le bois joue le béton** : ni Lyra ni le bundle Sonniss n'ont de frottement ou de glissade sur bois exploitable. Un seul fichier « bois frotté » existe (`WOODFric_Wood Shaker…`, un shaker), non retenu.
- **Mesuré en jeu** (sortie enregistrée) : un seul déclenchement par glissade, sur béton comme sur métal, au fusil comme au pistolet. La crête est de −17 à −20 dBFS, du niveau des pas de course voisins, en une seule salve. Glissade sur bois : pas `SCUE_Step_Wood`, glissade `SCUE_Slide_Concrete`.
- **À écouter** : le son de glissade n'a **pas été écouté**. Les enregistrements sont dans le dossier de revue du Lot 10, `audio/glissade`.

## 9 quater. Lot 10.1 : cadence sonore des pas

Après avoir joué, le joueur a trouvé la cadence du Lot 10 trop lente pour les **sons** de pas. La cadence visuelle des bras, elle, est conservée.

### Deux cadences séparées

- **Cycle des bras** (Lot 10, inchangé) : `Walk / Run / Sprint / Slowest Step Interval`. Il règle la lecture des clips de marche et de course, et le mouvement de caméra du sprint.
- **Sons de pas** (Lot 10.1) : `Walk / Run / Sprint / Slowest Sound Step Rate`, en pas par seconde, dans `UStrikeForceFootstepComponent`, catégorie **Footsteps > Cadence**. La couche des bras compte ces pas sur sa propre horloge (`SoundStepPhase`). Celle-ci n'avance que lorsque le cycle des bras avance : au sol, en mouvement et hors glissade. Il n'y a donc toujours aucun pas à l'arrêt ni en l'air.

| Vitesse | Réglage | Valeur | Lot 10 mesuré | Lot 10.1 mesuré, en cercle | Lot 10.1 mesuré, en ligne droite |
|---|---|---|---|---|---|
| Marche, 300 cm/s | `Walk Sound Step Rate` | 1,9 pas/s | 1,28 | **1,88** (vitesse réelle 290) | — |
| Course, 600 cm/s | `Run Sound Step Rate` | 2,7 pas/s | 1,64 | **2,67** (587) | **2,69** |
| Sprint, 875 cm/s | `Sprint Sound Step Rate` | 3,8 pas/s | 1,84 (à 900) | **3,76** (858) | **3,81** |
| 60 cm/s | `Slowest Sound Step Rate` | 1,3 pas/s | — | — | — |

Sur le cercle de mesure, la vitesse moyenne est 2 à 3 % sous la vitesse nominale ; les cadences mesurées sont exactement celles que donnent ces vitesses réelles (1,875 / 2,666 / 3,740 attendus). Sur 10 s : 18 pas en marche (12 avant), 27 en course (17), 37 en sprint (18).

- **Volume** : inchangé. La crête médiane d'un pas avant / après vaut −23,4 / −23,9 dBFS en marche, −19,3 / −19,8 en course et −17,2 / −17,4 en sprint ; la variante tirée au hasard explique ces écarts. Le niveau moyen monte un peu, puisqu'il y a plus de pas. `Footsteps > Sprint Speed` est passé à 875 avec le sprint, pour que le volume plein du sprint reste atteint.
- **Garde** : `Min Step Gap` reste à 0,2 s. Avec 3,8 pas/s, l'intervalle est de 0,263 s : la garde ne retire aucun vrai pas. Écart minimal mesuré en sprint : 0,257 s.
- **Décollage du saut** : le saut ajoute un pas d'appui en plus de son bruit de tissu. Avec la cadence plus rapide, ce pas tombait parfois juste après un pas de course : 44 ms d'écart mesurés, sur le même pied, ce qui sonne comme un trébuchement. Le pas d'appui est maintenant omis quand un pas a joué moins de `Min Step Gap` avant ; le bruit de saut est toujours joué. Sur 10 sauts en course et en sprint, l'écart minimal est remonté à 0,232 s. La réception ne change pas : un son à chaque atterrissage.
- **Synchronisation** : le son ne tombe plus sur chaque appui visible des bras, puisque les deux cadences diffèrent (rapport de 1,46 en marche, 1,64 en course, 2,05 en sprint). C'était le compromis demandé : un son plus vif sans accélérer les bras.
- **Bots** : inchangés, ils suivent toujours les notifies de leur animation. Mesuré : 3,42 et 3,37 pas/s en course (3,42 / 3,34 / 3,37 au Lot 10). Le journal des sons de test n'enregistre que les sons audibles : il faut garder les bots à portée d'oreille pour les compter, ou lire leur compteur `GetStepCount` (109 à 132 pas en 34 à 40 s de déplacement).
- **À écouter** : les enregistrements avant / après sont dans le dossier de revue, `Lot10/Lot10_1/audio`. Ils n'ont **pas été écoutés**, seulement mesurés.

## 10. Sons manquants et limites

- **Glissade sur bois et sur d'autres surfaces (Lot 10)** : il faudrait un vrai frottement de vêtement et de semelle sur plancher, et idéalement des glissades enregistrées pour le béton et le métal, à la place des couches assemblées.

- **Pas sur métal et sur bois enregistrés pour de vrai** : ce sont des pas génériques plus une couche de matière.
- **Douilles et chute de chargeur dédiées** : les sons actuels sont des substituts.
- **Tirs** : il manque des queues de réverbération extérieures (voies A et C) et des versions intérieures et extérieures distinctes. Pour l'instant, une seule perspective « intérieur » sert à toute la carte.
- **Musique** : aucune. La classe et le réglage existent déjà.
- **Ambiance** : elle ne change pas avec l'espace où se trouve le joueur. Il n'y a pas de volumes de réverbération ni d'occlusion à travers les murs.
- **Multijoueur** : les sons sont joués localement, à partir des mêmes événements que le Lot 5.
- Dans le commandlet uniquement, des `ensure` du décodeur BINKA apparaissent à l'import. Ils n'apparaissent pas en jeu.


## 11. Lot 17 : tirs de l'AKS, de l'AK47 et nouveau tir du SR96

**Sources** : `Docs/ArtDirection/Sound_AKS.wav`, `Sound_AK47.mp3` et `Sniper_Sound.wav`, jamais modifiées. Les copies de travail sont produites par `Tools/AssetSetup/blender_prepare_lot17_audio.py` avec la bibliothèque audio de Blender (FFmpeg), car Unreal n'importe pas le MP3. Elles sont écrites dans `D:/StrikeForce_Storage/Work/Lot17_Prepared/audio`.

- **Chaque arme a deux sons** :
  - une version stéréo pour le joueur (`SCUE_*_Fire_FP`, classe `SC_SF_Weapons`, concurrence `CON_SF_GunshotOwn`) ;
  - une version mono spatialisée pour les autres (`SCUE_*_Fire_3P`, atténuation `ATT_SF_Gunshot`, concurrence `CON_SF_GunshotOthers`).
  - Les deux variantes ne sont jamais jouées ensemble : le système d'arme joue l'une **à la place** de l'autre, et aucune animation ne déclenche de tir.
- **AK47** : le fichier fourni est une **rafale d'environ dix coups**, un toutes les 106 ms (mesuré par autocorrélation de l'enveloppe). Joué à chaque balle, il aurait produit une rafale par tir. Seul le dernier coup de la rafale est utilisé, avec sa queue naturelle (de 1,07 à 2,0 s), un fondu d'entrée de 5 ms et une normalisation à une crête de 0,97.
- **AKS** : tir unique, très compressé. La source contient environ 1 000 échantillons écrêtés.
- **SR96** : les nouveaux cues `SCUE_SR96_Fire_FP_New` et `SCUE_SR96_Fire_3P_New` remplacent le tir dans `BP_ShooterWeapon_SR96`, après vérification de l'onde et des deux cues. Les anciens cues restent dans le projet. Les sons de culasse, de chargeur et de manipulation ne changent pas.
- **Gains initiaux**, à valider à l'écoute :

  | Arme | Vue FPS | Autres joueurs |
  |---|---|---|
  | AKS | 0,42 | 0,8 |
  | AK47 | 1,6 | 1,5 |
  | SR96 | 0,55 | 0,9 |


## 12. Lot 18 : impacts par surface et headshot

- **Matériaux physiques sur Quarry.** Les matériaux de Quarry Outpost ont désormais un matériau physique : métal (tôles, toits, grue, silos, camions), bois (planches des bâtiments et des plateformes) ou béton (blocs, dalles). Un impact y joue donc `SCUE_Impact_Metal`, `SCUE_Impact_Wood` ou `SCUE_Impact_Concrete`, comme sur Industrial. Script : `Tools/AssetSetup/setup_lot18_assets.py`.
- **Impact sur le corps.** `SCUE_Impact_Body`, inchangé.
- **Headshot.** Le même choc est joué plus aigu (×1,18), avec `SCUE_Impact_Metal` superposé à faible volume (0,32) : un claquement net, différent d'un tir au corps. Le son du tireur `SW_SF_UI_Headshot` (Lot 16) est conservé.
- **Sources.** Aucun nouveau fichier son : uniquement des réglages de sons déjà présents dans le projet.

## 13. Lot 21, annonceur, portée des tirs, pas sur la terre et priorités

Le Lot 21 ajoute une voix au match et revoit trois points du mixage. Les tirs lointains s'entendent sur toute la carte, les pas changent sur le sol de terre de Quarry Outpost, et les sons importants passent devant les autres. Tout est mesuré par la sonde, rien n'a été écouté.

### Annonceur

Les répliques sont décrites dans `Docs/Domination.md`. Elles jouent dans une nouvelle classe, `SC_SF_Announcer`, placée sous `SC_SF_Effects`. Le réglage Effets du joueur s'applique donc à la voix, et elle joue aussi pendant la pause (résultat du match). Son volume est de 0,9.

Tant qu'une réplique joue, la classe pousse le mix `SM_SF_AnnouncerDuck`, qui baisse le reste. Le fondu dure 0,15 seconde à l'entrée et 0,45 seconde à la sortie.

| Classe baissée | Volume | En décibels |
|---|---|---|
| Ambiance | 0,55 | -5,2 dB |
| Tirs | 0,75 | -2,5 dB |
| Impacts | 0,75 | -2,5 dB |
| Musique | 0,6 | -4,4 dB |

Les pas ne sont pas baissés, ils servent à entendre venir un ennemi.

### Portée des tirs et des pas

Avant ce lot, un tir de bot n'était plus entendu au delà de 74 m, et il arrivait déjà 27 dB plus bas à 35 m. Sur Quarry Outpost, qui fait 104 m sur 88, la moitié des combats étaient muets. La courbe est maintenant plus longue et moins raide. Les valeurs ci-dessous sont celles que la fonction d'atténuation du moteur calcule à partir de l'asset.

| Distance | Tir avant | Tir après |
|---|---|---|
| 5 m | -0,9 dB | 0 dB |
| 20 m | -13,7 dB | -3,9 dB |
| 35 m | -26,6 dB | -7,9 dB |
| 70 m | -56,6 dB | -17,1 dB |
| 100 m | inaudible | -24,9 dB |
| 130 m | inaudible | -32,8 dB |

| Distance | Pas avant | Pas après |
|---|---|---|
| 2 m | 0 dB | 0 dB |
| 10 m | -20 dB | -10 dB |
| 20 m | -45 dB | -22,5 dB |
| 30 m | inaudible | -35 dB |

| Atténuation | Rayon plein | Distance de chute | Niveau au bout | Filtre passe-bas au bout |
|---|---|---|---|---|
| `ATT_SF_Gunshot` | 500 cm | 16 000 cm | -42 dB | 2 200 Hz |
| `ATT_SF_Footsteps` | 200 cm | 3 200 cm | -40 dB | 3 500 Hz |

Les trois couches du tir du fusil se relaient comme avant. À 5 m la couche proche, à 35 m la couche lointaine, à 70 et 100 m la couche très lointaine. Les tirs de l'AK-47, de l'AKS, de la SMG et du SR96 n'ont qu'une couche, seuls le niveau et le filtre changent avec la distance.

Un piège a été trouvé en chemin. Chaque son composé garde en mémoire la distance la plus grande à laquelle il s'entend, calculée dans l'éditeur au chargement, et le jeu lit la valeur enregistrée. Après le changement de la courbe, les tirs s'arrêtaient encore à 74 m. Les 17 sons qui utilisent ces deux atténuations ont été rechargés et enregistrés de nouveau (étape `cues` du script).

### Pas

Le sol de Quarry Outpost porte le matériau physique de la terre (`SurfaceType4`), mais aucun son de pas ne lui était associé, tout l'extérieur sonnait comme du béton. Le nouveau son `SCUE_Step_Dirt` joue le pas de base, plus bas (0,6), sous un crissement de gravier (0,75). Les six crissements sont découpés dans l'enregistrement de gravier du bundle Sonniss qui sert déjà à la glissade (SoundBits), par `Tools/Audio/make_lot21_steps.py`.

Les pas d'un bot ennemi sont plus forts pour le joueur que ceux d'un allié, 1,25 contre 0,7. Les pas du joueur ne changent pas (0,8). En match à mort, tous les bots sont des ennemis.

### Priorités

Quand toutes les voix du moteur sont prises, les sons de plus haute priorité restent. L'annonceur est à 10, les sons des drapeaux et de la série prête à 5, l'explosion et le passage de l'avion à 3, tout le reste à 1.

### Mesures

La partie `audiomix` de la sonde `Tools/Tests/lot19_probe.py` vide la scène de ses bots, puis déclenche chaque son et lit le journal des sons. Lancée avec `SF_AUDIO_RECORD=1`, elle enregistre aussi la sortie du jeu, volume général à 6 % pour rester discrète, et `Tools/Audio/analyze_lot21_mix.py` lit les fichiers.

| Contrôle | Résultat mesuré |
|---|---|
| Pas du joueur dehors (cour, plateau) | uniquement `SCUE_Step_Dirt`, 5 et 6 pas |
| Pas du joueur dans la caserne (rez-de-chaussée, étage) | uniquement `SCUE_Step_Concrete`, 5 et 5 pas |
| Pas des bots | ennemis à 1,25, alliés à 0,7 |
| Tir du fusil à 5, 35, 70 et 100 m | 3 tirs joués et 3 entendus à chaque distance |
| Tir de chaque arme à 100 m | entendu pour les six armes |
| Niveau enregistré, crête par rapport au tir à 5 m | -8,5 dB à 35 m, -17,2 dB à 70 m, -26,3 dB à 100 m |
| Tirs pendant une réplique | baissés de 2,3 dB sur l'enregistrement, pour 2,5 dB réglés |
| Trois répliques demandées ensemble | dites à 0, 2,2 et 4,6 secondes, jamais deux à la fois, aucune abandonnée |

L'enregistrement a aussi montré un défaut que le journal des sons ne voyait pas. La classe de l'annonceur n'était pas rattachée à son parent sur le disque, et la voix ne suivait pas le réglage de volume du joueur. Après correction, la voix baisse de 24,3 dB quand le volume général est à 6 %, pour 24,4 dB attendus.

Deux défauts de la file d'attente de l'annonceur ont été trouvés par la même partie, puis corrigés. La file se bloquait quand deux répliques arrivaient ensemble, et la troisième de trois répliques simultanées était abandonnée.

### À écouter

Aucun de ces sons n'a été écouté. À juger en priorité, la voix de synthèse et son traitement radio, le crissement du gravier sous les pas, le rendu des tirs à 70 et 100 m, le niveau des pas ennemis, et la baisse des tirs quand l'annonceur parle (2,5 dB, peut-être trop discrète).

### Regénérer

Les fichiers de travail sont dans le dossier `StrikeForce_Storage/Work/Lot21/audio` du disque externe, hors du dépôt.

| Étape | Commande |
|---|---|
| Sons des séries et des drapeaux | `python Tools/Audio/synth_lot21_sounds.py` suivi du dossier de travail |
| Répliques | `Tools/Audio/make_lot21_announcer.ps1`, puis `python Tools/Audio/process_lot21_announcer.py` suivi du dossier `vo_raw` et du dossier de travail |
| Gravier | `python Tools/Audio/make_lot21_steps.py` suivi de l'enregistrement de gravier et du dossier de travail |
| Import et mixage | `Tools/AssetSetup/setup_lot21_audio.py` dans l'éditeur, étapes `sounds`, `announcer`, `mix`, `steps`, `cues` |

## 14. Lot 22, tirs lointains de chaque arme, ambiances par zone et mixage dynamique

Le Lot 22 donne à chaque arme son tir entendu de loin, pose une ambiance par zone sur les deux cartes de combat, ajoute les sons des nouveautés du lot et fait réagir le mixage à l'état du joueur. Tout est mesuré par la sonde et sur la sortie enregistrée du jeu. Rien n'a été écouté.

### Tirs entendus de loin

Depuis le Lot 9 seul le fusil avait des couches de distance. L'AK-47, l'AKS-74, le MP7 et le SR-S96 jouaient le même fichier à toutes les distances, seulement plus bas. Leur tir entendu par les autres (`SCUE_<arme>_Fire_3P`) est refait par l'étape `layers` de `Tools/AssetSetup/setup_lot22_audio.py`.

| Couche | Entre | Sort |
|---|---|---|
| Le tir propre à l'arme | dès la bouche | de 25 à 45 m |
| Souffle du tir lointain | de 20 à 40 m | reste jusqu'au bout |
| Claquement à distance | de 20 à 40 m | de 55 à 80 m |
| Claquement lointain | de 50 à 75 m | reste jusqu'au bout |

Les trois couches lointaines sont celles du fusil, prises dans le jeu d'exemple Lyra. La classe, l'atténuation `ATT_SF_Gunshot`, la limite de voix et le niveau de chaque cue sont gardés. De près l'identité de chaque arme ne change donc pas.

### Ambiances par zone

Les deux builders posent leurs sons d'ambiance avec la fonction `ambient_sound`. Une ambiance de zone est un son non spatialisé dans une boîte, qui s'efface sur quelques mètres à ses bords. Un émetteur est un son ponctuel, entendu quand on s'en approche.

| Carte | Zones | Émetteurs et événements |
|---|---|---|
| Quarry Outpost R4 | vent du plateau en voie A, cour en voie B, vent plus bas entre les bâtiments en voie C, ton de pièce dans le poste de commandement, les casernes, les garages et les concasseurs | trois groupes électrogènes, une armoire électrique, tôles du silo, conteneur traîné, grue |
| Dockside | pluie jouée par l'acteur météo et baissée sous un toit, ton de pièce dans les bureaux, les ateliers et le poste de garde | port le long du quai, pluie sur la tôle des conteneurs, trois groupes électrogènes, grues, conteneur traîné, tonnerre après chaque éclair |

### Sons ajoutés

Quinze sons sont synthétisés par `Tools/Audio/synth_lot22_sounds.py`, sans enregistrement ni téléchargement.

| Son | Où il joue |
|---|---|
| Vitre qui casse, trois variantes | fenêtres de R4 et de Dockside, au tir ou à l'explosion |
| Hélice du drone, boucle | attachée au drone d'observation |
| Sifflement des bombes, retombée des débris | frappe aérienne |
| Pluie, pluie sur tôle, port, tonnerre | Dockside |
| Arme tournée dans les mains | inspection, touche I |
| Verrouillage et retrait d'un accessoire | armurerie |
| Battement de cœur, boucle | vie basse, voir plus bas |

Le rechargement à vide joue en plus un bruit de culasse à 88 % du geste, repris des sons existants du fusil.

### Mixage dynamique

Le sous-système `UStrikeForceAudioSubsystem` crée deux mixes au premier usage et les pousse selon l'état du joueur, que son contrôleur lui donne à chaque image (`SetPlayerState`) ou au moment d'une explosion (`NotifyBlast`).

| Situation | Effet | Fin |
|---|---|---|
| Vie sous 35 % | passe bas à 2,2 kHz et volume 0,75 sur les tirs, les impacts et les pas, passe bas à 1,3 kHz et volume 0,53 sur l'ambiance, battement de cœur | vie revenue au dessus de 60 %, ou mort du joueur |
| Explosion qui blesse de 15 points ou plus | passe bas à 700 Hz et volume 0,5 sur les mêmes classes, ambiance plus bas, pendant 0,8 seconde | retour en 1,8 seconde |

Entre 35 et 60 % le mix garde son état, une vie qui oscille autour d'un seuil ne le fait pas battre. La voix de l'annonceur et l'interface ne sont jamais étouffées. Le battement de cœur est dans la classe de l'interface, il reste net quand le monde ne l'est plus. Une balle n'assourdit pas, seule une explosion le fait.

### Voix de l'annonceur

Les fichiers des répliques ont leurs mots vers -18 dBFS. Jouée à 0,9, la voix ne dépassait le reste que de 2 dB en médiane sur les matchs enregistrés au début du lot, pour un critère de 6 dB. Trois réglages la dégagent.

| Réglage | Lot 21 | Lot 22 |
|---|---|---|
| Volume d'une réplique | 0,9 | 2,2 |
| Réplique dite moins de 2,5 secondes après un tir entendu à moins de 20 m du joueur | pareil | 1,35 fois plus fort |
| Tirs et impacts pendant une réplique | 0,75 | 0,55 |
| Ambiance pendant une réplique | 0,55 | 0,5 |

Le deuxième réglage est ce qui rend la voix égale à elle même. Une réplique dite au calme n'a pas besoin de couvrir quoi que ce soit, la même réplique dite pendant que le joueur tire doit passer au dessus de son arme. Chaque arme qui tire prévient le sous-système audio (`NotifyLoudMoment`) quand elle est celle du joueur ou à moins de 20 m de lui.

La mesure a aussi été corrigée. Elle comparait la voix aux trois secondes d'avant, et quand deux répliques se suivaient elle prenait la première pour le bruit de fond de la seconde. Elle prend maintenant les trois dernières secondes où aucune réplique ne jouait.

### Mesures

La partie `dynmix` de la sonde vide la scène, blesse le joueur et lit l'état du mixage. Avec `SF_AUDIO_RECORD=1` elle enregistre six tirs de fusil à 5 m dans trois situations, et `Tools/Audio/analyze_lot22_mix.py` compare les fichiers.

| Contrôle | Résultat mesuré |
|---|---|
| Vie à 25 % | mix de vie basse actif, cœur en lecture |
| Vie remontée seule | mix retiré à 60 %, cœur arrêté |
| Balle de 20 points, puis explosion de 20 points | la balle ne déclenche rien, l'explosion pousse le mix une fois |
| Mort avec une vie basse | mix retiré et cœur arrêté en moins d'une seconde |
| Tirs enregistrés à vie basse, par rapport à la vie pleine | -5,0 dB de 1 à 4 kHz, -10,9 dB au dessus de 4 kHz |
| Tirs enregistrés après une explosion | -6,2 dB de 1 à 4 kHz, -9,3 dB au dessus de 4 kHz, -4,2 dB en tout |

Les matchs entiers sont joués par le joueur automatique et enregistrés, puis mesurés par `Tools/Audio/analyze_match_audio.py`.

| Match enregistré | Voix au dessus du reste, médiane | Répliques à 6 dB ou plus | Crête avant limiteur | Sonie intégrée |
|---|---|---|---|---|
| Domination, début du lot | 2,6 dB | 11 % de 28 | +2,3 dBFS | -17,2 LUFS |
| Domination, fin du lot | 11,5 dB | 90 % de 20 | +0,5 dBFS | -16,5 LUFS |
| Match à mort par équipe, début du lot | 2,0 dB | 25 % de 4 | +0,3 dBFS | -19,3 LUFS |
| Match à mort par équipe, fin du lot | 7,3 dB | 100 % de 6 | +3,1 dBFS | -16,1 LUFS |

Les trois critères du lot tiennent sur les deux modes. La voix dépasse le reste de 6 dB sur au moins 70 % des répliques, aucun écrêtage (0,023 % des échantillons au plus touchent le limiteur de sécurité), et la sonie reste entre -30 et -14 LUFS. Le jeu est un peu plus fort qu'au début du lot, de 1 à 3 LU, à cause de la voix et des ambiances.

### À écouter

Rien n'a été écouté. À juger en priorité, le niveau de la voix (elle est maintenant nettement devant, c'était le critère), le battement de cœur et l'étouffement à vie basse, l'assourdissement après une explosion, la pluie de Dockside et son passage sous un toit, puis les tirs lointains des quatre armes refaites.

### Regénérer

| Étape | Commande |
|---|---|
| Sons synthétisés | `python Tools/Audio/synth_lot22_sounds.py` suivi du dossier de travail (`StrikeForce_Storage/Work/Lot22/audio` sur le disque externe) |
| Import, cues, couches de tir, mix de l'annonceur | `Tools/AssetSetup/setup_lot22_audio.py` dans l'éditeur, étapes `sounds`, `layers` et `mix` (`SF_STAGES`) |
| Ambiances des cartes | les deux builders, `build_quarry_outpost_r4.py` et `build_dockside.py` |
| Mesure du mixage dynamique | partie `dynmix` de la sonde avec `SF_AUDIO_RECORD=1`, puis `python Tools/Audio/analyze_lot22_mix.py` suivi du dossier des enregistrements |
| Mesure d'un match | partie `autoplay` de la sonde avec `SF_AUTO_RECORD=1`, puis `python Tools/Audio/analyze_match_audio.py` suivi du fichier, de `--master 6` et de `--probe` avec le fichier de la sonde |
