"""
Strike Force - Lot 25: the demo media of Docs/Media made again from the build of the publication, whose sounds are all
synthesised and from which the content of unknown origin is withdrawn (no AK, no SWAT operator in the films). Made from
the matches filmed in the packaged game (Tools/Automation/film_match.ps1) with Tools/Tests/make_media.py. Every window
below was chosen by looking at the frames of the films (contact sheets of make_media.py frames and sheet).

    python Tools/Tests/make_lot25_media.py [clips] [montage] [gifs] [stills] [cover] [sheets]

Films used (D:/StrikeForce_Storage/Work/Lot25/films), all made with the Development package of Lot 25:
l25_varnovo (Varnovo, team match, Scout class, PA-12 pump shotgun), l25_r4 (Quarry Outpost R4, Domination, Assault class,
MLR-46 machine gun) and l25_dock (Dockside, team match, Assault class and its default rifle). The stills of the maps come
from the tours of the review cameras (film_match.ps1 -Tour), tags l25_tour_r4, l25_tour_dock and l25_tour_town.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# make_media reads its folders when it is imported
os.environ.setdefault("SF_MEDIA_RAW", r"D:\StrikeForce_Storage\Work\Lot25\media_raw")
os.environ.setdefault("SF_MEDIA_FILMS", r"D:\StrikeForce_Storage\Work\Lot25\films")
os.environ.setdefault("SF_MEDIA_JOURNALS", os.path.join(ROOT, "Saved", "Lot25", "package"))
os.environ.setdefault("SF_MEDIA_OUT", os.path.join(ROOT, "Docs", "Media"))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_media as m  # noqa: E402

OUT = os.environ["SF_MEDIA_OUT"]
WORK = os.path.join(os.environ["SF_MEDIA_RAW"], "montage")

# the clips: (file, film, start s, length s, what happens)
CLIPS = [
    # l25_varnovo: from 117 s, the elimination at the bus shelter (120.8 s), the PA-12 empty and the pistol against two
    # enemies on the square (its reload at 129 s), the PA-12 again by the dumpster, two eliminations through its sight
    # (143.6 and 146.1 s), the drone earned and called, the reload shell by shell into a shop; the match ends at 152.7 s
    # l25_r4: from 166.5 s, out of the command post towards flag B between the containers, a fight through the sight of the
    # MLR-46 at the corner of the crusher house (elimination at 181.5 s), the belt reloaded at the tank wagon, an
    # elimination through the sight (188.7 s) and the drone earned, hurt down to 16, flag B taken at 193.5 s (the match
    # ends at 195.0 s, the team at 60 points)
    # l25_dock: from 20 s, out of the gate house at night in the rain, an elimination through the holographic sight
    # (25.4 s), the STOP CHECKPOINT sign through the sight, an ally running past, a second elimination (36.6 s), the
    # magazine emptied and changed; the player dies at 43.8 s
    ("clip_dockside_nuit.mp4", "l25_dock", 20.0, 23.4, "night and rain at the gate house, two eliminations through the holographic sight, the checkpoint, a reload"),
    ("clip_r4_domination_mitrailleuse.mp4", "l25_r4", 166.5, 28.4, "flag B through the sight of the MLR-46, two eliminations, the reload at the tank wagon, the drone, flag B taken and the match won"),
    ("clip_varnovo_fusil_a_pompe.mp4", "l25_varnovo", 117.0, 35.5, "the square, an elimination at the bus shelter, the pistol, two eliminations through the sight of the PA-12 by the dumpster, the drone, the reload shell by shell"),
]

# the pieces of the montage, in order: (film, start s, length s)
PIECES = [
    ("l25_dock", 24.4, 6.6),         # Dockside at night in the rain, the gate house through the holographic sight, an elimination, the checkpoint (title over it)
    ("l25_dock", 79.5, 9.5),         # Dockside under the cranes, enemies running in, an elimination, the reload under fire, an elimination at 4 m
    ("l25_varnovo", 109.3, 6.7),     # Varnovo, the checkpoint through the sight of the PA-12, an elimination, shells loaded
    ("l25_r4", 11.0, 7.0),           # Quarry Outpost R4, Domination, enemies at flag A, two eliminations at 9 and 10 m
    ("l25_dock", 148.8, 5.0),        # Dockside, the quay under the cranes and the rain through the sight
    ("l25_varnovo", 141.6, 6.0),     # Varnovo, by the dumpster, two eliminations through the sight of the PA-12
    ("l25_r4", 66.2, 5.8),           # R4, flag B through the sight of the MLR-46, an elimination at 24 m, the flag ahead
    ("l25_r4", 186.0, 6.7),          # R4, the tank wagon through the sight, an elimination, the drone earned (end card over it)
]

# the GIFs: (file, film, start s, length s), cut from the film without fades then made a GIF under 10 MB
GIFS = [
    # l25_dock 24.4 to 30.4 s: the gate house through the holographic sight, the elimination at 25.4 s, the body in the
    # rain, the STOP CHECKPOINT sign through the sight (the hook of the README)
    ("gif_dockside_visee.gif", "l25_dock", 24.4, 6.0),
    # l25_varnovo 109.4 to 115.4 s: the checkpoint through the sight of the PA-12, the elimination at 113.4 s, then the
    # shells loaded one by one
    ("gif_varnovo_fusil_a_pompe.gif", "l25_varnovo", 109.4, 6.0),
    # l25_r4 187.9 to 192.7 s: the tank wagon through the sight of the MLR-46, an elimination, the drone earned, two more
    # enemies (stops before the view swings round to the containers at 192.8 s)
    ("gif_r4_mitrailleuse.gif", "l25_r4", 187.9, 4.8),
]

# the stills: (file, source, time s or tour picture). A film time gives a frame of the film (with the interface), a
# file name a picture of a tour of the review cameras (without the interface)
STILLS = [
    ("01_r4_vue_d_ensemble.jpg", "l25_tour_r4", "t_01_Overview_SW_02.png"),          # the compound in its quarry, from the south west
    ("02_r4_centre_combat.jpg", "l25_tour_r4", "t_07_Center_00.png"),                # a bot aiming by the sandbags of the green house, another behind
    ("03_r4_rue_du_poste_de_commandement.jpg", "l25_tour_r4", "t_17_LaneC_Street_03.png"),  # a bot running out of the street of the command post
    ("04_r4_mitrailleuse_visee.jpg", "l25_r4", 67.0),                                # an enemy in the sight of the MLR-46 before flag B
    ("05_dockside_vue_d_ensemble.jpg", "l25_tour_dock", "t_02_Overview_NE_02.png"),  # the port at night in the rain, the cargo ship under the cranes
    ("06_dockside_quai_sous_les_grues.jpg", "l25_tour_dock", "t_03_Quay_03.png"),    # a bot aiming from the containers under a crane
    ("07_dockside_quai_sous_la_pluie.jpg", "l25_tour_dock", "t_16_Quay_Mid_03.png"), # a bot aiming along the cargo ship, the truck and the rain
    ("08_dockside_visee_holographique.jpg", "l25_dock", 81.5),                       # the holographic sight under the cranes, two enemies firing in the rain
    ("09_varnovo_rue_commercante.jpg", "l25_tour_town", "t_05_Street_02.png"),       # the shopping street, its saloons and the checkpoint
    ("10_varnovo_drapeau_a.jpg", "l25_tour_town", "t_12_GarageYard_03.png"),         # flag A of the garage yard contested, a bot firing from it
    ("11_varnovo_fusil_a_pompe.jpg", "l25_varnovo", 110.25),                         # an enemy in the sight of the PA-12 by the kiosk of the square
    ("12_varnovo_cour_sous_la_neige.jpg", "l25_tour_town", "t_07_Courtyard_03.png"), # the snowy courtyard, a bot firing across it, flag C behind
]

# the cover of the itch.io page, 630 x 500: (source still, horizontal centre of the crop from 0 to 1)
COVER = ("08_dockside_visee_holographique.jpg", 0.5)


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
    end = m.card(os.path.join(WORK, "card_end.png"), "STRIKE FORCE", "Cinq cartes, six armes, trois modes",
                 ["Fait seul avec Unreal Engine 5.6", "Images et sons tirés du jeu, joué par son joueur automatique"])
    m.montage(os.path.join(OUT, "strike_force_montage.mp4"), pieces, title=title, end=end)


def gifs():
    os.makedirs(WORK, exist_ok=True)
    for name, film, start, length in GIFS:
        piece = os.path.join(WORK, os.path.splitext(name)[0] + "_source.mp4")
        m.cut(film, start, length, piece, sound=False, fades=False)
        m.gif(piece, 0.0, length, os.path.join(OUT, name), 640)


def stills():
    """The twelve stills as JPEG (quality 90) in Docs/Media/images"""
    from PIL import Image
    folder = os.path.join(OUT, "images")
    os.makedirs(folder, exist_ok=True)
    for name, source, when in STILLS:
        # the tours of the review cameras are in the folder of the films too, one PNG per view
        film = os.path.join(os.environ["SF_MEDIA_FILMS"], source)
        path = os.path.join(film, when) if isinstance(when, str) else os.path.join(film, "s_%05d.jpg" % int(round(when * m.FPS)))
        img = Image.open(path).convert("RGB")
        img.save(os.path.join(folder, name), quality=90, optimize=True)
        print("still", name, "from", path)


def cover():
    """The cover of the itch.io page: a still cropped to 630 x 500 with the name of the game on a dark band"""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    if not COVER:
        return
    name, centre = COVER
    img = Image.open(os.path.join(OUT, "images", name)).convert("RGB")
    # 500 pixels high from the 1080 of the still: scale to 500, then crop 630 wide around the centre
    scale = 500.0 / img.height
    img = img.resize((int(round(img.width * scale)), 500), Image.LANCZOS)
    left = int(round(min(max(centre * img.width - 315, 0), img.width - 630)))
    img = img.crop((left, 0, left + 630, 500))
    band = Image.new("L", (630, 500), 0)
    ImageDraw.Draw(band).rectangle((0, 360, 630, 500), fill=200)
    band = band.filter(ImageFilter.GaussianBlur(30))
    img.paste(Image.new("RGB", (630, 500), (8, 10, 12)), (0, 0), band)
    fonts = os.path.dirname(m.FONT)
    big = ImageFont.truetype(os.path.join(fonts, "Roboto-Black.ttf"), 64)
    small = ImageFont.truetype(os.path.join(fonts, "Roboto-Medium.ttf"), 22)
    draw = ImageDraw.Draw(img)
    for text, font, color, y in (("STRIKE FORCE", big, (255, 255, 255), 392), ("5 vs 5 against bots  ·  Unreal Engine 5.6", small, (236, 142, 52), 462)):
        box = draw.textbbox((0, 0), text, font=font)
        draw.text(((630 - (box[2] - box[0])) // 2 - box[0], y - box[1]), text, font=font, fill=color)
    out = os.path.join(ROOT, "Saved", "Lot25", "cover_630x500.png")
    img.save(out)
    print("cover", out)


def sheets():
    for name in [c[0] for c in CLIPS] + ["strike_force_montage.mp4"]:
        m.sheet(os.path.join(OUT, name), 1.0, os.path.join(WORK, os.path.splitext(name)[0] + "_sheet.jpg"))


if __name__ == "__main__":
    steps = ("clips", "montage", "gifs", "stills", "cover", "sheets")
    wanted = sys.argv[1:] or list(steps)
    for step in steps:
        if step in wanted:
            globals()[step]()
