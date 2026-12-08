"""
Strike Force - Lot 24: the demo media of Docs/Media, made from the matches filmed in the packaged game
(Tools/Automation/film_match.ps1) with Tools/Tests/make_media.py. Every window below was chosen by looking at the frames
of the films (contact sheets of make_media.py frames and sheet).

    python Tools/Tests/make_lot24_media.py [clips] [montage] [gifs] [sheets]

Films used (D:/StrikeForce_Storage/Work/Lot24/films), made again in the cycle 25 of the improvement loop with the red dot
sight made again for the view through it: film_town_f (Varnovo, team match, PA-12 pump shotgun), film_towndom_i (Varnovo,
Domination, MLR-46 machine gun), film_dock_i (Dockside, team match, assault rifle and its holographic sight, whose reticle
shares the material of the dot) and film_r4_k (Quarry Outpost R4, Domination, MLR-46). At the end of the improvement loop
(cycle 49 sources) film_r4_fin and film_towndom_fin replace film_r4_k and film_towndom_i, whose machine gun reloads showed
a thin black arc (cycle 32).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_media as m  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "Docs", "Media")
WORK = r"D:\StrikeForce_Storage\Work\Lot24\media_raw\montage"

# the clips: (file, film, start s, length s, what happens)
CLIPS = [
    # Lot 24, cycle 22: the four films made again with the clip pose of the reloads, the pose of the machine gun, the local
    # shadow contrast of Dockside, the ceiling fixtures and the door leaves of Varnovo, and the slides of the automatic
    # player along what holds it instead of its jumps
    # film_town_f, cycle 25: from 138.5 s, after the player walked along a T-wall (135 to 136 s)
    ("clip_varnovo_fusil_a_pompe.mp4", "film_town_f", 138.5, 30.0, "the square, two eliminations with the PA-12, the reload shell by shell, the pistol, an elimination and the drone"),
    # film_r4_k, cycle 25: the red dot sight made again (film_r4_j showed three black blocks under its window); from 37 s,
    # after the player brushed a vehicle (36.25 to 36.75 s)
    # Lot 24, end of the improvement loop: film_r4_fin (cycle 49 sources) instead of film_r4_k, whose reload of the machine
    # gun showed a thin black arc at 58.4 s (cycle 32). Window 6 to 35 s, the reload of 26.8 to 31.2 s looked at every
    # 0.12 s, the gun low on the right, no arc
    ("clip_r4_domination_mitrailleuse.mp4", "film_r4_fin", 6.0, 29.0, "flag B through the sight of the MLR-46 by the tank wagon, three eliminations, the drone, flags B and A taken, a reload behind the containers"),
    # film_dock_i, cycle 25: from 46 s to 84.5 s, before the rifle ran dry (no round, no reserve from 88 s, held until 115 s:
    # the automatic player now takes its sidearm, cycle 26)
    ("clip_dockside_nuit.mp4", "film_dock_i", 46.0, 38.5, "night and rain under the cranes, a reload under fire, six eliminations through the holographic sight, drone, air strike, armed drone"),
    # film_towndom_i, cycle 25: the square of the monument, from 105.5 s (an ally and the wall of a kiosk before)
    # Lot 24, end of the improvement loop: film_towndom_fin instead of film_towndom_i (black arc of the machine gun reload
    # at 124.85 s, cycle 32), from 112 s (a door jamb over the left quarter at 111 s), to the armed drone at 151.1 s
    ("clip_varnovo_domination.mp4", "film_towndom_fin", 112.0, 39.8, "the street and the square through the sight, seven eliminations, drone, a reload, flag C taken, the air strike on the square, armed drone"),
]

# the pieces of the montage, in order: (film, start s, length s). Each window looked at frame by frame (sheets of
# make_media.frames_sheet)
PIECES = [
    # from 52.8 s: at 52.5 s the view turned to a container for 0.3 s (a jump to get free in the middle of the fight)
    ("film_dock_i", 52.8, 5.0),      # the quay under the cranes, at night in the rain, an enemy running in, an elimination (title over it)
    ("film_dock_i", 79.0, 5.5),      # two eliminations through the sight by the truck and the sandbags
    ("film_town_f", 149.5, 8.5),     # Varnovo, the PA-12 on the square, an elimination, through the sight, the reload begins
    ("film_r4_fin", 140.6, 7.0),     # Quarry Outpost R4, a fight at the corner of the shops, two eliminations at 5 and 22 m
    ("film_towndom_fin", 139.5, 9.0),  # Varnovo in Domination, the air strike called and falling on the square, eliminations
    ("film_dock_i", 68.0, 9.0),      # Dockside, two eliminations through the sight under the cranes, the air strike called
    ("film_town_f", 161.5, 6.5),     # Varnovo, an enemy at the kiosk through the sight of the PA-12, the pistol, an elimination
    ("film_r4_fin", 150.8, 7.0),     # R4, back to flag B by the tank wagon, an elimination through the sight, the drone earned
    ("film_towndom_fin", 166.0, 9.5),  # Varnovo, flag A, three eliminations, the drone, flag A taken (end card over it)
]

# the GIFs: (file, clip, start s in the clip, length s)
GIFS = [
    ("gif_dockside_visee.gif", "clip_dockside_nuit.mp4", 6.8, 6.0),  # after the turn to a container at 6.5 s
    ("gif_varnovo_fusil_a_pompe.gif", "clip_varnovo_fusil_a_pompe.mp4", 11.5, 6.0),
    # film_r4_fin 14.5 to 20.5 s: an elimination through the sight, flag B taken, its letter turned blue
    ("gif_r4_mitrailleuse.gif", "clip_r4_domination_mitrailleuse.mp4", 8.5, 6.0),
]


def clips():
    os.makedirs(OUT, exist_ok=True)
    for name, film, start, length, _ in CLIPS:
        m.cut(film, start, length, os.path.join(OUT, name))


def montage():
    os.makedirs(WORK, exist_ok=True)
    pieces = []
    for k, (film, start, length) in enumerate(PIECES):
        out = os.path.join(WORK, "piece_%02d.mp4" % k)
        m.cut(film, start, length, out, fades=False)
        pieces.append(out)
    title = m.card(os.path.join(WORK, "card_title.png"), "STRIKE FORCE", "FPS militaire, 5 contre 5 contre des bots")
    end = m.card(os.path.join(WORK, "card_end.png"), "STRIKE FORCE", "Cinq cartes, huit armes, trois modes",
                 ["Fait seul avec Unreal Engine 5.6", "Images et sons tirés du jeu, joué par son joueur automatique"])
    m.montage(os.path.join(OUT, "strike_force_montage.mp4"), pieces, title=title, end=end)


def gifs():
    for name, clip, start, length in GIFS:
        m.gif(os.path.join(OUT, clip), start, length, os.path.join(OUT, name), 640)


def sheets():
    for name in [c[0] for c in CLIPS] + ["strike_force_montage.mp4"]:
        m.sheet(os.path.join(OUT, name), 1.0, os.path.join(WORK, os.path.splitext(name)[0] + "_sheet.jpg"))


if __name__ == "__main__":
    wanted = sys.argv[1:] or ["clips", "montage", "gifs", "sheets"]
    for step in ("clips", "montage", "gifs", "sheets"):
        if step in wanted:
            globals()[step]()
