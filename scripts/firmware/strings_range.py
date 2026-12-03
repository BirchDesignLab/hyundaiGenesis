"""Read-only: print ASCII and UTF-16LE strings in a byte range of a file.

Usage: python -I strings_range.py <file> <start-hex> <end-hex> [minlen]
"""
import re
import sys


def main():
    path, start, end = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16)
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    with open(path, "rb") as fh:
        data = fh.read()
    seg = data[start:end]
    out = []
    for m in re.finditer(rb"[\x20-\x7e]{%d,}" % n, seg):
        out.append((start + m.start(), "a", m.group().decode()))
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){%d,}" % n, seg):
        out.append((start + m.start(), "u", m.group().decode("utf-16le")))
    for off, k, s in sorted(out):
        print(f"{off:08x} {k} {s}")


if __name__ == "__main__":
    main()
