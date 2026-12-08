"""
Strike Force - the zip of the packaged game for itch.io.

    python Tools/Publish/make_zip.py --package <folder of StrikeForce.exe> --out <zip> [--readme <LISEZMOI.txt>]

Puts the staged game into one folder StrikeForce at the root of the zip, with the text for the player next to the
executable (Windows line ends, UTF-8 with a byte order mark so that every Notepad reads the accents). Left out: the
manifests of the staging, a Saved folder that a run may have left in the package, debug symbols. The zip is read back
at the end (every entry checked against its CRC) and its largest entries are listed.
"""
import argparse
import os
import sys
import zipfile

LEFT_OUT_DIRS = {"Saved"}
LEFT_OUT_EXT = {".pdb"}


def wanted(rel):
    parts = rel.replace("\\", "/").split("/")
    if len(parts) == 1 and parts[0].startswith("Manifest_"):
        return False
    if any(p in LEFT_OUT_DIRS for p in parts[:-1]) and parts[0] != "Engine":
        return False
    return os.path.splitext(rel)[1].lower() not in LEFT_OUT_EXT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--readme", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "package", "LISEZMOI.txt"))
    parser.add_argument("--root", default="StrikeForce")
    args = parser.parse_args()
    package = os.path.abspath(args.package)
    if not os.path.exists(os.path.join(package, "StrikeForce.exe")):
        sys.exit("no StrikeForce.exe in " + package)

    files, skipped = [], []
    for base, _, names in os.walk(package):
        for n in names:
            full = os.path.join(base, n)
            rel = os.path.relpath(full, package)
            (files if wanted(rel) else skipped).append((rel, full))
    files.sort()

    with open(args.readme, encoding="utf-8") as fh:
        readme = fh.read().replace("\r\n", "\n").replace("\n", "\r\n")

    tmp = args.out + ".part"
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        z.writestr(args.root + "/LISEZMOI.txt", b"\xef\xbb\xbf" + readme.encode("utf-8"))
        for rel, full in files:
            z.write(full, args.root + "/" + rel.replace("\\", "/"))
    os.replace(tmp, args.out)

    with zipfile.ZipFile(args.out) as z:
        bad = z.testzip()
        infos = z.infolist()
    raw = sum(i.file_size for i in infos)
    print("zip %s: %d entries, %.2f GB unpacked, %.2f GB packed, %s" % (args.out, len(infos), raw / 1e9, os.path.getsize(args.out) / 1e9,
                                                                        "all entries read back" if bad is None else "BAD ENTRY " + bad))
    for i in sorted(infos, key=lambda i: -i.file_size)[:6]:
        print("  %8.1f MB  %s" % (i.file_size / 1048576.0, i.filename))
    print("left out: %d (%s)" % (len(skipped), ", ".join(r for r, _ in skipped[:8])))
    sys.exit(0 if bad is None else 1)


if __name__ == "__main__":
    main()
