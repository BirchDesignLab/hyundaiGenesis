#!/usr/bin/env python3
"""UTF-16LE strings in a binary, optionally filtered by a regex. Pure Python, run with `python -I`.

  python -I scripts/firmware/wstrings.py FILE [REGEX] [--min N]

Native code that takes wide-character paths keeps its file names this way, where a plain
strings pass sees nothing.
"""
import argparse
import re


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("regex", nargs="?")
    ap.add_argument("--min", type=int, default=4)
    a = ap.parse_args()
    data = open(a.file, "rb").read()
    pat = re.compile(rb"(?:[\x20-\x7e]\x00){%d,}" % a.min)
    flt = re.compile(a.regex, re.I) if a.regex else None
    for m in pat.finditer(data):
        s = m.group().decode("utf-16-le")
        if flt is None or flt.search(s):
            print(f"{m.start():x} {s}")


if __name__ == "__main__":
    main()
