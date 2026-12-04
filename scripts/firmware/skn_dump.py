#!/usr/bin/env python3
"""Dump a nav map skin (.skn, magic REDSKIN#). Read-only.

Layout, from the file and the engine's loader (key records: u16 count +
28-byte struct + count u16 style ids; style records: fixed size per type):
  0x000  "REDSKIN#", 2 version bytes
  0x020  16 x u16  key count per type
  0x040  16 x u16  style count per type
  0x060  UTF-16 name of the texture file (100 bytes), then two model file names
  0x260  key records, all types in order
  then   style tables, one per type, records of STYLE_SIZE[type] bytes
Colours inside a style record sit after a 4-byte pad (cc.. or cd..) as R G B A,
followed by a float (width or size).

Usage:
  python -I skn_dump.py FILE                # header, counts, size check
  python -I skn_dump.py FILE --styles 0     # style records of one type
  python -I skn_dump.py FILE --diff OTHER   # records that differ, colours old -> new
  python -I skn_dump.py FILE --html OUT     # colour swatches per type, to look at
"""
import argparse
import struct

STYLE_SIZE = {0: 0x34, 1: 0x1C, 2: 0x28, 3: 0x30, 4: 0x1C, 5: 0x30, 6: 0x1C, 7: 0x70,
              9: 0x38, 10: 2, 11: 0x1C, 12: 0x1C, 13: 4}
PADS = (b"\xcc\xcc\xcc\xcc", b"\xcd\xcd\xcd\xcd")


# Which part of the map engine asks for each style type (from its class names).
TYPE_NAME = {0: "patterned buildings (walls, roofs)", 1: "base map areas and background lines",
             2: "roads", 4: "image symbols (sky, fog, junction view, start/goal/turn marks)",
             6: "street map", 7: "text and fonts", 9: "route line and route arrows"}


def wname(buf, off):
    raw = buf[off:off + 100]
    s = raw.decode("utf-16-le", "replace")
    return s.split("\x00")[0]


def parse(buf):
    if buf[:7] != b"REDSKIN":
        raise SystemExit("not a REDSKIN file")
    keys = struct.unpack_from("<16H", buf, 0x20)
    styles = struct.unpack_from("<16H", buf, 0x40)
    o = 0x260
    keyrecs = []
    for t, n in enumerate(keys):
        for _ in range(n):
            (cnt,) = struct.unpack_from("<H", buf, o)
            body = buf[o + 2:o + 30]
            ids = struct.unpack_from("<%dH" % cnt, buf, o + 30)
            keyrecs.append((t, o, body, ids))
            o += 30 + 2 * cnt
    tables = {}
    for t, n in enumerate(styles):
        if not n:
            continue
        size = STYLE_SIZE.get(t)
        if size is None:
            raise SystemExit("style type %d has no known record size" % t)
        tables[t] = (o, size, [buf[o + i * size:o + (i + 1) * size] for i in range(n)])
        o += n * size
    return keys, styles, keyrecs, tables, o


def colours(rec):
    out = []
    i = 0
    while i + 12 <= len(rec):
        if rec[i:i + 4] in PADS:
            r, g, b, a = rec[i + 4:i + 8]
            (f,) = struct.unpack_from("<f", rec, i + 8)
            out.append("#%02x%02x%02x/%02x w=%g" % (r, g, b, a, f))
            i += 12
        else:
            i += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--styles", type=int, metavar="TYPE")
    ap.add_argument("--diff", metavar="OTHER")
    ap.add_argument("--html", metavar="OUT", help="write a page of colour swatches per type")
    a = ap.parse_args()

    buf = open(a.file, "rb").read()
    keys, styles, keyrecs, tables, end = parse(buf)
    print("version bytes: %s" % buf[8:10].hex())
    print("texture file: %r   models: %r, %r" % (wname(buf, 0x60), wname(buf, 0xC4), wname(buf, 0x128)))
    print("key counts  : %s" % (keys,))
    print("style counts: %s" % (styles,))
    print("keys: %d records, 0x260..0x%x   styles end at %d, file is %d  -> %s" % (
        len(keyrecs), min(t[0] for t in tables.values()), end, len(buf),
        "layout accounts for every byte" if end == len(buf) else "MISMATCH"))
    for t, (off, size, recs) in sorted(tables.items()):
        print("  type %2d: %4d records x %3d bytes at 0x%05x  %s" % (
            t, len(recs), size, off, TYPE_NAME.get(t, "(user not identified)")))

    if a.html:
        rows = []
        for t, (off, size, recs) in sorted(tables.items()):
            rows.append("<h3>type %d: %s</h3><div>" % (t, TYPE_NAME.get(t, "(user not identified)")))
            for i, rec in enumerate(recs):
                for c in colours(rec):
                    rows.append('<span title="%d/%d %s" style="background:%s"></span>' % (t, i, c, c[:7]))
            rows.append("</div>")
        with open(a.html, "w", encoding="utf-8") as f:
            f.write("<!doctype html><meta charset=utf-8><style>span{display:inline-block;width:18px;"
                    "height:18px;margin:1px;border:1px solid #888}body{font:14px sans-serif;"
                    "background:#ddd}</style>" + "\n".join(rows))
        print("swatches: %s" % a.html)

    if a.styles is not None:
        off, size, recs = tables[a.styles]
        for i, rec in enumerate(recs):
            print("%2d/%-4d %s   %s" % (a.styles, i, rec.hex(), "  ".join(colours(rec))))

    if a.diff:
        other = open(a.diff, "rb").read()
        _k, _s, keyrecs2, tables2, _e = parse(other)
        kd = sum(1 for x, y in zip(keyrecs, keyrecs2) if x[2:] != y[2:])
        print("key records differing: %d" % kd)
        for t in sorted(tables):
            recs, recs2 = tables[t][2], tables2.get(t, (0, 0, []))[2]
            ch = [(i, x, y) for i, (x, y) in enumerate(zip(recs, recs2)) if x != y]
            print("type %2d: %d of %d style records differ" % (t, len(ch), len(recs)))
            for i, x, y in ch[:400]:
                print("   %4d  %s  ->  %s" % (i, " ".join(colours(x)), " ".join(colours(y))))


if __name__ == "__main__":
    main()
