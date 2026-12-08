# Intelligence artificielle des bots — Strike Force

Ce document décrit le comportement des bots :
- le cerveau tactique (Lot 17) ;
- les comportements ajoutés au Lot 18 ;
- les quatre difficultés et ce qui les distingue.

Les mesures en jeu sont dans les rapports de lot (`Docs/LOT18_FINAL_REPORT.md`).

## 1. Architecture

| Élément | Rôle |
|---|---|
| `AShooterAIController` (`Variant_Shooter/AI/ShooterAIController.*`) | Contrôleur des bots. Il porte le **watchdog** (Lot 16 : bot bloqué, inactif, sans progrès) et le **cerveau tactique**. |
| `ShooterAITactics.cpp` | Le cerveau tactique (Lot 17 et 18). Perception, choix de la cible, décisions. Il tourne 10 fois par seconde. |
| `AShooterNPC` | Le corps du bot : visée (erreur qui se stabilise), rafales, temps de réaction, accroupi derrière un muret. |
| `UShooterBalanceData` (`DA_SF_Balance`) | Les paramètres des difficultés (`EasyBots`, `NormalBots`, `HardBots`, `EliteBots`). Une valeur se règle dans l'asset, sans recompiler. |
| Points de la map | Placés par les générateurs de maps : <ul><li>`BotRoamPoint` : destinations de patrouille ;</li><li>`BotCover` : couvertures, fenêtres des étages.</li></ul> |

Le StateTree d'origine du template (`ST_Shooter`) n'est plus démarré quand `bUseTacticalBrain` est vrai (valeur par défaut). Il reste disponible en secours.

## 2. Équité : ce que les bots ne font jamais

- **Pas de bonus** : ni points de vie, ni dégâts. Les bots ont 100 PV et les armes du joueur, avec les mêmes dégâts par zone.
- **Pas de vision à travers les murs.** Un ennemi n'est visé que s'il est dans le champ de vision et que la ligne de vue vers sa tête ou son torse est dégagée.
- **Pas d'acquisition instantanée.** La « conscience » d'un ennemi monte progressivement, selon :
  - la distance ;
  - sa place dans le champ de vision ;
  - la part visible de son corps ;
  - ses mouvements et ses tirs.

  Le premier tir attend en plus le temps de réaction de la difficulté.
- **Pas de tir parfait.** L'erreur de visée initiale diminue avec le temps passé sur la cible, sans jamais atteindre zéro. Une cible qui bouge ajoute une pénalité.
- **Une connaissance limitée à ce qui est plausible pour un joueur** :
  - ce que le bot voit ;
  - les coups de feu entendus (à 50 m au plus, avec une erreur de position qui grandit avec la distance) ;
  - la direction d'un tir reçu ;
  - les annonces d'un allié proche ;
  - Lot 18 : la mort d'un allié à moins de 35 m (le bot a entendu l'échange) ;
  - Lot 18 : l'état d'une cible qu'il vient de toucher, ou qu'il entend recharger à moins de 20 m.

## 3. Perception et mémoire (Lot 17)

- **Repérage progressif.** La conscience d'un ennemi monte de 0 à 1. À 1, il est « repéré » et peut être pris pour cible.
- **Mémoire.**
  - Hors de vue, le bot garde la dernière position connue pendant `MemoryDuration`, puis l'oublie peu à peu.
  - Lot 18 : il garde aussi la **vitesse** de l'ennemi au moment où il l'a vu, pour estimer où il est allé.
- **Ouïe.** Un coup de feu donne une position approximative du tireur, à travers les murs.
- **Annonces.** Un allié qui combat à moins de 40 m partage la position de son ennemi.

## 4. Décisions

Les décisions sont prises au rythme `DecisionInterval` de la difficulté. Dans l'ordre de priorité :

1. **Blessé en plein combat** (PV sous `CoverHealthThreshold`) : il rompt la ligne de vue (*Retreat*).
2. **Sous le feu** (Lot 18, *TakeCover*) : touché dans la dernière seconde, même en bonne santé, il gagne une couverture. Probabilité : `SuppressedCoverChance`.
3. **Ennemi en vue** (*Engage*) :
   - Lot 18, **arrêt au contact** : un bot qui patrouillait, vérifiait un endroit ou allait soutenir un allié s'arrête pour combattre. Avant, il tirait en continuant sa route, et ne se repositionnait, ne se décalait ni ne s'accroupissait jamais. Les déplacements qui ont un but continuent : couverture, contournement, poussée, réponse à un allié, position de tir ;
   - il recharge derrière une couverture ;
   - il change de position de tir après un moment (*Reposition*) ;
   - il se place dans la plage de distance de son arme ;
   - Lot 18, **il punit une erreur** (*Push*) : si l'ennemi est blessé par ses tirs ou recharge à portée d'oreille, il se rapproche pour l'achever. Probabilité : `PushChance`. Pas les snipers, pas s'il est lui-même blessé.
   - Lot 18, **il se décale en tirant** (*Strafe*) : pas latéral de 1,8 à 3,4 m. Probabilité : `StrafeChance`.
4. **Ennemi connu hors de vue** :
   - **contournement** (*Flank*), plus fréquent si un allié occupe déjà l'ennemi ;
   - le sniper tient son angle ;
   - Lot 18, **poursuite** (*Push*) d'un ennemi blessé qui vient de se cacher ;
   - **vérification** (*Investigate*) de l'endroit où il est probablement, c'est-à-dire sa dernière position plus son dernier mouvement (`PredictLostTarget`) ;
   - Lot 18, **recherche** (*Search*) : arrivé sur place sans rien trouver, il fouille deux points plus loin dans la direction de l'ennemi, puis l'oublie. Il ne tire jamais à travers un mur.
