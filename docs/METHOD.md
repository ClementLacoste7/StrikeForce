# How Strike Force was built

Strike Force was built by one person with an AI coding assistant, Claude Code by Anthropic. This document describes the method: how the work was split, the rules that let the assistant work alone for hours, how every change was checked, what went wrong and what was never checked. Numbers come from the lot reports in this folder (`LOT12_…` to `LOT24_REPORT.md`, in French) and from the private repository.

## In short

- The author sets the direction and writes, for each step of the project (a "lot"), a brief: numbered phases, fixed rules, forbidden actions, what "done" means.
- The assistant carries the brief out alone, in sessions of several hours to several days: code, maps, models, sounds, packages, tests, report. It asks no question. Each decision it takes alone is written down with its reason.
- Nothing counts as done because it compiles. Each change is seen working in the running game, by a probe that drives a real match or by an automatic player that plays whole matches in the packaged game.
- Each lot ends with a report: every point of the brief, what was done, how it was checked, what stayed weak, what a human should still check by hand.

## Roles

| The author | The assistant |
|---|---|
| Vision of the game, choice of the next lot and of its order of priority | Reads the code and the reports, plans the phases inside the brief |
| Writes the brief and the project rules ([PROJECT_RULES.md](PROJECT_RULES.md)) | Writes the C++, the Python tools, the map builders, the Blender scripts, the sound synthesis |
| Chooses and installs the asset packs from Fab (lots 1 to 21) | Builds, packages, runs probes, series of matches and endurance runs |
| Reads the reports, plays the builds when possible, decides what is kept | Writes the reports, the resume files and the design documents |
| Pushes, publishes, uploads | Commits locally, never pushes |

## A lot, from brief to report

Lots 1 to 19 built the foundations: movement and camera, the first weapon and its feel, the Industrial prototype map, bots, rounds and teams, menus, operators and more weapons. From lot 20 each lot has its own Git branch, made from the previous one.

| Lot | Theme | Commits |
|---|---|---|
| 20 | A vertical slice on Quarry Outpost R4 | 10 |
| 21 | Weapon presentation, image, progression, Domination mode, audio mix | 8 |
| 22 | A real solo FPS against bots: automatic player, squads, killcam, buildings with floors, Dockside, Windows packages | 12 |
| 23 | Rain that falls the right way, a human player profile, the building lane | 16 |
| 24 | Varnovo, the PA-12 and the MLR-46, demo media, a 49 cycle improvement loop | 71 |
| 25 | Publication: licence audit, replacement of content of doubtful origin, this repository, the playable build | 16 |

**The brief.** Phases with numbered points, a list of forbidden actions, verification standards, the hardware budget. The assistant must not ask questions: the author is away during the session.

**The resume file.** `Saved/LotNN/PROGRESS.md`, outside Git, 279 to 668 lines per lot. Its header says: read all of it before any action, read the Git log, check the last step done again, continue at the first unchecked box. It holds the rules of the lot, the fingerprints of the two frozen maps, one section per phase with boxes that carry their evidence (numbers, probe tags, commit hashes), the decisions taken alone with their reasons, a dated journal where each entry ends with the next step and often the exact command to resume, and the blocked points. Sessions were interrupted (two PC restarts on 6 December, among others) and resumed from this file alone.

**The report.** Always the same parts: in short, before and after, then per phase what was done, what was seen in game, what was found on the way, what stays weak, the document written and the captures; then the state of each point of the brief in its order, the decisions taken alone (38 in lot 22, 16 in lot 23, 24 in lot 24), what stays weak, what to check by hand, the tools of the lot.

## Rules that make a long autonomous session safe

| Rule | Why |
|---|---|
| No question, every decision written with its reason | The author is away. The record lets the author review or undo any choice |
| No push, no merge into `main`, no purchase or download, no deletion outside regenerable caches | Everything that leaves the machine or cannot be undone stays with the author |
| Two maps frozen, their SHA-256 checked before every commit | They are reference states the author wants to keep |
| A local commit after each important step, a short factual message | Every step can be inspected and reverted |
| Three failures in a row on one step: note the block, move on | A session never loops on one problem |
| One Unreal or Blender instance at a time, never stop an instance the session did not start | 16 GB of memory, and the author's own work must never be closed |
| Never edit source during a compile or a package | A build made while a file changes may hold half of the change |
| Nothing is validated because it compiles | Most defects only show in the running game |
| What moves is checked in motion, never on one still image | Learned from the rain, see below |
| A budget: at least 60 FPS at the High preset with nine bots on the heaviest view, game video memory under 6 GB, no hardware ray tracing, drive C never under 20 GB free | The target PC is a mid-range one (RTX 4060 8 GB) |
| Launchers that save the player's settings and save slots before a run and put them back after it | Hundreds of automatic runs must leave the author's game as it was |

## How a change is checked

### Probes inside the game

`Tools/Tests/lot19_probe.py` is a Python script run inside a real game session (`UnrealEditor.exe StrikeForce.uproject <map> -game -ExecCmds="py …"`). It walks the player, fires, triggers features, reads the game state through C++ accessors written for testing, takes screenshots and writes a JSON file of checks that pass or fail. It has 55 parts. Examples:

