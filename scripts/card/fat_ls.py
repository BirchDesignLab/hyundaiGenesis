#!/usr/bin/env python3
"""List or read files in the FAT32 partition of a card image. Read-only, no root.

  fat_ls.py IMAGE                 # top-level listing
  fat_ls.py IMAGE -r [-d N]       # recursive, to depth N (default 3)
  fat_ls.py IMAGE --cat PATH [-n BYTES]   # dump a file (or its first BYTES) to stdout

The image is the output of image-card.sh; the first MBR partition is used.
"""
import argparse
import struct
import sys


class Fat32:
    def __init__(self, path):
        self.f = open(path, "rb")
        mbr = self._read(0, 512)
        self.base = struct.unpack_from("<I", mbr, 446 + 8)[0] * 512
        bs = self._read(self.base, 512)
        self.bps, self.spc, rsvd, nfats = struct.unpack_from("<HBHB", bs, 11)
        fatsz = struct.unpack_from("<I", bs, 36)[0]
        self.root = struct.unpack_from("<I", bs, 44)[0]
        self.label = bs[71:82].decode("ascii", "replace").strip()
        self.fat_off = self.base + rsvd * self.bps
        self.data_off = self.fat_off + nfats * fatsz * self.bps
        self.csize = self.bps * self.spc

    def _read(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    def chain(self, c):
        seen = 0
        while 2 <= c < 0x0FFFFFF8 and seen < 1 << 24:
            yield c
            c = struct.unpack("<I", self._read(self.fat_off + c * 4, 4))[0] & 0x0FFFFFFF
            seen += 1

    def read(self, first, size=None, limit=None):
        want = size if limit is None else min(size if size is not None else limit, limit)
        out = bytearray()
        for c in self.chain(first):
            out += self._read(self.data_off + (c - 2) * self.csize, self.csize)
            if want is not None and len(out) >= want:
                break
        return bytes(out[:want]) if want is not None else bytes(out)

    def listdir(self, first):
        raw = self.read(first)
        lfn = []
        for i in range(0, len(raw), 32):
            e = raw[i:i + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5:
                lfn = []
                continue
            attr = e[11]
            if attr == 0x0F:
                lfn.insert(0, e[1:11] + e[14:26] + e[28:32])
                continue
            if attr & 0x08:
                lfn = []
                continue
            if lfn:
                name = b"".join(lfn).decode("utf-16-le", "replace").split("\x00")[0]
            else:
                b, x = e[0:8].decode("ascii", "replace").rstrip(), e[8:11].decode("ascii", "replace").rstrip()
                name = b + ("." + x if x else "")
            lfn = []
            if name in (".", ".."):
                continue
            clus = (struct.unpack_from("<H", e, 20)[0] << 16) | struct.unpack_from("<H", e, 26)[0]
            size = struct.unpack_from("<I", e, 28)[0]
            d, t = struct.unpack_from("<H", e, 24)[0], struct.unpack_from("<H", e, 22)[0]
            when = "%04d-%02d-%02d %02d:%02d" % (1980 + (d >> 9), (d >> 5) & 15, d & 31, t >> 11, (t >> 5) & 63)
            yield name, bool(attr & 0x10), clus, size, when

    def find(self, path):
        clus, isdir, size = self.root, True, 0
        for part in [p for p in path.split("/") if p]:
            for name, d, c, s, _ in self.listdir(clus):
                if name.lower() == part.lower():
                    clus, isdir, size = c, d, s
                    break
            else:
                sys.exit("not found: " + part)
        return clus, isdir, size


def walk(fs, clus, prefix, depth, maxdepth):
    for name, isdir, c, size, when in sorted(fs.listdir(clus), key=lambda x: x[0].lower()):
        print("%s  %12s  %s%s%s" % (when, "<dir>" if isdir else size, prefix, name, "/" if isdir else ""))
        if isdir and depth < maxdepth:
            walk(fs, c, prefix + name + "/", depth + 1, maxdepth)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("path", nargs="?", default="/")
    ap.add_argument("-r", action="store_true")
    ap.add_argument("-d", type=int, default=3)
    ap.add_argument("--cat")
    ap.add_argument("-n", type=int)
    a = ap.parse_args()
    fs = Fat32(a.image)
    if a.cat:
        clus, isdir, size = fs.find(a.cat)
        if isdir:
            sys.exit("is a directory")
        sys.stdout.buffer.write(fs.read(clus, size, a.n))
        return
    clus, isdir, _ = fs.find(a.path)
    print("# label %r, cluster %d bytes" % (fs.label, fs.csize))
    walk(fs, clus, "", 1, a.d if a.r else 1)


if __name__ == "__main__":
    main()
