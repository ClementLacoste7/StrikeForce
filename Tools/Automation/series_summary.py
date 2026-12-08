# Strike Force - Lot 22: prints the summary of a series of automatic matches (part autoseries of the probe).
# Usage: python series_summary.py <probe json> [<probe json> ...]
import json
import sys

for path in sys.argv[1:]:
    data = json.load(open(path, encoding="utf-8"))
    measure = data.get("measures", {}).get("autoseries", {})
    print(path.replace("\\", "/").split("/")[-1])
    for row in measure.get("matches", []):
        print("  %s %4.0f s  score %2s to %2s  %s  %2d eliminations %2d deaths  life %s  gap %s (longest %s)  flags %s  streaks %s  stuck %s" % (
            row["mode"], row["seconds"], row["score_mine"], row["score_theirs"], "won " if row["won"] else ("draw" if row.get("draw") else "lost"), row["kills"], row["deaths"],
            row["mean_life_s"], row["mean_gap_s"], row["longest_gap_s"], row["flags"], row["streaks"], row["stuck"]))
    series = measure.get("series", {})
    print("  series:", {k: v for k, v in series.items() if k != "criteria"})
    print("  criteria:", series.get("criteria"))
    bots = measure.get("bots", {})
    print("  bots:", bots.get("counters_over_all_lives"))
    print("  roles:", bots.get("role_share"), " aim scales:", bots.get("aim_scale_team0_min_max"), bots.get("aim_scale_team1_min_max"), " respawn scales:", bots.get("respawn_scale_min_max"), " weather sight:", bots.get("weather_sight_scale"), " reflex scales:", bots.get("reflex_scale_min_max"),
          " player inactive share:", bots.get("share_of_time_player_counted_inactive"))
    print("  intents:", bots.get("intent_share"))
    failed = [c["name"] for c in data.get("checks", []) if not c["ok"]]
    print("  checks: %d of %d%s" % (len([c for c in data.get("checks", []) if c["ok"]]), len(data.get("checks", [])), ("  FAILED " + str(failed)) if failed else ""))
    if data.get("errors"):
        print("  errors:", data["errors"])
