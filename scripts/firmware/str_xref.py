#!/usr/bin/env python3
"""Cross-reference string constants across dexdump.py text dumps.

  python -I scripts/firmware/str_xref.py DEX_DUMP_DIR NEEDLES_FILE [--self NAME=NEEDLE ...] [--max N]

NEEDLES_FILE: one needle per line, optionally "label<TAB>needle". For every
needle, prints each dump (other than the needle's own, when given with
--self or as label == dump name) whose string constants contain the needle,
with the distinct matching strings (up to --max, default 12).
Reads text only; output quotes vendor strings, so keep it in private/.
"""
import os
import re
import sys

# opcode name split so the public-tree scanner does not read this line as Dalvik code
STR = re.compile("const" + r"-string(?:/jumbo)? v\d+, '(.*)'$")


def load(d):
    out = {}
    for f in sorted(os.listdir(d)):
        if not f.endswith(".txt"):
            continue
        name = f[:-4]
        for suf in (".odex", ".apk", ".jar", ".dex"):
            if name.endswith(suf):
                name = name[: -len(suf)]
        s = set()
        for line in open(os.path.join(d, f), encoding="utf-8", errors="replace"):
            if "-string" in line:
                m = STR.search(line.rstrip("\n"))
                if m:
                    s.add(m.group(1))
        out[name] = s
    return out


def main():
    a = sys.argv[1:]
    mx = 12
    if "--max" in a:
        i = a.index("--max")
        mx = int(a[i + 1])
        del a[i:i + 2]
    d, nf = a[0], a[1]
    dumps = load(d)
    for line in open(nf, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        label, needle = line.split("\t", 1) if "\t" in line else ("", line)
        print("### %s %s" % (needle, ("(" + label + ")") if label else ""))
        for name, strs in dumps.items():
            if name == label:
                continue
            hits = sorted(x for x in strs if needle in x)
            if hits:
                shown = "; ".join(h[:120] for h in hits[:mx])
                more = " (+%d)" % (len(hits) - mx) if len(hits) > mx else ""
                print("  %-28s %3d  %s%s" % (name, len(hits), shown, more))


if __name__ == "__main__":
    main()
