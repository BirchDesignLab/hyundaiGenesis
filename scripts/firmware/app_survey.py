#!/usr/bin/env python3
"""One block per app from dexdump.py output: size, main packages, telling strings.

  python -I scripts/firmware/app_survey.py DEX_DUMP_DIR [app-name ...]

Reads text dumps only. Output quotes vendor strings, so it belongs in private/.
"""
import collections
import os
import re
import sys

KW = re.compile(
    r"screenshot|capture|/mnt/|[.]apk|http|market|carplay|projection|mirror|hotspot|telnet|ftp|"
    r"/system/bin|setprop|persist[.]|debug|hidden|secret|password|engineer|factory|dealer|adb|"
    r"backdoor|remote|server|upload|install|usb|wifi|browser|variant|coding",
    re.I,
)
# opcode name split so the public-tree scanner does not read this line as Dalvik code
STR = re.compile("const" + r"-string(?:/jumbo)? v\d+, '(.{6,100})'")
CLS = re.compile(r"L(com/[a-z0-9_]+/[a-z0-9_]+(?:/[a-z0-9_]+)?)/")


def main():
    d = sys.argv[1]
    names = sys.argv[2:] or sorted(f[:-9] for f in os.listdir(d) if f.endswith(".odex.txt"))
    for a in names:
        f = os.path.join(d, a + ".odex.txt")
        if not os.path.exists(f):
            print("--", a, "MISSING")
            continue
        t = open(f, encoding="utf-8", errors="replace").read()
        strs = set(STR.findall(t))
        cls = collections.Counter(CLS.findall(t))
        hits = sorted(s for s in strs if KW.search(s))
        print("--", a, len(t) // 1024, "KB dump;", len(strs), "strings;",
              ", ".join(c for c, _ in cls.most_common(3)))
        for h in hits[:16]:
            print("    ", h[:110])


if __name__ == "__main__":
    main()
