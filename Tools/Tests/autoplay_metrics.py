# Strike Force - Lot 22: reads the journal of a match played by the automatic player (UShooterAutoPlayComponent,
# Saved/AutoPlay/<tag>.json) and gives the measures of rhythm and balance of the match.
#   lives         seconds between a spawn of the player and its death
#   contacts      periods when the player shoots at an enemy it sees, hits one or is hit
#   gaps          time without contact between two of them (and before the first one)
#   score         final score, gap between the two sides as a share of the higher one, winner
# Criteria of the lot: mean gap under 20 s, no gap over 45 s, mean life between 25 and 60 s, score gap under 30 %.
# Usage: python autoplay_metrics.py <journal.json> [<journal.json> ...]     (several journals: one line each, then the series)
import json
import sys


def metrics(journal):
    events = journal.get("events", [])
    summary = journal.get("summary", {})
    end = journal.get("match_seconds", 0.0) or (events[-1][0] if events else 0.0)
    lives, spawn = [], None
    contacts, start = [], None
    for t, kind, detail in events:
        if kind == "spawn":
            spawn = t
        elif kind == "death" and spawn is not None:
            lives.append(t - spawn)
            spawn = None
        elif kind == "contact_start":
            start = t
        elif kind == "contact_end" and start is not None:
            contacts.append((start, max(t, start)))
            start = None
    if start is not None:
        contacts.append((start, end))
    open_life = (end - spawn) if spawn is not None else None
    gaps = []
    last = 0.0
    for a, b in contacts:
        gaps.append(max(a - last, 0.0))
        last = b
    gaps.append(max(end - last, 0.0))
    score = summary.get("score", [0, 0])
    team = summary.get("player_team", 0)
    mode = journal.get("mode", "")
    if mode == "DM":
        mine, theirs = summary.get("kills", 0), max(summary.get("team_kills", [0, 0]))
    else:
        mine, theirs = score[team], score[1 - team]
    top = max(mine, theirs, 1)
    states = {}
    for sample in journal.get("samples", []):
        states[sample[7]] = states.get(sample[7], 0) + 1
    total = max(sum(states.values()), 1)
    minutes = max(end / 60.0, 0.01)
    out = {
        "tag": journal.get("tag"), "map": (journal.get("map") or "").split("/")[-1], "mode": mode, "idle": journal.get("idle", False), "skill": journal.get("skill"),
        "seconds": round(end, 1), "final": journal.get("final", False),
        "kills": summary.get("kills", 0), "deaths": summary.get("deaths", 0), "headshots": summary.get("headshots", 0),
        "kills_per_minute": round(summary.get("kills", 0) / minutes, 2), "deaths_per_minute": round(summary.get("deaths", 0) / minutes, 2),
        "lives": len(lives), "mean_life_s": round(sum(lives) / len(lives), 1) if lives else None, "shortest_life_s": round(min(lives), 1) if lives else None,
        "life_still_running_s": round(open_life, 1) if open_life is not None else None,
        "contacts": len(contacts), "mean_contact_s": round(sum(b - a for a, b in contacts) / len(contacts), 1) if contacts else None,
        "mean_gap_s": round(sum(gaps) / len(gaps), 1) if gaps else None, "longest_gap_s": round(max(gaps), 1) if gaps else None,
        "gaps_over_45_s": len([g for g in gaps if g > 45.0]),
        "score_mine": mine, "score_theirs": theirs, "score_gap": round(abs(mine - theirs) / top, 3), "won": bool(summary.get("won")),
        "draw": bool(summary.get("has_result")) and summary.get("winner", -1) == -1 and mode != "DM",
        "team_kills": summary.get("team_kills"), "reloads": summary.get("reloads", 0), "switches": summary.get("switches", 0), "streaks": summary.get("streaks", 0),
        "flags": summary.get("flags", 0), "stuck": summary.get("stuck", 0), "distance_m": summary.get("distance_m", 0),
        "time_share": {k: round(v / total, 3) for k, v in sorted(states.items(), key=lambda kv: -kv[1])},
    }
    out["criteria"] = {
        "mean_gap_under_20_s": out["mean_gap_s"] is not None and out["mean_gap_s"] < 20.0,
        "no_gap_over_45_s": out["gaps_over_45_s"] == 0,
        "mean_life_25_to_60_s": out["mean_life_s"] is not None and 25.0 <= out["mean_life_s"] <= 60.0,
        "score_gap_under_30_percent": out["score_gap"] < 0.30,
    }
    return out


def series(rows):
    """What a set of matches says together: the share of close matches and of matches won"""
    n = max(len(rows), 1)
    mean = lambda key: round(sum(r[key] for r in rows if r[key] is not None) / max(len([r for r in rows if r[key] is not None]), 1), 1)
    wins = len([r for r in rows if r["won"]])
    close = len([r for r in rows if r["score_gap"] < 0.30])
    out = {"matches": len(rows), "won": wins, "win_share": round(wins / n, 2), "close": close, "close_share": round(close / n, 2),
           "mean_gap_s": mean("mean_gap_s"), "longest_gap_s": max((r["longest_gap_s"] or 0.0) for r in rows) if rows else None,
           "matches_with_a_gap_over_45_s": len([r for r in rows if r["gaps_over_45_s"]]), "mean_life_s": mean("mean_life_s"),
           "kills_per_minute": mean("kills_per_minute"), "deaths_per_minute": mean("deaths_per_minute")}
    out["criteria"] = {"mean_gap_under_20_s": out["mean_gap_s"] < 20.0, "no_gap_over_45_s": out["matches_with_a_gap_over_45_s"] == 0,
                       "mean_life_25_to_60_s": 25.0 <= out["mean_life_s"] <= 60.0, "most_matches_close": out["close_share"] > 0.5,
                       "win_share_35_to_65_percent": 0.35 <= out["win_share"] <= 0.65}
    return out


def main():
    rows = [metrics(json.load(open(path, encoding="utf-8"))) for path in sys.argv[1:]]
    for row in rows:
        print(json.dumps(row))
    if len(rows) > 1:
        print(json.dumps(series(rows)))


if __name__ == "__main__":
    main()
