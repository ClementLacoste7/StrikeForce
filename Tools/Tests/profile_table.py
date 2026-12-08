"""
Lot 23: the table of the levels of player, from the series of the automatic player.

    python Tools/Tests/profile_table.py <suffix> [--lot Lot23]

Reads Saved/<lot>/probe_p2_<profile>_<map>_<mode>_<suffix>.json (part autoseries of the probe) and the journals of their
matches (Saved/AutoPlay/<tag>_<n>.json). For each profile, map and mode: matches, wins, mean life of the player,
eliminations per death, close matches, and how the player died (enemies in sight at the death, the nearest, whether it
had been firing back). Then the same for each profile over every map and mode.
"""
import glob
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PROFILES = ("beg", "ave", "avg", "goo")
NAMES = {"beg": "débutant", "ave": "moyen", "avg": "moyen", "goo": "bon"}


def journals(tag):
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "Saved", "AutoPlay", tag + "_*.json"))):
        try:
            out.append(json.load(open(path, encoding="utf-8")))
        except Exception:
            pass
    return out


def deaths_of(journal):
    rows = []
    for t, kind, detail in journal.get("events", []):
        if kind != "death" or "|" not in detail:
            continue
        info = detail.split("|", 1)[1].split()
        try:
            sight = int(info[info.index("sight") + 1])
            nearest = float(info[info.index("nearest") + 1])
            firing = int(info[info.index("firing") + 1])
            rows.append((sight, nearest, firing))
        except (ValueError, IndexError):
            continue
    return rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    suffix = sys.argv[1] if len(sys.argv) > 1 else "t1"
    lot = sys.argv[sys.argv.index("--lot") + 1] if "--lot" in sys.argv else "Lot23"
    table = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "Saved", lot, "probe_p2_*_%s.json" % suffix))):
        tag = os.path.splitext(os.path.basename(path))[0].replace("probe_", "")
        parts = tag.split("_")
        if len(parts) < 5:
            continue
        profile, map_name, mode = parts[1], parts[2], parts[3]
        data = json.load(open(path, encoding="utf-8"))
        rows = data.get("measures", {}).get("autoseries", {}).get("matches", [])
        if not rows:
            continue
        lives, kills, deaths, won, close = [], 0, 0, 0, 0
        for r in rows:
            # the mean life of a series is the mean of those of its matches, as series_summary.py gives it
            if r.get("mean_life_s") is not None:
                lives.append(r["mean_life_s"])
            kills += r["kills"]
            deaths += r["deaths"]
            won += 1 if r["won"] else 0
            gap = abs(r["score_mine"] - r["score_theirs"])
            close += 1 if gap <= 0.3 * max(r["score_mine"], r["score_theirs"], 1) else 0
        how = [d for j in journals(tag) for d in deaths_of(j)]
        table[(profile, map_name, mode)] = {"matches": len(rows), "won": won, "life": sum(lives) / max(1, len(lives)), "kd": kills / max(1, deaths),
                                            "close": close, "deaths": deaths, "how": how}
    print("| Profil | Carte | Mode | Matchs | Victoires | Vie moyenne | Éliminations par mort | Matchs serrés |")
    print("|---|---|---|---|---|---|---|---|")
    for (profile, map_name, mode), r in sorted(table.items(), key=lambda kv: (PROFILES.index(kv[0][0]) if kv[0][0] in PROFILES else 9, kv[0][1], kv[0][2])):
        print("| %s | %s | %s | %d | %d | %.1f s | %.2f | %d |" % (NAMES.get(profile, profile), "R4" if map_name == "r4" else "Dockside", mode.upper(), r["matches"], r["won"],
                                                                   r["life"], r["kd"], r["close"]))
    print()
    print("| Profil | Matchs | Victoires | Part | Vie moyenne | Éliminations par mort | Morts sous le feu de 2 ennemis ou plus | Morts sans riposter |")
    print("|---|---|---|---|---|---|---|---|")
    for profile in PROFILES:
        rows = [r for (p, m, mo), r in table.items() if p == profile]
        if not rows:
            continue
        matches = sum(r["matches"] for r in rows)
        won = sum(r["won"] for r in rows)
        deaths = sum(r["deaths"] for r in rows)
        life = sum(r["life"] * r["matches"] for r in rows) / max(1, matches)
        kd = sum(r["kd"] * r["deaths"] for r in rows) / max(1, deaths)
        how = [d for r in rows for d in r["how"]]
        crossfire = sum(1 for d in how if d[0] >= 2)
        silent = sum(1 for d in how if d[2] == 0)
        print("| %s | %d | %d | %d %% | %.1f s | %.2f | %s | %s |" % (NAMES[profile], matches, won, round(100.0 * won / max(1, matches)), life, kd,
                                                               "%d sur %d" % (crossfire, len(how)) if how else "?", "%d sur %d" % (silent, len(how)) if how else "?"))


if __name__ == "__main__":
    main()
