"""Lot 22: what grows from one match to the next. Reads the object censuses a series wrote to the log of the game
(Tools/Automation/run_series.ps1 ... -Extra "SF_SERIES_OBJECTS=1": the console command "obj list -countsort" at the
start of each match after the first, after a garbage collection) and prints the classes whose number of objects or
whose memory keeps growing between the first census and the last.
Usage: python objects_growth.py <log of the game> [smallest growth in KB to print, default 200]"""
import re
import sys

ROW = re.compile(r"^(?:\[[^\]]*\]\[\s*\d+\])?\s*([A-Za-z_][\w.:]*)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)")
TOTAL = re.compile(r"(\d+) Objects \(Total: ([\d.]+)M / Max: ([\d.]+)M / Res: ([\d.]+)M")


def censuses(path):
    out, current = [], None
    with open(path, encoding="utf-8", errors="replace") as log:
        for line in log:
            if "Obj List:" in line:
                current = {"classes": {}}
                continue
            if current is None:
                continue
            total = TOTAL.search(line)
            if total:
                current["objects"] = int(total.group(1))
                current["total_mb"] = float(total.group(2))
                current["resource_mb"] = float(total.group(4))
                out.append(current)
                current = None
                continue
            row = ROW.match(line)
            if row and row.group(1) != "Class" or (row and row.group(2).isdigit() and "Count" not in line):
                current["classes"][row.group(1)] = (int(row.group(2)), float(row.group(3)), float(row.group(5)))
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    floor = float(sys.argv[2]) if len(sys.argv) > 2 else 200.0
    found = censuses(sys.argv[1])
    if len(found) < 2:
        print("censuses found: %d (two at least are needed)" % len(found))
        return
    print("censuses: %d" % len(found))
    for index, census in enumerate(found):
        print("  %d: %6d objects, %7.1f MB of objects, %7.1f MB of resources" % (index + 1, census["objects"], census["total_mb"], census["resource_mb"]))
    first, last = found[0]["classes"], found[-1]["classes"]
    rows = []
    for name in sorted(set(first) | set(last)):
        a, b = first.get(name, (0, 0.0, 0.0)), last.get(name, (0, 0.0, 0.0))
        counts = [c["classes"].get(name, (0, 0.0, 0.0))[0] for c in found]
        steady = all(y >= x for x, y in zip(counts, counts[1:])) and counts[-1] > counts[0]
        growth_kb = (b[1] + b[2]) - (a[1] + a[2])
        if growth_kb >= floor or (steady and b[0] - a[0] >= 20):
            rows.append((growth_kb, name, a[0], b[0], steady, counts))
    rows.sort(reverse=True)
    print("classes that grew between the first census and the last (KB of objects and of their resources):")
    for growth_kb, name, a, b, steady, counts in rows[:40]:
        print("  %-44s %+9.0f KB   objects %6d -> %6d  %s  %s" % (name, growth_kb, a, b, "every match" if steady else "", counts))
    if not rows:
        print("  none over %.0f KB" % floor)


if __name__ == "__main__":
    main()
