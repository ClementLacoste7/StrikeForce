# Strike Force

![Strike Force, an elimination through the holographic sight on Dockside, at night in the rain](docs/Media/gif_dockside_visee.gif)

A military first-person shooter for Windows, five against five against bots, built by one person with Unreal Engine 5.6 and an AI coding assistant.

**[Play it on itch.io](ITCH_URL)** (Windows, free) · **[Watch the 50-second video](https://youtu.be/3w6Sepseajw)**

| | |
|---|---|
| ![Quarry Outpost R4](docs/Media/images/01_r4_vue_d_ensemble.jpg) | ![Dockside at night](docs/Media/images/05_dockside_vue_d_ensemble.jpg) |
| ![Varnovo, a bot holding flag A in Domination](docs/Media/images/10_varnovo_drapeau_a.jpg) | ![The MLR-46 through its sight on Quarry Outpost R4](docs/Media/images/04_r4_mitrailleuse_visee.jpg) |

Every picture and GIF comes from the packaged game, in a real match against nine bots. The first-person views were played by the project's automatic player, the others were taken by review cameras during the match. The game's interface is in French.

[Version française](README.fr.md)

## Features

- **Three match maps**: Quarry Outpost R4, a quarry turned logistics base in late afternoon dust; Dockside, a container terminal at night under the rain, with cranes, a cargo ship and lightning; Varnovo, an invented Eastern European town on an overcast winter day. Two earlier maps stay in the menu (Quarry Outpost and Industrial, the first prototype).
- **Six weapons**: FA-556 assault rifle, MLR-46 light machine gun (100 round belt, three stage reload), MP7 submachine gun, PA-12 pump shotgun (loaded shell by shell, a shot stops the reload), SR-S96 bolt action sniper rifle, PS-9 pistol. Grip, suppressor and red dot sight. Three classes.
- **Three modes**: deathmatch, team deathmatch, Domination with three flags.
- **Bots** in four difficulties, organised in squads (roles, callouts, suppressive fire, flank and push lanes). They see only what is in front of them, never through walls, and their aim never becomes perfect.
- **Killstreaks**: observation drone, air strike, armed drone. **Killcam** replayed over the killer's shoulder. **Progression** over 30 levels with unlocks.
- **Menus**: main menu over a 3D scene, operator choice, armory with a 3D preview, match setup, match intro, end screen with the player's own stats, settings for controls (AZERTY or QWERTY, rebindable keys), graphics and audio.
- **Performance** on the development PC (Core i7-14700F, RTX 4060 8 GB, 16 GB, 1920 × 1080, nine bots, heaviest view of each map, measured in lot 24): 82 to 86 FPS at the High preset, 72 to 74 FPS at Ultra.

## Requirements of the packaged game

- Windows 10 or 11, 64-bit.
- A DirectX 12 graphics card. Tested only on an NVIDIA RTX 4060 with 8 GB.
- 16 GB of memory, about 2 GB of disk space.
- Keyboard and mouse. Gamepad bindings exist but were tested much less.
- The executable is not signed: Windows SmartScreen may ask for a confirmation the first time.

## How it was built

The author is a programmer but a beginner with Unreal Engine. The game was built in successive "lots". For each lot the author wrote a brief with numbered phases and fixed rules, and the AI coding assistant (Claude Code, by Anthropic) carried it out alone in long sessions: C++ and Python, maps built by scripts, models made by scripts in Blender, sounds synthesised by scripts, packages and reports. The working rules are in [docs/PROJECT_RULES.md](docs/PROJECT_RULES.md).

Nothing is taken as working because it compiles. Each change is checked inside the running game by Python probes that drive real matches and read the game state, and by an automatic player written in C++ that plays whole matches in the packaged game, logs what happens and films them frame by frame. The lot reports in `docs/` (in French) give, point by point, what was done, how it was checked and what stayed weak.

The method, its tools and its numbers are described in [docs/METHOD.md](docs/METHOD.md).

What was not done, plainly:

- **No sound was listened to** during the development sessions. The mix, the weapons and the rain were judged on measurements (levels, spectra, timing against the picture).
- **Nobody played by hand** during the lots. Balance was tuned against the automatic player, which says whether a match has rhythm and stays close, not whether it is fun. A short session played by the author found one bug the probes had missed (the rain of Dockside fell upwards).
- **Memory grows over long sessions** of the packaged game: little from match to match when it runs from an internal drive, clearly more from an external USB drive. Nothing the engine counts piles up (objects, loaded sounds, audio cache); the cause was not found. Restart the game after a long session.
- The full game cannot be rebuilt from this repository alone (see below).
- This repository holds a single commit. The development history (about 150 commits over the lots) stays in the private repository.

## Repository layout

| Folder | What it holds |
|---|---|
| `Source/StrikeForce` | The C++ of the game, about 60,000 lines: weapons, bots and squads, game modes, automatic player, killcam replay, user interface built in C++, audio, settings |
| `Tools/MapBuilders` | Python scripts that build the maps in the editor and check them (stairs, doors, windows, lines of sight, bot points) |
| `Tools/AssetSetup` | Python scripts for Blender and the editor: models, textures, materials, sounds and Blueprints set up by code |
| `Tools/Audio` | Sound synthesis and mix analysis |
| `Tools/Tests` | In-game probes (one script, 55 parts), motion analysis, media tools |
| `Tools/Automation` | PowerShell launchers: editor, probes, packages, films, series of matches |
| `Tools/Publish` | Licence audit, credits, demo map, smoke test of this repository |
| `docs` | Lot reports and design documents (in French), licence audit, credits |
| `Content` | Only the assets made for the project (see below) |

## Build it yourself

**What this repository builds.** Requirements: Unreal Engine 5.6.1 and Visual Studio 2022 with the "Game development with C++" workload.

1. Clone the repository (no Git LFS needed).
2. Right-click `StrikeForce.uproject` and choose "Generate Visual Studio project files", then build `StrikeForceEditor` in Development, or run:
   ```
   "<UE_5.6>\Engine\Build\BatchFiles\Build.bat" StrikeForceEditor Win64 Development -Project="<repository>\StrikeForce.uproject" -WaitMutex
   ```
3. Open `StrikeForce.uproject`. The editor opens on `L_PublicDemo`, a yard made only of the project's own content and the engine's: the weapons, attachments, drone, bomb and strike aircraft modelled by script, on plinths. Press Play for a free camera.
4. The `MainMenu` map runs with its menu, its music and its credits screen. The match maps open, but the meshes and materials that come from the packs are missing: the engine draws its checkerboard material instead and the game falls back to its default game mode.
5. At start the log lists the missing packs in one warning (`LogStrikeForce: Warning: Content check`). Nothing crashes: `Tools/Publish/run_public_smoke.ps1` opens the project in the editor, runs the demo map, the menu and a quick match without the packs, and was run on this repository before publication.

**What it does not contain.** The repository carries the code and the content made for the project, nothing else:

| Content | Where it goes | Where it comes from |
|---|---|---|
| Epic First Person template (mannequins and their animations, input, the shooter variant Blueprints, Level Prototyping) | `Content/Characters/Mannequins`, `Content/Input`, `Content/Variant_Shooter`, `Content/FirstPerson`, `Content/LevelPrototyping` | A new First Person project in Unreal Engine 5.6 |
| Quixel Megascans, Warehouse collection and surfaces | `Content/Environment/Warehouse`, `Content/Environment/MegaScan` | Fab |
| Quarry Environment (FreshCan) | `Content/Environment/Quarry` | Fab |
| Animated German SMG FPS Gun Pack (Ironbelly Studios) | `Content/Weapons/SMG` | Fab |
| SR-S96 sniper rifle (StormBringer) | `Content/Weapons/SR96` | Fab |
| Quantum Modular Character Free Sample (Quantum Assets) | `Content/QuantumCharacter` | Fab |
| FSB Operator | `Content/Characters/Operators/FSB` | Fab |
| Advanced Locomotion System V4 animations (Caleb Longmire) | `Content/AdvancedLocomotionV4`, `Content/Characters/Traversal` | Fab |
| GDC Game Audio Bundle (Sonniss) | `Content/Audio/*/Waves/SW_SON_*` | Sonniss |

The project also modified many assets of the Epic template (the shooter Blueprints, the animation Blueprints of the arms, the input mappings). They are derived from Epic's content, which may not be redistributed in source form, so they are not here either. With the packs and a stock template the project compiles and opens, but the full game needs those modified assets: **the complete game is the packaged build**. `docs/LICENSES_AUDIT.md` lists every asset of the private project with its category and origin.

## Credits

Unreal Engine by Epic Games. Template content by Epic Games. Quixel Megascans. Quarry Environment by FreshCan. Animated German SMG FPS Gun Pack by Ironbelly Studios. SR-S96 by StormBringer. Quantum Modular Character by Quantum Assets. FSB Operator from Fab. Advanced Locomotion System V4 by Caleb Longmire. GDC Game Audio Bundle by Sonniss. Roboto font by Christian Robertson (Google), Apache License 2.0. Everything else (code, the three maps, the buildings and props of Quarry Outpost R4 and Varnovo, the PA-12, the MLR-46, the pistol and the attachments, the drone and the aircraft, textures, user interface, the synthesised sounds and the menu music) was made for the project. Full credits: [docs/CREDITS.md](docs/CREDITS.md), also shown in the game (CRÉDITS in the main menu).

## Licence

The code and the content made for the project are under the MIT licence ([LICENSE](LICENSE)). Source files that carry the Epic Games copyright header come from the First Person template and stay under the Unreal Engine End User License Agreement, and the Roboto font is under the Apache License 2.0: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Third-party packs are not part of this repository. Unreal® is a trademark of Epic Games, Inc.
