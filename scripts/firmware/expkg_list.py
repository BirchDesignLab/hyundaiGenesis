"""Read-only lister for Mnsoft 'GKPG' .expkg resource packs.

Layout inferred from the files (not from vendor docs):
  0x00 'GKPG'  0x04 u32 version  0x08 u32 count  0x0c u32 data_size
  0x10 u32 unix timestamp, then count x 72-byte entries:
  name[64] (ASCII, NUL padded, backslash paths), u32 offset, u32 size.
Offsets are absolute file offsets; header+table+data_size == file size and
the last entry's offset+size == file size (checked on three files).

Usage: python -I expkg_list.py <file.expkg> [...]
"""
import datetime
import hashlib
import struct
import sys


def main():
    for p in sys.argv[1:]:
        with open(p, "rb") as fh:
            d = fh.read()
        magic, ver, cnt, dsize, ts = struct.unpack_from("<4sIIII", d, 0)
        base = 20 + 72 * cnt
        when = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).isoformat()
        print(f"{p}\n  magic={magic!r} ver={ver} count={cnt} data_size={dsize} "
              f"hdr+table+data={base + dsize} file={len(d)} ts={when}")
        for i in range(cnt):
            name, off, size = struct.unpack_from("<64sII", d, 20 + 72 * i)
            name = name.split(b"\0")[0].decode("ascii", "replace")
            blob = d[off: off + size]
            head = blob[:4].hex()
            print(f"  {name:28s} off=0x{off:07x} size={size:8d} head={head} md5={hashlib.md5(blob).hexdigest()[:12]}")


if __name__ == "__main__":
    main()