5. **Un allié se bat à moins de 50 m** : il va l'aider (*Support*).
6. **Patrouille** (*Roam*) vers les points de patrouille que les alliés ne prennent pas.
   - Lot 18 : chaque bot a une **voie** (A, B ou C, sur l'axe perpendiculaire aux deux bases). Il préfère les points de sa voie (`LaneDiscipline`), de sorte que l'équipe se répartit sur la map.

**Réaction à la mort d'un allié** (Lot 18, *Trade*) :
- les bots de son équipe à moins de 35 m apprennent où est le tireur, avec l'erreur d'ouïe de leur difficulté ;
- ceux qui ne combattent pas déjà vont le prendre d'un autre angle. Probabilité : `TradeChance`.

**Choix des positions.** Les points sont tirés sur la navigation et notés selon :
- la distance idéale de l'arme ;
- la vue sur l'ennemi ou la couverture ;
- l'exposition ;
- la présence des alliés (pas d'agglutinement) ;
- la longueur du trajet.

Lot 18 : les **points `BotCover` de la map** (murets, caisses, fenêtres des étages) sont aussi candidats, avec un petit bonus. Le bot vérifie qu'il peut les atteindre à pied.

**Rôles**, selon la classe :

| Classe | Rôle | Comportement |
|---|---|---|
| Éclaireur | *Rusher* | Combat à 5-16 m, contourne davantage. |
| Assaut | *Rifleman* | Combat à 12-32 m. |
| Sniper | *Anchor* | Combat à 25-60 m, tient ses angles et ne pousse pas. |

## 5. Les quatre difficultés

Toutes les valeurs sont dans `DA_SF_Balance` (`Variant_Shooter/Data`). Les PV, les dégâts et les armes sont les mêmes pour toutes les difficultés.

### Réflexes et visée

| Paramètre | FACILE | NORMAL | DIFFICILE | ÉLITE |
|---|---|---|---|---|
| Temps de réaction (s) | 0,60 | 0,35 | 0,24 | 0,18 |
| Erreur de visée initiale → stabilisée (°) | 9 → 3,2 | 7 → 2,0 | 4,5 → 0,9 | 3,8 → 0,65 |
| Temps de stabilisation (s) | 1,4 | 0,9 | 0,45 | 0,35 |
| Pénalité cible mobile (°) | 4 | 2 | 0,8 | 0,55 |
| Probabilité de viser la tête | 0 | 4 % | 14 % | 20 % |
| Rafale / pause (s) | 0,9 / 0,6 | 0,6 / 0,4 | 0,5 / 0,22 | 0,45 / 0,18 |
| Demi-angle de vision (°) | 55 | 65 | 75 | 80 |

### Perception

| Paramètre | FACILE | NORMAL | DIFFICILE | ÉLITE |
|---|---|---|---|---|
| Vitesse de repérage | 1,6 | 2,4 | 3,4 | 4,2 |
| Distance de repérage à mi-vitesse (m) | 18 | 24 | 30 | 36 |
| Mémoire d'un ennemi perdu (s) | 4 | 6 | 8 | 10 |
| Erreur d'ouïe (cm par 10 m) | 450 | 300 | 220 | 150 |

### Tactique

| Paramètre | FACILE | NORMAL | DIFFICILE | ÉLITE |
|---|---|---|---|---|
| Intervalle de décision (s) | 1,2 | 0,9 | 0,6 | 0,45 |
| Contournement | 0 | 15 % | 35 % | 55 % |
| Changement de position de tir après (s) | jamais | 5 | 3,5 | 2,6 |
| Soutien d'un allié | 10 % | 35 % | 60 % | 85 % |
| Pré-visée d'un angle | 0 | 25 % | 60 % | 85 % |
| Accroupi derrière un muret | 0 | 20 % | 50 % | 70 % |
| Évitement des zones exposées | 0 | 0,3 | 0,6 | 0,85 |
| Couverture si blessé (sous X % PV) | 15 % (30 %) | 45 % (45 %) | 80 % (55 %) | 90 % (60 %) |
| Se tourner vers un tir reçu | 25 % | 60 % | 95 % | 100 % |

### Comportements du Lot 18

| Paramètre | FACILE | NORMAL | DIFFICILE | ÉLITE |
|---|---|---|---|---|
| Pas latéral en tirant | 0 | 15 % | 40 % | 65 % |
| Pousser un ennemi blessé ou qui recharge | 5 % | 20 % | 45 % | 75 % |
| Se couvrir sous le feu (en bonne santé) | 5 % | 25 % | 50 % | 65 % |
| Recherche d'une cible perdue dans sa direction | 0 | 0,3 | 0,7 | 1,0 |
| Discipline de voie | 0,2 | 0,5 | 0,7 | 0,85 |
| Réponse à la mort d'un allié | 0 | 25 % | 55 % | 85 % |

En résumé :
- **FACILE** : lent, imprécis, simple. Il ne contourne pas et ne poursuit pas.
- **NORMAL** : équilibré.
- **DIFFICILE** : bonnes couvertures, réactions rapides, contournements.
- **ÉLITE** : agressif et coordonné.
  - Il punit les rechargements et les blessures.
  - Il répond à la mort d'un allié.
  - Il se décale en tirant et se répartit sur les voies.
  - Il reste humain : 0,18 s de réaction et une erreur de visée jamais nulle.

## 6. Statistiques et tests

Le contrôleur expose des compteurs, appelables en Python dans le jeu :
- `GetSpotCount`, `GetMeanSpotTime` ;
- `GetFlanks`, `GetRepositions`, `GetRetreats`, `GetSupports`, `GetInvestigations`, `GetCoverTakes` ;
- Lot 18 : `GetPushes`, `GetSearches`, `GetStrafes`, `GetSuppressedCovers`, `GetTrades`, `GetCoverPointPicks`, `GetLaneIndex`.

La sonde `Tools/Tests/lot18_probe.py` les relève :
- partie `aimatch` : match de 9 bots, distance parcourue, bots bloqués, éliminations, FPS ;
- partie `duel` : un bot contre le joueur invulnérable à 20 m, avec le temps de repérage, le premier coup au but et la précision.

## 7. Lot 20, couverts, étages et voies

### Ce que les mesures montraient

Sur les traces des matchs de 300 secondes de la carte R4, les bots passaient 0,3 % de leur temps à l'étage, la voie du milieu concentrait les deux tiers des éliminations et un bot restait parfois dix secondes contre le pied d'un rocher.

### Étages

Un point de patrouille était jugé atteint à 6 m en plan. Depuis le pied d'un escalier, la pièce du dessus était donc atteinte et le bot repartait sans monter. Un point n'est maintenant atteint que sur son étage, à moins de 1,8 m de hauteur d'écart.

Les points des étages portent le tag `BotHigh`, posé par le builder sur les points dont le nom finit par `UF` ou `Up` suivi d'un chiffre. Un bot qui choisit un tel point va jusqu'à une fenêtre de cet étage (un point de couverture de la carte à la même hauteur), s'y arrête et regarde dehors. Un tireur d'élite tient la fenêtre 12 à 18 secondes et cherche ces points en priorité, les autres la tiennent 5 à 9 secondes et montent de temps en temps. Pendant ce guet l'intention affichée est `Watch` et le chien de garde d'inactivité ne le dérange pas. Les tours de la voie A ont reçu un point de patrouille à l'étage, elles n'en avaient pas.

### Position de tir derrière un couvert

Au contact, un bot à plus de 7 m de son ennemi cherche une position de tir derrière quelque chose de bas, dans un rayon de 9 m. Une telle position laisse voir sa tête depuis l'ennemi et cache ses genoux. Il s'y rend en tirant, tire debout, et se baisse pour recharger. S'il est touché derrière ce couvert, il se baisse une à deux secondes au lieu de rester debout dans le tir. Il ne fait plus de pas de côté hors du couvert qu'il tient. La chance de chercher cette position suit la difficulté (`Cover Chance` multipliée par 1,35).

`FindTacticalPoint` indique maintenant si le point choisi est un couvert bas.

### Voies

À nombre égal, les deux voies de côté se remplissent avant celle du milieu. Avec cinq bots par équipe cela donne deux, un et deux. La voie du milieu est le chemin le plus court entre les bases et tous les combats y dérivent.

### Bots retenus sur place

La capsule des bots passe de 55 à 40 cm de rayon. Celle du personnage de base est large pour garder la caméra du joueur loin des murs, alors que la navigation est taillée à 35 cm des obstacles. Là où un chemin longeait le pied d'un rocher ou un angle, le bot était retenu et marchait sur place. Les tirs touchent toujours les corps physiques du bot, pas cette capsule.

En complément, un bot qui suit un chemin sans avancer pendant une seconde et demie saute en arrière et de côté, vers un sol où il peut se tenir, puis prend un nouveau chemin. Le secours précédent attendait deux fois le délai d'inactivité de la difficulté, soit cinq secondes en Normal, et ne sautait qu'à la seconde tentative.

Une correction par la carte a été essayée puis retirée. Fermer la navigation autour du pied des rochers fermait aussi le passage le long de la paroi ouest et un trajet entre les bases.

Au Lot 24, les dix huit formations rocheuses de R4 ne portent plus aucun personnage. Le personnage ne peut plus y poser le pied et leur pente compte comme impraticable (`fix_rocks.py` et le constructeur de R4). Le joueur automatique montait sur le rocher A_C4 jusqu'à 1,4 m au dessus de la navigation et devait s'en dégager. Contre ce rocher, la capsule ne monte plus que de 9 à 12 cm, avec le sol, au lieu de 49 à 51 cm sur son flanc. La navigation n'a pas changé.

Au Lot 24, sur Varnovo, deux bots sont restés dix secondes au même endroit derrière la chicane d'une base. Ils longeaient une rangée de murs en T, montés sur le pied de 46 cm, et butaient au joint de deux segments. Le saut partait vers le côté où la navigation existe à 1,5 m, qui était l'autre côté du mur, et le bot retombait sur le pied. Le saut ne garde plus qu'une direction libre à la taille et aux genoux, en essayant l'arrière en diagonale des deux côtés, l'arrière, puis les deux côtés. Cela ne suffisait pas, le chemin suivant ramenait le bot au même piège, jusqu'à dix sauts de suite. La navigation prend le pied d'un mur en T pour une marche et passe à 35 cm du mur, au dessus du pied. Sur Varnovo, chaque rangée de murs en T des bases et des limites a maintenant une bande sans navigation de 1,10 m de chaque côté de sa ligne (`twall_row` dans `build_varnovo.py`), et les chemins passent à côté du pied. Les murs en T de R4 et de Dockside n'ont pas changé.

### Laisser passer le joueur

Les bots n'ont pas d'évitement entre personnages et un joueur ne pousse pas la capsule d'un allié. Au Lot 24, la revue des matchs du profil moyen montrait un allié posté collé au joueur, sa tête ou son dos dans un quart de l'image, et le joueur bloqué contre lui jusqu'à cinq fois en six secondes. Un allié bot que le joueur pousse, son entrée de déplacement tournée vers le bot à moins de 1,3 m, ou qu'il regarde à moins d'un mètre fait maintenant un pas de côté (`MakeWayForPlayer` dans `ShooterAIController.cpp`). Le cerveau du bot le vérifie dix fois par seconde avant ses décisions. Le pas fait 1,7 m du côté de la ligne du joueur où se trouve déjà le bot, puis l'autre côté, puis en avant, en gardant un point libre à la taille et aux genoux et sur la navigation. Ses décisions attendent la fin du pas, 1,5 seconde au plus, sa visée et son tir continuent. La fuite devant une frappe aérienne passe toujours avant.

Dans le paquet, sur sept matchs de 21 minutes, 27 pas de côté, et un allié à moins de 1,1 m devant les yeux du joueur 0,19 % du temps contre 0,27 % sans la règle dans la même compilation. L'écart est faible, ces cas étaient déjà rares, mais dans le match de Varnovo filmé à chaque image les deux alliés venus devant le joueur sortent de l'image en 0,2 à 0,4 seconde. La commande de console `sf.Bots.MakeWay 0`, ou la variable `SF_BOTS_MAKEWAY=0` au lancement, rend l'ancien comportement pour comparer. Le contrôleur compte ses pas (`GetYields`).

### Interrupteur de comparaison

La commande de console `sf.Bots.CoverAndWatch 0` coupe les positions de tir derrière couvert, les baissés, le guet aux fenêtres et le remplissage des voies de côté. Elle sert à mesurer le même match avec et sans. La sonde l'envoie quand la variable `SF_AI_BASELINE` vaut 1.

### Mesures en jeu

Matchs de 9 bots en difficulté Normal sur `L_QuarryOutpost_R4`, partie `aimatch` de `Tools/Tests/lot19_probe.py`. Les compteurs sont maintenant additionnés sur toutes les vies, car le contrôleur d'un bot disparaît avec lui et les compteurs lus en fin de match ne valaient que pour les vivants.

| Mesure | Avant la phase 6, 300 s | Comportements coupés, 200 s | Match final, 300 s |
|---|---|---|---|
| Temps passé à l'étage | 0,3 % | 1,4 % | 3,2 % |
| Bots vus à l'étage | non compté | 6 | 13 |
| Éliminations par voie A, B, C | 18, 69, 20 | 10, 27, 24 | 10, 55, 35 |
| Bot inactif plus de 10 s | 0 | 1 | 0 |
| Positions de tir derrière couvert | sans objet | 0 | 33 |
| Guets tenus à une fenêtre | sans objet | 1 | 3 |
| Baissés derrière un couvert | sans objet | 0 | 2 |
| Sauts de déblocage | non compté | 2 | 5 |
| Éliminations par équipe | 53 et 54 | non relevé | 48 et 51 |
| Images par seconde | 96,6 | 101,8 | 96,5 |

Un autre match de 300 secondes, joué juste avant la réduction de la capsule, a donné 17, 32 et 40 éliminations par voie et 4,3 % du temps à l'étage. La répartition entre les voies varie donc beaucoup d'un match à l'autre.

Ce qui reste faible. La part du temps de combat où les genoux du bot sont cachés de sa cible ne bouge pas, 53 % avec les comportements et 51 % sans. Cette mesure est trop large, un pli de terrain suffit à la remplir, et les combats en Normal sont courts, le bot est souvent mort ou vainqueur avant d'atteindre son couvert. Les baissés sont rares pour la même raison. Cinq sauts de déblocage subsistent sur 300 secondes, à des endroits isolés. Le joueur de test est invulnérable et attire des tirs, ce qui fausse un peu l'équilibre entre équipes.

## 8. Lot 22, jeu en équipe

### Ce qui manquait

Jusqu'au Lot 21 chaque bot décidait seul. Deux bots voyaient le même ennemi sans se le dire, personne ne gardait un drapeau pris, et rien ne distinguait un bot d'un autre dans son équipe. Le Lot 22 ajoute une couche d'équipe, `UShooterSquadSubsystem`, un sous-système du monde qui tourne deux fois par seconde dans les modes par équipes. L'équipe propose, chaque bot se bat toujours d'abord pour sa vie.

### Rôles

Chaque équipe a des sièges. Un bot qui réapparaît reprend le siège, donc le rôle, du bot tombé.

| Siège | Rôle | Ce qu'il fait |
|---|---|---|
| 1 | Assaut | va le premier sur l'objectif ou dans la voie du combat |
| 2 | Soutien | reste près d'un assaut, le couvre, tient l'ennemi à couvert par son tir |
| 3 | Flanc | prend une autre voie pour arriver sur le côté de l'ennemi |
| 4 | Défense | garde ce que l'équipe tient, un drapeau ou sa moitié de carte |
| 5 | Assaut | comme le premier |

Un tireur d'élite prend de préférence la défense et un bot armé court le flanc.

### Ordres

En Domination l'équipe choisit un drapeau à prendre et le garde d'une mise à jour à l'autre. Les assauts et le soutien y vont ensemble, le flanc le contourne par `FindFlankPoint`, la défense reste sur un drapeau tenu. Quand un drapeau de l'équipe est en train d'être pris, les deux bots les plus proches reçoivent l'ordre de le reprendre.

En match à mort par équipe chaque équipe a une voie de poussée. Elle en change toutes les 40 à 60 secondes, du centre vers le côté où ses bots signalent le plus d'ennemis, puis retour au centre, et les deux équipes n'ouvrent pas sur la même voie. Le premier assaut et le soutien tiennent cette voie. Le flanc prend une des deux autres, changée toutes les 35 à 55 secondes. Le second assaut prend la troisième, avec la défense derrière lui dans la moitié de carte de sa base.

Cette répartition vient d'une mesure. Avec la seule règle « pousser là où l'on voit le plus d'ennemis », les deux équipes restaient au centre tout le match. Sur Quarry Outpost R4 la voie centrale tenait 60 à 70 % des bots et la voie des bâtiments 17 à 20 %, contre 41 et 37 % au Lot 21, et une élimination sur 24 seulement avait lieu dans cette dernière.

L'attaque d'un drapeau tenu par l'ennemi part en vague. Les attaquants qui arrivent s'arrêtent à 24 m du drapeau, à couvert de lui quand un couvert existe, et y vont ensemble quand trois d'entre eux sont là, ou neuf secondes après le premier. Envoyés un par un à leur retour de réapparition, ils tombaient un par un devant les trois bots postés sur le drapeau, et l'équipe en tête le restait. L'équipe choisit aussi le drapeau le moins gardé plutôt que le plus proche, chaque garde ennemi comptant pour 18 m de distance de plus.

En Domination, une équipe qui tient tous les drapeaux poste un bot sur chacun, le plus proche. Regroupée sur un seul drapeau elle gardait les trois pendant une minute entière et le match était joué, 61 à 18 dans la série de mesure. L'équipe qui n'a plus rien doit pouvoir en reprendre un en y venant ensemble.

### Ce que les bots se disent

Un bot qui voit un ennemi le signale à son équipe une fois par seconde. Ses alliés à moins de 45 m l'apprennent une demi-seconde plus tard et vont voir, sans connaître la position exacte au delà de ce signalement. Aucun bot ne voit à travers un mur, le signalement remplace seulement ce qu'un joueur entendrait à la radio.

En Domination l'ordre de l'équipe passe avant un ennemi seulement connu, c'est à dire perdu de vue, entendu ou signalé. Le bot garde son drapeau ou continue vers celui qu'on lui a donné, sauf si cet ennemi est à moins de 14 m. Cette règle corrige un effet des signalements eux mêmes. Un bot sait presque toujours qu'un ennemi est quelque part, il quittait donc son drapeau pour aller voir. Dans les matchs à gros écart les deux équipes faisaient autant d'éliminations, 33 contre 29 pour un score de 61 à 27, mais une seule tenait les drapeaux.

### Tirs de suppression, couvert et sorties de couvert

Quand sa cible vient de passer derrière un obstacle, un bot de soutien tire une courte rafale sur l'endroit où elle a disparu. Les autres rôles le font une fois sur trois. Un bot blessé reste derrière son couvert le temps que sa vie remonte, puis ressort vers un point d'où il voit sa cible.

La vie remonte seule, pour le joueur comme pour les bots, après 4,5 secondes sans dégât et à raison de 22 points par seconde.

### Frappe aérienne

La fonction `Launch` de `AShooterAirstrike` annonce la ligne de ses explosions au sous-système, cinq zones de 7,6 m de rayon qui se chevauchent le long de la ligne. Les ennemis de celui qui l'a appelée quittent ces zones avant l'impact. Les vitres des fenêtres proches cassent.

La fuite a été mesurée par la partie `strikeflee` de la sonde, trois ennemis posés sur la ligne d'une frappe appelée par le joueur. Au premier essai un seul en sortait avant la première explosion, et deux étaient tués. Trois défauts expliquaient cela. Un bot ne pesait l'alerte qu'à sa décision suivante, jusqu'à 1,1 seconde plus tard en Normal sur les 2,6 secondes d'alerte. Il fuyait à l'opposé du centre du premier cercle trouvé, ce qui pouvait l'envoyer le long de la ligne, dans le cercle suivant. Et un bot accroupi derrière un couvert attendait la fin de son accroupissement. Maintenant une nouvelle alerte avance la décision au temps de réaction du bot, la fuite va vers la sortie la plus proche de toutes les zones (`GetDangerExits`, seize directions, un point de navigation hors de toute zone), et elle passe avant tout le reste. Sur deux essais depuis deux endroits différents, trois bots sur trois puis deux sur trois sont sortis vivants.

### Équité envers le joueur

Trois règles gardent le match jouable sans changer les dégâts ni la vie de personne.

Un nombre limité de bots visent le joueur avec toute leur précision en même temps, un seul en Facile et en Normal, deux en Difficile, trois en Élite. Les autres tirent plus large (`UnfocusedAimScale`). Le joueur n'est plus abattu en une seconde par un feu croisé. Un joueur qui a 4 éliminations d'avance sur ses propres morts attire un bot de plus (`ExtraFocusHolders`), deux en Normal au lieu d'un, tant que cette avance dure.

L'équipe menée vise un peu mieux et celle qui mène un peu moins bien, selon l'écart de score rapporté à la limite (`LeadWeight`, bornes 0,7 à 1,4 sur l'erreur de visée). Les bots de l'équipe du joueur compensent aussi son bilan, éliminations moins morts (`PlayerNetWeight`). Ses propres duels ne sont pas touchés.

Un joueur qui ne bouge ni ne tire depuis 25 secondes compte comme absent. Son équipe est aidée de la même façon tant que cela dure.

Cette règle du bot de plus vient des séries de match à mort par équipe. Par bot les deux équipes faisaient jeu égal, 54 éliminations chacune en six minutes sans le joueur. Mais un joueur à deux éliminations pour une mort donnait à son équipe 3 à 6 points d'avance du début à la fin, et elle gagnait 13 matchs sur 15, tous serrés. Deux réglages n'y ont rien changé et ont été retirés, une visée plus large pour ses coéquipiers, puis un délai de réapparition selon l'écart comme en Domination, qui donnait au contraire plus de cibles à l'équipe en tête. Le bot de plus agit sur la cause, le joueur est tenu en respect et son équipe gagne 2 matchs sur 5.

En Domination une quatrième règle s'ajoute, le délai de réapparition des bots suit l'écart de score (`RespawnScale`). Il est de 5 secondes à égalité. Les bots de l'équipe menée reviennent plus vite, jusqu'à 2,5 secondes, ceux de l'équipe qui mène plus lentement, jusqu'à 8 secondes, à raison de 1,8 fois l'écart rapporté à la limite de score. Le délai du joueur ne change jamais. La raison est dans le mode lui même. Le score vient des drapeaux tenus, donc du nombre de bots près d'eux, et la visée ne suffisait pas à ramener une équipe. Dans la série qui a précédé cette règle les échelles de visée étaient à leurs bornes et trois matchs sur cinq finissaient à plus de 20 points d'écart.

Une cinquième règle porte le rattrapage jusqu'aux réflexes (`ReflexScale`). La même échelle que la visée multiplie le temps de réaction des bots et divise leur vitesse de repérage, bornée de 0,7 à 1,3 en match à mort par équipe et de 0,85 à 1,15 en Domination, où le délai de réapparition fait déjà le gros du travail. En Normal la réaction va ainsi de 0,31 à 0,59 seconde. La visée seule ne suffisait pas sur Dockside, où l'on se bat à quelques mètres et où le premier qui tire gagne, quelle que soit sa visée. L'équipe du joueur y gagnait 9 matchs par équipe sur 10, elle en gagne 5 sur 10 avec cette règle. En Domination, les bornes de 0,7 à 1,3 corrigeaient trop, 1 victoire sur 5 sur Dockside et une vie moyenne du joueur de 22 secondes, d'où des bornes plus étroites dans ce mode.

### Météo

Sur une carte qui a un acteur météo (`AShooterWeather`), sa valeur `BotSightScale` dit comment les bots y voient. Sur Dockside, de nuit sous la pluie, elle vaut 0,7. Elle multiplie la portée de vue des bots et la vitesse à laquelle ils reconnaissent un ennemi. Un tir trahit toujours son auteur, la météo ne change rien pour le joueur. Avant cette règle la durée de vie moyenne du joueur automatique sur Dockside était de 24,4 secondes en match par équipe et de 23,1 en Domination, sous les 25 secondes du critère. Elle est passée à 34,5 et 26,5 secondes.

### Compteurs et interrupteurs

Le contrôleur expose `GetSquadRoleName`, `GetCalloutsHeard`, `GetSuppressions`, `GetPeeks`, `GetCoverHeals`, `GetDangerEscapes`, `GetBuddyMoves`, `GetOrderedMoves`, `GetWaveWaits` et `GetOrdersKept`. Le sous-système expose `DescribeOrders`, `GetReportCount`, `GetDangerCount`, `GetAimErrorScale`, `GetReflexScale`, `GetRespawnScale`, `GetExtraFocusHolders`, `GetWaveCount`, `GetDangerExits` et `IsPlayerInactive`. Le contrôleur donne aussi `GetWeatherSightScale`. `SetOrdersEnabled` et `SetBalanceEnabled` coupent les ordres et l'équilibrage pour comparer le même match avec et sans.

### Réapparitions

Un point de réapparition en vue d'un ennemi, ou à moins de 15 m de l'un d'eux, est un dernier recours. Il passe après tous les autres points, quels que soient la rotation et les usages récents (`ScoreSpawnPoint` de `AShooterGameMode`). Avant cette règle la pénalité de distance était presque nulle à 11 m, et deux réapparitions sur 74 arrivaient à moins de 12 m d'un ennemi depuis que les bots poussent en équipe. Après, aucune sur 76. La limite était d'abord de 12 m. Elle est passée à 15 m après un test sur Dockside, un joueur posté dans la base adverse voyait encore 4 réapparitions sur 34 arriver à 13 m de lui, derrière un mur.

### Mesures en jeu

Les réglages ont été jugés sur des séries de cinq matchs joués en entier par le joueur automatique, niveau 0,5, sur Quarry Outpost R4 avec 9 bots en Normal. La limite de score est de 30 en match à mort par équipe et de 60 en Domination. Un match est serré quand l'écart final fait moins de 30 % du score du vainqueur. Les scores donnent l'équipe du joueur puis l'autre.

Le premier tableau suit les réglages dans leur ordre. Chaque ligne ajoute une règle à la précédente, sauf les deux qui ont été retirées.

| Série | Ce qui change | Scores | Serrés | Résultat |
|---|---|---|---|---|
| Domination f | ordres d'équipe seuls | 60-56, 62-30, 61-42, 60-33, 42-61 | 1 sur 5 | 4 gagnés, 1 perdu |
| Domination g | attaque par vagues | 61-55, 51-62, 61-27, 61-30, 52-61 | 3 sur 5 | 3 gagnés, 2 perdus |
| Domination h | ordre de l'équipe avant l'ennemi signalé | 61-40, 60-37, 60-32, 60-60, 45-60 | 2 sur 5 | 3 gagnés, 1 nul, 1 perdu |
| Domination i | délai de réapparition selon l'écart | 60-60, 59-60, 60-58, 55-62, 61-57 | 5 sur 5 | 2 gagnés, 1 nul, 2 perdus |
| Match par équipe i | mêmes règles | 30-28, 30-28, 30-26, 30-22, 27-30 | 5 sur 5 | 4 gagnés, 1 perdu |
| Match par équipe j | coéquipiers du joueur moins précis, retiré | 30-26, 30-27, 30-23, 30-24, 30-26 | 5 sur 5 | 5 gagnés |
| Match par équipe k | délai de réapparition dans ce mode aussi, retiré | 30-23, 30-21, 30-29, 30-28, 30-22 | 4 sur 5 | 5 gagnés |
| Match par équipe l | un bot de plus sur le joueur en avance | 28-30, 24-30, 26-30, 30-26, 30-29 | 5 sur 5 | 2 gagnés, 3 perdus |

Avec la règle de la série h, l'intention d'aller voir un ennemi signalé est passée de 18,5 % à 3,9 % du temps des bots en Domination, celle de prendre un drapeau à 37 % et celle de le garder à 30 %.

Le second tableau donne les règles finales, avec le joueur puis avec un joueur qui ne fait rien. Le rythme est celui du joueur automatique, temps moyen entre deux combats, plus longue période sans contact et durée de vie moyenne.

| Série | Scores | Serrés | Résultat | Rythme |
|---|---|---|---|---|
| Match par équipe | 28-30, 24-30, 26-30, 30-26, 30-29 | 5 sur 5 | 2 gagnés, 3 perdus | 7,1 s, 16,8 s, 27,8 s |
| Domination | 60-43, 60-55, 60-57, 60-55, 60-53 | 5 sur 5 | 5 gagnés | 8,1 s, 25,1 s, 27,1 s |
| Match par équipe, joueur inactif | 29-30, 29-30, 30-27, 27-30, 30-26 | 5 sur 5 | 2 gagnés, 3 perdus | sans objet |
| Domination, joueur inactif | 60-57, 60-60, 57-61, 59-60, 49-62 | 5 sur 5 | 1 gagné, 1 nul, 3 perdus | sans objet |

Sur ces vingt matchs, vingt sont serrés. L'équipe du joueur en gagne 10, en perd 9 et fait un nul. Les critères de rythme sont tenus dans les deux séries où le joueur joue.

Une réserve reste. La part de victoires de l'équipe du joueur devait tenir entre 35 et 65 %. Elle y est sur l'ensemble et par mode, 4 sur 10 en match par équipe, 6 sur 10 et un nul en Domination, mais pas dans chaque série de cinq, 5 sur 5 en Domination avec le joueur et 1 sur 5 sans lui. Cinq matchs décidés à quelques points ne disent pas plus. Une équipe qui gagne une fois sur deux sort de cette fourchette plus d'une série sur trois, puisqu'il lui faut exactement 2 ou 3 victoires. Aucun réglage n'a été fait sur ces deux séries.

Ces deux tableaux datent d'avant la météo et les réflexes. Le troisième donne les règles finales de la fin du lot, toutes les règles ci-dessus, sur les deux cartes et avec le joueur. Il compte trente matchs. Le rythme est le temps moyen entre deux combats, la plus longue période sans contact et la durée de vie moyenne.

| Série | Matchs | Serrés | Victoires de l'équipe du joueur | Rythme |
|---|---|---|---|---|
| Quarry Outpost R4, match par équipe | 10 | 9 | 8 | 7,2 s, 17,4 s, 25,1 s |
| Dockside, match par équipe | 10 | 10 | 5 | 7,7 s, 33,8 s, 26,7 s |
| Quarry Outpost R4, Domination | 5 | 5 | 3 | 6,8 s, 14,7 s, 27,5 s |
| Dockside, Domination | 5 | 3 | 4 | 8,0 s, 24,9 s, 26,8 s |

Les critères de rythme sont tenus partout, la vie moyenne dépasse 25 secondes dans les quatre séries. L'équipe du joueur gagne 20 matchs sur 30, soit 67 %, au dessus de la fourchette de 35 à 65 % visée, et 8 sur 10 en match par équipe sur R4. Cinq réglages ont été essayés sur ce point. Trois ont été retirés faute d'effet ou parce qu'ils dégradaient autre chose, des coéquipiers moins précis, le délai de réapparition en match par équipe et une aide plus douce à l'équipe d'un joueur absent. Deux sont restés, le second bot sur un joueur en avance et les réflexes. L'écart qui reste tient au joueur automatique lui même, qui fait plus de 1,5 élimination par mort quand un bot en fait une. Un joueur plus faible gagnerait moins souvent. Il faudra juger l'équilibre manette en main.

Pour refaire ces mesures, `Tools/Automation/run_series.ps1` avec `-Mode TDM` ou `-Mode DOM`, `-Count 5` et `-Idle` pour le joueur inactif. Le document `Docs/AutoPlay.md` décrit le joueur automatique et ses critères.

## 9. Lot 23, un joueur humain et la voie des bâtiments

### Équité envers un joueur humain

Le Lot 22 jugeait l'équilibre avec un seul joueur automatique, meilleur qu'un bot. Le Lot 23 lui donne trois niveaux, débutant, moyen et bon (`Docs/AutoPlay.md`), et règle le jeu pour le niveau moyen. Avec les règles du Lot 22, le profil moyen vivait 19,1 secondes en moyenne sur R4 en match par équipe, loin des 25 secondes visées.

Une règle de plus le permet sans toucher aux dégâts ni à la précision finale. Un bot qui prend le joueur pour nouvelle cible réagit plus lentement et stabilise sa visée plus lentement que face à un autre bot (`PlayerReactionScale` et `PlayerSettleScale` des difficultés, lus par `AShooterNPC`). Le temps de réaction est multiplié par 1,5 en Facile, 1,45 en Normal, 1,15 en Difficile et 1 en Élite, le temps de stabilisation par 1,9, 1,8, 1,25 et 1. Un joueur surpris a ainsi le temps de se tourner et de répondre, un bot qui le tient en joue depuis une seconde tire aussi juste qu'avant.

Sur 36 matchs, trois profils, deux cartes et deux modes, le profil moyen gagne 6 matchs sur 12 avec 25,7 secondes de vie moyenne, le débutant 9 sur 12 avec 25,2 secondes et 1,36 élimination par mort, le bon 9 sur 12 avec 28,3 secondes et 2,33. Le résultat d'un match tient surtout aux huit bots, l'écart entre débutant et moyen est dans le bruit de douze matchs. Ce qui suit le niveau du joueur, ce sont ses éliminations par mort et sa durée de vie.

### Réapparitions réparties sur les voies

Dans un match par équipe, les bots d'une équipe reviennent répartis sur les trois voies de la carte (`ScoreSpawnPoint` de `AShooterGameMode`). Un point situé dans une voie où l'équipe a peu de vivants passe avant un point d'une voie pleine, de 180 points par combattant d'écart à la part d'un tiers, bornés de moins 1,5 à plus 2 combattants. Le joueur n'est pas concerné, ni la Domination, et les règles de sécurité restent devant, un point en vue d'un ennemi ou à moins de 15 m de lui passe toujours en dernier.

La raison vient des positions des bots relevées sur six matchs de six minutes sur R4. Le lieu de réapparition décide de la vie d'un bot. Né sur un point de l'ouest de la base, il passe 2 à 6 % de sa vie dans le tiers est de la carte, né sur un point de l'est, 40 à 55 %. Une vie dure 25 secondes, trop peu pour traverser la carte, et l'ordre de voie de l'escouade restait sans effet. La poussée d'une équipe était sur la voie des bâtiments jusqu'à 57 % du temps alors que ce tiers n'avait que 10 % des bots. Le choix du point favorisait la proximité de l'action et des alliés, au centre, et les trois points de l'est ne servaient qu'à 23 % des vies au lieu de 37,5 %. Avec la règle ils en servent 45 %, et le tiers est reçoit 20 à 29 % des bots au lieu de 10 à 14 %.

Un premier essai donnait un bonus au point de la voie de l'ordre du bot. Il ne pouvait rien faire, le contrôleur d'un bot qui revient est créé après son corps et l'ordre n'existe pas encore quand le point est choisi.

### Frontière des voies de R4

La frontière entre la voie centrale et la voie des bâtiments, que les bots lisent sur la carte (`BotLaneBoundary_B_C`), passe au front ouest du complexe et non plus au pied du talus. La rue entre le talus et le complexe, ouverte sur le centre, était la voie des bâtiments pour les bots, qui la patrouillaient et s'y battaient hors du complexe.

### Fuite devant une frappe aérienne

Le contrôle de la fuite échouait une fois sur deux à trois depuis le Lot 22. Le test relève maintenant toutes les 0,2 seconde, pour chaque ennemi, sa distance à la ligne, sa vitesse, son intention et son but. Les bots partaient à 6 m/s mais s'arrêtaient vers 7,1 m de la ligne, dans la zone de 7,6 m qu'on leur dit de quitter, et ne repartaient qu'à la fuite suivante, 1,5 seconde plus tard. Leur but n'était qu'à 8,1 ou 8,3 m. La marge de 2,5 m au delà du bord était prise en diagonale, puis la projection sur la navigation rapprochait le point. Le bot s'arrête dès qu'il touche son but, 80 cm plus sa capsule avant lui.

Trois changements ont été gardés. La sortie est posée 4,5 m au delà du bord. Elle doit rester hors de toute zone 1,5 m en deçà, du côté d'où vient le bot, sans quoi la suivante est prise. Le bot s'arrête à 50 cm de son but. Et une fuite en cours n'est plus interrompue par la décision suivante tant que le bot est dans une zone. Arrivé mais encore dedans, il en replanifie une aussitôt. Choisir la sortie au plus court chemin parmi les six plus proches a été essayé puis retiré, avec deux échecs sur cinq. Le contrôle passe quinze fois sur quinze, et le bot le plus éloigné est à 9,4 à 15,7 m au premier impact au lieu de 7,1 à 13,6. Dans ce scénario, deux bots sur trois restent dans la zone, pris dans un passage le long de la ligne d'où 2,6 secondes ne suffisent pas à sortir. Ils sont hors de portée des dégâts, la frappe en touche zéro ou un.

### Accesseurs de test

Le sous-système expose `GetFocusLane` et `GetFlankLane`, la voie de la poussée et celle du flanc de chaque équipe, relevées par la sonde `aimatch` (champ `focus`). Le contrôleur d'un bot expose `GetIntentGoal` et `IsFollowingPath`, relevés par la sonde `strikeflee`.
