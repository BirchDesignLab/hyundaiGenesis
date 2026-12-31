#!/usr/bin/env python3
"""List (and optionally export) the textures in a nav THEME_IMAGE.bin.

Read-only on the input. Layout as read from the file itself:
  u32 count, 12 bytes pad, then count index records of 64 bytes:
    8 zero bytes, u32 id, u32 size, u32 0, u32 offset, rest zero
  each blob: 10 x u32 header then raw pixels, mip levels largest first:
    h[2]=width h[3]=height h[4]=bytes/pixel h[5]=mip levels
    h[6], h[7] = OpenGL format (0x1907 RGB, 0x1908 RGBA, ...)

Usage:
  python -I theme_image.py FILE                 # summary
  python -I theme_image.py FILE --list          # one line per texture
  python -I theme_image.py FILE --png DIR       # top mip level of each, as PNG
  python -I theme_image.py FILE --sheet OUT.png # contact sheet of all
"""
import argparse
import collections
import os
import struct
import zlib

GL = {0x1906: "ALPHA", 0x1907: "RGB", 0x1908: "RGBA", 0x1909: "LUM", 0x190A: "LUM_A"}


def entries(buf):
    (count,) = struct.unpack_from("<I", buf, 0)
    for i in range(count):
        ident, size, _z, off = struct.unpack_from("<8x4I", buf, 16 + 64 * i)
        yield ident, size, off


def header(buf, off):
    return struct.unpack_from("<10I", buf, off)


def mip_bytes(w, hgt, bpp, levels):
    return sum(max(w >> i, 1) * max(hgt >> i, 1) * bpp for i in range(levels))


def top_level(buf, off):
    h = header(buf, off)
    w, hgt, bpp = h[2], h[3], h[4]
    return w, hgt, bpp, buf[off + 40: off + 40 + w * hgt * bpp]


def to_rgba(w, hgt, bpp, px):
    out = bytearray(w * hgt * 4)
    n = w * hgt
    if len(px) < n * bpp:
        return None
    if bpp == 4:
        out[:] = px
    elif bpp == 3:
        out[0::4], out[1::4], out[2::4] = px[0::3], px[1::3], px[2::3]
        out[3::4] = b"\xff" * n
    elif bpp == 2:
        out[0::4] = out[1::4] = out[2::4] = px[0::2]
        out[3::4] = px[1::2]
    elif bpp == 1:
        out[0::4] = out[1::4] = out[2::4] = px
        out[3::4] = b"\xff" * n
    else:
        return None
    return bytes(out)


def png(w, hgt, rgba):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(hgt))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, hgt, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--png", metavar="DIR")
    ap.add_argument("--sheet", metavar="OUT")
    ap.add_argument("--cell", type=int, default=64, help="contact sheet cell size")
    ap.add_argument("--cols", type=int, default=48)
    a = ap.parse_args()

    buf = open(a.file, "rb").read()
    ents = list(entries(buf))
    kinds = collections.Counter()
    bad = 0
    end = 0
    for ident, size, off in ents:
        h = header(buf, off)
        w, hgt, bpp, lv = h[2], h[3], h[4], h[5]
        want = 40 + mip_bytes(w, hgt, bpp, min(lv, 16))
        if want != size:
            bad += 1
        kinds[(w, hgt, bpp, lv, GL.get(h[6], hex(h[6])), h[0], h[1], h[8], h[9])] += 1
        end = max(end, off + size)
        if a.list:
            print("%5d off=%08x size=%7d %4dx%-4d bpp=%d mips=%d %s h=%s" % (
                ident, off, size, w, hgt, bpp, lv, GL.get(h[6], hex(h[6])),
                ",".join("%x" % x for x in (h[0], h[1], h[7], h[8], h[9]))))
    print("textures: %d   size mismatches: %d   data ends at %d of %d" % (len(ents), bad, end, len(buf)))
    ids = [e[0] for e in ents]
    print("ids: %d..%d, contiguous=%s" % (min(ids), max(ids), ids == list(range(min(ids), max(ids) + 1))))
    for k, n in sorted(kinds.items(), key=lambda kv: -kv[1])[:25]:
        print("  %5d x  %dx%d bpp=%d mips=%d %s  h0=%x h1=%x h8=%x h9=%x" % ((n,) + k))

    if a.png:
        os.makedirs(a.png, exist_ok=True)
        for ident, size, off in ents:
            w, hgt, bpp, px = top_level(buf, off)
            rgba = to_rgba(w, hgt, bpp, px)
            if rgba:
                with open(os.path.join(a.png, "%04d_%dx%d.png" % (ident, w, hgt)), "wb") as f:
                    f.write(png(w, hgt, rgba))

    if a.sheet:
        c, cols = a.cell, a.cols
        rows = (len(ents) + cols - 1) // cols
        W, H = cols * c, rows * c
        sheet = bytearray(b"\x40\x40\x40\xff" * (W * H))
        for n, (ident, size, off) in enumerate(ents):
            w, hgt, bpp, px = top_level(buf, off)
            rgba = to_rgba(w, hgt, bpp, px)
            if not rgba:
                continue
            step = max(1, (max(w, hgt) + c - 1) // c)  # nearest-neighbour shrink to fit
            cx, cy = (n % cols) * c, (n // cols) * c
            for y in range(0, hgt, step):
                row = rgba[y * w * 4:(y + 1) * w * 4]
                line = b"".join(row[x * 4:x * 4 + 4] for x in range(0, w, step))[:c * 4]
                o = ((cy + y // step) * W + cx) * 4
                sheet[o:o + len(line)] = line
        with open(a.sheet, "wb") as f:
            f.write(png(W, H, bytes(sheet)))
        print("sheet: %s (%dx%d)" % (a.sheet, W, H))


if __name__ == "__main__":
    main()
