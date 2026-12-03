"""Split an Android boot image (ANDROID! magic) and unpack its ramdisk. Offline, pure Python.

Run with `python -I`.
  python -I scripts/firmware/bootimg.py <boot.img> <out dir>

Writes kernel, ramdisk.cpio, a ramdisk/ tree (regular files only) and ramdisk.list
(mode uid gid size name [-> link target]) so permissions survive on Windows.
"""
import gzip
import io
import lzma
import os
import struct
import sys


UIMAGE = bytes.fromhex("27051956")


def unpack(img, out):
    d = open(img, "rb").read()
    assert d[:8] == b"ANDROID!", "not an Android boot image"
    ksz, kaddr, rsz, raddr, ssz, saddr, tags, page = struct.unpack_from("<8I", d, 8)
    name = d[48:64].rstrip(b"\0").decode("latin1")
    cmdline = d[64:64 + 512].rstrip(b"\0").decode("latin1")
    os.makedirs(out, exist_ok=True)
    info = ["name: %s" % name, "cmdline: %s" % cmdline, "page: %d" % page,
            "kernel: size %d load 0x%08x" % (ksz, kaddr),
            "ramdisk: size %d load 0x%08x" % (rsz, raddr),
            "second: size %d load 0x%08x" % (ssz, saddr), "tags: 0x%08x" % tags]
    pad = lambda n: (n + page - 1) // page * page
    koff = page
    roff = koff + pad(ksz)
    kernel = d[koff:koff + ksz]
    ramdisk = d[roff:roff + rsz]
    open(os.path.join(out, "kernel"), "wb").write(kernel)
    info.append("kernel head: %s" % kernel[:64].hex())
    info.append("ramdisk head: %s" % ramdisk[:16].hex())
    cpio = None
    for label, blob in (("kernel", kernel), ("ramdisk", ramdisk)):
        if blob[:4] == UIMAGE:  # legacy U-Boot uImage wrapper
            t, size, load, ep = struct.unpack_from(">4I", blob, 8)
            os_, arch, typ, comp = blob[28:32]
            info.append("%s uImage: name '%s' size %d load 0x%08x entry 0x%08x os %d arch %d type %d comp %d time %d" % (
                label, blob[32:64].rstrip(b"\x00").decode("latin1"), size, load, ep, os_, arch, typ, comp, t))
    if kernel[:4] == UIMAGE:
        open(os.path.join(out, "kernel.payload"), "wb").write(kernel[64:])
    if ramdisk[:4] == UIMAGE:
        ramdisk = ramdisk[64:]
    if ramdisk[:2] == b"\x1f\x8b":
        cpio = gzip.decompress(ramdisk)
    elif ramdisk[:6] == b"\xfd7zXZ\x00" or ramdisk[:1] == b"\x5d":
        cpio = lzma.decompress(ramdisk)
    elif ramdisk[:6] in (b"070701", b"070702"):
        cpio = ramdisk
    if cpio is None:
        info.append("ramdisk: unknown compression")
    else:
        open(os.path.join(out, "ramdisk.cpio"), "wb").write(cpio)
        info += extract_cpio(cpio, os.path.join(out, "ramdisk"), os.path.join(out, "ramdisk.list"))
    open(os.path.join(out, "info.txt"), "w").write("\n".join(info) + "\n")
    print("\n".join(info))


def extract_cpio(cpio, outdir, listfile):
    f = io.BytesIO(cpio)
    rows = []
    outdir = os.path.abspath(outdir)
    os.makedirs(outdir, exist_ok=True)
    n = 0
    while True:
        h = f.read(110)
        if len(h) < 110 or h[:6] not in (b"070701", b"070702"):
            break
        v = [int(h[6 + i * 8:14 + i * 8], 16) for i in range(13)]
        mode, uid, gid, size, namesz = v[1], v[2], v[3], v[6], v[11]
        name = f.read(namesz)[:-1].decode("latin1")
        f.seek((f.tell() + 3) & ~3)
        data = f.read(size)
        f.seek((f.tell() + 3) & ~3)
        if name == "TRAILER!!!":
            break
        kind = mode & 0o170000
        row = "%06o %5d %5d %9d %s" % (mode, uid, gid, size, name)
        if kind == 0o120000:
            row += " -> " + data.decode("latin1")
        rows.append(row)
        dest = os.path.abspath(os.path.join(outdir, name))
        if not dest.startswith(outdir + os.sep):
            continue
        if kind == 0o040000:
            os.makedirs(dest, exist_ok=True)
        elif kind == 0o100000:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, "wb").write(data)
            n += 1
    open(listfile, "w").write("\n".join(rows) + "\n")
    return ["ramdisk: %d entries, %d files written" % (len(rows), n)]


if __name__ == "__main__":
    unpack(sys.argv[1], sys.argv[2])
