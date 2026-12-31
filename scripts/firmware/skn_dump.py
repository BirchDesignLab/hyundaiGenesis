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
Candidate RGBA fields have type-specific offsets. Their preceding bytes vary
between releases. CC/CD fill also occurs in the following float, so scanning
for that pattern can mistake an image ID for a colour.

Usage:
  python -I skn_dump.py FILE                # header, counts, size check
  python -I skn_dump.py FILE --styles 0     # style records of one type
  python -I skn_dump.py FILE --diff OTHER   # compare by exact key body and slot
  python -I skn_dump.py FILE --html OUT     # colour swatches per type, to look at
"""
import argparse
from pathlib import Path
import struct

STYLE_SIZE = {0: 0x34, 1: 0x1C, 2: 0x28, 3: 0x30, 4: 0x1C, 5: 0x30, 6: 0x1C, 7: 0x70,
              9: 0x38, 10: 2, 11: 0x1C, 12: 0x1C, 13: 4}
FILL = (b"\xcc" * 4, b"\xcd" * 4)

# Offsets from the start of a style, observed on the factory and 7200 sets.
# Each candidate is followed by a little-endian float. Only report observed
# channels. A byte position does not establish an on-screen feature or layer.
RGBA_OFFSETS = {
    0: (4,), 1: (4,), 2: (4, 16), 3: (36,), 4: (4,), 5: (4,), 6: (4,),
    7: (4, 16, 28), 9: (4, 16, 28), 12: (4,),
}


# Which part of the map engine asks for each style type (from its class names).
TYPE_NAME = {0: "patterned buildings (walls, roofs)", 1: "base map areas and background lines",
             2: "roads", 4: "image symbols (sky, fog, junction view, start/goal/turn marks)",
             6: "street map", 7: "text and fonts", 9: "route line and route arrows"}


def wname(buf, off):
    raw = buf[off:off + 100]
    s = raw.decode("utf-16-le", "replace")
    return s.split("\x00")[0]


def parse(buf):
    if len(buf) < 0x260 or buf[:8] != b"REDSKIN#":
        raise ValueError("missing or truncated REDSKIN# header")
    keys = struct.unpack_from("<16H", buf, 0x20)
    styles = struct.unpack_from("<16H", buf, 0x40)
    o = 0x260
    keyrecs = []
    for t, n in enumerate(keys):
        first = sum(styles[:t])
        for _ in range(n):
            if o + 30 > len(buf):
                raise ValueError(f"truncated key at 0x{o:x}")
            (cnt,) = struct.unpack_from("<H", buf, o)
            if o + 30 + 2 * cnt > len(buf):
                raise ValueError(f"truncated style references at 0x{o:x}")
            body = buf[o + 2:o + 30]
            ids = struct.unpack_from("<%dH" % cnt, buf, o + 30)
            if any(not first <= i < first + styles[t] for i in ids):
                raise ValueError(f"key at 0x{o:x} references a style outside type {t}")
            keyrecs.append((t, o, body, ids))
            o += 30 + 2 * cnt
    tables = {}
    for t, n in enumerate(styles):
        if not n:
            continue
        size = STYLE_SIZE.get(t)
        if size is None:
            raise ValueError("style type %d has no known record size" % t)
        if o + n * size > len(buf):
            raise ValueError(f"truncated style table for type {t} at 0x{o:x}")
        tables[t] = (o, size, [buf[o + i * size:o + (i + 1) * size] for i in range(n)])
        o += n * size
    if o != len(buf):
        raise ValueError(f"unexpected {len(buf) - o} trailing bytes")
    return keys, styles, keyrecs, tables, o


def colour_fields(t, rec):
    """Yield (relative offset, raw RGBA bytes, float or None for fill)."""
    for offset in RGBA_OFFSETS.get(t, ()):
        rgba = rec[offset:offset + 4]
        raw = rec[offset + 4:offset + 8]
        value = None if raw in FILL else struct.unpack("<f", raw)[0]
        yield offset, rgba, value


def colours(t, rec):
    for offset, rgba, value in colour_fields(t, rec):
        width = "fill" if value is None else f"{value:g}"
        yield f"#{rgba[:3].hex()}/{rgba[3]:02x} +{offset} w={width}"


def by_key(parsed, t):
    """Resolve global style IDs to (table index, file offset, bytes) per key."""
    _, styles, keys, tables, _ = parsed
    if t not in tables:
        return {}
    first = sum(styles[:t])
    start, size, records = tables[t]
    out = {}
    for typ, _, body, ids in keys:
        if typ != t:
            continue
        if body in out:
            raise ValueError(f"ambiguous key body in type {t}")
        out[body] = [(i - first, start + (i - first) * size, records[i - first]) for i in ids]
    return out


def diff(left, right, style_type=None):
    # Table positions and even counts change between the factory and 7200
    # releases. Do not pair unrelated records just because their indices match.
    for t in sorted(left[3].keys() | right[3].keys()):
        if style_type is not None and t != style_type:
            continue
        a, b = by_key(left, t), by_key(right, t)
        common = [k for k in a if k in b and len(a[k]) == len(b[k])]
        print(f"type {t:2d}: {len(common)} matched keys, {len(a) - len(common)} left unmatched, "
              f"{len(b) - len(common)} right unmatched")
        changed = 0
        for k in common:
            for (i, off, x), (j, off2, y) in zip(a[k], b[k]):
                if x == y:
                    continue
                changed += 1
                before = " ".join(colours(t, x))
                after = " ".join(colours(t, y))
                detail = f"{before} -> {after}" if before != after else "other bytes changed"
                print(f"  {i}@0x{off:x} -> {j}@0x{off2:x}  {detail}")
        print(f"  {changed} of {sum(len(a[k]) for k in common)} matched style references differ")


def dump(a):
    buf = a.file.read_bytes()
    parsed = parse(buf)
    keys, styles, keyrecs, tables, end = parsed
    other = parse(a.diff.read_bytes()) if a.diff else None
    if a.styles is not None and a.styles not in tables and (not other or a.styles not in other[3]):
        raise ValueError(f"style type {a.styles} absent")
    print("version bytes: %s" % buf[8:10].hex())
    print("texture file: %r   models: %r, %r" % (wname(buf, 0x60), wname(buf, 0xC4), wname(buf, 0x128)))
    print("key counts  : %s" % (keys,))
    print("style counts: %s" % (styles,))
    print("keys: %d records, 0x260..0x%x   layout accounts for all %d bytes" % (
        len(keyrecs), min((t[0] for t in tables.values()), default=end), end))
    for t, (off, size, recs) in sorted(tables.items()):
        print("  type %2d: %4d records x %3d bytes at 0x%05x  %s" % (
            t, len(recs), size, off, TYPE_NAME.get(t, "(unknown use)")))

    if a.html:
        rows = []
        for t, (off, size, recs) in sorted(tables.items()):
            if a.styles is not None and t != a.styles:
                continue
            rows.append("<h3>type %d: %s</h3><div>" % (t, TYPE_NAME.get(t, "(unknown use)")))
            for i, rec in enumerate(recs):
                for c in colours(t, rec):
                    rows.append('<span title="%d/%d @0x%x %s" style="background:%s"></span>'
                                % (t, i, off + size * i, c, c[:7]))
            rows.append("</div>")
        with open(a.html, "w", encoding="utf-8") as f:
            f.write("<!doctype html><meta charset=utf-8><style>span{display:inline-block;width:18px;"
                    "height:18px;margin:1px;border:1px solid #888}body{font:14px sans-serif;"
                    "background:#ddd}</style>" + "\n".join(rows))
        print("swatches: %s" % a.html)

    if other:
        diff(parsed, other, a.styles)
    elif a.styles is not None:
        off, size, recs = tables[a.styles]
        for i, rec in enumerate(recs):
            print("%2d/%-4d @0x%x %s   %s" % (
                a.styles, i, off + i * size, rec.hex(), "  ".join(colours(a.styles, rec))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
    ap.add_argument("--styles", type=int, metavar="TYPE", help="show only this type in listings or diffs")
    ap.add_argument("--diff", type=Path, metavar="OTHER")
    ap.add_argument("--html", type=Path, metavar="OUT", help="write colour swatches for FILE")
    a = ap.parse_args()
    if a.html and any(p and p.exists() and a.html.exists() and p.samefile(a.html) for p in (a.file, a.diff)):
        ap.error("HTML output must differ from the input files")
    try:
        dump(a)
    except (OSError, ValueError) as error:
        ap.error(str(error))


if __name__ == "__main__":
    main()