- `map`: every staircase climbed, every door crossed, every window looked through, every limit of the map pushed (on Quarry Outpost R4 in lot 20, 27 stairs and ramps, 34 doors, 46 windows).
- `los` and `spawn`: lines of sight between spawn areas, spawns in view of an enemy.
- `aimatch`: a bot match of several minutes, then idle or stuck bots, kills per lane, time spent upstairs, frame rate.
- `motion`: everything that moves, filmed in close frames at a fixed time step and measured (rain, splashes, muzzle flashes, casings, tracers, flags, water, grass).
- Feature parts: `domination`, `replay`, `streaks`, `endscreen`, `glass`, `inputkeys`, `savecheck`, `shotgunhit` and others.

Full regressions: 280 of 282 checks in lot 22, 290 of 290 in lot 23, 493 of 499 in lot 24 (the six failures became the first cycles of its improvement loop).

### Map builders that check themselves

Maps are built by Python scripts in the editor (`Tools/MapBuilders`), not placed by hand. A builder lays out the lanes, the buildings with real floors and openings, the covers and the points the bots use, then checks its own result: for Varnovo, 8 of 8 staircases, 15 of 15 floors reachable by both teams, 141 of 141 openings, 192 of 192 bot points, no line of sight between the spawn zones over 576 pairs.

### The automatic player

`UShooterAutoPlayComponent` (C++, about 4,500 lines) plays like a fair human player, not like a bot that cheats: it only sees what is in its field of view, has a reaction time and an aim error, fires in bursts, aims down sights at range, reloads, takes cover to heal, captures flags and calls its killstreaks. Three profiles (beginner, average, good) set its reaction time (0.6 to 0.85 s for a beginner, 0.22 to 0.34 s for a good player), its aim error, its turn speed. It is written in C++ because it must run in the packaged game, where the editor's Python does not exist.

It writes a JSON journal per match: every spawn, death and kill with its distance, contacts, flags, streaks, stuck events, the player's gaze and pose. It is used three ways:

- **Balance.** Series of five matches per setting, judged on criteria written in advance: time between fights under 20 s, mean life between 25 and 60 s, the player's team winning 35 to 65 % of a series. "One match proves nothing."
- **Endurance.** The packaged game playing match after match: two hours, 38 matches, no fatal error, private memory flat between 6.06 and 6.26 GB per quarter hour (lot 24). In lot 25 the Shipping build was run the same way and its memory grew from match to match (see the weak points).
- **Films.** The packaged game runs at a fixed 1/60 s time step and the automatic player saves every frame, while the engine's non real time audio device renders the sound of each frame. The sound stays within one or two frames of the picture. The demo videos and GIFs come from these films. With the screen switched off, filming the desktop gave nothing, so the game films itself.

### The same build, with and without

Almost every behaviour change keeps a switch (`SF_AUTO_LOOKAHEAD=0`, `SF_KILLCAM_SIGHT=0`, …) that restores the old behaviour. A rule is judged on matches played with and without it in the same build. A rule with no measured effect is removed.

## A bug that changed the method: the rain that fell upwards

Lot 22 built Dockside, a container terminal at night under the rain. The rain was checked on contact sheets of still captures and looked right. Between two sessions the author played the build and reported that the rain went up.

The cause: the rain shell was unwrapped in Blender with its V coordinate starting at the bottom, the FBX import flips V, and the material added time to V. On a still image, rain going up and rain going down look the same. Measuring motion then found two more defects: under temporal anti-aliasing the rain froze from frame to frame, and near drops drew streaks up to 1.4 m long.

Lot 23 fixed all three and wrote a new rule at the top of its resume file: **everything that moves is checked in motion**, by close frame sequences or by measuring its speed and direction, never on one capture. A probe part `motion` and a frame by frame analysis tool (`Tools/Tests/motion_analyze.py`) came out of it; fourteen families of moving things were measured (the rain now falls at 8.3 to 9.1 m/s for 9 expected). In lot 24 the same habit, applied to the films, found a defect no probe saw: the PA-12 reload while aiming laid the weapon across the screen.

## Improvement loops

After its phases, each lot runs a loop of cycles: take the worst defect, fix it, check it again in game, note it. Lot 22 ran 13 cycles, lot 23 six, lot 24 forty-nine. In lot 24 the defects came from the demo films and from "reviews", seven matches of the average profile in the packaged game, one image every two seconds, looked at as contact sheets. Some results:

| Cycle | Defect | Measured before → after |
|---|---|---|
| 4 | Too many long range kills on Varnovo | kills beyond 25 m 52 % → 29 % |
| 12 | Killcam rarely showing the killer | readable in 1 replay of 6 → 39 of 42 |
| 14 | Reloads cut short | finished / cut 24 / 12 → 36 / 2 over seven matches |
| 20 | Dockside film too dark | near black share 15.5 % → 3.3 % |
| 23 | Automatic player jumping to get free | jumps per 10 min 44.9 → 5.2 |
| 28 | Killcam camera inside the killer's head | frames within 1 m of the eye 110 → 0 |

