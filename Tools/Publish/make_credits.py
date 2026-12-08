"""
Strike Force - the credits of the game, made from Docs/CREDITS.md.

    python Tools/Publish/make_credits.py [--out <file>]

Writes Content/Credits/CREDITS.txt (UTF-8 with BOM), the text shown by the credits screen of the main menu
(UShooterCreditsUI) and staged as a plain file next to the packaged game (DirectoriesToAlwaysStageAsNonUFS in
Config/DefaultGame.ini). Lines starting with "# " are titles, "## " section headers, an empty line a gap; each row of a
table becomes one line, "resource. author. licence.". Sections that only concern the repository are left out.
"""
import argparse
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOURCE = os.path.join(ROOT, "Docs", "CREDITS.md")
TARGET = os.path.join(ROOT, "Content", "Credits", "CREDITS.txt")

# sections of the document that are about the repository, not about the game
SKIPPED_SECTIONS = {"Retiré du jeu distribué"}
# paragraphs about where the document lives, replaced by a line for the player
SKIPPED_PARAGRAPHS = ("Ces mentions sont reprises",)
GAME_NOTE = "Les ressources tierces utilisées dans le jeu, leurs auteurs et leurs licences."


def clean(text):
    """Markdown inline marks out: code spans, bold, links"""
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*([^*]*)\*\*", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return text.strip()


def sentence(text):
    text = clean(text)
    return text if not text or text[-1] in ".!?" else text + "."


def convert(markdown):
    lines = []
    skipping = False
    header_seen = False

    for raw in markdown.splitlines():
        line = raw.rstrip()

        if line.startswith("## "):
            title = clean(line[3:])
            skipping = title in SKIPPED_SECTIONS
            if not skipping:
                lines += ["", "## " + title.upper()]
            continue

        if skipping:
            continue

        if line.startswith("# "):
            lines.append("# " + clean(line[2:]))
            continue

        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            if not header_seen or cells[0] == "Ressource":
                header_seen = True
                if cells[0] == "Ressource":
                    continue
            lines.append("  ".join(sentence(c) for c in cells if c))
            continue

        if line.startswith(SKIPPED_PARAGRAPHS):
            lines += ["", GAME_NOTE]
            continue

        lines.append(clean(line))

    # no runs of empty lines, none at the ends
    out = []
    for line in lines:
        if line == "" and (not out or out[-1] == ""):
            continue
        out.append(line)
    while out and out[-1] == "":
        out.pop()
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=TARGET)
    args = parser.parse_args()

    with open(SOURCE, encoding="utf-8") as fh:
        lines = convert(fh.read())

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("%d lines written to %s" % (len(lines), args.out))


if __name__ == "__main__":
    main()
