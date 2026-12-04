#!/usr/bin/env python3
"""One row per app: size on disk, persistent, sharedUserId, boot triggers, HOME.

  python -I scripts/firmware/app_table.py APP_DIR MANIFEST_DUMP_DIR [EXTRA_BOOT_ACTION ...]

APP_DIR: directory with <Name>.apk (+ optional <Name>.odex).
MANIFEST_DUMP_DIR: <Name>.txt files written by axml_dump.py.
Boot triggers listed: receivers for BOOT_COMPLETED, PRE_BOOT_COMPLETED and any
action whose name contains BOOT, plus extra actions given on the command line.
Prints a markdown table. Reads files only; output names vendor packages, so keep
it in private/.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifest_summary import parse  # noqa: E402


def main():
    appdir, mdir = sys.argv[1], sys.argv[2]
    extra = set(sys.argv[3:])
    print("| app | package | apk KB | odex KB | persistent | sharedUserId | boot triggers | HOME |")
    print("|---|---|---|---|---|---|---|---|")
    tot = 0
    for f in sorted(os.listdir(mdir)):
        if not f.endswith(".txt"):
            continue
        name = f[:-4]
        app = parse(os.path.join(mdir, f))
        apk = os.path.join(appdir, name + ".apk")
        odex = os.path.join(appdir, name + ".odex")
        a = os.path.getsize(apk) // 1024 if os.path.exists(apk) else 0
        o = os.path.getsize(odex) // 1024 if os.path.exists(odex) else 0
        tot += a + o
        boots, home = set(), False
        for c in app["comps"]:
            for fl in c["filters"]:
                if "android.intent.category.HOME" in fl["category"]:
                    home = True
                if c["tag"] == "receiver":
                    for act in fl["action"]:
                        short = act.rsplit(".", 1)[-1]
                        if "BOOT" in act.upper() or act in extra or short in extra:
                            boots.add(short)
        m, ap = app["attrs"], app["app_attrs"]
        print("| %s | %s | %d | %d | %s | %s | %s | %s |" % (
            name, m.get("package", "?"), a, o, ap.get("persistent", "false"),
            m.get("sharedUserId", "-"), ",".join(sorted(boots)) or "-", "HOME" if home else ""))
    print("\ntotal KB: %d" % tot)


if __name__ == "__main__":
    main()