The loop of lot 24 was stopped at cycle 49. Cycle 50 was ready but not seen working in game, so it stayed out of the code: what has not been seen in game does not go into a build.

## Tools written along the way

| Tool | What it does |
|---|---|
| `Tools/Automation/*.ps1` | Launch the editor, a commandlet, a probe, a package, a film, a series of matches; one instance at a time; save and restore the player's settings |
| `Tools/MapBuilders/*.py` | Build and check the maps |
| `Tools/AssetSetup/blender_*.py` | Model weapons, buildings and props in Blender by script |
| `Tools/Audio/synth_*.py` | Synthesise sounds: shots, handling, steps, impacts, interface, radio signals, menu music |
| `Tools/Tests/lot19_probe.py` | The in-game probe, 55 parts |
| `Tools/Tests/motion_analyze.py` | Speed and direction of what moves, frame by frame |
| `Tools/Tests/make_media.py` | Cut the films, check the sound against the picture, build the montage and the GIFs |
| `Tools/Publish/audit_licenses.py` | The licence audit of every asset and file |

About 60,000 lines of C++ and 56,000 lines of Python for the tools.

## Numbers

| Measure | Value |
|---|---|
| Frame rate, nine bots, 1080p, heaviest view (lot 24) | High 82 to 86 FPS, Ultra 72 to 74 FPS, RTX 4060 8 GB |
| Video memory, whole PC, peak (lot 24) | 5.8 GB of 8 |
| Endurance (lot 24) | 38 matches in 120.8 min, no fatal error, assertion or ensure |
| Endurance of the Shipping build, external USB drive (lot 25) | 20 matches in 62.1 min, all finished, used memory 2.2 to 4.8 GB |
| Endurance of the final Shipping build, internal drive (lot 25) | 20 matches in 62.1 min, all finished, no stuck event, flat: private memory 5.9 to 6.1 GB per quarter hour |
| Longest frame after preloading (lot 24, Dockside Ultra) | 62 ms over 22,094 frames |
| Full probe regression (lot 24) | 493 of 499 checks |
| Assets modelled by script in Blender (lots 19 to 24) | buildings and furniture of R4 and Varnovo, PA-12, MLR-46, pistol, attachments, drone, aircraft |
| Assets downloaded or bought in lots 22 to 25 | none |
| Assets of unknown origin left in the packaged game (lot 25, read from its manifest) | 0 of 269 |

## What was never checked

- **No sound was listened to** during the sessions. Levels, spectra and timing were measured; the result was never heard by the assistant, and the synthesised sounds of lot 25 have not been heard by anyone at the time of writing.
- **Nobody played by hand** during the lots. Balance was tuned against the automatic player, which says if a match has rhythm and stays close, not if it is fun.
- Gamepad input was only checked through the actions it triggers, the buttons themselves were never pressed.
- Each report ends with a list of checks left to a human ("À vérifier à la main"): watch the videos with sound on a real screen, play each map with each weapon.
- Known weak point at the end of lot 25: the memory of the Shipping build grows from match to match. Eight 20-minute runs on the same rotation put most of it on the drive the game runs from: 270 to 1,100 MB over six matches from an external USB drive, 80 to 300 MB from the internal one, and the same build varies threefold from one run to the next. The one-hour endurance of the final build from the internal drive stayed flat. Nothing the engine counts piles up (objects per class, loaded sound waves, audio stream cache, counted by the automatic player because the Shipping build has no console); the cause was not found. The texts of the game advise to install it on an internal drive and to restart it after a long session.
- Known weak points at the end of lot 24: the average profile wins too often on Varnovo, the automatic player still got stuck three times in two hours, in one building of R4 and at one spot of Dockside, bots with the machine gun fight closer than intended.

## Publication (lot 25)

Before publishing, lot 25 audited the licence of every one of the 3,185 assets of the project and of every tracked file (`docs/LICENSES_AUDIT.md`), in four categories: made for the project, Epic template content, licensed packs, unknown origin.

- Content of unknown origin was replaced or withdrawn: 202 synthesised sounds in place of sounds exported from Epic's Lyra sample and of three shots of unknown origin, an announcer made of radio signals and on-screen messages in place of speech synthesis, synthesised menu music, a projectile modelled by script; two rifles and one operator outfit of unknown origin were taken out of the game. A `PrimaryAssetLabel` with the NeverCook rule keeps them out of the package, and the manifest of the package was compared with the list: none of the 269 is in it.
- This repository holds only the content of the first category. A script builds it from the private one and refuses to finish if it finds a user path, an e-mail address, a key or a mention of the assistant outside this document, the README and the project rules.
- The code tolerates the missing packs: one warning lists them at start, and the project was compiled and opened from a separate copy of this repository, without the packs, before publication.
- The playable build is the Shipping package of the final sources, with the Visual C++ runtime installer of the engine. Its manifest was checked against the licence list, the extracted zip was started and played by the automatic player, and it ran a one-hour endurance from the internal drive.
