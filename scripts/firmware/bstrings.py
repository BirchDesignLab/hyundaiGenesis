"""strings + regex filter for firmware blobs. Pure Python, run with `python -I`.

  python -I scripts/firmware/bstrings.py <file> [regex] [--min N] [--gunzip] [--max M]

--gunzip: first find and inflate gzip streams inside the file (e.g. a zImage's compressed kernel)
and search the largest one instead.
"""
import argparse
import re
import zlib


def gunzip_largest(d):
    best = b""
    for m in re.finditer(b"\x1f\x8b\x08", d):
        try:
            o = zlib.decompressobj(31)
            out = o.decompress(d[m.start():])
            if len(out) > len(best):
                best = out
        except zlib.error:
            pass
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("regex", nargs="?", default=".")
    ap.add_argument("--min", type=int, default=6)
    ap.add_argument("--max", type=int, default=400)
    ap.add_argument("--gunzip", action="store_true")
    ap.add_argument("--save")
    a = ap.parse_args()
    d = open(a.file, "rb").read()
    if a.gunzip:
        d = gunzip_largest(d)
        print("# inflated to %d bytes" % len(d))
        if a.save:
            open(a.save, "wb").write(d)
    rx = re.compile(a.regex, re.I)
    n = 0
    for m in re.finditer(rb"[\x20-\x7e\t]{%d,}" % a.min, d):
        s = m.group().decode("ascii")
        if rx.search(s):
            print("%08x %s" % (m.start(), s[:300]))
            n += 1
            if n >= a.max:
                print("# ... truncated at %d" % a.max)
                break


if __name__ == "__main__":
    main()
