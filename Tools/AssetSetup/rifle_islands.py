# Strike Force - Lot 22: the separate pieces of the pack rifle, from the dump of Tools/AssetSetup/setup_lot22_rifle.py
# (stage dump). A piece is a set of triangles joined by their vertices (vertices at the same place count as one). For each
# piece: its box and its number of triangles. Used to choose what the build stage removes (the rear sight housing) and to
# read the measures the build needs (rail, front sight, muzzle).
# Usage: python rifle_islands.py <rifle_mesh.json> [min z of the pieces to list, 16.5 by default]
import json
import sys

import numpy as np


def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    floor = float(sys.argv[2]) if len(sys.argv) > 2 else 16.5
    verts = np.array(data["vertices"], dtype=float)
    tris = np.array(data["triangles"], dtype=int)
    print("vertices %d, triangles %d, materials %s" % (len(verts), len(tris), data["materials"]))
    print("box min %s max %s" % (np.round(verts.min(axis=0), 2).tolist(), np.round(verts.max(axis=0), 2).tolist()))
    # vertices at the same place (split by the UVs or the normals) are one
    keys = {}
    same = np.zeros(len(verts), dtype=int)
    for i, v in enumerate(np.round(verts, 2)):
        same[i] = keys.setdefault(tuple(v), i)
    parent = list(range(len(verts)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b, c in same[tris]:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[rc] = ra
    roots = np.array([find(same[t[0]]) for t in tris])
    pieces = []
    for root in np.unique(roots):
        used = np.unique(tris[roots == root].ravel())
        p = verts[used]
        pieces.append({"triangles": int((roots == root).sum()), "min": np.round(p.min(axis=0), 2).tolist(), "max": np.round(p.max(axis=0), 2).tolist(),
                       "middle": np.round((p.min(axis=0) + p.max(axis=0)) / 2, 2).tolist()})
    pieces.sort(key=lambda piece: -piece["triangles"])
    print("%d pieces" % len(pieces))
    for piece in pieces[:12]:
        print("  large  tris %6d  min %s  max %s" % (piece["triangles"], piece["min"], piece["max"]))
    print("pieces that reach over z %.1f" % floor)
    for piece in sorted(pieces, key=lambda piece: piece["middle"][1]):
        if piece["max"][2] > floor:
            print("  tris %6d  y %6.2f to %6.2f  z %6.2f to %6.2f  x %5.2f to %5.2f" % (
                piece["triangles"], piece["min"][1], piece["max"][1], piece["min"][2], piece["max"][2], piece["min"][0], piece["max"][0]))


if __name__ == "__main__":
    main()
